"""ML-018 "Your First ML Code": a tiny, safe function playground.

Deliberately does NOT execute arbitrary learner-typed Python (that
would mean evaluating untrusted user input server-side, a real
security risk in a public-facing app). Instead, the learner picks the
multiplier from a small controlled set, and this module computes the
result the same way the displayed code would - the learner sees and
reasons about real code, and sees a real result change, without any
unsafe code execution taking place.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_X_TRAIN = [1, 2, 3, 4]
_Y_TRAIN = [2, 4, 6, 8]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_code_lab_instances", {})
    return all_instances.setdefault(instance_id, {"multiplier": 2, "ran": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_code_lab_instances", {}).get(instance_id, {})
    return bool(state.get("ran")) and state.get("multiplier") != 2


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 🧮 A Tiny Model, as Code")
    st.code(f"def predict(x):\n    return {state['multiplier']} * x\n\nprint(predict(5))", language="python")

    if st.button("▶ Run", key=f"{instance_id}_run"):
        state["ran"] = True
        st.rerun()

    if state["ran"]:
        st.success(f"Output: **{state['multiplier'] * 5}**")

    st.caption(
        "This is a tiny mathematical model, not a full machine-learning training system - we're using "
        "it to understand the idea that a model transforms an input into a prediction, nothing more."
    )

    st.divider()
    st.markdown("**Now change the multiplier and run it again:**")
    options = [2, 3, 4, 5]
    new_multiplier = st.selectbox(
        "Change `return 2 * x` to:", options, index=options.index(state["multiplier"]),
        format_func=lambda m: f"return {m} * x", key=f"{instance_id}_multiplier",
    )
    if new_multiplier != state["multiplier"]:
        state["multiplier"] = new_multiplier
        state["ran"] = False
        st.rerun()

    if state["multiplier"] != 2:
        guidance_panel.render_explanation(
            f"Changing the multiplier changed the code's behavior completely: predict(5) now returns "
            f"{state['multiplier'] * 5} instead of 10. A model is really just a function like this - "
            f"input goes in, a prediction comes out."
        )

    st.divider()
    st.markdown("**A tiny training set:**")
    st.code(f"x_train = {_X_TRAIN}\ny_train = {_Y_TRAIN}", language="python")
