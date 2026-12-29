WHENEVER SQLERROR EXIT FAILURE
ALTER SESSION SET CONTAINER = FREEPDB1;

-- Three schemas that own tables, and the read-only user that Spice signs in as.
CREATE USER sales NO AUTHENTICATION QUOTA UNLIMITED ON users;
CREATE USER hr NO AUTHENTICATION QUOTA UNLIMITED ON users;
CREATE USER staging NO AUTHENTICATION QUOTA UNLIMITED ON users;
CREATE USER spice_reader IDENTIFIED BY "reader_Password1";
GRANT CREATE SESSION TO spice_reader;

CREATE TABLE hr.employees (
  employee_id NUMBER(10) PRIMARY KEY,
  full_name   VARCHAR2(50) NOT NULL,
  region      VARCHAR2(20) NOT NULL,
  hired_on    DATE NOT NULL
);
INSERT INTO hr.employees VALUES
  (1, 'Ana Ruiz',   'EMEA', DATE '2021-03-01'),
  (2, 'Ben Okafor', 'AMER', DATE '2022-07-18'),
  (3, 'Chloe Tan',  'APAC', DATE '2024-01-08');

CREATE TABLE hr.employee_salaries (
  employee_id NUMBER(10) PRIMARY KEY,
  salary      NUMBER(12,2) NOT NULL
);
INSERT INTO hr.employee_salaries VALUES (1, 98000), (2, 91000), (3, 87000);

CREATE TABLE sales.customers (
  customer_id NUMBER(10) PRIMARY KEY,
  name        VARCHAR2(50) NOT NULL,
  employee_id NUMBER(10) NOT NULL
);
INSERT INTO sales.customers VALUES
  (10, 'Northwind', 1), (11, 'Contoso', 2), (12, 'Fabrikam', 2), (13, 'Tailspin', 3);

CREATE TABLE sales.orders (
  order_id    NUMBER(10) PRIMARY KEY,
  customer_id NUMBER(10) NOT NULL,
  ordered_on  DATE NOT NULL,
  amount      NUMBER(12,2) NOT NULL,
  note        VARCHAR2(100)
);
INSERT INTO sales.orders VALUES
  (100, 10, DATE '2026-01-05', 1200.50, 'first order'),
  (101, 11, DATE '2026-01-09',  310.00, NULL),
  (102, 10, DATE '2026-02-11',  845.25, NULL),
  (103, 12, DATE '2026-02-14', 2750.00, 'expedite'),
  (104, 13, DATE '2026-03-02',   99.99, NULL),
  (105, 11, DATE '2026-03-20', 1430.10, 'renewal');

-- SUM returns a NUMBER without a precision, so CAST gives the column one.
CREATE VIEW sales.monthly_revenue AS
  SELECT TRUNC(ordered_on, 'MM') AS month, CAST(SUM(amount) AS NUMBER(12,2)) AS revenue
  FROM sales.orders
  GROUP BY TRUNC(ordered_on, 'MM');

CREATE TABLE staging.orders_import (order_id NUMBER(10), raw_line VARCHAR2(200));

GRANT SELECT ON hr.employees          TO spice_reader;
GRANT SELECT ON hr.employee_salaries  TO spice_reader;
GRANT SELECT ON sales.customers       TO spice_reader;
GRANT SELECT ON sales.orders          TO spice_reader;
GRANT SELECT ON sales.monthly_revenue TO spice_reader;
GRANT SELECT ON staging.orders_import TO spice_reader;

INSERT INTO staging.orders_import VALUES (106, '106;10;2026-04-01;75.00'), (107, 'bad line');
COMMIT;
