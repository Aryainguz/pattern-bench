#!/bin/bash
# Insert cost, storage and query time of a stored pattern key.
#   logs_a: ClickStack-shaped table (with body text index)
#   logs_b: + PatternKey MATERIALIZED column
#   logs_c: + PatternKey + a 15-minute rollup materialized view
# The same 26.3M rows from `logs` go into each; stats from system.query_log.
set -euo pipefail
DATA="${DATA:-../data}"   # folder with <System>_full.log_structured.csv
CH="${CLICKHOUSE:-clickhouse} client --port ${CH_PORT:-19700}"
RUNS=5

for t in logs_a logs_b logs_c pattern_rollup_15m; do $CH -q "DROP TABLE IF EXISTS $t SYNC"; done
$CH -q "DROP VIEW IF EXISTS pattern_rollup_15m_mv SYNC"

$CH -q "CREATE TABLE logs_a AS logs"
$CH -q "CREATE TABLE logs_b AS logs"
$CH -q "ALTER TABLE logs_b ADD COLUMN PatternKey UInt64 MATERIALIZED cityHash64(hdx_norm(Body)) CODEC(ZSTD(3))"
$CH -q "CREATE TABLE logs_c AS logs_b"
$CH --multiquery -q "
CREATE TABLE pattern_rollup_15m
(
    ServiceName LowCardinality(String),
    Bucket DateTime,
    PatternKey UInt64,
    Hits SimpleAggregateFunction(sum, UInt64),
    FirstSeen SimpleAggregateFunction(min, DateTime64(9)),
    Example SimpleAggregateFunction(any, String)
)
ENGINE = AggregatingMergeTree
PARTITION BY toDate(Bucket)
ORDER BY (ServiceName, Bucket, PatternKey);
CREATE MATERIALIZED VIEW pattern_rollup_15m_mv TO pattern_rollup_15m AS
SELECT ServiceName, toStartOfFifteenMinutes(Timestamp) AS Bucket, PatternKey,
       count() AS Hits, min(Timestamp) AS FirstSeen, any(Body) AS Example
FROM logs_c
GROUP BY ServiceName, Bucket, PatternKey;"

for t in logs_a logs_b logs_c; do
  $CH -q "INSERT INTO $t (Timestamp, ServiceName, Body, EventId)
          SELECT Timestamp, ServiceName, Body, EventId FROM logs
          SETTINGS log_comment='ins:$t'"
done
for t in logs_a logs_b logs_c pattern_rollup_15m; do $CH -q "OPTIMIZE TABLE $t FINAL"; done

run() { for i in $(seq $RUNS); do $CH -q "$2 SETTINGS log_comment='bench:$1' FORMAT Null"; done; }
for w in 1h_all 4h_all 4h_bgl; do
  case $w in
    1h_all) W="Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 01:00:00'" ;;
    4h_all) W="Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 04:00:00'" ;;
    4h_bgl) W="Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 04:00:00' AND ServiceName = 'BGL'" ;;
  esac
  RW="${W//Timestamp/Bucket}"
  run "$w:stored_key" "SELECT PatternKey, count() AS c, any(Body) AS ex FROM logs_b WHERE $W GROUP BY PatternKey"
  run "$w:rollup" "SELECT PatternKey, sum(Hits) AS c, min(FirstSeen) AS first, any(Example) AS ex FROM pattern_rollup_15m WHERE $RW GROUP BY PatternKey"
done

$CH -q "SYSTEM FLUSH LOGS"
echo "== insert of 26.3M rows"
$CH -q "
SELECT replaceOne(log_comment, 'ins:', '') AS target, query_duration_ms AS ms,
       formatReadableSize(memory_usage) AS peak_memory
FROM system.query_log
WHERE type = 'QueryFinish' AND log_comment LIKE 'ins:%' AND event_time > now() - INTERVAL 30 MINUTE
ORDER BY target FORMAT PrettyCompactMonoBlock"
echo "== storage"
$CH -q "
SELECT table, name AS column, formatReadableSize(sum(data_compressed_bytes)) AS on_disk,
       round(sum(data_compressed_bytes) / 26288084, 2) AS bytes_per_row
FROM system.columns
WHERE database = currentDatabase() AND table IN ('logs_b') AND name IN ('Body', 'PatternKey')
GROUP BY table, name ORDER BY table, name FORMAT PrettyCompactMonoBlock"
$CH -q "
SELECT table, formatReadableSize(sum(bytes_on_disk)) AS on_disk, sum(rows) AS rows
FROM system.parts
WHERE active AND database = currentDatabase() AND table IN ('logs_a', 'logs_b', 'logs_c', 'pattern_rollup_15m')
GROUP BY table ORDER BY table FORMAT PrettyCompactMonoBlock"
echo "== queries"
$CH -q "
SELECT replaceOne(log_comment, 'bench:', '') AS query,
       round(quantileExact(0.5)(query_duration_ms)) AS median_ms,
       formatReadableQuantity(any(read_rows)) AS rows_read,
       formatReadableSize(any(read_bytes)) AS bytes_read,
       formatReadableSize(max(memory_usage)) AS peak_memory
FROM system.query_log
WHERE type = 'QueryFinish' AND log_comment LIKE 'bench:%' AND event_time > now() - INTERVAL 60 MINUTE
GROUP BY query ORDER BY query FORMAT PrettyCompactMonoBlock"
