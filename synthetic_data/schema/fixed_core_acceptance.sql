-- Isolated CI fixture; formula matches the 512-row TRSQL synthetic acceptance dataset.
BEGIN;
CREATE SCHEMA trsql_demo;
CREATE TABLE trsql_demo.customers(customer_id integer PRIMARY KEY, customer_name text NOT NULL, city text NOT NULL);
CREATE TABLE trsql_demo.products(product_id integer PRIMARY KEY, product_name text NOT NULL, unit_price numeric(12,2) NOT NULL, unit_cost numeric(12,2) NOT NULL);
CREATE TABLE trsql_demo.sales(sale_id integer PRIMARY KEY, sale_date date NOT NULL, customer_id integer NOT NULL REFERENCES trsql_demo.customers, product_id integer NOT NULL REFERENCES trsql_demo.products, quantity integer NOT NULL CHECK(quantity > 0), unit_price numeric(12,2) NOT NULL, unit_cost numeric(12,2) NOT NULL, status text NOT NULL CHECK(status IN ('tamamlandi','iptal')));
INSERT INTO trsql_demo.customers
SELECT i, 'Müşteri ' || lpad(i::text,2,'0'), (ARRAY['Trabzon','Gaziantep','İstanbul','Ankara','İzmir','Bursa','Samsun','Erzurum'])[i]
FROM generate_series(1,8) AS i;
INSERT INTO trsql_demo.products
SELECT i, (ARRAY['Laptop','Monitör','Klavye','Fare','Kulaklık','Tablet','Yazıcı','Disk'])[i], 100*(i+1),60*(i+1)
FROM generate_series(1,8) AS i;
INSERT INTO trsql_demo.sales
SELECT m*64+c*8+j+1, make_date(2026,m+4,1+(c+j)%27), c+1,j+1,
       1+(m*3+c*2+j)%7,100*(j+2),60*(j+2),
       CASE WHEN (m+c+j)%11=0 THEN 'iptal' ELSE 'tamamlandi' END
FROM generate_series(0,7) AS m CROSS JOIN generate_series(0,7) AS c CROSS JOIN generate_series(0,7) AS j;
GRANT USAGE ON SCHEMA trsql_demo TO nl2sql_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA trsql_demo TO nl2sql_reader;
COMMIT;
