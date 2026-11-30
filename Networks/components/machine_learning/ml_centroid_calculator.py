"""Arc 6: guided coordinate-wise mean (centroid) calculation, reused
across MLX-6.3's manual centroid-update stages.

Config:
    instance_id: str
    points: [[x, y], ...]
    mode: "worked" | "independent" (default "independent")
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_centroid_calculator_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_centroid_calculator_instances", {}).get(instance_id, {})
    return bool(state.get("checked")) and state.get("correct", False)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    points: list[list[float]] = config.get("points", [])
    mode = config.get("mode", "independent")
    state = _state(instance_id)

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)

    st.markdown(f"**Points assigned to this cluster:** {', '.join(str(tuple(p)) for p in points)}")
    st.caption("A centroid is the coordinate-wise MEAN of every point currently assigned to it - exactly the mean from Arc 2, just applied to each coordinate separately.")

    if mode == "worked":
        st.markdown(f"x mean = ({' + '.join(str(x) for x in xs)}) / {len(xs)} = {sum(xs)} / {len(xs)} = **{mean_x:.2f}**")
        st.markdown(f"y mean = ({' + '.join(str(y) for y in ys)}) / {len(ys)} = {sum(ys)} / {len(ys)} = **{mean_y:.2f}**")
        ax = st.number_input("New centroid x:", value=0.0, step=0.1, key=f"{instance_id}_x")
        ay = st.number_input("New centroid y:", value=0.0, step=0.1, key=f"{instance_id}_y")
    else:
        st.markdown("Calculate the new centroid yourself:")
        ax = st.number_input("New centroid x:", value=0.0, step=0.1, key=f"{instance_id}_x")
        ay = st.number_input("New centroid y:", value=0.0, step=0.1, key=f"{instance_id}_y")

    if st.button("Check", key=f"{instance_id}_check"):
        correct = abs(ax - mean_x) < 0.05 and abs(ay - mean_y) < 0.05
        state["checked"] = True
        state["correct"] = correct
        st.rerun()

    if state.get("checked"):
        if state["correct"]:
            st.success(f"Correct - the new centroid is ({mean_x:.2f}, {mean_y:.2f}).")
        else:
            st.error(f"Not quite - x mean = {sum(xs)}/{len(xs)} = {mean_x:.2f}, y mean = {sum(ys)}/{len(ys)} = {mean_y:.2f}.")
