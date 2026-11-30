"""A reusable "model complexity dial": a slider driving a live
training-error / test-error chart, used by both ML-011 (the school
support story) and ML-016 (the general complexity-dial experiment) -
same underlying mechanic, different framing text, driven entirely by
config.

The error curves are deterministic synthetic functions of the
complexity slider (NOT real model training) shaped to produce the
classic pattern: training error keeps falling as complexity rises,
while test error falls, bottoms out, then rises again - so the
underfit / good-generalization / overfit regions are visually obvious
and consistent every time, on any device, with no randomness to
confuse a beginner.

What the learner can notice:
    - training error only ever decreases (more complexity always fits
      the training data at least as well).
    - test error decreases, then increases - complexity has a real
      cost past a point.
    - the gap between the two lines is small in the middle, large at
      the high-complexity end.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

from components import guidance_panel


def _train_error(c: float) -> float:
    return max(2.0, 40.0 / c)


def _test_error(c: float) -> float:
    return _train_error(c) + 0.15 * c * c


def _region(c: float) -> str:
    if _train_error(c) > 15:
        return "underfit"
    if 0.15 * c * c > 10:
        return "overfit"
    return "good"


_REGION_LABELS = {
    "underfit": "🔵 Underfitting — too simple to capture even the training pattern",
    "good": "🟢 Good generalization — low error on both training and unseen data",
    "overfit": "🔴 Overfitting — memorizing training data, failing on unseen data",
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_complexity_dial_instances", {})
    return all_instances.setdefault(instance_id, {"visited_regions": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_complexity_dial_instances", {}).get(instance_id, {})
    return {"underfit", "good", "overfit"} <= state.get("visited_regions", set())


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    x_max = config.get("x_max", 20)
    scenario_label = config.get("scenario_label", "Model complexity")
    state = _state(instance_id)

    st.markdown(f"#### 🎚️ {scenario_label}")
    guidance_panel.render_task_intro(
        "Move the complexity slider across its full range and watch both error lines.",
        why="Watching the whole range - not just one setting - is what makes the underfit/overfit trade-off click.",
        look_for="Where the training-error line keeps falling forever, and where the test-error line stops falling and turns back up.",
    )

    complexity = st.slider("Model complexity", 1, x_max, max(1, x_max // 4), key=f"{instance_id}_slider")
    region = _region(complexity)
    state["visited_regions"].add(region)

    xs = list(range(1, x_max + 1))
    train_ys = [_train_error(c) for c in xs]
    test_ys = [_test_error(c) for c in xs]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=xs, y=train_ys, mode="lines", name="Training error", line=dict(color="#4C9AFF")))
    fig.add_trace(go.Scatter(x=xs, y=test_ys, mode="lines", name="Test (unseen) error", line=dict(color="#FF6B6B")))
    fig.add_trace(go.Scatter(
        x=[complexity, complexity], y=[0, max(test_ys)], mode="lines",
        name="Current setting", line=dict(color="gray", dash="dot"), showlegend=False,
    ))
    fig.update_layout(
        xaxis_title="Model complexity", yaxis_title="Error (lower is better)",
        margin=dict(l=10, r=10, t=10, b=10), height=320,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig, width="stretch")

    col1, col2 = st.columns(2)
    col1.metric("Training error", f"{_train_error(complexity):.1f}")
    col2.metric("Test error", f"{_test_error(complexity):.1f}")
    st.info(_REGION_LABELS[region])

    if is_complete(instance_id):
        st.success("You've now seen all three regions - underfitting, good generalization, and overfitting.")
