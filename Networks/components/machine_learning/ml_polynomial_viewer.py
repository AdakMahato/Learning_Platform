"""ML-092 / ML-093: polynomial regression as a feature transformation,
fit with plain numpy.polyfit (safe, controlled - no eval) on the real
speed/fuel-consumption dataset, which is genuinely U-shaped and can't
be captured well by a straight line.

Two sections via config["section"]:
    "explore" - the learner picks a polynomial degree and sees the
                resulting curve plus its training MSE, building
                intuition for "too simple" vs "useful" vs "too flexible."
    "compare" - a fixed train/test split; for each degree the learner
                sees BOTH training and test MSE, and must choose a
                degree with reasoning rather than automatically picking
                the most complex one.

Config:
    instance_id: str
    section: "explore" | "compare"
    x / y: [float, ...]
"""

from __future__ import annotations

import warnings
from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st

_DEGREES = [1, 2, 3, 5]


def _fit_curve(x: list[float], y: list[float], degree: int, eval_x: list[float]) -> list[float]:
    # A degree-5 fit on a handful of training points is deliberately
    # near an exact fit (the point of this activity) - numpy's
    # RankWarning about conditioning is expected here, not a bug, and
    # is silenced so it never appears in a learner's console.
    _rank_warning = getattr(np, "RankWarning", None) or getattr(getattr(np, "exceptions", None), "RankWarning", Warning)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", _rank_warning)
        coeffs = np.polyfit(x, y, degree)
    return list(np.polyval(coeffs, eval_x))


def _mse(actual: list[float], predicted: list[float]) -> float:
    return float(np.mean((np.array(actual) - np.array(predicted)) ** 2))


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_polynomial_viewer_instances", {})
    return all_instances.setdefault(instance_id, {"seen_degrees": set(), "chosen": None})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_polynomial_viewer_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "explore":
        return len(state.get("seen_degrees", set())) >= len(_DEGREES)
    if section == "compare":
        return state.get("chosen") is not None
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "explore")
    x: list[float] = config.get("x", [])
    y: list[float] = config.get("y", [])
    state = _state(instance_id)
    state["_last_section"] = section
    if section == "explore":
        _render_explore(instance_id, state, x, y)
    else:
        _render_compare(instance_id, state, x, y)


def _render_explore(instance_id: str, state: dict[str, Any], x: list[float], y: list[float]) -> None:
    degree = st.select_slider("Polynomial degree", _DEGREES, value=1, key=f"{instance_id}_degree")
    state["seen_degrees"].add(degree)

    smooth_x = list(np.linspace(min(x), max(x), 100))
    curve_y = _fit_curve(x, y, degree, smooth_x)
    fitted_y_at_x = _fit_curve(x, y, degree, x)
    mse = _mse(y, fitted_y_at_x)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=10, color="#4C9AFF"), name="Actual"))
    fig.add_trace(go.Scatter(x=smooth_x, y=curve_y, mode="lines", line=dict(color="#E74C3C", width=3), name=f"Degree {degree} fit"))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")
    st.metric(f"Training MSE (degree {degree})", f"{mse:.3f}")

    if degree == 1:
        st.caption("A straight line clearly can't follow this curve - it's underfitting the real shape of the relationship.")
    elif degree in (2, 3):
        st.caption("This curve tracks the real U-shape reasonably well without chasing every single point.")
    else:
        st.caption("At high degree, the curve starts bending to pass unnecessarily close to individual points - a sign of overfitting.")

    if is_complete(instance_id):
        st.success("You've explored degree 1 through 5 - notice training MSE keeps dropping even after the curve stops looking reasonable.")


def _render_compare(instance_id: str, state: dict[str, Any], x: list[float], y: list[float]) -> None:
    train_x = [x[i] for i in range(0, len(x), 2)]
    train_y = [y[i] for i in range(0, len(y), 2)]
    test_x = [x[i] for i in range(1, len(x), 2)]
    test_y = [y[i] for i in range(1, len(y), 2)]

    rows = []
    for degree in _DEGREES:
        train_pred = _fit_curve(train_x, train_y, degree, train_x)
        test_pred = _fit_curve(train_x, train_y, degree, test_x)
        rows.append({"degree": degree, "train MSE": round(_mse(train_y, train_pred), 3), "test MSE": round(_mse(test_y, test_pred), 3)})

    st.markdown("##### Training vs. Test MSE by Degree")
    st.dataframe(rows, width="stretch", hide_index=True)
    best_test_degree = min(rows, key=lambda r: r["test MSE"])["degree"]

    choice = st.select_slider("Which degree would you choose for this problem?", _DEGREES, value=1, key=f"{instance_id}_choice")
    reasoning = st.text_input("Why?", key=f"{instance_id}_reasoning")
    if st.button("Lock in my choice", key=f"{instance_id}_lock") and reasoning.strip():
        state["chosen"] = choice
        state["reasoning"] = reasoning.strip()
        st.rerun()

    if state.get("chosen") is not None:
        if state["chosen"] == best_test_degree:
            st.success(f"In this experiment, degree {best_test_degree} had the lowest TEST MSE - your choice matches the data, not just the training curve.")
        elif state["chosen"] == max(_DEGREES):
            st.warning(f"Degree {state['chosen']} likely has the lowest training MSE, but check its test MSE above - in this experiment, degree {best_test_degree} generalized better.")
        else:
            st.info(f"A reasonable choice. For reference, degree {best_test_degree} had the lowest test MSE in this experiment - compare it with your reasoning.")
        st.caption("The right answer isn't automatically 'the most flexible model' - it's whichever model performs best on data it wasn't fit to.")
