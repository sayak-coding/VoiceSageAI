-- Conformed dimensions built from the clean layer. Key -1 is the "Unknown / anonymous" member so facts never
-- carry NULL foreign keys (standard Kimball practice; keeps BI joins inner and counts honest).
DROP TABLE IF EXISTS dim_customer;
CREATE TABLE dim_customer AS
SELECT ROW_NUMBER() OVER (ORDER BY customer_id) AS customer_key,
       customer_id, signup_date, city, state, region, city_tier, acquisition_channel,
       COALESCE(loyalty_tier, 'None') AS loyalty_tier
FROM clean_customers;
INSERT INTO dim_customer VALUES (-1, 'UNKNOWN', NULL, 'Unknown', 'Unknown', 'Unknown', 'Unknown', 'Unknown', 'None');

DROP TABLE IF EXISTS dim_product;
CREATE TABLE dim_product AS
SELECT ROW_NUMBER() OVER (ORDER BY product_id) AS product_key,
       product_id, sku, product_name, category, sub_category, brand, mrp, unit_cost
FROM clean_products;
INSERT INTO dim_product VALUES (-1, 'UNKNOWN', 'UNKNOWN', 'Unknown', 'Unknown', 'Unknown', 'Unknown', NULL, NULL);

DROP TABLE IF EXISTS dim_courier;
CREATE TABLE dim_courier AS
SELECT ROW_NUMBER() OVER (ORDER BY courier) AS courier_key, courier
FROM (SELECT DISTINCT courier FROM clean_deliveries) c;
INSERT INTO dim_courier VALUES (-1, 'No courier');
