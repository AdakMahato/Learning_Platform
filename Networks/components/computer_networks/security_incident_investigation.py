"""Security log investigation, evidence correlation, guided incidents, and the final challenge.

Mirrors the architecture of this platform's other diagnostic challenges
(components.computer_networks.diagnostic_challenge, components.computer_networks.website_diagnostic_challenge,
components.computer_networks.game_diagnostic_challenge, components.computer_networks.routing_diagnostic_challenge,
components.computer_networks.dhcp_failure_lab, components.computer_networks.cli_challenge,
components.computer_networks.nat_troubleshooting, components.computer_networks.firewall_troubleshooting): a
scenario bank with genuinely distinct root causes, free investigation
order, and detailed evidence-based feedback - adapted for a
multi-symptom security incident requiring evidence correlation.

    Investigation
          v
    Scenario bank (this module) - each scenario populates the same set
    of investigation tools (ARP, DHCP, DNS, Auth, Traffic) with either
    normal or anomalous evidence
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel

CATEGORIES: tuple[str, ...] = (
    "rogue_dhcp", "arp_spoofing", "dns_manipulation", "account_compromise", "traffic_flood", "correlated_multi",
)

CATEGORY_LABELS: dict[str, str] = {
    "rogue_dhcp": "Rogue DHCP server providing malicious configuration",
    "arp_spoofing": "ARP spoofing redirecting local traffic",
    "dns_manipulation": "DNS manipulation redirecting users to the wrong server",
    "account_compromise": "Compromised account credentials",
    "traffic_flood": "Traffic flood causing service degradation (DoS)",
    "correlated_multi": "Multiple coordinated symptoms - correlate the evidence rather than treating them separately",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "rogue_dhcp": ("Rogue DHCP", "The DHCP evidence shows a second, unauthorized server providing a malicious gateway/DNS - exactly the rogue-DHCP mechanism you investigated earlier, now discovered through log correlation instead of a guided walkthrough."),
    "arp_spoofing": ("ARP spoofing", "The ARP table shows the gateway's IP mapped to an unexpected MAC address - the same signature from the ARP spoofing simulation, now found as real evidence in a broader incident."),
    "dns_manipulation": ("DNS manipulation", "DNS evidence shows a resolution result that doesn't match the expected, legitimate address - redirecting users without their awareness."),
    "account_compromise": ("Account compromise", "Authentication logs show a pattern (repeated failures followed by an unusual successful login) that suggests a compromised account rather than a normal user simply mistyping a password once."),
    "traffic_flood": ("Denial of service", "Traffic evidence shows offered load well beyond capacity - a deliberate flood, not organic growth, given the timing and magnitude."),
    "correlated_multi": ("Evidence correlation", "No single piece of evidence tells the whole story here - the ARP, DHCP, and DNS anomalies occurring within moments of each other is itself the key evidence, pointing to a coordinated incident rather than several unrelated coincidences."),
}


def _scenario_tools(overrides: dict[str, str]) -> dict[str, str]:
    base = {"arp": "Normal - gateway MAC matches expected value.", "dhcp": "Normal - single authorized DHCP server observed.",
            "dns": "Normal - resolution matches expected address.", "auth": "Normal - no unusual login pattern.",
            "traffic": "Normal - traffic within expected capacity."}
    return {**base, **overrides}


SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "rogue_dhcp", "category": "rogue_dhcp",
     "tools": _scenario_tools({"dhcp": "⚠️ Two DHCP servers observed responding to the same Discover - one unauthorized, offering gateway 192.168.1.250 instead of the legitimate 192.168.1.1."})},
    {"id": "arp_spoofing", "category": "arp_spoofing",
     "tools": _scenario_tools({"arp": "⚠️ Gateway IP 192.168.1.1 now maps to EE:EE:EE:EE:EE:EE - not the known legitimate router MAC AA:AA:AA:AA:AA:AA."})},
    {"id": "dns_manipulation", "category": "dns_manipulation",
     "tools": _scenario_tools({"dns": "⚠️ example.com resolved to 203.0.113.50 - the expected, legitimate address is 93.184.216.34."})},
    {"id": "account_compromise", "category": "account_compromise",
     "tools": _scenario_tools({"auth": "⚠️ 4 failed logins for 'faculty02' within 2 minutes, followed by a successful login from an unfamiliar source address."})},
    {"id": "traffic_flood", "category": "traffic_flood",
     "tools": _scenario_tools({"traffic": "⚠️ Offered load reached 1,300 requests/sec against a 1,000 requests/sec capacity - a sudden spike, not gradual growth."})},
    {"id": "correlated_multi", "category": "correlated_multi",
     "tools": _scenario_tools({
         "arp": "⚠️ Gateway IP briefly mapped to an unexpected MAC at 10:20.",
         "dhcp": "⚠️ An unauthorized DHCP server was active at 10:21.",
         "dns": "⚠️ A DNS anomaly was logged at 10:22.",
     })},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("arp", "🔗 ARP Table"), ("dhcp", "📡 DHCP Status"), ("dns", "🌐 DNS Status"),
    ("auth", "🔑 Authentication Logs"), ("traffic", "📊 Traffic / Performance"),
)

EVIDENCE_TIMELINE: list[dict[str, str]] = [
    {"time": "10:20", "event": "DHCP anomaly - unauthorized server observed"},
    {"time": "10:21", "event": "ARP anomaly - unexpected gateway MAC"},
    {"time": "10:22", "event": "DNS anomaly - unexpected resolution result"},
    {"time": "10:23", "event": "User complaint received"},
    {"time": "10:24", "event": "Authentication anomaly - unusual login pattern"},
]

_SECURITY_LOG: list[dict[str, str]] = [
    {"time": "10:31", "event": "Successful login", "user": "student01"},
    {"time": "10:32", "event": "Failed login", "user": "faculty02"},
    {"time": "10:33", "event": "Failed login", "user": "faculty02"},
    {"time": "10:34", "event": "Failed login", "user": "faculty02"},
    {"time": "10:35", "event": "Successful login from unusual source", "user": "faculty02"},
]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "log_investigation")
    if section == "log_investigation":
        _render_log_investigation(instance_id)
    elif section == "evidence_timeline":
        _render_evidence_timeline(instance_id)
    elif section.startswith("guided_incident_"):
        _render_guided_incident(instance_id, section)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown security_incident_investigation section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("security_incident_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("security_incident_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("security_incident_viewed", {})[instance_id] = True


# --- Section 1: Log Investigation -----------------------------------------


def _render_log_investigation(instance_id: str) -> None:
    st.markdown("#### 📋 Security Log Investigation")
    key = f"security_incident_{instance_id}_log"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Filter this authentication log by user, and think about what the pattern suggests.",
            why="Real investigations rarely start with a clear answer - they start with a log that needs to be examined critically.",
            look_for="Whether the pattern of repeated failures followed by success looks like normal user behavior.",
        )
    st.session_state[key] = True
    _mark_viewed(instance_id)

    user_filter = st.selectbox("Filter by user", ["All users"] + sorted({e["user"] for e in _SECURITY_LOG}), key=f"{key}_filter")
    entries = _SECURITY_LOG if user_filter == "All users" else [e for e in _SECURITY_LOG if e["user"] == user_filter]
    st.table({"Time": [e["time"] for e in entries], "User": [e["user"] for e in entries], "Event": [e["event"] for e in entries]})

    st.markdown("**What would you investigate here?**")
    st.caption("An unusual pattern like this deserves attention - but by itself, it doesn't automatically prove compromise. Context (source address, whether MFA was used, whether this user typically logs in from this location) matters too.")

    guidance_panel.render_next_step("See how this single piece of evidence fits into a broader timeline of events.")


# --- Section 2: Evidence Timeline -------------------------------------


def _render_evidence_timeline(instance_id: str) -> None:
    st.markdown("#### 🕐 Evidence Timeline")
    key = f"security_incident_{instance_id}_timeline"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click through each event in this timeline and consider whether they could be related.",
            why="A single log entry rarely tells the whole story - correlating multiple sources by when they happened is often what actually reveals a real incident.",
            look_for="How close together in time these events occurred.",
        )
    st.session_state[key] = True
    _mark_viewed(instance_id)

    for event in EVIDENCE_TIMELINE:
        st.markdown(f"**{event['time']}** — {event['event']}")

    st.markdown("**Could these events be related?**")
    answer = st.radio("Your assessment", ["Definitely coincidence - too different to be related", "Worth investigating as potentially related, given how close together they occurred", "Impossible to say anything without more evidence"],
                       key=f"{key}_answer", index=None)
    if answer:
        st.caption("The middle option reflects good practice: proximity in time is a real reason to investigate correlation, without yet assuming certainty.")

    guidance_panel.render_explanation(
        "Correlating evidence - rather than examining each log source in total isolation - is exactly "
        "what turns a handful of individually-explainable oddities into a coherent incident story. "
        "Five events within five minutes of each other is a meaningfully different picture than the "
        "same five events spread across five unrelated days."
    )
    guidance_panel.render_next_step("Walk through several guided incidents, each with a genuinely different underlying cause.")


# --- Section 3: Guided Incidents (A-E) -------------------------------------

_GUIDED_INCIDENTS: dict[str, dict[str, str]] = {
    "guided_incident_a": {
        "title": "Guided Incident A: Unexpected Gateway Information", "category": "rogue_dhcp",
        "narrative": "Several users report their devices show a gateway address that doesn't match the one IT actually configured.",
        "tool_label": "dhcp", "tool_name": "DHCP Status",
    },
    "guided_incident_b": {
        "title": "Guided Incident B: Unusual ARP Activity", "category": "arp_spoofing",
        "narrative": "A switch reports the gateway's IP address now maps to a MAC address nobody recognizes.",
        "tool_label": "arp", "tool_name": "ARP Table",
    },
    "guided_incident_c": {
        "title": "Guided Incident C: Suspicious DNS Results", "category": "dns_manipulation",
        "narrative": "A user reports a familiar website looks different than usual after typing the normal address.",
        "tool_label": "dns", "tool_name": "DNS Status",
    },
    "guided_incident_d": {
        "title": "Guided Incident D: Suspicious Logins", "category": "account_compromise",
        "narrative": "An account shows several failed login attempts followed by an unexpected successful one.",
        "tool_label": "auth", "tool_name": "Authentication Logs",
    },
    "guided_incident_e": {
        "title": "Guided Incident E: Availability Problem", "category": "traffic_flood",
        "narrative": "A service that was working fine an hour ago is now barely responding, with traffic far above its usual levels.",
        "tool_label": "traffic", "tool_name": "Traffic / Performance",
    },
}


def _render_guided_incident(instance_id: str, section: str) -> None:
    incident = _GUIDED_INCIDENTS[section]
    scenario = _SCENARIOS_BY_ID[incident["category"]]

    st.markdown(f"#### 🔎 {incident['title']}")
    guidance_panel.render_task_intro(
        f"Walk through this incident: {incident['narrative']}",
        why="Seeing exactly how each specific attack type surfaces as evidence prepares you for the independent investigation ahead, where nothing will be labeled for you.",
        look_for=f"What the {incident['tool_name']} evidence specifically shows.",
    )
    _mark_viewed(instance_id)

    with st.expander(f"🔧 Check {incident['tool_name']}"):
        st.markdown(scenario["tools"][incident["tool_label"]])

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[incident['category']]}")
    topic, summary = CONCEPT_REVIEW[incident["category"]]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided incident, or move on to the independent investigation once you've seen enough.")


# --- Section 4: Final Independent Challenge --------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("security_incident_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("security_incident_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🚨 Independent Security Investigation")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info(
        "**INCIDENT — \"Something Strange Is Happening\"**\n\n"
        "The network team reports several possible symptoms: unusual gateway information for some "
        "users, suspicious DNS responses, unusual ARP activity on one switch, anomalous authentication "
        "activity, and a brief performance degradation. Investigate using the tools below, in any "
        "order, and determine what's actually going on."
    )
    st.caption("Nothing is pre-labeled - not every symptom is necessarily part of the same issue.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"security_incident_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            st.markdown(scenario["tools"][tool_id])
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"security_incident_{instance_id}_{state['attempt']}_new"):
            st.session_state["security_incident_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"security_incident_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the likely security issue?", labels, key=f"{key}_diag")
    cia_affected = st.multiselect("Which CIA properties are affected?", ["Confidentiality", "Integrity", "Availability"], key=f"{key}_cia")
    containment = st.text_area("Recommended immediate containment", key=f"{key}_containment", height=70)
    remediation = st.text_area("Recommended longer-term remediation", key=f"{key}_remediation", height=70)

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        state.update({
            "submitted": True, "selected_category": selected_category,
            "correct": selected_category == scenario["category"], "cia_affected": cia_affected,
            "containment": containment, "remediation": remediation,
        })
        st.rerun()


def _render_result(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("**Diagnosis**")
    if state["correct"]:
        st.success(f"Correct - {CATEGORY_LABELS[scenario['category']]}.")
    else:
        st.error(f"Not quite. You diagnosed **{CATEGORY_LABELS[state['selected_category']]}**, but the actual issue was **{CATEGORY_LABELS[scenario['category']]}**.")

    st.markdown("**Evidence**")
    for tool_id, label in TOOLS:
        evidence = scenario["tools"][tool_id]
        marker = "⚠️" if evidence.startswith("⚠️") else "○"
        st.markdown(f"{marker} **{label}:** {evidence}")

    st.markdown("**Attack mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("cia_affected"):
        st.markdown("**Security impact (your answer)**")
        st.caption(", ".join(state["cia_affected"]))

    if state.get("containment", "").strip():
        st.markdown("**Your proposed containment**")
        st.caption(state["containment"])
    if state.get("remediation", "").strip():
        st.markdown("**Your proposed remediation**")
        st.caption(state["remediation"])

    st.markdown("**Verification**")
    st.success("With containment and remediation applied, re-checking the same tools should show every indicator returning to its normal state.")

    st.markdown("**Lesson**")
    st.caption("This incident demonstrated evidence-based investigation: gathering data from multiple independent sources before concluding what actually happened, rather than assuming based on the first symptom noticed.")