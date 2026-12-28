# Share One Embedding Model Between Spice Runtimes

Works with `v2.4.5+`

A Spice runtime can use an embedding model that another Spice runtime serves. An embedding model turns a piece of text into a list of numbers, called an embedding, so that texts with similar meanings get similar numbers. One runtime loads the model, and the others connect to it with a [`spice.ai` embedding model](https://spiceai.org/docs/components/embeddings/spiceai). Only one machine needs the memory for the model, and every application gets the same embedding for the same text.

This recipe runs two runtimes on one computer:

| Directory             | HTTP port | What it does                                                                                             |
| --------------------- | --------- | -------------------------------------------------------------------------------------------------------- |
| [`server/`](./server) | `8090`    | Loads a small model, all-MiniLM-L6-v2, and creates embeddings for callers that send an API key.          |
| [`app/`](./app)       | `8091`    | Stores eight help articles and searches them by meaning. It asks the first runtime for every embedding.  |

The same `spice.ai` type connects to embedding models served by the Spice.ai Cloud Platform. See the [documentation](https://spiceai.org/docs/components/embeddings/spiceai) for that setup.

## Prerequisites

- The [Spice CLI](https://spiceai.org/docs/installation), `v2.4.5` or later.
- `curl`.
- About 100 MB of free disk for the model, which Spice downloads from Hugging Face on the first start. No Hugging Face account is needed.

Clone this cookbook repo locally:

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/embeddings/spiceai
```

## Step 1. Start the embedding server

`server/spicepod.yaml` loads the model and turns on API key authentication:

```yaml
runtime:
  auth:
    api-key:
      enabled: true
      keys:
        - ${ env:EMBEDDING_SERVER_API_KEY }

embeddings:
  - from: huggingface:huggingface.co/sentence-transformers/all-MiniLM-L6-v2
    name: minilm
```

Create the `.env` file that holds the key, and start the runtime:

```bash
cd server
cp .env.example .env
spice run
```

Wait for these lines before you go on:

```console
2026-12-28T17:21:45.896606Z  INFO runtime::init::embedding: Embedding Model minilm ready
2026-12-28T17:21:46.000546Z  INFO runtime: All components are loaded. Spice runtime is ready!
```

## Step 2. Start the application runtime

`app/spicepod.yaml` defines an embedding model named `shared_embeddings`, and uses it on the articles in [`articles.csv`](./app/articles.csv):

```yaml
embeddings:
  - from: spice.ai:minilm
    name: shared_embeddings
    params:
      spiceai_endpoint: http://localhost:8090
      spiceai_api_key: ${ secrets:EMBEDDING_SERVER_API_KEY }

datasets:
  - from: file:articles.csv
    name: articles
    acceleration:
      enabled: true
    columns:
      - name: body
        embeddings:
          - from: shared_embeddings
            row_id: id
```

- `from` is `spice.ai:` followed by the model's `name` on the other runtime, here `minilm`.
- `spiceai_endpoint` is the address of the other runtime.
- `spiceai_api_key` is one of the keys the other runtime accepts. Leave it out when that runtime has no authentication.
- `columns` tells Spice to embed the `body` of each article. `row_id` is the column that identifies a row.
- `acceleration` stores the articles and their embeddings in the application runtime, so a search asks the server to embed only the search text.

In a second terminal, from `cookbook/embeddings/spiceai`, start the runtime on ports that the first one does not use:

```bash
cd app
cp .env.example .env
spice run --http-endpoint http://127.0.0.1:8091 -- --flight 127.0.0.1:50052
```

```console
2026-12-28T17:21:46.962128Z  INFO runtime::init::embedding: Embedding Model shared_embeddings ready
2026-12-28T17:21:47.394479Z  INFO runtime_table::accelerated::refresh_task: Loaded 8 rows (13.00 kiB) for dataset articles in 23ms.
2026-12-28T17:21:47.472621Z  INFO runtime: All components are loaded. Spice runtime is ready!
```

## Step 3. Search by meaning

In a third terminal, open the SQL REPL on the application runtime:

```bash
spice sql --endpoint http://127.0.0.1:50052
```

Search the articles for a phrase that none of them contains:

```sql
SELECT id, title, _score FROM vector_search(articles, 'I want my money back') ORDER BY _score DESC LIMIT 3;
```

```console
+-------+--------------------------+--------------------+
|   id  |           title          |       _score       |
| int64 |          varchar         |       float64      |
+-------+--------------------------+--------------------+
| 4     | Ask for a refund         | 0.6945780722575736 |
| 1     | Reset your password      | 0.6216497866242936 |
| 3     | Update your card details | 0.5709836249301403 |
+-------+--------------------------+--------------------+

Time: 0.012489667 seconds. 3 rows.
```

The refund article comes first. `_score` says how close each article is to the search text: higher is closer. Scores can differ in the last digits between machines.

Try another one:

```sql
SELECT id, title, _score FROM vector_search(articles, 'someone else is using my login') ORDER BY _score DESC LIMIT 3;
```

```console
+-------+-----------------------------------+--------------------+
|   id  |               title               |       _score       |
| int64 |              varchar              |       float64      |
+-------+-----------------------------------+--------------------+
| 2     | Turn on two-factor authentication | 0.7270673526858669 |
| 1     | Reset your password               | 0.7094490229980761 |
| 8     | Close your account                | 0.6010291397215313 |
+-------+-----------------------------------+--------------------+

Time: 0.011191292 seconds. 3 rows.
```

Type `exit` to leave the REPL.

## Step 4. Create embeddings over HTTP

Applications can use the shared model through the OpenAI-compatible API of their own runtime. No API key is needed here, because the application runtime has no authentication of its own:

```bash
curl http://localhost:8091/v1/embeddings \
  -H "Content-Type: application/json" \
  -d '{"model": "shared_embeddings", "input": "I want my money back"}'
```

The response holds the embedding, a list of 384 numbers for this model, and the number of tokens read. It is shortened here:

```json
{"object":"list","model":"shared_embeddings","data":[{"index":0,"object":"embedding","embedding":[-0.058734,0.07239686,-0.030144693, ...]}],"usage":{"prompt_tokens":7,"total_tokens":7}}
```

## Step 5. See the requests arrive at the embedding server

Each runtime records its embedding requests in the `runtime.task_history` table. Ask the embedding server, with its API key, how many requests it answered:

```bash
curl http://localhost:8090/v1/sql \
  -H "X-API-Key: change-me" \
  -d "SELECT task, count(*) AS requests FROM runtime.task_history WHERE task = 'text_embed' GROUP BY task"
```

```json
[{"task":"text_embed","requests":6}]
```

These are two test requests that Spice sends when it loads the model, one request for all eight articles, the two searches from Step 3, and the request from Step 4. A request can take about 10 seconds to appear in the table, so run the command again if it returns `[]` or a smaller number.

A caller without the key is refused:

```bash
curl http://localhost:8090/v1/models
```

```console
Unauthorized
```

## Troubleshooting

When `shared_embeddings` does not load, the application runtime tries again for about 4 minutes. Then it logs `Failed to load Embedding Model shared_embeddings` and the reason, and the `articles` dataset does not load either:

| The message contains    | Cause                                                          | Fix                                                                                 |
| ----------------------- | -------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| `Unauthorized`          | The key in `app/.env` is not one the embedding server accepts. | Use the same `EMBEDDING_SERVER_API_KEY` value in `server/.env` and `app/.env`.      |
| `model not found`       | The embedding server has no embedding model with that name.    | Set the part after `spice.ai:` to an embedding `name` from the server's `spicepod.yaml`. |
| `error sending request` | The embedding server is not running.                           | Start the embedding server first and wait until it is ready.                        |

You do not have to wait for the final message: `Unauthorized` and `model not found` also appear in the log during those minutes.

In `v2.4`, the application runtime gives up after that message. Fix the cause, then restart it.

## Before you use two machines

In this recipe both runtimes accept connections only from your own computer. Before you serve a model to other machines, replace the `change-me` key with a long random value, and [turn on TLS](https://spiceai.org/docs/api/tls) so that the key and the texts are encrypted on the network.

To change the model on the server, restart the application runtimes too. Embeddings from two models cannot be compared, so each application has to embed its data again with the new model.

## Clean up

Press `Ctrl+C` in the first two terminals. The model stays in the Hugging Face cache, `~/.cache/huggingface/hub`.

## Learn more

- [Spice.ai embedding models](https://spiceai.org/docs/components/embeddings/spiceai)
- [Vector search](https://spiceai.org/docs/features/search/vector-search)
- [Share one chat model between Spice runtimes](../../models/spiceai/README.md)
- [Load an embedding model from local files](../filesystem/README.md)
