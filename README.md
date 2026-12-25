<p align="center">
  <img src="docs/assets/banner.svg" alt="pipeverify" width="720">
</p>

<h3 align="center">The open-source verification step for data pipeline changes.</h3>

<p align="center">
Check that a change left the data right, not just the job green. pipeverify compares tables
before and after a change, and against the raw source, and returns <b>PASS</b>, <b>REVIEW</b> or <b>BLOCK</b>.
Works with SQL, Spark, dbt, Airflow, or a fix written by an AI agent.
</p>

<p align="center">
  <a href="https://pypi.org/project/pipeverify/"><img src="https://img.shields.io/pypi/v/pipeverify?label=pypi&color=38bdf8" alt="PyPI"></a>
  <a href="https://pepy.tech/projects/pipeverify"><img src="https://static.pepy.tech/personalized-badge/pipeverify?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads" alt="PyPI Downloads"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-4ade80" alt="License"></a>
  <a href="https://github.com/akshaysharma1088/pipeverify/actions/workflows/ci.yml"><img src="https://github.com/akshaysharma1088/pipeverify/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://www.bestpractices.dev/projects/16715"><img src="https://www.bestpractices.dev/projects/16715/badge" alt="OpenSSF Best Practices"></a>
  <a href="https://doi.org/10.5281/zenodo.23542277"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.23542277.svg" alt="DOI"></a>
  <a href="https://colab.research.google.com/github/akshaysharma1088/pipeverify/blob/main/examples/notebooks/quickstart.ipynb"><img src="https://colab.research.google.com/assets/colab-badge.svg" alt="Open in Colab"></a>
</p>

---


A pipeline change can pass every test, finish on time and keep the schema intact while quietly
dropping rows, duplicating keys or changing what a column means. More of these changes are now
written by AI coding agents, which makes "the job succeeded" an even weaker signal.

pipeverify compares your tables **before and after** a change and gives a verdict:

| Verdict | Meaning | Default CI behaviour |
|---|---|---|
| ✅ **PASS** | The data is the same where it should be. | Merge |
| 🟡 **REVIEW** | Something changed that tests would not catch. A person should look. | Merge allowed, flagged |
| ⛔ **BLOCK** | The change damages the data. | Fail the check |

It works with any tool that produces tables: SQL scripts, Spark jobs, dbt, Airflow tasks or an AI
agent's fix. It needs two snapshots, nothing else. It reads dbt models and Snowflake tables directly,
runs as a [GitHub Action](#github-action), and AI agents can call it through [MCP](#use-it-from-an-ai-agent-mcp).

## Why

In the [PipeMend benchmark](https://github.com/akshaysharma1088/pipemend)
([DOI 10.5281/zenodo.23510784](https://doi.org/10.5281/zenodo.23510784)), LLM agents repaired
64 data pipeline incidents. Production-style data quality monitors approved **every** harmful fix
the agents made. What caught them was comparing the data itself. pipeverify packages that check
so any team can run it on every change.

## How pipeverify compares

pipeverify does not replace your tests. It answers a different question: did this change harm the data?

| | Tests (dbt tests, Great Expectations, Soda) | Data diff tools (for example dbt `audit_helper`, Datafold) | pipeverify |
|---|---|---|---|
| Looks at | One table, against rules you write | Two versions of a table | Two versions of a table, and optionally the raw source |
| Tells you | Which rules failed | Which rows and values differ | Whether the difference is harmful: pass, review or block, with the evidence |
| Catches a join fan-out or a unit change | Only if you wrote a rule for it | Shows the changed rows; you judge | Yes, as a duplicate or total-shift finding |
| Fits in CI | Yes | Varies | Yes: CLI, GitHub Action, dbt and Snowflake sources |
| Callable by an AI agent | No | No | Yes, through MCP |

Keep your tests for rules that must always hold. Add pipeverify on pull requests and on agent
changes, where the question is whether the change itself left the data right.

## Quick start

No install needed to try it: [open the 5-minute notebook in Colab](https://colab.research.google.com/github/akshaysharma1088/pipeverify/blob/main/examples/notebooks/quickstart.ipynb).

```bash
pip install pipeverify

# compare two snapshots of one table
pipeverify compare before/orders.parquet after/orders.parquet --key order_id
```

```
BLOCK   orders.parquet
        rows 1,200 -> 1,000, matched 1,000
        BLOCK  Table lost 200 rows (16.67%)
        BLOCK  200 key(s) present before are gone after (16.67%)
        BLOCK  Total of 'revenue' moved 16.71% (1,383,131.25 -> 1,152,000.00)

Verdict: BLOCK  This change damages the data. Do not merge as is.
```

Try the bundled demo, five realistic changes to a retail sales table:

```bash
git clone https://github.com/akshaysharma1088/pipeverify && cd pipeverify
pip install -e .
python examples/retail/make_demo.py
for s in examples/retail/scenarios/*/; do pipeverify run -c "$s/pipeverify.yml"; done
```

| Scenario | What happened | Verdict |
|---|---|---|
| `1_safe_fix` | Revenue restated for late refunds on one day, as intended | ✅ PASS |
| `2_dedupe_drops_rows` | Duplicates removed on the wrong columns, real days dropped | ⛔ BLOCK |
| `3_join_fanout` | A join to a dimension with a duplicate row doubled one store | ⛔ BLOCK |
| `4_unit_change` | Upstream started sending one region's revenue in cents | ⛔ BLOCK |
| `5_null_creep` | A renamed source field left region empty for new stores | 🟡 REVIEW |

Every one of these runs successfully and keeps the same schema.

On Windows, if `pipeverify` is "not recognized" after installing, run it as `python -m pipeverify` instead.

## Sources

`before` and `after` can each be:

| Source | CLI form | Config form |
|---|---|---|
| CSV, Parquet, JSON, Excel (.xlsx) file (CSV and JSON can be `.gz` or `.zst` compressed) | `data/orders.parquet` | `path: data/orders.parquet` |
| DuckDB table | `duckdb:warehouse.db:gold.orders` | `{duckdb: warehouse.db, table: gold.orders}` |
| DuckDB query | `"duckdb:warehouse.db:SELECT ..."` | `{duckdb: warehouse.db, query: "SELECT ..."}` |
| SQLite table | `sqlite:app.db:orders` | `{sqlite: app.db, table: orders}` |
| SQLite query | `"sqlite:app.db:SELECT ..."` | `{sqlite: app.db, query: "SELECT ..."}` |
| dbt model (DuckDB or Snowflake target) | `dbt:fct_orders` | `{dbt: fct_orders, target: prod, manifest: prod/manifest.json}` |
| Snowflake table or query | `snowflake:ANALYTICS.GOLD.ORDERS` | `{snowflake: ANALYTICS.GOLD.ORDERS, where: "order_date >= '2026-10-01'"}` |
| Any SQLAlchemy database (Postgres, BigQuery, ...) | | `{url: "postgresql://${PGUSER}@host/db", table: gold.orders}` |
| pandas DataFrame | | Python API |

SQLite files are attached read-only through DuckDB's `sqlite` extension; no SQLAlchemy
or `sql` extra is needed. DuckDB may download the extension on first use, so install
it beforehand for offline runs. The source database is not modified.

SQL databases need `pip install "pipeverify[sql]"` plus the driver for your database. Environment
variables in URLs are expanded, so credentials stay out of the config file.

See [SQL source examples](docs/sources.md) for Postgres, Snowflake and BigQuery.

### dbt: check a pull request against production

```yaml
# pipeverify.yml, next to dbt_project.yml
tables:
  - name: fct_daily_sales
    before: {dbt: fct_daily_sales, target: prod, manifest: prod-state/manifest.json}
    after: {dbt: fct_daily_sales, target: ci}
    key: [store_id, sale_date]
```

`dbt: <model>` finds the model's table in dbt's `manifest.json` and connects the way `profiles.yml`
says for that target, so there is no second set of credentials to keep. `manifest` is the manifest of
the run you are comparing with (the same file `--state` and `--defer` use); leave it out for
`target/manifest.json`. pipeverify does not run dbt and writes nothing. DuckDB and Snowflake targets
work today. A runnable project, with a join that fans out while every dbt test stays green, is in
[examples/dbt_pr](examples/dbt_pr).

### Snowflake

```bash
pip install "pipeverify[snowflake]"
export SNOWFLAKE_ACCOUNT=myorg-myaccount SNOWFLAKE_USER=ci_user SNOWFLAKE_PRIVATE_KEY_PATH=~/.ssh/snowflake.p8
export SNOWFLAKE_ROLE=REPORTER SNOWFLAKE_WAREHOUSE=COMPUTE_WH
pipeverify compare snowflake:PROD.GOLD.ORDERS snowflake:DEV.GOLD.ORDERS --key order_id
```

It reads the same `SNOWFLAKE_*` variables as the Snowflake CLI and
[DataRanger](https://github.com/akshaysharma1088/dataranger) (password, key pair, token or
`SNOWFLAKE_AUTHENTICATOR`), or a named connection from `~/.snowflake/connections.toml` with
`{snowflake: ..., connection: name}`. It runs one `SELECT` per snapshot, tagged `pipeverify` in
query history, and nothing else, so a read-only role is enough. Each snapshot is loaded into memory:
for a big table add `where:` or pass a query, and compare the slice your change touched.

## Config

Check many tables at once with `pipeverify.yml` (`pipeverify init` writes a starter file):

```yaml
thresholds:              # optional, overrides the defaults below for every table
  row_change_block_pct: 10
  #skip_id_like_totals: true    # set to false to also check totals of *_id columns
tables:
  - name: gold.daily_sales
    before: snapshots/main/daily_sales.parquet
    after: snapshots/pr/daily_sales.parquet
    key: [store_id, sale_date]
    expect_change: [revenue]   # columns this change is meant to modify
    ignore: [loaded_at]        # columns that always change
  - name: gold.customers
    before: {url: "${WAREHOUSE_URL}", table: prod.customers}
    after: {url: "${WAREHOUSE_URL}", table: pr_123.customers}
    key: [customer_id]
    expect_row_change: true    # this change is meant to add or remove rows
```

```bash
pipeverify run                     # uses ./pipeverify.yml
pipeverify run --fail-on review    # stricter: fail CI on REVIEW too
pipeverify run --format markdown -o report.md
pipeverify run --html-out report.html   # share a single file with no external assets
pipeverify run --json-out report.json
pipeverify run --junit-out report.xml   # for GitLab CI, Jenkins, Azure DevOps, CircleCI
```

`--html-out PATH` works on both `compare` and `run`, alongside other output options.
The standalone HTML report includes every table verdict, findings, statistics and any explanation,
with table names, column names and values escaped as plain text.

The JUnit report has one test suite per table. A BLOCK finding is a failure, a REVIEW finding is marked skipped, and a table that passes gets one passing case.

Exit code is `1` when the verdict reaches `--fail-on` (default `block`), otherwise `0`.

## GitLab CI

The example in [`examples/gitlab/`](examples/gitlab/README.md) runs pipeverify against the retail demo
and publishes JUnit reports in GitLab CI.

## What it checks

| Check | Catches | Default |
|---|---|---|
| Schema | Removed, added or retyped columns | removed: BLOCK, retyped: REVIEW |
| Row count | Rows lost or gained | REVIEW > 1%, BLOCK ≥ 10% |
| Missing keys | Rows that existed before and are gone | REVIEW on any, BLOCK ≥ 5% |
| New keys | Rows that did not exist before | REVIEW |
| Duplicate keys | Fan-out from joins, double loads | BLOCK on any new duplicate |
| Null rate | Columns going empty | REVIEW > 1 pt, BLOCK ≥ 10 pts |
| Changed values | Matched rows whose values changed, per column | REVIEW on any, BLOCK ≥ 10% |
| Column totals | Unit changes, partial loads, double counting | REVIEW > 0.5%, BLOCK ≥ 5% |
| Category values | New codes in low-cardinality text columns | REVIEW |

Columns listed in `expect_change` are reported but never raise the verdict. All thresholds can be
changed globally or per table in config, or for one comparison with repeatable `--threshold` options:

```bash
pipeverify compare before.csv after.csv --threshold sum_shift_block_pct=2 --threshold row_change_block_pct=5
```

Values must be finite numbers; if a name is repeated, the last value wins. See [`pipeverify/checks.py`](pipeverify/checks.py) for every option.

## Source checks

A before/after diff only sees damage to rows that already existed. Errors in **new** data need
evidence the pipeline does not control: the raw source. Add a `source` block to a table:

```yaml
tables:
  - name: silver.transactions
    after: snapshots/pr/silver_transactions.parquet
    before: snapshots/main/silver_transactions.parquet   # optional
    key: [txn_id]
    source:
      data: landing/raw_transactions.parquet
      key: [txn_id]
      columns: {amount: amount}      # output column: source column
      checks: [conflict]             # default; also mismatch, missing, orphan
      where: "status = 'POSTED'"     # source rows that should reach the output
```

| Check | Catches | Default |
|---|---|---|
| `conflict` | The source sent several values for one key and the output silently kept one | on, REVIEW |
| `mismatch` | An output value the source never sent (use only for pass-through columns) | opt-in |
| `missing` | Source keys that never reached the output (set `where` for intended filters) | opt-in |
| `orphan` | Output keys that are not in the source | opt-in |

From the command line:

```bash
pipeverify compare - silver.parquet -k txn_id --source raw.parquet --source-column amount
```

In a pilot on the 209 executed fixes in the PipeMend benchmark (25 harmful), production-style
monitors caught 16 harmful fixes, and the source conflict check caught the 9 that the monitors
approved. Together they caught all 25, at the cost of a REVIEW on 21 of 184 correct fixes,
all on incidents where the source data really was ambiguous. This is a small pilot on synthetic
data; a larger evaluation is in progress.

## GitHub Action

```yaml
# .github/workflows/pipeverify.yml
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      # ... build the "after" snapshots for this PR here (for example: dbt build --target ci) ...
      - uses: akshaysharma1088/pipeverify@v0.4.0
        with:
          config: pipeverify.yml
          fail-on: block      # or review, or never
          extras: snowflake   # optional drivers: snowflake, sql
        env:
          SNOWFLAKE_ACCOUNT: ${{ secrets.SNOWFLAKE_ACCOUNT }}   # only if your sources need them
```

The action posts the report as a PR comment and in the job summary, fails the job at the verdict you
choose, and exposes `verdict`, `report`, `json` and `junit` as outputs. To publish the JUnit
XML, give the action an ID and upload the report in a later step, even when the verdict blocks.
Use a release or commit containing the `junit` output.

```yaml
- name: Verify pipeline
  id: verify
  uses: akshaysharma1088/pipeverify@main
  with:
    config: pipeverify.yml
- name: Upload JUnit report
  if: always() && steps.verify.outputs.junit != ''
  uses: actions/upload-artifact@v4
  with:
    name: pipeverify-junit
    path: ${{ steps.verify.outputs.junit }}
```

## Use it from an AI agent (MCP)

An agent that edits a query, a dbt model or a load should not be the one to decide its change was
safe. pipeverify ships an [MCP](https://modelcontextprotocol.io) server so the agent can ask:

```bash
uvx pipeverify mcp        # or: pip install pipeverify && pipeverify mcp
```

```json
{
  "mcpServers": {
    "pipeverify": { "command": "uvx", "args": ["pipeverify", "mcp"] }
  }
}
```

That block works in Claude Desktop, Claude Code, Cursor, VS Code and any other MCP client (Python
3.10 or newer).

[![akshaysharma1088/pipeverify MCP server](https://glama.ai/mcp/servers/akshaysharma1088/pipeverify/badges/score.svg)](https://glama.ai/mcp/servers/akshaysharma1088/pipeverify)

The tools:

| Tool | What it does |
|---|---|
| `compare_tables` | Compare a table before and after a change: files, DuckDB, Snowflake, dbt models or SQL databases |
| `check_against_source` | Check an output table against the raw source it was built from, when there is no "before" |
| `run_config` | Run the project's `pipeverify.yml`, the same check CI runs |

Every tool is read-only: snapshots are read, the checks run in an in-memory DuckDB, and nothing is
written to your files or warehouse. The agent gets `pass`, `review` or `block` with the evidence, and
is told to report every review and block finding to you instead of working around it. Database
credentials stay on your machine (environment variables or `profiles.yml`) and are never tool
arguments; give the server a read-only role.

### Docker

Prebuilt images, one per release, on the [GitHub Container Registry](https://github.com/akshaysharma1088/pipeverify/pkgs/container/pipeverify):

```bash
docker run --rm -i ghcr.io/akshaysharma1088/pipeverify:latest
```

Runs pipeverify as the same MCP server over stdio, for hosts that run tools in a container rather
than a local Python environment. Pin a version instead of `latest` with
`ghcr.io/akshaysharma1088/pipeverify:v0.4.0`, and so on for any tagged release.

## Python API

```python
import pipeverify

result = pipeverify.verify(before_df, after_df, key="order_id", expect_change=["status"])
print(result.verdict)              # "pass" | "review" | "block"
for f in result.findings:
    print(f.severity, f.message)
```

Useful inside an Airflow task, a notebook, or an AI agent's own loop: let the agent propose a fix,
run `verify`, and only apply the fix on PASS.

## Optional AI explanation

```bash
export ANTHROPIC_API_KEY=...       # or OPENAI_API_KEY with PIPEVERIFY_LLM_MODEL
pip install "pipeverify[ai]"
pipeverify run --explain
```

This adds a short plain-English explanation of what probably happened and what to check next.
It is off by default. Only the findings are sent (check names, counts, percentages, column names);
example values from your data are removed first. The verdict never depends on the LLM.

## What data leaves your machine

None of your data, in normal use. Comparisons run locally in an in-memory DuckDB; Snowflake and dbt
sources run one read-only `SELECT` per snapshot; the MCP server runs on your machine and only
reads. There is no telemetry. The only outbound call is the optional `--explain` above, which
sends findings with example values removed, never rows.

## Who uses pipeverify

See [ADOPTERS.md](ADOPTERS.md). Using it at work or in a project?
[Tell us how](https://github.com/akshaysharma1088/pipeverify/issues/new?template=share_usage.yml), even
in one line. It helps other teams decide whether to try it and shapes what gets built next.

## Roadmap

- Native adapters for Airflow and Spark, and more dbt targets (BigQuery, Postgres, Databricks)
- Sampling and pushdown for very large tables, so checks run in the warehouse
- Rules learned from history: what "normal" change looks like for each table

Ideas and pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md) and the
[good first issues](https://github.com/akshaysharma1088/pipeverify/labels/good%20first%20issue).
Questions go in [Discussions](https://github.com/akshaysharma1088/pipeverify/discussions).

## Status

Alpha. The checks and verdicts are stable enough to try in CI; options and output formats may
still change before 1.0.

## Citation

If you use pipeverify in research, please cite the PipeMend benchmark that motivated it
(see [CITATION.cff](CITATION.cff)).

## License

Apache-2.0

<!-- mcp-name: io.github.akshaysharma1088/pipeverify -->
