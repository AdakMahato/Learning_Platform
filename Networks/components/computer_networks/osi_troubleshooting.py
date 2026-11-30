"""Layered, evidence-based troubleshooting, and the final "Read the
Network" master challenge - explicitly teaching evidence-based reasoning,
not "always start at Layer 1."

    Workshop / Sandbox
          v
    components.computer_networks.osi_resource_links (navigation to the real detailed resource)
          v
    Streamlit rendering
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.osi_resource_links import render_resource_link

# --- Section: Layered Troubleshooting (single scenario, evidence-based) ---

_EVIDENCE_ITEMS: tuple[tuple[str, str], ...] = (
    ("physical_link", "🔌 Physical Link Status"), ("ethernet", "🔗 Ethernet/Frame Status"),
    ("vlan", "🔀 VLAN Configuration"), ("stp", "🌳 STP/Port State"), ("ip_config", "🌐 IP Configuration"),
    ("route_table", "🧭 Route Table"), ("nat", "🔁 NAT Status"), ("firewall", "🛡️ Firewall Log"),
    ("dns", "🌍 DNS Resolution"), ("tcp", "🔗 TCP Connection State"), ("tls", "🔐 TLS/Certificate Status"), ("http", "📄 HTTP Response"),
)

_LAYERED_SCENARIO = {
    "symptom": "The website is not working.",
    "actual_evidence": {"dns": "❌ NXDOMAIN - the hostname doesn't resolve at all", "physical_link": "✅ Link is up", "ethernet": "✅ Frames flowing normally",
                         "vlan": "✅ Correct VLAN", "stp": "✅ Forwarding, no loop", "ip_config": "✅ Valid IP configuration", "route_table": "✅ Route exists",
                         "nat": "✅ Translation working", "firewall": "✅ No blocking rule matched", "tcp": "N/A - never attempted, since the name never resolved",
                         "tls": "N/A - never attempted", "http": "N/A - never attempted"},
    "layer": "Application", "technology": "DNS", "resource_activity_id": "dns_workshop",
    "cause": "The hostname never resolved - every layer below Application is actually healthy.",
    "fix": "Investigate the DNS configuration for this hostname - check the authoritative records and whether the zone is correctly configured.",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "layered_troubleshooting")
    if section == "layered_troubleshooting":
        _render_layered_troubleshooting(instance_id)
    elif section == "master_challenge":
        _render_master_challenge(instance_id)
    else:
        st.error(f"Unknown osi_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("osits_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    mc_state = st.session_state.get("osits_mc_instances", {}).get(instance_id)
    if mc_state is not None and "submitted" in mc_state:
        return bool(mc_state["submitted"])
    return False


# --- Section 1: Layered Troubleshooting -------------------------------


def _render_layered_troubleshooting(instance_id: str) -> None:
    st.markdown("#### 🔎 Troubleshoot by Layer")
    all_instances = st.session_state.setdefault("osits_instances", {})
    state = all_instances.setdefault(instance_id, {"inspected": set(), "submitted": False})

    if not state["inspected"]:
        guidance_panel.render_task_intro(
            "\"The website is not working.\" Investigate whatever evidence you think is actually relevant, in whatever order makes sense to you.",
            why="Real troubleshooting is evidence-based - it does not mean mechanically starting at Layer 1 every time.",
            look_for="Evidence that actually narrows things down, rather than checking everything exhaustively.",
        )

    tool_labels = ["— Select evidence to check —"] + [label for _, label in _EVIDENCE_ITEMS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"osits_{instance_id}_tool")
    if chosen != tool_labels[0]:
        evidence_id = next(eid for eid, label in _EVIDENCE_ITEMS if label == chosen)
        state["inspected"].add(evidence_id)
        with st.container(border=True):
            st.markdown(_LAYERED_SCENARIO["actual_evidence"].get(evidence_id, "No data available."))
        st.caption(f"Evidence checked so far: {', '.join(state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_layered_result(state)
        return

    if not state["inspected"]:
        st.caption("Check at least one piece of evidence before submitting your analysis.")
        return

    key = f"osits_{instance_id}"
    layer_answer = st.selectbox("Relevant layer", ["Physical", "Data Link", "Network", "Transport", "Application"], key=f"{key}_layer", index=None)
    technology_answer = st.text_input("Relevant technology/protocol", key=f"{key}_tech")
    cause_answer = st.text_area("Likely cause", key=f"{key}_cause", height=70)

    if st.button("Submit Analysis", key=f"{key}_submit"):
        state.update({"submitted": True, "layer_answer": layer_answer, "technology_answer": technology_answer, "cause_answer": cause_answer})
        st.rerun()


def _render_layered_result(state: dict[str, Any]) -> None:
    correct_layer = state.get("layer_answer") == _LAYERED_SCENARIO["layer"]
    if correct_layer:
        st.success(f"Correct layer: **{_LAYERED_SCENARIO['layer']}**")
    else:
        st.error(f"The actual relevant layer is **{_LAYERED_SCENARIO['layer']}** - you answered {state.get('layer_answer')}.")

    st.info(f"**Cause:** {_LAYERED_SCENARIO['cause']}")
    st.markdown(f"**Recommended fix:** {_LAYERED_SCENARIO['fix']}")
    render_resource_link(_LAYERED_SCENARIO["resource_activity_id"], label="→ Revisit the detailed resource for this", key="osits_layered_link")

    guidance_panel.render_next_step("Apply this exact reasoning process to one final, comprehensive master challenge.")


# --- Section 2: Final Master Challenge - "Read the Network" ---------------

FAULTS: tuple[dict[str, Any], ...] = (
    {"id": "A", "name": "Physical link down", "layer": "Physical", "technology": "Cabling/link", "activity_id": "connect_the_campus",
     "evidence": {"physical_link": "❌ Link down", "ethernet": "N/A", "vlan": "N/A", "stp": "N/A", "ip_config": "N/A", "route_table": "N/A", "nat": "N/A", "firewall": "N/A", "dns": "N/A", "tcp": "N/A", "tls": "N/A", "http": "N/A"},
     "fix": "Check and reseat/replace the physical cabling or transceiver."},
    {"id": "B", "name": "VLAN mismatch", "layer": "Data Link", "technology": "VLAN", "activity_id": "vlan_lab",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ Frames flowing", "vlan": "❌ Port assigned to the wrong VLAN", "stp": "✅ Forwarding", "ip_config": "✅ Valid", "route_table": "✅ Exists", "nat": "✅ OK", "firewall": "✅ OK", "dns": "N/A", "tcp": "N/A", "tls": "N/A", "http": "N/A"},
     "fix": "Correct the port's VLAN assignment to match the intended network segment."},
    {"id": "C", "name": "Incorrect subnet configuration", "layer": "Network", "technology": "IPv4 subnetting", "activity_id": "subnetting_lab",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ OK", "vlan": "✅ Correct", "stp": "✅ Forwarding", "ip_config": "❌ Host's subnet mask doesn't match the actual subnet", "route_table": "✅ Exists", "nat": "✅ OK", "firewall": "✅ OK", "dns": "N/A", "tcp": "N/A", "tls": "N/A", "http": "N/A"},
     "fix": "Correct the host's IP configuration (subnet mask/prefix length) to match the actual subnet."},
    {"id": "D", "name": "Missing route", "layer": "Network", "technology": "Routing", "activity_id": "inside_the_router",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ OK", "vlan": "✅ Correct", "stp": "✅ Forwarding", "ip_config": "✅ Valid", "route_table": "❌ No route to the destination network", "nat": "✅ OK", "firewall": "✅ OK", "dns": "N/A", "tcp": "N/A", "tls": "N/A", "http": "N/A"},
     "fix": "Add the missing route (static or via the routing protocol in use) to the destination network."},
    {"id": "E", "name": "NAT mapping problem", "layer": "Network", "technology": "NAT", "activity_id": "nat_investigation",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ OK", "vlan": "✅ Correct", "stp": "✅ Forwarding", "ip_config": "✅ Valid", "route_table": "✅ Exists", "nat": "❌ Translation table entry missing/incorrect", "firewall": "✅ OK", "dns": "N/A", "tcp": "N/A", "tls": "N/A", "http": "N/A"},
     "fix": "Correct the NAT configuration/translation table entry for this connection."},
    {"id": "F", "name": "Firewall rule blocking traffic", "layer": "Network/Transport (depends on the firewall's function)", "technology": "Firewall", "activity_id": "firewall_investigation",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ OK", "vlan": "✅ Correct", "stp": "✅ Forwarding", "ip_config": "✅ Valid", "route_table": "✅ Exists", "nat": "✅ OK", "firewall": "❌ Rule denies this traffic", "dns": "N/A", "tcp": "N/A", "tls": "N/A", "http": "N/A"},
     "fix": "Review and correct the firewall rule/policy blocking this specific traffic."},
    {"id": "G", "name": "DNS failure", "layer": "Application", "technology": "DNS", "activity_id": "dns_workshop",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ OK", "vlan": "✅ Correct", "stp": "✅ Forwarding", "ip_config": "✅ Valid", "route_table": "✅ Exists", "nat": "✅ OK", "firewall": "✅ OK", "dns": "❌ NXDOMAIN or timeout", "tcp": "N/A", "tls": "N/A", "http": "N/A"},
     "fix": "Investigate the DNS configuration/records for the affected hostname."},
    {"id": "H", "name": "TCP connection failure", "layer": "Transport", "technology": "TCP", "activity_id": "tcp_workshop",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ OK", "vlan": "✅ Correct", "stp": "✅ Forwarding", "ip_config": "✅ Valid", "route_table": "✅ Exists", "nat": "✅ OK", "firewall": "✅ OK", "dns": "✅ Resolved", "tcp": "❌ Connection refused/timed out", "tls": "N/A", "http": "N/A"},
     "fix": "Investigate why the TCP handshake is failing - service not listening, or a port-specific block."},
    {"id": "I", "name": "TLS certificate problem", "layer": "Application/Security", "technology": "TLS", "activity_id": "security_protocols_workshop",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ OK", "vlan": "✅ Correct", "stp": "✅ Forwarding", "ip_config": "✅ Valid", "route_table": "✅ Exists", "nat": "✅ OK", "firewall": "✅ OK", "dns": "✅ Resolved", "tcp": "✅ Connected", "tls": "❌ Certificate chain invalid/expired", "http": "N/A"},
     "fix": "Investigate and correct the certificate chain, expiry, or hostname mismatch."},
    {"id": "J", "name": "HTTP/application problem", "layer": "Application", "technology": "HTTP", "activity_id": "application_services_workshop",
     "evidence": {"physical_link": "✅ Up", "ethernet": "✅ OK", "vlan": "✅ Correct", "stp": "✅ Forwarding", "ip_config": "✅ Valid", "route_table": "✅ Exists", "nat": "✅ OK", "firewall": "✅ OK", "dns": "✅ Resolved", "tcp": "✅ Connected", "tls": "✅ Valid", "http": "❌ Application returned an error"},
     "fix": "Investigate the application/service itself - the network path is entirely healthy."},
)

_FAULTS_BY_ID = {f["id"]: f for f in FAULTS}


def _mc_get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("osits_mc_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _mc_new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _mc_new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("osits_mc_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    fault = random.choice(FAULTS)
    return {"fault_id": fault["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_master_challenge(instance_id: str) -> None:
    st.markdown("#### 🏛️ Read the Network")
    state = _mc_get_state(instance_id)
    fault = _FAULTS_BY_ID[state["fault_id"]]

    st.info(
        "**SCENARIO**\n\nClient → Access Point/Switch → VLAN → Router → Firewall → NAT → DNS → TCP → TLS → Web Server\n\n"
        "A fault has been injected somewhere in this path. Investigate whatever evidence you think is relevant, in any order, "
        "then identify the layer, technology, evidence, and fix."
    )
    st.caption("This is the full synthesis of everything in this Workshop - and, in a real sense, of this entire course.")

    tool_labels = ["— Select evidence to check —"] + [label for _, label in _EVIDENCE_ITEMS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"osits_mc_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        evidence_id = next(eid for eid, label in _EVIDENCE_ITEMS if label == chosen)
        state["inspected"].add(evidence_id)
        with st.container(border=True):
            st.markdown(fault["evidence"].get(evidence_id, "No data available."))
        st.caption(f"Evidence checked so far: {', '.join(sorted(state['inspected']))}")

    st.divider()
    if state["submitted"]:
        _render_mc_result(instance_id, state, fault)
        if st.button("🔄 New Scenario", key=f"osits_mc_{instance_id}_{state['attempt']}_new"):
            st.session_state["osits_mc_instances"][instance_id] = _mc_new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate at least one piece of evidence before submitting.")
        return

    key = f"osits_mc_{instance_id}_{state['attempt']}"
    fault_labels = [f"{f['id']}: {f['name']}" for f in FAULTS]
    selected_label = st.radio("What's the root cause?", fault_labels, key=f"{key}_diag")
    fix_answer = st.text_area("Proposed fix", key=f"{key}_fix", height=70)

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_id = selected_label.split(":")[0]
        state.update({"submitted": True, "selected_id": selected_id, "correct": selected_id == fault["id"], "fix_answer": fix_answer})
        st.rerun()


def _render_mc_result(instance_id: str, state: dict[str, Any], fault: dict[str, Any]) -> None:
    st.markdown("**Diagnosis**")
    if state["correct"]:
        st.success(f"Correct - {fault['id']}: {fault['name']}")
    else:
        selected = _FAULTS_BY_ID[state["selected_id"]]
        st.error(f"Not quite. You diagnosed **{selected['id']}: {selected['name']}**, but the actual fault was **{fault['id']}: {fault['name']}**.")

    st.markdown(f"**Layer:** {fault['layer']}  •  **Technology:** {fault['technology']}")
    st.markdown(f"**Recommended fix:** {fault['fix']}")
    render_resource_link(fault["activity_id"], label="→ Revisit the detailed resource for this fault", key=f"osits_mc_{instance_id}_link")

    if state.get("fix_answer", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix_answer"])

    st.markdown("**Verification**")
    st.success("Re-checking every piece of evidence after the fix should show a fully healthy path, end to end.")