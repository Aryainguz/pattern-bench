#!/bin/bash
# Load the 11 Loghub-2.0 datasets into `raw`, then build `logs`: 4 copies,
# each copy spreads every dataset evenly over one hour (4 hours in total).
set -euo pipefail
DATA="${DATA:-../data}"   # folder with <System>_full.log_structured.csv
CH="${CLICKHOUSE:-clickhouse} client --port ${CH_PORT:-19700}"
$CH --multiquery < "$(dirname "$0")/setup.sql"
$CH -q "TRUNCATE TABLE raw"; $CH -q "TRUNCATE TABLE logs"
for d in Apache Linux Proxifier Zookeeper Mac Hadoop HealthApp OpenStack HPC OpenSSH BGL; do
  $CH -q "INSERT INTO raw SELECT '$d', LineId, Content, EventId
          FROM input('LineId UInt64, Content String, EventId String, EventTemplate String')
          FORMAT CSVWithNames" < "$DATA/${d}_full.log_structured.csv"
done
$CH -q "SELECT svc, count() FROM raw GROUP BY svc ORDER BY svc FORMAT PrettyCompactMonoBlock"
start=$(date +%s)
$CH -q "INSERT INTO logs (Timestamp, ServiceName, Body, EventId)
        SELECT toDateTime64('2026-12-01 00:00:00', 9) + toIntervalHour(c)
                 + toIntervalNanosecond(toUInt64(3600e9 * (LineId - 1) / n)) AS ts,
               svc, Content, EventId
        FROM raw
        INNER JOIN (SELECT svc, count() AS n FROM raw GROUP BY svc) USING svc
        ARRAY JOIN [0, 1, 2, 3] AS c"
echo "insert into logs (with text index): $(( $(date +%s) - start ))s"
$CH -q "OPTIMIZE TABLE logs FINAL"
$CH -q "SELECT count() AS rows, min(Timestamp), max(Timestamp) FROM logs FORMAT PrettyCompactMonoBlock"
