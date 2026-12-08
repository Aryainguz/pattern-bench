#!/bin/bash
# Cheap key (digit runs deleted): exact query time at read, and insert cost when stored.
set -euo pipefail
DATA="${DATA:-../data}"   # folder with <System>_full.log_structured.csv
CH="${CLICKHOUSE:-clickhouse} client --port ${CH_PORT:-19700}"
$CH -q "DROP TABLE IF EXISTS logs_d SYNC"
$CH -q "CREATE TABLE logs_d AS logs"
$CH -q "ALTER TABLE logs_d ADD COLUMN PatternKey UInt64 MATERIALIZED cityHash64(hdx_digit_runs(Body)) CODEC(ZSTD(3))"
for i in 1 2 3; do
  $CH -q "TRUNCATE TABLE logs_d"
  $CH -q "INSERT INTO logs_d (Timestamp, ServiceName, Body, EventId) SELECT Timestamp, ServiceName, Body, EventId FROM logs SETTINGS log_comment='ins2:logs_d_cheap_key'"
  $CH -q "TRUNCATE TABLE logs_a"
  $CH -q "INSERT INTO logs_a (Timestamp, ServiceName, Body, EventId) SELECT Timestamp, ServiceName, Body, EventId FROM logs SETTINGS log_comment='ins2:logs_a_plain'"
done
$CH -q "OPTIMIZE TABLE logs_d FINAL"
run() { for i in 1 2 3 4 5; do $CH -q "$2 SETTINGS log_comment='bench:$1' FORMAT Null"; done; }
for w in 1h_all 4h_all 4h_bgl; do
  case $w in
    1h_all) W="Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 01:00:00'" ;;
    4h_all) W="Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 04:00:00'" ;;
    4h_bgl) W="Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 04:00:00' AND ServiceName = 'BGL'" ;;
  esac
  run "$w:exact_cheap" "SELECT hdx_digit_runs(Body) AS k, count() AS c, any(Body) AS ex FROM logs WHERE $W GROUP BY k"
done
$CH -q "SYSTEM FLUSH LOGS"
$CH -q "SELECT replaceOne(log_comment,'ins2:','') AS insert_26M_rows, round(quantileExact(0.5)(query_duration_ms)) AS median_ms
        FROM system.query_log WHERE type='QueryFinish' AND log_comment LIKE 'ins2:%' AND event_time > now() - INTERVAL 30 MINUTE
        GROUP BY insert_26M_rows ORDER BY insert_26M_rows FORMAT PrettyCompactMonoBlock"
$CH -q "SELECT replaceOne(log_comment,'bench:','') AS query, round(quantileExact(0.5)(query_duration_ms)) AS median_ms,
        formatReadableSize(max(memory_usage)) AS peak_memory
        FROM system.query_log WHERE type='QueryFinish' AND log_comment LIKE 'bench:%' AND event_time > now() - INTERVAL 90 MINUTE
        GROUP BY query ORDER BY query FORMAT PrettyCompactMonoBlock"
$CH -q "SELECT name, round(sum(data_compressed_bytes)/26288084, 2) AS bytes_per_row FROM system.columns
        WHERE database=currentDatabase() AND table='logs_d' AND name IN ('Body','PatternKey') GROUP BY name FORMAT PrettyCompactMonoBlock"
