"""Lab bench component `ccbench_quant_lab` (view `round`): quantize the trained Arc 5 network and the 2 x 3 hand-check layer to a chosen number of bits, with the calculation shown step by step, the
stored weights, the storage and the errors. The held-out probe appears only after the evidence gate is passed. A thin dispatcher over the shared stage page."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from components.cognitive_computing import cc5_model as M5
from components.cognitive_computing import cc5_scenarios as S5
from components.cognitive_computing import ccbench_prune as E
from components.cognitive_computing import ccbench_quant as Q
from components.cognitive_computing.ccbench_common import make_lab

RANGE_LABELS = {"100 % (no clipping)": 1.0, "75 %": 0.75, "50 %": 0.5}
TIE_LABELS = {"Away from zero": "away", "To the nearest even integer": "even"}


def _weights_chart(base: dict, qm: dict) -> go.Figure:
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Input weights W", "Output weights V"), horizontal_spacing=0.14)
    for col, name in ((1, "W"), (2, "V")):
        det = qm[name]
        if det["all_zero"]:
            continue
        idx = list(range(len(base[name])))
        levels = [det["scale"] * k for k in range(-(Q.q_max(qm["bits"])), Q.q_max(qm["bits"]) + 1)]
        if len(levels) <= 33:
            for lv in levels:
                fig.add_hline(y=lv, line=dict(color="#999999", width=0.6, dash="dot"), row=1, col=col)
        fig.add_scatter(x=idx, y=base[name], mode="markers", name="original (32-bit)" if col == 1 else None, showlegend=col == 1, marker=dict(symbol="circle-open", size=11, color="#1f77b4", line=dict(width=2)), row=1, col=col)
        fig.add_scatter(x=idx, y=det["w_hat"], mode="markers", name="stored (quantized)" if col == 1 else None, showlegend=col == 1, marker=dict(symbol="diamond", size=9, color="#d62728"), row=1, col=col)
        fig.update_xaxes(title_text=f"{name} index", dtick=1, row=1, col=col)
        fig.update_yaxes(title_text="weight value", row=1, col=col)
    fig.update_layout(title="Original and stored weights (dotted lines are the integer levels, when there are few)", height=340, margin=dict(l=10, r=10, t=70, b=40), legend=dict(orientation="h", y=-0.25))
    return fig


def _fit_chart(base: dict, qparams: dict) -> go.Figure:
    xs = np.linspace(-1, 1, 101)
    data, _ = E._teacher_run()
    vx, vt = M5.split_xy(data, "val")
    fig = go.Figure()
    fig.add_scatter(x=xs, y=[S5.target(float(x)) for x in xs], mode="lines", name="target rule", line=dict(color="#555555", dash="dot", width=2))
    fig.add_scatter(x=xs, y=M5.predict(base, xs), mode="lines", name="32-bit network", line=dict(color="#1f77b4", width=2))
    fig.add_scatter(x=xs, y=M5.predict(qparams, xs), mode="lines", name="quantized network", line=dict(color="#d62728", width=3, dash="dash"))
    fig.add_scatter(x=vx, y=vt, mode="markers", name="validation rows", marker=dict(color="#000000", size=11, symbol="diamond"))
    fig.update_layout(title="Network output before and after quantization (validation rows marked)", xaxis_title="input x", yaxis_title="output", height=330, margin=dict(l=10, r=10, t=50, b=40), legend=dict(orientation="h", y=-0.3))
    return fig


def _curve_chart(rows: list[dict], bits: int) -> go.Figure:
    q = [r for r in rows if r["bits"] != Q.FLOAT_BITS]
    x = [r["bits"] for r in q]
    fig = go.Figure()
    fig.add_scatter(x=x, y=[r["ratio"] for r in q], mode="lines+markers", name="validation error (held out from training)", line=dict(color="#1f77b4"), marker=dict(symbol="circle", size=9))
    base_train = rows[0]["train_mse"]
    fig.add_scatter(x=x, y=[r["train_mse"] / base_train for r in q], mode="lines+markers", name="training error (not held out)", line=dict(color="#7f7f7f", dash="dash"), marker=dict(symbol="square", size=8))
    cur = next(r for r in q if r["bits"] == bits)
    fig.add_scatter(x=[bits], y=[cur["ratio"]], mode="markers", name="current setting", marker=dict(symbol="star", size=17, color="#d62728"))
    fig.add_hline(y=Q.TOLERANCE_FACTOR, line=dict(color="#555555", dash="dot"), annotation_text="acceptable limit (1.5 x 32-bit)", annotation_position="top left")
    fig.add_hline(y=1.0, line=dict(color="#aaaaaa", width=1))
    fig.update_layout(title="Error relative to the 32-bit network, against bits per weight", xaxis_title="bits per weight (fewer bits to the right)", yaxis_title="error / 32-bit error", yaxis_type="log",
                      xaxis=dict(autorange="reversed", dtick=1), height=330, margin=dict(l=10, r=10, t=50, b=40), legend=dict(orientation="h", y=-0.35))
    return fig


def _hand_check(bits: int, rng: float, mode: str) -> None:
    st.markdown("##### Step by step: the 2 x 3 hand-check layer")
    qm = Q.q_max(bits)
    layer = Q.layer_quantized(bits, rng, mode)
    s = layer["scale"]
    top = max(abs(w) for w in Q.layer_flat())
    st.markdown(
        f"**Givens.** W = {E.LAYER_W}, input x = {E.LAYER_X}, {bits} bits, range setting {rng:.0%}, ties {'away from zero' if mode == 'away' else 'to even'}.  \n"
        f"**Grid.** q_max = 2^({bits} - 1) - 1 = {qm}; largest |w| = {top:g}; range r = {rng:g} x {top:g} = {rng * top:g}.  \n"
        f"**Scale (formula).** s = r / q_max = {rng * top:g} / {qm} = **{s:.6f}**.  \n"
        "**Each weight.** q = clip(round(w / s), -q_max, q_max); w_hat = s x q; error = w_hat - w.")
    rows = Q.calc_rows(bits, rng, mode)
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    ties = [r["weight"] for r in rows if abs(abs(r["w / s"]) % 1 - 0.5) < 1e-12]
    if ties:
        st.markdown(f"**Exact tie** at {', '.join(ties)}: w / s is exactly halfway between two integers, so the tie rule decides ({'larger magnitude' if mode == 'away' else 'the even neighbour'}).")
    y, yh = layer["y"], layer["y_hat"]
    st.dataframe(pd.DataFrame({"output": ["y1", "y2"], "unquantized": y, "quantized": yh, "change": [h - o for h, o in zip(yh, y)]}), hide_index=True)
    unsat = [abs(r["error w_hat - w"]) for r in rows if not r["saturated"]]
    ok = all(e <= s / 2 + 1e-12 for e in unsat)
    st.caption(f"Sanity check: for a weight that did not saturate, |error| can be at most s / 2 = {s / 2:.6f}; {'this holds for every such weight' if ok else 'THIS FAILS - report it'}. "
               f"Try it: change the tie rule or the bit width above and compare y1 with the unquantized value {y[0]:.4g}.")


def _network_section(bits: int, rng: float, mode: str) -> None:
    base = E.teacher()
    qm = Q.quantize_model(base, bits, rng, mode)
    full = Q.metrics(base, base)
    m = Q.metrics(qm["params"], base)
    sb = Q.storage_bits(bits)
    st.markdown("##### The trained network")
    c1, c2, c3 = st.columns(3)
    c1.metric("Parameters", f"{sb['parameters']} weights (unchanged)")
    c2.metric("Storage of the weights", f"{sb['total']} bits", help=f"{sb['parameters']} weights x {bits} bits + two 32-bit scales; 32-bit float: {sb['float32_weights']} bits")
    c3.metric("Largest weight error", f"{m['max_abs_error']:.4f}")
    d1, d2, d3 = st.columns(3)
    d1.metric("Validation error (held out from training)", f"{m['val_mse']:.5f}")
    d2.metric("Ratio to the 32-bit validation error", f"{m['val_mse'] / full['val_mse']:.2f}")
    d3.metric("Training error (not held out)", f"{m['train_mse']:.5f}")
    if m["val_mse"] < full["val_mse"]:
        st.info(f"The validation error went down ({full['val_mse']:.5f} to {m['val_mse']:.5f}) while the training error went {'up' if m['train_mse'] > full['train_mse'] else 'to'} {m['train_mse']:.5f}. "
                "With only four validation rows that is a chance effect, not evidence that fewer bits or clipping make the network better.")
    elif m["val_mse"] > full["val_mse"]:
        st.caption(f"Fewer bits made the validation error {m['val_mse'] / full['val_mse']:.2f} times the 32-bit error.")
    sat = sum(qm["W"]["clipped"]) + sum(qm["V"]["clipped"])
    if sat:
        st.caption(f"{sat} of 16 weights saturated at the end code because the range setting cuts below them.")
    st.dataframe(pd.DataFrame([{"tensor": n, "index": i, "original": base[n][i], "code q": qm[n]["q"][i], "stored": qm[n]["w_hat"][i], "error": qm[n]["error"][i], "saturated": qm[n]["clipped"][i]} for n in ("W", "V") for i in range(8)]),
                 hide_index=True)
    return base, qm


def v_round(ctx) -> None:
    bits = int(ctx.select("bits", "Bits per weight", Q.BITS, index=0))
    rng = RANGE_LABELS[ctx.radio("range", "Range setting (share of the largest weight that the grid covers)", list(RANGE_LABELS))]
    mode = TIE_LABELS[ctx.radio("tie", "Rule for an exact tie", list(TIE_LABELS))]
    _hand_check(bits, rng, mode)
    base, qm = _network_section(bits, rng, mode)
    ctx.chart(_weights_chart(base, qm), "weights")
    ctx.chart(_fit_chart(base, qm["params"]), "fit")
    rows = Q.curve(rng, mode)
    ctx.chart(_curve_chart(rows, bits), "curve")
    with st.expander("Numbers behind the charts", expanded=False):
        st.dataframe(pd.DataFrame([{"bits": r["label"], "weight RMSE": r.get("rmse", 0.0), "largest weight error": r.get("max_abs_error", 0.0), "storage (bits)": r["storage_total"], "validation error": r["val_mse"],
                                    "ratio to 32-bit": r["ratio"], "training error (not held out)": r["train_mse"]} for r in rows]), hide_index=True)
    if ctx.api.state.is_gate_instance_complete(ctx.iid):
        st.markdown("##### Held-out probe (shown now that you have chosen from the validation rows)")
        prows = [{"bits": r["label"], "validation error": r["val_mse"], "held-out probe error": r["probe_mse"]} for r in rows]
        st.dataframe(pd.DataFrame(prows), hide_index=True)
        st.caption("The probe is eight inputs that are not rows of the Arc 5 bench, with targets from the same rule. If the probe error follows the validation error, the validation choice generalised; with so few rows that is evidence, not proof.")


VIEWS = {"round": v_round}
render, is_complete = make_lab(VIEWS)
