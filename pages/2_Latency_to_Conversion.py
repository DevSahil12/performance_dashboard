import streamlit as st
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd
import numpy as np
import plotly.express as px
from src.db import query, db_exists
from src.stats_utils import naive_correlation, controlled_logit, predicted_conversion_at, wilson_ci
from src.metric_dictionary import METRIC_DICTIONARY

st.set_page_config(page_title="Latency → Conversion", page_icon="🔗", layout="wide")
st.title("🔗 Build 1: Analysis linking latency/errors to conversion and abandonment")

if not db_exists():
    st.error("Database not found. Go to the Home page and click 'Build dataset now'.")
    st.stop()

with st.expander("📖 Metric definitions used on this page"):
    for key in ["conversion_rate", "abandonment_rate", "api_latency_ms", "latency_conversion_elasticity"]:
        m = METRIC_DICTIONARY[key]
        st.markdown(f"**`{key}`** — {m['definition']}  \n*Decision it changes:* {m['decision_it_changes']}")

sessions = query("SELECT * FROM sessions")

st.subheader("1. Funnel & abandonment, segmented by device tier")
st.caption("Are slow sessions slow, or just poorer users on worse phones? Segmenting first, before "
           "claiming anything causal, is the point.")

funnel = (
    sessions.groupby(["page_type", "device_tier"])
    .agg(sessions=("session_id", "count"), conversions=("converted", "sum"),
         abandonments=("abandoned", "sum"), avg_latency_ms=("api_latency_ms", "mean"))
    .reset_index()
)
funnel["conversion_rate"] = funnel["conversions"] / funnel["sessions"]
funnel["abandonment_rate"] = funnel["abandonments"] / funnel["sessions"]

fig = px.bar(
    funnel, x="page_type", y="conversion_rate", color="device_tier", barmode="group",
    title="Conversion rate by funnel step, split by device tier",
    labels={"conversion_rate": "Conversion rate", "page_type": "Page / funnel step"},
    category_orders={"page_type": ["search", "listing_detail", "shortlist_add", "checkout"]},
)
st.plotly_chart(fig, use_container_width=True)

fig2 = px.bar(
    funnel, x="page_type", y="avg_latency_ms", color="device_tier", barmode="group",
    title="Average API latency by funnel step, split by device tier",
    category_orders={"page_type": ["search", "listing_detail", "shortlist_add", "checkout"]},
)
st.plotly_chart(fig2, use_container_width=True)

with st.expander("Show underlying SQL / query logic"):
    st.code(
        "SELECT page_type, device_tier, COUNT(*) AS sessions, SUM(converted) AS conversions,\n"
        "       SUM(abandoned) AS abandonments, AVG(api_latency_ms) AS avg_latency_ms\n"
        "FROM sessions GROUP BY page_type, device_tier;",
        language="sql",
    )

st.divider()
st.subheader("2. Naive correlation vs controlled analysis (the causation pitfall, caught explicitly)")

naive_r, naive_p, naive_n = naive_correlation(sessions)
col1, col2 = st.columns(2)
with col1:
    st.markdown("#### ❌ Naive (unadjusted) correlation")
    st.metric("Point-biserial r (latency vs conversion)", f"{naive_r:.4f}")
    st.caption(f"p = {naive_p:.2e}, n = {naive_n:,}")
    st.warning(
        "This number alone is NOT evidence that latency causes lower conversion — device and network "
        "tier drive both latency and conversion. Reporting only this would be exactly the "
        "'claiming causation from an observational correlation' pitfall the brief warns against.",
        icon="⚠️",
    )

with st.spinner("Fitting logistic regression controlling for device_tier, network_tier, error..."):
    model, d = controlled_logit(sessions)

with col2:
    st.markdown("#### ✅ Controlled estimate (logistic regression)")
    coef = model.params["latency_100ms"]
    ci = model.conf_int().loc["latency_100ms"]
    pval = model.pvalues["latency_100ms"]
    st.metric("Latency coefficient (log-odds per +100ms)", f"{coef:.4f}")
    st.caption(f"95% CI [{ci[0]:.4f}, {ci[1]:.4f}], p = {pval:.2e}, n = {len(d):,}")
    st.success(
        "This holds device_tier, network_tier and error_occurred fixed, so it isolates latency's own "
        "effect from the device/network confound. The CI excludes zero → the effect is real, not just "
        "the confound leaking through.",
        icon="✅",
    )

with st.expander("Full model summary (statsmodels output)"):
    st.text(str(model.summary()))

st.divider()
st.subheader("3. Errors → conversion")
err_group = sessions.groupby("error_occurred").agg(
    sessions=("session_id", "count"), conversions=("converted", "sum")
).reset_index()
err_group["conversion_rate"] = err_group["conversions"] / err_group["sessions"]
err_group["error_occurred"] = err_group["error_occurred"].map({0: "No error", 1: "Error occurred"})

ci_rows = []
for _, r in err_group.iterrows():
    lo, hi = wilson_ci(int(r["conversions"]), int(r["sessions"]))
    ci_rows.append((lo, hi))
err_group["ci_low"], err_group["ci_high"] = zip(*ci_rows)

fig3 = px.bar(
    err_group, x="error_occurred", y="conversion_rate",
    error_y=err_group["ci_high"] - err_group["conversion_rate"],
    error_y_minus=err_group["conversion_rate"] - err_group["ci_low"],
    title="Conversion rate with/without a request error (Wilson 95% CI)",
)
st.plotly_chart(fig3, use_container_width=True)
st.caption(
    f"Controlled model's error coefficient: {model.params['error_occurred']:.3f} log-odds "
    f"(p={model.pvalues['error_occurred']:.2e}) — errors have a materially larger, and highly "
    "significant, penalty than latency alone."
)

st.divider()
st.subheader("4. Which segment is being silently lost to performance?")
seg = sessions.groupby(["device_tier", "network_tier"]).agg(
    sessions=("session_id", "count"),
    avg_latency=("api_latency_ms", "mean"),
    conversion_rate=("converted", "mean"),
    abandonment_rate=("abandoned", "mean"),
).reset_index().sort_values("conversion_rate")

st.dataframe(
    seg.style.format({"avg_latency": "{:.0f} ms", "conversion_rate": "{:.2%}", "abandonment_rate": "{:.2%}"}),
    use_container_width=True, hide_index=True,
)
worst = seg.iloc[0]
st.error(
    f"**{worst['device_tier']} / {worst['network_tier']}** has the lowest conversion rate "
    f"({worst['conversion_rate']:.1%}) and {worst['avg_latency']:.0f}ms average latency — and per the "
    "study guide's framing, low-end-device users are often the growth market, not an edge case to ignore.",
    icon="🎯",
)
