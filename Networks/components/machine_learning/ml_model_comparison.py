"""ML-009 "What Did the Machine Actually Learn?": Model A (smooth) vs.
Model B (memorizes every training point, wild in between) - the learner
sends unseen points through both and compares.

Both "models" are simple deterministic piecewise-linear functions
defined below - not real trained models - chosen so that Model B
matches every real CityBike training point exactly while behaving
erratically at points in between, and Model A does not match training
points exactly but stays smooth and reasonable everywhere. This is the
entire pedagogical point: perfect training match is not shown as
inherently good.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_TRAINING_POINTS = [(18, 120), (21, 160), (24, 215), (28, 310)]

# Model A: a single smooth line - does not hit every training point
# exactly, but is reasonable everywhere.
_MODEL_A_SLOPE = 18
_MODEL_A_INTERCEPT = -204


def _model_a(x: float) -> float:
    return _MODEL_A_INTERCEPT + _MODEL_A_SLOPE * x


# Model B: piecewise-linear through extra control points that force it
# to hit every real training point exactly, while swinging wildly at
# the specific unseen temperatures this activity offers.
_MODEL_B_POINTS = [(18, 120), (19.5, 40), (21, 160), (22.5, 380), (24, 215), (26, 90), (28, 310)]


def _model_b(x: float) -> float:
    pts = _MODEL_B_POINTS
    if x <= pts[0][0]:
        p0, p1 = pts[0], pts[1]
    elif x >= pts[-1][0]:
        p0, p1 = pts[-2], pts[-1]
    else:
        p0, p1 = pts[0], pts[-1]
        for i in range(len(pts) - 1):
            if pts[i][0] <= x <= pts[i + 1][0]:
                p0, p1 = pts[i], pts[i + 1]
                break
    if p1[0] == p0[0]:
        return p0[1]
    slope = (p1[1] - p0[1]) / (p1[0] - p0[0])
    return p0[1] + slope * (x - p0[0])


_UNSEEN_TEMPS = [19.5, 22.5, 26.0]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_model_comparison_instances", {})
    return all_instances.setdefault(instance_id, {"tested": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_model_comparison_instances", {}).get(instance_id, {})
    return len(state.get("tested", set())) >= 2


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 🚲 CityBike — Two Machines, Same Training Data")
    st.caption("Both models below were trained on the exact same 4 historical days. Which one actually learned better?")
    with st.container(border=True):
        st.markdown("**Training examples (both models saw these):**")
        st.markdown(" · ".join(f"{t}°C→{r}" for t, r in _TRAINING_POINTS))

    guidance_panel.render_task_intro(
        "Pick a temperature CityBike never recorded, and send it through both models.",
        why="A model's behavior on examples it WASN'T trained on is the real test of whether it learned something useful.",
    )

    temp = st.selectbox("Unseen temperature to test (°C)", _UNSEEN_TEMPS, key=f"{instance_id}_temp")
    if st.button("▶ Send through both models", key=f"{instance_id}_send"):
        state["tested"].add(temp)
        st.rerun()

    if not state["tested"]:
        return

    st.divider()
    st.markdown("**Results so far:**")
    for t in sorted(state["tested"]):
        col1, col2 = st.columns(2)
        with col1:
            st.metric(f"Model A @ {t}°C", f"{_model_a(t):.0f}")
        with col2:
            st.metric(f"Model B @ {t}°C", f"{_model_b(t):.0f}")

    if len(state["tested"]) >= 2:
        st.success("You've tested enough unseen points to compare the two models. Continue when ready.")
