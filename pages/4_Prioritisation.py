import streamlit as st
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import numpy as np
import plotly.express as px
from src.db import query, db_exists
from src.stats_utils import controlled_logit, predicted_conversion_at, wilson_ci
from src.metric_dictionary import METRIC_DICTIONARY

st.set_page_config(page_title="Prioritisation", page_icon="🎯", layout="wide")
st.title("🎯 Build 3: A prioritised list of where speed is worth engineering effort")

if not db_exists():
    st.error("Database not found. Go to the Home page and click 'Build dataset now'.")
    st.stop()

with st.expander("📖 Metric definition used on this page"):
    m = METRIC_DICTIONARY["rice_priority_score"]
    st.markdown(f"**`rice_priority_score`** — {m['definition']}")

sessions = query("SELECT * FROM sessions")
model, d = controlled_logit(sessions)

st.subheader("Engineering-effort inputs (analyst estimate — editable, and defended)")
st.caption(
    "Effort points are the one input this dashboard cannot derive from event data — they come from "
    "engineering estimation. Defaults below are seeded from typical fix complexity per funnel step; "
    "adjust and the whole prioritised list recomputes live."
)

default_effort = {"search": 2, "listing_detail": 3, "shortlist_add": 2, "checkout": 4}
effort_cols = st.columns(4)
effort = {}
for c, page in zip(effort_cols, default_effort.keys()):
    effort[page] = c.slider(f"{page} effort (1=trivial, 5=major)", 1, 5, default_effort[page])

BENCHMARK_LATENCY_MS = sessions.loc[
    (sessions["device_tier"] == "high_end") & (sessions["network_tier"] == "wifi"), "api_latency_ms"
].quantile(0.5)

rows = []
for (page, device, network), grp in sessions.groupby(["page_type", "device_tier", "network_tier"]):
    grp_valid = grp.dropna(subset=["api_latency_ms"])
    n = len(grp_valid)
    if n < 30:
        continue
    current_lat = grp_valid["api_latency_ms"].mean()
    p_current = predicted_conversion_at(model, current_lat / 100, 0, device, network)
    p_benchmark = predicted_conversion_at(model, BENCHMARK_LATENCY_MS / 100, 0, device, network)
    uplift = max(0, p_benchmark - p_current)

    daily_sessions = n / 30
    aov_map = {"search": 0, "listing_detail": 0, "shortlist_add": 149, "checkout": 899}
    revenue_at_risk_annual = uplift * daily_sessions * aov_map[page] * 365

    lo, hi = wilson_ci(int(grp_valid["converted"].sum()), n)
    rel_ci_width = (hi - lo) / max(0.001, (grp_valid["converted"].mean()))
    confidence = float(np.clip(1 / (1 + rel_ci_width), 0.3, 1.0))

    rows.append({
        "page_type": page, "device_tier": device, "network_tier": network,
        "sessions_per_day": round(daily_sessions, 1),
        "current_avg_latency_ms": round(current_lat, 0),
        "gap_to_benchmark_ms": round(max(0, current_lat - BENCHMARK_LATENCY_MS), 0),
        "revenue_at_risk_annual_inr": round(revenue_at_risk_annual, 0),
        "confidence": round(confidence, 2),
        "effort_points": effort[page],
        "sample_size": n,
    })

df = pd.DataFrame(rows)
# Impact normalised 1-3 scale from revenue_at_risk within this run
if df["revenue_at_risk_annual_inr"].max() > 0:
    df["impact_1_3"] = 1 + 2 * (df["revenue_at_risk_annual_inr"] / df["revenue_at_risk_annual_inr"].max())
else:
    df["impact_1_3"] = 1
df["reach_norm"] = df["sessions_per_day"] / df["sessions_per_day"].max()
df["rice_score"] = (df["reach_norm"] * df["impact_1_3"] * df["confidence"]) / df["effort_points"]
df = df.sort_values("rice_score", ascending=False).reset_index(drop=True)
df.insert(0, "priority_rank", df.index + 1)

st.divider()
st.subheader("Prioritised fix list (highest RICE score first)")
st.dataframe(
    df[["priority_rank", "page_type", "device_tier", "network_tier", "sessions_per_day",
        "current_avg_latency_ms", "gap_to_benchmark_ms", "revenue_at_risk_annual_inr",
        "confidence", "effort_points", "rice_score", "sample_size"]].style.format({
        "revenue_at_risk_annual_inr": "₹{:,.0f}", "current_avg_latency_ms": "{:.0f} ms",
        "gap_to_benchmark_ms": "{:.0f} ms", "rice_score": "{:.3f}", "confidence": "{:.2f}",
    }),
    use_container_width=True, hide_index=True,
)

top5 = df.head(5)
fig = px.bar(
    top5, x="rice_score", y=top5.apply(lambda r: f"{r.page_type} / {r.device_tier} / {r.network_tier}", axis=1),
    orientation="h", title="Top 5 fixes by RICE score",
    labels={"y": "Segment"},
)
fig.update_yaxes(autorange="reversed")
st.plotly_chart(fig, use_container_width=True)

st.success(
    f"**Top priority:** {top5.iloc[0]['page_type']} on {top5.iloc[0]['device_tier']} / "
    f"{top5.iloc[0]['network_tier']} — {top5.iloc[0]['gap_to_benchmark_ms']:.0f}ms above the "
    f"high-end-wifi benchmark, ₹{top5.iloc[0]['revenue_at_risk_annual_inr']:,.0f}/yr at stake, "
    f"effort={top5.iloc[0]['effort_points']}.",
    icon="🏆",
)

with st.expander("Why RICE, and what was rejected (Stage A requirement: write down why)"):
    st.markdown(
        """
**Chosen: RICE (Reach × Impact × Confidence ÷ Effort)**, computed per `page_type × device_tier × network_tier`
segment rather than per page alone.

**Rejected alternative — raw revenue-at-risk ranking only:** simpler, but it would always send
Engineering to `checkout` (highest AOV) even where the absolute latency gap is small and effort is high,
ignoring cheap, high-reach wins on `search`/`listing_detail`. RICE's effort-adjustment and reach-normalisation
avoid that bias.

**Rejected alternative — segment by device tier only (not page × device × network):** coarser, but hides
that the same device tier behaves very differently on `2g_3g` vs `wifi` — the brief specifically asks to
distinguish overall vs segmented impact, so the finer grain was kept despite smaller per-cell sample sizes
(mitigated by the `confidence` term, which shrinks toward less certain cells, and a minimum-n=30 filter).
        """
    )

with st.expander("Show underlying SQL / query logic"):
    st.code(
        "SELECT page_type, device_tier, network_tier, COUNT(*) AS n, AVG(api_latency_ms) AS avg_latency,\n"
        "       SUM(converted) AS conversions\n"
        "FROM sessions GROUP BY page_type, device_tier, network_tier HAVING COUNT(*) >= 30;\n"
        "-- revenue_at_risk and rice_score are then modelled from the controlled logistic regression\n"
        "-- (see Latency -> Conversion page), not queried directly.",
        language="sql",
    )
