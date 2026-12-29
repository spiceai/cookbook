# Stream database changes to Spice with Debezium, without Kafka

Works with `v2.4+`

[Debezium](https://debezium.io/) reads the changes made to a database table: each insert, update, and delete. This is called change data capture (CDC). Debezium Server can send each change straight to Spice over HTTP, so you do not need to run Kafka.

In this recipe, a PostgreSQL database has a table named `orders`. Spice keeps its own copy of the table, and Debezium Server keeps that copy up to date.

```
PostgreSQL ──> Debezium Server ──> proxy ──> Spice
                                  (adds the API key)
```

> **Which CDC should I use?** Spice can read changes from PostgreSQL, MySQL, MongoDB, and DynamoDB by itself, with nothing else to run. For those, start with [Postgres CDC](../../postgres/cdc/README.md) or [MySQL CDC](../../mysql/cdc/README.md). Use Debezium for a database that Spice cannot read changes from, such as Oracle, SQL Server, or Db2. This recipe uses PostgreSQL because it is quick to start. [Use another database](#use-another-database) lists what to change.

If you already run Debezium with Kafka, see the [Debezium with Kafka recipe](../README.md).

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) with Docker Compose.
- The [Spice CLI](https://spiceai.org/docs/getting-started).
- Ports 8090 and 50051 free on your computer. Stop any other Spice runtime first.

## Start the recipe

Clone the cookbook and go to this recipe's directory:

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/cdc-debezium/push
```

Copy the sample settings, which hold two API keys and a database password:

```bash
cp .env.example .env
```

Start everything, and wait until it is ready:

```bash
docker compose up --wait -d
```

## Query the first copy

Debezium first sends the rows that are already in the table. Give the API key that can read to the Spice CLI, then query the rows:

```bash
export SPICE_API_KEY=sample-reader-key
spice sql --query "SELECT id, customer, status, amount FROM orders ORDER BY id"
```

```console
+-------+----------+---------+---------+
|   id  | customer |  status |  amount |
| int64 |  varchar | varchar | float64 |
+-------+----------+---------+---------+
| 1     | Ada      | shipped | 120.5   |
| 2     | Grace    | shipped | 80.0    |
| 3     | Alan     | pending | 42.25   |
| 4     | Edsger   | pending | 310.0   |
+-------+----------+---------+---------+

Time: 0.004015159 seconds. 4 rows.
```

If the table is empty, wait a few seconds and run the query again.

## Change some rows

Insert, update, and delete a row in PostgreSQL:

```bash
docker compose exec -T postgres psql -U postgres -d shop <<'SQL'
INSERT INTO orders VALUES (5, 'Barbara', 'pending', 65.75);
UPDATE orders SET status = 'shipped' WHERE id = 3;
DELETE FROM orders WHERE id = 1;
SQL
```

After a second or two, the same query shows all three changes:

```bash
spice sql --query "SELECT id, customer, status, amount FROM orders ORDER BY id"
```

```console
+-------+----------+---------+---------+
|   id  | customer |  status |  amount |
| int64 |  varchar | varchar | float64 |
+-------+----------+---------+---------+
| 2     | Grace    | shipped | 80.0    |
| 3     | Alan     | shipped | 42.25   |
| 4     | Edsger   | pending | 310.0   |
| 5     | Barbara  | pending | 65.75   |
+-------+----------+---------+---------+

Time: 0.00343144 seconds. 4 rows.
```

## Stop Spice, and see it catch up

Changes made while Spice is stopped are not lost. Stop Spice, then change more rows:

```bash
docker compose stop spice
docker compose exec -T postgres psql -U postgres -d shop <<'SQL'
INSERT INTO orders VALUES (6, 'Donald', 'pending', 15);
UPDATE orders SET amount = 300 WHERE id = 4;
DELETE FROM orders WHERE id = 2;
SQL
```

Debezium Server tries to send the first change a few times, then exits. Docker starts it again, and it continues from the last change that Spice accepted. Start Spice:

```bash
docker compose start spice
```

Within a minute, the query shows the new changes:

```bash
spice sql --query "SELECT id, customer, status, amount FROM orders ORDER BY id"
```

```console
+-------+----------+---------+---------+
|   id  | customer |  status |  amount |
| int64 |  varchar | varchar | float64 |
+-------+----------+---------+---------+
| 3     | Alan     | shipped | 42.25   |
| 4     | Edsger   | pending | 300.0   |
| 5     | Barbara  | pending | 65.75   |
| 6     | Donald   | pending | 15.0    |
+-------+----------+---------+---------+

Time: 0.004053555 seconds. 4 rows.
```

## How it works

[`spicepod.yaml`](./spicepod.yaml) defines the dataset:

```yaml
datasets:
  - from: cdc:orders
    name: orders
    # Spice cannot read the table's definition from Debezium, so list its columns here.
    columns:
      - name: id
        type: int64
      - name: customer
        type: utf8
      - name: status
        type: utf8
      - name: amount
        type: float64
    acceleration:
      enabled: true
      engine: cayenne
      mode: file
      refresh_mode: changes
      primary_key: id
```

- `from: cdc:orders` makes Spice accept changes at `POST /v1/datasets/orders/cdc`.
- `primary_key` tells Spice which row an update or a delete changes.
- `mode: file` keeps the rows when Spice restarts. Debezium does not send them again.

[`compose.yaml`](./compose.yaml) runs the four services. Two settings matter most:

- `DEBEZIUM_SINK_HTTP_URL` is where Debezium Server sends every change. It holds one dataset name, so run one Debezium Server for each table.
- `DEBEZIUM_SOURCE_OFFSET_STORAGE_FILE_FILENAME` is where Debezium Server records the last change it sent. Keep this file on a volume. Without it, Debezium Server sends the whole table again when its container is replaced.

[`init/orders.sql`](./init/orders.sql) creates the table, and runs `ALTER TABLE orders REPLICA IDENTITY FULL`. Run this for each PostgreSQL table that you use with Debezium. Without it, PostgreSQL leaves out long values that an update did not change. Debezium then sends the text `__debezium_unavailable_value` in their place, and Spice stores that text instead of the real value.

Spice accepts changes over a network only with an API key that can write. Debezium Server cannot send a fixed API key, so the proxy in [`proxy/default.conf.template`](./proxy/default.conf.template) adds it.

One change can be at most 2 MB in Spice v2.5 and earlier. An update counts twice, because Debezium sends the row before and after it. Debezium Server keeps trying a change that is too large, and sends none of the changes after it. Its log then shows `413 Request Entity Too Large`. Do not capture a table with rows this large: use [Postgres CDC](../../postgres/cdc/README.md) instead, or move the large column to a table that Debezium does not capture.

## Use another database

1. In `compose.yaml`, set `DEBEZIUM_SOURCE_CONNECTOR_CLASS` and the other `DEBEZIUM_SOURCE_` settings for your database. The [Debezium documentation](https://debezium.io/documentation/reference/stable/connectors/index.html) lists them.
2. For MySQL, SQL Server, Oracle, and Db2, also add the settings below. Without the first one, Debezium Server sends changes to the table's definition too, and stops when Spice refuses them.

   ```yaml
   DEBEZIUM_SOURCE_INCLUDE_SCHEMA_CHANGES: "false"
   DEBEZIUM_SOURCE_SCHEMA_HISTORY_INTERNAL: io.debezium.storage.file.history.FileSchemaHistory
   DEBEZIUM_SOURCE_SCHEMA_HISTORY_INTERNAL_FILE_FILENAME: /debezium/data/schema-history.dat
   ```

3. In `spicepod.yaml`, list your table's columns, and set `primary_key`. [Column types and JSON values](https://spiceai.org/docs/features/cdc/debezium-ingest#column-types-and-json-values) shows the type to use for each kind of value.

Before you use this in production, read the [Push Ingest Deployment Guide](https://spiceai.org/docs/features/cdc/debezium-ingest-deployment).

## Clean up

Stop the services, and delete their data:

```bash
docker compose down --volumes
unset SPICE_API_KEY
```

To stop the services and keep the data for next time, leave out `--volumes`.

## Learn more

- [Debezium push ingest](https://spiceai.org/docs/features/cdc/debezium-ingest)
- [Change data capture in Spice](https://spiceai.org/docs/features/cdc)
