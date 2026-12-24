# Claude Code Telemetry with OpenTelemetry

Works with `v2.5+`

No Spice release includes the `otlp` data connector yet (`v2.5.0-rc.1` does not). Until a release includes it, use a nightly build (see [Get a nightly build](#get-a-nightly-build)).

Send the [OpenTelemetry](https://opentelemetry.io/) (OTel) logs, metrics and traces of [Claude Code](https://code.claude.com/docs/en/monitoring-usage) to a local Spice runtime, and query them with SQL. Spice receives the data with its OTLP receivers, and keeps it in [Cayenne](https://spiceai.org/docs/components/data-accelerators/cayenne) files, so the data stays after a restart.

```text
Claude Code ──OTLP/HTTP──> :8090  ──┐
            ──OTLP/gRPC──> :50051 ──┴──> otel_logs     (events: one row per log record)
                                         otel_metrics  (one row per data point)
                                         otel_traces   (one row per span)
                                         .spice/data/  (Cayenne files)
```

The [`agent-sessions`](../README.md) Spicepods read the transcripts that Claude Code writes. OTel gives data that the transcripts do not have:

- The duration and time to first token (TTFT) of each API call, retries, and API errors.
- The duration of each tool call, and the time that a tool call waits for your permission.
- The permission decision for each tool call, and its source (for example `config`, or your answer).
- Hook runs, MCP server connections, active time, and lines of code that Claude Code changed.
- A tree of spans for each prompt: API calls, tool calls, and the work of each subagent.

## Prerequisites

- A Spice runtime that includes the `otlp` data connector (see the note above).
- Claude Code installed.
- This cookbook cloned to your computer.

### Get a nightly build

The nightly build of the runtime includes the `otlp` connector. The download needs the [GitHub CLI](https://cli.github.com), signed in to a GitHub account (`gh auth login`), because GitHub serves Actions artifacts only to signed-in users. This example gets the macOS (Apple silicon) build. For Linux, use `spiced_linux_x86_64` or `spiced_linux_aarch64`.

```shell
RUN_ID=$(gh run list -R spiceai/spiceai --workflow build_nightly.yml --branch trunk --status success --limit 1 --json databaseId -q '.[0].databaseId')
gh run download "$RUN_ID" -R spiceai/spiceai -n spiced_darwin_aarch64 -D ~/spiced-nightly
tar -xzf ~/spiced-nightly/spiced_darwin_aarch64.tar.gz -C ~/spiced-nightly && chmod +x ~/spiced-nightly/spiced
export SPICED_PATH=~/spiced-nightly/spiced
```

With `SPICED_PATH` set, `spice run` starts this runtime. When a release includes the `otlp` connector, run `spice upgrade` and do not set `SPICED_PATH`.

## Step 1: Start Spice

From the root of this cookbook, run:

```shell
cd agent-sessions/otel
spice run
```

When Spice is ready, the log shows `All components are loaded. Spice runtime is ready!`. Spice keeps the data in `agent-sessions/otel/.spice/data/`.

Spice logs a warning that `runtime.auth` is not configured. On a loopback address (`127.0.0.1`, the default), only processes on your computer can send data, and they do not need an API key. If you send data from a different computer, configure [`runtime.auth`](https://spiceai.org/docs/api/auth) with a read-write API key, and give the key to Claude Code with `OTEL_EXPORTER_OTLP_HEADERS` (for example `X-API-Key=<key>`).

## Step 2: Send telemetry from Claude Code

Add these variables to the `env` section of `~/.claude/settings.json`. Claude Code then sends telemetry from all of its sessions:

```json
{
  "env": {
    "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
    "OTEL_LOGS_EXPORTER": "otlp",
    "OTEL_METRICS_EXPORTER": "otlp",
    "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
    "OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:8090",
    "CLAUDE_CODE_ENHANCED_TELEMETRY_BETA": "1",
    "OTEL_TRACES_EXPORTER": "otlp"
  }
}
```

- Claude Code adds `/v1/logs`, `/v1/metrics` and `/v1/traces` to the endpoint. Spice receives OTLP/HTTP (protobuf or JSON) on its HTTP port.
- To use OTLP/gRPC, set `OTEL_EXPORTER_OTLP_PROTOCOL` to `grpc` and `OTEL_EXPORTER_OTLP_ENDPOINT` to `http://127.0.0.1:50051`, the Flight port.
- Traces are a beta feature of Claude Code. The last two variables turn them on. Remove them if you want only logs and metrics.
- Claude Code ignores OTel variables in the `.claude/settings.json` file of a repository. Put them in `~/.claude/settings.json`, or set them in your shell.

To try the setup on one session only, set the variables in your shell instead:

```shell
export CLAUDE_CODE_ENABLE_TELEMETRY=1 OTEL_LOGS_EXPORTER=otlp OTEL_METRICS_EXPORTER=otlp \
  OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:8090 \
  CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1 OTEL_TRACES_EXPORTER=otlp
claude
```

Claude Code sends logs every 5 seconds and metrics every 60 seconds. To see data sooner while you test, also set `OTEL_LOGS_EXPORT_INTERVAL=1000` and `OTEL_METRIC_EXPORT_INTERVAL=2000` (milliseconds).

If no data comes, start Claude Code with `claude --debug-file otel.log`, and look for lines that contain `[3P telemetry]`. A good setup shows `First logs export: SUCCESS`.

### Privacy

By default, Claude Code does not send the text of your prompts, Claude's replies, or tool input and output. It sends `<REDACTED>` or only the length. Each event has your account attributes, for example `user.email`, `user.account_uuid` and `organization.id`. Do not share rows of `attributes` or `resource_attributes` without removing these values.

To send more content, set one or more of these variables to `1`. Each one sends text that can contain code, secrets or personal data, so set only the ones that you need:

| Variable                       | Sends                                                    |
| ------------------------------ | -------------------------------------------------------- |
| `OTEL_LOG_USER_PROMPTS`        | The text of your prompts.                                |
| `OTEL_LOG_ASSISTANT_RESPONSES` | The text of Claude's replies.                            |
| `OTEL_LOG_TOOL_DETAILS`        | Tool parameters, for example shell commands and file paths. |
| `OTEL_LOG_TOOL_CONTENT`        | Tool input and output.                                   |
| `OTEL_LOG_RAW_API_BODIES`      | The full API request and response bodies (`claude_code.api_request_body` and `claude_code.api_response_body` events). A request body includes the system prompt, the messages and the tools, so these rows are large (Claude Code truncates each body at 60 KB by default). |

## Step 3: Query the data

Use Claude Code for some time, then start the SQL REPL in a new terminal:

```shell
spice sql
```

Each table keeps the OTel fields as columns. Use `describe otel_logs;` to see them. The `attributes` and `resource_attributes` columns are JSON strings. Get a field with `->>`. The result is text, so use `CAST` for numbers.

### Events (`otel_logs`)

Claude Code puts the event name in `body`, not in `event_name`. The event types, and the number of each:

```sql
SELECT body AS event, count(*) AS n FROM otel_logs GROUP BY body ORDER BY n DESC LIMIT 10;
```

```text
+-------------------------------------+-----+
| event                               | n   |
+-------------------------------------+-----+
| claude_code.plugin_loaded           | 123 |
| claude_code.hook_registered         | 102 |
| claude_code.hook_execution_complete | 27  |
| claude_code.hook_execution_start    | 27  |
| claude_code.mcp_server_connection   | 24  |
| claude_code.api_request             | 20  |
| claude_code.tool_result             | 12  |
| claude_code.tool_decision           | 12  |
| claude_code.user_prompt             | 10  |
| claude_code.assistant_response      | 10  |
+-------------------------------------+-----+
```

The sessions, with their API calls, tool calls and cost. The `session.id` attribute is the same as the name of the session's transcript file in `~/.claude/projects/`:

```sql
SELECT attributes->>'session.id' AS session_id, min(timestamp) AS started, count(*) FILTER (WHERE body = 'claude_code.api_request') AS api_calls, count(*) FILTER (WHERE body = 'claude_code.tool_result') AS tool_calls, round(sum(CAST(attributes->>'cost_usd' AS DOUBLE)), 4) AS cost_usd FROM otel_logs GROUP BY 1 ORDER BY started DESC LIMIT 5;
```

API calls for each model, with tokens, cost and duration:

```sql
SELECT attributes->>'model' AS model, count(*) AS requests, sum(CAST(attributes->>'input_tokens' AS BIGINT)) AS input_tokens, sum(CAST(attributes->>'output_tokens' AS BIGINT)) AS output_tokens, round(sum(CAST(attributes->>'cost_usd' AS DOUBLE)), 4) AS cost_usd, max(CAST(attributes->>'duration_ms' AS BIGINT)) AS max_ms FROM otel_logs WHERE body = 'claude_code.api_request' GROUP BY 1 ORDER BY cost_usd DESC;
```

API calls that failed. The query returns no rows if all API calls were successful:

```sql
SELECT timestamp, attributes->>'model' AS model, attributes->>'status_code' AS status_code, attributes->>'error' AS error, attributes->>'attempt' AS attempt FROM otel_logs WHERE body = 'claude_code.api_error' ORDER BY timestamp DESC LIMIT 10;
```

Tool calls, the calls that failed, and the longest duration:

```sql
SELECT attributes->>'tool_name' AS tool, count(*) AS calls, count(*) FILTER (WHERE attributes->>'success' <> 'true') AS failed, max(CAST(attributes->>'duration_ms' AS BIGINT)) AS max_ms FROM otel_logs WHERE body = 'claude_code.tool_result' GROUP BY 1 ORDER BY calls DESC;
```

Permission decisions for tool calls, and their source. For example, `config` is a rule in your settings, and `user_temporary` is an answer that you gave in the session:

```sql
SELECT attributes->>'tool_name' AS tool, attributes->>'decision' AS decision, attributes->>'source' AS source, count(*) AS n FROM otel_logs WHERE body = 'claude_code.tool_decision' GROUP BY 1, 2, 3 ORDER BY n DESC;
```

Hook runs for each hook event, with the blocking results, errors and longest duration:

```sql
SELECT attributes->>'hook_event' AS hook_event, count(*) AS runs, sum(CAST(attributes->>'num_blocking' AS BIGINT)) AS blocking, sum(CAST(attributes->>'num_non_blocking_error' AS BIGINT)) AS errors, max(CAST(attributes->>'total_duration_ms' AS BIGINT)) AS max_ms FROM otel_logs WHERE body = 'claude_code.hook_execution_complete' GROUP BY 1 ORDER BY runs DESC;
```

MCP server connections for each status. Look for `failed`:

```sql
SELECT attributes->>'status' AS status, attributes->>'transport_type' AS transport, count(*) AS n FROM otel_logs WHERE body = 'claude_code.mcp_server_connection' GROUP BY 1, 2 ORDER BY n DESC;
```

### Metrics (`otel_metrics`)

Claude Code sends each metric as a delta (the change since the last export), so add the values with `sum(value_double)`. Cost for each model. The result is the same as the sum of `cost_usd` in the `claude_code.api_request` events:

```sql
SELECT attributes->>'model' AS model, round(sum(value_double), 4) AS cost_usd FROM otel_metrics WHERE metric_name = 'claude_code.cost.usage' GROUP BY 1 ORDER BY cost_usd DESC;
```

Tokens for each type (`input`, `output`, `cacheRead` and `cacheCreation`):

```sql
SELECT attributes->>'type' AS type, sum(value_double) AS tokens FROM otel_metrics WHERE metric_name = 'claude_code.token.usage' GROUP BY 1 ORDER BY tokens DESC;
```

Active time in seconds. `user` is the time that you type or read, and `cli` is the time that Claude Code works:

```sql
SELECT attributes->>'type' AS type, round(sum(value_double)) AS seconds FROM otel_metrics WHERE metric_name = 'claude_code.active_time.total' GROUP BY 1;
```

Lines of code that Claude Code added and removed:

```sql
SELECT attributes->>'type' AS type, sum(value_double) AS lines FROM otel_metrics WHERE metric_name = 'claude_code.lines_of_code.count' GROUP BY 1;
```

### Traces (`otel_traces`)

Claude Code makes one trace for each prompt. The root span is `claude_code.interaction`. Below it are `claude_code.llm_request` spans (API calls) and `claude_code.tool` spans. Each tool span has a `claude_code.tool.blocked_on_user` span (the wait for permission) and a `claude_code.tool.execution` span. The spans of a subagent are below the execution span of its `Agent` tool call.

```text
claude_code.interaction
├── claude_code.llm_request
└── claude_code.tool  (Agent)
    ├── claude_code.tool.blocked_on_user
    └── claude_code.tool.execution
        ├── claude_code.llm_request   (subagent)
        └── claude_code.tool  (Bash)  (subagent)
```

In non-interactive mode (`claude -p`), Claude Code does not make a `claude_code.interaction` span for the prompt. Each top-level API call and tool call is then the root of its own trace.

The number of spans of each type, and their duration:

```sql
SELECT span_name, count(*) AS spans, round(avg(duration_ns) / 1e6) AS avg_ms, max(duration_ns) / 1000000 AS max_ms FROM otel_traces GROUP BY span_name ORDER BY spans DESC;
```

Time to first token (TTFT) and duration of each API call, for each model:

```sql
SELECT attributes->>'model' AS model, count(*) AS requests, round(avg(CAST(attributes->>'ttft_ms' AS BIGINT))) AS avg_ttft_ms, max(CAST(attributes->>'ttft_ms' AS BIGINT)) AS max_ttft_ms, round(avg(duration_ns) / 1e6) AS avg_ms FROM otel_traces WHERE span_name = 'claude_code.llm_request' GROUP BY 1;
```

The span tree of your longest prompt:

```sql
WITH RECURSIVE tree AS (SELECT trace_id, span_id, span_name, timestamp, duration_ns, coalesce(attributes->>'tool_name', attributes->>'model') AS detail, 0 AS depth FROM otel_traces WHERE span_name = 'claude_code.interaction' UNION ALL SELECT c.trace_id, c.span_id, c.span_name, c.timestamp, c.duration_ns, coalesce(c.attributes->>'tool_name', c.attributes->>'model'), t.depth + 1 FROM otel_traces c JOIN tree t ON c.parent_span_id = t.span_id) SELECT concat(repeat('  ', depth), span_name) AS span, detail, duration_ns / 1000000 AS ms FROM tree WHERE trace_id = (SELECT trace_id FROM otel_traces WHERE span_name = 'claude_code.interaction' ORDER BY duration_ns DESC LIMIT 1) ORDER BY timestamp;
```

```text
+------------------------------------------+------------------+------+
| span                                     | detail           | ms   |
+------------------------------------------+------------------+------+
| claude_code.interaction                  |                  | 5311 |
|   claude_code.llm_request                | claude-haiku-5-5 | 2496 |
|   claude_code.tool                       | Bash             | 584  |
|     claude_code.tool.blocked_on_user     |                  | 6    |
|     claude_code.tool.execution           |                  | 577  |
|   claude_code.tool                       | Agent            | 1635 |
|     claude_code.tool.blocked_on_user     |                  | 1    |
|     claude_code.tool.execution           |                  | 1634 |
|       claude_code.llm_request            | claude-haiku-5-5 | 824  |
|       claude_code.tool                   | Bash             | 28   |
|         claude_code.tool.blocked_on_user |                  | 3    |
|         claude_code.tool.execution       |                  | 25   |
|       claude_code.llm_request            | claude-haiku-5-5 | 606  |
|   claude_code.llm_request                | claude-haiku-5-5 | 1022 |
+------------------------------------------+------------------+------+
```

Get the JSON fields in the `tree` query itself, as the example does. A `->>` on a column of a recursive query result fails with `Non-recursive term and recursive term must have the same number of columns`.

### Join events and spans

The `claude_code.tool_decision` and `claude_code.tool_result` events, and the `claude_code.tool` span, have the same `tool_use_id`. This query gets the permission decision from the event, and the time that the tool call waited for permission from the spans:

```sql
WITH decisions AS (SELECT attributes->>'tool_use_id' AS tool_use_id, attributes->>'tool_name' AS tool, attributes->>'decision' AS decision, attributes->>'source' AS source FROM otel_logs WHERE body = 'claude_code.tool_decision'), tools AS (SELECT span_id, attributes->>'tool_use_id' AS tool_use_id FROM otel_traces WHERE span_name = 'claude_code.tool'), waits AS (SELECT parent_span_id, duration_ns FROM otel_traces WHERE span_name = 'claude_code.tool.blocked_on_user') SELECT d.tool, d.decision, d.source, w.duration_ns / 1000000 AS wait_ms FROM decisions d JOIN tools t ON t.tool_use_id = d.tool_use_id JOIN waits w ON w.parent_span_id = t.span_id ORDER BY wait_ms DESC LIMIT 5;
```

Get the JSON fields in a `WITH` query, as the example does. If a query joins on `->>` values and then joins a third table directly, it can fail with `No field named ...`.

## Step 4: Stop Spice

Stop the Spice runtime with `Ctrl+C`. Spice does not receive telemetry while it is stopped. Remove the variables from `~/.claude/settings.json` to stop sending telemetry.

The data stays in `agent-sessions/otel/.spice/data/`, and Spice loads it again on the next `spice run`. To delete all data, stop Spice and run:

```shell
rm -rf .spice/data
```
