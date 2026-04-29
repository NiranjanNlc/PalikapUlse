import pandas as pd
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import LabelEncoder

# ── 1. Load CSV ────────────────────────────────────────────────────────────────
palika_df = pd.read_csv("karnali_palika_master.csv")
print(f"Loaded {len(palika_df)} rows, {palika_df.shape[1]} columns")
print("Columns:", palika_df.columns.tolist())

# ── 2. Derived metrics ─────────────────────────────────────────────────────────
# Guard against division by zero with np.where
palika_df["capex_absorption"] = np.where(
    palika_df["capex_allocated_npr"] > 0,
    palika_df["capex_spent_npr"] / palika_df["capex_allocated_npr"],
    np.nan,
)

palika_df["own_source_share"] = np.where(
    (palika_df["own_source_revenue_npr"] + palika_df["federal_grant_npr"]) > 0,
    palika_df["own_source_revenue_npr"]
    / (palika_df["own_source_revenue_npr"] + palika_df["federal_grant_npr"]),
    np.nan,
)

palika_df["capex_per_capita"] = np.where(
    palika_df["population"] > 0,
    palika_df["capex_spent_npr"] / palika_df["population"],
    np.nan,
)

# ── 3. Helper: min-max scale to 0-100 ─────────────────────────────────────────
def _scale_0_100(series: pd.Series) -> pd.Series:
    """Min-max normalise a series to [0, 100]."""
    lo, hi = series.min(), series.max()
    if hi == lo:
        return pd.Series(50.0, index=series.index)
    return (series - lo) / (hi - lo) * 100

# Pillar 1 – Budget Absorption  (higher absorption → higher score)
palika_df["pillar_budget_absorption"] = _scale_0_100(palika_df["capex_absorption"])

# Pillar 2 – Equity
# Equity-adjusted spend: capex_per_capita weighted *down* by deprivation (mpi).
# High deprivation + high spend = more equitable → higher score.
# Simple proxy: capex_per_capita * mpi_headcount  (rewards spending in poor areas)
palika_df["_equity_raw"] = palika_df["capex_per_capita"] * palika_df["mpi_headcount"]
palika_df["pillar_equity"] = _scale_0_100(palika_df["_equity_raw"])

# Pillar 3 – Revenue (own-source fiscal autonomy)
palika_df["pillar_revenue"] = _scale_0_100(palika_df["own_source_share"])

# Pillar 4 – Delivery (proxy via capex_absorption, intentionally separate weight)
palika_df["pillar_delivery"] = _scale_0_100(palika_df["capex_absorption"])

# ── 4. Weighted composite LGPS ─────────────────────────────────────────────────
WEIGHTS = {
    "pillar_budget_absorption": 0.35,
    "pillar_equity":            0.30,
    "pillar_revenue":           0.20,
    "pillar_delivery":          0.15,
}

palika_df["lgps"] = sum(
    palika_df[col] * w for col, w in WEIGHTS.items()
)

print(f"\nLGPS  –  mean: {palika_df['lgps'].mean():.2f} | "
      f"min: {palika_df['lgps'].min():.2f} | max: {palika_df['lgps'].max():.2f}")

# ── 5. Peer rank percentile (within Karnali) ──────────────────────────────────
palika_df["peer_rank_pct"] = palika_df["lgps"].rank(pct=True) * 100

# ── 6. OLS-style regression: predictors of capex_absorption ───────────────────
reg_cols = ["population", "mpi_headcount", "own_source_share",
            "palika_type", "coalition_aligned"]

reg_df = palika_df[reg_cols + ["capex_absorption"]].dropna()

# Encode categorical palika_type
_le = LabelEncoder()
reg_df = reg_df.copy()
reg_df["palika_type_enc"] = _le.fit_transform(reg_df["palika_type"].astype(str))

feature_cols = ["log_pop", "mpi_headcount", "own_source_share",
                "palika_type_enc", "coalition_aligned"]

reg_df["log_pop"] = np.log(reg_df["population"].clip(lower=1))

X = reg_df[feature_cols].values
y = reg_df["capex_absorption"].values

ols = LinearRegression()
ols.fit(X, y)

coef_dict = dict(zip(feature_cols, ols.coef_))
coalition_effect = coef_dict["coalition_aligned"]

print("\n── OLS Regression: predictors of capex_absorption ──")
for feat, coef in coef_dict.items():
    print(f"  {feat:30s}  coef = {coef:+.6f}")
print(f"\n★  Coalition-aligned effect on capex_absorption: "
      f"{coalition_effect:+.4f}  "
      f"({'higher' if coalition_effect > 0 else 'lower'} absorption in coalition-aligned palikas)")
print(f"   R²  = {ols.score(X, y):.4f}  (n={len(y)})")

# ── 7. Build output DataFrame ─────────────────────────────────────────────────
output_cols = [
    "palika_canonical_id", "name_en", "name_ne", "district_id",
    "lgps", "peer_rank_pct",
    "pillar_budget_absorption", "pillar_equity", "pillar_revenue", "pillar_delivery",
    "capex_absorption", "own_source_share", "mpi_headcount", "population",
    "coalition_aligned",
]

# Keep only columns that actually exist (safety for varying CSV schemas)
output_cols_present = [c for c in output_cols if c in palika_df.columns]
missing_cols = set(output_cols) - set(output_cols_present)
if missing_cols:
    print(f"\n⚠  Columns not found in source CSV (skipped): {missing_cols}")

palika_scores = palika_df[output_cols_present].copy()

# ── 8. Save to parquet ────────────────────────────────────────────────────────
palika_scores.to_parquet("palika_score.parquet", index=False)
print(f"\n✅ Saved palika_score.parquet  ({len(palika_scores)} rows, "
      f"{len(palika_scores.columns)} columns)")
print(palika_scores[["name_en", "lgps", "peer_rank_pct",
                       "pillar_budget_absorption", "pillar_equity",
                       "pillar_revenue", "pillar_delivery"]].sort_values(
    "lgps", ascending=False).head(10).to_string(index=False))