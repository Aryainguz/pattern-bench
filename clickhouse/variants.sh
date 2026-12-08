#!/bin/bash
# Cheaper pattern-key variants: CPU cost over 26.3M rows and distinct keys made.
set -euo pipefail
DATA="${DATA:-../data}"   # folder with <System>_full.log_structured.csv
CH="${CLICKHOUSE:-clickhouse} client --port ${CH_PORT:-19700}"
ONE_COPY="Timestamp < '2026-12-01 01:00:00'"
for v in "two_pass:hdx_norm(Body)" "one_pass:hdx_one_pass(Body)" "digit_runs:hdx_digit_runs(Body)" \
         "translate:hdx_translate(Body)" "body_hash:Body"; do
  n=${v%%:*}; e=${v#*:}
  for r in 1 2 3; do
    $CH -q "SELECT uniqExact(cityHash64($e)) FROM logs SETTINGS log_comment='var:$n' FORMAT Null"
  done
  printf '%-11s distinct keys in one copy (6.57M lines): %s\n' "$n" "$($CH -q "SELECT uniqExact(cityHash64($e)) FROM logs WHERE $ONE_COPY")"
done
$CH -q "SYSTEM FLUSH LOGS"
$CH -q "
SELECT replaceOne(log_comment, 'var:', '') AS variant,
       round(quantileExact(0.5)(query_duration_ms)) AS ms_26M_rows,
       round(26288084 / (quantileExact(0.5)(query_duration_ms) / 1000) / 1e6, 1) AS M_rows_per_s
FROM system.query_log
WHERE type = 'QueryFinish' AND log_comment LIKE 'var:%' AND event_time > now() - INTERVAL 30 MINUTE
GROUP BY variant ORDER BY ms_26M_rows FORMAT PrettyCompactMonoBlock"
