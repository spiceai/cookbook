# Git Data Connector

Works with `v2.4+`

This recipe queries the files in a Git repository with SQL. It reads two releases of the [Spice Go SDK](https://github.com/spiceai/gospice), compares them to find the files that changed, searches file contents, and follows new commits on a branch. The repository is public, so no account or credentials are needed.

The Git connector reads files from any Git host. To query issues, pull requests, or other GitHub data, use the [GitHub Data Connector recipe](../github/README.md) instead.

## Prerequisites

- [Spice CLI](https://spiceai.org/docs/installation) installed.

## Step 1. Look at the Spicepod

Clone this repository and change into the recipe's directory:

```bash
git clone https://github.com/spiceai/cookbook.git
cd cookbook/git
```

The [spicepod.yaml](./spicepod.yaml) defines three datasets:

```yaml
datasets:
  # Two releases of the Spice Go SDK, each read at its tag.
  - from: git:https://github.com/spiceai/gospice.git@v8.0.0
    name: files_v8_0_0
    params:
      fetch_content: true
    acceleration:
      enabled: true
      engine: cayenne

  - from: git:https://github.com/spiceai/gospice.git@v8.0.1
    name: files_v8_0_1
    params:
      fetch_content: true
    acceleration:
      enabled: true
      engine: cayenne

  # The Go files on the default branch, read again every 10 minutes.
  - from: git:https://github.com/spiceai/gospice.git@refs/remotes/origin/trunk
    name: go_files_latest
    params:
      include: '**/*.go'
    acceleration:
      enabled: true
      engine: cayenne
      refresh_check_interval: 10m
```

- `from` is the repository's URL, then `@` and what to read: a tag, a branch, or a full commit SHA. Each dataset has one row per file in that commit.
- `fetch_content: true` adds a `content` column with each file's text.
- `include` keeps only the files whose path matches a pattern.
- `refs/remotes/origin/trunk` is the `trunk` branch as it is on the remote. Write a repository's default branch this way to read new commits. The short name (`@trunk`) stays at the commit Spice first cloned.
- `acceleration` keeps a local copy of the rows. Without it, every query contacts the Git host.

## Step 2. Start Spice

```bash
spice run
```

Spice clones the repository once, and the three datasets share the clone. When the datasets are ready, the runtime logs these lines, in any order and among others:

```console
INFO runtime::init::dataset: Dataset files_v8_0_1 registered (git:https://github.com/spiceai/gospice.git@v8.0.1), acceleration (cayenne), results cache enabled. duration_ms=142
INFO runtime::init::dataset: Dataset files_v8_0_0 registered (git:https://github.com/spiceai/gospice.git@v8.0.0), acceleration (cayenne), results cache enabled. duration_ms=1
INFO runtime::init::dataset: Dataset go_files_latest registered (git:https://github.com/spiceai/gospice.git@refs/remotes/origin/trunk), acceleration (cayenne, 600s refresh), results cache enabled. duration_ms=1
INFO runtime: All components are loaded. Spice runtime is ready!
```

## Step 3. Query the files of a release

In another terminal, open the SQL REPL:

```bash
spice sql
```

List the largest files in v8.0.1:

```sql
SELECT path, size, version, updated_at FROM files_v8_0_1 ORDER BY size DESC LIMIT 5;
```

```console
+-------------------------------+-------+---------+---------------------+
|              path             |  size | version |      updated_at     |
|            varchar            | int64 | varchar |    timestamp[ms]    |
+-------------------------------+-------+---------+---------------------+
| adbc.go                       | 16516 | 45f32c4 | 2026-01-06T07:35:11 |
| adbc_test.go                  | 15480 | 45f32c4 | 2026-01-06T07:35:11 |
| arrow_types_test.go           | 12880 | 45f32c4 | 2026-01-06T07:35:11 |
| docs/parameterized_queries.md | 12545 | 45f32c4 | 2026-01-06T07:35:11 |
| go.sum                        | 12194 | 45f32c4 | 2026-01-06T07:35:11 |
+-------------------------------+-------+---------+---------------------+

Time: 0.001010041 seconds. 5 rows.
```

`version` is the first seven characters of the commit SHA that the tag points at, and `updated_at` is the time of that commit.

## Step 4. Find what changed between two releases

`sha` identifies a file's content, so a file changed when its `sha` differs between the two datasets. The `FULL JOIN` also finds files that only one release has:

```sql
SELECT coalesce(n.path, o.path) AS path, o.size AS old_size, n.size AS new_size FROM files_v8_0_0 o FULL JOIN files_v8_0_1 n ON o.path = n.path WHERE o.sha IS DISTINCT FROM n.sha ORDER BY path;
```

```console
+--------------------------+----------+----------+
|           path           | old_size | new_size |
|          varchar         |   int64  |   int64  |
+--------------------------+----------+----------+
| .github/workflows/go.yml | 2400     | 3783     |
| adbc_test.go             | 15815    | 15480    |
| benchmark_test.go        | 8608     | 8684     |
| health_test.go           | 2537     | 2585     |
| query.go                 | 2423     | 2550     |
| query_test.go            | 3201     | 7610     |
+--------------------------+----------+----------+

Time: 0.002080166 seconds. 6 rows.
```

These are the files `git diff --name-only v8.0.0 v8.0.1` lists.

## Step 5. Search file contents

Find the Go files that use `context.Context`:

```sql
SELECT path, size FROM files_v8_0_1 WHERE content LIKE '%context.Context%' AND path LIKE '%.go' ORDER BY path;
```

```console
+-------------+-------+
|     path    |  size |
|   varchar   | int64 |
+-------------+-------+
| adbc.go     | 16516 |
| client.go   | 8608  |
| datasets.go | 1542  |
| query.go    | 2550  |
| tracing.go  | 1389  |
+-------------+-------+

Time: 0.002277167 seconds. 5 rows.
```

## Step 6. Follow a branch

`go_files_latest` reads the newest commit on `trunk`. This query shows which commit that is, so your output will differ when the SDK has newer commits:

```sql
SELECT version, updated_at, count(*) AS files FROM go_files_latest GROUP BY version, updated_at;
```

```console
+---------+---------------------+-------+
| version |      updated_at     | files |
| varchar |    timestamp[ms]    | int64 |
+---------+---------------------+-------+
| 85f59ba | 2026-12-20T01:22:31 | 48    |
+---------+---------------------+-------+

Time: 0.001622792 seconds. 1 rows.
```

Spice reads the branch again every 10 minutes. To read it now, run this in a terminal:

```bash
spice refresh go_files_latest
```

```console
 INFO Refreshing dataset go_files_latest ...
 INFO Dataset refresh triggered for go_files_latest.
```

Run the query again. After someone pushes a commit, `version` and `updated_at` change.

## Read a private repository

Stop Spice with `Ctrl+C`: it reads `.env` only when it starts. Then create a `.env` file in this directory with a token that can read the repository:

```bash
GIT_TOKEN=<your-token>
```

Add a dataset that uses the token to `spicepod.yaml`, under `datasets:`, then replace the parts in angle brackets:

```yaml
  - from: git:https://github.com/<your-org>/<your-repository>.git@refs/remotes/origin/main
    name: private_files
    params:
      git_token: ${secrets:GIT_TOKEN}
```

Start Spice again with `spice run`.

SSH keys work too. See [Authentication](https://spiceai.org/docs/components/data-connectors/git#authentication) in the connector's documentation.

## Troubleshooting

- **`could not find repository at '<path>'`**: the first clone failed, for example because the network was down, and left an empty directory at that path. Delete the directory and run `spice run` again. Follow the fix in [spiceai/spiceai#17769](https://github.com/spiceai/spiceai/issues/17769).
- **`Authentication failed for Git repository`** on a public repository: check the URL. GitHub asks for credentials when a repository does not exist.
- **Fewer rows than expected**: a dataset returns at most 5,000 files, each at most 512 KiB, unless you raise `max_files` and `max_file_bytes`.

## Learn more

- [Git Data Connector documentation](https://spiceai.org/docs/components/data-connectors/git)
