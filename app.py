from flask import Flask, request, jsonify
from functools import wraps
import sqlite3
import bcrypt
import jwt
import razorpay
import os
import time

app = Flask(__name__)
SECRET_KEY = 'your-secret-key-ecommerce-2025'
DATABASE = 'ecommerce.db'

RAZORPAY_KEY_ID = 'rzp_test_yourkeyhere'
RAZORPAY_KEY_SECRET = 'yoursecrethere'

razorpay_client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))

def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('PRAGMA foreign_keys = ON')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'customer',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        stock INTEGER DEFAULT 0,
        category_id INTEGER,
        image_url TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (category_id) REFERENCES categories(id)
    )
    ''')
    

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, product_id),
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    ''')
    
 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        total_amount REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        payment_id TEXT,
        razorpay_order_id TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    
 
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    ''')
    
    conn.commit()
    conn.close()

init_db()


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({'error': 'Token is missing'}), 401
        
        try:
            token = auth_header.split(' ')[1]
        except IndexError:
            return jsonify({'error': 'Invalid token format'}), 401
        
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
            user_id = payload['user_id']
            role = payload.get('role', 'customer')
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        
        return f(user_id=user_id, user_role=role, *args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({'error': 'Token is missing'}), 401
        
        try:
            token = auth_header.split(' ')[1]
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
            user_id = payload['user_id']
            role = payload.get('role', 'customer')
            
            if role != 'admin':
                return jsonify({'error': 'Admin access required'}), 403
                
        except Exception as e:
            return jsonify({'error': 'Unauthorized'}), 401
        
        return f(user_id=user_id, *args, **kwargs)
    return decorated

@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    role = data.get('role', 'customer')  # default customer, can be 'admin'
    
    if not username or not email or not password:
        return jsonify({'error': 'Username, email and password required'}), 400
    
    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            'INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)',
            (username, email, hashed_password, role)
        )
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        return jsonify({'message': 'User registered successfully', 'user_id': user_id}), 201
    except sqlite3.IntegrityError as e:
        conn.close()
        if 'username' in str(e):
            return jsonify({'error': 'Username already exists'}), 409
        elif 'email' in str(e):
            return jsonify({'error': 'Email already exists'}), 409
        return jsonify({'error': 'Registration failed'}), 409

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT id, password_hash, role FROM users WHERE username = ? OR email = ?', 
                   (username, username))
    user = cursor.fetchone()
    conn.close()
    
    if user is None:
        return jsonify({'error': 'Invalid credentials'}), 401
    
    user_id = user[0]
    stored_hash = user[1]
    role = user[2]
    
    if bcrypt.checkpw(password.encode('utf-8'), stored_hash):
        token = jwt.encode({'user_id': user_id, 'role': role}, SECRET_KEY, algorithm='HS256')
        return jsonify({
            'message': 'Login successful',
            'token': token,
            'role': role
        }), 200
    else:
        return jsonify({'error': 'Invalid credentials'}), 401



def seed_data():
    """Run once to populate database with sample data"""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Add categories
    categories = [
        ('Electronics', 'Electronic gadgets and devices'),
        ('Clothing', 'Fashion and apparel'),
        ('Books', 'Books and literature'),
        ('Home & Kitchen', 'Home and kitchen essentials')
    ]
    
    for cat in categories:
        try:
            cursor.execute('INSERT INTO categories (name, description) VALUES (?, ?)', cat)
        except:
            pass  # Skip if exists
    
    # Add products
    products = [
        ('Laptop', 'High performance laptop', 45000.00, 10, 1, None),
        ('Smartphone', 'Latest smartphone model', 25000.00, 15, 1, None),
        ('T-Shirt', 'Cotton t-shirt', 500.00, 50, 2, None),
        ('Jeans', 'Denim jeans', 1500.00, 30, 2, None),
        ('Python Book', 'Learn Python programming', 800.00, 20, 3, None),
        ('Coffee Maker', 'Automatic coffee maker', 3000.00, 8, 4, None)
    ]
    
    for prod in products:
        try:
            cursor.execute(
                'INSERT INTO products (name, description, price, stock, category_id, image_url) VALUES (?, ?, ?, ?, ?, ?)',
                prod
            )
        except:
            pass
    
    conn.commit()
    conn.close()
    print("Sample data seeded!")

@app.route('/products', methods=['GET'])
def get_all_products():
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    category_id = request.args.get('category', type=int)
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    
    offset = (page - 1) * limit
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Build query with filters
    query = '''
        SELECT products.id, products.name, products.description, 
               products.price, products.stock, products.image_url,
               categories.name as category_name
        FROM products
        LEFT JOIN categories ON products.category_id = categories.id
        WHERE 1=1
    '''
    params = []
    
    if category_id:
        query += ' AND products.category_id = ?'
        params.append(category_id)
    
    if min_price:
        query += ' AND products.price >= ?'
        params.append(min_price)
    
    if max_price:
        query += ' AND products.price <= ?'
        params.append(max_price)
    
    # Get total count
    count_query = query.replace('SELECT products.id, products.name, products.description, products.price, products.stock, products.image_url, categories.name as category_name', 'SELECT COUNT(*)')
    cursor.execute(count_query, params)
    total_products = cursor.fetchone()[0]
    
    # Get paginated results
    query += ' ORDER BY products.created_at DESC LIMIT ? OFFSET ?'
    params.extend([limit, offset])
    
    cursor.execute(query, params)
    products = cursor.fetchall()
    conn.close()
    
    products_list = []
    for prod in products:
        products_list.append({
            'id': prod[0],
            'name': prod[1],
            'description': prod[2],
            'price': prod[3],
            'stock': prod[4],
            'image_url': prod[5],
            'category': prod[6]
        })
    
    total_pages = (total_products + limit - 1) // limit
    
    return jsonify({
        'products': products_list,
        'pagination': {
            'current_page': page,
            'total_pages': total_pages,
            'total_products': total_products,
            'per_page': limit
        }
    }), 200



@app.route('/products/<int:product_id>', methods=['GET'])
def get_product(product_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT products.id, products.name, products.description,
               products.price, products.stock, products.image_url,
               categories.name as category_name
        FROM products
        LEFT JOIN categories ON products.category_id = categories.id
        WHERE products.id = ?
    ''', (product_id,))
    
    product = cursor.fetchone()
    conn.close()
    
    if product is None:
        return jsonify({'error': 'Product not found'}), 404
    
    return jsonify({
        'id': product[0],
        'name': product[1],
        'description': product[2],
        'price': product[3],
        'stock': product[4],
        'image_url': product[5],
        'category': product[6]
    }), 200


@app.route('/products/<int:product_id>', methods=['PUT'])
@admin_required
def update_product(user_id, product_id):
    data = request.get_json()
    name = data.get('name')
    description = data.get('description')
    price = data.get('price')
    stock = data.get('stock')
    category_id = data.get('category_id')
    image_url = data.get('image_url')
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if product exists
    cursor.execute('SELECT id FROM products WHERE id = ?', (product_id,))
    if cursor.fetchone() is None:
        conn.close()
        return jsonify({'error': 'Product not found'}), 404
    
    # Update product
    cursor.execute('''
        UPDATE products 
        SET name = ?, description = ?, price = ?, stock = ?, category_id = ?, image_url = ?
        WHERE id = ?
    ''', (name, description, price, stock, category_id, image_url, product_id))
    
    conn.commit()
    conn.close()
    
    return jsonify({'message': 'Product updated successfully'}), 200


@app.route('/products/<int:product_id>', methods=['DELETE'])
@admin_required
def delete_product(user_id, product_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM products WHERE id = ?', (product_id,))
    
    if cursor.rowcount == 0:
        conn.close()
        return jsonify({'error': 'Product not found'}), 404
    
    conn.commit()
    conn.close()
    
    return '', 204



@app.route('/categories', methods=['GET'])
def get_categories():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT id, name, description FROM categories')
    categories = cursor.fetchall()
    conn.close()
    
    categories_list = []
    for cat in categories:
        categories_list.append({
            'id': cat[0],
            'name': cat[1],
            'description': cat[2]
        })
    
    return jsonify({
        'categories': categories_list,
        'count': len(categories_list)
    }), 200





@app.route('/categories/<int:category_id>/products', methods=['GET'])
def get_products_by_category(category_id):
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    offset = (page - 1) * limit
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if category exists
    cursor.execute('SELECT name FROM categories WHERE id = ?', (category_id,))
    category = cursor.fetchone()
    if category is None:
        conn.close()
        return jsonify({'error': 'Category not found'}), 404
    
    # Get total count
    cursor.execute('SELECT COUNT(*) FROM products WHERE category_id = ?', (category_id,))
    total_products = cursor.fetchone()[0]
    
    # Get paginated products
    cursor.execute('''
        SELECT id, name, description, price, stock, image_url
        FROM products
        WHERE category_id = ?
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
    ''', (category_id, limit, offset))
    
    products = cursor.fetchall()
    conn.close()
    
    products_list = []
    for prod in products:
        products_list.append({
            'id': prod[0],
            'name': prod[1],
            'description': prod[2],
            'price': prod[3],
            'stock': prod[4],
            'image_url': prod[5]
        })
    
    total_pages = (total_products + limit - 1) // limit
    
    return jsonify({
        'category': category[0],
        'products': products_list,
        'pagination': {
            'current_page': page,
            'total_pages': total_pages,
            'total_products': total_products,
            'per_page': limit
        }
    }), 200


@app.route('/cart', methods=['POST'])
@token_required
def add_to_cart(user_id, user_role):
    data = request.get_json()
    product_id = data.get('product_id')
    quantity = data.get('quantity', 1)
    
    if not product_id:
        return jsonify({'error': 'Product ID required'}), 400
    
    if quantity < 1:
        return jsonify({'error': 'Quantity must be at least 1'}), 400
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if product exists and has enough stock
    cursor.execute('SELECT stock, name, price FROM products WHERE id = ?', (product_id,))
    product = cursor.fetchone()
    
    if product is None:
        conn.close()
        return jsonify({'error': 'Product not found'}), 404
    
    if product[0] < quantity:
        conn.close()
        return jsonify({'error': f'Only {product[0]} items available in stock'}), 400
    
    # Check if item already in cart
    cursor.execute('SELECT id, quantity FROM cart_items WHERE user_id = ? AND product_id = ?',
                   (user_id, product_id))
    existing_item = cursor.fetchone()
    
    if existing_item:
        # Update quantity
        new_quantity = existing_item[1] + quantity
        if new_quantity > product[0]:
            conn.close()
            return jsonify({'error': f'Total quantity exceeds stock ({product[0]} available)'}), 400
        
        cursor.execute('UPDATE cart_items SET quantity = ? WHERE id = ?',
                       (new_quantity, existing_item[0]))
        conn.commit()
        conn.close()
        return jsonify({
            'message': 'Cart updated',
            'product': product[1],
            'new_quantity': new_quantity
        }), 200
    else:
        # Add new item
        cursor.execute('''
            INSERT INTO cart_items (user_id, product_id, quantity)
            VALUES (?, ?, ?)
        ''', (user_id, product_id, quantity))
        
        cart_item_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'Added to cart',
            'cart_item_id': cart_item_id,
            'product': product[1],
            'quantity': quantity
        }), 201


@app.route('/cart', methods=['GET'])
@token_required
def view_cart(user_id, user_role):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT cart_items.id, cart_items.quantity,
               products.id, products.name, products.price, products.stock, products.image_url
        FROM cart_items
        JOIN products ON cart_items.product_id = products.id
        WHERE cart_items.user_id = ?
    ''', (user_id,))
    
    items = cursor.fetchall()
    conn.close()
    
    cart_items = []
    total_amount = 0
    
    for item in items:
        item_total = item[1] * item[4]  # quantity * price
        total_amount += item_total
        
        cart_items.append({
            'cart_item_id': item[0],
            'quantity': item[1],
            'product': {
                'id': item[2],
                'name': item[3],
                'price': item[4],
                'stock': item[5],
                'image_url': item[6]
            },
            'item_total': item_total
        })
    
    return jsonify({
        'cart_items': cart_items,
        'total_items': len(cart_items),
        'total_amount': total_amount
    }), 200


@app.route('/cart/<int:cart_item_id>', methods=['PUT'])
@token_required
def update_cart_item(user_id, user_role, cart_item_id):
    data = request.get_json()
    quantity = data.get('quantity')
    
    if quantity is None or quantity < 1:
        return jsonify({'error': 'Valid quantity required (minimum 1)'}), 400
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Check if cart item exists and belongs to user
    cursor.execute('''
        SELECT cart_items.product_id, products.stock, products.name
        FROM cart_items
        JOIN products ON cart_items.product_id = products.id
        WHERE cart_items.id = ? AND cart_items.user_id = ?
    ''', (cart_item_id, user_id))
    
    cart_item = cursor.fetchone()
    
    if cart_item is None:
        conn.close()
        return jsonify({'error': 'Cart item not found'}), 404
    
    product_id = cart_item[0]
    available_stock = cart_item[1]
    product_name = cart_item[2]
    
    if quantity > available_stock:
        conn.close()
        return jsonify({'error': f'Only {available_stock} items available'}), 400
    
    # Update quantity
    cursor.execute('UPDATE cart_items SET quantity = ? WHERE id = ?',
                   (quantity, cart_item_id))
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Cart item updated',
        'product': product_name,
        'new_quantity': quantity
    }), 200


@app.route('/cart/clear', methods=['DELETE'])
@token_required
def clear_cart(user_id, user_role):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('DELETE FROM cart_items WHERE user_id = ?', (user_id,))
    items_removed = cursor.rowcount
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Cart cleared',
        'items_removed': items_removed
    }), 200


@app.route('/orders', methods=['POST'])
@token_required
def create_order(user_id, user_role):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get all cart items for user
    cursor.execute('''
        SELECT cart_items.id, cart_items.product_id, cart_items.quantity,
               products.name, products.price, products.stock
        FROM cart_items
        JOIN products ON cart_items.product_id = products.id
        WHERE cart_items.user_id = ?
    ''', (user_id,))
    
    cart_items = cursor.fetchall()
    
    if not cart_items:
        conn.close()
        return jsonify({'error': 'Cart is empty'}), 400
    
    # Calculate total and verify stock
    total_amount = 0
    for item in cart_items:
        quantity = item[2]
        price = item[4]
        stock = item[5]
        
        if quantity > stock:
            conn.close()
            return jsonify({'error': f'Insufficient stock for {item[3]}. Only {stock} available'}), 400
        
        total_amount += quantity * price
    
    # Create order
    cursor.execute('''
        INSERT INTO orders (user_id, total_amount, status)
        VALUES (?, ?, 'pending')
    ''', (user_id, total_amount))
    
    order_id = cursor.lastrowid
    
    # Create order items and reduce stock
    for item in cart_items:
        cart_item_id = item[0]
        product_id = item[1]
        quantity = item[2]
        price = item[4]
        
        # Insert order item
        cursor.execute('''
            INSERT INTO order_items (order_id, product_id, quantity, price)
            VALUES (?, ?, ?, ?)
        ''', (order_id, product_id, quantity, price))
        
        # Reduce product stock
        cursor.execute('''
            UPDATE products SET stock = stock - ? WHERE id = ?
        ''', (quantity, product_id))
    
    # Clear user's cart
    cursor.execute('DELETE FROM cart_items WHERE user_id = ?', (user_id,))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Order created successfully',
        'order_id': order_id,
        'total_amount': total_amount,
        'status': 'pending',
        'note': 'Proceed to payment to confirm order'
    }), 201



@app.route('/orders', methods=['POST'])
@token_required
def create_order(user_id, user_role):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get all cart items for user
    cursor.execute('''
        SELECT cart_items.id, cart_items.product_id, cart_items.quantity,
               products.name, products.price, products.stock
        FROM cart_items
        JOIN products ON cart_items.product_id = products.id
        WHERE cart_items.user_id = ?
    ''', (user_id,))
    
    cart_items = cursor.fetchall()
    
    if not cart_items:
        conn.close()
        return jsonify({'error': 'Cart is empty'}), 400
    
    # Calculate total and verify stock
    total_amount = 0
    for item in cart_items:
        quantity = item[2]
        price = item[4]
        stock = item[5]
        
        if quantity > stock:
            conn.close()
            return jsonify({'error': f'Insufficient stock for {item[3]}. Only {stock} available'}), 400
        
        total_amount += quantity * price
    
    # Create order
    cursor.execute('''
        INSERT INTO orders (user_id, total_amount, status)
        VALUES (?, ?, 'pending')
    ''', (user_id, total_amount))
    
    order_id = cursor.lastrowid
    
    # Create order items and reduce stock
    for item in cart_items:
        cart_item_id = item[0]
        product_id = item[1]
        quantity = item[2]
        price = item[4]
        
        # Insert order item
        cursor.execute('''
            INSERT INTO order_items (order_id, product_id, quantity, price)
            VALUES (?, ?, ?, ?)
        ''', (order_id, product_id, quantity, price))
        
        # Reduce product stock
        cursor.execute('''
            UPDATE products SET stock = stock - ? WHERE id = ?
        ''', (quantity, product_id))
    
    # Clear user's cart
    cursor.execute('DELETE FROM cart_items WHERE user_id = ?', (user_id,))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Order created successfully',
        'order_id': order_id,
        'total_amount': total_amount,
        'status': 'pending',
        'note': 'Proceed to payment to confirm order'
    }), 201


@app.route('/orders', methods=['GET'])
@token_required
def get_user_orders(user_id, user_role):
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 10, type=int)
    offset = (page - 1) * limit
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get total count
    cursor.execute('SELECT COUNT(*) FROM orders WHERE user_id = ?', (user_id,))
    total_orders = cursor.fetchone()[0]
    
    # Get paginated orders
    cursor.execute('''
        SELECT id, total_amount, status, payment_id, created_at
        FROM orders
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ? OFFSET ?
    ''', (user_id, limit, offset))
    
    orders = cursor.fetchall()
    conn.close()
    
    orders_list = []
    for order in orders:
        orders_list.append({
            'order_id': order[0],
            'total_amount': order[1],
            'status': order[2],
            'payment_id': order[3],
            'created_at': order[4]
        })
    
    total_pages = (total_orders + limit - 1) // limit
    
    return jsonify({
        'orders': orders_list,
        'pagination': {
            'current_page': page,
            'total_pages': total_pages,
            'total_orders': total_orders,
            'per_page': limit
        }
    }), 200

@app.route('/orders/<int:order_id>', methods=['GET'])
@token_required
def get_order_details(user_id, user_role, order_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get order (verify it belongs to user)
    cursor.execute('''
        SELECT id, total_amount, status, payment_id, razorpay_order_id, created_at
        FROM orders
        WHERE id = ? AND user_id = ?
    ''', (order_id, user_id))
    
    order = cursor.fetchone()
    
    if order is None:
        conn.close()
        return jsonify({'error': 'Order not found'}), 404
    
    # Get order items
    cursor.execute('''
        SELECT order_items.quantity, order_items.price,
               products.id, products.name, products.image_url
        FROM order_items
        JOIN products ON order_items.product_id = products.id
        WHERE order_items.order_id = ?
    ''', (order_id,))
    
    items = cursor.fetchall()
    conn.close()
    
    items_list = []
    for item in items:
        items_list.append({
            'quantity': item[0],
            'price': item[1],
            'product': {
                'id': item[2],
                'name': item[3],
                'image_url': item[4]
            },
            'item_total': item[0] * item[1]
        })
    
    return jsonify({
        'order_id': order[0],
        'total_amount': order[1],
        'status': order[2],
        'payment_id': order[3],
        'razorpay_order_id': order[4],
        'created_at': order[5],
        'items': items_list,
        'items_count': len(items_list)
    }), 200


@app.route('/orders/<int:order_id>/payment', methods=['POST'])
@token_required
def initialize_payment(user_id, user_role, order_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Verify order belongs to user and is pending
    cursor.execute('''
        SELECT total_amount, status
        FROM orders
        WHERE id = ? AND user_id = ?
    ''', (order_id, user_id))
    
    order = cursor.fetchone()
    
    if order is None:
        conn.close()
        return jsonify({'error': 'Order not found'}), 404
    
    if order[1] != 'pending':
        conn.close()
        return jsonify({'error': f'Order is already {order[1]}'}), 400
    
    total_amount = order[0]
    amount_in_paise = int(total_amount * 100)  # Razorpay uses paise
    
    # Create Razorpay order
    try:
        razorpay_order = razorpay_client.order.create({
            'amount': amount_in_paise,
            'currency': 'INR',
            'payment_capture': 1
        })
        
        razorpay_order_id = razorpay_order['id']
        
        # Update order with Razorpay order ID
        cursor.execute('''
            UPDATE orders SET razorpay_order_id = ? WHERE id = ?
        ''', (razorpay_order_id, order_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'Payment initialized',
            'order_id': order_id,
            'razorpay_order_id': razorpay_order_id,
            'amount': total_amount,
            'currency': 'INR',
            'key_id': RAZORPAY_KEY_ID
        }), 200
        
    except Exception as e:
        conn.close()
        return jsonify({'error': f'Payment initialization failed: {str(e)}'}), 500



@app.route('/orders/<int:order_id>/payment', methods=['POST'])
@token_required
def initialize_payment(user_id, user_role, order_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Verify order belongs to user and is pending
    cursor.execute('''
        SELECT total_amount, status
        FROM orders
        WHERE id = ? AND user_id = ?
    ''', (order_id, user_id))
    
    order = cursor.fetchone()
    
    if order is None:
        conn.close()
        return jsonify({'error': 'Order not found'}), 404
    
    if order[1] != 'pending':
        conn.close()
        return jsonify({'error': f'Order is already {order[1]}'}), 400
    
    total_amount = order[0]
    amount_in_paise = int(total_amount * 100)  # Razorpay uses paise
    
    # Create Razorpay order
    try:
        razorpay_order = razorpay_client.order.create({
            'amount': amount_in_paise,
            'currency': 'INR',
            'payment_capture': 1
        })
        
        razorpay_order_id = razorpay_order['id']
        
        # Update order with Razorpay order ID
        cursor.execute('''
            UPDATE orders SET razorpay_order_id = ? WHERE id = ?
        ''', (razorpay_order_id, order_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'message': 'Payment initialized',
            'order_id': order_id,
            'razorpay_order_id': razorpay_order_id,
            'amount': total_amount,
            'currency': 'INR',
            'key_id': RAZORPAY_KEY_ID
        }), 200
        
    except Exception as e:
        conn.close()
        return jsonify({'error': f'Payment initialization failed: {str(e)}'}), 500


import hmac
import hashlib

@app.route('/orders/<int:order_id>/payment/verify', methods=['POST'])
@token_required
def verify_payment(user_id, user_role, order_id):
    data = request.get_json()
    razorpay_payment_id = data.get('razorpay_payment_id')
    razorpay_order_id = data.get('razorpay_order_id')
    razorpay_signature = data.get('razorpay_signature')
    
    if not all([razorpay_payment_id, razorpay_order_id, razorpay_signature]):
        return jsonify({'error': 'Missing payment details'}), 400
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Verify order belongs to user
    cursor.execute('SELECT razorpay_order_id FROM orders WHERE id = ? AND user_id = ?',
                   (order_id, user_id))
    order = cursor.fetchone()
    
    if order is None:
        conn.close()
        return jsonify({'error': 'Order not found'}), 404
    
    if order[0] != razorpay_order_id:
        conn.close()
        return jsonify({'error': 'Order ID mismatch'}), 400
    
    # Verify signature
    generated_signature = hmac.new(
        RAZORPAY_KEY_SECRET.encode(),
        f"{razorpay_order_id}|{razorpay_payment_id}".encode(),
        hashlib.sha256
    ).hexdigest()
    
    if generated_signature != razorpay_signature:
        conn.close()
        return jsonify({'error': 'Invalid signature'}), 400
    
    # Update order status to completed
    cursor.execute('''
        UPDATE orders 
        SET status = 'completed', payment_id = ?
        WHERE id = ?
    ''', (razorpay_payment_id, order_id))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Payment verified successfully',
        'order_id': order_id,
        'status': 'completed',
        'payment_id': razorpay_payment_id
    }), 200


@app.route('/orders/<int:order_id>/cancel', methods=['POST'])
@token_required
def cancel_order(user_id, user_role, order_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Get order details
    cursor.execute('''
        SELECT status FROM orders WHERE id = ? AND user_id = ?
    ''', (order_id, user_id))
    
    order = cursor.fetchone()
    
    if order is None:
        conn.close()
        return jsonify({'error': 'Order not found'}), 404
    
    if order[0] == 'completed':
        conn.close()
        return jsonify({'error': 'Cannot cancel completed order'}), 400
    
    if order[0] == 'cancelled':
        conn.close()
        return jsonify({'error': 'Order already cancelled'}), 400
    
    # Get order items to restore stock
    cursor.execute('''
        SELECT product_id, quantity FROM order_items WHERE order_id = ?
    ''', (order_id,))
    
    order_items = cursor.fetchall()
    
    # Restore stock for each product
    for item in order_items:
        product_id = item[0]
        quantity = item[1]
        cursor.execute('UPDATE products SET stock = stock + ? WHERE id = ?',
                       (quantity, product_id))
    
    # Update order status
    cursor.execute('UPDATE orders SET status = ? WHERE id = ?',
                   ('cancelled', order_id))
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': 'Order cancelled successfully',
        'order_id': order_id,
        'status': 'cancelled',
        'note': 'Stock has been restored'
    }), 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
