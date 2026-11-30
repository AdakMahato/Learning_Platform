"""Arc 12's forward-pass lab (MLX-12.5) - the signature visual
experience of the arc. A real 2-hidden-neuron, 1-output FreshCheck
network, every value computed live from the actual weights in config.

Modes via config["mode"]:
    "stepper"    - step through the forward pass one stage at a time
                   (inputs -> z1/z2 -> h1/h2 -> z3 -> yhat), formula +
                   substitution + result + interpretation at each step.
    "microscope" - pick a neuron, inspect its inputs/weights/
                   contributions/bias/pre-activation/activation.
    "matrix_form" - shows W1 (2x2), x (2x1), b1 (2x1) -> z1 (2x1) as
                   real matrices, click a row to see its scalar dot
                   product spelled out.
    "sensitivity" - change x1 or one weight, watch z1,h1,z2,h2,z3,yhat
                   recompute live.
    "practice"   - a second, different-numbers network; the learner
                   computes each stage before revealing it.

Config:
    instance_id: str
    mode: one of the above
    x1,x2: float
    w11,w12,b1,w21,w22,b2: float   (hidden layer)
    v1,v2,b3: float                 (output neuron)
    hidden_activation: "relu" (default)
    output_activation: "sigmoid" (default)
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st


def _relu(z: float) -> float:
    return max(0.0, z)


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def _forward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3):
    z1 = w11 * x1 + w12 * x2 + b1
    h1 = _relu(z1)
    z2 = w21 * x1 + w22 * x2 + b2
    h2 = _relu(z2)
    z3 = v1 * h1 + v2 * h2 + b3
    yhat = _sigmoid(z3)
    return z1, h1, z2, h2, z3, yhat


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_forward_pass_lab_instances", {})
    return all_instances.setdefault(instance_id, {"step": 0, "seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_forward_pass_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "stepper":
        return state.get("step", 0) >= 4
    if mode == "microscope":
        return len(state.get("seen", set())) >= 3
    if mode == "matrix_form":
        return bool(state.get("viewed"))
    if mode == "sensitivity":
        return len(state.get("seen", set())) >= 3
    if mode == "practice":
        return bool(state.get("revealed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "stepper")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "stepper":
        _render_stepper(instance_id, state, config)
    elif mode == "microscope":
        _render_microscope(instance_id, state, config)
    elif mode == "matrix_form":
        _render_matrix_form(instance_id, state, config)
    elif mode == "sensitivity":
        _render_sensitivity(instance_id, state, config)
    elif mode == "practice":
        _render_practice(instance_id, state, config)
    else:
        st.error(f"Unknown ml_forward_pass_lab mode: '{mode}'")


def _get_params(config):
    return (config.get("x1", 8), config.get("x2", 3), config.get("w11", 0.5), config.get("w12", -0.4),
            config.get("b1", 0.2), config.get("w21", -0.3), config.get("w22", 0.8), config.get("b2", -1),
            config.get("v1", 0.9), config.get("v2", -0.4), config.get("b3", -1))


_STEPS = ["Input", "Hidden neuron 1", "Hidden neuron 2", "Hidden representation", "Output neuron"]


def _render_stepper(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3 = _get_params(config)
    z1, h1, z2, h2, z3, yhat = _forward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3)

    step = state["step"]
    st.progress((step + 1) / 5)
    st.markdown(f"**Step {step+1}/5: {_STEPS[step]}**")

    if step == 0:
        st.markdown(f"x1 (sweetness) = {x1}, x2 (firmness) = {x2}")
        st.caption("These two numbers are about to flow through every connection in the network.")
    elif step == 1:
        st.markdown(f"z1 = w11·x1 + w12·x2 + b1 = {w11}({x1}) + ({w12})({x2}) + {b1}")
        st.markdown(f"= {w11*x1:.2f} + ({w12*x2:.2f}) + {b1} = **{z1:.2f}**")
        st.markdown(f"h1 = ReLU(z1) = ReLU({z1:.2f}) = **{h1:.2f}**")
    elif step == 2:
        st.markdown(f"z2 = w21·x1 + w22·x2 + b2 = {w21}({x1}) + {w22}({x2}) + {b2}")
        st.markdown(f"= {w21*x1:.2f} + {w22*x2:.2f} + {b2} = **{z2:.2f}**")
        st.markdown(f"h2 = ReLU(z2) = ReLU({z2:.2f}) = **{h2:.2f}**")
    elif step == 3:
        st.markdown(f"Original input: [{x1}, {x2}]  →  Hidden representation: [{h1:.2f}, {h2:.2f}]")
        st.caption("The hidden layer has transformed the raw input into a learned intermediate representation.")
    elif step == 4:
        st.markdown(f"z3 = v1·h1 + v2·h2 + b3 = {v1}({h1:.2f}) + ({v2})({h2:.2f}) + {b3}")
        st.markdown(f"= {v1*h1:.2f} + ({v2*h2:.2f}) + {b3} = **{z3:.2f}**")
        st.markdown(f"ŷ = sigmoid(z3) = sigmoid({z3:.2f}) ≈ **{yhat:.4f}**")
        st.caption(f"FreshCheck's estimated probability this fruit is ripe: {yhat:.1%}.")

    c1, c2 = st.columns(2)
    if c1.button("← Back", key=f"{instance_id}_back", disabled=step == 0):
        state["step"] = max(0, step - 1)
        st.rerun()
    if c2.button("Next step →", key=f"{instance_id}_next", disabled=step >= 4):
        state["step"] = min(4, step + 1)
        st.rerun()

    if is_complete(instance_id):
        st.success(f"Full forward pass complete: ŷ ≈ {yhat:.4f}.")


def _render_microscope(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3 = _get_params(config)
    z1, h1, z2, h2, z3, yhat = _forward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3)

    neuron = st.selectbox("Neuron:", ["Hidden 1", "Hidden 2", "Output"], key=f"{instance_id}_pick")
    state["seen"].add(neuron)

    if neuron == "Hidden 1":
        st.table([{"input": "x1", "value": x1, "weight": w11, "contribution": round(w11*x1, 3)},
                  {"input": "x2", "value": x2, "weight": w12, "contribution": round(w12*x2, 3)}])
        st.metric("bias b1", b1)
        st.metric("pre-activation z1", round(z1, 3))
        st.metric("activation h1 = ReLU(z1)", round(h1, 3))
    elif neuron == "Hidden 2":
        st.table([{"input": "x1", "value": x1, "weight": w21, "contribution": round(w21*x1, 3)},
                  {"input": "x2", "value": x2, "weight": w22, "contribution": round(w22*x2, 3)}])
        st.metric("bias b2", b2)
        st.metric("pre-activation z2", round(z2, 3))
        st.metric("activation h2 = ReLU(z2)", round(h2, 3))
    else:
        st.table([{"input": "h1", "value": round(h1, 3), "weight": v1, "contribution": round(v1*h1, 3)},
                  {"input": "h2", "value": round(h2, 3), "weight": v2, "contribution": round(v2*h2, 3)}])
        st.metric("bias b3", b3)
        st.metric("pre-activation z3", round(z3, 3))
        st.metric("activation ŷ = sigmoid(z3)", round(yhat, 4))

    if is_complete(instance_id):
        st.success("You've inspected every neuron's inputs, weights, contributions, bias, and activation.")


def _render_matrix_form(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3 = _get_params(config)
    W1 = np.array([[w11, w12], [w21, w22]])
    x = np.array([[x1], [x2]])
    b1v = np.array([[b1], [b2]])
    z1v = W1 @ x + b1v

    st.latex(r"W^{(1)} = \begin{bmatrix} %.2f & %.2f \\ %.2f & %.2f \end{bmatrix} \quad (2\times 2)" % (w11, w12, w21, w22))
    st.latex(r"x = \begin{bmatrix} %.0f \\ %.0f \end{bmatrix} \quad (2\times 1) \qquad b^{(1)} = \begin{bmatrix} %.2f \\ %.2f \end{bmatrix} \quad (2\times 1)" % (x1, x2, b1, b2))
    st.latex(r"z^{(1)} = W^{(1)}x + b^{(1)} = \begin{bmatrix} %.2f \\ %.2f \end{bmatrix}" % (z1v[0, 0], z1v[1, 0]))

    row = st.radio("Inspect a row of z^(1):", ["row 1 (z1)", "row 2 (z2)"], key=f"{instance_id}_row")
    if row.startswith("row 1"):
        st.markdown(f"z1 = ({w11})({x1}) + ({w12})({x2}) + {b1} = {z1v[0,0]:.2f}")
    else:
        st.markdown(f"z2 = ({w21})({x1}) + ({w22})({x2}) + {b2} = {z1v[1,0]:.2f}")

    st.caption("This is the exact same arithmetic as the scalar version - matrix notation just writes both neurons' equations at once.")
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've connected scalar forward-pass arithmetic to its matrix form.")


def _render_sensitivity(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3 = _get_params(config)

    c1, c2 = st.columns(2)
    x1_live = c1.slider("x1 (sweetness)", 0.0, 10.0, float(x1), step=0.5, key=f"{instance_id}_x1")
    w11_live = c2.slider("w11", -2.0, 2.0, float(w11), step=0.1, key=f"{instance_id}_w11")
    state["seen"].add((x1_live, w11_live))

    z1, h1, z2, h2, z3, yhat = _forward(x1_live, x2, w11_live, w12, b1, w21, w22, b2, v1, v2, b3)
    st.table([{"z1": round(z1, 3), "h1": round(h1, 3), "z2": round(z2, 3), "h2": round(h2, 3), "z3": round(z3, 3), "ŷ": round(yhat, 4)}])
    st.caption("Changing x1 or w11 only directly changes z1 - but its effects ripple downstream through h1, z3, and ŷ.")

    if is_complete(instance_id):
        st.success("You've watched a change ripple through the whole forward pass.")


def _render_practice(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3 = _get_params(config)
    z1, h1, z2, h2, z3, yhat = _forward(x1, x2, w11, w12, b1, w21, w22, b2, v1, v2, b3)

    st.markdown(f"Network: x1={x1}, x2={x2}, w11={w11}, w12={w12}, b1={b1}, w21={w21}, w22={w22}, b2={b2}, v1={v1}, v2={v2}, b3={b3}")
    st.markdown("Compute z1, h1, z2, h2, z3, and ŷ yourself, then reveal.")

    if st.button("Reveal answer", key=f"{instance_id}_reveal"):
        state["revealed"] = True
        st.rerun()

    if state.get("revealed"):
        st.table([{"z1": round(z1, 3), "h1": round(h1, 3), "z2": round(z2, 3), "h2": round(h2, 3), "z3": round(z3, 3), "ŷ": round(yhat, 4)}])

    if is_complete(instance_id):
        st.success("You've completed an independent forward-pass calculation.")
