INSERT INTO redshift_region   SELECT * FROM region;
INSERT INTO redshift_nation   SELECT * FROM nation;
INSERT INTO redshift_supplier SELECT * FROM supplier LIMIT 1000;
INSERT INTO redshift_customer SELECT * FROM customer LIMIT 1000;
INSERT INTO redshift_part     SELECT * FROM part     LIMIT 1000;
INSERT INTO redshift_partsupp SELECT * FROM partsupp LIMIT 1000;
INSERT INTO redshift_orders   SELECT * FROM orders   LIMIT 1000;
INSERT INTO redshift_lineitem SELECT * FROM lineitem LIMIT 1000;
