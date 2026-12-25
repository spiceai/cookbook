# Local Embedding Model

Works with `v2.4+`

This recipe searches text by meaning with an embedding model that Spice loads from files on your disk. An embedding model turns a piece of text into a list of numbers, called an embedding, so that texts with similar meanings get similar numbers. The model runs inside Spice: no account or API key is needed, and once the files are downloaded, the text you embed and search stays on your machine.

To have Spice download a model from Hugging Face for you, see [Hugging Face embedding models](https://spiceai.org/docs/components/embeddings/huggingface) instead.

## Prerequisites

- [Spice CLI](https://spiceai.org/docs/installation) installed.
- `curl`.

Clone this repository and change into the recipe's directory:

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/embeddings/filesystem
```

## Step 1. Download the model

Download [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), a small English model of about 90 MB, into the `all-minilm-l6-v2` folder:

```bash
BASE_URL="https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
curl -fL --create-dirs --output-dir all-minilm-l6-v2 --remote-name-all \
  "$BASE_URL/config.json" \
  "$BASE_URL/tokenizer.json" \
  "$BASE_URL/model.safetensors"
```

Spice needs all three files: `model.safetensors` holds the model's weights, `config.json` describes its structure, and `tokenizer.json` says how to split text into tokens, the word pieces the model reads.

## Step 2. Look at the Spicepod

The [spicepod.yaml](./spicepod.yaml) loads the model, and uses it on the eight help articles in [articles.csv](./articles.csv):

```yaml
embeddings:
  - from: file:all-minilm-l6-v2/model.safetensors
    name: local_embeddings
    files:
      - path: all-minilm-l6-v2/config.json
      - path: all-minilm-l6-v2/tokenizer.json
    params:
      pooling: mean
      max_seq_length: 256

datasets:
  - from: file:articles.csv
    name: articles
    acceleration:
      enabled: true
    columns:
      - name: body
        embeddings:
          - from: local_embeddings
            row_id: id
```

- `from` is the path of the weights file, and `files` lists the other two. The paths are relative to the directory you start Spice in.
- `pooling` is how the model combines its tokens into one embedding, and `max_seq_length` is the longest text it accepts, in tokens. Each model has its own values. For this model they are in [`1_Pooling/config.json`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/main/1_Pooling/config.json) and [`sentence_bert_config.json`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/main/sentence_bert_config.json) on Hugging Face.
- `columns` tells Spice to embed the `body` of each article. `row_id` is the column that identifies a row.
- `acceleration` stores the articles and their embeddings locally, so a search embeds only the search text.

## Step 3. Start Spice

```bash
spice run
```

When the model and the articles are loaded, the runtime logs these lines, among others:

```console
INFO runtime::init::embedding: Embedding Model local_embeddings ready
INFO runtime_table::accelerated::refresh_task: Loaded 8 rows (13.00 kiB) for dataset articles in 23ms.
INFO runtime: All components are loaded. Spice runtime is ready!
```

If the model does not load, see [Troubleshooting](#troubleshooting).

## Step 4. Search by meaning

In another terminal, open the SQL REPL:

```bash
spice sql
```

First, look for a phrase the way a keyword search would:

```sql
SELECT id, title FROM articles WHERE body LIKE '%money back%';
```

```console
No results.

Time: 0.001303541 seconds.
```

No article contains those words. Now search for the same request by meaning:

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

Time: 0.011259459 seconds. 3 rows.
```

The refund article comes first. `_score` says how close each article is to the search text: higher is closer. Scores can differ in the last digits between machines.

Try a search that shares no important word with its answer:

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

Time: 0.010331625 seconds. 3 rows.
```

Type `exit` to leave the REPL.

## Step 5. Create embeddings over HTTP

Applications can use the same model through Spice's OpenAI-compatible API:

```bash
curl -s http://localhost:8090/v1/embeddings \
  -H 'Content-Type: application/json' \
  -d '{"model": "local_embeddings", "input": "I want my money back"}'
```

The response holds the embedding, a list of 384 numbers for this model, and the number of tokens read. It is shortened here:

```json
{"object":"list","model":"local_embeddings","data":[{"index":0,"object":"embedding","embedding":[-0.058734,0.07239686,-0.030144693, ...]}],"usage":{"prompt_tokens":7,"total_tokens":7}}
```

To call Spice from Python with the OpenAI SDK, see the [OpenAI SDK recipe](../../openai_sdk/README.md).

## Use another model

Download the model's `config.json`, `tokenizer.json`, and `model.safetensors` into a folder, and change the paths, `pooling`, and `max_seq_length` in `spicepod.yaml`. Keep the name `model.safetensors`: weights under another name do not load, and neither do GGUF files. [Local embedding models](https://spiceai.org/docs/components/embeddings/local) lists the files and settings Spice accepts.

## Troubleshooting

**`Cross-device link (os error 18)`**

Spice v2.4 links the model files into your system's temporary directory while it loads them, which fails when that directory is on another disk or volume than this recipe. Stop Spice, and start it with a temporary directory next to the model:

```bash
mkdir -p tmp
TMPDIR="$PWD/tmp" spice run
```

**`No such file or directory`**

Start Spice in the `embeddings/filesystem` directory, and check that `ls all-minilm-l6-v2` lists the three files from Step 1.

## Clean up

Press `Ctrl+C` in the terminal that runs Spice, then delete the model and the data Spice stored:

```bash
rm -rf all-minilm-l6-v2 .spice tmp
```

## Learn more

- [Local embedding models](https://spiceai.org/docs/components/embeddings/local) and their [deployment guide](https://spiceai.org/docs/components/embeddings/local/deployment)
- [Vector search](https://spiceai.org/docs/features/search/vector-search)
- [Hybrid search recipe](../../search/hybrid/README.md), which combines keyword and vector search
