WITH scripts AS (
  SELECT * FROM facts WHERE kind = 'script'
), lines AS (
  SELECT CAST(label AS INT) AS n, weight AS hits
  FROM facts WHERE kind = 'length'
)
SELECT count(*) AS scripts, sum(weight) AS words,
       round(sum(weight) / 2.0, 1) AS seconds120,
       count(*) FILTER (WHERE weight <= 40) AS fits,
       (SELECT sum(hits) FROM lines) AS sentences,
       (SELECT round(sum(n * hits) / sum(hits), 2) FROM lines) AS mean,
       (SELECT sum(IF(n > 16, hits, 0)) FROM lines) AS long_lines
FROM scripts;

SELECT label, sum(weight) AS uses, count(*) AS coverage
FROM facts WHERE kind = 'start'
GROUP BY label ORDER BY coverage DESC, uses DESC, label LIMIT 10;

SELECT label, sum(weight) AS uses, count(*) AS coverage
FROM facts WHERE kind = 'word'
GROUP BY label ORDER BY uses DESC, coverage DESC, label LIMIT 10;

SELECT CASE WHEN weight <= 30 THEN 'Up to 15 s'
            WHEN weight <= 40 THEN '15–20 s'
            WHEN weight <= 60 THEN '20–30 s'
            ELSE 'Over 30 s' END AS slot, count(*) AS scripts
FROM facts WHERE kind = 'script'
GROUP BY slot ORDER BY min(weight);
