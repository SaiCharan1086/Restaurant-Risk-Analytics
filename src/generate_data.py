"""
Generates a realistic synthetic dataset mimicking real municipal restaurant
health inspection open-data schemas (e.g. NYC DOHMH / Chicago Food Inspections).

Tables:
  restaurants  - one row per restaurant
  inspections  - one row per inspection event
  violations   - one row per violation cited during an inspection

Realism built in on purpose (so the SQL/risk-model logic is meaningful):
  - Certain cuisines have structurally higher critical-violation rates
  - Restaurants that fail once are more likely to fail again (repeat-offender effect)
  - Violation severity distribution mirrors real inspection reports
  - Inspection frequency increases after failed inspections (regulatory response)
"""
import numpy as np
import pandas as pd
from datetime import date, timedelta

rng = np.random.default_rng(42)

NEIGHBORHOODS = ["Downtown", "Riverside", "Eastwood", "Midtown", "Harborview",
                  "Old Town", "University District", "Southgate", "Lakeside", "Northfield"]
CUISINES = ["American", "Chinese", "Mexican", "Italian", "Indian", "Thai",
            "Japanese/Sushi", "Fast Food", "Bakery/Cafe", "Bar/Pub"]

# baseline "structural risk" per cuisine (affects violation probability) - not a stereotype claim,
# just a modeling knob so the analysis has real signal to find (raw food handling, fryer volume, etc.)
CUISINE_RISK = {
    "American": 1.0, "Chinese": 1.15, "Mexican": 1.1, "Italian": 0.9,
    "Indian": 1.1, "Thai": 1.05, "Japanese/Sushi": 1.25, "Fast Food": 1.3,
    "Bakery/Cafe": 0.7, "Bar/Pub": 0.95
}

VIOLATION_CATALOG = [
    # (code, description, severity: critical/general, base_weight)
    ("02A", "Food not held at required temperature", "critical", 3),
    ("02B", "Hot food held below 140F", "critical", 3),
    ("03A", "Improper thawing of food", "critical", 2),
    ("04L", "Evidence of mice/rats/insects", "critical", 3),
    ("04N", "Filth flies or other flying insects present", "critical", 2),
    ("05D", "Hand washing facility not accessible", "critical", 2),
    ("06C", "Food worker did not wash hands", "critical", 3),
    ("06D", "Food contact surface not properly washed", "general", 1),
    ("08A", "Facility not vermin proof", "general", 1),
    ("09C", "Food contact surface improperly constructed", "general", 1),
    ("10B", "Plumbing not properly maintained", "general", 1),
    ("10F", "Non-food contact surface improperly maintained", "general", 1),
    ("15L", "Smoke-free workplace posting violation", "general", 1),
    ("16C", "Food not protected from contamination", "critical", 2),
    ("18C", "Proof of food handler training not provided", "general", 1),
    ("20F", "Current inspection report not posted", "general", 1),
]
viol_df = pd.DataFrame(VIOLATION_CATALOG, columns=["code", "description", "severity", "weight"])

N_RESTAURANTS = 500
START = date(2022, 1, 1)
END = date(2025, 12, 31)
span_days = (END - START).days

# ---------- restaurants ----------
restaurants = pd.DataFrame({
    "restaurant_id": np.arange(1, N_RESTAURANTS + 1),
    "name": [f"Establishment {i}" for i in range(1, N_RESTAURANTS + 1)],
    "cuisine": rng.choice(CUISINES, N_RESTAURANTS),
    "neighborhood": rng.choice(NEIGHBORHOODS, N_RESTAURANTS),
    "seats": rng.integers(10, 180, N_RESTAURANTS),
    "open_date": [START - timedelta(days=int(d)) for d in rng.integers(0, 365 * 12, N_RESTAURANTS)],
})
restaurants["risk_multiplier"] = restaurants["cuisine"].map(CUISINE_RISK)
# a hidden "true quality" factor per restaurant (some places are just poorly run) - lognormal so
# most cluster near 1.0 with a long tail of chronically bad actors
restaurants["latent_quality_factor"] = rng.lognormal(mean=0, sigma=0.35, size=N_RESTAURANTS)

# ---------- inspections + violations ----------
inspection_rows = []
violation_rows = []
insp_id = 1
viol_id = 1

for _, r in restaurants.iterrows():
    # number of inspections over the window, more for higher-risk/bigger places
    base_n = rng.integers(3, 9)
    n_inspections = base_n
    cursor = START + timedelta(days=int(rng.integers(0, 200)))
    prior_failed = False

    for k in range(n_inspections):
        if cursor > END:
            break
        insp_type = "Initial" if k == 0 else ("Re-inspection" if prior_failed else "Routine")

        # probability & count of violations driven by cuisine risk * latent quality
        combined_risk = r["risk_multiplier"] * r["latent_quality_factor"]
        expected_violations = max(0.1, rng.poisson(lam=combined_risk * 1.8))

        n_pick = int(min(expected_violations, len(viol_df)))
        if n_pick <= 0:
            chosen = viol_df.iloc[0:0]
        else:
            probs = (viol_df["weight"] / viol_df["weight"].sum()).to_numpy()
            idx = rng.choice(len(viol_df), size=n_pick, replace=False, p=probs)
            chosen = viol_df.iloc[idx]

        critical_count = (chosen["severity"] == "critical").sum()
        score = 100 - chosen["weight"].sum() * 4 - critical_count * 3
        score = int(np.clip(score, 20, 100))

        if score >= 90:
            grade = "A"
        elif score >= 80:
            grade = "B"
        elif score >= 70:
            grade = "C"
        else:
            grade = "F"

        passed = score >= 70
        prior_failed = not passed

        inspection_rows.append({
            "inspection_id": insp_id,
            "restaurant_id": r["restaurant_id"],
            "inspection_date": cursor.isoformat(),
            "inspection_type": insp_type,
            "score": score,
            "grade": grade,
            "critical_violation_count": int(critical_count),
            "total_violation_count": int(len(chosen)),
            "passed": passed,
        })

        for _, v in chosen.iterrows():
            violation_rows.append({
                "violation_row_id": viol_id,
                "inspection_id": insp_id,
                "restaurant_id": r["restaurant_id"],
                "violation_code": v["code"],
                "description": v["description"],
                "severity": v["severity"],
            })
            viol_id += 1

        insp_id += 1
        # next inspection sooner if failed (regulatory follow-up), else routine ~10-14 months later
        gap = rng.integers(45, 100) if prior_failed else rng.integers(280, 420)
        cursor = cursor + timedelta(days=int(gap))

inspections = pd.DataFrame(inspection_rows)
violations = pd.DataFrame(violation_rows)

restaurants_out = restaurants.drop(columns=["risk_multiplier", "latent_quality_factor"])

restaurants_out.to_csv("data/restaurants.csv", index=False)
inspections.to_csv("data/inspections.csv", index=False)
violations.to_csv("data/violations.csv", index=False)

print("restaurants:", restaurants_out.shape)
print("inspections:", inspections.shape)
print("violations:", violations.shape)
