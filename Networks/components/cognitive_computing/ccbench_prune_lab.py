"""Lab bench component `ccbench_prune_lab` (view `cut`): prune the trained Arc 5 network by magnitude or by whole hidden unit, read the cost on the validation rows, hand-check the arithmetic on a
2 x 3 layer, and (only after the evidence gate is passed) see the held-out probe. A thin dispatcher: the shared stage page draws the briefing, the instrument and the evidence gate."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.cognitive_computing import cc5_model as M5
from components.cognitive_computing import cc5_scenarios as S5
from components.cognitive_computing import cc916_runtime as RT
from components.cognitive_computing import ccbench_prune as PR
from components.cognitive_computing.cclab_ui import SAVE_FLUSH_SECONDS
from components.cognitive_computing.ccbench_arc import ARC

MAGNITUDE, UNIT = "Magnitude: remove the smallest weights", "Unit: remove whole hidden units"


def _fit_chart(base: dict, q: dict) -> go.Figure:
    xs = np.linspace(-1, 1, 101)
    data, _ = PR._teacher_run()
    vx, vt = M5.split_xy(data, "val")
    fig = go.Figure()
    fig.add_scatter(x=xs, y=[S5.target(float(x)) for x in xs], mode="lines", name="target rule", line=dict(color="#555555", dash="dot", width=2))
    fig.add_scatter(x=xs, y=M5.predict(base, xs), mode="lines", name="unpruned network", line=dict(color="#1f77b4", width=2))
    fig.add_scatter(x=xs, y=M5.predict(q, xs), mode="lines", name="pruned network", line=dict(color="#d62728", width=3, dash="dash"))
    fig.add_scatter(x=vx, y=vt, mode="markers", name="validation rows", marker=dict(color="#000000", size=11, symbol="diamond"))
    fig.update_layout(title="Network output against the target (validation rows marked)", xaxis_title="input x", yaxis_title="output", height=330, margin=dict(l=10, r=10, t=50, b=40),
                      legend=dict(orientation="h", y=-0.3))
    return fig


def _curve_chart(rows: list[dict], here: int, limit: float, unit_word: str) -> go.Figure:
    fig = go.Figure()
    fig.add_scatter(x=[r["percent"] for r in rows], y=[r["val_mse"] for r in rows], mode="lines+markers", name="validation error", line=dict(color="#1f77b4"), marker=dict(size=8, symbol="circle"))
    fig.add_scatter(x=[rows[here]["percent"]], y=[rows[here]["val_mse"]], mode="markers", name="current setting", marker=dict(size=16, symbol="star", color="#d62728"))
    fig.add_hline(y=limit, line=dict(color="#555555", dash="dash"), annotation_text="acceptable limit (1.5 x unpruned)", annotation_position="top left")
    fig.update_layout(title=f"Validation error against the percentage of {unit_word} removed", xaxis_title=f"percentage of {unit_word} removed (%)", yaxis_title="validation mean squared error",
                      yaxis_type="log", height=330, margin=dict(l=10, r=10, t=50, b=40), legend=dict(orientation="h", y=-0.3))
    return fig


def _weight_table(base: dict, k: int) -> pd.DataFrame:
    order = PR.flat_order(base)
    removed = {(layer, i) for layer, i, _ in order[:k]}
    rows = []
    for rank, (layer, i, a) in enumerate(order, 1):
        rows.append({"rank (smallest first)": rank, "weight": f"{layer}{i}", "value": float(base[layer][i]), "absolute value": a, "status": "removed" if (layer, i) in removed else "kept"})
    return pd.DataFrame(rows)


def _unit_table(base: dict, m: int) -> pd.DataFrame:
    sc = PR.unit_scores(base)
    order = sorted(range(len(sc)), key=lambda j: (sc[j], j))
    gone = set(order[:m])
    return pd.DataFrame([{"rank (smallest first)": r + 1, "hidden unit": f"unit {j}", "|W| + |V|": sc[j], "status": "removed" if j in gone else "kept"} for r, j in enumerate(order)])


def _layer_panel(ctx) -> None:
    st.markdown("##### Hand-check layer: the same idea on a 2 x 3 matrix")
    k = ctx.slider("layer_k", "Layer weights removed (smallest first)", 0, 6, 0, 1)
    W, x = PR.LAYER_W, PR.LAYER_X
    Wp = PR.prune_matrix(W, k)
    y, yp = PR.layer_output(W, x), PR.layer_output(Wp, x)
    a, b = st.columns(2)
    a.markdown("Original W")
    a.dataframe(pd.DataFrame(W, columns=["c1", "c2", "c3"], index=["row 1", "row 2"]))
    b.markdown("Pruned W")
    b.dataframe(pd.DataFrame(Wp, columns=["c1", "c2", "c3"], index=["row 1", "row 2"]))
    st.dataframe(pd.DataFrame({"output": ["y1", "y2"], "unpruned": y, "pruned": yp, "change": [abs(p - o) for p, o in zip(yp, y)]}), hide_index=True)
    st.caption(f"Input x = {tuple(x)}. Each output is the sum of weight times input along its row. Removing the weakest row instead would leave row {PR.weakest_row(W) + 1} with all zeros.")


def _reveal(base: dict) -> None:
    st.markdown("##### Held-out probe (shown now that you have chosen from the validation rows)")
    rows = []
    for r in PR.curve("weights"):
        q = PR.prune_weights(base, r["removed"])
        rows.append({"percentage removed": r["percent"], "weights kept": r["retained"], "validation error": r["val_mse"], "held-out probe error": PR.probe_mse(q)})
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption("The probe uses eight inputs that are not rows of the Arc 5 bench, with targets from the same rule. If the probe error follows the validation error, the validation choice generalised; "
               "with so few rows that is evidence, not proof.")


def v_cut(ctx) -> None:
    base = PR.teacher()
    mode = ctx.radio("method", "Method", [MAGNITUDE, UNIT], horizontal=False)
    units = mode == UNIT
    if units:
        n = ctx.slider("units", "Hidden units removed", 0, len(base["W"]), 0, 1)
        q = PR.prune_units(base, n)
        rows = PR.curve("units")
        here, unit_word = n, "hidden units"
    else:
        n = ctx.slider("weights", "Weights removed (of 16)", 0, PR.N_WEIGHTS, 0, PR.STEP)
        q = PR.prune_weights(base, n)
        rows = PR.curve("weights")
        here, unit_word = n // PR.STEP, "weights"
    val0 = rows[0]["val_mse"]
    val = PR.validation_mse(q)
    c1, c2, c3 = st.columns(3)
    c1.metric("Weights kept", f"{PR.retained_weights(q)} of {PR.N_WEIGHTS}")
    c2.metric("Validation error", f"{val:.5f}")
    c3.metric("Ratio to unpruned", f"{val / val0:.2f}")
    st.markdown("Within the acceptable limit." if val <= PR.TOLERANCE_FACTOR * val0 else "**Over** the acceptable limit.")
    ctx.chart(_fit_chart(base, q), "fit")
    ctx.chart(_curve_chart(rows, here, PR.TOLERANCE_FACTOR * val0, unit_word), "curve")
    with st.expander("Numbers behind the charts", expanded=False):
        st.dataframe(pd.DataFrame([{"percentage removed": r["percent"], "removed": r["removed"], "weights kept": r["retained"], "validation error": r["val_mse"], "ratio to unpruned": r["val_mse"] / val0} for r in rows]),
                     hide_index=True)
    st.dataframe(_unit_table(base, n) if units else _weight_table(base, n), hide_index=True)
    _layer_panel(ctx)
    if ctx.api.state.is_gate_instance_complete(ctx.iid):
        _reveal(base)


VIEWS = {"cut": v_cut}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    iid = config.get("instance_id", "default")
    before = ARC.state.is_gate_instance_complete(iid)
    RT._render_stage(ARC, config, VIEWS.get(config.get("view")), None)
    if not before and ARC.state.is_gate_instance_complete(iid):
        time.sleep(SAVE_FLUSH_SECONDS)                # real-browser finding: an immediate st.rerun() right after the localStorage write drops the write; give it time to flush
        st.rerun()                                    # then draw the held-out reveal
