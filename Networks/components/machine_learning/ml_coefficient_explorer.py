"""ML-089 / ML-090 / ML-091: multiple linear regression, in three
sections.

"single_vs_multi" - fits one real LinearRegression on a single feature
                    and a second on two features, side by side, so
                    "more than one input feature" is a visible,
                    concrete difference rather than an abstract idea.
"equation"        - a tiny, fully worked multiple-regression equation
                    (delivery_time = 10 + 3·distance + 4·traffic) the
                    learner evaluates by hand for given inputs.
"interpret"       - a small coefficient table; for each coefficient,
                    the learner picks the one interpretation that
                    correctly says "holding other inputs fixed" and
                    avoids causal language, among two subtly wrong
                    alternatives.

Config:
    instance_id: str
    section: "single_vs_multi" | "equation" | "interpret"
"""

from __future__ import annotations

from typing import Any

import numpy as np
import streamlit as st
from sklearn.linear_model import LinearRegression

from components.machine_learning._ml_arc4_data import DELIVERY_DISTANCE, DELIVERY_TIME

_TRAFFIC_SCORE = [2, 3, 1, 4, 2, 5, 3, 4, 5, 4]

_EQ_INTERCEPT, _EQ_DISTANCE_COEF, _EQ_TRAFFIC_COEF = 10, 3, 4
_EQ_DISTANCE, _EQ_TRAFFIC = 6, 2
_EQ_RESULT = _EQ_INTERCEPT + _EQ_DISTANCE_COEF * _EQ_DISTANCE + _EQ_TRAFFIC_COEF * _EQ_TRAFFIC  # 36

_COEFFICIENTS = [
    {
        "id": "distance", "feature": "distance_km", "value": 4.2,
        "options": [
            "Distance directly causes a 4.2-minute increase in every delivery",
            "Holding the other model inputs fixed, a one-unit increase in distance is associated with a 4.2-unit increase in the model's predicted delivery time",
            "Distance is 4.2 times more important than every other feature",
        ],
        "answer": 1,
    },
    {
        "id": "loyalty", "feature": "loyalty_years", "value": -0.3,
        "options": [
            "Being a loyal customer causes deliveries to arrive 0.3 minutes faster",
            "Loyalty years has almost no effect and should be ignored entirely",
            "Holding the other model inputs fixed, each additional year of loyalty is associated with a 0.3-unit decrease in the model's predicted delivery time",
        ],
        "answer": 2,
    },
    {
        "id": "order_value", "feature": "order_value", "value": 0.02,
        "options": [
            "Holding the other model inputs fixed, a one-unit increase in order value is associated with a very small (0.02-unit) increase in the model's predicted delivery time",
            "Order value strongly drives delivery time",
            "Order value causes slower deliveries because bigger orders take longer to prepare",
        ],
        "answer": 0,
    },
]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_coefficient_explorer_instances", {})
    return all_instances.setdefault(instance_id, {"correct": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_coefficient_explorer_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "single_vs_multi":
        return bool(state.get("viewed"))
    if section == "equation":
        return bool(state.get("eq_correct"))
    if section == "interpret":
        return len(state.get("correct", set())) >= len(_COEFFICIENTS)
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "single_vs_multi")
    state = _state(instance_id)
    state["_last_section"] = section
    if section == "single_vs_multi":
        _render_single_vs_multi(instance_id, state)
    elif section == "equation":
        _render_equation(instance_id, state)
    elif section == "interpret":
        _render_interpret(instance_id, state)
    else:
        st.error(f"Unknown ml_coefficient_explorer section: '{section}'")


def _render_single_vs_multi(instance_id: str, state: dict[str, Any]) -> None:
    single = LinearRegression().fit(np.array(DELIVERY_DISTANCE).reshape(-1, 1), np.array(DELIVERY_TIME))
    multi_X = np.column_stack([DELIVERY_DISTANCE, _TRAFFIC_SCORE])
    multi = LinearRegression().fit(multi_X, np.array(DELIVERY_TIME))

    single_pred = single.predict(np.array(DELIVERY_DISTANCE).reshape(-1, 1))
    multi_pred = multi.predict(multi_X)
    single_mae = float(np.mean(np.abs(np.array(DELIVERY_TIME) - single_pred)))
    multi_mae = float(np.mean(np.abs(np.array(DELIVERY_TIME) - multi_pred)))

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**One feature: distance only**")
        st.code(f"y = {single.coef_[0]:.2f}·distance + {single.intercept_:.2f}", language=None)
        st.metric("Training MAE", f"{single_mae:.2f}")
    with col2:
        st.markdown("**Two features: distance + traffic**")
        st.code(f"y = {multi.coef_[0]:.2f}·distance + {multi.coef_[1]:.2f}·traffic + {multi.intercept_:.2f}", language=None)
        st.metric("Training MAE", f"{multi_mae:.2f}")

    st.caption("One target (delivery_time), but now two input features contributing to every prediction instead of one.")
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've compared a single-feature and a multiple-feature regression side by side.")


def _render_equation(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 📐 A Tiny Multiple Regression Equation")
    st.markdown(f"`delivery_time = {_EQ_INTERCEPT} + {_EQ_DISTANCE_COEF}(distance) + {_EQ_TRAFFIC_COEF}(traffic_score)`")
    st.markdown(f"For **distance = {_EQ_DISTANCE}**, **traffic_score = {_EQ_TRAFFIC}**:")

    result_input = st.number_input("Predicted delivery_time", value=0.0, step=1.0, key=f"{instance_id}_eq_result")
    if st.button("✅ Check", key=f"{instance_id}_eq_check"):
        state["eq_correct"] = abs(result_input - _EQ_RESULT) < 0.01
        st.rerun()

    if "eq_correct" in state:
        if state["eq_correct"]:
            st.success(f"Correct: {_EQ_INTERCEPT} + {_EQ_DISTANCE_COEF}({_EQ_DISTANCE}) + {_EQ_TRAFFIC_COEF}({_EQ_TRAFFIC}) = {_EQ_INTERCEPT} + {_EQ_DISTANCE_COEF*_EQ_DISTANCE} + {_EQ_TRAFFIC_COEF*_EQ_TRAFFIC} = **{_EQ_RESULT}**")
            st.caption("Each coefficient's contribution is added independently - that's the core idea of a LINEAR model, even with several inputs.")
        else:
            st.error(f"Not quite - work through each term: {_EQ_INTERCEPT} + {_EQ_DISTANCE_COEF}×{_EQ_DISTANCE} + {_EQ_TRAFFIC_COEF}×{_EQ_TRAFFIC}")


def _render_interpret(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 🔍 Read Each Coefficient Carefully")
    for coef in _COEFFICIENTS:
        with st.container(border=True):
            st.markdown(f"**{coef['feature']} coefficient = {coef['value']}**")
            already = coef["id"] in state["correct"]
            choice = st.radio("Which interpretation is correct?", list(range(len(coef["options"]))), format_func=lambda i, c=coef: c["options"][i], key=f"{instance_id}_{coef['id']}_choice")
            if st.button("Check", key=f"{instance_id}_{coef['id']}_check", disabled=already):
                if choice == coef["answer"]:
                    state["correct"].add(coef["id"])
                    st.rerun()
                else:
                    st.error("Watch for causal language, or a missing 'holding other inputs fixed' - both are red flags in a correct interpretation.")
            if already:
                st.success(coef["options"][coef["answer"]])

    if is_complete(instance_id):
        st.success("You correctly interpreted all three coefficients - careful, non-causal, 'holding other inputs fixed' language every time.")
