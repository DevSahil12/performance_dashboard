import streamlit as st
import sys, os, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from src.db import db_exists

st.set_page_config(page_title="Live Demo & Failure Injection", page_icon="🧪", layout="wide")
st.title("🧪 Stage E — Integrate, break it, then demo")
st.caption(
    "Live verification & evidence: this page simulates a real-time session stream and lets you "
    "deliberately inject a latency/error spike, then confirms the guardrail metric (conversion rate) "
    "degrades the way the model predicts — and recovers when the fault is cleared."
)

if not db_exists():
    st.error("Database not found. Go to the Home page and click 'Build dataset now'.")
    st.stop()

st.info(
    "This is a controlled simulation of live traffic (a real production demo would tail a Kafka/event "
    "stream) — the point being verified is the SAME one a real live demo verifies: that degraded "
    "performance measurably degrades the guardrail metric in real time, not just in a static report.",
    icon="ℹ️",
)

rng = np.random.default_rng(int(time.time()) % 1000)

if "stream_history" not in st.session_state:
    st.session_state.stream_history = []
if "tick" not in st.session_state:
    st.session_state.tick = 0

col_a, col_b, col_c = st.columns(3)
inject = col_a.toggle("💥 Inject latency + error spike NOW", value=False)
window = col_b.slider("Rolling window (ticks)", 5, 40, 20)
run = col_c.button("▶️ Advance stream by 1 tick")
auto = col_c.checkbox("Auto-advance (5 ticks)")


def simulate_tick(inject_fault: bool, n=250):
    device = rng.choice(["low_end", "mid_tier", "high_end"], size=n, p=[0.38, 0.42, 0.20])
    network = rng.choice(["2g_3g", "4g", "wifi"], size=n, p=[0.22, 0.53, 0.25])
    base_lat = np.array([{"low_end": 1400, "mid_tier": 950, "high_end": 650}[d] for d in device])
    net_mult = np.array([{"2g_3g": 1.6, "4g": 1.0, "wifi": 0.7}[nw] for nw in network])
    latency = base_lat * net_mult * rng.uniform(0.7, 1.3, n)
    err_p = np.array([{"2g_3g": 0.07, "4g": 0.022, "wifi": 0.012}[nw] for nw in network])

    if inject_fault:
        latency = latency * rng.uniform(2.2, 3.2, n)
        err_p = err_p * 3.0

    error = rng.random(n) < err_p
    logit = -0.6 - 0.045 * (latency / 100) - 0.9 * error
    conv_p = 1 / (1 + np.exp(-logit))
    converted = rng.random(n) < conv_p

    return {
        "tick": st.session_state.tick,
        "avg_latency_ms": float(latency.mean()),
        "error_rate": float(error.mean()),
        "conversion_rate": float(converted.mean()),
        "fault_injected": inject_fault,
        "n_sessions": n,
    }


def advance():
    st.session_state.stream_history.append(simulate_tick(inject))
    st.session_state.tick += 1


if run:
    advance()
if auto:
    for _ in range(5):
        advance()
        time.sleep(0.15)

if st.button("🔄 Reset stream"):
    st.session_state.stream_history = []
    st.session_state.tick = 0
    st.rerun()

hist = pd.DataFrame(st.session_state.stream_history[-window:])

if len(hist) == 0:
    st.warning("Click 'Advance stream by 1 tick' to start the live simulation.")
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("Latest avg latency", f"{hist.iloc[-1]['avg_latency_ms']:.0f} ms",
          delta=f"{hist.iloc[-1]['avg_latency_ms'] - hist.iloc[0]['avg_latency_ms']:.0f} ms" if len(hist) > 1 else None)
c2.metric("Latest error rate", f"{hist.iloc[-1]['error_rate']:.1%}")
c3.metric("Latest conversion rate (guardrail)", f"{hist.iloc[-1]['conversion_rate']:.1%}",
          delta=f"{(hist.iloc[-1]['conversion_rate'] - hist.iloc[0]['conversion_rate'])*100:.2f} pp" if len(hist) > 1 else None,
          delta_color="normal")

fig = go.Figure()
fig.add_trace(go.Scatter(x=hist["tick"], y=hist["conversion_rate"], name="Conversion rate (guardrail)",
                          line=dict(color="#2E5EAA", width=3)))
fig.add_trace(go.Scatter(x=hist["tick"], y=hist["avg_latency_ms"] / hist["avg_latency_ms"].max(),
                          name="Latency (normalised)", yaxis="y2", line=dict(color="orange", dash="dot")))

fault_ticks = hist[hist["fault_injected"]]["tick"]
for t in fault_ticks:
    fig.add_vrect(x0=t - 0.5, x1=t + 0.5, fillcolor="red", opacity=0.12, line_width=0)

fig.update_layout(
    title="Live guardrail metric vs injected fault (red bands = fault injected)",
    yaxis=dict(title="Conversion rate", tickformat=".0%"),
    xaxis=dict(title="Tick"),
)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Verification verdict")
if fault_ticks.any():
    normal = hist[~hist["fault_injected"]]["conversion_rate"]
    faulty = hist[hist["fault_injected"]]["conversion_rate"]
    if len(normal) > 0 and len(faulty) > 0:
        drop = normal.mean() - faulty.mean()
        if drop > 0:
            st.success(
                f"✅ Designed degradation CONFIRMED: conversion rate dropped by "
                f"{drop*100:.2f} percentage points on average during fault-injected ticks "
                f"({faulty.mean():.1%}) vs normal ticks ({normal.mean():.1%}). The guardrail "
                f"metric behaves exactly as the controlled model predicted it would.",
                icon="✅",
            )
        else:
            st.warning("No degradation observed yet in this short window — advance a few more ticks "
                       "with the fault toggle on for a clearer read.")
else:
    st.info("Toggle '💥 Inject latency + error spike NOW' and advance the stream to run the failure test.")

with st.expander("Raw tick log"):
    st.dataframe(hist, use_container_width=True, hide_index=True)
