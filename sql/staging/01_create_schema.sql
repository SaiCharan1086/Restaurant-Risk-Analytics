-- ============================================================
-- Restaurant Health Inspection Risk Analytics
-- Schema for SQLite (portable to Postgres/MySQL with minor tweaks)
-- ============================================================

DROP TABLE IF EXISTS violations;
DROP TABLE IF EXISTS inspections;
DROP TABLE IF EXISTS restaurants;

CREATE TABLE restaurants (
    restaurant_id   INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    cuisine         TEXT NOT NULL,
    neighborhood    TEXT NOT NULL,
    seats           INTEGER,
    open_date       DATE
);

CREATE TABLE inspections (
    inspection_id           INTEGER PRIMARY KEY,
    restaurant_id           INTEGER NOT NULL REFERENCES restaurants(restaurant_id),
    inspection_date         DATE NOT NULL,
    inspection_type         TEXT NOT NULL,      -- Initial / Routine / Re-inspection
    score                   INTEGER NOT NULL,   -- 0-100, higher = better
    grade                   TEXT NOT NULL,      -- A/B/C/F
    critical_violation_count INTEGER NOT NULL,
    total_violation_count  INTEGER NOT NULL,
    passed                  INTEGER NOT NULL    -- 1/0
);

CREATE TABLE violations (
    violation_row_id INTEGER PRIMARY KEY,
    inspection_id     INTEGER NOT NULL REFERENCES inspections(inspection_id),
    restaurant_id     INTEGER NOT NULL REFERENCES restaurants(restaurant_id),
    violation_code    TEXT NOT NULL,
    description       TEXT NOT NULL,
    severity          TEXT NOT NULL  -- critical / general
);

CREATE INDEX idx_inspections_restaurant ON inspections(restaurant_id);
CREATE INDEX idx_inspections_date ON inspections(inspection_date);
CREATE INDEX idx_violations_inspection ON violations(inspection_id);
CREATE INDEX idx_violations_restaurant ON violations(restaurant_id);
