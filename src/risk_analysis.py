"""
Restaurant Health Inspection Risk Analytics
--------------------------------------------
Reads inspection/violation data out of the SQLite database (built by
schema.sql), engineers features with Pandas/NumPy, and produces a
0-100 Risk Score per restaurant that predicts likelihood of a future
failed inspection.

Output: risk_scores_for_tableau.csv — ready to drop straight into Tableau
(or Power BI / Excel) for the dashboard layer.

Model choice: a transparent, weighted composite score (not a black-box
classifier) is used deliberately — health departments and business
stakeholders need to be able to explain *why* a restaurant is flagged,
not just get a number out of a model.
"""
import sqlite3
import numpy as np
import pandas as pd

pd.set_option("display.width", 120)

conn = sqlite3.connect("restaurant_inspections.db")
restaurants = pd.read_sql("SELECT * FROM restaurants", conn, parse_dates=["open_date"])
inspections = pd.read_sql("SELECT * FROM inspections", conn, parse_dates=["inspection_date"])
violations = pd.read_sql("SELECT * FROM violations", conn)
conn.close()

TODAY = inspections["inspection_date"].max()  # "as of" date = latest inspection in dataset

# ------------------------------------------------------------------
# 1. Per-restaurant inspection history features (Pandas groupby/agg)
# ------------------------------------------------------------------
inspections = inspections.sort_values(["restaurant_id", "inspection_date"])

hist = inspections.groupby("restaurant_id").agg(
    total_inspections=("inspection_id", "count"),
    failed_inspections=("passed", lambda s: (~s.astype(bool)).sum()),
    avg_score=("score", "mean"),
    worst_score=("score", "min"),
    avg_critical_violations=("critical_violation_count", "mean"),
    last_inspection_date=("inspection_date", "max"),
    last_score=("score", "last"),
    last_passed=("passed", "last"),
).reset_index()

hist["fail_rate"] = hist["failed_inspections"] / hist["total_inspections"]
hist["days_since_last_inspection"] = (TODAY - hist["last_inspection_date"]).dt.days

# ------------------------------------------------------------------
# 2. Trend feature: is this restaurant's score improving or declining?
#    (NumPy linear regression slope of score over time, per restaurant)
# ------------------------------------------------------------------
def score_trend(group: pd.DataFrame) -> float:
    if len(group) < 2:
        return 0.0
    x = (group["inspection_date"] - group["inspection_date"].min()).dt.days.to_numpy(dtype=float)
    y = group["score"].to_numpy(dtype=float)
    # slope via least squares (np.polyfit) — positive = improving, negative = worsening
    slope, _ = np.polyfit(x, y, 1)
    return float(slope)

trend = (
    inspections.groupby("restaurant_id")
    .apply(score_trend, include_groups=False)
    .rename("score_trend_per_day")
    .reset_index()
)

# ------------------------------------------------------------------
# 3. Violation-severity feature: critical violations weighted higher
# ------------------------------------------------------------------
viol_features = (
    violations.assign(is_critical=lambda d: (d["severity"] == "critical").astype(int))
    .groupby("restaurant_id")
    .agg(total_violations=("violation_row_id", "count"),
         critical_violations=("is_critical", "sum"))
    .reset_index()
)
viol_features["critical_violation_share"] = (
    viol_features["critical_violations"] / viol_features["total_violations"].replace(0, np.nan)
).fillna(0)

# ------------------------------------------------------------------
# 4. Assemble master feature table
# ------------------------------------------------------------------
df = (
    restaurants.merge(hist, on="restaurant_id", how="left")
    .merge(trend, on="restaurant_id", how="left")
    .merge(viol_features, on="restaurant_id", how="left")
    .fillna(0)
)

# ------------------------------------------------------------------
# 5. Normalize each risk driver to 0-1 (min-max, NumPy) then blend
#    into a single interpretable Risk Score (0 = safest, 100 = highest risk)
# ------------------------------------------------------------------
def minmax(s: pd.Series) -> np.ndarray:
    arr = s.to_numpy(dtype=float)
    lo, hi = arr.min(), arr.max()
    if hi - lo == 0:
        return np.zeros_like(arr)
    return (arr - lo) / (hi - lo)

df["risk_fail_rate"] = minmax(df["fail_rate"])
df["risk_critical_share"] = minmax(df["critical_violation_share"])
df["risk_low_avg_score"] = minmax(100 - df["avg_score"])
df["risk_worsening_trend"] = minmax(-df["score_trend_per_day"])  # negative slope = worsening = higher risk
df["risk_overdue"] = minmax(df["days_since_last_inspection"].clip(lower=0))

WEIGHTS = {
    "risk_fail_rate": 0.30,
    "risk_critical_share": 0.25,
    "risk_low_avg_score": 0.20,
    "risk_worsening_trend": 0.15,
    "risk_overdue": 0.10,
}

df["risk_score"] = sum(df[col] * w for col, w in WEIGHTS.items()) * 100
df["risk_score"] = df["risk_score"].round(1)

df["risk_tier"] = pd.cut(
    df["risk_score"],
    bins=[-0.1, 25, 50, 75, 100],
    labels=["Low", "Moderate", "High", "Critical"],
)

# ------------------------------------------------------------------
# 6. Output for Tableau / portfolio dashboard
# ------------------------------------------------------------------
output_cols = [
    "restaurant_id", "name", "cuisine", "neighborhood", "seats",
    "total_inspections", "failed_inspections", "fail_rate",
    "avg_score", "worst_score", "last_score", "last_passed",
    "avg_critical_violations", "critical_violations", "critical_violation_share",
    "score_trend_per_day", "days_since_last_inspection",
    "risk_score", "risk_tier",
]
out = df[output_cols].sort_values("risk_score", ascending=False)
out.to_csv("risk_scores_for_tableau.csv", index=False)

print("Top 10 highest-risk restaurants:\n")
print(out.head(10).to_string(index=False))

print("\nRisk tier distribution:")
print(out["risk_tier"].value_counts())

print("\nCuisine-level average risk score:")
print(df.groupby("cuisine")["risk_score"].mean().round(1).sort_values(ascending=False))
