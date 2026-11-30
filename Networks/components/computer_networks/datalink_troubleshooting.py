"""Data-link troubleshooting: the systematic workflow, guided incidents, and the final independent challenge.

Mirrors the architecture of this platform's other diagnostic challenges,
built entirely on components.computer_networks.datalink_model.diagnose_datalink_incident.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.datalink_model import diagnose_datalink_incident

_WORKFLOW_STEPS = [
    "Is the bit error rate elevated?", "Are collisions actually occurring on a shared medium?",
    "Is the receiver's processing rate keeping up with the sender's transmission rate?",
    "Is the sliding window large enough for the link's bandwidth-delay product?",
    "Are retransmissions elevated without a clear corruption or contention cause?",
]

CATEGORIES: tuple[str, ...] = ("corruption", "medium_contention", "flow_control_needed", "window_too_small", "retransmission_overhead")

CATEGORY_LABELS: dict[str, str] = {
    "corruption": "Elevated bit error rate - the underlying link quality is the problem",
    "medium_contention": "Active collisions on a shared medium",
    "flow_control_needed": "The receiver can't keep up with the sender's rate",
    "window_too_small": "The sliding window is too small for the link's bandwidth-delay product",
    "retransmission_overhead": "Elevated retransmissions without a clear corruption or contention cause",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "corruption": ("Error detection reveals, doesn't create, corruption", "A high BER means the physical/link quality itself is the actual problem - error detection and correction are working correctly by revealing it, not causing it."),
    "medium_contention": ("Shared-medium contention", "Collisions are a medium-access problem, genuinely distinct from corruption or flow control - the fix lies in access method or topology, not error control."),
    "flow_control_needed": ("Error control vs. flow control", "A receiver being overwhelmed is a flow-control problem - completely separate from whether individual frames arrive correctly."),
    "window_too_small": ("Window sizing and BDP", "A window smaller than the link's bandwidth-delay product leaves the pipe underfilled - throughput suffers even though nothing is actually failing."),
    "retransmission_overhead": ("Retransmission without an obvious root cause", "Elevated retransmissions with no elevated BER and no contention point toward ACK timing or timeout configuration specifically, not the more common causes."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "corruption", "category": "corruption", "high_ber": True, "retransmissions_high": True, "receiver_overloaded": False, "collisions_detected": False, "window_too_small": False},
    {"id": "medium_contention", "category": "medium_contention", "high_ber": False, "retransmissions_high": True, "receiver_overloaded": False, "collisions_detected": True, "window_too_small": False},
    {"id": "flow_control_needed", "category": "flow_control_needed", "high_ber": False, "retransmissions_high": False, "receiver_overloaded": True, "collisions_detected": False, "window_too_small": False},
    {"id": "window_too_small", "category": "window_too_small", "high_ber": False, "retransmissions_high": False, "receiver_overloaded": False, "collisions_detected": False, "window_too_small": True},
    {"id": "retransmission_overhead", "category": "retransmission_overhead", "high_ber": False, "retransmissions_high": True, "receiver_overloaded": False, "collisions_detected": False, "window_too_small": False},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("ber_stats", "📊 BER Statistics"), ("collision_log", "💥 Collision Log"),
    ("receiver_buffer", "📥 Receiver Buffer Status"), ("window_analysis", "🪟 Window vs. BDP Analysis"),
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "workflow")
    if section == "workflow":
        _render_workflow(instance_id)
    elif section.startswith("guided_incident_"):
        _render_guided_incident(instance_id, section)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown datalink_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("dl_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("dl_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("dl_ts_viewed", {})[instance_id] = True


# --- Section: Workflow -----------------------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 Data-Link Diagnostic Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic diagnostic order.",
        why="\"Retransmissions are high\" can have several genuinely different causes - checking in order prevents jumping to conclusions.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_next_step("Apply this workflow to several guided incidents, each with a genuinely different cause.")


# --- Guided Incidents ------------------------------------------------

_GUIDED_INCIDENTS = {
    "guided_incident_corruption": "corruption", "guided_incident_contention": "medium_contention",
    "guided_incident_window": "window_too_small",
}


def _render_guided_incident(instance_id: str, section: str) -> None:
    category = _GUIDED_INCIDENTS[section]
    scenario = _SCENARIOS_BY_ID[category]
    st.markdown(f"#### 🔎 Guided Incident: {CATEGORY_LABELS[category]}")
    guidance_panel.render_task_intro(
        "Walk through the evidence for this specific incident.",
        why="Seeing exactly how each cause surfaces prepares you for the final challenge, where nothing will be labeled.",
    )
    _mark_viewed(instance_id)

    with st.expander("🔧 Check the relevant evidence"):
        st.markdown(f"High BER: {'⚠️ Yes' if scenario['high_ber'] else 'No'}")
        st.markdown(f"Collisions detected: {'⚠️ Yes' if scenario['collisions_detected'] else 'No'}")
        st.markdown(f"Receiver overloaded: {'⚠️ Yes' if scenario['receiver_overloaded'] else 'No'}")
        st.markdown(f"Window too small for BDP: {'⚠️ Yes' if scenario['window_too_small'] else 'No'}")
    with st.expander("📦 Run the full diagnosis"):
        result = diagnose_datalink_incident(scenario["high_ber"], scenario["retransmissions_high"], scenario["receiver_overloaded"], scenario["collisions_detected"], scenario["window_too_small"])
        st.error(result["reason"])

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided incident, or move on to the independent challenge once you've seen enough.")


# --- Final Independent Challenge -------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("dl_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("dl_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ Diagnose the Data-Link Fault")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info("**INCIDENT**\n\nThroughput on a link is far below expected. Investigate BER statistics, the collision log, receiver buffer status, and window vs. BDP analysis - in whatever order you choose - before diagnosing the root cause.")
    st.caption("The symptom (low throughput) doesn't tell you which layer of the problem you're looking at.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"dl_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "ber_stats":
                st.markdown("BER elevated: " + ("⚠️ Yes" if scenario["high_ber"] else "No - within normal range"))
            elif tool_id == "collision_log":
                st.markdown("Collisions detected: " + ("⚠️ Yes, actively occurring" if scenario["collisions_detected"] else "None observed"))
            elif tool_id == "receiver_buffer":
                st.markdown("Receiver buffer: " + ("⚠️ Consistently near capacity" if scenario["receiver_overloaded"] else "Normal"))
            elif tool_id == "window_analysis":
                st.markdown("Window vs. BDP: " + ("⚠️ Window is smaller than the link's BDP" if scenario["window_too_small"] else "Window is adequate for the link's BDP"))
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"dl_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["dl_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"dl_ts_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diag")
    fix = st.text_area("Proposed fix", key=f"{key}_fix", height=70)

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        state.update({"submitted": True, "selected_category": selected_category, "correct": selected_category == scenario["category"], "fix": fix})
        st.rerun()


def _render_result(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("**Diagnosis**")
    if state["correct"]:
        st.success(f"Correct - {CATEGORY_LABELS[scenario['category']]}.")
    else:
        st.error(f"Not quite. You diagnosed **{CATEGORY_LABELS[state['selected_category']]}**, but the actual cause was **{CATEGORY_LABELS[scenario['category']]}**.")

    st.markdown("**Mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("Re-checking BER, collision activity, receiver buffer status, and window sizing after the fix should all show healthy, consistent results.")


_SECTION_RENDERERS = {"workflow": _render_workflow, "final_challenge": _render_final_challenge}