"""Arc 1 network lab: the layered-network inspector (Mission 4), the step-through forward pass (Mission 5) and the parameter playground
(Mission 6). Rendering only: values come from cc1_ffn_model, drawings from cc1_ffn_figures, assessment from the gates.

Gate stages never display a value the learner has not yet earned: the figure's `known` set grows with the steps already validated.
The playground never mutates the canonical network - each rerun builds an experiment network from the widgets and compares it with
the immutable baseline, so nothing shown can be stale.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc1_ffn_figures as figs
from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing import cc1_ffn_state as state
from components.cognitive_computing import cc1_ui as ui

MODES = ("architecture_inspector", "forward_pass", "parameter_playground")
NET = m.CANONICAL
P1 = m.CANONICAL_POINTS["FFN-P1"]


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "architecture_inspector"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc1_network_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _matrix_df(rows, labels=None):
    import pandas as pd
    return pd.DataFrame([list(r) for r in rows], index=labels, columns=[f"in {i + 1}" for i in range(len(rows[0]))])


def _show_matrices(net: m.Network = NET) -> None:
    c = st.columns(2)
    for li, layer in enumerate(net.layers, start=1):
        with c[li - 1]:
            st.markdown(f"**W⁽{li}⁾** (shape {len(layer.W)}×{len(layer.W[0])}, one row per unit) and **b⁽{li}⁾** (shape {len(layer.b)}×1)")
            df = _matrix_df(layer.W, [f"unit {r + 1}" for r in range(len(layer.W))])
            df["bias"] = list(layer.b)
            st.dataframe(df)


def _point_picker(iid: str, label: str = "Input point", default: str = "FFN-P1") -> str:
    return st.selectbox(label, list(m.CANONICAL_POINTS), index=list(m.CANONICAL_POINTS).index(default), key=_k(iid, "pt"),
                        format_func=lambda k: f"{k[-2:]} = {m.CANONICAL_POINTS[k]}  ({m.POINT_PURPOSE[k]})")


# ===================================================================== Mission 4: inside the network =====================================================================

_REVEAL = ["inputs only", "add the hidden layer", "add the output layer"]


def _layers(config: dict, iid: str) -> None:
    step = st.select_slider("Unfold the network", options=_REVEAL, value=_REVEAL[0], key=_k(iid, "reveal"))
    i = _REVEAL.index(step)
    t = m.forward(NET, P1)
    if i == 0:
        st.plotly_chart(figs.inputs_figure(P1, "Input layer: two features enter the model"), key=_k(iid, "fig0"))
    else:
        st.plotly_chart(figs.network_figure(NET, t, known=()), key=_k(iid, "fig"))
    notes = ["The **input layer** is the supplied feature vector; it does not perform a learned transformation.",
             "The **hidden layer** (2 units) computes z⁽¹⁾ = W⁽¹⁾x + b⁽¹⁾ and a⁽¹⁾ = ReLU(z⁽¹⁾). Its values are internal: nobody sees them as the model's answer.",
             "The **output layer** (1 unit) combines the hidden activations and applies sigmoid to produce the score. Data flows left → right."]
    for j in range(i + 1):
        st.markdown(f"- {notes[j]}")
    if i == 2:
        state.mark_done(iid)


def _scaling(config: dict, iid: str) -> None:
    def ctx(card):
        raw = st.slider("Raw temperature rise (°C) - illustrative range 0 to 6", 0.0, 6.0, 3.0, 0.5, key=_k(iid, "raw"))
        st.plotly_chart(figs.scaling_figure(raw), key=_k(iid, "fig"))
        st.markdown("Scaling puts a raw quantity onto the [0, 1] range the network expects: **x′ = (x − x_min) / (x_max − x_min)**. "
                    "These bounds are illustrative; real bounds must come from training data and be applied consistently to later inputs.")
    ui.render_gate("m4_scale", iid, context=ctx)


def _vector(config: dict, iid: str) -> None:
    pid = _point_picker(iid)
    x = m.CANONICAL_POINTS[pid]
    st.latex(rf"x=\begin{{bmatrix}}{x[0]:g}\\{x[1]:g}\end{{bmatrix}},\qquad \text{{shape }}(2,1)")
    st.markdown("A **vector** is an ordered list of numbers: the first entry is always x₁ (rise cue), the second x₂ (corroboration cue). Order carries meaning.")
    st.plotly_chart(figs.inputs_figure(x, "The input vector feeds the two input nodes"), key=_k(iid, "fig"))
    if state.observe(iid, "pt", pid) >= 2:
        state.mark_done(iid)


def _matrix(config: dict, iid: str) -> None:
    cells = [f"W1[{r},{c}]" for r in (1, 2) for c in (1, 2)]
    cell = st.radio("Select a weight in W⁽¹⁾", cells, horizontal=True, index=None, key=_k(iid, "cell"))
    _show_matrices()
    sel = None
    if cell:
        r, c = int(cell[3]), int(cell[5])
        sel = (1, r - 1, c - 1)
        st.markdown(f"**{cell} = {m.get_parameter(NET, cell):g}**: row {r} → *hidden unit {r}*; column {c} → *input x{c}*. This number multiplies x{c} on its way into hidden unit {r}.")
    st.plotly_chart(figs.network_figure(NET, m.forward(NET, P1), known=(), selected_edge=sel), key=_k(iid, "fig"))
    if cell and state.observe(iid, "cell", cell) >= 3:
        state.mark_done(iid)


def _shapes(config: dict, iid: str) -> None:
    st.markdown("Test whether two shapes can be multiplied, **A (r₁×c₁) × B (r₂×c₂)**: the inner dimensions must match. The engine never transposes to make them fit.")
    c = st.columns(4)
    r1, c1 = c[0].selectbox("A rows", [1, 2, 3], index=1, key=_k(iid, "r1")), c[1].selectbox("A columns", [1, 2, 3], index=1, key=_k(iid, "c1"))
    r2, c2 = c[2].selectbox("B rows", [1, 2, 3], index=1, key=_k(iid, "r2")), c[3].selectbox("B columns", [1, 2, 3], index=0, key=_k(iid, "c2"))
    try:
        out = m.matmul_shape((r1, c1), (r2, c2))
        st.success(f"({r1}×{c1}) × ({r2}×{c2}) → {out[0]}×{out[1]}", icon="✅")
        state.observe(iid, "valid", True)
    except m.ShapeError as e:
        st.error(str(e), icon="⛔")
        state.observe(iid, "valid", False)
    st.markdown("**The network's real check:** W⁽¹⁾ (2×2) × x (2×1) → (2×1), then + b⁽¹⁾ (2×1) → z⁽¹⁾ (2×1); then W⁽²⁾ (1×2) × a⁽¹⁾ (2×1) → (1×1).")
    ui.table(figs.shape_tiles())
    if state.observed(iid, "valid") >= 2:
        state.mark_done(iid)


def _hidden(config: dict, iid: str) -> None:
    pid = _point_picker(iid)
    t = m.forward(NET, m.CANONICAL_POINTS[pid])
    st.plotly_chart(figs.network_figure(NET, t, known=("hidden_z", "hidden_a"), title="Hidden values for the selected input"), key=_k(iid, "fig"))
    L = t["layers"][0]
    ui.table([{"hidden unit": f"h{i + 1}", "z⁽¹⁾": L["z"][i], "a⁽¹⁾ = ReLU(z)": L["a"][i]} for i in range(2)])
    st.caption("a⁽¹⁾ is an intermediate **representation** of the input. Do not assume a hidden unit corresponds to a human-readable concept.")
    if state.observe(iid, "pt", pid) >= 2:
        state.mark_done(iid)


def _flow(config: dict, iid: str) -> None:
    ui.render_gate("m4_order", iid, context=lambda card: st.plotly_chart(figs.network_figure(NET, m.forward(NET, P1), known=()), key=_k(iid, "fig")))


def _shape_gate(config: dict, iid: str) -> None:
    ui.render_gate("m4_shapes", iid, context=lambda card: st.plotly_chart(figs.network_figure(NET, m.forward(NET, P1), known=()), key=_k(iid, "fig")))


# ===================================================================== Mission 5: trace the whole forward pass =====================================================================

def _load(config: dict, iid: str) -> None:
    grp = st.radio("Show parameters", ["W⁽¹⁾ and b⁽¹⁾ (hidden layer)", "W⁽²⁾ and b⁽²⁾ (output layer)", "everything"], index=None, key=_k(iid, "grp"))
    _show_matrices()
    t = m.forward(NET, P1)
    st.plotly_chart(figs.network_figure(NET, t, known=(), title="Canonical 2–2–1 network, input P1 = (0.8, 0.6)"), key=_k(iid, "fig"))
    st.markdown("Hidden activation: **ReLU**. Output activation: **sigmoid**. Every parameter shown comes from one canonical object. These weights were **assigned by hand for teaching** - they were not learned.")
    if grp and state.observe(iid, "grp", grp) >= 2:
        state.mark_done(iid)


def _gate_view(gate_id: str, point: tuple[float, float], known=(), only_row=None, highlight_unit=None, after=None, note: str = ""):
    def view(config: dict, iid: str) -> None:
        def ctx(card):
            t = m.forward(NET, point)
            st.plotly_chart(figs.network_figure(NET, t, known=known, only_row=only_row, highlight_unit=highlight_unit), key=_k(iid, "fig"))
            if note:
                st.markdown(note)
        ui.render_gate(gate_id, iid, context=ctx, after_pass=after)
    return view


def _after_logit(card):
    st.caption("Output logit z⁽²⁾ = 0.52 is a pre-activation; the score comes next.")


def _after_p2(card):
    a, b = m.forward_canonical("FFN-P1"), m.forward_canonical("FFN-P2")
    ui.table([{"quantity": "input", "P1": str(a["input"]), "P2": str(b["input"])}, {"quantity": "hidden a⁽¹⁾", "P1": str(tuple(round(v, 3) for v in a["layers"][0]["a"])), "P2": str(tuple(round(v, 3) for v in b["layers"][0]["a"]))},
              {"quantity": "output z⁽²⁾", "P1": f"{a['output_z']:.2f}", "P2": f"{b['output_z']:.2f}"}, {"quantity": "score s", "P1": f"{a['score']:.4f}", "P2": f"{b['score']:.4f}"},
              {"quantity": "demo label (s ≥ 0.5)", "P1": str(a["label"]), "P2": str(b["label"])}])
    st.caption("Same parameters, different inputs: only the input changed. ReLU silenced hidden unit 1 for P2 because its pre-activation was negative.")


# ===================================================================== Mission 6: the parameter playground =====================================================================

def _param_edge(pid: str):
    kind, li, r, c = m._parse_param(pid)
    return (li, r - 1, c - 1) if kind == "W" else None


def _param_unit(pid: str):
    kind, li, r, c = m._parse_param(pid)
    return (li, r - 1) if kind == "b" else None


def _point_sliders(iid: str, default=P1) -> tuple[float, float]:
    c = st.columns(2)
    x1 = c[0].slider("x₁ (rise cue)", 0.0, 1.0, float(default[0]), 0.05, key=_k(iid, "x1"))
    x2 = c[1].slider("x₂ (corroboration cue)", 0.0, 1.0, float(default[1]), 0.05, key=_k(iid, "x2"))
    return x1, x2


def _param_controls(iid: str, ids: tuple[str, ...], label: str = "Parameter to edit") -> tuple[str, float, m.Network]:
    """One parameter at a time (a controlled experiment). The value slider is keyed by parameter so switching parameter starts at its baseline."""
    pid = st.selectbox(label, ids, key=_k(iid, "param"), format_func=lambda p: f"{p}  (baseline {m.get_parameter(NET, p):g})")
    base = m.get_parameter(NET, pid)
    lo, hi = m.WEIGHT_RANGE if pid.startswith("W") else m.BIAS_RANGE
    value = st.slider(f"New value of {pid}", lo, hi, float(base), 0.1, key=_k(iid, f"val_{pid}"))
    st.button("Reset to the canonical network", key=_k(iid, "reset"), on_click=lambda: st.session_state.__setitem__(_k(iid, f"val_{pid}"), float(base)))
    return pid, value, m.set_parameter(NET, pid, value)


def _compare_block(iid: str, exp: m.Network, point: tuple[float, float], pid: str | None = None) -> None:
    base_t, exp_t = m.forward(NET, point), m.forward(exp, point)
    sel_edge = _param_edge(pid) if pid else None
    st.plotly_chart(figs.network_figure(exp, exp_t, selected_edge=sel_edge, highlight_unit=_param_unit(pid) if pid else None, title="Experiment network (edge labels show the current weights)"), key=_k(iid, "fig"))
    c = st.columns(3)
    c[0].metric("Baseline score", f"{base_t['score']:.4f}")
    c[1].metric("Experiment score", f"{exp_t['score']:.4f}", delta=f"{exp_t['score'] - base_t['score']:+.4f}")
    c[2].metric("Demo label (s ≥ 0.5)", f"{exp_t['label']}", delta=None if exp_t["label"] == base_t["label"] else f"was {base_t['label']}")
    ui.table(figs.comparison_rows(base_t, exp_t))


def _microscope(config: dict, iid: str) -> None:
    grp = st.radio("What is fixed, and what can you control?", ["Fixed: the canonical network and the baseline P1 result", "Controlled: the input point and one parameter at a time"], index=None, key=_k(iid, "grp"))
    t = m.forward(NET, P1)
    st.plotly_chart(figs.network_figure(NET, t), key=_k(iid, "fig"))
    ui.table(figs.forward_table(NET, t))
    st.caption("Starting point: P1 = (0.8, 0.6) → s ≈ 0.6271. A reset button always returns the experiment to exactly these canonical parameters.")
    if grp and state.observe(iid, "grp", grp) >= 2:
        state.mark_done(iid)


def _input(config: dict, iid: str) -> None:
    pick = st.radio("Predict: moving the input point will change the score…", ["a little", "a lot", "not at all"], index=None, key=_k(iid, "pred"), horizontal=True)
    x = _point_sliders(iid)
    t = m.forward(NET, x)
    st.plotly_chart(figs.network_figure(NET, t), key=_k(iid, "fig"))
    ui.table(figs.forward_table(NET, t))
    st.markdown(f"Score **{t['score']:.4f}** → demo label **{t['label']}** (class 1 iff s ≥ 0.5).")
    if pick and state.observe(iid, "pt", (round(x[0], 2), round(x[1], 2))) >= 3:
        state.mark_done(iid)


def _weight(config: dict, iid: str) -> None:
    ids = tuple(p for p in m.parameter_ids() if p.startswith("W"))
    x = _point_sliders(iid)
    pid, value, exp = _param_controls(iid, ids, "Connection weight to change")
    _compare_block(iid, exp, x, pid)
    st.caption("Dashed edge = negative weight; edge thickness grows with |weight|. A change in one weight can alter every downstream value that depends on it.")
    if abs(value - m.get_parameter(NET, pid)) > 1e-9 and state.observe(iid, "val", (pid, round(value, 2))) >= 2:
        state.mark_done(iid)


def _bias_act(config: dict, iid: str) -> None:
    x = _point_sliders(iid)
    pid, value, exp = _param_controls(iid, ("b1[1]", "b1[2]", "b2[1]"), "Bias to change")
    act = st.selectbox("Hidden-layer activation", list(m.ACTIVATIONS), index=m.ACTIVATIONS.index("relu"), key=_k(iid, "act"))
    exp = m.set_activation(exp, 1, act)
    _compare_block(iid, exp, x, pid)
    st.caption("A bias edit shifts one unit's pre-activation; an activation edit changes how every hidden pre-activation becomes an output. They alter different parts of the mapping, and the baseline stays on screen for comparison.")
    if abs(value - m.get_parameter(NET, pid)) > 1e-9:
        state.observe(iid, "bias", True)
    if act != "relu":
        state.observe(iid, "act", True)
    if state.observed(iid, "bias") and state.observed(iid, "act"):
        state.mark_done(iid)


def _surface(config: dict, iid: str) -> None:
    x = _point_sliders(iid)
    pid, value, exp = _param_controls(iid, m.parameter_ids(), "Parameter to edit")
    c = st.columns(2)
    c[0].plotly_chart(figs.surface_figure(NET, x, title="Baseline (canonical)"), key=_k(iid, "base"))
    c[1].plotly_chart(figs.surface_figure(exp, x, title=f"Experiment ({pid} = {value:g})"), key=_k(iid, "exp"))
    st.caption("Each cell is a full forward pass of the displayed network at that (x₁, x₂). The dashed line is where the score equals the 0.5 label threshold. "
               "The six marked points are illustrative inputs - not a data set and not a performance benchmark.")
    if abs(value - m.get_parameter(NET, pid)) > 1e-9 and state.observe(iid, "sig", (pid, round(value, 2))) >= 2:
        state.mark_done(iid)


def _experiment(config: dict, iid: str) -> None:
    pid, value, exp = _param_controls(iid, m.parameter_ids(), "The one parameter you will change")
    inputs = st.multiselect("Compare at (choose at least two inputs)", list(m.CANONICAL_POINTS), default=["FFN-P1", "FFN-P4"], key=_k(iid, "inputs"))
    pred = st.radio("Your hypothesis for the score at the first chosen input", ["increase", "decrease", "unchanged"], index=None, horizontal=True, key=_k(iid, "pred"))
    rows = []
    for name in inputs:
        a, b = m.forward(NET, m.CANONICAL_POINTS[name]), m.forward(exp, m.CANONICAL_POINTS[name])
        rows.append({"input": name[-2:], "x": str(m.CANONICAL_POINTS[name]), "score before": a["score"], "score after": b["score"], "change": b["score"] - a["score"]})
    if rows:
        ui.table(rows)
    if st.button("Record this experiment", key=_k(iid, "record"), type="primary"):
        err = state.record_experiment(pid, value, inputs, pred)
        if err:
            st.warning(err)
        else:
            st.session_state[_k(iid, "recorded")] = True
    if st.session_state.get(_k(iid, "recorded")):
        st.success("Experiment recorded in your model card (parameter, new value, chosen inputs, hypothesis). Before/after scores are recomputed from these inputs.", icon="🧪")
        state.mark_done(iid)
    if pred and rows and not st.session_state.get(_k(iid, "recorded")):
        st.caption("Make a one-parameter change that differs from the baseline, then record it.")


def _surprise(config: dict, iid: str) -> None:
    def ctx(card):
        st.plotly_chart(figs.network_figure(NET, m.forward(NET, m.CANONICAL_POINTS["FFN-P2"]), title="Baseline trace at P2 = (0.2, 0.1)"), key=_k(iid, "fig"))
    ui.render_gate("m6_surprise", iid, context=ctx)


def _record(config: dict, iid: str) -> None:
    def ctx(card):
        exps = card.get("experiments") or []
        if not exps:
            st.info("No experiment is recorded yet. Return to the playground stage, change one parameter, choose at least two inputs and press **Record this experiment**.")
            return
        e = exps[-1]
        st.markdown(f"**Recorded experiment:** `{e['parameter']}` set to **{e['value']:g}** (baseline {m.get_parameter(NET, e['parameter']):g}); hypothesis: {e.get('prediction') or 'none stated'}.")
        ui.table([{"input": r["input"][-2:], "score before": r["before"], "score after": r["after"]} for r in e["results"]])
    ui.render_gate("m6_record", iid, context=ctx)


_VIEWS = {
    ("architecture_inspector", "layers"): _layers, ("architecture_inspector", "scaling"): _scaling, ("architecture_inspector", "vector"): _vector,
    ("architecture_inspector", "matrix"): _matrix, ("architecture_inspector", "shapes"): _shapes, ("architecture_inspector", "hidden"): _hidden,
    ("architecture_inspector", "flow"): _flow, ("architecture_inspector", "shape_gate"): _shape_gate,
    ("forward_pass", "load"): _load,
    ("forward_pass", "h1"): _gate_view("m5_h1", P1, known=(), only_row=(1, 0), highlight_unit=(1, 0)),
    ("forward_pass", "h2"): _gate_view("m5_h2", P1, known=(("z", 1, 0),), only_row=(1, 1), highlight_unit=(1, 1)),
    ("forward_pass", "relu"): _gate_view("m5_relu", P1, known=("hidden_z",)),
    ("forward_pass", "logit"): _gate_view("m5_logit", P1, known=("hidden_z", "hidden_a"), only_row=(2, 0), after=_after_logit),
    ("forward_pass", "sigmoid"): _gate_view("m5_sigmoid", P1, known=("hidden_z", "hidden_a", "out_z")),
    ("forward_pass", "read"): _gate_view("m5_read", P1, known=("hidden_z", "hidden_a", "out_z", "out_s")),
    ("forward_pass", "second"): _gate_view("m5_p2", m.CANONICAL_POINTS["FFN-P2"], known=(), after=_after_p2),
    ("forward_pass", "independent"): _gate_view("m5_indep", (0.6, 0.9), known=()),
    ("parameter_playground", "microscope"): _microscope, ("parameter_playground", "input"): _input, ("parameter_playground", "weight"): _weight,
    ("parameter_playground", "bias_act"): _bias_act, ("parameter_playground", "surface"): _surface, ("parameter_playground", "experiment"): _experiment,
    ("parameter_playground", "surprise"): _surprise, ("parameter_playground", "record"): _record,
}
