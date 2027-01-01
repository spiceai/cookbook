# DuckLake Catalog Connector

Works with `v2.4+`.

The DuckLake Catalog Connector enables Spice to automatically discover and query all schemas and tables in a [DuckLake](https://ducklake.select/) catalog — an open lakehouse format that stores metadata in a SQLite-compatible database and data in Parquet files.

## Prerequisites

- Spice v2.4 or later is installed (see the [Getting Started](https://docs.spiceai.org/getting-started) documentation). Check the version with `spice version`: the DuckDB version to install depends on it.
- **Spice v2.4.x** embeds DuckDB 1.4.4, so install only the DuckDB CLI, pinned to v1.4.4:

  ```bash
  curl https://install.duckdb.org | DUCKDB_VERSION=1.4.4 sh
  export PATH="$HOME/.duckdb/cli/1.4.4:$PATH"
  duckdb --version
  ```

  ```text
  v1.4.4 (Andium) 6ddac802ff
  ```

  Spice v2.4.x cannot read a catalog created by a newer DuckDB CLI. The catalog fails to load in Step 4 with `Trying to read a database file with version number …, but we can only read versions between 64 and 67`. Skip the driver manifest in Step 4 too, because v2.4.x does not use it.
- **Spice v2.5 and later** load DuckDB **v2.0.1**, installed in two parts: the DuckDB CLI, to create a DuckLake catalog, and the DuckDB shared library (`libduckdb`), which Spice loads to read and write DuckLake tables. DuckDB's install script installs both:

  ```bash
  curl https://install.duckdb.org | DUCKDB_VERSION=2.0.1 DUCKDB_INSTALL=cli,shared sh
  ```

  The script installs the CLI to `~/.duckdb/cli/2.0.1/` and the library under `~/.duckdb/lib/2.0.1/`. Add the CLI to your `PATH`, and verify the version before running Step 2:

  ```bash
  export PATH="$HOME/.duckdb/cli/2.0.1:$PATH"
  duckdb --version
  ```

  ```text
  v2.0.1 (Cyanoptera) 8d78114e90
  ```

  Spice requires DuckDB 1.5.2 or later. Use the same DuckDB version for the CLI and the library: a catalog created by a newer DuckDB release may not be readable by an older library.

## Step 1. Create a new directory and initialize a Spicepod

```bash
mkdir ducklake-catalog-recipe
cd ducklake-catalog-recipe
spice init
```

> The cookbook's `catalogs/ducklake/` directory ships no catalog data — the DuckLake
> catalog and its Parquet files are generated locally in Step 2, and a `.gitignore`
> here keeps them out of the repo.

## Step 2. Create a DuckLake catalog with sample data

Open DuckDB and create a DuckLake catalog with TPC-H sample data:

```bash
duckdb
```

Install and load the DuckLake and TPC-H extensions, then create a catalog and populate it:

```sql
INSTALL ducklake;
LOAD ducklake;
INSTALL tpch;
LOAD tpch;

-- Generate TPC-H data in-memory (scale factor 0.01 for a quick demo)
CALL dbgen(sf = 0.01);

-- Create a DuckLake catalog with local metadata storage
ATTACH 'ducklake:metadata.ducklake' AS my_lakehouse;

-- Copy tables into DuckLake
CREATE TABLE my_lakehouse.main.customer AS SELECT * FROM customer;
CREATE TABLE my_lakehouse.main.lineitem AS SELECT * FROM lineitem;
CREATE TABLE my_lakehouse.main.nation AS SELECT * FROM nation;
CREATE TABLE my_lakehouse.main.orders AS SELECT * FROM orders;
CREATE TABLE my_lakehouse.main.part AS SELECT * FROM part;
CREATE TABLE my_lakehouse.main.partsupp AS SELECT * FROM partsupp;
CREATE TABLE my_lakehouse.main.region AS SELECT * FROM region;
CREATE TABLE my_lakehouse.main.supplier AS SELECT * FROM supplier;
```

Verify the tables were created. `SHOW ALL TABLES` lists only the in-memory `dbgen`
tables, so switch to the DuckLake catalog first:

```sql
USE my_lakehouse.main;
SHOW TABLES;
```

```text
┌──────────┐
│   name   │
│ varchar  │
├──────────┤
│ customer │
│ lineitem │
│ nation   │
│ orders   │
│ part     │
│ partsupp │
│ region   │
│ supplier │
└──────────┘
```

Exit DuckDB:

```sql
.exit
```

## Step 3. Configure the DuckLake Catalog Connector in your Spicepod

Edit `spicepod.yaml` to add the DuckLake catalog:

```yaml
version: v1
kind: Spicepod
name: ducklake-catalog-recipe

catalogs:
  - from: ducklake:metadata.ducklake
    name: my_lakehouse
```

## Step 4. Start the Spice runtime

On Spice v2.4.x, skip the driver manifest below and run `spice run`: v2.4.x uses its embedded DuckDB.

On Spice v2.5 and later, tell Spice where the DuckDB library is. Spice finds it through a driver manifest: a small file named `duckdb.toml` that holds the path to the library. Create the manifest, and point `ADBC_DRIVER_PATH` at its directory:

```bash
mkdir -p adbc-drivers
cat > adbc-drivers/duckdb.toml <<EOF
[Driver]
shared = "$(find ~/.duckdb/lib/2.0.1 -name "libduckdb.so" -o -name "libduckdb.dylib")"
entrypoint = "duckdb_adbc_init"
EOF
export ADBC_DRIVER_PATH="$PWD/adbc-drivers"
```

`ADBC_DRIVER_PATH` applies to the terminal it is set in, so start Spice from this terminal:

```bash
spice run
```

Observe that Spice discovers all schemas and tables:

```bash
2026-03-02T10:00:00.000000Z  INFO runtime::init::catalog: Registering catalog 'my_lakehouse' for ducklake
2026-03-02T10:00:00.500000Z  INFO runtime::init::catalog: Registered catalog 'my_lakehouse' with 1 schema and 8 tables
```

When Spice cannot find the DuckDB library, the catalog fails to load with the error below. Check that `adbc-drivers/duckdb.toml` holds the path to an existing library file and that `ADBC_DRIVER_PATH` is set in the terminal running `spice run`:

```bash
ERROR runtime::init::catalog: Failed to initialize catalog connector: Failed to setup the catalog my_lakehouse (ducklake). Failed to load the installed DuckDB library. Install libduckdb on the system library path or register the 'duckdb' ADBC driver manifest. For details, visit: https://spiceai.org/docs/components/data-connectors/ducklake: Failed to load ADBC driver 'duckdb': NotFound: Driver not found: duckdb (sqlstate: 00000, vendor_code: 0)
```

## Step 5. Query the DuckLake catalog

In a new terminal, start the Spice SQL REPL:

```bash
spice sql
```

List all discovered tables:

```sql
SHOW TABLES;
```

```text
+---------------+--------------+--------------+------------+
| table_catalog | table_schema |  table_name  | table_type |
|    varchar    |    varchar   |    varchar   |   varchar  |
+---------------+--------------+--------------+------------+
| my_lakehouse  | main         | nation       | BASE TABLE |
| my_lakehouse  | main         | part         | BASE TABLE |
| my_lakehouse  | main         | region       | BASE TABLE |
| my_lakehouse  | main         | customer     | BASE TABLE |
| my_lakehouse  | main         | supplier     | BASE TABLE |
| my_lakehouse  | main         | partsupp     | BASE TABLE |
| my_lakehouse  | main         | orders       | BASE TABLE |
| my_lakehouse  | main         | lineitem     | BASE TABLE |
| spice         | runtime      | task_history | BASE TABLE |
+---------------+--------------+--------------+------------+

Time: 0.001033208 seconds. 9 rows.
```

`SHOW TABLES` reflects registration order, which varies between runs. It takes no
`ORDER BY` — query `information_schema.tables` when you need a stable listing:

```sql
SELECT table_catalog, table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_catalog = 'my_lakehouse' AND table_schema = 'main'
ORDER BY table_name;
```

Query the customer table:

```sql
SELECT c_custkey, c_name, c_mktsegment, c_acctbal
FROM my_lakehouse.main.customer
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

Time: 0.022599292 seconds. 5 rows.
```

Run a cross-table query:

```sql
SELECT n.n_name AS nation, COUNT(*) AS num_customers, ROUND(AVG(c.c_acctbal), 2) AS avg_balance
FROM my_lakehouse.main.customer c
JOIN my_lakehouse.main.nation n ON c.c_nationkey = n.n_nationkey
GROUP BY n.n_name
ORDER BY num_customers DESC, nation
LIMIT 5;
```

```text
+---------+---------------+---------------+
|  nation | num_customers |  avg_balance  |
| varchar |     int64     | decimal(19,2) |
+---------+---------------+---------------+
| IRAN    | 72            | 4206.76       |
| MOROCCO | 72            | 5484.47       |
| CANADA  | 69            | 4116.12       |
| BRAZIL  | 68            | 3635.30       |
| JAPAN   | 67            | 4962.46       |
+---------+---------------+---------------+

Time: 0.010695833 seconds. 5 rows.
```

Several nations tie on `num_customers`, so `nation` is added as a tie-break to make
the ordering deterministic.

`c_acctbal` is a `decimal(15,2)` column, so `AVG` and `ROUND` return a decimal
rather than a float. `ROUND(..., 2)` reduces the scale to 2, so the values print as
`decimal(19,2)`.

## Step 6. Enable read-write access (optional)

To enable write operations, update the catalog configuration with `access: read_write`:

```yaml
version: v1
kind: Spicepod
name: ducklake-catalog-recipe

catalogs:
  - from: ducklake:metadata.ducklake
    name: my_lakehouse
    access: read_write
```

Restart Spice (on v2.5 and later, in the terminal where `ADBC_DRIVER_PATH` is set), and insert data:

```bash
spice run
```

Spice v2.5 and later log two warnings, and v2.4.x logs only the second: any local process can write to the catalog until [API key authentication](https://spiceai.org/docs/api/auth) is configured, and catalog write access is a preview feature:

```bash
2026-03-02T10:00:00.000000Z  WARN spiced: `runtime.auth` is not configured, so any process on this machine can modify catalog 'my_lakehouse' (`access: read_write`). Configure `runtime.auth` with a read-write API key, or restrict network access to authorized callers. See https://spiceai.org/docs/api/auth
2026-03-02T10:00:00.500000Z  WARN runtime::datafusion: Access mode 'read_write' is enabled for catalog my_lakehouse. This feature is currently in preview.
```

```bash
spice sql
```

```sql
INSERT INTO my_lakehouse.main.region (r_regionkey, r_name, r_comment)
VALUES (5, 'ANTARCTICA', 'A cold and remote region');
```

```text
+--------+
|  count |
| uint64 |
+--------+
| 1      |
+--------+

Time: 0.023055792 seconds. 1 rows.
```

Verify the insert:

```sql
SELECT * FROM my_lakehouse.main.region ORDER BY r_regionkey;
```

## Using the DuckLake Data Connector

Instead of the catalog connector (which auto-discovers all tables), you can connect to specific tables using the DuckLake data connector:

```yaml
version: v1
kind: Spicepod
name: ducklake-data-connector-recipe

datasets:
  - from: ducklake:customer
    name: customer
    params:
      ducklake_connection_string: metadata.ducklake
  - from: ducklake:orders
    name: orders
    params:
      ducklake_connection_string: metadata.ducklake
```

This is useful when you only need specific tables or want to configure each dataset independently (e.g., with different acceleration settings).

Run this Spicepod from the directory where you created the catalog in Step 2. On v2.5 and later, run it in a terminal where `ADBC_DRIVER_PATH` is set as in Step 4. The catalog was created with a relative path (`ATTACH 'ducklake:metadata.ducklake'`), so DuckLake records its data files as relative paths (`metadata.ducklake.files/...`) and resolves them against the directory Spice runs in. From another directory, every query fails with `Cannot open file "metadata.ducklake.files/..."`, even when `ducklake_connection_string` is an absolute path. To use the catalog from anywhere, create it with an absolute data path, for example `ATTACH 'ducklake:/abs/path/metadata.ducklake' AS my_lakehouse (DATA_PATH '/abs/path/data/');`.

## Using with Cloud Storage (S3)

DuckLake supports storing metadata and data on cloud storage. To use S3:

1. Ensure AWS credentials are available via environment variables, `~/.aws/credentials`, or an IAM instance profile.

2. Create a DuckLake catalog on S3 (via DuckDB CLI):

```sql
ATTACH 'ducklake:s3://my-bucket/lakehouse/metadata.ducklake' AS cloud_lakehouse;
```

3. Configure the Spice catalog:

```yaml
catalogs:
  - from: ducklake:s3://my-bucket/lakehouse/metadata.ducklake
    name: cloud_lakehouse
```

## Learn more

- [DuckLake website](https://ducklake.select/)
- [DuckLake Catalog Connector documentation](https://spiceai.org/docs/components/catalogs/ducklake)
- [DuckLake Data Connector documentation](https://spiceai.org/docs/components/data-connectors/ducklake)
- For using `spice sql`, see the [CLI reference](https://docs.spiceai.org/cli/reference/sql).
