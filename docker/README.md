# Running in Docker

Works with `v2.0+`

This recipe demonstrates how to run Spice.ai OSS in a container using the official [spiceai/spiceai](https://hub.docker.com/r/spiceai/spiceai) Docker image. It shows how to:

- Extend the [spiceai/spiceai](https://hub.docker.com/r/spiceai/spiceai) Docker image with a desired configuration (`spicepod.yml`, secrets, etc).
- Use Docker Compose to run Spice locally with a sample dataset containerized - [MySQL Sakila Sample Database](https://dev.mysql.com/doc/sakila/en/sakila-structure-tables.html).
- Interact with containerized Spice runtime using Spice CLI tools

## Prerequisites

- Update the `.env` file with your OpenAI API key. If the API key is not available, proceed w/o setting the key and ignore the `Unable to load LLM` warning. Note that the Using Language Model section cannot be tested in this case.
- The `.env` file is copied into the image, so it must be readable by the container user (for example mode `644`, not `600`); otherwise the secrets are not found.
- Docker is installed: [Install Docker Image](https://docs.docker.com/engine/install/)
- Spice CLI is installed: [Getting Started](https://docs.spiceai.org/getting-started)

## Run Spice as a Docker Container

Review Spice Docker image configuration:

```shell
cat Dockerfile
```

Output:

```shell
FROM spiceai/spiceai:latest

# Copy the Spicepod configuration file
COPY spicepod.yaml /app/spicepod.yaml

# Copy the .env.local & .env files
COPY .env* /app/

# Spice runtime start-up arguments
CMD ["--http","0.0.0.0:8090","--metrics", "0.0.0.0:9090","--flight","0.0.0.0:50051"]

EXPOSE 8090
EXPOSE 9090
EXPOSE 50051

# Start the Spicepod

```

> **Note:** Model and embedding support is built into the default `spiceai/spiceai` image from Spice `v2.0.0` onwards, which this recipe needs for the local `hf_minilm` embedding. Spice `v1.x` published this support as a separate `-models` image variant instead (for example `spiceai/spiceai:1.11.6-models`); that variant is no longer published for `v2.x`, so use the plain `latest` tag.

Use Docker Compose to build and run the Docker image:

```shell
docker-compose up --build
```

Output

```shell
 => [spiced internal] load build definition from Dockerfile                       0.0s

...

 ✔ Container spiceai-mysql-sakila  Created                                        0.0s
 ✔ Container spiced-container      Created                                        0.0s
Attaching to spiceai-mysql-sakila, spiced-container
spiceai-mysql-sakila  | 2024-12-19 01:36:24+00:00 [Note] [Entrypoint]: Entrypoint script for MySQL Server 8.1.0-1.el8 started.
spiceai-mysql-sakila  | '/var/lib/mysql/mysql.sock' -> '/var/run/mysqld/mysqld.sock'
spiceai-mysql-sakila  | 2024-12-19T01:36:24.416215Z 0 [System] [MY-015015] [Server] MySQL Server - start.
spiceai-mysql-sakila  | 2024-12-19T01:36:24.544874Z 0 [System] [MY-010116] [Server] /usr/sbin/mysqld (mysqld 8.1.0) starting as process 7
spiceai-mysql-sakila  | 2024-12-19T01:36:24.547827Z 1 [System] [MY-013576] [InnoDB] InnoDB initialization has started.
...
spiced-container      | 2024-12-19T01:36:24.772246Z  INFO runtime::metrics_server: Spice Runtime Metrics listening on 0.0.0.0:9090
spiced-container      | 2024-12-19T01:36:24.772267Z  INFO runtime::flight: Spice Runtime Flight listening on 0.0.0.0:50051
spiced-container      | 2024-12-19T01:36:24.772389Z  INFO runtime::http: Spice Runtime HTTP listening on 0.0.0.0:8090
spiced-container      | 2024-12-19T01:36:24.888666Z  INFO runtime::init::embedding: Embedding Model hf_minilm ready
spiced-container      | 2024-12-19T01:36:24.888807Z  INFO runtime::init::dataset: Dataset films initializing...
spiced-container      | 2024-12-19T01:36:24.888926Z  INFO runtime::init::model: Loading model [openai] from openai:gpt-4o...
spiced-container      | 2024-12-19T01:36:24.889476Z  INFO runtime::init::caching: Initialized sql results cache; max size: 128.00 MiB, item ttl: 1s, hashing algorithm: XXH3, encoding: none
spiced-container      | 2024-12-19T01:36:24.904304Z  INFO runtime::init::dataset: Dataset films registered (mysql:film), acceleration (cayenne), results cache enabled.
spiced-container      | 2024-12-19T01:36:24.905805Z  INFO runtime_table::accelerated::refresh_task: Loading data for dataset films
spiced-container      | 2024-12-19T01:36:28.185593Z  INFO runtime::init::model: Model [openai] deployed, ready for inferencing
```

Observe that the `films` dataset is loaded.

```shell
Dataset films registered (mysql:film), acceleration (cayenne), results cache enabled.
```

You now have Spice running as a Docker container with Flight and HTTP ports exposed on ports `50051` and `8090`. Run `spice status` to access Spice.ai runtime information.

```shell
http                 0.0.0.0:8090                   Ready
flight               0.0.0.0:50051                  Ready
metrics              0.0.0.0:9090                   Ready
opentelemetry        0.0.0.0:50051                  Ready
```

> **Note:** OpenTelemetry is served on the same gRPC port as Flight, so both rows report the Flight endpoint.

### SQL Search

Run `spice sql` and execute the following query to select the top 5 films with the highest average rental score.

```sql
SELECT
  title,
  AVG(rental_rate) AS avg_rental_rate
FROM films
GROUP BY title
ORDER BY avg_rental_rate DESC, title
LIMIT 5;
```

Output:

```shell
+------------------+-----------------+
|       title      | avg_rental_rate |
|      varchar     |   decimal(8,6)  |
+------------------+-----------------+
| ACE GOLDFINGER   | 4.990000        |
| AIRPLANE SIERRA  | 4.990000        |
| AIRPORT POLLOCK  | 4.990000        |
| ALADDIN CALENDAR | 4.990000        |
| ALI FOREVER      | 4.990000        |
+------------------+-----------------+
```

### Intelligent search

Run `spice search`

```shell
search> animals
 Rank  Key  Match                                                                                             Score   Dataset
 1     857  A Touching Reflection of a Crocodile And a Dog who must Chase a Hunter in An Abandoned Fun House  0.7381  spice.public.films
 2     642  A Amazing Saga of a Dog And a A Shark who must Challenge a Cat in The Sahara Desert               0.7374  spice.public.films
 3     539  A Boring Display of a Moose And a Squirrel who must Outrace a Teacher in A Shark Tank             0.7345  spice.public.films
 ...

Time: 0.014 seconds. 10 results.
```

Or using API: https://docs.spiceai.org/api/HTTP/post-search

```shell
curl -X POST http://localhost:8090/v1/search \
  -H "Content-Type: application/json" \
  -d '{
  "text": "animals",
  "additional_columns": ["release_year", "title", "rental_rate"],
  "limit": 3
  }'
```

```json
{
  "results": [
    {
      "matches": {
        "description": [
          "A Touching Reflection of a Crocodile And a Dog who must Chase a Hunter in An Abandoned Fun House"
        ]
      },
      "data": {
        "title": "STRICTLY SCARFACE",
        "rental_rate": 2.99,
        "release_year": 2006
      },
      "primary_key": {
        "film_id": 857
      },
      "_score": 0.7381306730469896,
      "dataset": "spice.public.films"
    },
    {
      "matches": {
        "description": [
          "A Amazing Saga of a Dog And a A Shark who must Challenge a Cat in The Sahara Desert"
        ]
      },
      "data": {
        "title": "ORDER BETRAYED",
        "release_year": 2006,
        "rental_rate": 2.99
      },
      "primary_key": {
        "film_id": 642
      },
      "_score": 0.7373867913945664,
      "dataset": "spice.public.films"
    },
    {
      "matches": {
        "description": [
          "A Boring Display of a Moose And a Squirrel who must Outrace a Teacher in A Shark Tank"
        ]
      },
      "data": {
        "rental_rate": 2.99,
        "title": "LUCK OPUS",
        "release_year": 2006
      },
      "primary_key": {
        "film_id": 539
      },
      "_score": 0.7344746282268575,
      "dataset": "spice.public.films"
    }
  ],
  "duration_ms": 13
}
```

On Spice `v2.5+`, each result also carries a `primary_key` object, and `spice search` adds a `Key` column.

Each entry in `matches` is a list: a column can contribute more than one highlight to a single row, so the runtime always returns the highlights as an array.

> **Version note:** The relevance score is returned in the `_score` field (leading underscore) on Spice `v2.0+`. On `v1.x` it was returned as `score` (no underscore).
>
> The matches and scores above are from Spice `v2.2.1+`. Earlier releases padded every input to the fixed length declared in the embedding model's `tokenizer.json`, so the padding dominated the vector of a short description and the search returned less relevant results with tightly clustered scores near `0.89`. See the [v2.2.1 release notes](https://github.com/spiceai/spiceai/releases/tag/v2.2.1).

### Using Language Model

Run `spice chat`

```shell
Using model: openai
chat> what datasets you have access to
I have access to the following dataset:

- **Films Dataset**: Available in the `spice.public.films` table.

chat> what is the average rental duration
The average rental duration is approximately 4.99 days.
```
