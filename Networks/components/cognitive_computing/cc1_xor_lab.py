"""Arc 1 XOR lab (Mission 7): why one linear threshold unit cannot represent XOR, and a hand-built two-hidden-unit ReLU network that does.

Two modes:
  linear_separation  - views line | zero_locus | counterexample | proof
  xor_network        - views hidden | execute | compare | transfer
The nonlinear network is explicitly a HAND-SPECIFIED construction showing representational ability; it is not a training algorithm.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc1_ffn_figures as figs
from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing import cc1_ffn_state as state
from components.cognitive_computing import cc1_ui as ui

MODES = ("linear_separation", "xor_network")
_XNET = m.xor_network()


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "linear_separation"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc1_xor_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _truth_table(preds=None) -> None:
    rows = []
    for (x, target) in m.XOR_TABLE:
        row = {"x₁": x[0], "x₂": x[1], "XOR target": target}
        if preds is not None:
            p = next(p for xx, t, p in preds if xx == x)
            row["prediction"] = p
            row["result"] = "✓ correct" if p == target else "✗ error"
        rows.append(row)
    ui.table(rows)


def _line_sliders(iid: str, defaults=(1.0, 1.0, -0.5)) -> tuple[float, float, float]:
    c = st.columns(3)
    w1 = c[0].slider("w₁", -3.0, 3.0, defaults[0], 0.25, key=_k(iid, "w1"))
    w2 = c[1].slider("w₂", -3.0, 3.0, defaults[1], 0.25, key=_k(iid, "w2"))
    b = c[2].slider("b", -3.0, 3.0, defaults[2], 0.25, key=_k(iid, "b"))
    st.button("Reset to w = (1, 1), b = −0.5", key=_k(iid, "reset"),
              on_click=lambda: [st.session_state.__setitem__(_k(iid, n), v) for n, v in zip(("w1", "w2", "b"), defaults)])
    return w1, w2, b


# --------------------------------------------------------------------------------- Mission 7, linear_separation ---------------------------------------------------------------------------------

def _line(config: dict, iid: str) -> None:
    st.markdown("Class 1 when **z = w₁x₁ + w₂x₂ + b ≥ 0**. Try to place one straight line so that all four XOR points are correct.")
    w1, w2, b = _line_sliders(iid)
    d = figs.xor_line_data(w1, w2, b)
    st.plotly_chart(figs.xor_line_figure(w1, w2, b), key=_k(iid, "fig"))
    c = st.columns(4)
    cm = d["confusion"]
    c[0].metric("Correct rows", f"{d['correct']} / 4"); c[1].metric("Errors", d["errors"])
    c[2].metric("False positives / negatives", f"{cm['fp']} / {cm['fn']}"); c[3].metric("True pos / neg", f"{cm['tp']} / {cm['tn']}")
    _truth_table(d["predictions"])
    if state.observe(iid, "triple", (w1, w2, b)) >= 4:
        state.mark_done(iid)


def _zero_locus(config: dict, iid: str) -> None:
    w1, w2, b = _line_sliders(iid, (1.0, -1.0, 0.25))
    row = st.radio("Select a corner", ["00", "01", "10", "11"], horizontal=True, index=None, key=_k(iid, "row"), format_func=lambda r: f"({r[0]}, {r[1]})")
    sel = (int(row[0]), int(row[1])) if row else None
    st.plotly_chart(figs.xor_line_figure(w1, w2, b, selected=sel), key=_k(iid, "fig"))
    if sel:
        z = w1 * sel[0] + w2 * sel[1] + b
        target = dict(m.XOR_TABLE)[sel]
        st.markdown(f'<div class="cc1-formula">z({sel[0]},{sel[1]}) = {w1:g}·{sel[0]} + ({w2:g})·{sel[1]} + ({b:g}) = <b>{z:g}</b> → class <b>{m.linear_class(sel[0], sel[1], w1, w2, b)}</b>; target {target}</div>', unsafe_allow_html=True)
        state.observe(iid, "row", row)
    d = m.boundary(w1, w2, b)
    st.caption("For two inputs the set where z = 0 is a single straight line: " + ("a sloped line." if d["kind"] == "sloped" else "a vertical line." if d["kind"] == "vertical" else "(no line: both weights are 0, so z is constant)."))
    if state.observed(iid, "row") >= 3:
        state.mark_done(iid)


def _counterexample(config: dict, iid: str) -> None:
    def ctx(card):
        st.plotly_chart(figs.xor_line_figure(1.0, 1.0, -0.5), key=_k(iid, "fig"))
        _truth_table(m.linear_xor_errors(1.0, 1.0, -0.5)["predictions"])
    ui.render_gate("m7_counter", iid, context=ctx)


def _proof(config: dict, iid: str) -> None:
    ui.render_gate("m7_proof", iid, context=lambda card: _truth_table())


# --------------------------------------------------------------------------------- Mission 7, xor_network -------------------------------------------------------------------------------------

def _hidden(config: dict, iid: str) -> None:
    st.latex(r"h_1=\mathrm{ReLU}(x_1+x_2),\qquad h_2=\mathrm{ReLU}(x_1+x_2-1)")
    st.markdown("A hand-specified **hidden representation**: the output layer sees (h₁, h₂) instead of (x₁, x₂).")
    row = st.radio("Select an input", ["00", "01", "10", "11"], horizontal=True, index=None, key=_k(iid, "row"), format_func=lambda r: f"({r[0]}, {r[1]})")
    x = (int(row[0]), int(row[1])) if row else (0, 1)
    t = m.forward(_XNET, x)
    st.plotly_chart(figs.network_figure(_XNET, t, known=("hidden_z", "hidden_a"), title="XOR network: 2 inputs → 2 hidden ReLU units → 1 output"), key=_k(iid, "fig"))
    ui.table([{"input": f"({r['input'][0]}, {r['input'][1]})", "h₁": r["h"][0], "h₂": r["h"][1], "target": r["target"]} for r in m.xor_rows()])
    st.plotly_chart(figs.xor_hidden_figure(), key=_k(iid, "hid"))
    st.caption("In (h₁, h₂) space the two class-1 points coincide at (1, 0), and (1,1) moves to (2, 1): one straight line now separates the classes.")
    if row and state.observe(iid, "row", row) >= 3:
        state.mark_done(iid)


def _execute(config: dict, iid: str) -> None:
    def ctx(card):
        st.latex(r"z_{\mathrm{out}}=h_1-2h_2-0.5,\qquad s=\sigma(z_{\mathrm{out}}),\qquad \text{class }1\iff s\ge0.5")
        ui.table([{"input": f"({r['input'][0]}, {r['input'][1]})", "h₁": r["h"][0], "h₂": r["h"][1]} for r in m.xor_rows()])

    def after(card):
        ui.table([{"input": f"({r['input'][0]}, {r['input'][1]})", "h₁": r["h"][0], "h₂": r["h"][1], "z_out": r["z_out"], "sigmoid": r["score"], "class": r["label"], "target": r["target"],
                   "match": "✓" if r["correct"] else "✗"} for r in m.xor_rows()])
        st.success("All four rows match the XOR truth table. The construction is **hand-specified** to show representational ability - it is not a training algorithm, and four matching rows say nothing about generalising to unrelated data.", icon="✅")
    ui.render_gate("m7_exec", iid, context=ctx, after_pass=after)


def _compare(config: dict, iid: str) -> None:
    which = st.radio("Model", ["One linear threshold unit (your line)", "Two-hidden-unit ReLU network"], index=None, key=_k(iid, "which"))
    if which and which.startswith("One"):
        w1, w2, b = _line_sliders(iid)
        d = figs.xor_line_data(w1, w2, b)
        st.plotly_chart(figs.xor_line_figure(w1, w2, b), key=_k(iid, "lin"))
        st.markdown(f"Linear unit: **{d['correct']} of 4** correct - and no choice of (w₁, w₂, b) reaches 4.")
    elif which:
        st.plotly_chart(figs.xor_regions_figure(_XNET), key=_k(iid, "net"))
        rows = m.xor_rows()
        st.markdown(f"Hidden-layer network: **{sum(r['correct'] for r in rows)} of 4** correct. Its decision boundary (dashed) is not a single straight line.")
    if which and state.observe(iid, "which", which) >= 2:
        state.mark_done(iid)


def _transfer(config: dict, iid: str) -> None:
    ui.render_gate("m7_transfer", iid, context=lambda card: st.latex(r"h_1=\mathrm{ReLU}(x_1+x_2),\; h_2=\mathrm{ReLU}(x_1+x_2-1),\; z=h_1-2h_2-0.5"))


_VIEWS = {
    ("linear_separation", "line"): _line, ("linear_separation", "zero_locus"): _zero_locus,
    ("linear_separation", "counterexample"): _counterexample, ("linear_separation", "proof"): _proof,
    ("xor_network", "hidden"): _hidden, ("xor_network", "execute"): _execute, ("xor_network", "compare"): _compare, ("xor_network", "transfer"): _transfer,
}
