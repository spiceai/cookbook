# Oracle Catalog Connector

Works with `v2.4+`.

The Oracle Catalog Connector finds the tables and views in an Oracle database, so you can query them without listing each one in your Spicepod. In Oracle, each schema belongs to a database user and has that user's name.

This recipe starts Oracle Database Free in Docker with three small schemas, `SALES`, `HR`, and `STAGING`. Spice signs in as a user that can only read them, and the Spicepod chooses which tables to register.

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) is installed.
- Spice v2.4 or later is installed (see the [Getting Started](https://spiceai.org/docs/getting-started) documentation).
- The Oracle Instant Client, the library that Spice uses to connect to Oracle, is installed:

  - **Linux (x86-64), Ubuntu 24.04 or later:**

    ```bash
    sudo apt-get update
    sudo apt-get install -y libaio1t64 unzip
    mkdir -p ~/oracle
    curl -fL -o ~/oracle/client.zip https://download.oracle.com/otn_software/linux/instantclient/2326400/instantclient-basic-linux.x64-23.26.4.0.0.zip
    unzip -q ~/oracle/client.zip -d ~/oracle
    ln -s /usr/lib/x86_64-linux-gnu/libaio.so.1t64 ~/oracle/instantclient_23_26/libaio.so.1
    ```

  - **macOS (Apple silicon):** follow [macOS (Apple silicon) client setup](../../oracle/README.md#macos-apple-silicon-client-setup) in the Oracle Data Connector recipe.
  - **Other platforms:** see [Oracle's installation guide](https://oracle.github.io/odpi/doc/installation.html).

## Step 1. Start the Oracle database

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/catalogs/oracle
docker compose up --wait -d
```

The command returns when the database is ready, which takes about a minute after the image (about 1.2 GB) is downloaded. On its first start, the database runs [`oracle-init/create-schemas.sql`](./oracle-init/create-schemas.sql), which creates:

| Schema    | Tables and views                         |
| --------- | ---------------------------------------- |
| `SALES`   | `CUSTOMERS`, `ORDERS`, `MONTHLY_REVENUE` |
| `HR`      | `EMPLOYEES`, `EMPLOYEE_SALARIES`         |
| `STAGING` | `ORDERS_IMPORT`                          |

It also creates the user `spice_reader`, which can read all six and change none of them.

## Step 2. Configure credentials

Copy the example credentials to a `.env` file, which Spice reads when it starts:

```bash
cp .env.example .env
```

## Step 3. Review the Oracle Catalog Connector in `spicepod.yaml`

```yaml
version: v1
kind: Spicepod
name: oracle-catalog-recipe

catalogs:
  - from: oracle
    name: ora
    include:
      - 'SALES.*'
      - 'HR.*'
    exclude:
      - '*.EMPLOYEE_SALARIES'
    params:
      oracle_host: localhost
      oracle_port: '15212'
      oracle_service_name: FREEPDB1
      oracle_username: ${secrets:ORACLE_USER}
      oracle_password: ${secrets:ORACLE_PASS}
```

- `include` and `exclude` choose the tables, as `<SCHEMA>.<TABLE>` patterns. `exclude` wins when both match.
- The patterns are case-sensitive. Oracle stores a name in upper case unless it was created in quotes, so write `SALES.*`, not `sales.*`.

## Step 4. Start the Spice runtime

On Linux, tell Spice where the Oracle Instant Client is:

```bash
LD_LIBRARY_PATH=~/oracle/instantclient_23_26 spice run
```

On macOS, set `DYLD_LIBRARY_PATH` instead, as the client setup shows.

Observe that Spice finds the tables. `spice_reader` can read six, and the catalog registers four of them:

```text
2026-12-29T01:28:17.041689Z  INFO runtime::init::catalog: Registering catalog 'ora' for oracle
2026-12-29T01:28:17.840585Z  INFO runtime::init::catalog: Registered catalog 'ora' with 2 schemas and 4 tables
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
+---------------+--------------+-----------------+------------+
| table_catalog | table_schema |    table_name   | table_type |
|    varchar    |    varchar   |     varchar     |   varchar  |
+---------------+--------------+-----------------+------------+
| spice         | runtime      | task_history    | BASE TABLE |
| ora           | HR           | EMPLOYEES       | BASE TABLE |
| ora           | SALES        | CUSTOMERS       | BASE TABLE |
| ora           | SALES        | ORDERS          | BASE TABLE |
| ora           | SALES        | MONTHLY_REVENUE | BASE TABLE |
+---------------+--------------+-----------------+------------+

Time: 0.001975634 seconds. 5 rows.
```

`STAGING.ORDERS_IMPORT` is missing because `include` does not match it, and `HR.EMPLOYEE_SALARIES` because `exclude` does. The order of the rows can vary.

Query a table by its three-part name, `<catalog>.<schema>.<table>`. Spice reads a name without quotes as lower case, so put the upper-case names in double quotes:

```sql
SELECT "CUSTOMER_ID", "NAME", "EMPLOYEE_ID" FROM ora."SALES"."CUSTOMERS" ORDER BY "CUSTOMER_ID";
```

```text
+-------------+-----------+-------------+
| CUSTOMER_ID |    NAME   | EMPLOYEE_ID |
|    int64    |  varchar  |    int64    |
+-------------+-----------+-------------+
| 10          | Northwind | 1           |
| 11          | Contoso   | 2           |
| 12          | Fabrikam  | 2           |
| 13          | Tailspin  | 3           |
+-------------+-----------+-------------+

Time: 0.231001257 seconds. 4 rows.
```

Join tables from both schemas to find the revenue of each salesperson:

```sql
SELECT e."FULL_NAME", e."REGION", COUNT(*) AS orders, SUM(o."AMOUNT") AS revenue
FROM ora."SALES"."ORDERS" o
JOIN ora."SALES"."CUSTOMERS" c ON c."CUSTOMER_ID" = o."CUSTOMER_ID"
JOIN ora."HR"."EMPLOYEES" e ON e."EMPLOYEE_ID" = c."EMPLOYEE_ID"
GROUP BY e."FULL_NAME", e."REGION"
ORDER BY revenue DESC;
```

```text
+------------+---------+--------+---------------+
|  FULL_NAME |  REGION | orders |    revenue    |
|   varchar  | varchar |  int64 | decimal(22,2) |
+------------+---------+--------+---------------+
| Ben Okafor | AMER    | 3      | 4490.10       |
| Ana Ruiz   | EMEA    | 2      | 2045.75       |
| Chloe Tan  | APAC    | 1      | 99.99         |
+------------+---------+--------+---------------+

Time: 0.242910094 seconds. 3 rows.
```

Views work like tables. `MONTHLY_REVENUE` adds up the orders of each month in Oracle:

```sql
SELECT "MONTH", "REVENUE" FROM ora."SALES"."MONTHLY_REVENUE" ORDER BY "MONTH";
```

```text
+---------------------+---------------+
|        MONTH        |    REVENUE    |
|     timestamp[s]    | decimal(12,2) |
+---------------------+---------------+
| 2026-01-01T00:00:00 | 1510.50       |
| 2026-02-01T00:00:00 | 3595.25       |
| 2026-03-01T00:00:00 | 1530.09       |
+---------------------+---------------+

Time: 0.105513206 seconds. 3 rows.
```

The Oracle `DATE` type also stores a time of day, so Spice returns `MONTH` as a timestamp.

> **Give calculated numbers a precision.** Some Spice releases, v2.4.5 among them, can return wrong digits after the decimal point for a `NUMBER` column that has no precision, such as the result of `SUM` in a view. The view in this recipe avoids that with `CAST(SUM(amount) AS NUMBER(12,2))`.

## Troubleshooting

- **`DPI-1047: Cannot locate a 64-bit Oracle Client library`**: Spice cannot find the Oracle Instant Client. Check the path in Step 4, and set the variable in the same command as `spice run`.
- **`table 'ora.sales.customers' not found`**: the names are not in quotes, so Spice looks for lower-case ones. Write `ora."SALES"."CUSTOMERS"`.
- **The catalog registers fewer tables than you expect** from your own database: the Oracle user sees only the tables it was granted. Sign in to Oracle as that user and run `SELECT owner, table_name FROM all_tables`.

## Step 6. Clean up

Stop Spice with `Ctrl+C`, then remove the database and its data:

```bash
docker compose down --volumes
```

## Learn more

- [Oracle Catalog Connector documentation](https://spiceai.org/docs/components/catalogs/oracle)
- [Oracle Data Connector documentation](https://spiceai.org/docs/components/data-connectors/oracle), including how each Oracle type is read
- [Oracle Data Connector recipe](../../oracle/README.md), which accelerates single tables
