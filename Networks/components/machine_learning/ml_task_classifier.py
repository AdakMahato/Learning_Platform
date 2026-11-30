"""Arc 8's interactive "which kind of ML problem is this?" decision
tree - MLX-8.1's Stage Group C. The learner walks the same two-question
path a working ML practitioner uses (do we have a target? if so, is it a
number or a category? if not, are we grouping things or looking for
relationships?) one scenario at a time, rather than being shown the
finished tree and asked to memorize it.

Config:
    instance_id: str
    scenarios: [
        {
            "id": str,
            "business_question": str,
            "has_target": bool,
            "target_type": "number" | "category" | null   (required if has_target)
            "seeking": "groups" | "relationships" | null   (required if not has_target)
        }, ...
    ]

The resulting task (regression/classification/clustering/association) is
derived from these three fields - never hand-specified twice - so the
component and the scenario data can never disagree with each other.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_TASK_NAMES = {
    ("number",): "Regression",
    ("category",): "Classification",
    ("groups",): "Clustering",
    ("relationships",): "Association Rule Mining",
}


def _derive_task(scenario: dict[str, Any]) -> str:
    if scenario["has_target"]:
        return _TASK_NAMES[(scenario["target_type"],)]
    return _TASK_NAMES[(scenario["seeking"],)]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_task_classifier_instances", {})
    return all_instances.setdefault(instance_id, {"progress": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_task_classifier_instances", {}).get(instance_id, {})
    progress = state.get("progress", {})
    total = state.get("_n_scenarios", 999)
    return sum(1 for p in progress.values() if p.get("done")) >= total


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    scenarios: list[dict[str, Any]] = config.get("scenarios", [])
    state = _state(instance_id)
    state["_n_scenarios"] = len(scenarios)

    for scenario in scenarios:
        sid = scenario["id"]
        p = state["progress"].setdefault(sid, {"step": 0, "done": False})
        with st.container(border=True):
            st.markdown(f"**{scenario['business_question']}**")
            _render_scenario(instance_id, sid, p, scenario)

    if is_complete(instance_id):
        st.success(f"You've correctly classified all {len(scenarios)} scenarios using the same two-question path every time.")


def _render_scenario(instance_id: str, sid: str, p: dict[str, Any], scenario: dict[str, Any]) -> None:
    key = f"{instance_id}_{sid}"

    if p["step"] == 0:
        answer = st.radio("Do we have a labeled target to predict?", ["Yes", "No"], key=f"{key}_q1", index=None)
        if st.button("Check", key=f"{key}_q1_check") and answer is not None:
            correct = (answer == "Yes") == scenario["has_target"]
            if correct:
                p["step"] = 1
                st.rerun()
            else:
                st.error("Not quite - look again at whether the business question names a specific, known outcome to predict for each row.")
        return

    if p["step"] == 1:
        st.caption(f"Confirmed: {'a target exists' if scenario['has_target'] else 'no target exists'}.")
        if scenario["has_target"]:
            answer = st.radio("Is that target a number, or a category?", ["A number", "A category"], key=f"{key}_q2", index=None)
            if st.button("Check", key=f"{key}_q2_check") and answer is not None:
                correct = (answer == "A number") == (scenario["target_type"] == "number")
                if correct:
                    p["step"] = 2
                    st.rerun()
                else:
                    st.error("Look at what's actually being predicted - is it a measurable quantity, or one of a fixed set of labels?")
        else:
            answer = st.radio("Are we seeking groups of similar things, or relationships between items?", ["Groups", "Relationships"], key=f"{key}_q2", index=None)
            if st.button("Check", key=f"{key}_q2_check") and answer is not None:
                correct = (answer == "Groups") == (scenario["seeking"] == "groups")
                if correct:
                    p["step"] = 2
                    st.rerun()
                else:
                    st.error("Think about whether the goal is to cluster similar rows together, or to find items that tend to co-occur.")
        return

    task = _derive_task(scenario)
    st.success(f"**{task}** - you walked the exact path: " + (
        f"target exists → target is a {scenario['target_type']} → {task}."
        if scenario["has_target"]
        else f"no target → seeking {scenario['seeking']} → {task}."
    ))
    p["done"] = True
