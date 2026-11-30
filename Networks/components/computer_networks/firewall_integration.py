"""Firewall's relationship to NAT, routing, least privilege, shadowing, and logging.

Genuinely reuses the prior investigations' own logic - NAT translation
(components.computer_networks.nat_table.allocate_mapping) and port forwarding
(components.computer_networks.nat_types.match_port_forward) - rather than describing NAT
narratively while actually evaluating something disconnected. This is
what keeps the combined visualizations consistent: the same functions
that produced the NAT Investigation's own results drive this module's
NAT-side state too.

    Investigation / Sandbox
          v
    Pure integration logic (this module) - combines
    components.computer_networks.firewall_basics' rule evaluation with
    components.computer_networks.nat_table/nat_types' real NAT logic
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.firewall_basics import evaluate_first_match
from components.computer_networks.firewall_rule_builder import format_rule
from components.computer_networks.nat_table import allocate_mapping
from components.computer_networks.nat_types import match_port_forward


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "nat_firewall")
    renderer = {
        "nat_firewall": _render_nat_firewall,
        "port_forward_firewall": _render_port_forward_firewall,
        "routing_firewall": _render_routing_firewall,
        "function_comparison": _render_function_comparison,
        "least_privilege": _render_least_privilege,
        "rule_shadowing": _render_rule_shadowing,
        "logging": _render_logging,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown firewall_integration section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("firewall_integration_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("firewall_integration_instances", {})[instance_id] = True


# --- Section 1: NAT + Firewall Together ----------------------------------


def _render_nat_firewall(instance_id: str) -> None:
    st.markdown("#### 🔀 NAT and Firewall, Working Together")
    key = f"firewall_integ_{instance_id}_natfw"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Send an outbound packet through NAT translation, then through firewall evaluation - genuinely, one step at a time.",
            why="This is the exact question this investigation opened with: NAT told you HOW translation works; now see WHO decides whether the translated traffic is actually allowed.",
            look_for="That these are two completely separate steps, using two completely separate mechanisms.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    nat_table: list[dict[str, str]] = []
    entry = allocate_mapping(nat_table, "192.168.1.20", "51542", "93.184.216.34", "443")

    st.markdown("**Step 1: NAT translation** (reusing the exact same mechanism from the NAT Investigation)")
    st.code(f"Before: {entry['inside_ip']}:{entry['inside_port']}\nAfter:  {entry['public_ip']}:{entry['public_port']}", language=None)

    rule = {"id": 1, "action": "ALLOW", "protocol": "TCP", "dest_port": "443"}
    packet_for_firewall = {"source_ip": entry["public_ip"], "destination_ip": entry["destination_ip"], "protocol": "TCP", "destination_port": entry["destination_port"]}
    decision = evaluate_first_match([rule], packet_for_firewall)

    st.markdown("**Step 2: Firewall evaluation** (a completely separate decision, made on the translated packet)")
    st.code(f"Rule: {format_rule(rule)}", language=None)
    st.success(f"Decision: {decision['action']}") if decision else st.error("Decision: DENY (implicit)")

    guidance_panel.render_explanation(
        "NAT translated the address/port information - that's all it did. Whether the *resulting* "
        "traffic is actually allowed to proceed is an entirely separate question, answered by the "
        "firewall's own policy evaluation. NAT and firewalling are genuinely different functions that "
        "commonly operate together at the same network boundary, in some order that depends on the "
        "specific device - this is a simplified educational model, not a claim about one fixed "
        "universal internal processing order."
    )
    guidance_panel.render_next_step("See what happens when NAT/port forwarding is configured correctly, but the firewall still says no.")


# --- Section 2: Port Forwarding + Firewall --------------------------------


def _render_port_forward_firewall(instance_id: str) -> None:
    st.markdown("#### ↪️ Port Forwarding + Firewall")
    key = f"firewall_integ_{instance_id}_pf"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A port-forwarding rule already exists. Toggle the firewall rule and watch whether the connection actually succeeds.",
            why="This directly reinforces one of the most important lessons from the NAT Investigation: a correct NAT/port-forward mapping doesn't guarantee traffic is actually permitted.",
            look_for="That the port-forwarding rule itself never changes - only the outcome does.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    pf_rule = {"public_port": "8080", "internal_ip": "192.168.1.50", "internal_port": "80"}
    st.markdown(f"**Port-forwarding rule (unchanged throughout):** public `{pf_rule['public_port']}` → internal `{pf_rule['internal_ip']}:{pf_rule['internal_port']}`")

    forward_result = match_port_forward(pf_rule, "8080")
    st.success(f"NAT/port-forward mapping: found - forwards to `{forward_result['internal_ip']}:{forward_result['internal_port']}`")

    firewall_allows = st.toggle("Firewall rule: ALLOW inbound TCP/8080", value=False, key=f"{key}_toggle")
    fw_rule = {"id": 1, "action": "ALLOW" if firewall_allows else "DENY", "protocol": "TCP", "dest_port": "8080"}
    packet = {"source_ip": "198.51.100.7", "destination_ip": "192.168.1.50", "protocol": "TCP", "destination_port": "8080"}
    decision = evaluate_first_match([fw_rule], packet)

    st.markdown(f"**Firewall rule:** `{format_rule(fw_rule)}`")
    if decision and decision["action"] == "ALLOW":
        st.success("Connection succeeds - port forwarding AND firewall both permit it.")
    else:
        st.error("Connection fails - port forwarding exists, but the firewall blocks it.")

    guidance_panel.render_explanation(
        "The port-forwarding mapping never changed in this example - it was correct the entire time. "
        "Only the firewall's decision changed. This is exactly why \"I configured port forwarding but "
        "it still doesn't work\" so often turns out to be a firewall problem, not a NAT problem - two "
        "genuinely independent things both have to say yes."
    )
    guidance_panel.render_next_step("See how routing fits into this same picture.")


# --- Section 3: Routing + Firewall ---------------------------------------


def _render_routing_firewall(instance_id: str) -> None:
    st.markdown("#### 🧭 Routing + Firewall")
    guidance_panel.render_task_intro(
        "Read through how a routing decision and a firewall decision relate to the same packet.",
        why="You learned routing in depth in an earlier story - worth being precise about where it stops and firewalling begins.",
    )
    _mark_interacted(instance_id)

    st.code("Packet arrives\n      ↓\nRoute lookup\n      ↓\nOutgoing path determined\n      ↓\nFirewall decision", language=None)

    col1, col2 = st.columns(2)
    with col1:
        st.info("**Routing answers:** \"Where should this packet go?\"")
    with col2:
        st.info("**Firewall policy answers:** \"Should this traffic be allowed at all?\"")

    guidance_panel.render_explanation(
        "A router can successfully determine a perfectly good path for a packet that a firewall then "
        "denies entirely - routing finding a path says nothing about whether that traffic is actually "
        "permitted. These remain genuinely separate concepts, evaluated separately, even when they "
        "happen inside the exact same physical device. This is a simplified conceptual model of "
        "packet processing, not a claim about one universal fixed internal order every implementation "
        "follows."
    )
    guidance_panel.render_next_step("See router, NAT, and firewall compared directly, side by side.")


# --- Section 4: Function Comparison ---------------------------------------


def _render_function_comparison(instance_id: str) -> None:
    st.markdown("#### ⚖️ Router vs. NAT vs. Firewall")
    guidance_panel.render_task_intro(
        "Compare all three functions directly.",
        why="These three are commonly confused with each other, or assumed to be the same thing, because they often live in the same physical device.",
    )
    _mark_interacted(instance_id)

    st.table({
        "Function": ["Router", "NAT", "Firewall"],
        "Question it answers": ["Where should this packet go?", "What address/port should this traffic use?", "Should this traffic be allowed at all?"],
        "What it changes": ["Outgoing interface/next hop (not the packet's addressing)", "Source/destination address and/or port", "Nothing - it only decides allow or deny"],
    })

    guidance_panel.render_explanation(
        "These three functions can all exist inside one single physical device (a typical home router "
        "does all three) - but they remain conceptually distinct operations, each answering a "
        "different question about the same packet. A device doesn't have to perform all three; a "
        "plain switch does none of them, a basic router might do only routing, and so on."
    )
    guidance_panel.render_next_step("Now look at how to build a policy responsibly, starting with a core security principle.")


# --- Section 5: Least Privilege -------------------------------------------


def _render_least_privilege(instance_id: str) -> None:
    st.markdown("#### 🔒 Least Privilege")
    guidance_panel.render_task_intro(
        "Compare an overly broad rule against a narrowly-scoped one that accomplishes the same legitimate goal.",
        why="This is a core security principle, not just a firewall detail - worth understanding the reasoning, not just the term.",
    )
    _mark_interacted(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Overly broad**")
        st.code("ALLOW\nany → any\nany protocol, any port", language=None)
        st.caption("Technically accomplishes the goal - and a great deal more that was never actually needed.")
    with col2:
        st.markdown("**Least privilege**")
        st.code("ALLOW\nStudent subnet → Web server\nTCP/443", language=None)
        st.caption("Accomplishes exactly the same legitimate goal, and nothing beyond it.")

    st.info("**Least privilege:** allow only the minimum traffic necessary for the required function.")
    guidance_panel.render_explanation(
        "Both rules would let students reach the web server over HTTPS - but the broad rule also "
        "permits an enormous amount of traffic that was never actually part of the requirement. Every "
        "additional thing a broad rule permits is additional exposure, even if nothing ever actually "
        "misuses it. This doesn't mean every environment can realistically run an ultra-restrictive "
        "policy - it means the goal is matching the rule's scope to the actual requirement, not "
        "leaving it broader out of convenience."
    )
    guidance_panel.render_next_step("See a specific, common way policies go wrong even when every individual rule looks reasonable.")


# --- Section 6: Rule Shadowing --------------------------------------------


def _render_rule_shadowing(instance_id: str) -> None:
    st.markdown("#### 👥 Rule Shadowing")
    guidance_panel.render_task_intro(
        "Test whether a specific ALLOW rule actually takes effect, given an earlier, broader DENY rule.",
        why="This is a genuinely common real-world firewall/ACL troubleshooting problem - a rule that looks completely correct on its own, but never actually applies.",
        look_for="Which rule the packet actually matches first.",
    )
    _mark_interacted(instance_id)

    rules = [
        {"id": 1, "action": "DENY", "source": "192.168.10.0/24"},
        {"id": 2, "action": "ALLOW", "source": "192.168.10.50"},
    ]
    st.markdown("**Rules:**")
    for r in rules:
        st.code(f"{r['id']}. {format_rule(r)}", language=None)

    packet = {"source_ip": "192.168.10.50", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"}
    decision = evaluate_first_match(rules, packet)
    st.markdown(f"**Test packet from `192.168.10.50`:** matched rule **{decision['id']}** → **{decision['action']}**")

    guidance_panel.render_explanation(
        "Rule 2 specifically permits `192.168.10.50` - but it never actually gets evaluated for this "
        "packet, because Rule 1's broader `192.168.10.0/24` already matches it first, and this is a "
        "first-match system. Rule 2 isn't wrong, exactly - it's **shadowed**: a later rule that's "
        "effectively unreachable because an earlier rule already matches the same traffic. This is "
        "exactly the kind of thing to check for when a specific rule 'should' be working but isn't."
    )
    guidance_panel.render_next_step("See how logging can make problems like this visible in the first place.")


# --- Section 7: Logging ---------------------------------------------------

_LOG_ENTRIES: list[dict[str, str]] = [
    {"time": "14:02:11", "source": "192.168.1.20", "destination": "10.20.30.50", "protocol": "TCP", "port": "443", "action": "ALLOW", "rule": "1"},
    {"time": "14:02:15", "source": "192.168.1.21", "destination": "10.20.30.60", "protocol": "TCP", "port": "22", "action": "DENY", "rule": "(implicit)"},
    {"time": "14:03:02", "source": "192.168.1.23", "destination": "10.20.30.50", "protocol": "TCP", "port": "443", "action": "ALLOW", "rule": "1"},
    {"time": "14:04:47", "source": "192.168.1.30", "destination": "10.20.30.70", "protocol": "TCP", "port": "22", "action": "DENY", "rule": "(implicit)"},
]


def _render_logging(instance_id: str) -> None:
    st.markdown("#### 🧾 Firewall Logging")
    key = f"firewall_integ_{instance_id}_logging"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Filter the log below to find every blocked TCP/22 (SSH) connection.",
            why="Logs are how the abstract 'allow/deny decision' becomes concrete, inspectable evidence - exactly what real troubleshooting relies on.",
            look_for="Which log entries share both the blocked action and the specific port you're looking for.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    filter_choice = st.selectbox("Filter", ["All entries", "Blocked TCP/22 (SSH) only"], key=f"{key}_filter")
    entries = _LOG_ENTRIES
    if filter_choice == "Blocked TCP/22 (SSH) only":
        entries = [e for e in _LOG_ENTRIES if e["port"] == "22" and e["action"] == "DENY"]

    st.table({
        "Time": [e["time"] for e in entries], "Source": [e["source"] for e in entries],
        "Destination": [e["destination"] for e in entries], "Protocol": [e["protocol"] for e in entries],
        "Port": [e["port"] for e in entries], "Action": [e["action"] for e in entries], "Rule": [e["rule"] for e in entries],
    })

    guidance_panel.render_explanation(
        "Every log entry ties directly back to an actual rule evaluation - the same mechanism you've "
        "used throughout this investigation, just recorded over time instead of tested one packet at "
        "a time. Filtering for a specific pattern (like repeated SSH denials from multiple sources) is "
        "exactly how logs support both troubleshooting (\"why is this failing?\") and security "
        "monitoring (\"is something unusual happening?\")."
    )
    guidance_panel.render_next_step("With every core concept covered, put it all together in a hands-on troubleshooting investigation.")