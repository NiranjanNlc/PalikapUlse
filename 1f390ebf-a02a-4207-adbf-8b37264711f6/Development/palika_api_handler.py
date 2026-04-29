import pandas as pd
import json

# ── 1. Load assets ────────────────────────────────────────────────────────────
scores_df = pd.read_parquet("palika_score.parquet")
narratives_df = pd.read_parquet("palika_narratives.parquet")

# ── 2. Show the existing narrative example ────────────────────────────────────
print("── EXISTING NARRATIVE EXAMPLE ──────────────────────────────────────")
_ex = narratives_df.iloc[0]
print(f"Palika ID : {_ex['palika_canonical_id']}")
print()
print(_ex["narrative"])
print()

# ── 3. Merge on palika_canonical_id (left join keeps all score rows) ──────────
merged_df = scores_df.merge(narratives_df, on="palika_canonical_id", how="left")

# ── 4. Route handler ──────────────────────────────────────────────────────────
def handle_get_palika(code: str) -> tuple[dict, int]:
    """
    Handle GET /palika/{code}
    Returns (response_dict, http_status_code).
    """
    row = merged_df[merged_df["palika_canonical_id"] == code]

    if row.empty:
        return {"error": "palika code not found", "code": code}, 404

    r = row.iloc[0]

    def _cast(val):
        """Cast numpy/pandas scalars to plain Python types for JSON safety."""
        if pd.isna(val):
            return None
        if hasattr(val, "item"):          # numpy scalar
            return val.item()
        return val

    response = {
        "palika_canonical_id": _cast(r.get("palika_canonical_id")),
        "name_en":               _cast(r.get("name_en")),
        "name_ne":               _cast(r.get("name_ne")),
        "district_id":           _cast(r.get("district_id")),
        "lgps":                  _cast(r.get("lgps")),
        "peer_rank_pct":         _cast(r.get("peer_rank_pct")),
        "pillar_budget_absorption": _cast(r.get("pillar_budget_absorption")),
        "pillar_equity":         _cast(r.get("pillar_equity")),
        "pillar_revenue":        _cast(r.get("pillar_revenue")),
        "pillar_delivery":       _cast(r.get("pillar_delivery")),
        "narrative":             _cast(r.get("narrative")),   # populated for NPL-KAR-66-005
    }

    return response, 200


# ── 5. Test with the palika that HAS a narrative (from palika_narratives.parquet) ──
narrative_code = narratives_df.iloc[0]["palika_canonical_id"]   # NPL-KAR-66-005
response_body, status_code = handle_get_palika(narrative_code)

print(f"GET /palika/{narrative_code}")
print(f"HTTP {status_code}")
print(json.dumps(response_body, ensure_ascii=False, indent=2))

# ── 6. Also test a palika without a narrative yet ─────────────────────────────
test_code = "NPL-KAR-61-001"
response_body_no_narrative, status_code_no_narrative = handle_get_palika(test_code)

print(f"\nGET /palika/{test_code}  (no narrative yet)")
print(f"HTTP {status_code_no_narrative}")
print(json.dumps(response_body_no_narrative, ensure_ascii=False, indent=2))

# ── 7. Also test a 404 case ───────────────────────────────────────────────────
missing_code = "NPL-KAR-00-000"
err_body, err_status = handle_get_palika(missing_code)

print(f"\nGET /palika/{missing_code}")
print(f"HTTP {err_status}")
print(json.dumps(err_body, ensure_ascii=False, indent=2))