# Azure Cosmos DB Data Connector

Works with `v2.4+`.

The Azure Cosmos DB Data Connector lets you query the JSON documents in Azure Cosmos DB for NoSQL with SQL. Each container, which is what Cosmos DB calls a collection of documents, becomes a table in Spice.

This recipe runs Microsoft's Cosmos DB emulator in Docker, so you don't need an Azure account. It loads a small store with two containers, `products` and `orders`, and shows how to:

- query nested JSON objects and arrays
- join two containers, which Cosmos DB cannot do itself
- keep a fast local copy of a container that refreshes on its own

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) is installed.
- Spice v2.4 or later is installed (see the [Getting Started](https://spiceai.org/docs/getting-started) documentation).
- Port 8081 is free. To use another port, such as 18081, change `127.0.0.1:8081:8081` in `compose.yaml` to `127.0.0.1:18081:8081`, and `localhost:8081` in your `.env` file (Step 2) to `localhost:18081`.

## Step 1. Start the emulator and load the documents

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/cosmosdb
docker compose up --wait -d
```

The command returns when the emulator is ready. Then write the documents in [`data`](./data) to it:

```bash
docker compose run --rm load products=products.json orders=orders.json
```

```text
Wrote 8 documents to store.products
Wrote 5 documents to store.orders
```

Each product has a nested `size` object, and each order has an array of `items`:

```json
{ "id": "P-1", "name": "Trail Tent", "category": "camping", "price": 249.5, "in_stock": true, "size": { "weight_kg": 2.4, "length_cm": 55 } }
```

```json
{ "id": "O-1", "customer": "Ana", "ordered_at": "2026-11-02T09:15:00Z", "items": [{ "product_id": "P-1", "quantity": 1 }, { "product_id": "P-2", "quantity": 2 }] }
```

## Step 2. Configure the connection

Copy the example connection string to a `.env` file, which Spice reads when it starts:

```bash
cp .env.example .env
```

It holds the emulator's address and key. The key is the same for every emulator, so it isn't a secret.

## Step 3. Review the datasets in `spicepod.yaml`

```yaml
datasets:
  # Read from Azure Cosmos DB on every query.
  - from: cosmosdb:store.products
    name: products
    params:
      cosmosdb_connection_string: ${secrets:COSMOSDB_CONNECTION_STRING}

  # Copied into Spice, and refreshed every 10 seconds.
  - from: cosmosdb:store.orders
    name: orders
    params:
      cosmosdb_connection_string: ${secrets:COSMOSDB_CONNECTION_STRING}
    acceleration:
      enabled: true
      refresh_check_interval: 10s
```

`from` names the database and the container, as `cosmosdb:<database>.<container>`.

## Step 4. Start the Spice runtime

```bash
spice run
```

Observe that Spice registers both datasets and loads the orders:

```text
2026-12-29T19:18:56.819592Z  INFO runtime::init::dataset: Dataset products registered (cosmosdb:store.products), results cache enabled. duration_ms=0
2026-12-29T19:18:56.880624Z  INFO runtime::init::dataset: Dataset orders registered (cosmosdb:store.orders), acceleration (cayenne, 10s refresh), results cache enabled. duration_ms=53
2026-12-29T19:18:56.881862Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset orders
2026-12-29T19:18:56.888544Z  INFO runtime_table::accelerated::refresh_task: Loaded 5 rows (352.00 B) for dataset orders in 6ms.
2026-12-29T19:18:56.981916Z  INFO runtime: All components are loaded. Spice runtime is ready!
```

## Step 5. Query the products

In a new terminal, start the Spice SQL REPL:

```bash
spice sql
```

Read a field of the nested `size` object with `size['weight_kg']`:

```sql
SELECT id, name, price, size['weight_kg'] AS weight_kg FROM products ORDER BY id;
```

```text
+---------+-------------------+---------+-----------+
|    id   |        name       |  price  | weight_kg |
| varchar |      varchar      | float64 |  float64  |
+---------+-------------------+---------+-----------+
| P-1     | Trail Tent        | 249.5   | 2.4       |
| P-2     | Down Sleeping Bag | 180.0   | 1.1       |
| P-3     | Camp Stove        | 64.95   | 0.6       |
| P-4     | Road Helmet       | 89.0    | 0.3       |
| P-5     | Floor Pump        | 42.25   | 1.5       |
| P-6     | Carbon Wheelset   | 1250.0  | 1.6       |
| P-7     | Climbing Rope     | 199.99  | 3.8       |
| P-8     | Chalk Bag         | 24.5    |           |
+---------+-------------------+---------+-----------+

Time: 0.007529488 seconds. 8 rows.
```

The Chalk Bag document has no `size`, so its weight is `NULL`, which the REPL shows as an empty cell.

Documents have no fixed schema, so Spice reads the first 100 of them when it starts and works out the columns and their types from those.

Now filter the products:

```sql
SELECT name, price FROM products WHERE category = 'cycling' AND price < 100 ORDER BY price;
```

```text
+-------------+---------+
|     name    |  price  |
|   varchar   | float64 |
+-------------+---------+
| Floor Pump  | 42.25   |
| Road Helmet | 89.0    |
+-------------+---------+

Time: 0.006065811 seconds. 2 rows.
```

Spice sends the filter to Cosmos DB, so only the matching documents are read. To see that, put `EXPLAIN` before the query and look for the `CosmosDBExec` line in the plan. It holds the query that Cosmos DB runs, with a `WHERE` clause for `category` and `price`.

## Step 6. Join the containers

Find the revenue of each product category. `UNNEST` turns each order's `items` array into one row per item:

```sql
SELECT p.category, SUM(o.item['quantity'] * p.price) AS revenue
FROM (SELECT id, UNNEST(items) AS item FROM orders) o
JOIN products p ON p.id = o.item['product_id']
GROUP BY p.category
ORDER BY revenue DESC;
```

```text
+----------+---------+
| category | revenue |
|  varchar | float64 |
+----------+---------+
| cycling  | 1381.25 |
| camping  | 674.45  |
| climbing | 273.49  |
+----------+---------+

Time: 0.0087902 seconds. 3 rows.
```

The orders come from the copy in Spice, and the products from Cosmos DB.

## Step 7. Add orders

In another terminal, in the same `cosmosdb` directory, write two more orders to the emulator:

```bash
docker compose run --rm load orders=new-orders.json
```

```text
Wrote 2 documents to store.orders
```

Spice refreshes its copy every 10 seconds. Wait that long, then run the query from Step 6 again:

```text
+----------+---------+
| category | revenue |
|  varchar | float64 |
+----------+---------+
| cycling  | 1423.5  |
| climbing | 697.97  |
| camping  | 674.45  |
+----------+---------+
```

## Step 8. Clean up

Stop Spice with `Ctrl+C`, then remove the emulator, its data, and the image that loaded the documents:

```bash
docker compose --profile tools down --volumes --rmi local
```

## Use your own account

1. In the Azure portal, open your Azure Cosmos DB for NoSQL account, select **Keys**, and copy the primary connection string.
2. Put it in `.env` as `COSMOSDB_CONNECTION_STRING`. That file now holds a real secret, so don't commit it.
3. In `spicepod.yaml`, change each `from` to your own `cosmosdb:<database>.<container>`.

Azure charges for each read, in Request Units. Spice reads the whole container on each refresh, so choose a longer `refresh_check_interval` for a large one.

## Troubleshooting

- **`Transient error from Azure Cosmos DB, retrying`** in the Spice output, with the endpoint `http://localhost:8081`: the emulator isn't running. Start it and load the documents again, as in Step 1, then restart Spice.
- **`docker compose up` reports that port 8081 is already in use**: stop the other program that uses it, or use another port. See [Prerequisites](#prerequisites).
- **The dataset doesn't load because the container is empty**: Spice needs at least one document to work out the columns. Load the documents as in Step 1, and restart Spice.

## Learn more

- [Azure Cosmos DB Data Connector documentation](https://spiceai.org/docs/components/data-connectors/cosmosdb), including how each JSON type is read
- [Azure Cosmos DB deployment guide](https://spiceai.org/docs/components/data-connectors/cosmosdb/deployment)
- [Data acceleration](https://spiceai.org/docs/features/data-acceleration)
