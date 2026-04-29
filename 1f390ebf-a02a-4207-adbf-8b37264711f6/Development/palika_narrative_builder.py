import pandas as pd

# ── 1. Load parquet and select highest-LGPS palika ─────────────────────────────
scores = pd.read_parquet("palika_score.parquet")

# Select the palika with the highest LGPS score
demo = scores.nlargest(1, "lgps").iloc[0]

# ── 2. Build facts dict ────────────────────────────────────────────────────────
pillar_map = {
    "budget_absorption": float(demo["pillar_budget_absorption"]),
    "equity":            float(demo["pillar_equity"]),
    "revenue":           float(demo["pillar_revenue"]),
    "delivery":          float(demo["pillar_delivery"]),
}

facts = {
    "palika_canonical_id": demo["palika_canonical_id"],
    "palika_name_en":      demo["name_en"],
    "palika_name_ne":      demo["name_ne"],
    "lgps":                round(float(demo["lgps"]), 2),
    "peer_rank_pct":       round(float(demo["peer_rank_pct"]), 2),
    "pillars":             {k: round(v, 2) for k, v in pillar_map.items()},
}

# ── 3. Determine strongest and weakest pillars ─────────────────────────────────
strongest_key = max(pillar_map, key=pillar_map.get)
weakest_key   = min(pillar_map, key=pillar_map.get)

# Human-readable pillar labels (English + Nepali)
pillar_label_en = {
    "budget_absorption": "budget absorption",
    "equity":            "equity",
    "revenue":           "revenue autonomy",
    "delivery":          "service delivery",
}
pillar_label_ne = {
    "budget_absorption": "बजेट अवशोषण",
    "equity":            "समानता",
    "revenue":           "राजस्व स्वायत्तता",
    "delivery":          "सेवा प्रवाह",
}

strongest_en = pillar_label_en[strongest_key]
weakest_en   = pillar_label_en[weakest_key]
strongest_ne = pillar_label_ne[strongest_key]
weakest_ne   = pillar_label_ne[weakest_key]

# ── 4. Generate deterministic bilingual narrative ─────────────────────────────
# English paragraph (~50 words)
narrative_en = (
    f"{facts['palika_name_en']} municipality recorded an LGPS of {facts['lgps']:.2f}, "
    f"placing it at the {facts['peer_rank_pct']:.1f}th percentile among its Karnali peers. "
    f"Its strongest performance area is {strongest_en} "
    f"(score: {facts['pillars'][strongest_key]:.2f}), "
    f"while {weakest_en} remains the area requiring most attention "
    f"(score: {facts['pillars'][weakest_key]:.2f}). "
    f"Overall, the municipality demonstrates notable fiscal and governance strength "
    f"relative to the provincial average."
)

# Nepali paragraph (Devanagari, ~50 words)
narrative_ne = (
    f"{facts['palika_name_ne']} नगरपालिकाले {facts['lgps']:.2f} को LGPS प्राप्त गरेको छ, "
    f"जसले यसलाई कर्णाली प्रदेशका समकक्षहरूमध्ये {facts['peer_rank_pct']:.1f}औं प्रतिशतमा राख्छ। "
    f"यसको सबैभन्दा बलियो क्षेत्र {strongest_ne} हो "
    f"(अंक: {facts['pillars'][strongest_key]:.2f}), "
    f"जबकि {weakest_ne} अझै सुधार आवश्यक क्षेत्र हो "
    f"(अंक: {facts['pillars'][weakest_key]:.2f})। "
    f"समग्रमा, यो नगरपालिकाले प्रदेशको औसतको तुलनामा उल्लेखनीय वित्तीय र शासन क्षमता प्रदर्शन गरेको छ।"
)

# Combined bilingual output string
narrative_combined = narrative_en + "\n\n" + narrative_ne

# ── 5. Print combined output ──────────────────────────────────────────────────
print("=" * 70)
print(f"DEMO PALIKA  : {facts['palika_name_en']} ({facts['palika_name_ne']})")
print(f"Canonical ID : {facts['palika_canonical_id']}")
print(f"LGPS         : {facts['lgps']:.2f}")
print(f"Peer Rank    : {facts['peer_rank_pct']:.1f}th percentile")
print(f"Strongest    : {strongest_en}  (score: {facts['pillars'][strongest_key]:.2f})")
print(f"Weakest      : {weakest_en}  (score: {facts['pillars'][weakest_key]:.2f})")
print("=" * 70)
print()
print("── BILINGUAL NARRATIVE ─────────────────────────────────────────────")
print()
print(narrative_combined)
print()

# ── 6. Save palika_narratives.parquet ─────────────────────────────────────────
narrative_df = pd.DataFrame([{
    "palika_canonical_id": facts["palika_canonical_id"],
    "narrative":           narrative_combined,
}])

narrative_df.to_parquet("palika_narratives.parquet", index=False)

print(f"✅ Saved palika_narratives.parquet  "
      f"({len(narrative_df)} row, columns: {narrative_df.columns.tolist()})")

# Verify round-trip
_verify = pd.read_parquet("palika_narratives.parquet")
print(f"   Verified : {len(_verify)} row(s), columns: {_verify.columns.tolist()}")
