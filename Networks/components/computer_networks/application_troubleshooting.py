"""Application-services troubleshooting: the systematic workflow, service matrix,
guided incidents, and the final independent challenge.

Mirrors the architecture of this platform's other diagnostic challenges,
built entirely on components.computer_networks.application_services_model.diagnose_application_incident.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.application_services_model import diagnose_application_incident

_WORKFLOW_STEPS = [
    "Is the application actually running?", "Does DNS resolve the destination name?",
    "Is the destination IP reachable, and is the TCP/UDP port itself reachable (not blocked by a firewall)?",
    "Is the service actually listening on that port?", "Is the correct application protocol being used?",
    "Is the server responding, and if so, is it returning an error?",
    "For protocols with a separate data channel (like FTP): is that specific channel blocked, even if control succeeded?",
]

CATEGORIES: tuple[str, ...] = ("dns_failure", "port_unreachable", "service_not_listening", "data_channel_blocked", "application_error")

CATEGORY_LABELS: dict[str, str] = {
    "dns_failure": "DNS never resolved the destination name",
    "port_unreachable": "The destination port is unreachable (firewall/routing/NAT)",
    "service_not_listening": "The port is reachable, but nothing is listening on it",
    "data_channel_blocked": "The control connection succeeded, but the separate data channel is blocked",
    "application_error": "Transport connected fine, but the application itself returned an error",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "dns_failure": ("DNS comes before everything else", "If the name never resolves, transport and application logic are never even reached - this is purely a naming problem."),
    "port_unreachable": ("Port reachability is a network/policy question", "An unreachable port points to firewall, routing, or NAT - not the application itself, which was never actually contacted."),
    "service_not_listening": ("Reachable does not mean running", "The network path can be perfectly healthy while the service process itself is down or misconfigured - a genuinely different failure than a blocked port."),
    "data_channel_blocked": ("Control and data channels can fail independently", "This is exactly the FTP control-vs-data scenario from earlier - one channel succeeding says nothing about the other."),
    "application_error": ("Port reachable does not mean application healthy", "Transport-layer success and application-layer health are separate questions - a reachable, responding service can still return an error."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "dns_failure", "category": "dns_failure", "dns_failed": True, "port_unreachable": False, "service_not_listening": False, "application_error": False, "data_channel_blocked": False},
    {"id": "port_unreachable", "category": "port_unreachable", "dns_failed": False, "port_unreachable": True, "service_not_listening": False, "application_error": False, "data_channel_blocked": False},
    {"id": "service_not_listening", "category": "service_not_listening", "dns_failed": False, "port_unreachable": False, "service_not_listening": True, "application_error": False, "data_channel_blocked": False},
    {"id": "data_channel_blocked", "category": "data_channel_blocked", "dns_failed": False, "port_unreachable": False, "service_not_listening": False, "application_error": False, "data_channel_blocked": True},
    {"id": "application_error", "category": "application_error", "dns_failed": False, "port_unreachable": False, "service_not_listening": False, "application_error": True, "data_channel_blocked": False},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("dns_check", "🌐 DNS Check"), ("port_check", "🔌 Port Reachability"),
    ("service_check", "🖥️ Service Listening Status"), ("data_channel_check", "📦 Data Channel Status"),
    ("app_response_check", "📋 Application Response"),
)

_SERVICE_MATRIX: tuple[dict[str, str], ...] = (
    {"Service": "FTP", "Protocol": "FTP", "Transport": "TCP", "Common Port": "21 (+ data)", "Purpose": "File transfer"},
    {"Service": "SFTP", "Protocol": "SFTP (over SSH)", "Transport": "TCP", "Common Port": "22", "Purpose": "Secure file transfer"},
    {"Service": "Email submission", "Protocol": "SMTP", "Transport": "TCP", "Common Port": "587 (or 25/465)", "Purpose": "Send/relay mail"},
    {"Service": "Mail retrieval (download)", "Protocol": "POP3", "Transport": "TCP", "Common Port": "110", "Purpose": "Download mail"},
    {"Service": "Mail retrieval (sync)", "Protocol": "IMAP", "Transport": "TCP", "Common Port": "143", "Purpose": "Synchronized mailbox access"},
    {"Service": "Web (plain)", "Protocol": "HTTP", "Transport": "TCP", "Common Port": "80", "Purpose": "Web content"},
    {"Service": "Web (secure)", "Protocol": "HTTPS", "Transport": "TCP", "Common Port": "443", "Purpose": "Secure web content"},
    {"Service": "Monitoring", "Protocol": "SNMP", "Transport": "UDP", "Common Port": "161/162", "Purpose": "Network device monitoring"},
    {"Service": "Name resolution", "Protocol": "DNS", "Transport": "UDP/TCP", "Common Port": "53", "Purpose": "Name-to-address resolution"},
    {"Service": "Remote access", "Protocol": "SSH", "Transport": "TCP", "Common Port": "22", "Purpose": "Secure remote shell/file access"},
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "workflow")
    if section == "workflow":
        _render_workflow(instance_id)
    elif section == "service_matrix":
        _render_service_matrix(instance_id)
    elif section.startswith("guided_incident_"):
        _render_guided_incident(instance_id, section)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown application_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("app_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("app_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("app_ts_viewed", {})[instance_id] = True


# --- Section: Workflow -----------------------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 Application-Service Diagnostic Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic diagnostic order.",
        why="This connects every layer covered across this entire course - symptoms alone don't tell you which layer actually failed.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")
    st.caption("Let the actual evidence guide which layer you check first - don't assume you must always start from the bottom of the stack.")

    guidance_panel.render_next_step("Review the full service/protocol/port reference before the guided incidents.")


# --- Section: Service Matrix -------------------------------------------


def _render_service_matrix(instance_id: str) -> None:
    st.markdown("#### 📊 Application Service Matrix")
    guidance_panel.render_task_intro(
        "Review every service covered in this Workshop side by side.",
        why="This is your reference table for the guided incidents and final challenge ahead.",
    )
    _mark_viewed(instance_id)

    st.table({
        "Service": [r["Service"] for r in _SERVICE_MATRIX], "Protocol": [r["Protocol"] for r in _SERVICE_MATRIX],
        "Transport": [r["Transport"] for r in _SERVICE_MATRIX], "Common Port": [r["Common Port"] for r in _SERVICE_MATRIX],
        "Purpose": [r["Purpose"] for r in _SERVICE_MATRIX],
    })
    st.caption("None of these default ports are immutable - administrators can and do configure services differently.")

    guidance_panel.render_next_step("Apply the diagnostic workflow to several guided incidents, each with a genuinely different cause.")


# --- Guided Incidents ------------------------------------------------

_GUIDED_INCIDENTS = {
    "guided_incident_dns": "dns_failure", "guided_incident_data_channel": "data_channel_blocked",
    "guided_incident_app_error": "application_error",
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
        st.markdown(f"DNS resolved: {'❌ No' if scenario['dns_failed'] else '✅ Yes'}")
        st.markdown(f"Port reachable: {'❌ No' if scenario['port_unreachable'] else '✅ Yes'}")
        st.markdown(f"Service listening: {'❌ No' if scenario['service_not_listening'] else '✅ Yes'}")
        st.markdown(f"Data channel: {'❌ Blocked' if scenario['data_channel_blocked'] else '✅ OK'}")
        st.markdown(f"Application response: {'❌ Error' if scenario['application_error'] else '✅ OK'}")
    with st.expander("📦 Run the full diagnosis"):
        result = diagnose_application_incident(scenario["dns_failed"], scenario["port_unreachable"], scenario["service_not_listening"], scenario["application_error"], scenario["data_channel_blocked"])
        st.error(result["reason"])

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided incident, or move on to the independent challenge once you've seen enough.")


# --- Final Independent Challenge -------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("app_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("app_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ The Service Is Up... But It Still Doesn't Work")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info("**INCIDENT**\n\nA university application service is reported broken. Investigate DNS, port reachability, service listening status, data channel status, and the application's own response - in whatever order you choose - before diagnosing the root cause.")
    st.caption("The symptom alone doesn't tell you which layer actually failed - that's exactly why the workflow exists.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"app_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "dns_check":
                st.markdown("DNS resolution: " + ("❌ Failed" if scenario["dns_failed"] else "✅ Resolved"))
            elif tool_id == "port_check":
                st.markdown("Port reachability: " + ("❌ Unreachable" if scenario["port_unreachable"] else "✅ Reachable"))
            elif tool_id == "service_check":
                st.markdown("Service listening: " + ("❌ Not listening" if scenario["service_not_listening"] else "✅ Listening"))
            elif tool_id == "data_channel_check":
                st.markdown("Data channel: " + ("❌ Blocked" if scenario["data_channel_blocked"] else "✅ OK"))
            elif tool_id == "app_response_check":
                st.markdown("Application response: " + ("❌ Error returned" if scenario["application_error"] else "✅ Healthy"))
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"app_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["app_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"app_ts_{instance_id}_{state['attempt']}"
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
    st.success("Re-checking DNS, port reachability, service listening status, data channel status, and the application's own response after the fix should all show healthy, consistent results.")


_SECTION_RENDERERS = {"workflow": _render_workflow, "service_matrix": _render_service_matrix, "final_challenge": _render_final_challenge}