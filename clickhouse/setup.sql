-- Staging: one row per labeled Loghub line.
CREATE TABLE IF NOT EXISTS raw
(
    svc LowCardinality(String),
    LineId UInt64,
    Content String,
    EventId String
)
ENGINE = MergeTree ORDER BY (svc, LineId);

-- Same columns, codecs, sort key and body text index as ClickStack's otel_logs
-- (docker/otel-collector/schema/seed/00002_otel_logs.sql), minus unused columns.
-- EventId is the ground-truth label, used only to check results.
CREATE TABLE IF NOT EXISTS logs
(
    Timestamp DateTime64(9) CODEC(Delta, ZSTD(3)),
    ServiceName LowCardinality(String) CODEC(ZSTD(3)),
    Body String CODEC(ZSTD(3)),
    EventId LowCardinality(String),
    INDEX idx_lower_body lower(Body) TYPE text(tokenizer = 'splitByNonAlpha')
)
ENGINE = MergeTree
PARTITION BY toDate(Timestamp)
ORDER BY (toStartOfFiveMinutes(Timestamp), ServiceName, Timestamp)
SETTINGS index_granularity = 8192;

-- The pattern key text: every token holding a digit becomes <*>, delimiter runs
-- become one space. Matches pilot/layer2.py key().
CREATE FUNCTION IF NOT EXISTS hdx_norm AS (b) -> trimBoth(replaceRegexpAll(
    replaceRegexpAll(b, '[^\\s=:,()\\[\\]{}"\']*\\d[^\\s=:,()\\[\\]{}"\']*', '<*>'),
    '[\\s=:,()\\[\\]{}"\']+', ' '));
