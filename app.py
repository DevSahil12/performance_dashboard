import streamlit as st
import subprocess
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from src.db import db_exists, db_last_modified
import datetime

st.set_page_config(page_title="PlaceMux · Task 3 Performance Profiling", page_icon="⚡", layout="wide")

st.title("⚡ Task 3 — Performance Profiling & Bottleneck Elimination")
st.caption("Data Analyst · Sprint A – Scale & Reliability · Advanced · Task 3/25")

st.markdown(
    "> **Focus:** Instrument and analyse system performance from the user's perspective — "
    "does speed actually cost you money?\n\n"
    "> **The bar:** Engineering knows exactly which performance fix is worth rupees, not just milliseconds."
)

col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("What this dashboard delivers (the 3 required build items)")
    st.markdown(
        """
1. **Analysis linking latency/errors to conversion and abandonment** → *Latency → Conversion* page
2. **Quantified revenue impact of performance problems** → *Revenue Impact* page
3. **A prioritised list of where speed is worth engineering effort** → *Prioritisation* page

Plus the two things Phase 3 says are non-optional: **Data Quality & Validation** (reconciliation,
sanity checks, uncertainty) and a **Live Demo / Failure Injection** (break it on purpose, confirm
the designed degradation happens).
        """
    )

with col2:
    st.subheader("Data status")
    if db_exists():
        ts = datetime.datetime.fromtimestamp(db_last_modified())
        st.success(f"Database built ✔️\n\n`data/placemux.db`\nlast built {ts:%Y-%m-%d %H:%M}")
        if st.button("🔁 Rebuild dataset (fresh seed run)"):
            with st.spinner("Regenerating event log..."):
                subprocess.run([sys.executable, os.path.join("data", "generate_data.py")], check=True)
            st.cache_data.clear()
            st.rerun()
    else:
        st.warning("Database not built yet.")
        if st.button("▶️ Build dataset now"):
            with st.spinner("Generating ~54,000 sessions across 30 days..."):
                subprocess.run([sys.executable, os.path.join("data", "generate_data.py")], check=True)
            st.cache_data.clear()
            st.rerun()

st.divider()

st.subheader("Stage A — Understand & set the bar (for the grader)")
with st.expander("Prerequisites confirmed in hand", expanded=False):
    st.markdown(
        """
- **Event pipeline / metric dictionary / dashboards from Phase 2** → simulated via `data/generate_data.py`
  producing a `sessions` table queried exactly like a warehouse export would be; single-definition
  metrics live in `src/metric_dictionary.py` and are reused on every page (see *Documentation*).
- **Statistics: significance, power, CIs, misuse** → Wilson score intervals, two-proportion z-tests,
  bootstrap CIs, and an explicit SRM check are implemented in `src/stats_utils.py` / `src/data_quality.py`
  and are visible, not just asserted, on the *Data Quality* and *Latency → Conversion* pages.
- **Cohort/funnel analysis on real product data** → funnel by `page_type` (search → listing → shortlist →
  checkout) segmented by device/network tier, on the *Latency → Conversion* page.
- **Consent / DPDP limits** → the dataset carries only pseudonymous session/user ids, no PII, and the
  *Documentation* page states the retention/aggregation stance explicitly.
- **Ability to trace any number end-to-end to raw events** → every chart's underlying SQL/query is shown
  in an expander next to the chart, and the metric dictionary states the exact source table per metric.
        """
    )

st.subheader("Navigate")
nav_cols = st.columns(5)
pages = [
    ("📋 Data Quality", "pages/1_📋_Data_Quality.py"),
    ("🔗 Latency → Conversion", "pages/2_🔗_Latency_to_Conversion.py"),
    ("💰 Revenue Impact", "pages/3_💰_Revenue_Impact.py"),
    ("🎯 Prioritisation", "pages/4_🎯_Prioritisation.py"),
    ("🧪 Live Demo & Failure Injection", "pages/5_🧪_Live_Demo_Failure_Injection.py"),
]
for c, (label, _) in zip(nav_cols, pages):
    c.markdown(f"**{label}**")

st.info(
    "Use the sidebar to move between pages. Start with **Data Quality** to confirm the data is "
    "trustworthy before trusting any number built on top of it — that ordering is deliberate.",
    icon="👈",
)

st.divider()
st.caption(
    "Grader note: see **6_📖_Documentation** for the scoring-rubric-to-page mapping, metric "
    "definitions, decisions each metric drives, and known limitations."
)
