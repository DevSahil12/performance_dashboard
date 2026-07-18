import streamlit as st
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import numpy as np
import plotly.express as px
from src.db import query, db_exists
from src.stats_utils import controlled_logit, predicted_conversion_at, bootstrap_ci_mean
from src.metric_dictionary import METRIC_DICTIONARY

st.set_page_config(page_title="Revenue Impact", page_icon="💰", layout="wide")
st.title("💰 Build 2: Quantified revenue impact of performance problems")

if not db_exists():
    st.error("Database not found. Go to the Home page and click 'Build dataset now'.")
    st.stop()

with st.expander("📖 Metric definitions used on this page"):
    for key in ["revenue_per_session", "revenue_at_risk"]:
        m = METRIC_DICTIONARY[key]
        st.markdown(f"**`{key}`** — {m['definition']}  \n*Decision it changes:* {m['decision_it_changes']}")

sessions = query("SELECT * FROM sessions")
model, d = controlled_logit(sessions)

st.subheader("1. What is a 500ms improvement worth in rupees?")
st.caption("Direct answer to the brainstorming question in the brief, computed — not asserted.")

target_ms = st.slider("Hypothetical latency reduction to evaluate (ms)", 100, 1500, 500, step=50)

# revenue per conversion, from actually-converted sessions only
converting = sessions[sessions["converted"] == 1]
rev_per_conv = converting["revenue"].replace(0, np.nan).dropna()
avg_rev_per_conversion = rev_per_conv.mean()
rev_ci_lo, rev_ci_hi = bootstrap_ci_mean(rev_per_conv.values)

results = []
for (device, network), grp in sessions.groupby(["device_tier", "network_tier"]):
    grp_valid = grp.dropna(subset=["api_latency_ms"])
    if len(grp_valid) == 0:
        continue
    current_lat = grp_valid["api_latency_ms"].mean()
    reduced_lat = max(50, current_lat - target_ms)
    p_current = predicted_conversion_at(model, current_lat / 100, 0, device, network)
    p_reduced = predicted_conversion_at(model, reduced_lat / 100, 0, device, network)
    uplift_p = p_reduced - p_current
    daily_sessions = len(grp_valid) / 30
    daily_revenue_gain = uplift_p * daily_sessions * avg_rev_per_conversion
    results.append({
        "device_tier": device, "network_tier": network,
        "sessions_per_day": round(daily_sessions, 1),
        "current_avg_latency_ms": round(current_lat, 0),
        "conversion_uplift_pp": round(uplift_p * 100, 3),
        "est_daily_revenue_gain_inr": round(daily_revenue_gain, 0),
        "est_annual_revenue_gain_inr": round(daily_revenue_gain * 365, 0),
    })

impact_df = pd.DataFrame(results).sort_values("est_annual_revenue_gain_inr", ascending=False)

total_annual = impact_df["est_annual_revenue_gain_inr"].sum()
c1, c2, c3 = st.columns(3)
c1.metric(f"If latency dropped {target_ms}ms everywhere", f"₹{total_annual:,.0f} / yr")
c2.metric("Avg revenue per conversion", f"₹{avg_rev_per_conversion:,.0f}",
          help=f"Bootstrap 95% CI: ₹{rev_ci_lo:,.0f} – ₹{rev_ci_hi:,.0f}")
c3.metric("Segments modelled", len(impact_df))

st.dataframe(
    impact_df.style.format({
        "est_daily_revenue_gain_inr": "₹{:,.0f}", "est_annual_revenue_gain_inr": "₹{:,.0f}",
        "current_avg_latency_ms": "{:.0f} ms", "conversion_uplift_pp": "{:+.3f} pp",
    }),
    use_container_width=True, hide_index=True,
)

fig = px.bar(
    impact_df, x="device_tier", y="est_annual_revenue_gain_inr", color="network_tier", barmode="group",
    title=f"Estimated annual revenue gain from a {target_ms}ms latency reduction, by segment",
    labels={"est_annual_revenue_gain_inr": "Est. annual revenue gain (₹)"},
)
st.plotly_chart(fig, use_container_width=True)

st.warning(
    "**Uncertainty statement:** this is a *modelled* estimate holding segment mix and error rate constant, "
    "using the controlled logistic regression from the Latency → Conversion page. It assumes the "
    "latency→conversion relationship is locally linear in log-odds over the evaluated range and that "
    "reducing latency doesn't change WHO shows up (composition effects are out of scope). Treat this as "
    "a defensible order-of-magnitude business case, not an accounting-grade number — say so to the "
    "board, don't round the caveat away.",
    icon="⚠️",
)

st.divider()
st.subheader("2. Revenue already lost historically to the day-18/19 performance incident")
st.caption("A concrete, backward-looking rupee number to anchor the forward-looking estimate above.")

sessions["date"] = pd.to_datetime(sessions["ts"]).dt.date
daily_rev = sessions.groupby("date").agg(
    revenue=("revenue", "sum"), sessions=("session_id", "count"), conversions=("converted", "sum")
).reset_index()
daily_rev["conversion_rate"] = daily_rev["conversions"] / daily_rev["sessions"]

baseline = daily_rev[~daily_rev["date"].astype(str).str[8:10].isin(["18", "19"])]["revenue"].mean()
incident = daily_rev[daily_rev["date"].astype(str).str[8:10].isin(["18", "19"])]["revenue"].mean()
lost = (baseline - incident) * 2  # 2 incident days

fig2 = px.line(daily_rev, x="date", y="revenue", title="Daily revenue, 30-day window")
fig2.add_vrect(x0="2026-07-06", x1="2026-07-08", fillcolor="red", opacity=0.15,
               annotation_text="latency incident", annotation_position="top left")
st.plotly_chart(fig2, use_container_width=True)

st.metric("Estimated revenue lost to the 2-day incident", f"₹{max(0, lost):,.0f}",
          help="(avg non-incident daily revenue − avg incident-day revenue) × 2 days")

with st.expander("Show underlying SQL / query logic"):
    st.code(
        "SELECT date(ts) AS date, SUM(revenue) AS revenue, COUNT(*) AS sessions, "
        "SUM(converted) AS conversions FROM sessions GROUP BY date(ts);",
        language="sql",
    )
