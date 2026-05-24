-- ============================================================
--  Toy Shop — MySQL Schema
--  Run: mysql -u root -p < schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS toyshop CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE toyshop;

-- ADMIN
CREATE TABLE IF NOT EXISTS admin_users (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    email       VARCHAR(150) NOT NULL UNIQUE,
    password    VARCHAR(255) NOT NULL,
    otp_code    VARCHAR(10)  DEFAULT NULL,
    otp_expires DATETIME     DEFAULT NULL,
    created_at  DATETIME     DEFAULT CURRENT_TIMESTAMP
);

-- SETTINGS
CREATE TABLE IF NOT EXISTS settings (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    key_name   VARCHAR(100) NOT NULL UNIQUE,
    value      TEXT,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
INSERT IGNORE INTO settings (key_name, value) VALUES ('payment_qr', NULL);
INSERT IGNORE INTO settings (key_name, value) VALUES ('shop_name', 'ToyLand');
INSERT IGNORE INTO settings (key_name, value) VALUES ('whatsapp', '');
INSERT IGNORE INTO settings (key_name, value) VALUES ('shop_address', '');

-- PRODUCTS
CREATE TABLE IF NOT EXISTS products (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(150)  NOT NULL,
    category    VARCHAR(80)   NOT NULL,
    price       DECIMAL(10,2) NOT NULL,
    old_price   DECIMAL(10,2) DEFAULT NULL,
    description TEXT,
    image       VARCHAR(255)  DEFAULT NULL,
    stock       INT           DEFAULT 0,
    available   TINYINT(1)    DEFAULT 1,
    featured    TINYINT(1)    DEFAULT 0,
    created_at  DATETIME      DEFAULT CURRENT_TIMESTAMP
);

-- ORDERS
CREATE TABLE IF NOT EXISTS orders (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    customer_name   VARCHAR(150) NOT NULL,
    customer_phone  VARCHAR(20)  NOT NULL,
    customer_email  VARCHAR(150) DEFAULT NULL,
    customer_address TEXT        NOT NULL,
    payment_method  VARCHAR(20)  DEFAULT 'COD',
    transaction_id  VARCHAR(100) DEFAULT NULL,
    total           DECIMAL(10,2) NOT NULL,
    status          VARCHAR(30)  DEFAULT 'Pending',
    payment_status  VARCHAR(20)  DEFAULT 'Pending',
    notes           TEXT,
    created_at      DATETIME     DEFAULT CURRENT_TIMESTAMP
);

-- ORDER ITEMS
CREATE TABLE IF NOT EXISTS order_items (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    order_id   INT           NOT NULL,
    product_id INT           DEFAULT NULL,
    name       VARCHAR(150)  NOT NULL,
    category   VARCHAR(80),
    image      VARCHAR(255),
    price      DECIMAL(10,2) NOT NULL,
    quantity   INT           NOT NULL DEFAULT 1,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);
