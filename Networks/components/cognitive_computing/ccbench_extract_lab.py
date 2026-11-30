"""Lab bench component `ccbench_extract_lab` (view `extract`): extract a rule list from the teaching teacher under a rule budget and a threshold resolution, then measure fidelity to the teacher, accuracy on
the true rule and rule count on held-out points, with a worked trace for one case. A thin dispatcher over the shared stage page."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from components.cognitive_computing import ccbench_extract as X
from components.cognitive_computing.ccbench_common import make_lab

RES_LABELS = {"0.5": 0.5, "0.25": 0.25, "0.1": 0.1}
CASES = [f"({v:g}, {t:g})" for v, t in X.HELD_OUT]
DEFAULT_CASE = "(0.4, 0.9)"
SCALE = [[0.0, "#f2e6c9"], [0.5, "#f2e6c9"], [0.5, "#7a1f2b"], [1.0, "#7a1f2b"]]


def _regions(ex: dict) -> go.Figure:
    n = 40
    vs = [(i + 0.5) / n for i in range(n)]
    teacher = [[1 if X.teacher_score(v, t) >= 0 else 0 for v in vs] for t in vs]
    rules = [[X.predict(ex["tree"], (v, t)) for v in vs] for t in vs]
    truth = [[X.true_label((v, t)) for v in vs] for t in vs]
    ev = X.evaluate(ex)
    fig = make_subplots(rows=1, cols=3, subplot_titles=("Teacher", "Extracted rules", "True rule"), horizontal_spacing=0.06)
    for col, z in enumerate((teacher, rules, truth), start=1):
        fig.add_trace(go.Heatmap(x=vs, y=vs, z=z, zmin=0, zmax=1, colorscale=SCALE, showscale=False, hoverinfo="skip"), row=1, col=col)
        fig.update_xaxes(title_text="vibration v", range=[0, 1], row=1, col=col)
        fig.update_yaxes(title_text="temperature t" if col == 1 else None, range=[0, 1], row=1, col=col)
    dx = [p[0] for p, _a, _b in ev["disagreements"]]
    dy = [p[1] for p, _a, _b in ev["disagreements"]]
    fig.add_trace(go.Scatter(x=dx, y=dy, mode="markers", name="rules disagree with the teacher", marker=dict(symbol="x", size=9, color="#1f77b4", line=dict(width=2))), row=1, col=2)
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name="alarm (dark)", marker=dict(symbol="square", size=11, color="#7a1f2b")))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name="no alarm (light)", marker=dict(symbol="square", size=11, color="#f2e6c9", line=dict(width=1, color="#555555"))))
    fig.update_layout(title="Alarm regions over the unit square; crosses mark held-out cases where the rules differ from the teacher", height=360, margin=dict(l=10, r=10, t=80, b=40), legend=dict(orientation="h", y=-0.3))
    return fig


def _curve_chart(rows: list[dict], budget: int, res: float) -> go.Figure:
    x = [r["budget"] for r in rows]
    fig = go.Figure()
    fig.add_scatter(x=x, y=[r["fidelity"] for r in rows], mode="lines+markers", name="fidelity (rules vs teacher)", line=dict(color="#1f77b4"), marker=dict(symbol="circle", size=9))
    fig.add_scatter(x=x, y=[r["rule_accuracy"] for r in rows], mode="lines+markers", name="rule accuracy (rules vs true rule)", line=dict(color="#d62728", dash="dash"), marker=dict(symbol="diamond", size=9))
    fig.add_scatter(x=x, y=[r["teacher_accuracy"] for r in rows], mode="lines", name="teacher accuracy (teacher vs true rule)", line=dict(color="#555555", dash="dot", width=2))
    cur = next(r for r in rows if r["budget"] == budget)
    fig.add_scatter(x=[budget], y=[cur["fidelity"]], mode="markers", name="current budget", marker=dict(symbol="star", size=17, color="#2ca02c"))
    fig.update_layout(title=f"Held-out agreement against the rule budget (resolution {res:g})", xaxis_title="rule budget (most rules allowed)", yaxis_title="share of the 81 held-out cases", yaxis=dict(range=[0.4, 1.0]),
                      xaxis=dict(dtick=1), height=330, margin=dict(l=10, r=10, t=50, b=40), legend=dict(orientation="h", y=-0.35))
    return fig


def _trace(ex: dict, case: tuple[float, float]) -> None:
    st.markdown("##### Worked trace of one held-out case")
    tr = X.trace(case, ex["budget"], ex["resolution"])
    v, t = case
    a, b, c = X.TRUE_RULE
    st.markdown(
        f"1. **Case.** vibration v = {v:g}, temperature t = {t:g}.  \n"
        f"2. **Teacher.** score = {tr['teacher_score']:+.4f}; the teacher raises an alarm when the score is at least 0, so it says **{'alarm' if tr['teacher'] else 'no alarm'}**. "
        "On the extraction points this answer is the evidence the rules were built from: each rule takes the majority of the teacher's answers inside its box.  \n"
        f"3. **Rule that fires.** `{tr['rule']['text']}` (built from {tr['rule']['extraction_points']} extraction points, {tr['rule']['teacher_disagreements']} of which the teacher answered the other way). The rule says **{'alarm' if tr['rule_says'] else 'no alarm'}**.  \n"
        f"4. **Fidelity for this case.** Rule and teacher {'agree' if tr['agrees'] else 'DISAGREE'}.  \n"
        f"5. **True rule.** {a:g} x {v:g} + {b:g} x {t:g} = {a * v + b * t:.3f}, compared with {c:g}: the true answer is **{'alarm' if tr['truth'] else 'no alarm'}**; "
        f"the teacher is {'right' if tr['teacher'] == tr['truth'] else 'wrong'} and the rules are {'right' if tr['rule_says'] == tr['truth'] else 'wrong'} here.")


def v_extract(ctx) -> None:
    budget = int(ctx.select("budget", "Rule budget (the most rules the extractor may use)", X.BUDGETS, index=0))
    res = RES_LABELS[ctx.radio("resolution", "Threshold resolution (rules may split only at multiples of it)", list(RES_LABELS))]
    ex = X.extract(budget, res)
    ev = X.evaluate(ex)
    n = ev["n"]
    st.markdown("##### The extracted rules")
    st.dataframe(pd.DataFrame([{"rule": r["text"], "extraction points covered": r["extraction_points"], "teacher disagreements there": r["teacher_disagreements"]} for r in ex["rules"]]), hide_index=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Rules used (budget allows up to " + str(budget) + ")", ex["n_rules"])
    c2.metric("Teacher disagreements on the 100 extraction points", ex["extraction_errors"])
    c3.metric("Rule complexity", f"{ex['n_rules']} box" + ("" if ex["n_rules"] == 1 else "es"))
    d1, d2, d3 = st.columns(3)
    d1.metric("Fidelity on held-out cases (rules = teacher)", f"{ev['fidelity_count']} of {n}")
    d2.metric("Rule accuracy on held-out cases (rules = true rule)", f"{ev['rule_accuracy_count']} of {n}")
    d3.metric("Teacher accuracy on held-out cases (teacher = true rule)", f"{ev['teacher_accuracy_count']} of {n}")
    st.caption(f"Agreement with the teacher is established only for these {n} held-out points, not for every possible input, so the rules are an approximation and never 'the same model'. "
               "Fidelity and accuracy answer different questions: fidelity asks how well the rules copy the teacher, accuracy asks how often an answer is right.")
    ctx.chart(_regions(ex), "regions")
    if ev["disagreements"]:
        st.markdown("**Held-out cases where the rules differ from the teacher**")
        st.dataframe(pd.DataFrame([{"vibration v": p[0], "temperature t": p[1], "teacher says": "alarm" if b else "no alarm", "rules say": "alarm" if a else "no alarm", "true answer": "alarm" if X.true_label(p) else "no alarm"}
                                   for p, a, b in ev["disagreements"]]), hide_index=True)
    else:
        st.caption("No held-out case differs from the teacher at these settings; that is a statement about these 81 points only.")
    rows = X.curve(res)
    ctx.chart(_curve_chart(rows, budget, res), "curve")
    with st.expander("Numbers behind the chart, for all three resolutions", expanded=False):
        st.dataframe(pd.DataFrame([{"resolution": r_, "budget": r["budget"], "rules used": r["rules_used"], "extraction errors": r["extraction_errors"], "held-out fidelity": r["fidelity"],
                                    "held-out rule accuracy": r["rule_accuracy"]} for r_ in X.RESOLUTIONS for r in X.curve(r_)]), hide_index=True)
    case_label = ctx.select("case", "Case to trace (vibration v, temperature t)", CASES, index=CASES.index(DEFAULT_CASE))
    _trace(ex, X.HELD_OUT[CASES.index(case_label)])


VIEWS = {"extract": v_extract}
render, is_complete = make_lab(VIEWS)
