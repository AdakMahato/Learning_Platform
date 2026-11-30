"""Arc 12's activation-function lab (MLX-12.2, reused in 12.3/12.7) -
every curve, derivative, and softmax number below is computed live via
plain math (no eval), so "sigmoid(2)≈0.8808" is a real evaluation, not
a transcribed constant.

Modes via config["mode"]:
    "curve"    - one activation's formula, graph, and derivative
                 overlay, with a live z slider.
    "compare"  - switch among Step/Sigmoid/Tanh/ReLU/Leaky ReLU; shows
                 formula, graph, range, derivative, and a plain-language
                 hidden/output-layer suitability note for each.
    "softmax_intro" - the fixed apple/banana/orange worked example,
                 fully substituted.
    "softmax_interactive" - three live logit sliders; probabilities
                 recompute in real time, redistributing across classes.
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st

_ZS = [z / 10 for z in range(-60, 61)]


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def _dsigmoid(z: float) -> float:
    s = _sigmoid(z)
    return s * (1 - s)


def _tanh(z: float) -> float:
    return math.tanh(z)


def _dtanh(z: float) -> float:
    return 1 - math.tanh(z) ** 2


def _relu(z: float) -> float:
    return max(0.0, z)


def _drelu(z: float) -> float:
    return 1.0 if z > 0 else 0.0


def _leaky_relu(z: float, alpha: float = 0.01) -> float:
    return z if z > 0 else alpha * z


def _dleaky_relu(z: float, alpha: float = 0.01) -> float:
    return 1.0 if z > 0 else alpha


def _step(z: float) -> float:
    return 1.0 if z >= 0 else 0.0


_FUNCS = {
    "Step": (_step, None, "Hard threshold at 0.", "{0,1}"),
    "Sigmoid": (_sigmoid, _dsigmoid, "1/(1+e^-z)", "(0,1)"),
    "Tanh": (_tanh, _dtanh, "(e^z-e^-z)/(e^z+e^-z)", "(-1,1)"),
    "ReLU": (_relu, _drelu, "max(0,z)", "[0,∞)"),
    "Leaky ReLU": (_leaky_relu, _dleaky_relu, "z if z>0 else 0.01z", "(-∞,∞)"),
}

_NOTES = {
    "Step": ("Not used in practice for gradient-based learning - derivative is 0 almost everywhere and undefined at z=0.", "N/A - blocks gradient flow entirely."),
    "Sigmoid": ("Common for a BINARY output layer (produces a 0-1 probability).", "Can saturate in hidden layers, shrinking gradients."),
    "Tanh": ("Zero-centered, sometimes used in hidden layers.", "Still saturates for large |z|, like sigmoid."),
    "ReLU": ("Very common in HIDDEN layers - simple, non-saturating for z>0.", "'Dead' units possible when z stays negative."),
    "Leaky ReLU": ("Hidden layers, when dead ReLU units are a concern.", "Small negative slope is an extra hyperparameter (α)."),
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_activation_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_activation_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "curve":
        return len(state.get("seen", set())) >= 3
    if mode == "compare":
        return len(state.get("seen", set())) >= state.get("_n", 5)
    if mode == "softmax_intro":
        return bool(state.get("viewed"))
    if mode == "softmax_interactive":
        return len(state.get("seen", set())) >= 3
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "curve")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "curve":
        _render_curve(instance_id, state, config)
    elif mode == "compare":
        _render_compare(instance_id, state, config)
    elif mode == "softmax_intro":
        _render_softmax_intro(instance_id, state, config)
    elif mode == "softmax_interactive":
        _render_softmax_interactive(instance_id, state, config)
    else:
        st.error(f"Unknown ml_activation_lab mode: '{mode}'")


def _render_curve(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    which = config.get("which", "Sigmoid")
    fn, dfn, formula, rng = _FUNCS[which]

    z = st.slider("z", -6.0, 6.0, 0.0, step=0.1, key=f"{instance_id}_z")
    state["seen"].add(round(z))
    val = fn(z)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=_ZS, y=[fn(v) for v in _ZS], mode="lines", name=which, line=dict(color="#4C9AFF")))
    if dfn:
        fig.add_trace(go.Scatter(x=_ZS, y=[dfn(v) for v in _ZS], mode="lines", name=f"{which}'(z)", line=dict(color="#F39C12", dash="dot")))
    fig.add_trace(go.Scatter(x=[z], y=[val], mode="markers", marker=dict(size=12, color="#E74C3C"), name=f"z={z:.1f}"))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="z", yaxis_title="f(z)")
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    c1.metric(f"{which}({z:.1f})", f"{val:.4f}")
    if dfn:
        c2.metric(f"{which}'({z:.1f})", f"{dfn(z):.4f}")
    st.caption(f"Formula: {formula}. Range: {rng}.")

    if is_complete(instance_id):
        st.success(f"You've explored {which} and its derivative across several inputs.")


def _render_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    state["_n"] = len(_FUNCS)
    which = st.radio("Activation:", list(_FUNCS.keys()), horizontal=True, key=f"{instance_id}_pick")
    state["seen"].add(which)
    fn, dfn, formula, rng = _FUNCS[which]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=_ZS, y=[fn(v) for v in _ZS], mode="lines", name=which, line=dict(color="#4C9AFF")))
    if dfn:
        fig.add_trace(go.Scatter(x=_ZS, y=[dfn(v) for v in _ZS], mode="lines", name=f"{which}'(z)", line=dict(color="#F39C12", dash="dot")))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="z", yaxis_title="f(z)")
    st.plotly_chart(fig, width="stretch")

    role, limitation = _NOTES[which]
    st.markdown(f"**Formula:** `{formula}`  **Range:** {rng}")
    st.markdown(f"**Common role:** {role}")
    st.markdown(f"**Main limitation:** {limitation}")

    if is_complete(instance_id):
        st.success("You've compared every activation's formula, graph, derivative, role, and limitation.")


def _softmax(logits: list[float]) -> tuple[list[float], list[float], float]:
    exps = [math.exp(v) for v in logits]
    denom = sum(exps)
    probs = [e / denom for e in exps]
    return exps, probs, denom


def _render_softmax_intro(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    names = config.get("names", ["apple", "banana", "orange"])
    logits = config.get("logits", [2.0, 1.0, 0.1])
    exps, probs, denom = _softmax(logits)

    st.markdown("**logits:** " + ", ".join(f"{n}={v}" for n, v in zip(names, logits)))
    st.markdown("**exponentials:** " + ", ".join(f"e^{v}={e:.4f}" for v, e in zip(logits, exps)))
    st.markdown(f"**denominator:** {' + '.join(f'{e:.4f}' for e in exps)} = {denom:.4f}")
    for n, e, p in zip(names, exps, probs):
        st.markdown(f"softmax({n}) = {e:.4f} / {denom:.4f} = **{p:.4f}**")
    st.metric("Sum of probabilities", f"{sum(probs):.4f}")

    fig = go.Figure(go.Bar(x=names, y=probs, marker_color="#4C9AFF"))
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="probability")
    st.plotly_chart(fig, width="stretch")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've computed a real softmax distribution end to end.")


def _render_softmax_interactive(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    names = config.get("names", ["unripe", "ripe", "overripe"])
    cols = st.columns(3)
    logits = []
    for i, (col, name) in enumerate(zip(cols, names)):
        with col:
            v = st.slider(f"logit ({name})", -5.0, 5.0, 0.0, step=0.1, key=f"{instance_id}_l{i}")
            logits.append(v)
    state["seen"].add(tuple(round(v) for v in logits))

    exps, probs, denom = _softmax(logits)
    st.table([{"class": n, "logit": round(l, 2), "exp(logit)": round(e, 4), "probability": round(p, 4)} for n, l, e, p in zip(names, logits, exps, probs)])

    fig = go.Figure(go.Bar(x=names, y=probs, marker_color="#27AE60"))
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="probability", yaxis_range=[0, 1])
    st.plotly_chart(fig, width="stretch")
    st.caption("Raising one logit redistributes probability away from every other class - all probabilities depend on all logits, not just their own.")

    if is_complete(instance_id):
        st.success("You've watched softmax redistribute probability as logits change.")
