-- database/schema.sql

DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS dim_products;
DROP TABLE IF EXISTS dim_customers;
DROP TABLE IF EXISTS forecast_sales;

-- 1. Table de Dimension Clients
CREATE TABLE dim_customers (
    customer_id VARCHAR(50) PRIMARY KEY,
    customer_name VARCHAR(150) NOT NULL,
    segment VARCHAR(50) NOT NULL,
    country VARCHAR(50),
    city VARCHAR(50),
    state VARCHAR(50),
    region VARCHAR(50) NOT NULL
);

-- 2. Table de Dimension Produits
CREATE TABLE dim_products (
    product_id VARCHAR(50) PRIMARY KEY,
    product_name VARCHAR(255) NOT NULL,
    category VARCHAR(50) NOT NULL,
    sub_category VARCHAR(50) NOT NULL
);

-- 3. Table de Faits Centrale (Transactions de ventes)
CREATE TABLE fact_sales (
    row_id INT PRIMARY KEY,
    order_id VARCHAR(50) NOT NULL,
    order_date DATE NOT NULL,
    ship_date DATE,
    ship_mode VARCHAR(50),
    customer_id VARCHAR(50) REFERENCES dim_customers(customer_id),
    product_id VARCHAR(50) REFERENCES dim_products(product_id),
    total_revenue NUMERIC(12, 2) NOT NULL
);

-- 4. Table des prévisions générées par l'IA
CREATE TABLE forecast_sales (
    forecast_date DATE PRIMARY KEY,
    forecasted_revenue NUMERIC(12, 2) NOT NULL
);