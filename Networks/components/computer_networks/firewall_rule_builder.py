"""The interactive firewall rule builder: source/dest filtering through allow-vs-block lists.

Reuses components.computer_networks.firewall_basics.rule_matches/evaluate_first_match
throughout - this module owns no separate matching logic of its own.

    Investigation / Sandbox
          v
    Pure rule-list state (this module) - small, explicit lists of rule
    dicts per instance, evaluated by components.computer_networks.firewall_basics
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector
from components.computer_networks.firewall_basics import build_firewall_packet, evaluate_first_match, rule_matches


def format_rule(rule: dict[str, Any]) -> str:
    """A readable one-line representation of a rule - the actual
    formatting logic driving every rule display in this investigation,
    testable independent of any rendering.
    """
    parts = [rule["action"], rule.get("protocol", "any")]
    parts.append(f"src {rule.get('source', 'any')}")
    parts.append(f"dst {rule.get('destination', 'any')}")
    if rule.get("dest_port", "any") != "any":
        parts.append(f"port {rule['dest_port']}")
    return " · ".join(parts)


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("firewall_builder_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"rules": []}
    return all_instances[instance_id]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "builder_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown firewall_rule_builder section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("firewall_builder_instances", {})


def _mark_interacted(instance_id: str) -> None:
    _get_state(instance_id)


# --- Section 1: Builder Intro (guided: build one rule, then test it) ------


def _render_builder_intro(instance_id: str) -> None:
    st.markdown("#### 🛠️ Build a Rule: Allow HTTPS to the Web Server")
    key = f"firewall_builder_{instance_id}_intro"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Configure a rule that allows HTTPS traffic to the web server, then send a test packet to confirm it works.",
            why="Building one rule yourself, deliberately, makes every field's purpose concrete instead of abstract.",
            look_for="What the resulting rule looks like once every field is filled in.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        action = st.selectbox("Action", ["ALLOW", "DENY"], key=f"{key}_action")
        protocol = st.selectbox("Protocol", ["TCP", "UDP", "ICMP", "any"], key=f"{key}_protocol")
    with col2:
        dest_port = st.text_input("Destination port (or 'any')", value="443", key=f"{key}_port")

    rule = {"id": 1, "action": action, "protocol": protocol, "source": "any", "destination": "any", "dest_port": dest_port}
    st.markdown(f"**Resulting rule:** `{format_rule(rule)}`")

    st.markdown("**Test packet:** HTTPS request, source `192.168.1.20`, destination `10.20.30.50:443`, protocol `TCP`")
    test_packet = {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"}
    if st.button("▶ Send test packet", key=f"{key}_send"):
        decision = evaluate_first_match([rule], test_packet)
        st.session_state[f"{key}_result"] = decision

    result_key = f"{key}_result"
    if result_key in st.session_state:
        decision = st.session_state[result_key]
        if decision:
            st.success(f"{decision['action']}")
        else:
            st.error("DENY (implicit) - the rule didn't match.")

    guidance_panel.render_explanation(
        "With Action=ALLOW, Protocol=TCP, Destination port=443, this exact rule permits HTTPS traffic - "
        "and nothing else, since every other field defaults to matching anything, while the port is "
        "specifically constrained."
    )
    guidance_panel.render_next_step("Add source and destination filtering, not just protocol and port.")


# --- Section 2: Source/Destination Filtering ---------------------------


def _render_source_dest_filtering(instance_id: str) -> None:
    st.markdown("#### 🎯 Source and Destination Filtering")
    guidance_panel.render_task_intro(
        "Test two packets from different source subnets against the same rule.",
        why="Real policies almost always care about *where* traffic comes from, not just what it is.",
        look_for="How the exact same protocol and port can be allowed for one source and denied for another.",
    )
    _mark_interacted(instance_id)

    rule = {"id": 1, "action": "ALLOW", "protocol": "TCP", "source": "192.168.10.0/24", "destination": "10.20.0.50", "dest_port": "443"}
    st.markdown(f"**Rule:** `{format_rule(rule)}`")

    tests = [
        {"label": "From 192.168.10.20 (inside the allowed subnet)", "packet": {"source_ip": "192.168.10.20", "destination_ip": "10.20.0.50", "protocol": "TCP", "destination_port": "443"}},
        {"label": "From 192.168.20.20 (a different subnet)", "packet": {"source_ip": "192.168.20.20", "destination_ip": "10.20.0.50", "protocol": "TCP", "destination_port": "443"}},
    ]
    for test in tests:
        decision = evaluate_first_match([rule], test["packet"])
        with st.container(border=True):
            st.markdown(f"**{test['label']}**")
            st.success("ALLOW") if decision else st.error("DENY (implicit)")

    guidance_panel.render_explanation(
        "Both packets use the exact same protocol, destination, and port - only the source differs. "
        "`192.168.20.20` isn't inside `192.168.10.0/24`, so the rule's source condition fails, and the "
        "whole rule doesn't match - exactly the same CIDR membership check from the routing and NAT "
        "material, now deciding whether traffic is even permitted, not just where it should go."
    )
    guidance_panel.render_next_step("Compare a rule scoped to one single host against a rule scoped to an entire network.")


# --- Section 3: Host vs. Subnet Rules -----------------------------------


def _render_host_vs_subnet(instance_id: str) -> None:
    st.markdown("#### 🔬 One Host vs. An Entire Network")
    key = f"firewall_builder_{instance_id}_hostsubnet"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the prefix length below and watch how many addresses the rule actually covers.",
            why="/32 and /24 look like a small notational difference, but they scope a rule to wildly different numbers of hosts.",
            look_for="The address count at /32 versus a broader prefix.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    prefix = st.select_slider("Prefix length", options=[24, 28, 30, 32], value=32, key=f"{key}_prefix")
    host_count = 2 ** (32 - prefix)
    rule_source = f"192.168.10.50/{prefix}" if prefix != 32 else "192.168.10.50"

    st.markdown(f"**Rule source:** `{rule_source}`")
    if prefix == 32:
        st.info("`/32` identifies exactly **one** IPv4 address - `192.168.10.50` itself, and nothing else.")
    else:
        st.info(f"This prefix covers **{host_count}** addresses - a rule written this way applies to an entire range of hosts, not just one.")

    guidance_panel.render_explanation(
        "A single-host rule (`/32`) and a network rule (like `/24`) use the exact same rule-matching "
        "mechanism - the only difference is how many addresses the source or destination condition "
        "actually covers. Choosing between them is a real design decision: a host-specific rule is "
        "precise but doesn't scale to many devices; a network rule scales, but broadens exactly who "
        "the rule applies to."
    )
    guidance_panel.render_next_step("Now see why the *order* rules are written in changes the outcome entirely.")


# --- Section 4: Rule Order (flagship) -----------------------------------


_ORDER_PACKET: dict[str, Any] = {"source_ip": "192.168.10.50", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"}
_ORDER_RULES_A: list[dict[str, Any]] = [
    {"id": 1, "action": "ALLOW", "protocol": "TCP", "dest_port": "443"},
    {"id": 2, "action": "DENY", "source": "192.168.10.50"},
    {"id": 3, "action": "ALLOW"},
]
_ORDER_RULES_B: list[dict[str, Any]] = [
    {"id": 1, "action": "DENY", "source": "192.168.10.50"},
    {"id": 2, "action": "ALLOW", "protocol": "TCP", "dest_port": "443"},
    {"id": 3, "action": "ALLOW"},
]


def _render_rule_order(instance_id: str) -> None:
    st.markdown("#### 🔢 Rule Order")
    key = f"firewall_builder_{instance_id}_order"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send the same packet against two rule lists that contain the exact same three rules, just in a different order.",
            why="This is one of the most important, and most commonly misunderstood, ideas in firewall/ACL configuration.",
            look_for="Whether the outcome is really identical both times - predict it before running each test.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown(f"**Test packet:** `{_ORDER_PACKET['source_ip']}` → `{_ORDER_PACKET['destination_ip']}:{_ORDER_PACKET['destination_port']}` ({_ORDER_PACKET['protocol']})")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Order A**")
        for r in _ORDER_RULES_A:
            st.code(f"{r['id']}. {format_rule(r)}", language=None)
        if st.button("▶ Test Order A", key=f"{key}_test_a"):
            st.session_state[f"{key}_result_a"] = evaluate_first_match(_ORDER_RULES_A, _ORDER_PACKET)
        result_a = st.session_state.get(f"{key}_result_a")
        if result_a is not None:
            st.success(f"Rule {result_a['id']} matched first → **{result_a['action']}**")
    with col2:
        st.markdown("**Order B (same 3 rules, reordered)**")
        for r in _ORDER_RULES_B:
            st.code(f"{r['id']}. {format_rule(r)}", language=None)
        if st.button("▶ Test Order B", key=f"{key}_test_b"):
            st.session_state[f"{key}_result_b"] = evaluate_first_match(_ORDER_RULES_B, _ORDER_PACKET)
        result_b = st.session_state.get(f"{key}_result_b")
        if result_b is not None:
            st.success(f"Rule {result_b['id']} matched first → **{result_b['action']}**") if result_b["action"] == "ALLOW" else st.error(f"Rule {result_b['id']} matched first → **{result_b['action']}**")

    if f"{key}_result_a" in st.session_state and f"{key}_result_b" in st.session_state:
        guidance_panel.render_explanation(
            "Same three rules, same packet - completely different outcome. In Order A, the broad ALLOW "
            "(TCP/443) comes first and matches immediately, so the more specific DENY never even gets "
            "evaluated. In Order B, the DENY comes first and matches immediately instead. Many ACL/"
            "packet-filter systems evaluate rules in order and stop at the *first* match - not "
            "necessarily the *most specific* or *most relevant* one. The exact semantics genuinely "
            "depend on the specific firewall/ACL platform - this simulator models one common, "
            "widely-used first-match behavior."
        )
    guidance_panel.render_next_step("See what happens when a packet matches no rule at all.")


# --- Section 5: Implicit Deny -------------------------------------------


def _render_implicit_deny(instance_id: str) -> None:
    st.markdown("#### 🚫 Implicit / Default Deny")
    guidance_panel.render_task_intro(
        "Test four different services against a policy that only explicitly allows three of them.",
        why="This connects directly back to the original mystery - HTTPS, DNS, and DHCP all working while SSH quietly fails.",
        look_for="What happens to the one service with no matching rule at all.",
    )
    _mark_interacted(instance_id)

    rules = [
        {"id": 1, "action": "ALLOW", "protocol": "TCP", "dest_port": "443", "label": "HTTPS"},
        {"id": 2, "action": "ALLOW", "protocol": "UDP", "dest_port": "53", "label": "DNS"},
        {"id": 3, "action": "ALLOW", "protocol": "UDP", "dest_port": "67", "label": "DHCP"},
    ]
    st.markdown("**Configured rules:**")
    for r in rules:
        st.code(f"{r['id']}. {format_rule(r)}  ({r['label']})", language=None)

    tests = [
        {"label": "HTTPS (TCP/443)", "packet": {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"}},
        {"label": "DNS (UDP/53)", "packet": {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "UDP", "destination_port": "53"}},
        {"label": "DHCP (UDP/67)", "packet": {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "UDP", "destination_port": "67"}},
        {"label": "SSH (TCP/22)", "packet": {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "22"}},
    ]
    for test in tests:
        decision = evaluate_first_match(rules, test["packet"])
        st.markdown(f"**{test['label']}:** " + ("✅ ALLOW" if decision else "❌ DENY (implicit)"))

    guidance_panel.render_explanation(
        "HTTPS, DNS, and DHCP each have their own explicit ALLOW rule - SSH doesn't, so nothing matches "
        "it at all. Many ACL/firewall systems have this **implicit** (or **default**) **deny** behavior: "
        "traffic that matches no explicit rule is denied, without needing a final \"deny everything else\" "
        "rule written out. This is exactly the pattern behind the investigation's opening mystery."
    )
    st.info("**Default deny as a security principle:** allow what's needed, block everything else - rather than trying to enumerate every possible thing to block.")
    guidance_panel.render_next_step("Compare this allow-focused approach against its opposite: a block-list model.")


# --- Section 6: Allow-list vs. Block-list --------------------------------


def _render_allow_vs_block_list(instance_id: str) -> None:
    st.markdown("#### ⚖️ Allow-List vs. Block-List")
    guidance_panel.render_task_intro(
        "Compare the same two services tested against both policy models.",
        why="These represent two genuinely different philosophies for building a policy - worth comparing directly.",
    )
    _mark_interacted(instance_id)

    allow_list_rules = [{"id": 1, "action": "ALLOW", "protocol": "TCP", "dest_port": "443"}]
    block_list_rules = [{"id": 1, "action": "DENY", "protocol": "TCP", "dest_port": "22"}, {"id": 2, "action": "ALLOW"}]

    test_https = {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"}
    test_ssh = {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "22"}
    test_unexpected = {"source_ip": "192.168.1.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "31337"}

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Allow-list model**")
        st.caption("Explicitly permit required traffic. Everything else denied.")
        for r in allow_list_rules:
            st.code(format_rule(r), language=None)
        for label, packet in [("HTTPS", test_https), ("SSH", test_ssh), ("Unexpected port 31337", test_unexpected)]:
            decision = evaluate_first_match(allow_list_rules, packet)
            st.markdown(f"{label}: " + ("✅ ALLOW" if decision else "❌ DENY"))
    with col2:
        st.markdown("**Block-list model**")
        st.caption("Allow most traffic except explicitly denied traffic.")
        for r in block_list_rules:
            st.code(format_rule(r), language=None)
        for label, packet in [("HTTPS", test_https), ("SSH", test_ssh), ("Unexpected port 31337", test_unexpected)]:
            decision = evaluate_first_match(block_list_rules, packet)
            st.markdown(f"{label}: " + (f"✅ {decision['action']}" if decision and decision['action'] == 'ALLOW' else f"❌ {decision['action']}" if decision else "❌ DENY"))

    guidance_panel.render_explanation(
        "Notice the unexpected port: the allow-list model denies it automatically, since nothing "
        "explicitly permits it. The block-list model allows it, since nothing explicitly denies it. "
        "Neither approach is universally correct - allow-list is generally more conservative and "
        "secure by default, but requires anticipating everything legitimate traffic will need; "
        "block-list is more permissive by default and requires anticipating everything to actually "
        "block."
    )
    guidance_panel.render_next_step("With rule mechanics solid, look at how connections are tracked over time, not just packet by packet.")


_SECTION_RENDERERS = {
    "builder_intro": _render_builder_intro,
    "source_dest_filtering": _render_source_dest_filtering,
    "host_vs_subnet": _render_host_vs_subnet,
    "rule_order": _render_rule_order,
    "implicit_deny": _render_implicit_deny,
    "allow_vs_block_list": _render_allow_vs_block_list,
}