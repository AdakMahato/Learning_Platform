"""QoS troubleshooting: the systematic workflow, guided incidents, and the final independent challenge.

Mirrors the architecture of this platform's other diagnostic challenges,
built entirely on components.computer_networks.qos_model.diagnose_qos_incident.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.qos_model import diagnose_qos_incident

_WORKFLOW_STEPS = [
    "Is the link actually oversubscribed (offered load > capacity)?", "Is voice traffic being classified as its own class?",
    "If classified, is it actually being scheduled with priority?", "Is the scheduler plain FIFO?",
    "If strict priority is used, is a lower class being starved?", "Is policing dropping legitimate, not just excess, traffic?",
    "What do the actual latency/jitter/loss numbers show, per class?",
]

CATEGORIES: tuple[str, ...] = ("link_oversubscription", "voice_not_classified", "voice_classified_not_prioritized", "fifo_causes_latency", "strict_priority_starvation", "policing_too_aggressive")

CATEGORY_LABELS: dict[str, str] = {
    "link_oversubscription": "The link is oversubscribed - no QoS policy can create the missing capacity",
    "voice_not_classified": "Voice traffic isn't being classified as its own class",
    "voice_classified_not_prioritized": "Voice is classified, but the scheduler isn't actually prioritizing it",
    "fifo_causes_latency": "Plain FIFO scheduling is causing voice to wait behind bulk traffic",
    "strict_priority_starvation": "Unrestricted strict priority is starving bulk/lower-priority traffic",
    "policing_too_aggressive": "Policing is dropping legitimate traffic, not just genuine excess",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "link_oversubscription": ("QoS doesn't create capacity", "Total demand genuinely exceeds the link's physical capacity - the only real fixes are increasing capacity, reducing demand, or accepting the trade-offs of managing contention, not another QoS tweak."),
    "voice_not_classified": ("Classification is the first step", "Without classification, voice receives identical treatment to everything else - scheduling policy can't help traffic it can't even recognize."),
    "voice_classified_not_prioritized": ("Marking is not scheduling", "Classification and marking alone change nothing about transmission order - something downstream has to actually act on that marking."),
    "fifo_causes_latency": ("FIFO treats every class identically", "Arrival order, not application need, determines service order under FIFO - exactly the problem this Workshop opened with."),
    "strict_priority_starvation": ("Priority's real trade-off", "Unrestricted strict priority can give one class the entire link, leaving nothing for everything else - exactly the starvation demonstrated directly earlier in this Workshop."),
    "policing_too_aggressive": ("Policing enforces immediately", "An overly strict policed rate drops traffic that was never actually excess - the configured rate itself needs reconsideration, not more aggressive classification."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "link_oversubscription", "category": "link_oversubscription", "fifo_used": True, "voice_classified": True, "voice_prioritized": True, "bulk_starved": False, "link_oversubscribed": True, "policing_too_aggressive": False},
    {"id": "voice_not_classified", "category": "voice_not_classified", "fifo_used": True, "voice_classified": False, "voice_prioritized": False, "bulk_starved": False, "link_oversubscribed": False, "policing_too_aggressive": False},
    {"id": "voice_classified_not_prioritized", "category": "voice_classified_not_prioritized", "fifo_used": False, "voice_classified": True, "voice_prioritized": False, "bulk_starved": False, "link_oversubscribed": False, "policing_too_aggressive": False},
    {"id": "fifo_causes_latency", "category": "fifo_causes_latency", "fifo_used": True, "voice_classified": True, "voice_prioritized": True, "bulk_starved": False, "link_oversubscribed": False, "policing_too_aggressive": False},
    {"id": "strict_priority_starvation", "category": "strict_priority_starvation", "fifo_used": False, "voice_classified": True, "voice_prioritized": True, "bulk_starved": True, "link_oversubscribed": False, "policing_too_aggressive": False},
    {"id": "policing_too_aggressive", "category": "policing_too_aggressive", "fifo_used": False, "voice_classified": True, "voice_prioritized": True, "bulk_starved": False, "link_oversubscribed": False, "policing_too_aggressive": True},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("load", "📊 Offered Load vs. Capacity"), ("classification", "🔍 Classification Status"),
    ("scheduling", "⚖️ Scheduling Policy"), ("per_class_stats", "📈 Per-Class Latency/Loss"),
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
        st.error(f"Unknown qos_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("qos_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("qos_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("qos_ts_viewed", {})[instance_id] = True


# --- Section: Workflow -----------------------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 QoS Diagnostic Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic diagnostic order.",
        why="\"The network is fast, but the calls are terrible\" can have several genuinely different causes - checking in order prevents jumping to conclusions.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_next_step("Apply this workflow to several guided incidents, each with a genuinely different cause.")


# --- Guided Incidents ------------------------------------------------

_GUIDED_INCIDENTS = {
    "guided_incident_not_classified": "voice_not_classified", "guided_incident_fifo": "fifo_causes_latency",
    "guided_incident_starvation": "strict_priority_starvation",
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

    with st.expander("🔧 Check classification and scheduling status"):
        st.markdown(f"Voice classified: {'✅' if scenario['voice_classified'] else '❌'}")
        st.markdown(f"Voice prioritized: {'✅' if scenario['voice_prioritized'] else '❌'}")
        st.markdown(f"Scheduler: {'FIFO' if scenario['fifo_used'] else 'Priority/Weighted'}")
        st.markdown(f"Bulk starved: {'⚠️ Yes' if scenario['bulk_starved'] else 'No'}")
    with st.expander("📦 Run the full diagnosis"):
        result = diagnose_qos_incident(scenario["fifo_used"], scenario["voice_classified"], scenario["voice_prioritized"], scenario["bulk_starved"], scenario["link_oversubscribed"], scenario["policing_too_aggressive"])
        st.error(result["reason"])

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided incident, or move on to the independent challenge once you've seen enough.")


# --- Final Independent Challenge -------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("qos_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("qos_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ The Network Is Fast, But the Calls Are Terrible")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info("**INCIDENT**\n\nA campus has a 1 Gbps core but a 100 Mbps WAN bottleneck. VoIP jitter is high, video occasionally freezes, but file transfers are fast and average bandwidth looks fine. Investigate offered load, classification status, scheduling policy, and per-class stats - in any order - before diagnosing the root cause.")
    st.caption("The symptoms don't tell you which layer is actually at fault.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"qos_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "load":
                st.markdown("Link oversubscribed: " + ("⚠️ Yes - offered load exceeds capacity" if scenario["link_oversubscribed"] else "No - offered load is within capacity"))
            elif tool_id == "classification":
                st.markdown(f"Voice classified: {'✅' if scenario['voice_classified'] else '❌ not recognized as its own class'}")
            elif tool_id == "scheduling":
                st.markdown(f"Scheduler: {'FIFO (no differentiation)' if scenario['fifo_used'] else 'Priority/Weighted'}")
                st.markdown(f"Voice prioritized: {'✅' if scenario['voice_prioritized'] else '❌'}")
                st.markdown(f"Bulk starved: {'⚠️ Yes' if scenario['bulk_starved'] else 'No'}")
            elif tool_id == "per_class_stats":
                st.markdown(f"Policing dropping legitimate traffic: {'⚠️ Yes' if scenario['policing_too_aggressive'] else 'No'}")
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"qos_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["qos_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"qos_ts_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diag")
    fix = st.text_area("Proposed fix and its trade-off", key=f"{key}_fix", height=70)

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
    st.success("Re-checking offered load, classification, scheduling, and per-class stats after the fix should show voice latency/jitter within target, without unnecessarily starving other classes.")


_SECTION_RENDERERS = {"workflow": _render_workflow, "final_challenge": _render_final_challenge}