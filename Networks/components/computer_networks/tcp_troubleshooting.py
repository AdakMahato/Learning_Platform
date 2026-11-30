"""Transport-layer troubleshooting: the systematic workflow, guided incidents, and the final independent challenge.

Mirrors the architecture of this platform's other diagnostic challenges,
built entirely on components.computer_networks.transport_model.diagnose_transport_incident.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.transport_model import diagnose_transport_incident

_WORKFLOW_STEPS = [
    "Did the three-way handshake actually complete?", "Is the sender constrained by cwnd (congestion) or rwnd (flow control)?",
    "Are retransmissions elevated without cwnd or rwnd being the binding constraint?",
    "Is there an MSS/MTU mismatch causing excessive fragmentation?",
    "Is a firewall, NAT, or unreachable service involved before transport even comes into play?",
]

CATEGORIES: tuple[str, ...] = ("handshake_failed", "congestion_limited", "receiver_limited", "high_retransmissions", "mss_mismatch")

CATEGORY_LABELS: dict[str, str] = {
    "handshake_failed": "The three-way handshake never completed",
    "congestion_limited": "The connection is congestion-limited (cwnd), not receiver-limited",
    "receiver_limited": "The connection is receiver-limited (rwnd), not congestion-limited",
    "high_retransmissions": "Elevated retransmissions from actual packet loss on the path",
    "mss_mismatch": "An MSS/MTU mismatch is reducing effective throughput",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "handshake_failed": ("Handshake vs. data-transfer problems", "If SYN/SYN-ACK/ACK never completed, this is a connectivity/firewall/service-availability problem - not a windowing or congestion issue, since the connection never reached ESTABLISHED at all."),
    "congestion_limited": ("Flow control vs. congestion control", "cwnd being the binding constraint means the network path - not the receiver - is limiting throughput. rwnd could be enormous and it wouldn't matter."),
    "receiver_limited": ("Flow control vs. congestion control", "rwnd being the binding constraint means the receiver itself - not network congestion - is limiting throughput. A larger cwnd wouldn't help until the receiver can accept more data."),
    "high_retransmissions": ("Retransmission without a windowing cause", "Elevated retransmissions with neither cwnd nor rwnd as the binding constraint point directly toward genuine packet loss on the path, not a receiver or congestion-window limitation."),
    "mss_mismatch": ("MSS and effective throughput", "An MSS/MTU mismatch can force excessive fragmentation or inefficient segmentation - a real throughput problem with a completely different fix than any windowing issue."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "handshake_failed", "category": "handshake_failed", "handshake_failed": True, "receiver_limited": False, "congestion_limited": False, "high_retransmissions": False, "small_mss_mismatch": False},
    {"id": "congestion_limited", "category": "congestion_limited", "handshake_failed": False, "receiver_limited": False, "congestion_limited": True, "high_retransmissions": False, "small_mss_mismatch": False},
    {"id": "receiver_limited", "category": "receiver_limited", "handshake_failed": False, "receiver_limited": True, "congestion_limited": False, "high_retransmissions": False, "small_mss_mismatch": False},
    {"id": "high_retransmissions", "category": "high_retransmissions", "handshake_failed": False, "receiver_limited": False, "congestion_limited": False, "high_retransmissions": True, "small_mss_mismatch": False},
    {"id": "mss_mismatch", "category": "mss_mismatch", "handshake_failed": False, "receiver_limited": False, "congestion_limited": False, "high_retransmissions": False, "small_mss_mismatch": True},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("handshake_log", "🤝 Handshake Log"), ("window_analysis", "🪟 cwnd vs. rwnd Analysis"),
    ("retransmission_log", "🔄 Retransmission Log"), ("mss_check", "📏 MSS/MTU Check"),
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
        st.error(f"Unknown tcp_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("tcp_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("tcp_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("tcp_ts_viewed", {})[instance_id] = True


# --- Section: Workflow -----------------------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 Transport Troubleshooting Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic diagnostic order.",
        why="\"The connection is established, but the transfer is slow\" can have several genuinely different causes - checking in order prevents jumping to conclusions.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_next_step("Apply this workflow to several guided incidents, each with a genuinely different cause.")


# --- Guided Incidents ------------------------------------------------

_GUIDED_INCIDENTS = {
    "guided_incident_handshake": "handshake_failed", "guided_incident_congestion": "congestion_limited",
    "guided_incident_receiver": "receiver_limited",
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
        st.markdown(f"Handshake completed: {'❌ No' if scenario['handshake_failed'] else '✅ Yes'}")
        st.markdown(f"Congestion-limited (cwnd): {'⚠️ Yes' if scenario['congestion_limited'] else 'No'}")
        st.markdown(f"Receiver-limited (rwnd): {'⚠️ Yes' if scenario['receiver_limited'] else 'No'}")
        st.markdown(f"Elevated retransmissions: {'⚠️ Yes' if scenario['high_retransmissions'] else 'No'}")
    with st.expander("📦 Run the full diagnosis"):
        result = diagnose_transport_incident(scenario["handshake_failed"], scenario["receiver_limited"], scenario["congestion_limited"], scenario["high_retransmissions"], scenario["small_mss_mismatch"])
        st.error(result["reason"])

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided incident, or move on to the independent challenge once you've seen enough.")


# --- Final Independent Challenge -------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("tcp_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("tcp_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ The Connection Is Established, But the Transfer Is Slow")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info("**INCIDENT**\n\nDNS works, the TCP handshake succeeded, the application is running - but throughput is far below expected. Investigate the handshake log, cwnd vs. rwnd analysis, retransmission log, and MSS/MTU check - in whatever order you choose - before diagnosing the root cause.")
    st.caption("Established doesn't mean healthy - the symptoms alone don't tell you which layer of the problem you're looking at.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"tcp_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "handshake_log":
                st.markdown("Handshake completed: " + ("❌ No - SYN sent, no SYN-ACK returned" if scenario["handshake_failed"] else "✅ Yes - ESTABLISHED"))
            elif tool_id == "window_analysis":
                st.markdown(f"cwnd is the binding constraint: {'⚠️ Yes' if scenario['congestion_limited'] else 'No'}")
                st.markdown(f"rwnd is the binding constraint: {'⚠️ Yes' if scenario['receiver_limited'] else 'No'}")
            elif tool_id == "retransmission_log":
                st.markdown("Retransmission rate: " + ("⚠️ Elevated" if scenario["high_retransmissions"] else "Normal"))
            elif tool_id == "mss_check":
                st.markdown("MSS/MTU mismatch detected: " + ("⚠️ Yes" if scenario["small_mss_mismatch"] else "No"))
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"tcp_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["tcp_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"tcp_ts_{instance_id}_{state['attempt']}"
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
    st.success("Re-checking the handshake log, cwnd/rwnd analysis, retransmission log, and MSS/MTU after the fix should all show healthy, consistent results.")


_SECTION_RENDERERS = {"workflow": _render_workflow, "final_challenge": _render_final_challenge}