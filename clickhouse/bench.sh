#!/bin/bash
# Time ClickStack's sampled pattern query against exact (all-row) alternatives.
# Every query runs 5 times (warm cache); stats come from system.query_log.
set -euo pipefail
DATA="${DATA:-../data}"   # folder with <System>_full.log_structured.csv
CH="${CLICKHOUSE:-clickhouse} client --port ${CH_PORT:-19700}"
RUNS=5

win() {
  case $1 in
    1h_all) echo "Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 01:00:00'" ;;
    4h_all) echo "Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 04:00:00'" ;;
    4h_bgl) echo "Timestamp >= '2026-12-01 00:00:00' AND Timestamp < '2026-12-01 04:00:00' AND ServiceName = 'BGL'" ;;
  esac
}

run() { # name sql
  for i in $(seq $RUNS); do
    $CH -q "$2 SETTINGS log_comment='bench:$1' FORMAT Null"
  done
}

if [ "${1:-}" = "stored" ]; then
  METHODS="stored_key rollup"
else
  METHODS="sample count exact_norm"
fi

for w in 1h_all 4h_all 4h_bgl; do
  W="$(win $w)"
  for m in $METHODS; do
    case $m in
      sample)     run "$w:$m" "SELECT Body AS __hdx_pattern_body, Timestamp AS __hdx_pattern_ts FROM logs WHERE $W ORDER BY rand() DESC LIMIT 10000" ;;
      count)      run "$w:$m" "SELECT count() AS total FROM logs WHERE $W" ;;
      exact_norm) run "$w:$m" "SELECT hdx_norm(Body) AS k, count() AS c, any(Body) AS ex FROM logs WHERE $W GROUP BY k" ;;
      stored_key) run "$w:$m" "SELECT PatternKey, count() AS c, any(Body) AS ex FROM logs WHERE $W GROUP BY PatternKey" ;;
      rollup)
        RW="${W//Timestamp/Bucket}"
        run "$w:$m" "SELECT PatternKey, sum(Hits) AS c, any(Example) AS ex FROM pattern_rollup_15m WHERE $RW GROUP BY PatternKey" ;;
    esac
  done
done

$CH -q "SYSTEM FLUSH LOGS"
$CH -q "
SELECT
    replaceOne(log_comment, 'bench:', '') AS query,
    round(quantileExact(0.5)(query_duration_ms)) AS median_ms,
    formatReadableQuantity(any(read_rows)) AS rows_read,
    formatReadableSize(any(read_bytes)) AS bytes_read,
    formatReadableSize(max(memory_usage)) AS peak_memory
FROM system.query_log
WHERE type = 'QueryFinish' AND log_comment LIKE 'bench:%'
  AND event_time > now() - INTERVAL 30 MINUTE
GROUP BY query
ORDER BY query
FORMAT PrettyCompactMonoBlock"
