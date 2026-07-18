# Scoring Checklist (out of 100)

## Core deliverable(s) built, working & demoable — 50
- [x] Deliverable 1: Analysis linking latency/errors to conversion & abandonment → `pages/2_🔗_Latency_to_Conversion.py`
- [x] Deliverable 2: Quantified revenue impact of performance problems → `pages/3_💰_Revenue_Impact.py`
- [x] Deliverable 3: Prioritised list of where speed is worth engineering effort → `pages/4_🎯_Prioritisation.py`
- [x] All three interactive, all numbers computed live from `data/placemux.db`, not hard-coded

## Real-data quality & correctness — 20
- [x] 7 automated data-quality checks (nulls, duplicates, freshness, referential integrity,
      range sanity, anomaly detection, SRM) → `pages/1_📋_Data_Quality.py`, `src/data_quality.py`
- [x] Model-recovery reconciliation against known ground-truth parameters
- [x] Explicit data-provenance honesty note (seeded generator, not live prod) → Documentation page

## Live verification & evidence — 15
- [x] Real-time simulated stream with manual fault injection → `pages/5_🧪_Live_Demo_Failure_Injection.py`
- [x] Before/after guardrail (conversion rate) comparison computed on the spot, with verdict
- [x] Naive vs controlled correlation shown side by side with statistical evidence (CI, p-values)

## Dependency, failure & edge-case handling — 15
- [x] Null handling for a deliberately injected data gap (day 27)
- [x] Minimum sample-size filter (n≥30) before segment-level claims in Prioritisation
- [x] SRM detection on the A/B assignment table
- [x] DPDP / consent scope note (no PII, pseudonymous ids only)
- [x] Deliberate 2-day performance incident surfaced by the anomaly-detection check and quantified in ₹

## Pass bar: 70+ with a live demo
- [x] Live demo = `pages/5_🧪_Live_Demo_Failure_Injection.py`, run with `streamlit run app.py`
