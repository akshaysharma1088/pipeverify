# Changelog

## 0.5.0 (2026-12-26)

New outputs and sources, most of them from outside contributors.

- Expose the JUnit XML report as the GitHub Action's `junit` output (#43).
- Add `--html-out PATH` on `compare` and `run` for a self-contained, HTML-escaped report (#46). Each table's heading in the report reads `name: verdict`.
- Add repeatable `compare --threshold name=value` overrides with valid-name and numeric validation (#42).
- Read SQLite tables or queries with `sqlite:<file>:<table or query>` and `{sqlite: ..., table|query: ...}` sources, using read-only attachments (#41).
- Add a GitLab CI example that publishes JUnit reports for the retail demo scenarios (#44).

## 0.4.0 (2026-12-03)

- `--junit-out PATH` on `compare` and `run` writes a JUnit XML report, so GitLab CI, Jenkins, Azure DevOps and CircleCI can show findings in their test views. One suite per table; BLOCK findings are failures and REVIEW findings are skipped. Contributed by @Rainyyyyyyy111 (#24).
- Project links on PyPI corrected: Repository and Issues point to pipeverify again. They had pointed to DataRanger since 0.3.2. DataRanger is now listed as a related project.
- The release workflow uses newer versions of the Docker login, Docker build and cosign actions. No change to what is published.

## 0.3.4 (2026-11-20)

- A Docker image is published to the GitHub Container Registry with each release, for hosts that run MCP servers in a container: `ghcr.io/akshaysharma1088/pipeverify`. (#33)

## 0.3.3 (2026-11-20)

- The package version now matches its release tag. No change to behaviour.

## 0.3.2 (2026-11-20)

- Project links shown on PyPI updated. No change to behaviour.

## 0.3.1 (2026-11-15)

- `python -m pipeverify` now works, for when pip installs the `pipeverify` command into a folder that is not on PATH (common on Windows).
- Snowflake source checked against a live Snowflake account.
- README: how pipeverify compares with tests and data diff tools, and what data leaves your machine (none, in normal use).
- OpenSSF Best Practices passing badge. Added a code of conduct, and the security policy now states supported versions and a 7-day first response.
- `ruff` runs in CI on every change. CLI errors no longer chain an internal traceback.

## 0.3.0 (2026-11-12)

- **dbt source.** `{dbt: model, target: prod, manifest: ...}` finds a model's table from dbt's
  manifest and connects through the project's `profiles.yml`, so a pull request's build can be
  compared with production in a few lines of config. DuckDB and Snowflake targets. A runnable example
  is in `examples/dbt_pr`. (#5)
- **Native Snowflake source.** `snowflake:DB.SCHEMA.TABLE`, a query, or
  `{snowflake: ..., connection: ..., where: ...}`. Uses the standard `SNOWFLAKE_*` variables or a named
  connection, runs one read-only `SELECT` per snapshot, and lines up Snowflake's capital column names
  and NUMBER values with file and DuckDB snapshots. Install with `pip install "pipeverify[snowflake]"`.
- **MCP server.** `pipeverify mcp` lets AI agents check their own data changes with three read-only
  tools: `compare_tables`, `check_against_source` and `run_config`. Needs Python 3.10 or newer.
- **GitHub Action.** New `extras` input installs database drivers, new `python-version` input, and
  `report` and `json` outputs. Inputs now reach the shell as environment variables, which closes a
  script injection risk. Fix: a run that could not start (missing config, no matching table) used to
  leave the job green; it now fails.
- Releases run the full test suite before publishing and list the new version in the MCP Registry.
  Added CodeQL scanning and Dependabot. CI also tests Python 3.10 and runs a real dbt project.

## 0.2.3 (2026-11-11)

- Read Excel (`.xlsx`) files as sources. (#13, thanks @adeebaimam)
- `--max-examples` shows more than one example row per finding in the text report. (#15, thanks @painbaba)
- Tests for the `pipeverify init` command. (#14, thanks @painbaba)
- README: PyPI downloads badge.

## 0.2.2 (2026-10-23)

- Read compressed CSV and JSON files (`.csv.gz`, `.json.gz`, `.jsonl.gz`, `.zst`). Compressed
  Parquet gets a clear error, since Parquet is already compressed internally. (#8, thanks @merwin14)
- Docs: Postgres, Snowflake and BigQuery source examples in `docs/sources.md`. (#7, thanks @merwin14)

## 0.2.1 (2026-10-21)

- Fix: works with DuckDB 2.0, which no longer allows a new query while an earlier
  result is still open. Source checks on DataFrames failed with a ResourceInUseException.
- CI: the demo job now sets up Python before installing packages.

## 0.2.0 (2026-10-21)

- Source checks: compare an output table with the raw source it was built from.
  `source_conflict` (default) flags keys where the source sent conflicting values and the
  output silently kept one. `source_mismatch`, `source_missing` and `source_orphan` are opt-in.
- `before` is now optional, so source checks can run when no earlier snapshot exists
  (`pipeverify compare - after.parquet --source raw.parquet ...`).
- New thresholds for source mismatch and missing keys.

## 0.1.0 (2026-10-21)

First release.

- `pipeverify compare` and `pipeverify run` with PASS / REVIEW / BLOCK verdicts
- Checks: schema, row count, missing and new keys, duplicate keys, null rate, changed values,
  column totals, category values
- Sources: CSV, Parquet, JSON, DuckDB tables and queries, SQLAlchemy databases, pandas DataFrames
- Reports: terminal, Markdown (PR comments, job summary) and JSON
- GitHub Action with PR comment and verdict output
- Optional LLM explanation of findings (off by default; data values not sent)
- Retail demo with five realistic scenarios
