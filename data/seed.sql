
-- =========================================
-- QueryMind: Sample E-commerce Data
-- =========================================

-- Customers
INSERT INTO customers (name, email, city) VALUES
('Asha Sharma', 'asha@example.com', 'Mumbai'),
('Rahul Verma', 'rahul@example.com', 'Pune'),
('Priya Patel', 'priya@example.com', 'Mumbai'),
('Arjun Reddy', 'arjun@example.com', 'Hyderabad'),
('Sneha Joshi', 'sneha@example.com', 'Pune');

-- Products
INSERT INTO products (product_name, category, price) VALUES
('Laptop', 'Electronics', 55000),
('Wireless Mouse', 'Electronics', 800),
('Keyboard', 'Electronics', 1500),
('Office Chair', 'Furniture', 7500),
('Desk Lamp', 'Furniture', 1200),
('Notebook', 'Stationery', 100);

-- Orders
INSERT INTO orders (customer_id, order_date, status) VALUES
(1, '2026-11-01 10:30:00', 'delivered'),
(1, '2026-11-15 14:00:00', 'delivered'),
(2, '2026-11-05 11:00:00', 'shipped'),
(3, '2026-11-10 09:15:00', 'delivered'),
(4, '2026-11-20 16:45:00', 'pending'),
(5, '2026-12-01 12:00:00', 'delivered');

-- Order Items
INSERT INTO order_items
(order_id, product_id, quantity, unit_price) VALUES
(1, 1, 1, 55000),
(1, 2, 2, 800),
(2, 3, 1, 1500),
(2, 6, 5, 100),
(3, 4, 1, 7500),
(3, 5, 2, 1200),
(4, 1, 1, 54000),
(4, 3, 2, 1500),
(5, 2, 1, 800),
(6, 6, 10, 100);

-- Payments
INSERT INTO payments (order_id, amount, status) VALUES
(1, 56600, 'successful'),
(2, 2000, 'successful'),
(3, 9900, 'successful'),
(4, 57000, 'successful'),
(5, 800, 'pending'),
(6, 1000, 'successful');
