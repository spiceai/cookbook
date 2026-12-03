# Offline Search Evals

Works with `v2.5+`.

Spice provides [search within SQL](https://spice.ai/learn/hybrid-search), executed natively in the query engine. Search indexes are defined atop datasets and views in the `spicepod.yaml` and search pipelines run directly in SQL. See the [hybrid search cookbook](../hybrid/README.md) for details.

This cookbook focuses on evaluating search configurations offline. 

## Prerequisites

- Spice CLI `v2.5+`. Follow [Getting Started](https://spiceai.org/docs/getting-started).
- An OpenAI API key, and a TypeSafe API key for step 6.
- [uv](https://docs.astral.sh/uv/), to run `save_run.py` in step 5.

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/search/offline_evals
cp .env.example .env   # then set OPENAI_API_KEY, TYPESAFE_API_KEY and SPICE_API_KEY
```

## Step 1. Search a dataset
The root `spicepod.yaml` loads the [MTEB SciFact](https://huggingface.co/datasets/mteb/scifact) corpus, with a full text search index.

```bash
spice run
```

In a second terminal, run a full-text search:

```bash
spice sql
```

```sql
SELECT _id, title, _score FROM text_search(corpus, 'vitamin D deficiency', text, limit => 5);
```

```text
+----------+--------------------------------------------------------------------------------------------------------------------+--------------------+
|    _id   |                                                        title                                                       |       _score       |
+----------+--------------------------------------------------------------------------------------------------------------------+--------------------+
| 23267371 | Vitamin D: The "sunshine" vitamin.                                                                                 | 19.45318603515625  |
| 30720103 | Vitamin D status: measurement, interpretation, and clinical application.                                           | 19.203651428222656 |
| 275294   | Environmental factors that influence the cutaneous production of vitamin D                                         | 18.27470588684082  |
| 21553394 | Vitamin D and obesity: current perspectives and future directions.                                                 | 17.69023323059082  |
| 13312471 | Vitamin D insufficiency and the blunted PTH response in established osteoporosis: the role of magnesium deficiency | 17.42413330078125  |
+----------+--------------------------------------------------------------------------------------------------------------------+--------------------+
```


## Step 2. Add a search pipeline

Keep `spice run` running. In `spicepod.yaml`, uncomment `dependencies:` and `llm_rerank`:

**Before**
```yaml
# dependencies:
#   - llm_rerank
#   - mteb/scifact
#   - offline_eval
#   - eval_runs
```

**After**
```yaml
dependencies:
  - llm_rerank
#   - mteb/scifact
#   - offline_eval
#   - eval_runs
```

The spice runtime will load these new components. 
```text
INFO runtime::datafusion::udf: Registered user table function name=search_pipeline from=sql
INFO runtime::init::model: Model [luna] deployed, ready for inferencing
```

Call the pipeline like any table:

```sql
SELECT _id, title, _score FROM search_pipeline('vitamin D deficiency') limit 5;
```

```text
+----------+---------------------------------------------------------------------------------------------------------------------+--------------------+
| _id      | title                                                                                                               | _score             |
+----------+---------------------------------------------------------------------------------------------------------------------+--------------------+
| 21557614 | Pleiotropic effects of statins.                                                                                     | 1.0                |
| 22420524 | Statin use and risk of gallstone disease followed by cholecystectomy.                                               | 0.9900000095367432 |
| 7552215  | Long term pharmacotherapy for obesity and overweight: updated meta-analysis.                                        | 0.9900000095367432 |
| 4687948  | HMG-CoA reductase inhibitors and the risk of hip fractures in elderly patients.                                     | 0.9800000190734863 |
| 13774178 | Metabolomics study of the therapeutic mechanism of Schisandra Chinensis lignans in diet-induced hyperlipidemia mice | 0.9700000286102295 |
+----------+---------------------------------------------------------------------------------------------------------------------+--------------------+
```

## Step 3. Add the offline evaluation

The dataset we have been search upon, is apart of a well known, open source benchmark [MTEB](https://huggingface.co/mteb). Because of this, there are search queries with predefined, correct answers. We can use these questions to measure the impact of adding a reranker model, upgrading the underlying model, or changing rerankers entirely. 

In `spicepod.yaml`, uncomment `mteb/scifact` and `offline_eval`:

**Before**
```yaml
dependencies:
  - llm_rerank
#   - mteb/scifact
#   - offline_eval
#   - eval_runs
```

**After**
```yaml
dependencies:
  - llm_rerank
  - mteb/scifact
  - offline_eval
#   - eval_runs
```

`mteb/scifact` loads the benchmark: the test queries (`test_queries`) and the relevance judgments (`relevance_data`). `offline_eval` reads these two datasets, and does not depend on SciFact. To evaluate on a different benchmark, replace `mteb/scifact` with a spicepod that gives `test_queries` (`_id`, `text`) and `relevance_data` (`query-id`, `corpus-id`, `score`).

This reload will take more time. It will load the MTEB questions and correct answers, then run each question against our `search_pipeline(query)`, and calculating the statistical accuracy of our results. 

The important log lines look similar to these. `search_results` completes, then the views that depend on it (such as `query_metrics` and `retrieval_metrics`) register:
```text
2026-12-03T07:50:48.572894Z  INFO runtime_table::accelerated::refresh_task: Loaded 100 rows (4.33 kiB) for view search_results in 4s 752ms.
2026-12-03T07:50:49.242202Z  INFO runtime::datafusion: View query_metrics registered.
2026-12-03T07:50:49.245810Z  INFO runtime::datafusion: View retrieval_metrics registered.
```

100 rows is 10 queries: `search_pipeline(query)` gives 10 rows for each query.

## Step 4. Explore the results
Because the `search_results` are evaluated once, we can explore the results without rerunning any `search_pipeline` requests. 
Since spice supports views and UDTFs, important or interesting SQL can be stored and shared. `spicepods/offline_eval/spicepod.yaml` defines several views atop `search_pipeline`:

```sql
SELECT k, ROUND(ndcg, 4) AS ndcg, ROUND(recall, 4) AS recall, ROUND(mrr, 4) AS mrr, ROUND(precision, 4) AS precision
FROM retrieval_metrics
WHERE k IN (1, 3, 5, 10)
ORDER BY k;
```
```
+-------+---------+---------+---------+-----------+
|   k   |   ndcg  |  recall |   mrr   | precision |
| int64 | float64 | float64 | float64 |  float64  |
+-------+---------+---------+---------+-----------+
| 1     | 0.7     | 0.6333  | 0.7     | 0.7       |
| 3     | 0.7396  | 0.7667  | 0.75    | 0.3       |
| 5     | 0.7396  | 0.7667  | 0.75    | 0.18      |
| 10    | 0.7396  | 0.7667  | 0.75    | 0.09      |
+-------+---------+---------+---------+-----------+
```

A mean can hide a lot. How are the queries spread?

```sql
SELECT bucket, queries
FROM ndcg_distribution
WHERE k = 10
ORDER BY queries DESC;
```
```
+---------------+---------+
|     bucket    | queries |
|    varchar    |  int64  |
+---------------+---------+
| perfect       | 12      |
| miss (0)      | 4       |
| good (>= 0.5) | 4       |
+---------------+---------+
```

Which queries find no relevant document in the top 10?

```sql
SELECT query_id, text AS query
FROM missed_queries
WHERE k = 10
ORDER BY query_id;
```
```
+----------+------------------------------------------------------------------------------------------------------+
| query_id |                                                 query                                                |
|  varchar |                                                varchar                                               |
+----------+------------------------------------------------------------------------------------------------------+
| 1        | 0-dimensional biomaterials show inductive properties.                                                |
| 1041     | Replacement of histone H2A with H2A.Z slows gene activation in yeasts by stabilizing +1 nucleosomes. |
+----------+------------------------------------------------------------------------------------------------------+
```

For one query, compare what the search returned with what a person judged relevant (we will use `query_id=1` from above):

```sql
SELECT r.kind, r.rank, c.title
FROM result_comparison r 
JOIN corpus c ON c._id = r.corpus_id
WHERE 
  r.query_id = '1' AND 
  (r.kind = 'expected' OR r.rank <= 3) -- Compare expected vs top-3 from `search_pipeline` (instead of all 10).
ORDER BY r.kind, r.rank;
```
```
+----------+-------+-------------------------------------------------------------------------------------------------------------------------------------------------+
|   kind   |  rank |                                                                      title                                                                      |
|  varchar | int64 |                                                                     varchar                                                                     |
+----------+-------+-------------------------------------------------------------------------------------------------------------------------------------------------+
| expected |       | New opportunities: the use of nanotechnologies to manipulate and track stem cells.                                                              |
| returned | 1     | A graphene-based platform for induced pluripotent stem cells culture and differentiation.                                                       |
| returned | 2     | In situ regulation of DC subsets and T cells mediates tumor regression in mice.                                                                 |
| returned | 3     | The carboxyl terminus of human cytomegalovirus-encoded 7 transmembrane receptor US28 camouflages agonism by mediating constitutive endocytosis. |
+----------+-------+-------------------------------------------------------------------------------------------------------------------------------------------------+
```

### Task History
The above data exploration solely considers the quality of the search result. There are also non-functional factors an engineer will care about. For example, adding a reranker will increase latency of a search result, and some rerankers moreso than others.


```sql
SELECT task, input, start_time, ROUND(duration_ms) AS duration_ms
FROM eval_latency
ORDER BY start_time;
```
```
+----------------------+-------------------------------------------------------------------------------------------------------------------------------------------------------------+-----------------------------+-------------+
|         task         |                                                                            input                                                                            |          start_time         | duration_ms |
|        varchar       |                                                                           varchar                                                                           |     timestamp[ns] (UTC)     |   float64   |
+----------------------+-------------------------------------------------------------------------------------------------------------------------------------------------------------+-----------------------------+-------------+
| acceleration_refresh | search_results                                                                                                                                              | 2026-11-28T01:03:54.335106Z | 4444.0      |
| rerank               | 0-dimensional biomaterials show inductive properties.                                                                                                       | 2026-11-28T01:03:54.345418Z | 670.0       |
| rerank               | All hematopoietic stem cells segregate their chromosomes randomly.                                                                                          | 2026-11-28T01:03:55.040523Z | 337.0       |
| rerank               | Radioiodine treatment of non-toxic multinodular goitre reduces thyroid volume.                                                                              | 2026-11-28T01:03:55.402249Z | 645.0       |
| rerank               | Rapamycin decreases the concentration of triacylglycerols in fruit flies.                                                                                   | 2026-11-28T01:03:56.074465Z | 626.0       |
| rerank               | Rapid phosphotransfer rates govern fidelity in two component systems                                                                                        | 2026-11-28T01:03:56.725495Z | 422.0       |
| rerank               | Rapid up-regulation and higher basal expression of interferon-induced genes increase survival of granule cell neurons that are infected by West Nile virus. | 2026-11-28T01:03:57.173128Z | 182.0       |
| rerank               | Rapid up-regulation and higher basal expression of interferon-induced genes reduce survival of granule cell neurons that are infected by West Nile virus.   | 2026-11-28T01:03:57.377029Z | 263.0       |
| rerank               | Recurrent mutations occur frequently within CTCF anchor sites adjacent to oncogenes.                                                                        | 2026-11-28T01:03:57.662747Z | 361.0       |

...
```

## Step 5. Save the run

`search_results` holds one run of `search_pipeline`. When the pipeline changes and `search_results` is refreshed, the old results are replaced. To compare pipelines, save each run to a table in Spice before you change the pipeline.

The `eval_runs` spicepod adds a [`sink`](https://spiceai.org/docs/components/data-connectors/sink) dataset with the same name. A `sink` has no source: the rows written to it are kept in its acceleration, a local Cayenne file.

```text
                    search_results (one run)
                            │
          save_run.py (1st run)  ·  INSERT INTO (later runs)
                            ▼
eval_runs (sink, Cayenne file): pipeline · run_at · query_id · corpus_id · score · rank
                            │
                            ▼
              run_metrics(): nDCG, recall, MRR, precision for each run
```

Flight `DoPut` needs an API key with write access. In `spicepod.yaml`, uncomment `auth` and `eval_runs`:

**Before**
```yaml
  # auth:
  #   api-key:
  #     enabled: true
  #     keys:
  #       - ${ secrets:SPICE_API_KEY }:rw

dependencies:
  - llm_rerank
  - mteb/scifact
  - offline_eval
#   - eval_runs
```

**After**
```yaml
  auth:
    api-key:
      enabled: true
      keys:
        - ${ secrets:SPICE_API_KEY }:rw

dependencies:
  - llm_rerank
  - mteb/scifact
  - offline_eval
  - eval_runs
```

Set `SPICE_API_KEY` in `.env` to a value of your choice. Stop `spice run` with `Ctrl+C` and start it again, so that the runtime uses the key. `search_results` is kept in a file, so the restart does not run the pipeline again.

In the second terminal, give the CLI the same key:

```bash
export SPICE_API_KEY=<the value in .env>
```

A `sink` gets its schema from its first write, and the first write must come over [Arrow Flight](https://spiceai.org/docs/api/arrow-flight) `DoPut`. `save_run.py` reads `search_results` from Spice and writes the rows back to `eval_runs`, with the name of the pipeline and the time of the save. The Arrow record batches go back unchanged. It needs [uv](https://docs.astral.sh/uv/), which installs `pyarrow` for it:

```bash
uv run save_run.py llm_rerank
```

```text
Saved 100 rows to eval_runs as pipeline 'llm_rerank'.
```

## Step 6. Change the search pipeline

Lets try a different reranker.

**Before**
```yaml
dependencies:
  - llm_rerank
  - mteb/scifact
  - offline_eval
  - eval_runs
```

**After**
```yaml
dependencies:
  - jev_rerank
  - mteb/scifact
  - offline_eval
  - eval_runs
```

Because `search_results` are stored in a file-based acceleration, they will not immediately rerun. Rerun them by refreshing the table.

```bash
spice refresh search_results
```

```text
2026-12-03T07:54:19.005015Z  INFO runtime_table::accelerated::refresh_task: Loading data for view search_results
2026-12-03T07:54:21.807225Z  INFO runtime_table::accelerated::refresh_task: Loaded 100 rows (4.33 kiB) for view search_results in 2s 802ms.
```

`eval_runs` exists now, so save this run in SQL. The `INSERT INTO` runs inside Spice: the query writes its Arrow record batches directly to the Cayenne file of `eval_runs`. `now()` has one value for each statement, so all rows of a run have the same `run_at`.

```sql
INSERT INTO eval_runs
SELECT 'jev_rerank' AS pipeline, now() AS run_at, *
FROM search_results;
```

```text
+--------+
|  count |
| uint64 |
+--------+
| 100    |
+--------+
```

## Step 7. Compare the runs

`run_metrics()` calculates the metrics of `retrieval_metrics` for each run in `eval_runs`:

```sql
SELECT pipeline, run_at, ROUND(ndcg, 4) AS ndcg, ROUND(recall, 4) AS recall, ROUND(mrr, 4) AS mrr, ROUND(precision, 4) AS precision
FROM run_metrics()
WHERE k = 10
ORDER BY run_at;
```

```text
+------------+----------------------------+---------+---------+---------+-----------+
|  pipeline  |           run_at           |   ndcg  |  recall |   mrr   | precision |
|   varchar  |        timestamp[ns]       | float64 | float64 | float64 |  float64  |
+------------+----------------------------+---------+---------+---------+-----------+
| llm_rerank | 2026-12-03T07:51:14.833812 | 0.7396  | 0.7667  | 0.75    | 0.09      |
| jev_rerank | 2026-12-03T07:54:34.133005 | 0.7765  | 0.7667  | 0.8     | 0.09      |
+------------+----------------------------+---------+---------+---------+-----------+
```

Compare the most recent run of each pipeline, for each cutoff:

```sql
WITH latest AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY pipeline, k ORDER BY run_at DESC) AS n
  FROM run_metrics()
)
SELECT j.k,
       ROUND(j.ndcg, 4) AS jev_ndcg,
       ROUND(l.ndcg, 4) AS llm_ndcg,
       ROUND(j.ndcg - l.ndcg, 4) AS ndcg_diff,
       ROUND(j.recall - l.recall, 4) AS recall_diff,
       ROUND(j.mrr - l.mrr, 4) AS mrr_diff
FROM latest j
JOIN latest l ON l.k = j.k AND l.n = 1 AND l.pipeline = 'llm_rerank'
WHERE j.n = 1 AND j.pipeline = 'jev_rerank' AND j.k IN (1, 3, 5, 10)
ORDER BY j.k;
```

```text
+-------+----------+----------+-----------+-------------+----------+
|   k   | jev_ndcg | llm_ndcg | ndcg_diff | recall_diff | mrr_diff |
| int64 |  float64 |  float64 |  float64  |   float64   |  float64 |
+-------+----------+----------+-----------+-------------+----------+
| 1     | 0.8      | 0.7      | 0.1       | 0.1         | 0.1      |
| 3     | 0.7765   | 0.7396   | 0.0369    | 0.0         | 0.05     |
| 5     | 0.7765   | 0.7396   | 0.0369    | -0.0        | 0.05     |
| 10    | 0.7765   | 0.7396   | 0.0369    | 0.0         | 0.05     |
+-------+----------+----------+-----------+-------------+----------+
```

TypeSafe's `jev` reranker puts a relevant document first for one more of the 10 queries (nDCG@1 goes from 0.7 to 0.8), and it finds the same relevant documents in the top 10 (recall does not change). With 10 queries, one query moves a mean by 0.1, so evaluate more queries before you make a decision.

The saved runs stay in `eval_runs` after a restart. Save each new pipeline with the same `INSERT INTO`, and the comparison grows with it.

Similar, we can compare latencies. `eval_latency` shows the most recent refresh of `search_results`:

```sql
SELECT task, input, start_time, ROUND(duration_ms) AS duration_ms
FROM eval_latency
ORDER BY start_time;
```

```text
+----------------------+-------------------------------------------------------------------------------------------------------------------------------------------------------------+-----------------------------+-------------+
|         task         |                                                                            input                                                                            |          start_time         | duration_ms |
|        varchar       |                                                                           varchar                                                                           |     timestamp[ns] (UTC)     |   float64   |
+----------------------+-------------------------------------------------------------------------------------------------------------------------------------------------------------+-----------------------------+-------------+
| acceleration_refresh | search_results                                                                                                                                              | 2026-12-03T07:54:19.004949Z | 2803.0      |
| rerank               | 0-dimensional biomaterials show inductive properties.                                                                                                       | 2026-12-03T07:54:19.026267Z | 300.0       |
| rerank               | All hematopoietic stem cells segregate their chromosomes randomly.                                                                                          | 2026-12-03T07:54:19.349698Z | 249.0       |
| rerank               | Radioiodine treatment of non-toxic multinodular goitre reduces thyroid volume.                                                                              | 2026-12-03T07:54:19.623250Z | 285.0       |
| rerank               | Rapamycin decreases the concentration of triacylglycerols in fruit flies.                                                                                   | 2026-12-03T07:54:19.932940Z | 221.0       |

...
```

## Use in production

This cookbook runs everything in one `spice run`. For a team, put the same parts on separate Spice runtimes:

```text
 postgres ──▶ corpus spiced ──acceleration snapshots──▶ object store
 (corpus)     (same spicepod as                              │
              production search)                             │ bootstrap
                                                             ▼
                                      eval runner spiced, one for each pipeline
                                      (corpus from the snapshot, eval_queries,
                                       search_results, save_run.py)
                                                             │ Flight DoPut / INSERT INTO
                                                             ▼
                                      results spiced: eval_runs (sink, Cayenne file)
                                      run_metrics() for CI checks and dashboards
```

- **Corpus.** One runtime loads the corpus from its source (for example, PostgreSQL) and writes acceleration snapshots. Each eval runner starts from the same snapshot, so that only the pipeline is different between runs.
- **Runs.** An eval runner refreshes `search_results` and writes them to the results runtime with Flight `DoPut`, as `save_run.py` does. Give the runners an API key with `:rw`, and give other users a read-only key.
- **Run details.** Add a second `sink` dataset with one row for each run: a run ID, the spicepod commit, the model names, the corpus snapshot and the version of the relevance judgments. Write the same run ID in `eval_runs`. Then you can find why two runs are different.
- **Checks.** Use all the judged queries, not a sample of 10. Compare two pipelines query by query, and fail a CI check only when the difference is larger than the noise.

## Clean up

Stop `spice run` with `Ctrl+C`. Delete the local data, and restore `spicepod.yaml` to the base spicepod:

```bash
rm -rf .spice
git checkout spicepod.yaml
```

## Learn more

- [Search](https://spiceai.org/docs/features/search)
- [Rerank](https://spiceai.org/docs/features/search/rerank)
- [Decisions](https://spiceai.org/docs/features/large-language-models/decisions)
- [Data acceleration](https://spiceai.org/docs/features/data-acceleration)
- [Sink data connector](https://spiceai.org/docs/components/data-connectors/sink)
- [API keys](https://spiceai.org/docs/api/auth)
