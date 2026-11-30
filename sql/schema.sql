CREATE TABLE arrivals (
    arrival_date TEXT NOT NULL,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    country TEXT NOT NULL,
    region TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('market', 'group', 'domestic', 'total')),
    visitors INTEGER NOT NULL CHECK (visitors >= 0),
    source_label TEXT NOT NULL,
    source_period TEXT NOT NULL,
    PRIMARY KEY (arrival_date, country)
) WITHOUT ROWID;

CREATE INDEX arrivals_by_year ON arrivals (year, month, kind);

CREATE VIEW monthly_series AS
SELECT 'Reported total' AS level, country AS segment, arrival_date, year, month,
       visitors, country AS members
FROM arrivals WHERE kind = 'total'
UNION ALL
SELECT 'Market', country, arrival_date, year, month, visitors, country
FROM arrivals WHERE kind = 'market'
UNION ALL
SELECT 'Region', region, arrival_date, year, month, SUM(visitors),
       GROUP_CONCAT(country, '|')
FROM (
    SELECT * FROM arrivals WHERE kind IN ('market', 'group')
    ORDER BY country
)
GROUP BY region, arrival_date, year, month;

CREATE VIEW monthly_metrics AS
WITH history AS (
    SELECT *,
           LAG(year) OVER comparable_month AS prior_year,
           LAG(visitors) OVER comparable_month AS prior_visitors,
           LAG(members) OVER comparable_month AS prior_members
    FROM monthly_series
    WINDOW comparable_month AS (PARTITION BY level, segment, month ORDER BY year)
)
SELECT h.level, h.segment, h.arrival_date, h.year, h.month, h.visitors,
       CASE WHEN h.year = h.prior_year + 1 AND h.members = h.prior_members
            THEN h.prior_visitors END AS prior_visitors,
       CASE WHEN h.members = b.members THEN b.visitors END AS baseline_visitors,
       CASE WHEN h.year = h.prior_year + 1 AND h.members = h.prior_members
            THEN 100.0 * (h.visitors - h.prior_visitors) / NULLIF(h.prior_visitors, 0)
       END AS yoy_pct,
       CASE WHEN h.members = b.members
            THEN 100.0 * h.visitors / NULLIF(b.visitors, 0) END AS recovery_pct
FROM history h
LEFT JOIN monthly_series b ON b.level = h.level AND b.segment = h.segment
    AND b.month = h.month AND b.year = 2019;

-- Each comparison uses the same January-to-cutoff window in all three years.
CREATE VIEW period_metrics AS
WITH periods AS (
    SELECT year, MAX(month) AS last_month FROM arrivals GROUP BY year
), totals AS (
    SELECT m.level, m.segment, m.year, p.last_month, SUM(m.visitors) AS visitors,
           CASE WHEN COUNT(m.prior_visitors) = p.last_month
                THEN SUM(m.prior_visitors) END AS prior_visitors,
           CASE WHEN COUNT(m.baseline_visitors) = p.last_month
                THEN SUM(m.baseline_visitors) END AS baseline_visitors
    FROM monthly_metrics m JOIN periods p USING (year)
    GROUP BY m.level, m.segment, m.year, p.last_month
    HAVING COUNT(*) = p.last_month
)
SELECT *,
       100.0 * (visitors - prior_visitors) / NULLIF(prior_visitors, 0) AS yoy_pct,
       100.0 * visitors / NULLIF(baseline_visitors, 0) AS recovery_pct
FROM totals;

CREATE VIEW market_recovery AS
SELECT segment AS country, MIN(year) AS first_recovered_year
FROM period_metrics
WHERE level = 'Market' AND year >= 2022 AND last_month = 12 AND recovery_pct >= 100
GROUP BY segment;

-- Use complete recent years so every calendar month has the same denominator.
CREATE VIEW seasonality AS
WITH full_years AS (
    SELECT year FROM period_metrics
    WHERE level = 'Reported total' AND segment = 'All arrivals'
      AND year >= 2023 AND last_month = 12
), comparable AS (
    SELECT level, segment FROM monthly_series JOIN full_years USING (year)
    GROUP BY level, segment
    HAVING COUNT(*) = 12 * (SELECT COUNT(*) FROM full_years)
       AND COUNT(DISTINCT members) = 1
), months AS (
    SELECT s.level, s.segment, s.month, AVG(s.visitors) AS avg_visitors,
           COUNT(*) AS year_count, MIN(s.year) AS first_year, MAX(s.year) AS last_year
    FROM monthly_series s JOIN full_years USING (year)
    JOIN comparable c ON c.level = s.level AND c.segment = s.segment
    GROUP BY s.level, s.segment, s.month
)
SELECT *, 100.0 * avg_visitors /
       NULLIF(AVG(avg_visitors) OVER (PARTITION BY level, segment), 0) AS seasonality_index
FROM months;
