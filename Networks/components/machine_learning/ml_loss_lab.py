"""Arc 12's loss-function lab (MLX-12.4) - MAE/MSE/Huber/BCE/categorical
CE, every value computed live from real arithmetic.

Modes via config["mode"]:
    "mae_mse"      - fixed actual/predicted arrays; shows per-point
                     absolute and squared errors and both means.
    "error_graph"  - error-vs-loss curve for MAE and MSE side by side.
    "huber"        - error slider + delta slider; live MAE/MSE/Huber
                     values and a comparison graph.
    "bce"          - fixed y=1 with a probability slider; live BCE
                     value and a full probability-vs-loss curve for
                     both y=0 and y=1.
    "categorical_ce" - a fixed one-hot true class + a probability
                     vector; shows why only the true class's
                     probability contributes.
    "compare"      - switch among MAE/MSE/Huber/BCE/CCE; the relevant
                     inputs and graph adapt to the chosen loss.

Config:
    instance_id: str
    mode: one of the above
    actual/predicted: [float,...]     ("mae_mse")
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st

_ERRS = [e / 10 for e in range(-60, 61)]
_PS = [p / 100 for p in range(1, 100)]


def _huber(e: float, delta: float) -> float:
    if abs(e) <= delta:
        return 0.5 * e ** 2
    return delta * (abs(e) - 0.5 * delta)


def _bce(y: int, p: float) -> float:
    p = min(max(p, 1e-9), 1 - 1e-9)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_loss_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_loss_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "mae_mse":
        return bool(state.get("viewed"))
    if mode == "error_graph":
        return bool(state.get("viewed"))
    if mode == "huber":
        return len(state.get("seen", set())) >= 3
    if mode == "bce":
        return len(state.get("seen", set())) >= 3
    if mode == "categorical_ce":
        return bool(state.get("viewed"))
    if mode == "compare":
        return len(state.get("seen", set())) >= 5
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "mae_mse")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "mae_mse":
        _render_mae_mse(instance_id, state, config)
    elif mode == "error_graph":
        _render_error_graph(instance_id, state, config)
    elif mode == "huber":
        _render_huber(instance_id, state, config)
    elif mode == "bce":
        _render_bce(instance_id, state, config)
    elif mode == "categorical_ce":
        _render_categorical_ce(instance_id, state, config)
    elif mode == "compare":
        _render_compare(instance_id, state, config)
    else:
        st.error(f"Unknown ml_loss_lab mode: '{mode}'")


def _render_mae_mse(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    actual = config.get("actual", [10, 20, 30])
    predicted = config.get("predicted", [12, 17, 33])
    abs_errs = [abs(a - p) for a, p in zip(actual, predicted)]
    sq_errs = [(a - p) ** 2 for a, p in zip(actual, predicted)]
    mae = sum(abs_errs) / len(actual)
    mse = sum(sq_errs) / len(actual)

    st.table([{"actual": a, "predicted": p, "|error|": e, "error²": s} for a, p, e, s in zip(actual, predicted, abs_errs, sq_errs)])
    st.markdown(f"**MAE** = ({' + '.join(str(e) for e in abs_errs)}) / {len(actual)} = {sum(abs_errs)}/{len(actual)} ≈ **{mae:.4f}**")
    st.markdown(f"**MSE** = ({' + '.join(str(e) for e in sq_errs)}) / {len(actual)} = {sum(sq_errs)}/{len(actual)} ≈ **{mse:.4f}**")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've computed real MAE and MSE from the same errors.")


def _render_error_graph(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=_ERRS, y=[abs(e) for e in _ERRS], mode="lines", name="MAE contribution (|e|)", line=dict(color="#4C9AFF")))
    fig.add_trace(go.Scatter(x=_ERRS, y=[e ** 2 for e in _ERRS], mode="lines", name="MSE contribution (e²)", line=dict(color="#E74C3C")))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="error (y - ŷ)", yaxis_title="loss contribution")
    st.plotly_chart(fig, width="stretch")
    st.table([{"error": e, "MAE contribution": abs(e), "MSE contribution": e ** 2} for e in [1, 2, 5]])
    st.caption("MSE grows much faster than MAE for large errors - it penalizes big mistakes disproportionately more.")
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've compared how MAE and MSE scale with error size.")


def _render_huber(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    c1, c2 = st.columns(2)
    e = c1.slider("error (e)", -6.0, 6.0, 2.0, step=0.1, key=f"{instance_id}_e")
    delta = c2.slider("delta (δ)", 0.1, 3.0, 1.0, step=0.1, key=f"{instance_id}_d")
    state["seen"].add((round(e), round(delta, 1)))

    mae_v, mse_v, huber_v = abs(e), e ** 2, _huber(e, delta)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=_ERRS, y=[abs(v) for v in _ERRS], mode="lines", name="MAE", line=dict(color="#4C9AFF")))
    fig.add_trace(go.Scatter(x=_ERRS, y=[v ** 2 for v in _ERRS], mode="lines", name="MSE", line=dict(color="#E74C3C")))
    fig.add_trace(go.Scatter(x=_ERRS, y=[_huber(v, delta) for v in _ERRS], mode="lines", name=f"Huber(δ={delta:.1f})", line=dict(color="#27AE60")))
    fig.add_trace(go.Scatter(x=[e], y=[huber_v], mode="markers", marker=dict(size=12, color="#F39C12"), name="current e"))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="error", yaxis_title="loss")
    st.plotly_chart(fig, width="stretch")

    c1, c2, c3 = st.columns(3)
    c1.metric("MAE(e)", f"{mae_v:.3f}")
    c2.metric("MSE(e)", f"{mse_v:.3f}")
    c3.metric("Huber(e)", f"{huber_v:.3f}")
    regime = "quadratic (|e|≤δ)" if abs(e) <= delta else "linear (|e|>δ)"
    st.caption(f"Currently in the {regime} regime of Huber loss.")

    if is_complete(instance_id):
        st.success("You've compared MAE, MSE, and Huber across several error/delta combinations.")


def _render_bce(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    y = st.radio("Actual class (y):", [1, 0], horizontal=True, key=f"{instance_id}_y")
    p = st.slider("Predicted probability p", 0.01, 0.99, 0.8, step=0.01, key=f"{instance_id}_p")
    state["seen"].add((y, round(p, 1)))

    loss = _bce(y, p)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=_PS, y=[_bce(1, pv) for pv in _PS], mode="lines", name="y=1", line=dict(color="#27AE60")))
    fig.add_trace(go.Scatter(x=_PS, y=[_bce(0, pv) for pv in _PS], mode="lines", name="y=0", line=dict(color="#E74C3C")))
    fig.add_trace(go.Scatter(x=[p], y=[loss], mode="markers", marker=dict(size=12, color="#F39C12"), name="current"))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="predicted probability p", yaxis_title="BCE loss")
    st.plotly_chart(fig, width="stretch")
    st.markdown(f"**L = -[y·log(p) + (1-y)·log(1-p)] = {loss:.4f}** (y={y}, p={p:.2f})")
    if (y == 1 and p < 0.3) or (y == 0 and p > 0.7):
        st.warning("Confidently WRONG prediction - loss is large, exactly as intended.")

    if is_complete(instance_id):
        st.success("You've explored BCE across confident-right, confident-wrong, and uncertain predictions.")


def _render_categorical_ce(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    class_names = config.get("class_names", ["unripe", "ripe", "overripe"])
    y_onehot = config.get("y_onehot", [1, 0, 0])
    p = config.get("p", [0.7, 0.2, 0.1])
    true_idx = y_onehot.index(1)
    loss = -math.log(p[true_idx])

    st.table([{"class": n, "y (one-hot)": y, "p": pv, "y·log(p)": round(y * math.log(max(pv, 1e-9)), 4)} for n, y, pv in zip(class_names, y_onehot, p)])
    st.markdown(f"**L = -Σ yᵢ·log(pᵢ) = -log(p[{class_names[true_idx]}]) = -log({p[true_idx]}) ≈ {loss:.4f}**")
    st.caption("Every term where y=0 contributes exactly 0 - only the true class's assigned probability affects the loss in this one-hot case.")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've computed categorical cross-entropy and seen why only the true class matters here.")


def _render_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    choice = st.radio("Loss:", ["MAE", "MSE", "Huber", "BCE", "Categorical CE"], horizontal=True, key=f"{instance_id}_pick")
    state["seen"].add(choice)

    if choice in ("MAE", "MSE"):
        e = st.slider("error", -6.0, 6.0, 2.0, step=0.1, key=f"{instance_id}_e1")
        val = abs(e) if choice == "MAE" else e ** 2
        fig = go.Figure(go.Scatter(x=_ERRS, y=[abs(v) if choice == "MAE" else v ** 2 for v in _ERRS], mode="lines"))
        fig.add_trace(go.Scatter(x=[e], y=[val], mode="markers", marker=dict(size=12, color="#E74C3C")))
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="error", yaxis_title=choice)
        st.plotly_chart(fig, width="stretch")
        st.metric(choice, f"{val:.3f}")
    elif choice == "Huber":
        _render_huber(instance_id, state, config)
        return
    elif choice == "BCE":
        _render_bce(instance_id, state, config)
        return
    else:
        _render_categorical_ce(instance_id, state, config)
        return

    if is_complete(instance_id):
        st.success("You've compared every loss covered in this investigation.")
