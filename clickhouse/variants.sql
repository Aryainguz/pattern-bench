CREATE OR REPLACE FUNCTION hdx_one_pass AS (b) -> replaceRegexpAll(b, '[^\\s=:,()\\[\\]{}"\']*\\d[^\\s=:,()\\[\\]{}"\']*', '');
CREATE OR REPLACE FUNCTION hdx_digit_runs AS (b) -> replaceRegexpAll(b, '\\d+', '');
CREATE OR REPLACE FUNCTION hdx_translate AS (b) -> translate(b, '0123456789', '0000000000');
