# Accelerated Views

Works with `v1.4.0+`

This recipe demonstrates how to use accelerated [Views](https://spiceai.org/docs/reference/spicepod/views) to pre-calculate and materialize data derived from one or more underlying datasets. By defining views that aggregate, join, or transform source data in advance, you can significantly improve the performance of analytical queries. In this recipe, we will create a locally accelerated view for the [TPC-H Q21 - Suppliers Who Kept Orders Waiting](https://github.com/spiceai/cookbook/tree/trunk/tpc-h) report.

---

## Step 1: Initialize and Start Spice

Run the following commands to initialize and start the Spice runtime:

```bash
spice init accelerated-views
cd accelerated-views
spice run
```

Example output:

```bash
2025-05-18T19:55:04.208627Z  INFO spiced: Starting runtime v2.1.4+models.metal
2025-05-18T19:55:04.720993Z  INFO runtime::init::caching: Initialized sql results cache; max size: 128.00 MiB, item ttl: 1s, hashing algorithm: XXH3, encoding: none
2025-05-18T19:55:04.721098Z  INFO runtime: No datasets or catalogs were configured. If this is unexpected, check the Spicepod configuration.
2025-05-18T19:55:04.721210Z  INFO runtime: All components are loaded. Spice runtime is ready!
2025-05-18T19:55:04.721306Z  INFO runtime::flight: Spice Runtime Flight listening on 127.0.0.1:50051
2025-05-18T19:55:04.823688Z  INFO runtime::http: Spice Runtime HTTP listening on 127.0.0.1:8090
```

## Step 2: Add the TPC-H Benchmark Spicepod

In a separate terminal, in the `accelerated-views` directory, add the `spiceai/tpch` Spicepod:

```bash
spice add spiceai/tpch
```

Example output:

```bash
2026-12-03T07:57:27.921571Z  INFO runtime::init::dataset: Dataset tpch.nation registered (s3://spice-datasets-gjezag77s0hu/tpch/nation/), acceleration (cayenne), results cache enabled.
2026-12-03T07:57:27.923111Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset tpch.nation
2026-12-03T07:57:28.057297Z  INFO runtime::init::dataset: Dataset tpch.region registered (s3://spice-datasets-gjezag77s0hu/tpch/region/), acceleration (cayenne), results cache enabled.
2026-12-03T07:57:28.058456Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset tpch.region
2026-12-03T07:57:28.251012Z  INFO runtime::init::dataset: Dataset tpch.part registered (s3://spice-datasets-gjezag77s0hu/tpch/part/), acceleration (cayenne), results cache enabled.
2026-12-03T07:57:28.252051Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset tpch.part
2026-12-03T07:57:28.259026Z  INFO runtime::init::dataset: Dataset tpch.orders registered (s3://spice-datasets-gjezag77s0hu/tpch/orders/), acceleration (cayenne), results cache enabled.
2026-12-03T07:57:28.260202Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset tpch.orders
2026-12-03T07:57:28.319446Z  INFO runtime::init::dataset: Dataset tpch.supplier registered (s3://spice-datasets-gjezag77s0hu/tpch/supplier/), acceleration (cayenne), results cache enabled.
2026-12-03T07:57:28.320632Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset tpch.supplier
2026-12-03T07:57:28.358556Z  INFO runtime::init::dataset: Dataset tpch.lineitem registered (s3://spice-datasets-gjezag77s0hu/tpch/lineitem/), acceleration (cayenne), results cache enabled.
2026-12-03T07:57:28.359703Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset tpch.lineitem
2026-12-03T07:57:28.385053Z  INFO runtime::init::dataset: Dataset tpch.customer registered (s3://spice-datasets-gjezag77s0hu/tpch/customer/), acceleration (cayenne), results cache enabled.
2026-12-03T07:57:28.386228Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset tpch.customer
2026-12-03T07:57:28.516602Z  INFO runtime::init::dataset: Dataset tpch.partsupp registered (s3://spice-datasets-gjezag77s0hu/tpch/partsupp/), acceleration (cayenne), results cache enabled.
2026-12-03T07:57:28.517766Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset tpch.partsupp
2026-12-03T07:57:28.801511Z  INFO runtime_table::accelerated::refresh_task: Loaded 25 rows (2.59 kiB) for dataset tpch.nation in 878ms.
2026-12-03T07:57:28.847250Z  INFO runtime_table::accelerated::refresh_task: Loaded 5 rows (480.00 B) for dataset tpch.region in 788ms.
2026-12-03T07:57:29.594760Z  INFO runtime_table::accelerated::refresh_task: Loaded 10,000 rows (1.68 MiB) for dataset tpch.supplier in 1s 274ms.
2026-12-03T07:57:31.717948Z  INFO runtime_table::accelerated::refresh_task: Loaded 200,000 rows (32.13 MiB) for dataset tpch.part in 3s 465ms.
2026-12-03T07:57:34.455028Z  INFO runtime_table::accelerated::refresh_task: Loaded 150,000 rows (29.12 MiB) for dataset tpch.customer in 6s 68ms.
2026-12-03T07:57:36.554049Z  INFO runtime_table::accelerated::refresh_task: Loaded 1,500,000 rows (195.86 MiB) for dataset tpch.orders in 8s 293ms.
2026-12-03T07:57:38.640846Z  INFO runtime_table::accelerated::refresh_task: Loaded 800,000 rows (121.78 MiB) for dataset tpch.partsupp in 10s 123ms.
2026-12-03T07:57:39.887951Z  INFO runtime_table::accelerated::refresh_task: Loaded 6,001,215 rows (1011.77 MiB) for dataset tpch.lineitem in 11s 528ms.
```

## Step 3: Create View

Add a view definition representing _TPC-H Q21 - Suppliers Who Kept Orders Waiting_. We enable local acceleration for the view so it stores a locally materialized version of the query results:

```shell
cat <<'EOF' >> spicepod.yaml

views:
  - name: supplier_order_waits
    acceleration:
      enabled: true
      refresh_check_interval: 1h

    sql: |
      SELECT
          s_name,
          n_name AS nation,
          COUNT(*) AS numwait
      FROM
          tpch.supplier,
          tpch.lineitem l1,
          tpch.orders,
          tpch.nation
      WHERE
          s_suppkey = l1.l_suppkey
          AND o_orderkey = l1.l_orderkey
          AND o_orderstatus = 'F'
          AND l1.l_receiptdate > l1.l_commitdate
          AND EXISTS (
              SELECT
                  *
              FROM
                  tpch.lineitem l2
              WHERE
                  l2.l_orderkey = l1.l_orderkey
                  AND l2.l_suppkey <> l1.l_suppkey
          )
          AND NOT EXISTS (
              SELECT
                  *
              FROM
                  tpch.lineitem l3
              WHERE
                  l3.l_orderkey = l1.l_orderkey
                  AND l3.l_suppkey <> l1.l_suppkey
                  AND l3.l_receiptdate > l3.l_commitdate
          )
          AND s_nationkey = n_nationkey
      GROUP BY
          s_name,
          n_name
      ORDER BY
          numwait DESC,
          s_name;
EOF
```

Example output:

```bash
2026-12-03T07:59:40.289298Z  INFO runtime::datafusion: View supplier_order_waits registered, acceleration (cayenne, 3600s refresh).
2026-12-03T07:59:40.290641Z  INFO runtime_table::accelerated::refresh_task: Loading data for view supplier_order_waits
2026-12-03T07:59:40.455409Z  INFO runtime_table::accelerated::refresh_task: Loaded 10,000 rows (479.20 kiB) for view supplier_order_waits in 164ms.
```

## Step 4: Run Queries

Start the Spice SQL REPL:

```bash
spice sql
```

Review view content:

```sql
SELECT * FROM supplier_order_waits LIMIT 5;
```

```console
+--------------------+------------+---------+
|       s_name       |   nation   | numwait |
|       varchar      |   varchar  |  int64  |
+--------------------+------------+---------+
| Supplier#000002340 | INDIA      | 25      |
| Supplier#000003591 | JAPAN      | 24      |
| Supplier#000000014 | MOROCCO    | 23      |
| Supplier#000001915 | JORDAN     | 23      |
| Supplier#000007754 | MOZAMBIQUE | 23      |
+--------------------+------------+---------+
```

Run the _Suppliers Who Kept Orders Waiting Query (Q21)_ directly:

```sql
SELECT
    s_name,
    n_name AS nation,
    COUNT(*) AS numwait
FROM
    tpch.supplier,
    tpch.lineitem l1,
    tpch.orders,
    tpch.nation
WHERE
    s_suppkey = l1.l_suppkey
    AND o_orderkey = l1.l_orderkey
    AND o_orderstatus = 'F'
    AND l1.l_receiptdate > l1.l_commitdate
    AND EXISTS (
        SELECT
            *
        FROM
            tpch.lineitem l2
        WHERE
            l2.l_orderkey = l1.l_orderkey
            AND l2.l_suppkey <> l1.l_suppkey
    )
    AND NOT EXISTS (
        SELECT
            *
        FROM
            tpch.lineitem l3
        WHERE
            l3.l_orderkey = l1.l_orderkey
            AND l3.l_suppkey <> l1.l_suppkey
            AND l3.l_receiptdate > l3.l_commitdate
    )
    AND s_nationkey = n_nationkey
    AND n_name = 'SAUDI ARABIA'
GROUP BY
    s_name,
    n_name
ORDER BY
    numwait DESC,
    s_name
LIMIT 10;
```

Observe the query execution time.

```console
+--------------------+--------------+---------+
|       s_name       |    nation    | numwait |
|       varchar      |    varchar   |  int64  |
+--------------------+--------------+---------+
| Supplier#000002829 | SAUDI ARABIA | 20      |
| Supplier#000005808 | SAUDI ARABIA | 18      |
| Supplier#000000262 | SAUDI ARABIA | 17      |
| Supplier#000000496 | SAUDI ARABIA | 17      |
| Supplier#000002160 | SAUDI ARABIA | 17      |
| Supplier#000002301 | SAUDI ARABIA | 17      |
| Supplier#000002540 | SAUDI ARABIA | 17      |
| Supplier#000003063 | SAUDI ARABIA | 17      |
| Supplier#000005178 | SAUDI ARABIA | 17      |
| Supplier#000008331 | SAUDI ARABIA | 17      |
+--------------------+--------------+---------+

Time: 0.259203917 seconds. 10 rows.
```

Now query the same data using the created view and observe a significant reduction in query execution time, from **0.259203917** to **0.005394292** seconds, due to the result being retrieved from pre-calculated data.

```sql
SELECT * FROM supplier_order_waits WHERE nation = 'SAUDI ARABIA' LIMIT 10;
```

```console
+--------------------+--------------+---------+
|       s_name       |    nation    | numwait |
|       varchar      |    varchar   |  int64  |
+--------------------+--------------+---------+
| Supplier#000002829 | SAUDI ARABIA | 20      |
| Supplier#000005808 | SAUDI ARABIA | 18      |
| Supplier#000000262 | SAUDI ARABIA | 17      |
| Supplier#000000496 | SAUDI ARABIA | 17      |
| Supplier#000002160 | SAUDI ARABIA | 17      |
| Supplier#000002301 | SAUDI ARABIA | 17      |
| Supplier#000002540 | SAUDI ARABIA | 17      |
| Supplier#000003063 | SAUDI ARABIA | 17      |
| Supplier#000005178 | SAUDI ARABIA | 17      |
| Supplier#000008331 | SAUDI ARABIA | 17      |
+--------------------+--------------+---------+

Time: 0.005394292 seconds. 10 rows.
```

## Step 5 (optional): Refresh on a defined schedule

Accelerated views support refreshing on a cron schedule.

Stop the Spice Runtime, then update the spicepod to remove the `acceleration.refresh_check_interval` from the view.

Define a new `acceleration.refresh_cron` for the view with a value of `* * * * *` to refresh every minute.

Example view spicepod:

```yaml
views:
  - name: supplier_order_waits
    acceleration:
      enabled: true
      refresh_cron: "* * * * *"

    sql: |
      ... # unchanged
```

Start the Spice Runtime, and observe scheduled refreshes:

```bash
spice run
```

Example output:

```bash
2026-12-03T08:00:02.200382Z  INFO runtime::datafusion: View supplier_order_waits registered, acceleration (cayenne).
2026-12-03T08:00:02.201609Z  INFO runtime_table::accelerated::refresh_task: Loading data for view supplier_order_waits
2026-12-03T08:00:02.362609Z  INFO runtime_table::accelerated::refresh_task: Loaded 10,000 rows (479.20 kiB) for view supplier_order_waits in 161ms.
2026-12-03T08:01:00.366214Z  INFO runtime_table::accelerated::refresh_task: Loading data for view supplier_order_waits
2026-12-03T08:01:00.541539Z  INFO runtime_table::accelerated::refresh_task: Loaded 10,000 rows (479.20 kiB) for view supplier_order_waits in 175ms.
```

## Additional Resources

- [Views Documentation](https://spiceai.org/docs/reference/spicepod/views)
