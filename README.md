# pattern-bench

ClickStack's `event_patterns` and `emerging_signals` run Drain on 10,000 random
rows. This benchmark asks how many log types that sample misses, and what an
opt-in **all-rows mode** would cost: normalize every row in ClickHouse, group the
distinct normalized bodies, and run Drain only on those.

Measured 2026-12-08. Data: Loghub-2.0, 14 systems, 50,416,623 lines, each
labeled with its log type (`EventId`). Machine: 10-core Apple laptop, 16 GB,
ClickHouse 26.12.1.

## Metrics

- **Log types found**: a type counts when Drain gives it a group that holds only
  that type's lines and at least 2 lines. For the sample, 2 sampled lines (the
  floor `emerging_signals` uses for a new pattern). Plain average over systems,
  not weighted by volume. It does not require all of a type's lines to be in one
  group.
- **Grouping accuracy (GA)**: share of lines whose group holds exactly the lines
  of their type (the standard log-parsing metric).

## Results

**Log types found** (`python/found_fair.py`, `typescript/bench.ts`):

| | Sample, 10k rows | All-rows, two-pass key | All-rows, cheap key |
|---|---|---|---|
| 14 systems (Python Drain) | 51% | 84% | 81% |
| 11 smaller systems, Python Drain | 58% | 83% | 80% |
| Same 11, ClickStack's TypeScript Drain | 58% | 83% | 80% |
| HDFS, 11.2M lines | 33% | 89% | 85% |
| Spark, 16.1M lines | 16% | 88% | 84% |
| Thunderbird, 16.6M lines | 28% | 84% | 80% |

Linux is the one system where all-rows mode finds fewer types (67-72% vs 73%).

**The gap depends on window size** (`python/window_size.py`): log types with at
least 2 lines in a time window that a 10k sample also reports with 2 lines.

| Rows in window | 10k | 50k | 200k | 1M | 4M |
|---|---|---|---|---|---|
| Sample misses | 0% | 21% | 38% | 60% | 63% |
| Datasets large enough | 14 | 12 | 8 | 4 | 4 |

**Grouping accuracy** is slightly lower than Drain on every row (the slow
reference, not the sample). ClickStack's TypeScript Drain, 11 systems: every row
0.75, all-rows cheap key 0.73 (0.73 in random key order). It varies by system:
HealthApp 0.75 → 0.99, BGL 0.93 → 0.76, OpenSSH 0.71 → 0.63.

**Cost** (`clickhouse/`): 26.3M rows (the 11 smaller systems copied 4 times over
4 hours) in a table shaped like ClickStack's `otel_logs` (same sort key, ZSTD(3),
body text index). Warm cache, median of 5 runs.

| | Sample: `ORDER BY rand() LIMIT 10000` | All-rows, cheap key | All-rows, two-pass key |
|---|---|---|---|
| Query, 6.6M rows | 28 ms | 82 ms | 281 ms |
| Query, 18.5M rows (one service) | 57 ms | 197 ms | 713 ms |
| Query, 26.3M rows | 87 ms | 306 ms | 1,059 ms |
| Bytes read, 26.3M rows | 1.61 GiB | not recorded | 1.56 GiB |
| Peak memory, 26.3M rows | 87 MiB | 527 MiB | 68 MiB |
| Drain, TypeScript (per system) | 10-40 ms | 0-33 ms, worst 255 ms | - |

The sample query already reads all of `Body`, so the extra cost of all-rows mode
is CPU for normalizing each body. Cost grows linearly with rows in the window.

Keys: two-pass key = tokens holding a digit become `<*>`, delimiter runs become
one space (`hdx_norm` in `clickhouse/setup.sql`). Cheap key =
`replaceRegexpAll(Body, '\\d+', '')`.

## Optional: a stored key (separate decision)

Not part of the first proposal; listed for later.

| | Insert 26.3M rows | Extra bytes/row | Query, 26.3M rows |
|---|---|---|---|
| Plain table | 3.3 s | - | - |
| + cheap key column | 3.7 s (+11%) | 0.42 | not measured (two-pass: 84 ms) |
| + two-pass key column | 6.3 s (+120%) | 0.22 | 84 ms |
| + two-pass key + 15-min rollup | 12.4 s (+340%) | rollup 2.5 MiB | 5 ms |

Single `INSERT ... SELECT` runs; real ingestion uses many small batches.

## Discarded results

- **0.82 grouping accuracy for sorted distinct keys.** Order-sensitive: Proxifier
  scores 0.82 in ascending order and 0.00 in reverse, hash or random order
  (`python/ablation.py`). Not claimed.
- **A custom token merge** lowered GA (HealthApp 0.91 to 0.50) and was dropped.

## Caveats

- Loghub log types are log statements, a proxy for what a user calls an error.
- Whole-dataset or contiguous windows with no filters. Filters (one service,
  errors only) shrink windows; at 10k rows or fewer the sample sees everything.
- Normalization can merge values that matter (`404` and `500`) and misses word
  values: OpenSSH has 4,909 keys for 38 types (usernames). 1M random usernames
  gave 940k keys; sort 0.26 s plus Drain 1.55 s in Python, 44 groups.
- One laptop, warm cache only.

## Reproduce

Data: Loghub-2.0, Zenodo record 8275861, `<System>.zip` ->
`<System>_full.log_structured.csv`. Put the CSV files in `data/` (or set
`DATA=/path/to/csvs`). The data is not in this repo.

ClickHouse scripts call `clickhouse client`; set `CLICKHOUSE=/path/to/clickhouse`
and `CH_PORT` if yours differ.

- `python/`: `pip install -r requirements.txt`, then run a script with CSV paths.
- `typescript/`: see its README.
- `clickhouse/`: ClickHouse server on port 19700, then `load.sh`, `bench.sh`,
  `stored.sh`, `variants.sh` (after `variants.sql`), `cheap.sh`.
