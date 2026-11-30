"""Capstone Failure Lab: real failure injection using capstone_model's
FAILURE_SCENARIOS bank, with genuine evidence-based diagnosis.

    Workshop / Sandbox
          v
    components.computer_networks.capstone_model
          v
    Streamlit rendering
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.capstone_model import FAILURE_SCENARIOS, diagnose_current_state


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "failure_lab")
    if section == "failure_lab":
        _render_failure_lab(instance_id)
    else:
        st.error(f"Unknown capstone_failure_lab section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("cfail_instances", {}).get(instance_id)
    return bool(state and state.get("submitted"))


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("cfail_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("cfail_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(FAILURE_SCENARIOS)
    return {"scenario_id": scenario["id"], "revealed": False, "submitted": False, "attempt": counters[instance_id]}


def _render_failure_lab(instance_id: str) -> None:
    st.markdown("#### 🚨 Failure Lab")
    state = _get_state(instance_id)
    scenario = next(s for s in FAILURE_SCENARIOS if s["id"] == state["scenario_id"])

    if not state["revealed"]:
        guidance_panel.render_task_intro(
            "Your design just passed review. Now a real failure is injected into it - you don't get to see what it is.",
            why="A design isn't actually resilient until it's been tested against a real failure, not just reviewed on paper.",
            look_for="What symptom actually appears, and which validator category it maps back to.",
        )

    if st.button("🎲 Inject a failure", key=f"cfail_{instance_id}_{state['attempt']}_inject", disabled=state["revealed"]):
        state["revealed"] = True
        st.rerun()

    if not state["revealed"]:
        st.caption("Nothing has been injected yet.")
        return

    st.error(f"**Incident:** {scenario['description']}")

    diagnosis_result = diagnose_current_state(scenario["id"], {})
    with st.expander("🔧 Investigate what actually happens"):
        st.markdown(f"**Expected behavior if the design was resilient:** {scenario['expected_behavior']}")
        st.markdown(f"**The category this failure genuinely affects:** `{diagnosis_result['failing_categories'][0]}`")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Failure", key=f"cfail_{instance_id}_{state['attempt']}_new"):
            st.session_state["cfail_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    key = f"cfail_{instance_id}_{state['attempt']}"
    category_labels = sorted({s["affects"] for s in FAILURE_SCENARIOS})
    hypothesis = st.selectbox("Which design category does this failure actually affect?", category_labels, key=f"{key}_hypothesis", index=None)
    fix = st.text_area("Proposed fix", key=f"{key}_fix", height=70)

    if st.button("Submit Diagnosis", key=f"{key}_submit", disabled=hypothesis is None):
        state.update({"submitted": True, "hypothesis": hypothesis, "correct": hypothesis == scenario["affects"], "fix": fix})
        st.rerun()


def _render_result(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    if state["correct"]:
        st.success(f"Correct - this failure affects **{scenario['affects']}**.")
    else:
        st.error(f"Not quite. You said **{state['hypothesis']}**, but this failure actually affects **{scenario['affects']}**.")

    st.info(f"**Expected behavior with a resilient design:** {scenario['expected_behavior']}")
    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("Re-running the relevant validator after the fix should show it passing again, exactly like the original engineering review.")