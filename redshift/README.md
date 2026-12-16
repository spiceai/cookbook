# Amazon Redshift

Works with `v2.5+`

This guide demonstrates how to use Spice to read and write TPC-H data with Amazon Redshift, a PostgreSQL-compatible columnar OLAP database.

> TPC-H is a decision support benchmark. It consists of a suite of business-oriented ad hoc queries and concurrent data modifications. The queries and the data populating the database have been chosen to have broad industry-wide relevance. This benchmark illustrates decision support systems that examine large volumes of data, execute queries with a high degree of complexity, and give answers to critical business questions.
>
> - [TPC Benchmark™ H (TPC-H)](https://www.tpc.org/tpch/)

## Prerequisites

- [Spice](https://spiceai.org/docs/installation) v2.5 or later.
- The [AWS CLI](https://aws.amazon.com/cli/), with credentials that can create CloudFormation stacks, Redshift clusters, VPCs, and EC2 security groups.
- `psql`, the PostgreSQL command-line client.

## **Step 1.** Create a Redshift cluster

Set the AWS region for the cluster. The commands in this guide use it:

```bash
export AWS_REGION=us-west-2
```

Set a master password. It must have 8 to 64 characters, with at least one uppercase letter, one lowercase letter, and one number. Use single quotes, so that the shell does not change characters such as `$`:

```bash
export PG_PASS='<your-password>'
```

A Redshift cluster can be deployed using the AWS console or CLI. The following example demonstrates deployment using the AWS CLI:

```bash
aws cloudformation create-stack \
  --stack-name redshift-tpc \
  --region $AWS_REGION \
  --template-body file://cloudformation.yaml \
  --capabilities CAPABILITY_IAM \
  --parameters ParameterKey=MasterUsername,ParameterValue=admin \
               ParameterKey=MasterUserPassword,ParameterValue="$PG_PASS" \
               ParameterKey=DatabaseName,ParameterValue=dev

aws cloudformation wait stack-create-complete --stack-name redshift-tpc --region $AWS_REGION
```

The stack takes about 3 minutes to create.

## Step 2: Configure connection credentials

Get the endpoint address of the cluster:

```bash
export PG_HOST=$(aws cloudformation describe-stacks --stack-name redshift-tpc \
  --region $AWS_REGION \
  --query "Stacks[0].Outputs[?OutputKey=='RedshiftClusterEndpoint'].OutputValue" \
  --output text)
```

Write the endpoint and the master credentials to the `.env` file in **both** the `write/` and `read/` directories. The password is single-quoted, so that Spice reads it literally:

```bash
for d in write read; do
  printf "PG_HOST=%s\nPG_USER=admin\nPG_PASS='%s'\n" "$PG_HOST" "$PG_PASS" > $d/.env
done
```

> The spicepods resolve these values via `${secrets:PG_HOST}`, `${secrets:PG_USER}`, and `${secrets:PG_PASS}`; the database (`dev`) and port (`5439`) are already set in `spicepod.yaml`. The committed `.env` files ship with placeholder values (`foo`/`bar`/`baz`) that must be replaced before running Spice.

## Step 3: Writing Data into Redshift

The `write` spicepod declares each TPC-H table two times:

- `<table>` reads the TPC-H parquet files from S3.
- `redshift_<table>` is the table in Redshift. `access: read_write` lets Spice write to it with `INSERT INTO`.

```yaml
  - from: s3://spice-datasets-gjezag77s0hu/tpch/lineitem/
    name: lineitem
    params:
      file_format: parquet

  - from: postgres:public.lineitem
    name: redshift_lineitem
    access: read_write
    params:
      pg_host: ${secrets:PG_HOST}
      pg_port: 5439
      ...
```

Spice writes into tables that already exist. Create the 8 TPC-H tables in Redshift with `write/tpch.sql`:

```bash
PGPASSWORD="$PG_PASS" psql -h "$PG_HOST" -p 5439 -U admin dev -f write/tpch.sql
```

```bash
CREATE TABLE
CREATE TABLE
CREATE TABLE
CREATE TABLE
CREATE TABLE
CREATE TABLE
CREATE TABLE
CREATE TABLE
```

Navigate to the `write` directory and start Spice:

```bash
cd write
spice run
```

You should see output similar to the following in your terminal window:

```bash
2026-12-16T23:10:03.830411Z  INFO spiced: Starting runtime v2.5.0-rc.1+models (031f377f46)
2026-12-16T23:10:03.955259Z  WARN spiced: `runtime.auth` is not configured, so any process on this machine can modify dataset 'redshift_customer' (`access: read_write`), ...
2026-12-16T23:10:07.731915Z  INFO runtime::init::dataset: Dataset nation registered (s3://spice-datasets-gjezag77s0hu/tpch/nation/), results cache enabled. duration_ms=1
2026-12-16T23:10:07.735420Z  INFO runtime::init::dataset: Dataset region registered (s3://spice-datasets-gjezag77s0hu/tpch/region/), results cache enabled. duration_ms=0
...
2026-12-16T23:10:55.661112Z  WARN runtime::datafusion: Access mode 'read_write' is enabled for dataset redshift_lineitem. This feature is currently in preview.
2026-12-16T23:10:55.663581Z  INFO runtime::init::dataset: Dataset redshift_lineitem registered (postgres:public.lineitem), results cache enabled. duration_ms=1522
...
2026-12-16T23:11:27.068515Z  INFO runtime: All components are loaded. Spice runtime is ready!
```

The `runtime.auth` warning is expected for this local demo. Before you expose a runtime with `read_write` datasets on a network, configure [authentication](https://spiceai.org/docs/api/auth).

In a different terminal, in the `write` directory, copy 1,000 rows of each table (all rows of `region` and `nation`) from S3 into Redshift:

```bash
spice sql < insert.sql
```

Each `INSERT` returns the number of rows that Spice wrote:

```bash
+--------+
|  count |
| uint64 |
+--------+
| 5      |
+--------+
...
+--------+
|  count |
| uint64 |
+--------+
| 1000   |
+--------+
```

Validate that the tables in Redshift contain the rows:

```bash
PGPASSWORD="$PG_PASS" psql -h "$PG_HOST" -p 5439 -U admin dev -c "select count(*) from lineitem;"
```

```bash
 count
-------
  1000
(1 row)
```

Stop Spice with `Ctrl+C` before you continue.

## Step 4: Reading Data from Redshift

To read data from Redshift, navigate to the `read` directory and start Spice:

```bash
cd read
spice run
```

You should see output similar to the following in your terminal window:

```bash
2026-12-16T23:12:50.920120Z  INFO spiced: Starting runtime v2.5.0-rc.1+models (031f377f46)
2026-12-16T23:12:55.586834Z  INFO runtime::init::dataset: Dataset supplier registered (postgres:public.supplier), acceleration (cayenne), results cache enabled. duration_ms=13
2026-12-16T23:12:55.762970Z  INFO runtime::init::dataset: Dataset customer registered (postgres:public.customer), acceleration (cayenne), results cache enabled. duration_ms=6
2026-12-16T23:12:55.818949Z  INFO runtime::init::dataset: Dataset lineitem registered (postgres:public.lineitem), acceleration (cayenne), results cache enabled. duration_ms=4
2026-12-16T23:12:55.917507Z  INFO runtime::init::dataset: Dataset partsupp registered (postgres:public.partsupp), acceleration (cayenne), results cache enabled. duration_ms=4
2026-12-16T23:12:56.248629Z  INFO runtime::init::dataset: Dataset nation registered (postgres:public.nation), acceleration (cayenne), results cache enabled. duration_ms=3
2026-12-16T23:12:56.286151Z  INFO runtime::init::dataset: Dataset part registered (postgres:public.part), acceleration (cayenne), results cache enabled. duration_ms=5
2026-12-16T23:12:56.582070Z  INFO runtime::init::dataset: Dataset region registered (postgres:public.region), acceleration (cayenne), results cache enabled. duration_ms=43
2026-12-16T23:12:56.643501Z  INFO runtime::init::dataset: Dataset orders registered (postgres:public.orders), acceleration (cayenne), results cache enabled. duration_ms=5
2026-12-16T23:12:56.793585Z  INFO runtime_table::accelerated::refresh_task: Loaded 1,000 rows (183.17 kiB) for dataset customer in 1s 30ms.
2026-12-16T23:12:56.807413Z  INFO runtime_table::accelerated::refresh_task: Loaded 1,000 rows (168.69 kiB) for dataset lineitem in 987ms.
2026-12-16T23:12:56.816759Z  INFO runtime_table::accelerated::refresh_task: Loaded 1,000 rows (160.41 kiB) for dataset supplier in 1s 225ms.
2026-12-16T23:12:56.831813Z  INFO runtime_table::accelerated::refresh_task: Loaded 25 rows (2.38 kiB) for dataset nation in 581ms.
2026-12-16T23:12:56.908349Z  INFO runtime_table::accelerated::refresh_task: Loaded 1,000 rows (163.79 kiB) for dataset partsupp in 989ms.
2026-12-16T23:12:57.288988Z  INFO runtime_table::accelerated::refresh_task: Loaded 5 rows (432.00 B) for dataset region in 705ms.
2026-12-16T23:12:57.563560Z  INFO runtime_table::accelerated::refresh_task: Loaded 1,000 rows (144.95 kiB) for dataset part in 1s 276ms.
2026-12-16T23:12:57.847623Z  INFO runtime_table::accelerated::refresh_task: Loaded 1,000 rows (125.32 kiB) for dataset orders in 1s 202ms.
2026-12-16T23:12:57.864261Z  INFO runtime: All components are loaded. Spice runtime is ready!
```

Validate that the correct tables have been made:

```sql
spice sql
sql> show tables;
+---------------+--------------+--------------+------------+
| table_catalog | table_schema |  table_name  | table_type |
|    varchar    |    varchar   |    varchar   |   varchar  |
+---------------+--------------+--------------+------------+
| spice         | runtime      | metrics      | BASE TABLE |
| spice         | runtime      | task_history | BASE TABLE |
| spice         | public       | partsupp     | BASE TABLE |
| spice         | public       | lineitem     | BASE TABLE |
| spice         | public       | orders       | BASE TABLE |
| spice         | public       | region       | BASE TABLE |
| spice         | public       | supplier     | BASE TABLE |
| spice         | public       | part         | BASE TABLE |
| spice         | public       | customer     | BASE TABLE |
| spice         | public       | nation       | BASE TABLE |
+---------------+--------------+--------------+------------+
```

To validate the schema of `lineitem`, use the `describe` command:

```sql
sql> describe lineitem;
+--------------+-----------------+-------------------+-------------+
| table_schema |   column_name   |     data_type     | is_nullable |
|    varchar   |     varchar     |      varchar      |   varchar   |
+--------------+-----------------+-------------------+-------------+
| public       | l_orderkey      | Int64             | YES         |
| public       | l_partkey       | Int64             | YES         |
| public       | l_suppkey       | Int64             | YES         |
| public       | l_linenumber    | Int64             | YES         |
| public       | l_quantity      | Decimal128(15, 2) | YES         |
| public       | l_extendedprice | Decimal128(15, 2) | YES         |
| public       | l_discount      | Decimal128(15, 2) | YES         |
| public       | l_tax           | Decimal128(15, 2) | YES         |
| public       | l_returnflag    | Utf8              | YES         |
| public       | l_linestatus    | Utf8              | YES         |
| public       | l_shipdate      | Date32            | YES         |
| public       | l_commitdate    | Date32            | YES         |
| public       | l_receiptdate   | Date32            | YES         |
| public       | l_shipinstruct  | Utf8              | YES         |
| public       | l_shipmode      | Utf8              | YES         |
| public       | l_comment       | Utf8              | YES         |
+--------------+-----------------+-------------------+-------------+
```

Run the _Pricing Summary Report Query (Q1)_ to validate data. Q1 is defined in the
[TPC Benchmark H Standard Specification](https://www.tpc.org/tpc_documents_current_versions/pdf/tpc-h_v2.17.1.pdf).

> **Your numbers can differ.** `insert.sql` copies `LIMIT 1000` rows with no `ORDER BY`,
> so which 1,000 rows go into Redshift is not guaranteed. The aggregates below are one
> run's result, not a fixed expected answer, and not the TPC-H specification's answer
> (those are defined over the full SF1 dataset). To check the result, run the same query
> on Redshift with `psql`: the two results must be the same.

```sql
select
        l_returnflag,
        l_linestatus,
        sum(l_quantity) as sum_qty,
        sum(l_extendedprice) as sum_base_price,
        sum(l_extendedprice * (1 - l_discount)) as sum_disc_price,
        sum(l_extendedprice * (1 - l_discount) * (1 + l_tax)) as sum_charge,
        avg(l_quantity) as avg_qty,
        avg(l_extendedprice) as avg_price,
        avg(l_discount) as avg_disc,
        count(*) as count_order
from
        "lineitem"
where
        l_shipdate <= date '1998-12-01' - interval '110' day
group by
        l_returnflag,
        l_linestatus
order by
        l_returnflag,
        l_linestatus
limit 2
;
```

```sql
+--------------+--------------+---------------+----------------+----------------+----------------+---------------+---------------+---------------+-------------+
| l_returnflag | l_linestatus |    sum_qty    | sum_base_price | sum_disc_price |   sum_charge   |    avg_qty    |   avg_price   |    avg_disc   | count_order |
|    varchar   |    varchar   | decimal(25,2) |  decimal(25,2) |  decimal(38,4) |  decimal(38,6) | decimal(19,6) | decimal(19,6) | decimal(19,6) |    int64    |
+--------------+--------------+---------------+----------------+----------------+----------------+---------------+---------------+---------------+-------------+
| A            | F            | 6300.00       | 9342345.44     | 8862224.1898   | 9208414.603853 | 25.403225     | 37670.747741  | 0.050927      | 248         |
| N            | F            | 236.00        | 328902.92      | 311434.2928    | 325818.003052  | 21.454545     | 29900.265454  | 0.041818      | 11          |
+--------------+--------------+---------------+----------------+----------------+----------------+---------------+---------------+---------------+-------------+
```

## Step 5: Tearing Down Infrastructure

To delete the Redshift cluster, delete the stack and wait until the deletion is complete:

```bash
aws cloudformation delete-stack --stack-name redshift-tpc --region $AWS_REGION
aws cloudformation wait stack-delete-complete --stack-name redshift-tpc --region $AWS_REGION
```
