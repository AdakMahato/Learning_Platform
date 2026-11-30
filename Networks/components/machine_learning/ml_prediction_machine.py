"""ML-008 "The Prediction Machine": CityBike's rental-count pipeline,
made directly manipulable.

The "model" is deliberately the simplest honest thing that can still be
called learned from examples: a trend line connecting the historical
days in order, used to interpolate a prediction for a new temperature.
It is never named as a specific algorithm (no "linear regression") -
just "a simple trend learned from the examples," exactly enough to keep
training examples and new input visually and conceptually distinct.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_DEFAULT_DAYS: list[dict[str, float]] = [
    {"temp": 18.0, "rentals": 120},
    {"temp": 21.0, "rentals": 160},
    {"temp": 24.0, "rentals": 215},
    {"temp": 28.0, "rentals": 310},
]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_prediction_machine_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"days": [dict(d) for d in _DEFAULT_DAYS], "trained": False, "predicted": None}
    return all_instances[instance_id]


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_prediction_machine_instances", {}).get(instance_id, {})
    return bool(state.get("trained")) and state.get("predicted") is not None


def _interpolate(days: list[dict[str, float]], x: float) -> float:
    points = sorted(days, key=lambda d: d["temp"])
    if x <= points[0]["temp"]:
        p0, p1 = points[0], points[1]
    elif x >= points[-1]["temp"]:
        p0, p1 = points[-2], points[-1]
    else:
        p0, p1 = points[0], points[-1]
        for i in range(len(points) - 1):
            if points[i]["temp"] <= x <= points[i + 1]["temp"]:
                p0, p1 = points[i], points[i + 1]
                break
    if p1["temp"] == p0["temp"]:
        return p0["rentals"]
    slope = (p1["rentals"] - p0["rentals"]) / (p1["temp"] - p0["temp"])
    return p0["rentals"] + slope * (x - p0["temp"])


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 🚲 CityBike — Historical Rental Days")
    guidance_panel.render_task_intro(
        "These are the training examples: real days CityBike already recorded. Press Learn, then try a new day.",
        why="A model needs examples before it can predict anything at all.",
    )

    for i, d in enumerate(state["days"]):
        st.markdown(f"🗂️ **{d['temp']:.0f}°C → {d['rentals']:.0f} rentals**  _(training example)_")

    if st.button("🧠 Learn from these examples", key=f"{instance_id}_learn", type="primary"):
        state["trained"] = True
        st.rerun()

    if not state["trained"]:
        return

    st.success("Model learned a simple trend from the 4 training examples above.")
    st.divider()
    st.markdown("#### 🌤️ A New Day (not one of the training examples)")
    new_temp = st.slider("Temperature (°C)", 15.0, 32.0, 26.0, step=0.5, key=f"{instance_id}_new_temp")
    st.caption(f"📦 New input: **{new_temp:.1f}°C** — this exact value was never in the training examples above.")

    if st.button("🔮 Predict", key=f"{instance_id}_predict"):
        state["predicted"] = _interpolate(state["days"], new_temp)
        state["predicted_temp"] = new_temp
        st.rerun()

    if state.get("predicted") is not None:
        st.info(f"**Prediction for {state['predicted_temp']:.1f}°C: ≈ {state['predicted']:.0f} rentals**")
        guidance_panel.render_explanation(
            "Notice the new day's temperature was never one of the 4 training examples - the model "
            "used the *pattern* across those examples to produce a prediction for something it had "
            "never seen before. That's the whole pipeline: training examples → training → model → "
            "new input → prediction."
        )
