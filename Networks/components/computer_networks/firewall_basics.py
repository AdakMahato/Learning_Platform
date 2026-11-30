"""The core firewall concept: opening mystery, packet fields, and first rules.

The foundational multi-section component for the "Why Is My Connection
Being Blocked?" investigation - establishes what a firewall actually
evaluates and decides, before any rule-builder complexity.

    Investigation / Sandbox
          v
    Pure rule-matching functions (this module) - a real, testable
    first-match evaluator reused by every other firewall component in
    this investigation, not reimplemented per-component
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks.routing_fundamentals import ip_in_network

# --- Pure rule-matching engine (reused across every firewall component) ---


def address_matches(rule_address: str, packet_ip: str) -> bool:
    """Whether a rule's source/destination specifier matches a packet's
    address - "any" always matches, a bare IP matches exactly, and a
    CIDR block (e.g. "192.168.10.0/24") reuses
    components.computer_networks.routing_fundamentals.ip_in_network rather than a second
    range-matching implementation.
    """
    if rule_address == "any":
        return True
    if "/" in rule_address:
        network, prefix = rule_address.split("/")
        return ip_in_network(packet_ip, network, int(prefix))
    return rule_address == packet_ip


def rule_matches(rule: dict[str, Any], packet: dict[str, Any]) -> bool:
    """Whether every one of a rule's match conditions is satisfied by a
    packet. Every field defaults to "any" (always matches) unless the
    rule specifies otherwise - the actual logic behind every "does this
    rule apply" question in this investigation.
    """
    if rule.get("protocol", "any") != "any" and rule["protocol"] != packet["protocol"]:
        return False
    if not address_matches(rule.get("source", "any"), packet["source_ip"]):
        return False
    if not address_matches(rule.get("destination", "any"), packet["destination_ip"]):
        return False
    dest_port = rule.get("dest_port", "any")
    if dest_port != "any" and str(dest_port) != str(packet["destination_port"]):
        return False
    return True


def evaluate_first_match(rules: list[dict[str, Any]], packet: dict[str, Any]) -> dict[str, Any] | None:
    """Evaluate a rule list in order, first-match: return the first rule
    that matches the packet, or None if nothing matches (implicit deny).
    This models one common, widely-used evaluation semantic - not every
    firewall/ACL platform necessarily behaves this way (see this
    investigation's own explicit caveats on that point).
    """
    for rule in rules:
        if rule_matches(rule, packet):
            return rule
    return None


def build_firewall_packet(packet: dict[str, Any], decision: dict[str, Any] | None) -> packet_inspector.Packet:
    """Build a simplified 'educational representation' packet with the
    fields a firewall rule can actually match on, plus the resulting
    decision - reuses components.packet_inspector.Packet.
    """
    p = packet_inspector.Packet(label="Packet under firewall evaluation")
    p.set_field("IPv4", "source", packet["source_ip"])
    p.set_field("IPv4", "destination", packet["destination_ip"])
    p.set_field("Transport", "protocol", packet["protocol"])
    p.set_field("Transport", "destination_port", str(packet["destination_port"]))
    if decision:
        p.set_field("Firewall", "matched_rule", f"Rule {decision.get('id', '?')}",
                     explanation="The first rule, in order, whose conditions all matched this packet.")
        p.set_field("Firewall", "action", decision["action"],
                     explanation="The action configured on the matching rule.")
    else:
        p.set_field("Firewall", "matched_rule", "(none)",
                     explanation="No configured rule matched this packet at all.")
        p.set_field("Firewall", "action", "DENY (implicit)",
                     explanation="Many firewall/ACL systems deny traffic by default when nothing explicitly permits it - see the implicit-deny section for the important caveats on this.")
    return p


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "opening_mystery")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown firewall_basics section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("firewall_basics_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("firewall_basics_instances", {})[instance_id] = True


# --- Section 1: Opening Mystery ------------------------------------------


def _render_opening_mystery(instance_id: str) -> None:
    st.markdown("#### 🛡️ The Internet Works, But This Connection Doesn't")
    guidance_panel.render_task_intro(
        "Look at this student's connection test results and think about what could explain the pattern.",
        why="Some connections working while a specific one fails is a genuinely different kind of problem than 'the network is down' - worth reasoning through before jumping to conclusions.",
        look_for="What's common to the tests that succeed, and what's different about the one that fails.",
    )
    _mark_interacted(instance_id)

    st.code("🏫 UNIVERSITY NETWORK\n\nStudent laptop → Campus network → Internet", language=None)
    col1, col2 = st.columns(2)
    with col1:
        st.success("DNS: ✅ Works")
        st.success("HTTPS: ✅ Works")
    with col2:
        st.success("Ping: ✅ Works")
        st.error("SSH: ❌ Blocked")

    st.markdown("**Is the network broken?**")
    hypothesis = st.radio(
        "What's your leading hypothesis?",
        ["The SSH server itself is down", "A routing problem", "A DNS problem", "A NAT problem",
         "Something is deliberately blocking this specific traffic", "Not sure yet"],
        key=f"firewall_basics_{instance_id}_hypothesis", index=None,
    )
    if hypothesis:
        st.caption("Keep this in mind - you'll be able to test it properly very soon.")

    guidance_panel.render_explanation(
        "Every other test succeeding rules out a lot: DNS, routing, and general Internet connectivity are "
        "all clearly working. Something more specific is going on - and 'specific type of traffic, "
        "consistently blocked, everything else fine' is exactly the pattern this investigation exists to explain."
    )
    guidance_panel.render_next_step("Meet the mechanism that can produce exactly this kind of selective behavior.")


# --- Section 2: What Is a Firewall ------------------------------------


def _render_what_is_firewall(instance_id: str) -> None:
    st.markdown("#### 🧱 What Is a Firewall?")
    guidance_panel.render_task_intro(
        "Read through what a firewall actually does, before touching any controls.",
        why="It's tempting to think 'firewall' just means 'blocks bad stuff' - the real mechanism is much more specific and mechanical than that.",
    )
    _mark_interacted(instance_id)

    st.code("Incoming packet\n      ↓\n   Firewall\n      ↓\n   Decision\n   ALLOW  or  DENY", language=None)
    st.info("**A firewall is a system that applies traffic-control policy to decide whether network traffic should be permitted, blocked, or otherwise handled according to configured rules.**")

    guidance_panel.render_explanation(
        "Every packet that reaches a firewall gets evaluated against that policy and produces one of "
        "these outcomes - it's a mechanical, rule-based decision, not a vague judgment about whether "
        "traffic 'seems fine.' Real firewalls can do considerably more than simple packet filtering "
        "(covered later, in the modern deep-dive material) - this investigation's core lesson focuses "
        "specifically on traffic filtering, the foundation everything else builds on."
    )
    guidance_panel.render_next_step("See exactly what information a firewall actually has available to make that decision.")


# --- Section 3: Packet Fields ------------------------------------------

_FIELD_INFO: list[dict[str, str]] = [
    {"field": "Source IP", "meaning": "Where the packet claims to originate.", "use": "Rules can permit or restrict traffic based on which network or host it's coming from."},
    {"field": "Destination IP", "meaning": "Where the packet is headed.", "use": "Rules can restrict which internal hosts are reachable at all."},
    {"field": "Protocol", "meaning": "TCP, UDP, ICMP, or another transport/network protocol.", "use": "Rules can permit only specific protocols - e.g. allowing TCP but not arbitrary other traffic."},
    {"field": "Destination port", "meaning": "Which service on the destination the packet is addressed to.", "use": "Rules can permit specific services (443 for HTTPS) while denying others (22 for SSH) on the exact same destination."},
    {"field": "Direction", "meaning": "Whether the packet is heading into or out of the network.", "use": "Policy is often different for outbound traffic (users browsing) versus inbound traffic (the outside world reaching internal services)."},
    {"field": "Connection state", "meaning": "Whether this packet is starting a new connection, part of an existing one, or unsolicited.", "use": "Stateful firewalls (covered later) can use this to allow return traffic automatically, without a separate explicit rule."},
]


def _render_packet_fields(instance_id: str) -> None:
    st.markdown("#### 📦 What Information Can a Firewall Use?")
    key = f"firewall_basics_{instance_id}_fields"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Click each field below to see what it means and why a firewall rule might use it.",
            why="Before building any rules, it helps to know exactly what raw material a rule has to work with.",
            look_for="How different fields let a rule be broad (any protocol) or very specific (one exact destination port).",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    cols = st.columns(3)
    for i, info in enumerate(_FIELD_INFO):
        with cols[i % 3]:
            if st.button(info["field"], key=f"{key}_{info['field']}", width="stretch"):
                st.session_state[f"{key}_selected"] = info["field"]

    selected = st.session_state.get(f"{key}_selected")
    if selected:
        info = next(f for f in _FIELD_INFO if f["field"] == selected)
        with st.container(border=True):
            st.markdown(f"**{info['field']}**")
            st.markdown(f"*What it means:* {info['meaning']}")
            st.markdown(f"*Why a firewall might use it:* {info['use']}")
    else:
        st.caption("Click a field above to see what it means.")

    guidance_panel.render_next_step("Build the simplest possible rule using exactly these fields.")


# --- Section 4: First Simple Rule -------------------------------------

_FIRST_RULE: dict[str, Any] = {"id": 1, "action": "ALLOW", "protocol": "TCP", "dest_port": "443"}
_FIRST_RULE_TESTS: list[dict[str, Any]] = [
    {"label": "HTTPS (TCP/443)", "packet": {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"}},
    {"label": "HTTP (TCP/80)", "packet": {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "80"}},
    {"label": "SSH (TCP/22)", "packet": {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "22"}},
]


def _render_first_rule(instance_id: str) -> None:
    st.markdown("#### 🔓 Build the First Simple Rule")
    key = f"firewall_basics_{instance_id}_first_rule"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "One rule is already configured: ALLOW TCP, destination port 443. Send each of the three test packets below and see what happens.",
            why="This is deliberately the simplest possible rule - worth seeing exactly what it does and doesn't permit before anything more complex.",
            look_for="Which packets match, and which don't - and why HTTP and SSH get treated identically here, despite being different services.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Configured rule:** `ALLOW · TCP · destination port 443`")

    for test in _FIRST_RULE_TESTS:
        decision = evaluate_first_match([_FIRST_RULE], test["packet"])
        with st.container(border=True):
            st.markdown(f"**{test['label']}**")
            if decision:
                st.success(f"{decision['action']} - matched the rule.")
            else:
                st.error("DENY (implicit) - no rule matched.")

    guidance_panel.render_explanation(
        "The firewall isn't asking \"is this Internet traffic?\" - it's asking \"does this packet match "
        "an allowed rule?\" HTTP and SSH are both denied here for the exact same reason: neither uses "
        "TCP port 443, so neither matches the one rule that exists. This is protocol/port filtering in "
        "its simplest form."
    )
    guidance_panel.render_next_step("See every step of that matching decision made explicit, one condition at a time.")


# --- Section 5: Rule Matching Walkthrough -------------------------------

_MATCH_EXAMPLE_RULE: dict[str, Any] = {"id": 1, "action": "ALLOW", "protocol": "TCP", "dest_port": "443"}
_MATCH_EXAMPLE_PACKET: dict[str, Any] = {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"}


def _render_rule_matching(instance_id: str) -> None:
    st.markdown("#### 🔍 Rule Matching, Step by Step")
    guidance_panel.render_task_intro(
        "Walk through exactly how the firewall decides this specific packet matches the rule.",
        why="Seeing every individual comparison - not just a final green checkmark - makes rule matching a mechanical process you can predict, not a mystery.",
        look_for="That every single condition has to hold for the rule to match at all.",
    )
    _mark_interacted(instance_id)

    st.markdown(f"**Packet:** source `{_MATCH_EXAMPLE_PACKET['source_ip']}` → destination `{_MATCH_EXAMPLE_PACKET['destination_ip']}`, "
                f"protocol `{_MATCH_EXAMPLE_PACKET['protocol']}`, destination port `{_MATCH_EXAMPLE_PACKET['destination_port']}`")
    st.markdown(f"**Rule:** `ALLOW · TCP · destination port 443`")

    protocol_ok = _MATCH_EXAMPLE_RULE["protocol"] == _MATCH_EXAMPLE_PACKET["protocol"]
    port_ok = str(_MATCH_EXAMPLE_RULE["dest_port"]) == str(_MATCH_EXAMPLE_PACKET["destination_port"])
    st.markdown(f"{'✅' if protocol_ok else '❌'} Protocol matches? Rule wants `TCP`, packet is `{_MATCH_EXAMPLE_PACKET['protocol']}`")
    st.markdown(f"{'✅' if port_ok else '❌'} Destination port matches? Rule wants `443`, packet is `{_MATCH_EXAMPLE_PACKET['destination_port']}`")

    decision = evaluate_first_match([_MATCH_EXAMPLE_RULE], _MATCH_EXAMPLE_PACKET)
    if decision:
        st.success(f"Every condition holds → Rule matches → **{decision['action']}**")

    packet_inspector.render(build_firewall_packet(_MATCH_EXAMPLE_PACKET, decision), key_prefix=f"firewall_basics_{instance_id}_match_packet")

    guidance_panel.render_explanation(
        "A rule only matches when *every one* of its conditions holds - source, destination, protocol, "
        "and port all have to line up (any condition left as \"any\" always counts as holding). If even "
        "one condition fails, the rule simply doesn't apply to this packet, and evaluation moves on to "
        "whatever rule comes next."
    )
    guidance_panel.render_next_step("Now build rules yourself, with source and destination filtering added in.")


_SECTION_RENDERERS = {
    "opening_mystery": _render_opening_mystery,
    "what_is_firewall": _render_what_is_firewall,
    "packet_fields": _render_packet_fields,
    "first_rule": _render_first_rule,
    "rule_matching": _render_rule_matching,
}