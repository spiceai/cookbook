# Share One Model Between Spice Runtimes

Works with `v2.4+`

A Spice runtime can use a model that another Spice runtime serves. One runtime loads the model, and the others connect to it with a [`spice.ai` model](https://spiceai.org/docs/components/models/spiceai). Applications keep talking to their own runtime, and only one machine needs the memory and GPU for the model.

This recipe runs two runtimes on one computer:

| Directory            | HTTP port | What it does                                                                                |
| -------------------- | --------- | ------------------------------------------------------------------------------------------- |
| [`server/`](./server) | `8090`   | Loads a small model, Qwen2.5-0.5B-Instruct, and serves it to callers that send an API key.   |
| [`app/`](./app)       | `8091`   | Loads no model of its own. Its model `assistant` sends each request to the first runtime.   |

The same `spice.ai` model type connects to models served by the Spice.ai Cloud Platform. See the [documentation](https://spiceai.org/docs/components/models/spiceai) for that setup.

## Prerequisites

- The [Spice CLI](https://spiceai.org/docs/installation), `v2.4` or later.
- About 1 GB of free disk for the model, which Spice downloads from Hugging Face on the first start. No Hugging Face account is needed.

Clone this cookbook repo locally:

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/models/spiceai
```

## Step 1. Start the model server

`server/spicepod.yaml` loads the model and turns on API key authentication:

```yaml
runtime:
  auth:
    api-key:
      enabled: true
      keys:
        - ${ env:MODEL_SERVER_API_KEY }

models:
  - from: huggingface:huggingface.co/Qwen/Qwen2.5-0.5B-Instruct
    name: qwen
```

Create the `.env` file that holds the key, and start the runtime:

```bash
cd server
cp .env.example .env
spice run
```

The first start downloads the model, which can take a few minutes. Wait for these lines before you go on:

```console
2026-12-21T23:21:36.175711Z  INFO runtime::init::model: Model [qwen] deployed, ready for inferencing
2026-12-21T23:21:36.277880Z  INFO runtime: All components are loaded. Spice runtime is ready!
```

## Step 2. Start the application runtime

`app/spicepod.yaml` defines a model named `assistant`:

```yaml
models:
  - from: spice.ai:qwen
    name: assistant
    params:
      spiceai_endpoint: http://localhost:8090
      spiceai_api_key: ${ secrets:MODEL_SERVER_API_KEY }
```

- `from` is `spice.ai:` followed by the model's `name` on the other runtime, here `qwen`.
- `spiceai_endpoint` is the address of the other runtime.
- `spiceai_api_key` is one of the keys the other runtime accepts. Leave it out when that runtime has no authentication.

In a second terminal, from `cookbook/models/spiceai`, start the runtime on ports that the first one does not use:

```bash
cd app
cp .env.example .env
spice run --http-endpoint http://127.0.0.1:8091 -- --flight 127.0.0.1:50052
```

```console
2026-12-21T23:21:36.382629Z  INFO runtime::init::model: Model [assistant] deployed, ready for inferencing
2026-12-21T23:21:36.484743Z  INFO runtime: All components are loaded. Spice runtime is ready!
```

Loading the model sends it one short test request, so the model server has to be ready first.

## Step 3. Use the model

In a third terminal, ask the application runtime a question:

```bash
spice chat --http-endpoint http://localhost:8091 --model assistant "What is the capital of France?"
```

```console
Paris

Time: 0.03s (first token 0.02s). Tokens: 38. Prompt: 36. Completion: 2 (66.46/s).
```

The same model answers the OpenAI-compatible HTTP API. No API key is needed here, because the application runtime has no authentication of its own:

```bash
curl http://localhost:8091/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model": "assistant", "messages": [{"role": "user", "content": "What is the capital of France?"}]}'
```

```json
{"id":"3","choices":[{"index":0,"message":{"content":"The capital of France is Paris.","role":"assistant"},"finish_reason":"stop"}],"created":1797895296,"model":"assistant","system_fingerprint":"local","object":"chat.completion","usage":{"prompt_tokens":36,"completion_tokens":8,"total_tokens":44}}
```

It also works in SQL, through the `ai` function:

```bash
curl http://localhost:8091/v1/sql \
  -d "SELECT ai('Name the capital of France in one word.', 'assistant') AS answer"
```

```json
[{"answer":"Paris."}]
```

A model this small gives short answers and makes mistakes, so your wording can differ.

## Step 4. See the requests arrive at the model server

Each runtime records its model requests in the `runtime.task_history` table. Ask the model server, with its API key, which requests it answered:

```bash
curl http://localhost:8090/v1/sql \
  -H "X-API-Key: change-me" \
  -d "SELECT task, count(*) AS requests FROM runtime.task_history WHERE task = 'ai_completion' GROUP BY task"
```

```json
[{"task":"ai_completion","requests":4}]
```

These are the three questions from Step 3 and the test request from Step 2. A request can take about 10 seconds to appear in the table, so run the command again if it returns `[]` or a smaller number.

A caller without the key is refused:

```bash
curl http://localhost:8090/v1/models
```

```console
Unauthorized
```

## Troubleshooting

When `assistant` does not load, the application runtime logs `Failed to load LLM: assistant` and the reason:

| The message contains              | Cause                                                      | Fix                                                                                  |
| --------------------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `Unauthorized`                    | The key in `app/.env` is not one the model server accepts. | Use the same `MODEL_SERVER_API_KEY` value in `server/.env` and `app/.env`.           |
| `model '<name>' not found`        | The model server has no model with that name.              | Set the part after `spice.ai:` to a model `name` from the server's `spicepod.yaml`. |
| `error sending request`           | The model server is not running.                           | Start the model server first and wait until it is ready.                             |

In `v2.4`, the application runtime does not try again after a failed load. Fix the cause, then restart it.

## Before you use two machines

In this recipe both runtimes accept connections only from your own computer. Before you serve a model to other machines, replace the `change-me` key with a long random value, and [turn on TLS](https://spiceai.org/docs/api/tls) so that the key and the messages are encrypted on the network.

## Clean up

Press `Ctrl+C` in the first two terminals. The model stays in the Hugging Face cache, `~/.cache/huggingface/hub`.
