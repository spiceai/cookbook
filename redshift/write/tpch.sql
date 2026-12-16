-- TPC-H tables for the Spice write step. Column types match the source parquet files.
CREATE TABLE IF NOT EXISTS region (
  r_regionkey integer,
  r_name      varchar(256),
  r_comment   varchar(256)
);
CREATE TABLE IF NOT EXISTS nation (
  n_nationkey integer,
  n_name      varchar(256),
  n_regionkey integer,
  n_comment   varchar(256)
);
CREATE TABLE IF NOT EXISTS supplier (
  s_suppkey   bigint,
  s_name      varchar(256),
  s_address   varchar(256),
  s_nationkey integer,
  s_phone     varchar(256),
  s_acctbal   numeric(15,2),
  s_comment   varchar(256)
);
CREATE TABLE IF NOT EXISTS customer (
  c_custkey    bigint,
  c_name       varchar(256),
  c_address    varchar(256),
  c_nationkey  integer,
  c_phone      varchar(256),
  c_acctbal    numeric(15,2),
  c_mktsegment varchar(256),
  c_comment    varchar(256)
);
CREATE TABLE IF NOT EXISTS part (
  p_partkey     bigint,
  p_name        varchar(256),
  p_mfgr        varchar(256),
  p_brand       varchar(256),
  p_type        varchar(256),
  p_size        integer,
  p_container   varchar(256),
  p_retailprice numeric(15,2),
  p_comment     varchar(256)
);
CREATE TABLE IF NOT EXISTS partsupp (
  ps_partkey    bigint,
  ps_suppkey    bigint,
  ps_availqty   bigint,
  ps_supplycost numeric(15,2),
  ps_comment    varchar(256)
);
CREATE TABLE IF NOT EXISTS orders (
  o_orderkey      bigint,
  o_custkey       bigint,
  o_orderstatus   varchar(256),
  o_totalprice    numeric(15,2),
  o_orderdate     date,
  o_orderpriority varchar(256),
  o_clerk         varchar(256),
  o_shippriority  integer,
  o_comment       varchar(256)
);
CREATE TABLE IF NOT EXISTS lineitem (
  l_orderkey      bigint,
  l_partkey       bigint,
  l_suppkey       bigint,
  l_linenumber    bigint,
  l_quantity      numeric(15,2),
  l_extendedprice numeric(15,2),
  l_discount      numeric(15,2),
  l_tax           numeric(15,2),
  l_returnflag    varchar(256),
  l_linestatus    varchar(256),
  l_shipdate      date,
  l_commitdate    date,
  l_receiptdate   date,
  l_shipinstruct  varchar(256),
  l_shipmode      varchar(256),
  l_comment       varchar(256)
);
