# E-Commerce API

A complete RESTful API for an e-commerce platform with product catalog, shopping cart, order management, and Razorpay payment integration.

## Features

- **User Management**: Customer and admin roles with JWT authentication
- **Product Catalog**: Full CRUD operations with filtering and pagination
- **Category Management**: Organize products by categories
- **Shopping Cart**: Add, update, remove items with quantity management
- **Order Processing**: Create orders from cart with automatic stock management
- **Payment Integration**: Razorpay payment gateway with verification
- **Order Management**: View order history and details
- **Stock Management**: Automatic stock deduction on order creation
- **Order Cancellation**: Cancel orders with stock restoration

## Tech Stack

- **Framework**: Flask 3.0.0
- **Database**: SQLite3 with foreign key constraints
- **Authentication**: JWT (PyJWT 2.8.0)
- **Password Hashing**: bcrypt 4.1.1
- **Payment Gateway**: Razorpay 1.3.0

## Installation

1. Clone the repository
2. Create virtual environment:
   ```
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

4. Set up Razorpay:
   - Sign up at https://razorpay.com/
   - Get test API keys from Settings → API Keys
   - Update `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` in app.py

5. Run the application:
   ```
   python app.py
   ```

The API will be available at `http://localhost:5000`

## Database Schema

### Users
- id, username, email, password_hash, role (customer/admin), created_at

### Categories
- id, name, description, created_at

### Products
- id, name, description, price, stock, category_id, image_url, created_at

### Cart Items
- id, user_id, product_id, quantity, created_at

### Orders
- id, user_id, total_amount, status, payment_id, razorpay_order_id, created_at

### Order Items
- id, order_id, product_id, quantity, price

## API Endpoints

### Authentication (2 endpoints)

#### Register User
`POST /register`
```
{
  "username": "customer1",
  "email": "customer@example.com",
  "password": "pass123",
  "role": "customer"
}
```

#### Login
`POST /login`
```
{
  "username": "customer1",
  "password": "pass123"
}
```

### Products (5 endpoints)

#### Get All Products
`GET /products?page=1&limit=10&category=1&min_price=100&max_price=50000`

#### Get Single Product
`GET /products/:id`

#### Create Product (Admin Only)
`POST /products`
Requires: `Authorization: Bearer <admin_token>`

#### Update Product (Admin Only)
`PUT /products/:id`

#### Delete Product (Admin Only)
`DELETE /products/:id`

### Categories (2 endpoints)

#### Get All Categories
`GET /categories`

#### Get Products by Category
`GET /categories/:id/products`

### Shopping Cart (5 endpoints)

#### Add to Cart
`POST /cart`
```
{
  "product_id": 1,
  "quantity": 2
}
```

#### View Cart
`GET /cart`

#### Update Cart Item
`PUT /cart/:cart_item_id`
```
{
  "quantity": 3
}
```

#### Remove from Cart
`DELETE /cart/:cart_item_id`

#### Clear Cart
`DELETE /cart/clear`

### Orders (3 endpoints)

#### Create Order
`POST /orders`
Creates order from current cart items

#### Get User Orders
`GET /orders?page=1&limit=10`

#### Get Order Details
`GET /orders/:id`

### Payment (3 endpoints)

#### Initialize Payment
`POST /orders/:id/payment`
Returns Razorpay order details for frontend

#### Verify Payment
`POST /orders/:id/payment/verify`
```
{
  "razorpay_payment_id": "pay_xxx",
  "razorpay_order_id": "order_xxx",
  "razorpay_signature": "signature_xxx"
}
```

#### Cancel Order
`POST /orders/:id/cancel`
Cancels order and restores stock

## Authentication

Protected endpoints require JWT token:
```
Authorization: Bearer <your_jwt_token>
```

## Roles

- **Customer**: Can browse products, manage cart, create orders, make payments
- **Admin**: All customer permissions + product/category management

## Payment Flow

1. Customer adds items to cart
2. Creates order from cart (stock deducted, cart cleared)
3. Initializes payment (gets Razorpay order ID)
4. Frontend completes payment with Razorpay
5. Backend verifies payment signature
6. Order status updated to 'completed'

## Error Handling

Standard HTTP status codes:
- 200: Success
- 201: Created
- 204: No Content (successful deletion)
- 400: Bad Request
- 401: Unauthorized
- 403: Forbidden
- 404: Not Found
- 409: Conflict
- 500: Internal Server Error

## Security Features

- Password hashing with bcrypt
- JWT token authentication
- Role-based authorization
- Payment signature verification
- SQL injection prevention (parameterized queries)
- Foreign key constraints for data integrity
- Stock validation before order creation

## License

Proprietary

## Support

For issues or questions, contact the development team.
