"""ML-012 "Too Simple, Too Complicated": one fixed scatter of data
points, shown with three candidate fitted curves (a straight line, a
smooth curve, and a curve wiggling through every single point) - the
learner labels each as underfitting, a good fit, or overfitting, and
gets immediate, specific feedback either way.

The data and all three curves are fixed and precomputed - nothing here
is a real trained model - chosen specifically to make each of the
three regimes visually obvious: A is visibly straight against visibly
curved data, B tracks the curve smoothly, C visibly kinks at every
single data point.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_DATA_X = [1, 2, 3, 4, 5, 6, 7, 8]
_DATA_Y = [5.2, 7.5, 8.9, 10.1, 11.5, 12.0, 13.4, 13.6]

_FINE_X = [i * 0.2 for i in range(5, 41)]  # 1.0..8.0

_MODEL_A_Y = [5.0 + 1.1 * x for x in _FINE_X]          # straight line - underfit
_MODEL_B_Y = [2.0 + 3.8 * (x ** 0.5) for x in _FINE_X]  # smooth curve - good fit


def _model_c_y() -> list[float]:
    # Piecewise-linear straight through every real data point exactly -
    # visibly kinked at each one, unlike Model B's smooth curve.
    ys = []
    for x in _FINE_X:
        for i in range(len(_DATA_X) - 1):
            if _DATA_X[i] <= x <= _DATA_X[i + 1]:
                t = (x - _DATA_X[i]) / (_DATA_X[i + 1] - _DATA_X[i])
                ys.append(_DATA_Y[i] + t * (_DATA_Y[i + 1] - _DATA_Y[i]))
                break
        else:
            ys.append(_DATA_Y[-1] if x >= _DATA_X[-1] else _DATA_Y[0])
    return ys


_MODELS = {
    "A": {"label": "Model A", "y": _MODEL_A_Y, "correct": "Underfitting", "color": "#FF6B6B"},
    "B": {"label": "Model B", "y": _MODEL_B_Y, "correct": "Good Fit", "color": "#2ECC71"},
    "C": {"label": "Model C", "y": _model_c_y(), "correct": "Overfitting", "color": "#9B59B6"},
}

_OPTIONS = ["Underfitting", "Good Fit", "Overfitting"]

_FEEDBACK = {
    "A": "Model A is a straight line, but the data clearly curves - it misses the pattern everywhere, even on the training points. That's underfitting: too simple for the data.",
    "B": "Model B follows the curve the data actually shows, without chasing every small wiggle. That's the kind of fit likely to generalize well to new points.",
    "C": "Model C bends sharply to pass through every single point exactly - it isn't tracing the underlying pattern, it's memorizing the noise around it. That's overfitting.",
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_fit_scatter_instances", {})
    return all_instances.setdefault(instance_id, {"answered": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_fit_scatter_instances", {}).get(instance_id, {})
    return len(state.get("answered", {})) >= 3


def _render_model(instance_id: str, key: str, state: dict[str, Any]) -> None:
    model = _MODELS[key]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=_DATA_X, y=_DATA_Y, mode="markers", name="Data", marker=dict(size=9, color="#333")))
    fig.add_trace(go.Scatter(x=_FINE_X, y=model["y"], mode="lines", name=model["label"], line=dict(color=model["color"])))
    fig.update_layout(margin=dict(l=10, r=10, t=25, b=10), height=260, showlegend=False, title=model["label"])
    st.plotly_chart(fig, width="stretch")

    guess = st.selectbox("This model is...", ["(choose)"] + _OPTIONS, key=f"{instance_id}_{key}_guess")
    if st.button(f"Check {model['label']}", key=f"{instance_id}_{key}_check") and guess != "(choose)":
        state["answered"][key] = guess
        st.rerun()

    if key in state["answered"]:
        if state["answered"][key] == model["correct"]:
            st.success(f"✅ Correct — {_FEEDBACK[key]}")
        else:
            st.warning(f"Not quite — this one is **{model['correct']}**. {_FEEDBACK[key]}")


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 📊 Same Data, Three Candidate Models")
    st.caption("Label each model below: Underfitting, Good Fit, or Overfitting?")

    col1, col2, col3 = st.columns(3)
    for col, key in zip((col1, col2, col3), ("A", "B", "C")):
        with col:
            _render_model(instance_id, key, state)

    if is_complete(instance_id):
        st.success("You've classified all three. Notice: the same data, three very different results.")
