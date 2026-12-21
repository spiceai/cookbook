# Streaming changes in real-time with Debezium CDC

Works with `v1.0+`

Change Data Capture (CDC) is a technique to capture changed rows from a database's transaction log and deliver to consumers with low latency. Leveraging this technique allows Spice to keep locally accelerated datasets up-to-date in real-time with the source data, and is highly efficient by only transferring the changed rows instead of re-fetching the entire dataset on refresh.

In this recipe we will have a local Postgres database with a table `customer_addresses` and a Spice runtime that accelerates the data from the `customer_addresses` table. A Debezium connector will capture changes from the `customer_addresses` table and publish them to a Kafka topic called `cdc.public.customer_addresses`. The Spice runtime will consume the changes from the Kafka topic and keep an accelerated dataset updated with the changes, including the initial state.

## Prerequisites

This recipe requires [Docker](https://www.docker.com/) and [Docker Compose](https://docs.docker.com/compose/) to be installed.

Also ensure that you have the `spice` CLI installed. You can find instructions on how to install it [here](https://docs.spiceai.org/getting-started).

You will also need `psql` or another Database client (i.e. DBeaver) to connect to the Postgres database.

`curl` is required to register the Debezium Postgres connector.

## How to run

Clone this cookbook repo locally and navigate to the `cdc-debezium` directory:

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/cdc-debezium
```

Start the Docker Compose stack, which includes a Postgres database, a Kafka broker (via Redpanda), and a Debezium connector:

```shell
docker compose up -d
```

Navigate to <http://localhost:8080> to see the Redpanda console. Notice that no topics are created by Debezium yet. We need to tell Debezium to connect to the Postgres database and create the topics.

```shell
curl -i -X POST -H "Accept:application/json" -H  "Content-Type:application/json" http://localhost:8083/connectors/ -d @register-connector.json
```

Now the Debezium connector is registered and will start capturing changes from the `customer_addresses` table in the Postgres database. Open http://<localhost:8080/topics> and see the topic `cdc.public.customer_addresses` created.

This spicepod.yaml shows the config needed to configure Spice to connect to the Kafka topic and consume the Debezium changes:

```yaml
version: v1
kind: Spicepod
name: cdc-debezium

datasets:
  - from: debezium:cdc.public.customer_addresses
    name: cdc
    params:
      debezium_transport: kafka
      debezium_message_format: json
      kafka_bootstrap_servers: localhost:19092
      kafka_security_protocol: SASL_PLAINTEXT
      kafka_sasl_mechanism: SCRAM-SHA-256
      kafka_sasl_username: ${secrets:KAFKA_USERNAME}
      kafka_sasl_password: ${secrets:KAFKA_PASSWORD}
    acceleration:
      enabled: true
      engine: cayenne
      mode: file
      refresh_mode: changes
```

Spice runtime is already configured to run with the debug level of information, with environment variable configured in `cdc-debezium/.env`

```bash
SPICED_LOG="runtime_table::accelerated::refresh_task::changes=TRACE,runtime::accelerated_table::refresh_task::changes=TRACE,info"
```

Ensure the current directory is `cdc-debezium`, and start the spice runtime with the following command

```bash
spice run
```

Observe that it consumes all of the changes. It should look like:

```bash
2026-05-06T18:28:22.326698Z  INFO runtime::init::dataset: Dataset cdc registered (debezium:cdc.public.customer_addresses), acceleration (cayenne:file, changes), results cache enabled.
2026-05-06T18:28:23.828971Z TRACE runtime_table::accelerated::refresh_task::changes: Processing append/change stream batch: dataset=cdc, rows=50, sub-batches=1
2026-05-06T18:28:23.828986Z TRACE runtime_table::accelerated::refresh_task::changes: Processing upsert batch for cdc with 50 rows
...
```

Run `spice sql` in a separate terminal to query the data

```sql
SELECT * FROM cdc;
```

Now let's make some changes to the Postgres database and observe that Spice consumes the changes.

Stop the Spice SQL REPL or open a third terminal and connect to the Postgres database with `psql`:

```bash
PGPASSWORD="postgres" psql -h localhost -U postgres -d postgres -p 15432
```

```sql
INSERT INTO public.customer_addresses (id, first_name, last_name, email)
VALUES
(100, 'John', 'Doe', 'john@doe.com');
```

Notice that the Spice log shows the change.

```bash
2026-09-09T20:58:53.982874Z TRACE runtime_table::accelerated::refresh_task::changes: Processing append/change stream batch: dataset=cdc, rows=1, sub-batches=1
2026-09-09T20:58:53.993595Z TRACE runtime_table::accelerated::refresh_task::changes: Append/change stream batch sub-batch processed dataset=cdc op="upsert" rows=1 duration_ms=10.546417
```

Querying the data again from the `spice sql` REPL will show the new record.

```sql
SELECT * FROM cdc;
```

Now let's see what happens when we stop Spice and restart it. The data should still be there and it should not replay all of the changes from the beginning.

```bash
2024-08-26T22:30:16.715586Z  INFO runtime::init::dataset: Dataset cdc registered (debezium:cdc.public.customer_addresses), acceleration (cayenne:file, changes), results cache enabled.
```

Stop spice with `Ctrl+C`

Restart Spice with `spice run`

Observe that it doesn't replay the changes and the data is still there. Only new changes will be consumed.

```bash
Spice.ai runtime starting...
2024-07-29T23:22:04.303861Z  INFO runtime::flight: Spice Runtime Flight listening on 127.0.0.1:50051
2024-07-29T23:22:04.304011Z  INFO runtime::http: Spice Runtime HTTP listening on 127.0.0.1:8090
2024-07-29T23:22:04.303850Z  INFO runtime::init::caching: Initialized sql results cache; max size: 128.00 MiB, item ttl: 1s, hashing algorithm: XXH3, encoding: none
2024-07-29T23:22:04.331209Z  INFO runtime::init::dataset: Dataset cdc registered (debezium:cdc.public.customer_addresses), acceleration (cayenne:file, changes), results cache enabled.
```

After a restart, Spice needs about 45 seconds to load the `cdc` dataset. During this time, queries return this error:

```console
Query Error: Acceleration not ready; loading initial data for cdc
```

Wait until the runtime logs `All components are loaded. Spice runtime is ready!`, then query the data again.

## Clean up

To stop and remove the Docker containers/volumes that were created, run:

`make clean`

If you don't have the `make` command available, you can run the following commands:

```bash
docker compose down -v
```
