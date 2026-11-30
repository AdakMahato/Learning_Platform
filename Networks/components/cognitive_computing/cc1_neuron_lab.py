"""Arc 1 neuron lab: the single-neuron number-flow circuit (Mission 1), the bias explorer and decision line (Mission 2), and the
activation switchboard (Mission 3). Rendering is thin: every number comes from cc1_ffn_model and every graphic from cc1_ffn_figures.

render(config): config.mode in MODES; config.view picks the stage's experience; config.gate (if the view embeds one) names a gate id.
is_complete(instance_id): exploration views complete after their required real interactions; gate views only when the gate validates.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.cognitive_computing import cc1_ffn_figures as figs
from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing import cc1_ffn_state as state
from components.cognitive_computing import cc1_ui as ui

MODES = ("single_neuron", "bias_explorer", "activation_switchboard")
W, B0, X0 = m.M1_PARAMS["w"], m.M1_PARAMS["b"], m.M1_INPUT


def is_complete(instance_id: str) -> bool:
    return state.is_explored(instance_id) or state.is_gate_instance_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode, view, iid = config.get("mode", "single_neuron"), config.get("view"), config.get("instance_id", "default")
    ui.setup(config)
    fn = _VIEWS.get((mode, view))
    if fn is None:
        st.error(f"Unknown cc1_neuron_lab mode/view: {mode!r}/{view!r}. Expected one of {sorted(_VIEWS)}.")
        return
    fn(config, iid)


def _k(iid: str, name: str) -> str:
    return f"{iid}__{name}"


def _reset_button(iid: str, name: str, default: Any, label: str = "Reset to the lesson value") -> None:
    st.button(label, key=_k(iid, f"reset_{name}"), on_click=lambda: st.session_state.__setitem__(_k(iid, name), default))


def _trace_table(n: dict) -> None:
    ui.table([{"term": "w₁ × x₁", "value": n["contributions"][0]}, {"term": "w₂ × x₂", "value": n["contributions"][1]},
              {"term": "weighted sum", "value": n["weighted_sum"]}, {"term": "bias b", "value": n["b"]},
              {"term": "pre-activation z", "value": n["z"]}, {"term": f"activation a = {n['activation']}(z)", "value": n["a"]}])


# ===================================================================== Mission 1: single neuron =====================================================================

def _predict(config: dict, iid: str) -> None:
    st.markdown("Two numbers enter the neuron. Its **weights and bias are hidden** for now. Suppose the weight on **x₁ is positive** and you raise x₁ while everything else stays fixed.")
    pick = st.radio("Your prediction for the neuron's pre-activation z", ["z will rise", "z will fall", "it depends on the other terms too"], index=None, key=_k(iid, "pred"))
    st.plotly_chart(figs.neuron_figure(X0, W, B0, "relu", "all", hide={"p1", "p2", "z", "a", "w1", "w2", "b"}), key=_k(iid, "fig"))
    if pick and st.toggle("Reveal the wiring", key=_k(iid, "reveal")):
        st.plotly_chart(figs.neuron_figure(X0, W, B0, "relu"), key=_k(iid, "fig2"))
        st.info("A positive weight makes **its own contribution** w₁x₁ rise when x₁ rises. Whether the total z rises depends on every other term "
                "too - so a one-input prediction is only a first guess, not a finding.")
        state.mark_done(iid)


_FEATURES = {"x1": ("rise_cue (x₁)", "How strong the recent-rise cue is, rescaled onto [0, 1]."),
             "x2": ("corroboration_cue (x₂)", "How strongly a second, independent cue agrees, rescaled onto [0, 1].")}


def _features(config: dict, iid: str) -> None:
    f = st.selectbox("Inspect a feature", list(_FEATURES), index=None, format_func=lambda k: _FEATURES[k][0], key=_k(iid, "feature"), placeholder="Choose a feature")
    if f:
        i = 0 if f == "x1" else 1
        name, meaning = _FEATURES[f]
        c = st.columns(3)
        c[0].metric("Name", name); c[1].metric("Value in this example", f"{X0[i]:.2f}"); c[2].metric("Range", "[0, 1]")
        st.markdown(f"{meaning}  \nA **feature** is a number a model receives. These two are *illustrative, normalised teaching features* - not raw sensor readings and not derived from Aster's incident records.")
        if state.observe(iid, "feature", f) >= 2:
            state.mark_done(iid)


_TERMS = {"x1": "x₁ wire (weight w₁)", "x2": "x₂ wire (weight w₂)", "bias": "bias b", "all": "the whole neuron"}


def _wires(config: dict, iid: str) -> None:
    term = st.radio("Follow a wire", list(_TERMS), format_func=lambda k: _TERMS[k], index=None, key=_k(iid, "term"))
    sel = term or "all"
    n = m.m1_neuron()
    st.plotly_chart(figs.neuron_figure(X0, W, B0, "relu", sel), key=_k(iid, "fig"))
    p1, p2 = n["contributions"]
    parts = {"x1": f"({W[0]:g})({X0[0]:g}) = {p1:.2f}", "x2": f"({W[1]:g})({X0[1]:g}) = {p2:.2f}", "bias": f"b = {B0:g}"}
    f1 = f"**{parts['x1']}**" if sel == "x1" else parts["x1"]
    f2 = f"**{parts['x2']}**" if sel == "x2" else parts["x2"]
    f3 = f"**{parts['bias']}**" if sel == "bias" else parts["bias"]
    st.markdown(f'<div class="cc1-formula">z = {f1} + {f2} + {f3}</div>', unsafe_allow_html=True)
    if term:
        st.caption({"x1": "The first wire multiplies x₁ by its weight; the result is a positive contribution because both are positive.",
                    "x2": "A negative weight times a positive input is a negative contribution - the dashed wire marks a negative weight.",
                    "bias": "The bias is not multiplied by an input; it is added after the contributions are summed.",
                    "all": "Contributions are added, then the bias, giving z; the activation turns z into the neuron's output a."}[term])
        if state.observe(iid, "term", term) >= 3:
            state.mark_done(iid)


_SUM_STEPS = ["1 · the inputs", "2 · multiply by weights", "3 · add the contributions", "4 · add the bias", "5 · apply the activation"]


def _build_sum(config: dict, iid: str) -> None:
    step = st.select_slider("Build the calculation one piece at a time", options=_SUM_STEPS, value=_SUM_STEPS[0], key=_k(iid, "step"))
    i = _SUM_STEPS.index(step)
    n = m.m1_neuron()
    lines = ["z = w₁x₁ + w₂x₂ + b   and   a = φ(z)", f"inputs: x₁ = {X0[0]:g}, x₂ = {X0[1]:g}   weights: w₁ = {W[0]:g}, w₂ = {W[1]:g}   bias: b = {B0:g}"]
    st.latex(r"z = w_1x_1 + w_2x_2 + b,\qquad a = \varphi(z)")
    rows = [{"quantity": "x₁, x₂", "value": f"{X0[0]:g}, {X0[1]:g}", "sign meaning": "inputs are non-negative here"}]
    if i >= 1:
        rows += [{"quantity": "w₁ × x₁", "value": f"{n['contributions'][0]:.2f}", "sign meaning": "positive weight → positive contribution"},
                 {"quantity": "w₂ × x₂", "value": f"{n['contributions'][1]:.2f}", "sign meaning": "negative weight → negative contribution"}]
    if i >= 2:
        rows.append({"quantity": "weighted sum", "value": f"{n['weighted_sum']:.2f}", "sign meaning": "1.2 + (−0.3)"})
    if i >= 3:
        rows.append({"quantity": "pre-activation z", "value": f"{n['z']:.2f}", "sign meaning": "weighted sum + b"})
    if i >= 4:
        rows.append({"quantity": "activation a = ReLU(z)", "value": f"{n['a']:.2f}", "sign meaning": "z and a are different quantities"})
    ui.table(rows)
    st.caption("A weight of 0 would switch its input off; a larger |weight| scales the contribution up; the sign sets the contribution's sign for a non-negative input.")
    if i == 4:
        st.markdown("**Reading the output:** `a = 0.5` is just the number this neuron passes forward. It does not mean '50% confident' or any real-world probability.")
        state.mark_done(iid)


def _hand(config: dict, iid: str) -> None:
    ui.render_gate("m1_hand", iid, context=lambda card: st.plotly_chart(
        figs.neuron_figure(X0, W, B0, "relu", "all", hide={"p1", "p2", "z", "a"}), key=_k(iid, "fig")))


def _change_input(config: dict, iid: str) -> None:
    pick = st.radio("Predict first: if x₁ rises from 0.8 to 1.0 (w₁ = 1.5), the first contribution w₁x₁ will…", ["rise", "fall", "stay the same"], index=None, key=_k(iid, "pred"))
    x1 = st.slider("x₁ (rise cue)", 0.0, 1.0, 0.8, 0.05, key=_k(iid, "x1"))
    _reset_button(iid, "x1", 0.8)
    n = m.m1_neuron((x1, X0[1]))
    base = m.m1_neuron()
    st.plotly_chart(figs.neuron_figure((x1, X0[1]), W, B0, "relu", "x1"), key=_k(iid, "fig"))
    ui.table([{"quantity": "w₁ × x₁", "baseline (x₁ = 0.8)": base["contributions"][0], "now": n["contributions"][0]},
              {"quantity": "z", "baseline (x₁ = 0.8)": base["z"], "now": n["z"]}, {"quantity": "a = ReLU(z)", "baseline (x₁ = 0.8)": base["a"], "now": n["a"]}])
    st.caption("With a positive weight and x₂, b held fixed, raising x₁ raises w₁x₁ - and here z and a rise with it. In a bigger model, other terms change at the same time, so never generalise from one changed input.")
    count = state.observe(iid, "x1", round(x1, 2))
    if pick and count >= 3:
        state.mark_done(iid)


def _check(config: dict, iid: str) -> None:
    n = m.neuron((0.5, 0.4), (1.0, -2.0), 0.5, "relu")
    ui.render_gate("m1_check", iid, context=lambda card: st.plotly_chart(
        figs.neuron_figure((0.5, 0.4), (1.0, -2.0), 0.5, "relu", "all", hide={"p2", "z", "a"}), key=_k(iid, "fig")))


# ================================================================== Mission 2: bias and the decision line ==================================================================

def _bias_slider(iid: str, default: float = B0, key: str = "b") -> float:
    b = st.slider("Bias b (weights stay fixed at 1.5 and −0.5)", m.BIAS_RANGE[0], m.BIAS_RANGE[1], default, 0.1, key=_k(iid, key))
    _reset_button(iid, key, default, "Reset bias to −0.4")
    return b


def _side_by_side(config: dict, iid: str) -> None:
    st.markdown("Two neurons are identical - same inputs, same weights - except for the bias. **Predict:** which rows of the tables will differ?")
    b2 = st.select_slider("Bias of the second neuron", options=[-1.0, -0.4, 0.0, 0.5, 1.0], value=0.5, key=_k(iid, "b2"))
    n1, n2 = m.m1_neuron(b=B0), m.m1_neuron(b=b2)
    c = st.columns(2)
    for col, n, nm in ((c[0], n1, f"Neuron A (b = {B0:g})"), (c[1], n2, f"Neuron B (b = {b2:g})")):
        with col:
            st.markdown(f"**{nm}**")
            _trace_table(n)
    st.markdown(f"The contributions are **identical**; only z (and a) move, and z shifts by exactly the bias difference: {n2['z'] - n1['z']:+.2f} = {b2 - B0:+.2f}.")
    if state.observe(iid, "b2", b2) >= 2:
        state.mark_done(iid)


def _slider(config: dict, iid: str) -> None:
    b = _bias_slider(iid)
    n = m.m1_neuron(b=b)
    st.plotly_chart(figs.neuron_figure(X0, W, b, "relu", "bias"), key=_k(iid, "fig"))
    _trace_table(n)
    st.markdown(f"z = {n['weighted_sum']:.2f} + ({b:g}) = **{n['z']:.2f}**, so ReLU outputs **{n['a']:.2f}**.")
    if n["a"] == 0.0:
        st.caption("ReLU output 0 here means only that z ≤ 0 for this neuron - it is not, by itself, a universal 'negative class'.")
    if state.observe(iid, "b", round(b, 2)) >= 3:
        state.mark_done(iid)


def _line(config: dict, iid: str) -> None:
    b = _bias_slider(iid)
    pid = st.selectbox("Selected sample point", list(m.CANONICAL_POINTS), key=_k(iid, "pt"))
    x1, x2 = m.CANONICAL_POINTS[pid]
    z = W[0] * x1 + W[1] * x2 + b
    st.plotly_chart(figs.boundary_figure(W[0], W[1], b, selected=pid), key=_k(iid, "fig"))
    st.markdown(f'<div class="cc1-formula">{pid}: z = 1.5({x1:g}) + (−0.5)({x2:g}) + ({b:g}) = <b>{z:.2f}</b> → class <b>{m.linear_class(x1, x2, W[0], W[1], b)}</b> (class 1 when z ≥ 0)</div>', unsafe_allow_html=True)
    st.caption("Class labels here are a geometric demonstration convention (z ≥ 0), not a safety policy. Weights also decide the line's direction; the bias moves it.")
    if state.observe(iid, "b", round(b, 2)) >= 2:
        state.mark_done(iid)


_ALGEBRA = [
    ("Start: the zero-score locus", "1.5x₁ − 0.5x₂ + b = 0"),
    ("Move the x₁ and b terms to the right", "−0.5x₂ = −1.5x₁ − b"),
    ("Divide every term by −0.5 (signs flip)", "x₂ = 3x₁ + 2b"),
    ("Read slope and intercept", "slope = 3 (set by the weights), intercept = 2b (moves with the bias)"),
    ("Insert b = −0.4", "x₂ = 3x₁ − 0.8"),
]


def _algebra(config: dict, iid: str) -> None:
    labels = [a for a, _ in _ALGEBRA]
    step = st.select_slider("Rearrange the boundary step by step", options=labels, value=labels[0], key=_k(iid, "alg"))
    i = labels.index(step)
    for j in range(i + 1):
        a, eq = _ALGEBRA[j]
        st.markdown(f"{'**' if j == i else ''}{j + 1}. {a}:  `{eq}`{'**' if j == i else ''}")
    d = m.boundary(W[0], W[1], B0)
    st.plotly_chart(figs.boundary_figure(W[0], W[1], B0), key=_k(iid, "fig"))
    st.caption(f"Computed by the engine: slope {d['slope']:g}, intercept {d['intercept']:g}. If w₂ were 0 the line would be vertical (x₁ = −b/w₁), and if both weights were 0 there would be no line at all - the engine handles both without dividing by zero.")
    if i == len(_ALGEBRA) - 1:
        state.mark_done(iid)


def _shift(config: dict, iid: str) -> None:
    def ctx(card):
        b = _bias_slider(iid, B0, "bcheck")
        st.plotly_chart(figs.boundary_figure(W[0], W[1], b), key=_k(iid, "fig"))
        st.caption("Use the slider to test your prediction. 'Weights unchanged' badge: w₁ = 1.5, w₂ = −0.5.")
    ui.render_gate("m2_shift", iid, context=ctx)


def _calc(config: dict, iid: str) -> None:
    ui.render_gate("m2_calc", iid, context=lambda card: st.markdown("Weights are fixed, so the weighted sum 1.5(0.8) + (−0.5)(0.6) is the same every time."))


def _diag(config: dict, iid: str) -> None:
    ui.render_gate("m2_diag", iid)


# ================================================================= Mission 3: the activation switchboard =================================================================

_FORMULA = {"identity": "φ(z) = z", "relu": "φ(z) = max(0, z)", "sigmoid": "φ(z) = 1 / (1 + e^(−z))", "tanh": "φ(z) = (e^z − e^(−z)) / (e^z + e^(−z))"}
_RANGE = {"identity": "unbounded", "relu": "[0, ∞)", "sigmoid": "(0, 1) - approached, never reached", "tanh": "(−1, 1) - approached, never reached"}


def _z_slider(iid: str, default: float = 1.0, key: str = "z", lo: float = -4.0, hi: float = 4.0) -> float:
    return st.slider("Pre-activation z", lo, hi, default, 0.5, key=_k(iid, key))


def _values_table(z: float) -> None:
    t = m.activation_table(z)
    ui.table([{"activation": n, "formula": _FORMULA[n], "φ(z)": t[n], "range": _RANGE[n]} for n in m.ACTIVATIONS])


def _same_z(config: dict, iid: str) -> None:
    pick = st.radio("Predict: one z goes into all four activations. Will the four outputs be…", ["the same", "all different", "some equal, some different"], index=None, key=_k(iid, "pred"))
    z = _z_slider(iid)
    t = m.activation_table(z)
    cols = st.columns(4)
    for col, n in zip(cols, m.ACTIVATIONS):
        col.metric(n, f"{t[n]:.4f}")
    st.plotly_chart(figs.activation_figure(z), key=_k(iid, "fig"))
    _values_table(z)
    if pick and state.observe(iid, "z", z) >= 2:
        state.mark_done(iid)


def _relu(config: dict, iid: str) -> None:
    z = _z_slider(iid)
    st.latex(r"\mathrm{ReLU}(z)=\max(0,z)")
    st.plotly_chart(figs.activation_figure(z, ("relu",)), key=_k(iid, "fig"))
    st.markdown(f"ReLU({z:g}) = **{m.activate('relu', z):g}**  - " + ("negative input → 0" if z < 0 else "zero stays zero (the kink)" if z == 0 else "positive input passes through unchanged"))
    state.observe(iid, "sign", "neg" if z < 0 else "zero" if z == 0 else "pos")
    if state.observed(iid, "sign") >= 3:
        state.mark_done(iid)


def _sigmoid(config: dict, iid: str) -> None:
    z = _z_slider(iid, 0.5)
    st.latex(r"\sigma(z)=\frac{1}{1+e^{-z}}")
    bd = m.sigmoid_breakdown(z)
    st.plotly_chart(figs.activation_figure(z, ("sigmoid",)), key=_k(iid, "fig"))
    st.markdown(f'<div class="cc1-formula">z = {z:g} → e^(−z) = {bd["exp_neg_z"]:.4f} → 1 + e^(−z) = {bd["denominator"]:.4f} → σ(z) = 1 / {bd["denominator"]:.4f} = <b>{bd["sigmoid"]:.6f}</b></div>', unsafe_allow_html=True)
    st.progress(min(max(bd["sigmoid"], 0.0), 1.0), text=f"output on the (0, 1) scale: {bd['sigmoid']:.3f}")
    st.caption("The output approaches 0 and 1 for large |z| but never equals them for finite z. A sigmoid output from hand-set weights is a bounded score, not automatically a calibrated probability.")
    state.observe(iid, "z", z)
    if z == 0.5:
        state.observe(iid, "half", True)
    if state.observed(iid, "z") >= 2 and state.observed(iid, "half") >= 1:
        state.mark_done(iid)


def _tanh_identity(config: dict, iid: str) -> None:
    fn = st.radio("Function", ["tanh", "identity"], horizontal=True, key=_k(iid, "fn"))
    z = _z_slider(iid, -1.0)
    st.plotly_chart(figs.activation_figure(z, (fn,)), key=_k(iid, "fig"))
    st.markdown(f"**{_FORMULA[fn]}** · range: {_RANGE[fn]} · {fn}({z:g}) = **{m.activate(fn, z):.4f}**")
    st.caption("tanh is signed and centred on zero (tanh(−z) = −tanh(z)); identity leaves z unchanged and is unbounded.")
    state.observe(iid, "fn", fn)
    if state.observed(iid, "fn") >= 2:
        state.mark_done(iid)


def _compare(config: dict, iid: str) -> None:
    def ctx(card):
        z = _z_slider(iid, -0.5, "zcheck")
        st.plotly_chart(figs.activation_figure(z), key=_k(iid, "fig"))
        _values_table(z)
    ui.render_gate("m3_compare", iid, context=ctx)


def _roles(config: dict, iid: str) -> None:
    ui.render_gate("m3_roles", iid, context=lambda card: _values_table(1.0))


def _score(config: dict, iid: str) -> None:
    ui.render_gate("m3_score", iid, context=lambda card: st.metric("A sigmoid output from hand-set weights", "0.62"))


def _reason(config: dict, iid: str) -> None:
    ui.render_gate("m3_reason", iid, context=lambda card: _values_table(1.0))


_VIEWS = {
    ("single_neuron", "predict"): _predict, ("single_neuron", "features"): _features, ("single_neuron", "wires"): _wires,
    ("single_neuron", "build_sum"): _build_sum, ("single_neuron", "hand"): _hand, ("single_neuron", "change_input"): _change_input,
    ("single_neuron", "check"): _check,
    ("bias_explorer", "side_by_side"): _side_by_side, ("bias_explorer", "slider"): _slider, ("bias_explorer", "line"): _line,
    ("bias_explorer", "algebra"): _algebra, ("bias_explorer", "calc"): _calc, ("bias_explorer", "shift"): _shift, ("bias_explorer", "diag"): _diag,
    ("activation_switchboard", "same_z"): _same_z, ("activation_switchboard", "relu"): _relu, ("activation_switchboard", "sigmoid"): _sigmoid,
    ("activation_switchboard", "tanh_identity"): _tanh_identity, ("activation_switchboard", "compare"): _compare,
    ("activation_switchboard", "roles"): _roles, ("activation_switchboard", "score"): _score, ("activation_switchboard", "reason"): _reason,
}
