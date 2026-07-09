# Restaurant Health Inspection Risk Analytics

End-to-end data analytics project using **SQL, Python (Pandas/NumPy), SQLite, and Tableau**. Includes a full pipeline (RAW → SCHEMA → ANALYTICS → RISK MODEL) and an interactive dashboard.

## Table of Contents
1. [Project Goals](#project-goals)
2. [Tech Stack](#tech-stack)
3. [Folder Structure](#folder-structure)
4. [End-to-End Data Pipeline](#end-to-end-data-pipeline)
5. [Tableau Dashboard](#tableau-dashboard)
6. [Key Results & Insights](#key-results--insights)
7. [How to Run the Project Locally](#how-to-run-the-project-locally)
8. [What This Project Demonstrates](#what-this-project-demonstrates)
9. [Data Note](#data-note)

---

## Project Goals
- Centralize restaurant inspection and violation data in a relational SQL database
- Clean and structure the data for analysis
- Engineer a risk-scoring model to predict which restaurants are likely to fail their next inspection
- Build a Tableau dashboard so non-technical stakeholders can prioritize inspection resources

## Tech Stack
- **SQLite** — schema design, indexing, querying
- **SQL** — joins, window functions, CTEs, aggregation
- **Python (Pandas, NumPy)** — feature engineering, risk-score modeling
- **Tableau Public** — data visualization & dashboard
- **Git & GitHub** — version control and project management

## Folder Structure
```
restaurant-risk-analytics/
│
├── data/
│   └── raw/                          # restaurants.csv, inspections.csv, violations.csv
│
├── sql/
│   ├── staging/
│   │   └── 01_create_schema.sql      # database schema + indexes
│   └── analytics/
│       └── 02_analysis_queries.sql   # 8 analysis queries (joins, window fns, CTEs)
│
├── src/
│   ├── generate_data.py              # synthetic data generator
│   ├── risk_analysis.py              # Pandas/NumPy risk-scoring model
│   └── make_dashboard_preview.py     # static dashboard preview generator
│
├── tableau/
│   ├── README.md
│   ├── dashboard_1_risk_overview.png
│   └── risk_scores_for_tableau.csv   # Tableau data source
│
├── .gitignore
└── README.md
```

## End-to-End Data Pipeline

### 1. Data Generation (`src/generate_data.py`)
Generates realistic restaurant, inspection, and violation records with genuine analytical signal (cuisine-based risk variance, repeat-offender patterns, regulatory follow-up timing) — structured to match real municipal open-data schemas (e.g. NYC DOHMH, Chicago Food Inspections).

### 2. Schema Layer (`sql/staging/01_create_schema.sql`)
Creates the `restaurants` → `inspections` → `violations` relational schema with indexes for query performance.

### 3. Analytics Layer (`sql/analytics/02_analysis_queries.sql`)
8 queries answering real operational questions:
- Pass rate & average score by cuisine
- Repeat-offender detection (2+ failures)
- Quarterly citywide compliance trend
- Neighborhood risk ranking
- Most frequently cited violations
- **Window function** — days since each restaurant's previous inspection
- **CTE** — does a re-inspection actually raise the score afterward?
- Restaurants overdue for inspection (>365 days)

### 4. Risk Model (`src/risk_analysis.py`)
Pandas aggregates inspection history per restaurant. NumPy (`np.polyfit`) computes a score trend per restaurant. Five risk drivers are min-max normalized and combined into a weighted, interpretable **0–100 Risk Score**:

| Driver | Weight |
|---|---|
| Historical fail rate | 30% |
| Critical violation share | 25% |
| Low average score | 20% |
| Worsening score trend | 15% |
| Days overdue for inspection | 10% |

### 5. Tableau Dashboard
Output (`tableau/risk_scores_for_tableau.csv`) is imported into Tableau to build an interactive dashboard — see [`tableau/README.md`](tableau/README.md).

## Tableau Dashboard

![Risk Overview Dashboard](tableau/dashboard_1_risk_overview.png)

## Key Results & Insights
- Fast Food and Chinese-cuisine establishments carry the highest average risk scores (47.2 and 45.1 respectively)
- 11 restaurants fall into the "Critical" risk tier
- Several Critical-tier restaurants are 900+ days overdue for re-inspection — the highest-priority enforcement targets
- Re-inspections show a measurable score improvement, validating the current regulatory follow-up process

## How to Run the Project Locally
```bash
pip install pandas numpy matplotlib

# 1. Generate data
python3 src/generate_data.py

# 2. Load into SQLite
python3 -c "
import sqlite3, pandas as pd
conn = sqlite3.connect('restaurant_inspections.db')
conn.executescript(open('sql/staging/01_create_schema.sql').read())
for t in ['restaurants','inspections','violations']:
    pd.read_csv(f'data/raw/{t}.csv').to_sql(t, conn, if_exists='append', index=False)
conn.commit()
"

# 3. Run the risk model
python3 src/risk_analysis.py

# 4. Generate dashboard preview
python3 src/make_dashboard_preview.py
```
Then import `tableau/risk_scores_for_tableau.csv` into Tableau Public to build the live interactive dashboard.

## What This Project Demonstrates
- Relational database design and query writing (joins, window functions, CTEs)
- Feature engineering and interpretable scoring-model design in Pandas/NumPy
- Translating a raw dataset into a stakeholder-facing decision tool
- End-to-end ownership of a data pipeline from raw data to dashboard

## Data Note
This project uses a synthetic dataset generated to match the schema and statistical patterns of real municipal open-data portals. The pipeline is data-source-agnostic — swapping in a real city's inspection CSVs requires no code changes, only mapping columns to the existing schema.
