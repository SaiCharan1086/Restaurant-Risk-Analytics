-- ============================================================
-- Restaurant Health Inspection Risk Analytics — Analysis Queries
-- Engine: SQLite (uses window functions, CTEs, date functions)
-- ============================================================

-- 1. Overall pass rate and average score by cuisine type
-- Business question: which cuisine categories run the highest compliance risk?
SELECT
    r.cuisine,
    COUNT(*)                                   AS total_inspections,
    ROUND(AVG(i.score), 1)                     AS avg_score,
    ROUND(100.0 * SUM(i.passed) / COUNT(*), 1) AS pass_rate_pct,
    ROUND(AVG(i.critical_violation_count), 2)  AS avg_critical_violations
FROM inspections i
JOIN restaurants r ON r.restaurant_id = i.restaurant_id
GROUP BY r.cuisine
ORDER BY pass_rate_pct ASC;


-- 2. Repeat-offender detection: restaurants with 2+ failed inspections
-- Business question: who needs priority re-inspection / enforcement?
SELECT
    r.restaurant_id,
    r.name,
    r.cuisine,
    r.neighborhood,
    COUNT(*) FILTER (WHERE i.passed = 0) AS failed_inspections,
    COUNT(*)                              AS total_inspections,
    ROUND(AVG(i.score), 1)                AS avg_score
FROM inspections i
JOIN restaurants r ON r.restaurant_id = i.restaurant_id
GROUP BY r.restaurant_id
HAVING failed_inspections >= 2
ORDER BY failed_inspections DESC, avg_score ASC;


-- 3. Trend over time: quarterly pass rate citywide
-- Business question: is overall compliance improving or worsening?
SELECT
    strftime('%Y', inspection_date) || '-Q' ||
        ((CAST(strftime('%m', inspection_date) AS INTEGER) - 1) / 3 + 1) AS year_quarter,
    COUNT(*)                                   AS inspections,
    ROUND(100.0 * SUM(passed) / COUNT(*), 1)   AS pass_rate_pct,
    ROUND(AVG(score), 1)                       AS avg_score
FROM inspections
GROUP BY year_quarter
ORDER BY year_quarter;


-- 4. Neighborhood risk ranking (min 15 inspections to avoid small-sample noise)
SELECT
    r.neighborhood,
    COUNT(*)                                    AS total_inspections,
    ROUND(AVG(i.score), 1)                      AS avg_score,
    ROUND(100.0 * SUM(i.passed) / COUNT(*), 1)  AS pass_rate_pct,
    SUM(i.critical_violation_count)             AS total_critical_violations
FROM inspections i
JOIN restaurants r ON r.restaurant_id = i.restaurant_id
GROUP BY r.neighborhood
HAVING total_inspections >= 15
ORDER BY pass_rate_pct ASC;


-- 5. Most frequently cited violation codes, split by severity
SELECT
    v.violation_code,
    v.description,
    v.severity,
    COUNT(*) AS times_cited,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM violations), 2) AS pct_of_all_violations
FROM violations v
GROUP BY v.violation_code, v.description, v.severity
ORDER BY times_cited DESC
LIMIT 10;


-- 6. Window function: days since each restaurant's previous inspection
-- (feeds directly into the "overdue for inspection" logic in the Python risk model)
SELECT
    restaurant_id,
    inspection_date,
    score,
    passed,
    LAG(inspection_date) OVER (
        PARTITION BY restaurant_id ORDER BY inspection_date
    ) AS previous_inspection_date,
    julianday(inspection_date) - julianday(
        LAG(inspection_date) OVER (PARTITION BY restaurant_id ORDER BY inspection_date)
    ) AS days_since_last_inspection
FROM inspections
ORDER BY restaurant_id, inspection_date;


-- 7. Re-inspection effectiveness: do re-inspections actually fix the problem?
-- Business question: compare score BEFORE a failure to score on the FOLLOWING re-inspection
WITH ordered AS (
    SELECT
        restaurant_id,
        inspection_id,
        inspection_date,
        inspection_type,
        score,
        passed,
        LEAD(score) OVER (PARTITION BY restaurant_id ORDER BY inspection_date) AS next_score,
        LEAD(inspection_type) OVER (PARTITION BY restaurant_id ORDER BY inspection_date) AS next_type
    FROM inspections
)
SELECT
    COUNT(*)                                       AS failed_then_reinspected,
    ROUND(AVG(score), 1)                            AS avg_score_at_failure,
    ROUND(AVG(next_score), 1)                       AS avg_score_at_reinspection,
    ROUND(AVG(next_score) - AVG(score), 1)          AS avg_improvement
FROM ordered
WHERE passed = 0 AND next_type = 'Re-inspection';


-- 8. Currently "overdue" restaurants: last inspection > 365 days ago (as of latest date in data)
WITH last_insp AS (
    SELECT restaurant_id, MAX(inspection_date) AS last_date
    FROM inspections
    GROUP BY restaurant_id
),
max_date AS (SELECT MAX(inspection_date) AS d FROM inspections)
SELECT
    r.restaurant_id, r.name, r.cuisine, r.neighborhood,
    li.last_date,
    CAST(julianday((SELECT d FROM max_date)) - julianday(li.last_date) AS INTEGER) AS days_overdue
FROM last_insp li
JOIN restaurants r ON r.restaurant_id = li.restaurant_id
WHERE julianday((SELECT d FROM max_date)) - julianday(li.last_date) > 365
ORDER BY days_overdue DESC;
