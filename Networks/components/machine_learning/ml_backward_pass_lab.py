"""Arc 12's backward-pass lab (MLX-12.6) - the deepest mathematical
component in the course. Reuses the exact FreshCheck network from
ml_forward_pass_lab and computes every gradient live via real chain-
rule arithmetic, cross-checked against finite differences.

Modes via config["mode"]:
    "finite_difference" - loss(w+δ) vs loss(w-δ) central-difference
                          slope estimate vs the analytic gradient.
    "chain_rule"        - forward computational graph, then reversed,
                          with the chain-rule product spelled out.
    "backward_table"    - full parameter-by-parameter gradient table
                          (v1,v2,b3,w11,w12,b1,w21,w22,b2), each
                          expandable into its derivation.
    "gradient_flow"     - animated-feeling LOSS -> output -> hidden ->
                          parameter gradient flow, one stage at a time.
    "update"            - gradient-descent update visualizer:
                          w_new = w_old - eta*grad, live eta slider.
    "sign_practice"     - given a gradient sign, learner predicts the
                          parameter's update direction.
    "practice"          - a second, smaller one-hidden-neuron network;
                          learner computes forward, loss, gradients,
                          and one update before revealing.

Config:
    instance_id: str
    mode: one of the above
    x1,x2,w11,w12,b1,w21,w22,b2,v1,v2,b3: float (FreshCheck network)
    y: int (true label, default 1)
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st


def _relu(z): return max(0.0, z)
def _drelu(z): return 1.0 if z > 0 else 0.0
def _sigmoid(z): return 1.0 / (1.0 + math.exp(-z))


def _forward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3):
    z1 = w11*x1 + w12*x2 + b1
    h1 = _relu(z1)
    z2 = w21*x1 + w22*x2 + b2
    h2 = _relu(z2)
    z3 = v1*h1 + v2*h2 + b3
    yhat = _sigmoid(z3)
    return z1, h1, z2, h2, z3, yhat


def _backward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y):
    z1, h1, z2, h2, z3, yhat = _forward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3)
    dLdz3 = yhat - y
    dLdv1, dLdv2, dLdb3 = dLdz3*h1, dLdz3*h2, dLdz3
    dLdh1, dLdh2 = dLdz3*v1, dLdz3*v2
    dLdz1, dLdz2 = dLdh1*_drelu(z1), dLdh2*_drelu(z2)
    dLdw11, dLdw12, dLdb1 = dLdz1*x1, dLdz1*x2, dLdz1
    dLdw21, dLdw22, dLdb2 = dLdz2*x1, dLdz2*x2, dLdz2
    return dict(z1=z1, h1=h1, z2=z2, h2=h2, z3=z3, yhat=yhat,
                dLdz3=dLdz3, dLdv1=dLdv1, dLdv2=dLdv2, dLdb3=dLdb3,
                dLdh1=dLdh1, dLdh2=dLdh2, dLdz1=dLdz1, dLdz2=dLdz2,
                dLdw11=dLdw11, dLdw12=dLdw12, dLdb1=dLdb1,
                dLdw21=dLdw21, dLdw22=dLdw22, dLdb2=dLdb2)


def _loss_for(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y):
    _, _, _, _, _, yhat = _forward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3)
    yhat = min(max(yhat, 1e-9), 1 - 1e-9)
    return -(y*math.log(yhat) + (1-y)*math.log(1-yhat))


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_backward_pass_lab_instances", {})
    return all_instances.setdefault(instance_id, {"expanded": set(), "step": 0})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_backward_pass_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "finite_difference":
        return bool(state.get("viewed"))
    if mode == "chain_rule":
        return bool(state.get("viewed"))
    if mode == "backward_table":
        return len(state.get("expanded", set())) >= 3
    if mode == "gradient_flow":
        return state.get("step", 0) >= 2
    if mode == "update":
        return bool(state.get("viewed"))
    if mode == "sign_practice":
        return len(state.get("expanded", set())) >= 3
    if mode == "practice":
        return bool(state.get("revealed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "backward_table")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "finite_difference":
        _render_finite_difference(instance_id, state, config)
    elif mode == "chain_rule":
        _render_chain_rule(instance_id, state, config)
    elif mode == "backward_table":
        _render_backward_table(instance_id, state, config)
    elif mode == "gradient_flow":
        _render_gradient_flow(instance_id, state, config)
    elif mode == "update":
        _render_update(instance_id, state, config)
    elif mode == "sign_practice":
        _render_sign_practice(instance_id, state, config)
    elif mode == "practice":
        _render_practice(instance_id, state, config)
    else:
        st.error(f"Unknown ml_backward_pass_lab mode: '{mode}'")


def _get_params(config):
    return (config.get("x1", 8), config.get("x2", 3), config.get("w11", 0.5), config.get("w12", -0.4),
            config.get("b1", 0.2), config.get("w21", -0.3), config.get("w22", 0.8), config.get("b2", -1),
            config.get("v1", 0.9), config.get("v2", -0.4), config.get("b3", -1), config.get("y", 1))


def _render_finite_difference(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y = _get_params(config)
    g = _backward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y)

    delta = st.select_slider("δ (finite-difference step)", options=[0.1, 0.01, 0.001, 0.0001, 0.00001], value=0.001, key=f"{instance_id}_delta")
    loss_plus = _loss_for(x1, x2, w11+delta, w12, b1, w21, w22, b2, v1, v2, b3, y)
    loss_minus = _loss_for(x1, x2, w11-delta, w12, b1, w21, w22, b2, v1, v2, b3, y)
    fd = (loss_plus - loss_minus) / (2*delta)

    st.markdown(f"loss(w11+δ) = {loss_plus:.6f},  loss(w11-δ) = {loss_minus:.6f}")
    st.markdown(f"**finite-difference slope ≈ (loss(w11+δ) - loss(w11-δ)) / (2δ) ≈ {fd:.6f}**")
    st.metric("Analytic dL/dw11 (chain rule)", f"{g['dLdw11']:.6f}")
    st.caption(f"Difference: {abs(fd - g['dLdw11']):.2e} - the finite-difference estimate confirms the analytic chain-rule gradient.")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've verified the analytic gradient against a finite-difference check.")


def _render_chain_rule(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y = _get_params(config)
    g = _backward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y)

    direction = st.radio("Direction:", ["Forward (compute)", "Backward (differentiate)"], horizontal=True, key=f"{instance_id}_dir")
    fig = go.Figure()
    nodes = ["w11", "z1", "h1", "z3", "ŷ", "Loss"]
    xs = [0, 1, 2, 3, 4, 5]
    fig.add_trace(go.Scatter(x=xs, y=[0]*6, mode="markers+text", text=nodes, textposition="top center", marker=dict(size=16, color="#4C9AFF")))
    if direction.startswith("Forward"):
        for i in range(5):
            fig.add_annotation(x=xs[i]+0.5, y=0, ax=xs[i], ay=0, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=2, arrowcolor="#4C9AFF")
    else:
        for i in range(5, 0, -1):
            fig.add_annotation(x=xs[i-1]+0.05, y=0, ax=xs[i]-0.05, ay=0, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=2, arrowcolor="#E74C3C")
    fig.update_layout(height=220, margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(visible=False), yaxis=dict(visible=False))
    st.plotly_chart(fig, width="stretch")

    if direction.startswith("Backward"):
        st.markdown("**dL/dw11 = dL/dŷ × dŷ/dz3 × dz3/dh1 × dh1/dz1 × dz1/dw11**")
        st.markdown(
            f"= (loss slope) × (sigmoid slope) × (v1) × (ReLU slope) × (x1) "
            f"= chained down to **{g['dLdw11']:.4f}**"
        )
        st.caption("Each arrow contributes one local derivative; the chain rule multiplies them together to reach a distant parameter.")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've traced the computational graph forward and the chain rule backward.")


_PARAM_ORDER = ["v1", "v2", "b3", "w11", "w12", "b1", "w21", "w22", "b2"]
_PARAM_LOCAL = {
    "v1": ("h1", "dL/dv1 = dL/dz3 × h1"), "v2": ("h2", "dL/dv2 = dL/dz3 × h2"), "b3": ("1", "dL/db3 = dL/dz3 × 1"),
    "w11": ("x1", "dL/dw11 = dL/dz1 × x1"), "w12": ("x2", "dL/dw12 = dL/dz1 × x2"), "b1": ("1", "dL/db1 = dL/dz1 × 1"),
    "w21": ("x1", "dL/dw21 = dL/dz2 × x1"), "w22": ("x2", "dL/dw22 = dL/dz2 × x2"), "b2": ("1", "dL/db2 = dL/dz2 × 1"),
}


def _render_backward_table(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y = _get_params(config)
    g = _backward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y)
    values = dict(v1=v1, v2=v2, b3=b3, w11=w11, w12=w12, b1=b1, w21=w21, w22=w22, b2=b2)
    upstream = dict(v1=g["dLdz3"], v2=g["dLdz3"], b3=g["dLdz3"], w11=g["dLdz1"], w12=g["dLdz1"], b1=g["dLdz1"], w21=g["dLdz2"], w22=g["dLdz2"], b2=g["dLdz2"])
    final = {p: g[f"dLd{p}"] for p in _PARAM_ORDER}

    st.table([{"parameter": p, "value": values[p], "upstream gradient": round(upstream[p], 5), "final gradient": round(final[p], 5)} for p in _PARAM_ORDER])

    pick = st.selectbox("Expand full derivation for:", _PARAM_ORDER, key=f"{instance_id}_pick")
    state["expanded"].add(pick)
    local_var, formula = _PARAM_LOCAL[pick]
    st.markdown(f"**{formula}** = {upstream[pick]:.5f} × {local_var if local_var != '1' else '1'} = **{final[pick]:.5f}**")
    if pick in ("w21", "w22", "b2"):
        st.caption("z2 = -1 < 0, so ReLU'(z2) = 0 here - this gradient is exactly zero for THIS example, not because the neuron is permanently useless.")

    if is_complete(instance_id):
        st.success("You've expanded the full derivation for multiple parameters.")


def _render_gradient_flow(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y = _get_params(config)
    g = _backward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y)

    step = state["step"]
    st.progress((step+1)/3)
    if step == 0:
        st.markdown(f"**LOSS → output gradient:** dL/dz3 = ŷ - y = {g['yhat']:.4f} - {y} = **{g['dLdz3']:.4f}**")
    elif step == 1:
        st.markdown(f"**output gradient → hidden gradients:** dL/dh1 = dL/dz3 × v1 = {g['dLdz3']:.4f} × {v1} = **{g['dLdh1']:.4f}**")
        st.markdown(f"dL/dh2 = dL/dz3 × v2 = {g['dLdz3']:.4f} × {v2} = **{g['dLdh2']:.4f}**")
    else:
        st.markdown(f"**hidden gradients → parameter gradients:** dL/dw11 = dL/dz1 × x1 = {g['dLdz1']:.4f} × {x1} = **{g['dLdw11']:.4f}**")
        st.markdown(f"dL/dw21 = dL/dz2 × x1 = {g['dLdz2']:.4f} × {x1} = **{g['dLdw21']:.4f}**")

    if st.button("Next →", key=f"{instance_id}_next", disabled=step >= 2):
        state["step"] = min(2, step+1)
        st.rerun()

    if is_complete(instance_id):
        st.success("You've followed the gradient flow from loss down to individual parameters.")


def _render_update(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y = _get_params(config)
    g = _backward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3, y)

    eta = st.slider("learning rate (η)", 0.001, 1.0, 0.1, step=0.001, key=f"{instance_id}_eta")
    w_old = w11
    grad = g["dLdw11"]
    w_new = w_old - eta*grad

    st.markdown(f"**w_new = w_old - η·(dL/dw) = {w_old} - {eta}×({grad:.4f}) = {w_old} - ({eta*grad:.4f}) = {w_new:.5f}**")
    fig = go.Figure(go.Bar(x=["w_old", "w_new"], y=[w_old, w_new], marker_color=["#B0BEC5", "#4C9AFF"]))
    fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"The gradient is negative, so subtracting η×gradient INCREASES w11 - moving it in the direction that reduces loss.")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've calculated a real gradient-descent parameter update.")


_SIGN_CASES = [
    {"gradient": 1.2, "label": "positive gradient"},
    {"gradient": -0.8, "label": "negative gradient"},
    {"gradient": 0.0, "label": "zero gradient"},
]


def _render_sign_practice(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    for i, case in enumerate(_SIGN_CASES):
        with st.container(border=True):
            st.markdown(f"**Case {i+1}: {case['label']} ({case['gradient']})**")
            choice = st.radio("Parameter should move:", ["up (increase)", "down (decrease)", "stay approximately unchanged"], key=f"{instance_id}_{i}", horizontal=True)
            if st.button("Check", key=f"{instance_id}_check{i}"):
                state["expanded"].add(i)
                st.rerun()
            if i in state["expanded"]:
                if case["gradient"] > 0:
                    correct = "down (decrease)"
                elif case["gradient"] < 0:
                    correct = "up (increase)"
                else:
                    correct = "stay approximately unchanged"
                if choice == correct:
                    st.success(f"Correct - w_new = w_old - η×gradient moves {correct}.")
                else:
                    st.error(f"Not quite - with this gradient, w_new = w_old - η×gradient moves {correct}.")

    if is_complete(instance_id):
        st.success("You've practiced reading gradient sign into update direction.")


def _render_practice(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x = config.get("px", 4)
    w = config.get("pw", 0.6)
    b = config.get("pb", -1.0)
    y = config.get("py", 1)
    eta = config.get("peta", 0.1)

    z = w*x + b
    h = _relu(z)
    yhat = _sigmoid(h)
    yhat_c = min(max(yhat, 1e-9), 1-1e-9)
    loss = -(y*math.log(yhat_c) + (1-y)*math.log(1-yhat_c))
    dLdyhat_z = yhat - y  # treating h as the pre-sigmoid score here (single neuron -> sigmoid)
    dLdh = dLdyhat_z
    dLdz = dLdh * _drelu(z)
    dLdw = dLdz * x
    w_new = w - eta*dLdw

    st.markdown(f"One-neuron network: x={x}, w={w}, b={b}, y={y}, η={eta}. Compute z, h=ReLU(z), ŷ=sigmoid(h), loss, dL/dw, and w_new yourself.")
    if st.button("Reveal full solution", key=f"{instance_id}_reveal"):
        state["revealed"] = True
        st.rerun()
    if state.get("revealed"):
        st.table([{"z": round(z,4), "h": round(h,4), "ŷ": round(yhat,4), "loss": round(loss,4), "dL/dw": round(dLdw,4), "w_new": round(w_new,4)}])

    if is_complete(instance_id):
        st.success("You've completed an independent full forward+backward+update calculation.")
