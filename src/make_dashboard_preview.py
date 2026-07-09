"""
Builds a static 4-panel dashboard preview image summarizing the risk model.
This is NOT a replacement for the real Tableau dashboard — it's a portfolio
screenshot you can drop into a README/LinkedIn post, while the actual
interactive dashboard should be built in Tableau Public from
risk_scores_for_tableau.csv (instructions in README.md).
"""
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

df = pd.read_csv("risk_scores_for_tableau.csv")

fig, axes = plt.subplots(2, 2, figsize=(14, 9))
fig.suptitle("Restaurant Health Inspection — Risk Dashboard (Portfolio Preview)", fontsize=15, fontweight="bold")

# Panel 1: Risk tier distribution
tier_order = ["Low", "Moderate", "High", "Critical"]
tier_counts = df["risk_tier"].value_counts().reindex(tier_order)
colors = ["#2E7D32", "#F9A825", "#EF6C00", "#C62828"]
axes[0, 0].bar(tier_order, tier_counts.values, color=colors)
axes[0, 0].set_title("Restaurants by Risk Tier")
axes[0, 0].set_ylabel("Number of restaurants")
for i, v in enumerate(tier_counts.values):
    axes[0, 0].text(i, v + 2, str(int(v)), ha="center", fontweight="bold")

# Panel 2: Avg risk score by cuisine
cuisine_risk = df.groupby("cuisine")["risk_score"].mean().sort_values(ascending=True)
axes[0, 1].barh(cuisine_risk.index, cuisine_risk.values, color="#455A64")
axes[0, 1].set_title("Average Risk Score by Cuisine")
axes[0, 1].set_xlabel("Avg risk score (0-100)")

# Panel 3: Fail rate vs critical violation share (scatter, sized by inspections)
scatter = axes[1, 0].scatter(
    df["fail_rate"], df["critical_violation_share"],
    s=df["total_inspections"] * 8, c=df["risk_score"], cmap="RdYlGn_r", alpha=0.7
)
axes[1, 0].set_title("Fail Rate vs. Critical Violation Share\n(bubble size = # inspections, color = risk score)")
axes[1, 0].set_xlabel("Historical fail rate")
axes[1, 0].set_ylabel("Share of violations that are critical")
plt.colorbar(scatter, ax=axes[1, 0], label="Risk score")

# Panel 4: Top 10 highest-risk restaurants (table-like horizontal bar)
top10 = df.nlargest(10, "risk_score")[::-1]
bar_colors = ["#C62828" if t == "Critical" else "#EF6C00" for t in top10["risk_tier"]]
axes[1, 1].barh(top10["name"] + " (" + top10["cuisine"] + ")", top10["risk_score"], color=bar_colors)
axes[1, 1].set_title("Top 10 Highest-Risk Restaurants")
axes[1, 1].set_xlabel("Risk score (0-100)")
axes[1, 1].tick_params(axis="y", labelsize=8)

plt.tight_layout(rect=[0, 0, 1, 0.96])
plt.savefig("dashboard_preview.png", dpi=150)
print("Saved dashboard_preview.png")
