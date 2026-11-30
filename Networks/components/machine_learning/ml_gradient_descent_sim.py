"""ML-080 / ML-081 "The Gradient Descent Story" / "When the Learning
Rate Is Wrong": a safe, closed-form 1D gradient-descent simulator on
the cost curve C(m) = (m - optimal)², so the whole trajectory is
exact arithmetic (no numerical solver, no eval) - deliberately the
same optimal slope (4) as the y = 4x + 10 example used throughout this
arc, so "gradient descent finds its way to m = 4" feels like a
continuation, not a new abstract example.

Two modes via config["mode"]:
    "explore" - the learner picks their own learning rate and step
                count and runs it once (or several times) to build
                intuition freely.
    "compare" - three fixed presets (too small / reasonable / too
                large) are shown side by side so the failure modes are
                directly comparable.

Config:
    instance_id: str
    optimal: float           (default 4.0)
    start: float             (default 0.0)
    m_range: [min, max]      (default [-4, 12])
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_PRESETS = [
    {"id": "too_small", "label": "Too small (learning rate = 0.02)", "lr": 0.02},
    {"id": "reasonable", "label": "Reasonable (learning rate = 0.3)", "lr": 0.3},
    {"id": "too_large", "label": "Too large (learning rate = 1.1)", "lr": 1.1},
]


def _cost(m: float, optimal: float) -> float:
    return (m - optimal) ** 2


def _gradient(m: float, optimal: float) -> float:
    return 2 * (m - optimal)


def _run(start: float, optimal: float, lr: float, n_steps: int) -> list[dict[str, float]]:
    trajectory = [{"step": 0, "m": start, "cost": _cost(start, optimal)}]
    m = start
    for step in range(1, n_steps + 1):
        m = m - lr * _gradient(m, optimal)
        # Clamp for display sanity if it blows up wildly (still shows the divergence).
        m = max(min(m, 1e6), -1e6)
        trajectory.append({"step": step, "m": m, "cost": _cost(m, optimal)})
    return trajectory


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_gradient_descent_sim_instances", {})
    return all_instances.setdefault(instance_id, {"runs": set(), "seen_presets": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_gradient_descent_sim_instances", {}).get(instance_id, {})
    mode = state.get("_last_mode")
    if mode == "explore":
        return len(state.get("runs", set())) >= 2
    if mode == "compare":
        return len(state.get("seen_presets", set())) >= len(_PRESETS)
    return False


def _plot_trajectory(trajectory: list[dict[str, float]], optimal: float, m_range: list[float]) -> go.Figure:
    sample_m = [m_range[0] + i * (m_range[1] - m_range[0]) / 60 for i in range(61)]
    sample_cost = [_cost(m, optimal) for m in sample_m]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=sample_m, y=sample_cost, mode="lines", line=dict(color="#95A5A6", width=2), name="Cost curve"))
    path_m = [p["m"] for p in trajectory]
    path_cost = [p["cost"] for p in trajectory]
    fig.add_trace(go.Scatter(x=path_m, y=path_cost, mode="lines+markers", line=dict(color="#E74C3C", width=2), marker=dict(size=7), name="Steps taken"))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="parameter (m)", yaxis_title="cost")
    return fig


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "explore")
    optimal = config.get("optimal", 4.0)
    start = config.get("start", 0.0)
    m_range = config.get("m_range", [-4.0, 12.0])
    state = _state(instance_id)
    state["_last_mode"] = mode

    if mode == "explore":
        _render_explore(instance_id, state, optimal, start, m_range)
    else:
        _render_compare(instance_id, state, optimal, start, m_range)


def _render_explore(instance_id: str, state: dict[str, Any], optimal: float, start: float, m_range: list[float]) -> None:
    st.markdown(f"##### Starting point: m = {start}. The true minimum is at m = {optimal}.")
    lr = st.slider("Learning rate", 0.01, 1.5, 0.3, step=0.01, key=f"{instance_id}_lr")
    n_steps = st.slider("Number of steps", 1, 20, 8, key=f"{instance_id}_steps")

    if st.button("▶️ Run gradient descent", key=f"{instance_id}_run"):
        state["runs"].add(round(lr, 2))
        state["trajectory"] = _run(start, optimal, lr, n_steps)
        st.rerun()

    trajectory = state.get("trajectory")
    if trajectory:
        st.plotly_chart(_plot_trajectory(trajectory, optimal, m_range), width="stretch")
        final = trajectory[-1]
        st.metric("Final parameter value", f"{final['m']:.3f}", delta=f"cost = {final['cost']:.3f}")
        if abs(final["m"] - optimal) < 0.1:
            st.success("Converged close to the true minimum.")
        elif abs(final["m"]) > 1000:
            st.error("This diverged - the steps are getting larger and larger, overshooting further each time.")
        elif abs(final["m"] - start) < abs(optimal - start) * 0.2:
            st.warning("Very little progress - this learning rate is probably too small for this many steps.")
        else:
            st.info("Some progress, but not fully converged yet - try more steps or a different learning rate.")

    if is_complete(instance_id):
        st.success("You've tried multiple learning rates - notice how much the outcome depends on that one number.")


def _render_compare(instance_id: str, state: dict[str, Any], optimal: float, start: float, m_range: list[float]) -> None:
    st.markdown(f"##### Same starting point (m = {start}), same 10 steps - only the learning rate changes.")
    for preset in _PRESETS:
        with st.container(border=True):
            st.markdown(f"**{preset['label']}**")
            trajectory = _run(start, optimal, preset["lr"], 10)
            st.plotly_chart(_plot_trajectory(trajectory, optimal, m_range), width="stretch", key=f"{instance_id}_{preset['id']}_chart")
            final = trajectory[-1]
            st.caption(f"After 10 steps: m = {final['m']:.2f}, cost = {final['cost']:.2f}")
            state["seen_presets"].add(preset["id"])

    if is_complete(instance_id):
        st.success(
            "Too small barely moves. A reasonable rate converges smoothly. Too large overshoots and can spiral away from "
            "the minimum entirely - the learning rate is one of the most consequential choices in training."
        )
