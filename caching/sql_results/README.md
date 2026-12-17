# In-Memory Results Caching

Works with `v2.0+`

> Spice.ai OSS supports in-memory caching of query results to improve performance for bursts of requests and non-accelerated results, such as refresh data returned [on zero results](https://docs.spiceai.org/features/data-acceleration/data-refresh#behavior-on-zero-results).
>
> [Spice.ai OSS Docs: Results Caching](https://docs.spiceai.org/features/caching)

This recipe demonstrates using [TPC-H Benchmark Sample Data](https://github.com/spiceai/cookbook/tree/trunk/tpc-h) with in-memory caching to boost query performance.

---

## Step 1: Initialize and Start Spice

Run the following commands to initialize and start the Spice runtime:

```bash
spice init cache-recipe
cd cache-recipe
spice run
```

## Step 2: Add the TPC-H Benchmark Spicepod

In a separate terminal, navigate to the `cache-recipe` directory and add the `spiceai/tpch` Spicepod:

```bash
cd cache-recipe
spice add spiceai/tpch
```

Observe the Spice runtime terminal for cache initialization. Example output:

```bash
2026-12-07T10:09:03.762135Z  INFO runtime::init::caching: Initialized sql results cache; max size: 128.00 MiB, item ttl: 1s, hashing algorithm: XXH3, encoding: none
2026-12-07T10:09:10.354899Z  INFO runtime::init::dataset: Dataset tpch.region registered (s3://spice-datasets-gjezag77s0hu/tpch/region/), acceleration (cayenne), results cache enabled. duration_ms=2
2026-12-07T10:09:10.385126Z  INFO runtime::init::dataset: Dataset tpch.nation registered (s3://spice-datasets-gjezag77s0hu/tpch/nation/), acceleration (cayenne), results cache enabled. duration_ms=56
2026-12-07T10:09:10.650887Z  INFO runtime::init::dataset: Dataset tpch.supplier registered (s3://spice-datasets-gjezag77s0hu/tpch/supplier/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:10.677125Z  INFO runtime::init::dataset: Dataset tpch.orders registered (s3://spice-datasets-gjezag77s0hu/tpch/orders/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:10.706806Z  INFO runtime::init::dataset: Dataset tpch.partsupp registered (s3://spice-datasets-gjezag77s0hu/tpch/partsupp/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:10.715069Z  INFO runtime::init::dataset: Dataset tpch.part registered (s3://spice-datasets-gjezag77s0hu/tpch/part/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:10.752093Z  INFO runtime::init::dataset: Dataset tpch.customer registered (s3://spice-datasets-gjezag77s0hu/tpch/customer/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:10.822118Z  INFO runtime::init::dataset: Dataset tpch.lineitem registered (s3://spice-datasets-gjezag77s0hu/tpch/lineitem/), acceleration (cayenne), results cache enabled. duration_ms=1
```

The `spiceai/tpch` Spicepod registers its datasets under the `tpch` schema (`tpch.lineitem`, `tpch.nation`, …) and enables acceleration without naming an engine, so Spice accelerates them with its default engine, [Cayenne](https://spiceai.org/docs/components/data-accelerators/cayenne). That is why each line reports `acceleration (cayenne)`.

Notice the following line confirming the default cache configuration with cached items expiration time of 1 second is loaded.

```bash
2026-08-13T12:05:35.255688Z  INFO runtime::init::caching: Initialized sql results cache; max size: 128.00 MiB, item ttl: 1s, hashing algorithm: XXH3, encoding: none
```

## Step 3: Update Cache Configuration

Stop the Spice runtime using `Ctrl-C`. Open the `spicepod.yaml` file and add a custom cache configuration to increase the cached items' expiration time to 5 minutes.

**Before:**

```yaml
version: v2
kind: Spicepod
name: cache-recipe
dependencies:
  - spiceai/tpch
```

**After:**

```yaml
version: v2
kind: Spicepod
name: cache-recipe

runtime:
  caching:
    sql_results:
      enabled: true
      max_size: 128MiB
      item_ttl: 5m
      eviction_policy: lru

dependencies:
  - spiceai/tpch
```

Restart the Spice runtime:

```bash
spice run
```

Verify the following output is shown in the Spice runtime terminal, confirming that the updated in-memory caching settings (`Initialized sql results cache; max size: 128.00 MiB, item ttl: 300s`) were applied:

```bash
2026-12-07T10:09:22.154082Z  INFO runtime::init::caching: Initialized sql results cache; max size: 128.00 MiB, item ttl: 300s, hashing algorithm: XXH3, encoding: none
2026-12-07T10:09:23.071688Z  INFO runtime::init::dataset: Dataset tpch.nation registered (s3://spice-datasets-gjezag77s0hu/tpch/nation/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:23.113900Z  INFO runtime::init::dataset: Dataset tpch.region registered (s3://spice-datasets-gjezag77s0hu/tpch/region/), acceleration (cayenne), results cache enabled. duration_ms=48
2026-12-07T10:09:23.354151Z  INFO runtime::init::dataset: Dataset tpch.supplier registered (s3://spice-datasets-gjezag77s0hu/tpch/supplier/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:23.355431Z  INFO runtime::init::dataset: Dataset tpch.lineitem registered (s3://spice-datasets-gjezag77s0hu/tpch/lineitem/), acceleration (cayenne), results cache enabled. duration_ms=2
2026-12-07T10:09:23.358634Z  INFO runtime::init::dataset: Dataset tpch.customer registered (s3://spice-datasets-gjezag77s0hu/tpch/customer/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:23.362722Z  INFO runtime::init::dataset: Dataset tpch.orders registered (s3://spice-datasets-gjezag77s0hu/tpch/orders/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:23.364827Z  INFO runtime::init::dataset: Dataset tpch.partsupp registered (s3://spice-datasets-gjezag77s0hu/tpch/partsupp/), acceleration (cayenne), results cache enabled. duration_ms=2
2026-12-07T10:09:23.368627Z  INFO runtime::init::dataset: Dataset tpch.part registered (s3://spice-datasets-gjezag77s0hu/tpch/part/), acceleration (cayenne), results cache enabled. duration_ms=0
```

## Step 4: Run Queries

Start the Spice SQL REPL in a new terminal:

```bash
spice sql
```

Run the _Pricing Summary Report Query (Q1)_:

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
  tpch.lineitem
where
  l_shipdate <= date '1998-12-01' - interval '110' day
group by
  l_returnflag,
  l_linestatus
order by
  l_returnflag,
  l_linestatus
;
```

Observe the query execution time. First run:

```console
+--------------+--------------+---------------+-----------------+-------------------+---------------------+---------------+---------------+---------------+-------------+
| l_returnflag | l_linestatus |    sum_qty    |  sum_base_price |   sum_disc_price  |      sum_charge     |    avg_qty    |   avg_price   |    avg_disc   | count_order |
|    varchar   |    varchar   | decimal(25,2) |  decimal(25,2)  |   decimal(38,4)   |    decimal(38,6)    | decimal(19,6) | decimal(19,6) | decimal(19,6) |    int64    |
+--------------+--------------+---------------+-----------------+-------------------+---------------------+---------------+---------------+---------------+-------------+
| A            | F            | 37734107.00   | 56586554400.73  | 53758257134.8700  | 55909065222.827692  | 25.522005     | 38273.129734  | 0.049985      | 1478493     |
| N            | F            | 991417.00     | 1487504710.38   | 1413082168.0541   | 1469649223.194375   | 25.516471     | 38284.467760  | 0.050093      | 38854       |
| N            | O            | 73416597.00   | 110112303006.41 | 104608220776.3836 | 108796375788.183317 | 25.502437     | 38249.282778  | 0.049996      | 2878807     |
| R            | F            | 37719753.00   | 56568041380.90  | 53741292684.6040  | 55889619119.831932  | 25.505793     | 38250.854626  | 0.050009      | 1478870     |
+--------------+--------------+---------------+-----------------+-------------------+---------------------+---------------+---------------+---------------+-------------+

Time: 0.157281792 seconds. 4 rows.
```

Execute the same query again and observe a significant reduction in query execution time, from **0.157281792** to **0.000634666** seconds, due to the result being retrieved from the in-memory cache. The cached item will expire 5 minutes after the initial query execution. Cached run:

```console
+--------------+--------------+---------------+-----------------+-------------------+---------------------+---------------+---------------+---------------+-------------+
| l_returnflag | l_linestatus |    sum_qty    |  sum_base_price |   sum_disc_price  |      sum_charge     |    avg_qty    |   avg_price   |    avg_disc   | count_order |
|    varchar   |    varchar   | decimal(25,2) |  decimal(25,2)  |   decimal(38,4)   |    decimal(38,6)    | decimal(19,6) | decimal(19,6) | decimal(19,6) |    int64    |
+--------------+--------------+---------------+-----------------+-------------------+---------------------+---------------+---------------+---------------+-------------+
| A            | F            | 37734107.00   | 56586554400.73  | 53758257134.8700  | 55909065222.827692  | 25.522005     | 38273.129734  | 0.049985      | 1478493     |
| N            | F            | 991417.00     | 1487504710.38   | 1413082168.0541   | 1469649223.194375   | 25.516471     | 38284.467760  | 0.050093      | 38854       |
| N            | O            | 73416597.00   | 110112303006.41 | 104608220776.3836 | 108796375788.183317 | 25.502437     | 38249.282778  | 0.049996      | 2878807     |
| R            | F            | 37719753.00   | 56568041380.90  | 53741292684.6040  | 55889619119.831932  | 25.505793     | 38250.854626  | 0.050009      | 1478870     |
+--------------+--------------+---------------+-----------------+-------------------+---------------------+---------------+---------------+---------------+-------------+

Time: 0.000634666 seconds. 4 rows (cached).
```

> **Note:** Because `spiceai/tpch` accelerates its datasets locally with Cayenne, the first (uncached) run already completes in well under a second. The cached run is still an order of magnitude faster, as the result is returned without planning or executing the query.

The cached result will expire 5 minutes after the initial query execution.

## (Optional) Step 5: Update the hashing algorithm

The hashing algorithm determines how cache keys are hashed before being stored, impacting both lookup speed and protection against potential DOS attacks. The Runtime supports a hashing algorithm of `xxh3` (default), `ahash`, `siphash`, `blake3`, `xxh32`, `xxh64`, or `xxh128`.

Stop the Spice Runtime using `Ctrl-C`. Update the `spicepod.yaml` to specify the `ahash` hashing algorithm in the results cache settings:

```yaml
runtime:
  caching:
    sql_results:
      enabled: true
      max_size: 128MiB
      item_ttl: 5m
      hashing_algorithm: ahash
```

Restart the Spice Runtime:

```bash
spice run
```

Observe the Spice runtime terminal for cache initialization. Example output:

```console
2026-12-07T10:09:43.415950Z  INFO runtime::init::caching: Initialized sql results cache; max size: 128.00 MiB, item ttl: 300s, hashing algorithm: Ahash, encoding: none
2026-12-07T10:09:48.402107Z  INFO runtime::init::dataset: Dataset tpch.region registered (s3://spice-datasets-gjezag77s0hu/tpch/region/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:48.440190Z  INFO runtime::init::dataset: Dataset tpch.nation registered (s3://spice-datasets-gjezag77s0hu/tpch/nation/), acceleration (cayenne), results cache enabled. duration_ms=49
2026-12-07T10:09:48.654826Z  INFO runtime::init::dataset: Dataset tpch.lineitem registered (s3://spice-datasets-gjezag77s0hu/tpch/lineitem/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:48.670129Z  INFO runtime::init::dataset: Dataset tpch.partsupp registered (s3://spice-datasets-gjezag77s0hu/tpch/partsupp/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:48.675021Z  INFO runtime::init::dataset: Dataset tpch.supplier registered (s3://spice-datasets-gjezag77s0hu/tpch/supplier/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:48.678058Z  INFO runtime::init::dataset: Dataset tpch.orders registered (s3://spice-datasets-gjezag77s0hu/tpch/orders/), acceleration (cayenne), results cache enabled. duration_ms=0
2026-12-07T10:09:48.704502Z  INFO runtime::init::dataset: Dataset tpch.part registered (s3://spice-datasets-gjezag77s0hu/tpch/part/), acceleration (cayenne), results cache enabled. duration_ms=1
2026-12-07T10:09:48.737044Z  INFO runtime::init::dataset: Dataset tpch.customer registered (s3://spice-datasets-gjezag77s0hu/tpch/customer/), acceleration (cayenne), results cache enabled. duration_ms=1
```

For more information about selecting an appropriate hashing algorithm, refer to the [Results Caching Documentation](https://docs.spiceai.org/features/caching)

## (Optional) Step 6: Use stale-while-revalidate caching

Spice supports [Stale-While-Revalidate](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control) caching behaviours by setting the [`stale_while_revalidate_ttl` property](https://spiceai.org/docs/features/caching#stale-while-revalidate) to a duration. By default, stale-while-revalidate behaviour is disabled.

Stop the Spice Runtime using `Ctrl-C`. Update the `spicepod.yaml` to specify the `stale_while_revalidate_ttl` property and update the `item_ttl` in the results cache settings:

```yaml
runtime:
  caching:
    sql_results:
      enabled: true
      max_size: 128MiB
      item_ttl: 10s
      hashing_algorithm: ahash
      stale_while_revalidate_ttl: 10s
```

Restart the Spice Runtime with verbose logging to view the background refreshes:

```bash
spice run -v
```

Wait until the Spice Runtime is ready, then start the Spice SQL REPL:

```bash
spice sql
```

Perform a simple query, which populates the cache for the first time:

```sql
SELECT COUNT(1) FROM tpch.nation;
```

```console
sql> SELECT COUNT(1) FROM tpch.nation;
+-----------------+
| count(Int64(1)) |
|      int64      |
+-----------------+
| 25              |
+-----------------+

Time: 0.014152333 seconds. 1 rows.
```

Perform the query again before 10 seconds pass, and the result will be returned from cache without a refresh:

```console
sql> SELECT COUNT(1) FROM tpch.nation;
+-----------------+
| count(Int64(1)) |
|      int64      |
+-----------------+
| 25              |
+-----------------+

Time: 0.000771375 seconds. 1 rows (cached).
```

After 10 seconds, but before 20 seconds, the result will still return from cache but the Spice Runtime will produce a debug log that a background refresh occurred:

```console
sql> SELECT COUNT(1) FROM tpch.nation;
+-----------------+
| count(Int64(1)) |
|      int64      |
+-----------------+
| 25              |
+-----------------+

Time: 0.001072708 seconds. 1 rows (cached).
```

```console
2026-08-13T12:11:52.215396Z DEBUG runtime::datafusion::query::cache: Cache entry is stale (beyond TTL), triggering background revalidation for stale-while-revalidate
2026-08-13T12:11:52.216617Z DEBUG runtime::datafusion::query::cache: Starting background revalidation task cache_key=8983958663055006108
2026-08-13T12:11:52.216655Z DEBUG runtime::datafusion::query::cache: Background revalidation: re-executing query with existing plan
2026-08-13T12:11:52.219391Z DEBUG runtime::datafusion::query::cache: Background revalidation completed successfully and cached cache_key=8983958663055006108
2026-08-13T12:11:52.219590Z DEBUG runtime::datafusion::query::cache: Background revalidation task completed cache_key=8983958663055006108
```

For more information about stale-while-revalidate caching, refer to the [Results Caching Documentation](https://spiceai.org/docs/features/caching)

## Additional Resources

- [Results Caching Documentation](https://docs.spiceai.org/features/caching)
