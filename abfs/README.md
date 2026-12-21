# Azure Blob Storage (ABFS) Data Connector

Works with `v2.4+`

This recipe connects Spice to Parquet files in Azure Blob Storage with the Azure BlobFS (`abfs://`) data connector. One dataset is queried in place in Azure, and the other is accelerated locally. The files are TPC-H sample data in a public container of the `spiceaidemodatasets` storage account, so no Azure account or credentials are needed.

## Prerequisites

- [Spice CLI](https://spiceai.org/docs/installation) installed.
- `curl` to send SQL to the runtime.

## Step 1. Look at the Spicepod

Clone this repository and change into the recipe's directory:

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/abfs
```

The [spicepod.yaml](./spicepod.yaml) defines two datasets:

```yaml
datasets:
  # Queried in place: every query reads the Parquet files from Azure Blob Storage.
  - from: abfs://data/tpch/customer/
    name: customer
    params: &abfs_params
      file_format: parquet
      abfs_account: spiceaidemodatasets
      abfs_skip_signature: true

  # Accelerated: Spice loads the files once and answers queries locally.
  - from: abfs://data/tpch/orders/
    name: orders
    params: *abfs_params
    acceleration:
      enabled: true
```

- `abfs://data/tpch/customer/` names the container (`data`) and the folder (`tpch/customer/`). Spice reads every Parquet file in the folder as one table.
- `abfs_account` is the storage account name.
- `abfs_skip_signature: true` sends requests without credentials, which works only for a container that allows anonymous reads, like this one. For a private container, use one of the authentication methods in the [Azure BlobFS Data Connector documentation](https://spiceai.org/docs/components/data-connectors/abfs), such as an account key or a service principal.

## Step 2. Start Spice

```bash
spice run
```

When both datasets are ready, the runtime logs:

```console
INFO runtime::init::dataset: Dataset customer registered (abfs://data/tpch/customer/), results cache enabled. duration_ms=0
INFO runtime::init::dataset: Dataset orders registered (abfs://data/tpch/orders/), acceleration (cayenne), results cache enabled. duration_ms=452
INFO runtime_table::accelerated::refresh_task: Loaded 1,500,000 rows (195.86 MiB) for dataset orders in 2s 446ms.
```

`customer` has no acceleration, so each query reads it from Azure. `orders` was loaded once into a local acceleration, so queries against it do not reach Azure.

## Step 3. Query the data

In another terminal, count the customers. This query reads the Parquet files from Azure:

```bash
curl -XPOST http://localhost:8090/v1/sql -H 'Content-Type: text/plain' -H 'Accept: text/plain' \
  -d 'select count(*) as customers from customer'
```

```console
+-----------+
| customers |
+-----------+
| 150000    |
+-----------+
```

Summarize the accelerated `orders` table by order status:

```bash
curl -XPOST http://localhost:8090/v1/sql -H 'Content-Type: text/plain' -H 'Accept: text/plain' \
  -d 'select o_orderstatus, count(*) as orders, sum(o_totalprice) as total from orders group by o_orderstatus order by o_orderstatus'
```

```console
+---------------+--------+-----------------+
| o_orderstatus | orders | total           |
+---------------+--------+-----------------+
| F             | 729413 | 109702414613.69 |
| O             | 732044 | 110017774440.76 |
| P             | 38543  | 7109117393.01   |
+---------------+--------+-----------------+
```

Join the two datasets. Spice joins the local `orders` acceleration with `customer`, which it reads from Azure:

```bash
curl -XPOST http://localhost:8090/v1/sql -H 'Content-Type: text/plain' -H 'Accept: text/plain' \
  -d 'select c_mktsegment, count(*) as orders from orders join customer on o_custkey = c_custkey group by c_mktsegment order by c_mktsegment'
```

```console
+--------------+--------+
| c_mktsegment | orders |
+--------------+--------+
| AUTOMOBILE   | 297453 |
| BUILDING     | 303959 |
| FURNITURE    | 299461 |
| HOUSEHOLD    | 300147 |
| MACHINERY    | 298980 |
+--------------+--------+
```

The row counts are those of the TPC-H data set at scale factor 1: 150,000 customers and 1,500,000 orders.

## Clean up

Stop the runtime with `Ctrl+C`. The `orders` acceleration is held in memory, so stopping the runtime discards it.

## Learn more

- [Azure BlobFS Data Connector documentation](https://spiceai.org/docs/components/data-connectors/abfs)
- [Data acceleration](https://spiceai.org/docs/features/data-acceleration)
