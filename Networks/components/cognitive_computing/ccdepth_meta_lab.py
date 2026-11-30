"""Panel of the depth stage CC11-M7-D1 (view `voc`): the value of running a diagnostic computation before deciding, under a cost and a budget."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccdepth_meta as M

OUTCOMES = ("not run yet", "positive", "negative")


def _curve(test: str, prior: float) -> go.Figure:
    pts = M.voc_curve(test)
    lo, hi = M.usable_interval(test)
    cost = M.TESTS[test]["cost"]
    fig = go.Figure()
    fig.add_vrect(x0=lo, x1=hi, fillcolor="#bbbbbb", opacity=0.25, line_width=0, annotation_text="a result could change the action", annotation_position="top left")
    fig.add_trace(go.Scatter(x=[p for p, _ in pts], y=[v for _, v in pts], mode="lines", name="value of computation", line=dict(color="#1f77b4", width=3)))
    fig.add_hline(y=cost, line=dict(color="#d62728", dash="dash"), annotation_text=f"cost {cost:g}", annotation_position="bottom right")
    fig.add_vline(x=M.threshold(), line=dict(color="#555555", dash="dot"), annotation_text="act-now threshold", annotation_position="top right")
    now = M.voc(prior, test)["voc"]
    fig.add_trace(go.Scatter(x=[prior], y=[now], mode="markers", name="your belief", marker=dict(size=14, color="#2ca02c", symbol="diamond", line=dict(color="#222222", width=1))))
    fig.update_layout(title=f"Value of one {M.TESTS[test]['label'].lower()} against its cost, by current belief in a fault", xaxis_title="current probability of a fault", yaxis_title="value points",
                      height=320, margin=dict(l=10, r=10, t=50, b=40), legend=dict(orientation="h", y=-0.3))
    return fig


def panel(ctx) -> None:
    st.markdown("##### The decision")
    st.table(pd.DataFrame([{"action": "send the crew", "if there is a fault": f"{M.PAYOFF['send'][0]:+g}", "if there is no fault": f"{M.PAYOFF['send'][1]:+g}"},
                           {"action": "wait", "if there is a fault": f"{M.PAYOFF['wait'][0]:+g}", "if there is no fault": f"{M.PAYOFF['wait'][1]:+g}"}]))
    c1, c2, c3 = st.columns(3)
    with c1:
        prior = ctx.slider("prior", "Current probability of a fault", 0.01, 0.99, 0.10, 0.01)
    with c2:
        test = ctx.radio("test", "Diagnostic test to consider", list(M.TESTS), horizontal=False,
                         format_func=lambda k: f"{M.TESTS[k]['label']} (finds {M.TESTS[k]['sens']:.0%} of faults, false alarm {M.TESTS[k]['fpr']:.0%}, costs {M.TESTS[k]['cost']:g} points)")
    with c3:
        budget = ctx.slider("budget", "Compute budget (value points)", 0.0, 12.0, M.BUDGET, 1.0)
    v = M.voc(prior, test)
    st.markdown(f"Acting now: expected value of sending = {M.eu(prior, 'send'):.3f}, of waiting = {M.eu(prior, 'wait'):.3f}; the best action is **{v['action_now']}** worth **{v['value_now']:.3f}**. "
                f"The two actions are equally good at a probability of {M.threshold():.4f}.")
    st.markdown("##### Acting after the test")
    st.table(pd.DataFrame([{"test result": "positive", "probability": f"{v['p_positive']:.4f}", "belief after": f"{v['posterior_positive']:.4f}", "best action": v["action_positive"], "value of that action": f"{v['value_positive']:.3f}"},
                           {"test result": "negative", "probability": f"{1 - v['p_positive']:.4f}", "belief after": f"{v['posterior_negative']:.4f}", "best action": v["action_negative"], "value of that action": f"{v['value_negative']:.3f}"}]))
    st.markdown(f"Expected value after the test = {v['p_positive']:.4f} × {v['value_positive']:.3f} + {1 - v['p_positive']:.4f} × {v['value_negative']:.3f} = **{v['value_after']:.3f}**.  "
                f"Value of computation = {v['value_after']:.3f} − ({v['value_now']:.3f}) = **{v['voc']:.3f}**.  Cost = {v['cost']:g}.  Net = **{v['net']:+.3f}**.")
    if not v["can_change_decision"]:
        st.info("Neither result would change the best action, so this test has no value however cheap it is.")
    elif v["cost"] > budget + 1e-9:
        st.warning("The test costs more than the whole budget: it cannot be run.")
    elif v["net"] > 1e-9:
        st.success("Worth running: its value of computation exceeds its cost and the budget covers it.")
    else:
        st.warning("Not worth running: a result could change the action, but not by enough to repay the cost.")
    ctx.chart(_curve(test, prior), "curve")
    st.markdown("##### Several tests in a row (the same kind of test, applying the rule at every step)")
    cols = st.columns(3)
    outs: list[bool | None] = []
    for i, col in enumerate(cols):
        with col:
            choice = ctx.radio(f"out{i + 1}", f"Result of test {i + 1}", list(OUTCOMES), horizontal=False)
            outs.append(None if choice == OUTCOMES[0] else choice == "positive")
    rows = M.sequence(prior, test, outs, budget)
    st.table(pd.DataFrame([{"step": r["step"], "belief in a fault": f"{r['belief']:.4f}", "value of computation": f"{r['voc']:.3f}", "cost": f"{r['cost']:g}", "net": f"{r['net']:+.3f}",
                            "budget left": f"{r['budget_left']:g}", "rule says": r["rule"]} for r in rows]))
    st.caption("A one-step ('myopic') rule on a two-action, two-outcome teaching problem in one currency of value points. A plan that looks several tests ahead can choose differently; nothing here is an optimal metareasoning algorithm.")
