# Google Cloud Storage (GCS) Data Connector

Works with `v2.4+`

This recipe connects Spice to files in Google Cloud Storage with the GCS (`gs://`) data connector. A Parquet file is queried in place in the bucket, and a CSV file is accelerated locally. Both are in Google's public `cloud-samples-data` bucket, so no Google Cloud account or credentials are needed.

## Prerequisites

- [Spice CLI](https://spiceai.org/docs/installation) installed.
- `curl` to send SQL to the runtime.

## Step 1. Look at the Spicepod

Clone this repository and change into the recipe's directory:

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/gcs
```

The [spicepod.yaml](./spicepod.yaml) defines two datasets:

```yaml
datasets:
  # Queried in place: every query reads the Parquet file from Google Cloud Storage.
  - from: gs://cloud-samples-data/bigquery/us-states/us-states.parquet
    name: states
    params:
      file_format: parquet
      gcs_skip_signature: true

  # Accelerated: Spice loads the file once and answers queries locally.
  - from: gs://cloud-samples-data/bigquery/us-states/us-states-by-date.csv
    name: admissions
    params:
      file_format: csv
      gcs_skip_signature: true
    acceleration:
      enabled: true
```

- `gs://cloud-samples-data/bigquery/us-states/us-states.parquet` names the bucket (`cloud-samples-data`) and the object. A path that ends in `/` reads every file in that folder as one table.
- `gcs_skip_signature: true` sends requests without credentials, which works only for a public bucket, like this one. For a private bucket, set `gcs_service_account_key` or `gcs_service_account_path` instead, as described in the [GCS Data Connector documentation](https://spiceai.org/docs/components/data-connectors/gcs).

## Step 2. Start Spice

```bash
spice run
```

When both datasets are ready, the runtime logs:

```console
INFO runtime::init::dataset: Dataset states registered (gs://cloud-samples-data/bigquery/us-states/us-states.parquet), results cache enabled. duration_ms=0
INFO runtime::init::dataset: Dataset admissions registered (gs://cloud-samples-data/bigquery/us-states/us-states-by-date.csv), acceleration (cayenne), results cache enabled. duration_ms=505
INFO runtime_table::accelerated::refresh_task: Loaded 50 rows (1.10 kiB) for dataset admissions in 116ms.
```

## Step 3. Query the data

In another terminal, count the states. This query reads the Parquet file from Google Cloud Storage:

```bash
curl -XPOST http://localhost:8090/v1/sql -H 'Content-Type: text/plain' -H 'Accept: text/plain' \
  -d 'select count(*) as states from states'
```

```console
+--------+
| states |
+--------+
| 50     |
+--------+
```

Find the years in which most states joined the union. The accelerated `admissions` table answers this one locally. Spice read the `date` column of the CSV file as a date:

```bash
curl -XPOST http://localhost:8090/v1/sql -H 'Content-Type: text/plain' -H 'Accept: text/plain' \
  -d "select date_part('year', date) as year, count(*) as states from admissions group by 1 order by states desc, year limit 3"
```

```console
+------+--------+
| year | states |
+------+--------+
| 1788 | 8      |
| 1889 | 4      |
| 1787 | 3      |
+------+--------+
```

Join the two datasets. Spice joins the local `admissions` acceleration with `states`, which it reads from Google Cloud Storage:

```bash
curl -XPOST http://localhost:8090/v1/sql -H 'Content-Type: text/plain' -H 'Accept: text/plain' \
  -d 'select s.name, s.post_abbr, a.date from states s join admissions a on a.post_abbr = s.post_abbr order by a.date, s.name limit 5'
```

```console
+--------------+-----------+------------+
| name         | post_abbr | date       |
+--------------+-----------+------------+
| Delaware     | DE        | 1787-12-07 |
| Pennsylvania | PA        | 1787-12-12 |
| New Jersey   | NJ        | 1787-12-18 |
| Georgia      | GA        | 1788-01-02 |
| Connecticut  | CT        | 1788-01-09 |
+--------------+-----------+------------+
```

## Clean up

Stop the runtime with `Ctrl+C`. The `admissions` acceleration is held in memory, so stopping the runtime discards it.

## Learn more

- [GCS Data Connector documentation](https://spiceai.org/docs/components/data-connectors/gcs)
- [Data acceleration](https://spiceai.org/docs/features/data-acceleration)
