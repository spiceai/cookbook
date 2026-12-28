# ADBC Catalog Connector

Works with `v2.5+`.

[ADBC](https://arrow.apache.org/adbc/) (Arrow Database Connectivity) is a standard interface for databases, like ODBC or JDBC, that returns results in the Apache Arrow format. Each database has its own ADBC driver, a library that Spice loads. The ADBC Catalog Connector uses the driver to find every schema and table in a database, so you can query them without listing each one in your Spicepod.

This recipe uses DuckDB, which needs no server or account: the DuckDB library is its own ADBC driver, and the database is one local file. To use another database, such as BigQuery or Snowflake, change the driver and the URI.

## Prerequisites

- Spice v2.5 or later is installed (see the [Getting Started](https://spiceai.org/docs/getting-started) documentation). In v2.4.5, the catalog fails to load with `Failed to load ADBC driver`. Until v2.5.0 is released, install the release candidate:

  ```bash
  spice install v2.5.0-rc.1
  ```

- DuckDB **v2.0.1** is installed, in two parts: the DuckDB CLI, to create the database, and the DuckDB shared library, which is the ADBC driver. DuckDB's install script installs both:

  ```bash
  curl https://install.duckdb.org | DUCKDB_VERSION=2.0.1 DUCKDB_INSTALL=cli,shared sh
  export PATH="$HOME/.duckdb/cli/2.0.1:$PATH"
  ```

## Step 1. Go to the recipe directory

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/catalogs/adbc
```

## Step 2. Create a DuckDB database

Run the SQL in `create-warehouse.sql` to create the database file `warehouse.duckdb`:

```bash
duckdb warehouse.duckdb < create-warehouse.sql
```

The script creates two schemas: `tpch`, with the eight tables of the TPC-H benchmark, and `staging`, with one table:

```sql
INSTALL tpch;
LOAD tpch;

-- Generate the eight TPC-H tables (scale factor 0.01, about 10 MB) in a schema named tpch.
CREATE SCHEMA tpch;
CALL dbgen(sf = 0.01, schema = 'tpch');

-- Add a second schema, which the Spicepod does not include.
CREATE SCHEMA staging;
CREATE TABLE staging.orders_import AS SELECT * FROM tpch.orders LIMIT 10;
```

## Step 3. Review the ADBC Catalog Connector in `spicepod.yaml`

```yaml
version: v1
kind: Spicepod
name: adbc-catalog-recipe

catalogs:
  - from: adbc
    name: warehouse
    include:
      - 'tpch.*' # every table in the tpch schema
    exclude:
      - '*.partsupp' # except this one
    params:
      adbc_driver: duckdb
      adbc_driver_path: ${env:DUCKDB_LIBRARY}
      adbc_uri: warehouse.duckdb
```

- `include` and `exclude` choose the tables, as `<schema>.<table>` patterns. `exclude` wins when both match.
- `adbc_driver_path` is the path to the driver library. Its value comes from an environment variable, which you set in the next step.
- `adbc_uri` tells the driver which database to open. For DuckDB it is the path to the database file, relative to the directory Spice runs in.

## Step 4. Start the Spice runtime

Set `DUCKDB_LIBRARY` to the path of the DuckDB library, then start Spice from the same terminal:

```bash
export DUCKDB_LIBRARY="$(find ~/.duckdb/lib/2.0.1 -name "libduckdb.so" -o -name "libduckdb.dylib")"
spice run
```

Observe that Spice finds the tables. The database has nine, and the catalog registers seven of them:

```text
2026-12-28T15:20:23.481004Z  INFO runtime::init::catalog: Registering catalog 'warehouse' for adbc
2026-12-28T15:20:23.568739Z  INFO runtime::catalogconnector::adbc: ADBC: metadata discovery complete duration_ms=20 schemas=7 tables=8
2026-12-28T15:20:23.572769Z  INFO runtime::catalogconnector::adbc: ADBC: catalog refresh complete duration_ms=24
2026-12-28T15:20:23.574139Z  INFO runtime::init::catalog: Registered catalog 'warehouse' with 1 schema and 7 tables
```

## Step 5. Query the catalog

In a new terminal, start the Spice SQL REPL:

```bash
spice sql
```

List the tables:

```sql
SHOW TABLES;
```

```text
+---------------+--------------+--------------+------------+
| table_catalog | table_schema |  table_name  | table_type |
|    varchar    |    varchar   |    varchar   |   varchar  |
+---------------+--------------+--------------+------------+
| spice         | runtime      | task_history | BASE TABLE |
| warehouse     | tpch         | part         | BASE TABLE |
| warehouse     | tpch         | customer     | BASE TABLE |
| warehouse     | tpch         | orders       | BASE TABLE |
| warehouse     | tpch         | region       | BASE TABLE |
| warehouse     | tpch         | supplier     | BASE TABLE |
| warehouse     | tpch         | nation       | BASE TABLE |
| warehouse     | tpch         | lineitem     | BASE TABLE |
+---------------+--------------+--------------+------------+

Time: 0.001369375 seconds. 8 rows.
```

`staging.orders_import` is missing because `include` does not match it, and `tpch.partsupp` because `exclude` does. The order of the rows varies between runs.

Query a table by its three-part name, `<catalog>.<schema>.<table>`:

```sql
SELECT c_custkey, c_name, c_mktsegment, c_acctbal
FROM warehouse.tpch.customer
ORDER BY c_custkey
LIMIT 5;
```

```text
+-----------+--------------------+--------------+---------------+
| c_custkey |       c_name       | c_mktsegment |   c_acctbal   |
|   int64   |       varchar      |    varchar   | decimal(15,2) |
+-----------+--------------------+--------------+---------------+
| 1         | Customer#000000001 | BUILDING     | 711.56        |
| 2         | Customer#000000002 | AUTOMOBILE   | 121.65        |
| 3         | Customer#000000003 | AUTOMOBILE   | 7498.12       |
| 4         | Customer#000000004 | MACHINERY    | 2866.83       |
| 5         | Customer#000000005 | HOUSEHOLD    | 794.47        |
+-----------+--------------------+--------------+---------------+

Time: 0.018233542 seconds. 5 rows.
```

Summarize the orders since 1998 by priority:

```sql
SELECT o_orderpriority, COUNT(*) AS orders, SUM(o_totalprice) AS total
FROM warehouse.tpch.orders
WHERE o_orderdate >= DATE '1998-01-01'
GROUP BY o_orderpriority
ORDER BY o_orderpriority;
```

```text
+-----------------+--------+---------------+
| o_orderpriority | orders |     total     |
|     varchar     |  int64 | decimal(25,2) |
+-----------------+--------+---------------+
| 1-URGENT        | 265    | 36552106.60   |
| 2-HIGH          | 286    | 41619275.62   |
| 3-MEDIUM        | 268    | 38742960.67   |
| 4-NOT SPECIFIED | 269    | 35558536.01   |
| 5-LOW           | 258    | 34859626.16   |
+-----------------+--------+---------------+

Time: 0.018112208 seconds. 5 rows.
```

DuckDB runs this whole query, filter and sums included, and returns five rows to Spice. To see that, put `EXPLAIN` in front of the query: `base_sql` in the physical plan is the SQL that Spice sends to DuckDB.

Join three tables of the catalog:

```sql
SELECT r.r_name AS region, COUNT(*) AS customers, SUM(c.c_acctbal) AS total_balance
FROM warehouse.tpch.customer c
JOIN warehouse.tpch.nation n ON c.c_nationkey = n.n_nationkey
JOIN warehouse.tpch.region r ON n.n_regionkey = r.r_regionkey
GROUP BY r.r_name
ORDER BY region;
```

```text
+-------------+-----------+---------------+
|    region   | customers | total_balance |
|   varchar   |   int64   | decimal(25,2) |
+-------------+-----------+---------------+
| AFRICA      | 302       | 1374136.54    |
| AMERICA     | 300       | 1264568.92    |
| ASIA        | 309       | 1499764.89    |
| EUROPE      | 272       | 1106210.34    |
| MIDDLE EAST | 317       | 1437184.90    |
+-------------+-----------+---------------+

Time: 0.022794833 seconds. 5 rows.
```

## Troubleshooting

- **`Could not set lock on file`** from the `duckdb` command: Spice has the database file open. Stop Spice before you open the file with another program.
- **`Secret ... DUCKDB_LIBRARY ... not found`** from Spice: the variable is not set in the terminal that runs `spice run`. Repeat Step 4.
- **`Registered catalog 'warehouse' with 0 schemas and 0 tables`**: DuckDB creates an empty database when the file does not exist. Stop Spice, delete the empty `warehouse.duckdb`, and start again from Step 2 in the recipe directory.

## Step 6. Clean up

Stop Spice with `Ctrl+C`, then delete the database:

```bash
rm -f warehouse.duckdb warehouse.duckdb.wal
```

## Learn more

- [ADBC Catalog Connector documentation](https://spiceai.org/docs/components/catalogs/adbc)
- [ADBC Data Connector documentation](https://spiceai.org/docs/components/data-connectors/adbc), including how to install drivers for other databases
- [Spice SQL CLI reference](https://spiceai.org/docs/cli/reference/sql)
