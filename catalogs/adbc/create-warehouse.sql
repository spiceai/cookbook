INSTALL tpch;
LOAD tpch;

-- Generate the eight TPC-H tables (scale factor 0.01, about 10 MB) in a schema named tpch.
CREATE SCHEMA tpch;
CALL dbgen(sf = 0.01, schema = 'tpch');

-- Add a second schema, which the Spicepod does not include.
CREATE SCHEMA staging;
CREATE TABLE staging.orders_import AS SELECT * FROM tpch.orders LIMIT 10;
