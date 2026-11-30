"""Panel of the depth stage CC9-M6-D1 (view `dsep`): pick a pair and a set of known variables, read the paths, and see the exact conditional probabilities that confirm the reading."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import ccdepth_bayes as B

COLOURS = {"x": "#1f77b4", "y": "#d62728", "z": "#2ca02c", "other": "#999999"}


def _figure(x: str, y: str, z: set[str]) -> go.Figure:
    fig = go.Figure()
    for p, c in B.EDGES:
        (x0, y0), (x1, y1) = B.POS[p], B.POS[c]
        fig.add_annotation(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=3, arrowsize=1.3, arrowwidth=2, arrowcolor="#555555", standoff=18, startstandoff=18)
    role = {v: ("x" if v == x else "y" if v == y else "z" if v in z else "other") for v in B.VARS}
    sym = {"x": "square", "y": "diamond", "z": "circle-cross", "other": "circle"}
    fig.add_trace(go.Scatter(x=[B.POS[v][0] for v in B.VARS], y=[B.POS[v][1] for v in B.VARS], mode="markers+text", text=B.VARS, textposition="middle center", textfont=dict(color="white", size=15),
                             marker=dict(size=38, color=[COLOURS[role[v]] for v in B.VARS], symbol=[sym[role[v]] for v in B.VARS], line=dict(color="#222222", width=2)),
                             hovertext=[f"{v}: {B.MEANING[v]}" for v in B.VARS], hoverinfo="text", showlegend=False))
    fig.update_layout(title="The network (arrow = which variable's table mentions which). Blue square = first variable, red diamond = second, green crossed circle = known", height=300,
                      margin=dict(l=10, r=10, t=50, b=10), xaxis=dict(visible=False, range=[-0.5, 3.5]), yaxis=dict(visible=False, range=[-0.5, 2.5]))
    return fig


def _path_text(nodes: list[str], arrows: list[str]) -> str:
    out = nodes[0]
    for a, n in zip(arrows, nodes[1:]):
        out += (" → " if a == "->" else " ← ") + n
    return out


def panel(ctx) -> None:
    c1, c2, c3 = st.columns(3)
    with c1:
        x = ctx.select("x", "First variable", list(B.VARS), index=B.VARS.index("T"), format_func=lambda v: f"{v} - {B.MEANING[v]}")
    with c2:
        y = ctx.select("y", "Second variable", list(B.VARS), index=B.VARS.index("A"), format_func=lambda v: f"{v} - {B.MEANING[v]}")
    with c3:
        z_raw = ctx.multiselect("z", "Known (conditioned-on) variables", list(B.VARS), default=[], format_func=lambda v: f"{v} - {B.MEANING[v]}")
    if x == y:
        st.warning("Choose two different variables.")
        return
    z = {v for v in z_raw if v not in (x, y)}
    if len(z) != len(z_raw):
        st.caption("A variable cannot be both in the pair and known; it was ignored in the known set.")
    ctx.chart(_figure(x, y, z), "dag")
    v = B.verdict(x, y, z)
    known = ", ".join(sorted(z)) or "nothing"
    st.markdown(f"##### Reading the arrows: {x} and {y} given {known}")
    rows = []
    for p in v["paths"]:
        rows.append({"path": _path_text(p["nodes"], p["arrows"]), "junctions": "; ".join(f"{s['node']}: {s['kind']}" for s in p["steps"]) or "direct arrow", "open or blocked": "blocked" if p["blocked"] else "open",
                     "why": " | ".join(s["why"] for s in p["steps"] if s["blocks"]) if p["blocked"] else "no junction on this path blocks it"})
    st.table(pd.DataFrame(rows))
    st.markdown("**Reading: d-separated - the arrows force independence.**" if v["d_separated"] else "**Reading: d-connected - at least one open path, so dependence is possible.**")
    st.markdown(f"##### Checking by exact numbers: P({y}=1 | {x}, known values)")
    table = pd.DataFrame([{**{k: r["z"][k] for k in sorted(z)}, f"P({y}=1 | {x}=0)": round(r["p_y_given_x0"], 4), f"P({y}=1 | {x}=1)": round(r["p_y_given_x1"], 4), "gap": round(r["gap"], 4)} for r in v["rows"]])
    st.table(table)
    if v["numerically_independent"]:
        st.success(f"Every gap is zero: {x} tells nothing about {y} once {known} is known - the number check agrees with the reading.")
    else:
        st.info(f"The gap is not zero (largest {v['max_gap']:.4f}): learning {x} changes belief about {y} given {known}. The reading and the numbers agree.")
    st.caption("Assumptions: binary variables, teaching probabilities, arrows as modelling assumptions. The agreement of reading and numbers holds for this network's numbers (checked for every pair and known set), not for every possible choice of numbers.")
