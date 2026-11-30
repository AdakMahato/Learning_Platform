"""Reusable network-troubleshooting diagnostic challenge.

Presents one randomly-chosen fault scenario at a time from a small bank,
gives the student free-choice access to the same five investigation tools
regardless of which fault they got, and only accepts a diagnosis after some
investigation has happened. Built entirely on existing components - it
never builds a NetworkModel, packet, or DNS zone itself:

    Mission / Sandbox
          v
    Diagnostic challenge (this module) - owns scenario bank, tool-usage
    tracking, diagnosis state, and scoring
          v
    network_graph / ip_configuration / icmp_simulator / arp_simulator /
    dns_explorer - whichever existing tool the student picks, called
    directly (like arp_simulator/icmp_simulator already call network_graph
    and packet_inspector directly, rather than through the registry, to
    avoid a circular import with visualization_registry itself)

This deliberately does NOT reuse the Mission Engine's "variants" mechanism
(core.mission_engine): that mechanism forces every tool stage to share one
randomly-picked config in a fixed sequence, which is exactly the pattern
that let a student infer the fault from *which stage's Next button lit up*.
Here, all five tools are always available, in any order, and only this
module - not the Mission Engine - knows which scenario is active.

Every value shown (IP addresses, DNS records, failure states) is part of a
small built-in educational scenario bank - none of it is a real query.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components.computer_networks import arp_simulator, dns_explorer, icmp_simulator, ip_configuration, network_graph

# --- Scenario bank ---------------------------------------------------------

_HEALTHY_NETWORK: dict[str, Any] = {
    "nodes": [
        {"id": "laptop", "type": "host", "label": "Laptop", "ip": "192.168.1.42", "mac": "AA:BB:CC:00:00:01"},
        {"id": "access_point", "type": "access_point", "label": "Wi-Fi Access Point"},
        {"id": "router", "type": "router", "label": "Router", "ip": "192.168.1.1", "mac": "AA:BB:CC:00:00:FF"},
        {"id": "internet", "type": "server", "label": "Internet Server", "ip": "8.8.8.8", "mac": "AA:BB:CC:00:00:08"},
    ],
    "links": [
        {"source": "laptop", "target": "access_point", "type": "wifi"},
        {"source": "access_point", "target": "router", "type": "ethernet"},
        {"source": "router", "target": "internet", "type": "wan"},
    ],
}


def _network_with(node_overrides: dict[str, dict[str, Any]] | None = None,
                   link_overrides: dict[tuple[str, str], dict[str, Any]] | None = None) -> dict[str, Any]:
    """Return a deep-enough copy of the healthy network with per-node/link overrides applied."""
    network = {
        "nodes": [dict(n) for n in _HEALTHY_NETWORK["nodes"]],
        "links": [dict(link) for link in _HEALTHY_NETWORK["links"]],
    }
    for node in network["nodes"]:
        if node_overrides and node["id"] in node_overrides:
            node.update(node_overrides[node["id"]])
    if link_overrides:
        for link in network["links"]:
            key = (link["source"], link["target"])
            if key in link_overrides:
                link.update(link_overrides[key])
    return network


_DUPLICATE_IP_NETWORK: dict[str, Any] = {
    "nodes": [
        {"id": "laptop", "type": "host", "label": "Laptop", "ip": "192.168.1.42", "mac": "AA:BB:CC:00:00:01"},
        {"id": "rogue_device", "type": "host", "label": "Unknown Device", "ip": "192.168.1.42", "mac": "AA:BB:CC:00:00:99"},
        {"id": "access_point", "type": "access_point", "label": "Wi-Fi Access Point"},
        {"id": "router", "type": "router", "label": "Router", "ip": "192.168.1.1", "mac": "AA:BB:CC:00:00:FF"},
        {"id": "internet", "type": "server", "label": "Internet Server", "ip": "8.8.8.8", "mac": "AA:BB:CC:00:00:08"},
    ],
    "links": [
        {"source": "laptop", "target": "access_point", "type": "wifi"},
        {"source": "rogue_device", "target": "access_point", "type": "wifi"},
        {"source": "access_point", "target": "router", "type": "ethernet"},
        {"source": "router", "target": "internet", "type": "wan"},
    ],
}

# Fixed, ordered list of possible diagnoses - always shown in full,
# regardless of the active scenario, so the option list itself never leaks
# which fault is active.
CATEGORIES: tuple[str, ...] = (
    "wrong_gateway",
    "wrong_subnet",
    "arp_failure",
    "router_failure",
    "link_failure",
    "wrong_dns_server",
    "dns_unavailable",
    "invalid_ip_config",
    "duplicate_ip",
)

CATEGORY_LABELS: dict[str, str] = {
    "wrong_gateway": "Incorrect default gateway",
    "wrong_subnet": "Incorrect subnet/prefix configuration",
    "arp_failure": "Local address-resolution (ARP) / connectivity problem",
    "router_failure": "Router failure",
    "link_failure": "Broken link/path",
    "wrong_dns_server": "Incorrect DNS server configured",
    "dns_unavailable": "DNS service unavailable",
    "invalid_ip_config": "Invalid/no host network configuration",
    "duplicate_ip": "Duplicate IPv4 address on the network",
}

# (topic name matching an existing concept stage, 1-2 sentence recap)
CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "wrong_gateway": (
        "Default gateway",
        "The default gateway is the device a host sends traffic to for anything outside its own "
        "subnet. If the configured value doesn't fall inside the host's own network, the host can't "
        "actually use it - even when the real router works fine.",
    ),
    "wrong_subnet": (
        "Network and host portions, CIDR, subnet masks",
        "The prefix determines which addresses count as \"local\" to a host. Get it wrong, and a "
        "device that should be on the same network - like the router - gets treated as remote, even "
        "though nothing about the router itself changed.",
    ),
    "arp_failure": (
        "The ARP cache / ARP request and reply",
        "Even with correct IP configuration, a device still needs to resolve a neighbor's MAC address "
        "before it can put a frame on the wire. If that local resolution can't complete, IP-level "
        "connectivity never gets a chance to work.",
    ),
    "router_failure": (
        "Local vs. remote communication",
        "A failed router breaks everything that depends on it forwarding traffic - local link "
        "connectivity (Wi-Fi, ARP to nearby devices) can remain fine, while anything beyond the local "
        "segment stops working entirely.",
    ),
    "link_failure": (
        "Local vs. remote communication",
        "The router being healthy doesn't help if the path to it is broken. A single failed link can "
        "isolate a device just as completely as a failed device would - the network graph is what "
        "reveals which one actually happened.",
    ),
    "wrong_dns_server": (
        "The resolver",
        "If the configured DNS server address itself is wrong - pointing at a resolver that isn't the "
        "one actually available on this network - resolution can't even begin, even though every other "
        "layer works.",
    ),
    "dns_unavailable": (
        "DNS failure modes",
        "A correctly configured resolver can still fail to get an answer if something further up the "
        "hierarchy - commonly the authoritative server for the specific domain - doesn't respond. The "
        "configuration was never the problem.",
    ),
    "invalid_ip_config": (
        "Logical addressing and IPv4",
        "A device that couldn't get a real address from the network (e.g. a failed DHCP lease) may "
        "fall back to a self-assigned address that can't reach anything beyond the local segment - the "
        "address itself is the tell.",
    ),
    "duplicate_ip": (
        "IP address vs. MAC address",
        "IP addresses are only useful if they're unique on the network. Two devices claiming the same "
        "address creates ambiguity about which one traffic for that address should actually reach.",
    ),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "wrong_gateway",
        "category": "wrong_gateway",
        "incident": "A laptop shows a strong Wi-Fi connection, but nothing beyond the local network loads.",
        "key_tool": "ip_configuration",
        "network": _HEALTHY_NETWORK,
        "ip_config": {"ip": "192.168.1.42", "prefix": 24, "gateway": "192.168.2.1", "dns": "192.168.1.1"},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Normal"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("Host address is configured as 192.168.1.42/24", False),
            ("Default gateway is configured as 192.168.2.1", False),
            ("192.168.2.1 falls outside the 192.168.1.0/24 network", True),
            ("Ping and ARP to the actual router (192.168.1.1) both succeed", False),
        ),
    },
    {
        "id": "wrong_subnet",
        "category": "wrong_subnet",
        "incident": "A laptop connects fine but can't reach the router, even though the router is clearly working for other devices.",
        "key_tool": "ip_configuration",
        "network": _HEALTHY_NETWORK,
        "ip_config": {"ip": "192.168.1.200", "prefix": 25, "gateway": "192.168.1.1", "dns": "192.168.1.1"},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Normal"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("Host address is configured as 192.168.1.200/25", False),
            ("A /25 prefix here means the host's own network is 192.168.1.128/25", True),
            ("The router's address, 192.168.1.1, falls in 192.168.1.0/25 - a different subnet", True),
            ("The gateway value itself (192.168.1.1) is the normal, expected one", False),
        ),
    },
    {
        "id": "arp_failure",
        "category": "arp_failure",
        "incident": "A laptop is connected to Wi-Fi, IP configuration looks reasonable, but nothing works.",
        "key_tool": "arp",
        "network": _network_with(node_overrides={"access_point": {"status": "failed"}}),
        "ip_config": {"ip": "192.168.1.42", "prefix": 24, "gateway": "192.168.1.1", "dns": "192.168.1.1"},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Normal"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("IP configuration (address, prefix, gateway) is all correct", False),
            ("Ping to the gateway fails", True),
            ("ARP resolution for the gateway's MAC address never completes", True),
            ("The network graph shows the access point itself is down", True),
        ),
    },
    {
        "id": "router_failure",
        "category": "router_failure",
        "incident": "A whole apartment loses external connectivity at the same time, though local Wi-Fi still shows as connected.",
        "key_tool": "network_graph",
        "network": _network_with(node_overrides={"router": {"status": "failed"}}),
        "ip_config": {"ip": "192.168.1.42", "prefix": 24, "gateway": "192.168.1.1", "dns": "192.168.1.1"},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Normal"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("The access point is up, and the laptop's link to it is healthy", False),
            ("The network graph shows the router itself marked as failed", True),
            ("Ping and ARP to the router both fail", True),
            ("IP configuration on the laptop is entirely correct", False),
        ),
    },
    {
        "id": "link_failure",
        "category": "link_failure",
        "incident": "A laptop that worked yesterday now can't reach anything beyond the local access point.",
        "key_tool": "network_graph",
        "network": _network_with(link_overrides={("access_point", "router"): {"status": "failed"}}),
        "ip_config": {"ip": "192.168.1.42", "prefix": 24, "gateway": "192.168.1.1", "dns": "192.168.1.1"},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Normal"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("Both the access point and the router show as up in the network graph", False),
            ("The link between the access point and the router is marked as failed", True),
            ("Ping and ARP to the router both fail - there's no operational path", True),
            ("IP configuration on the laptop is entirely correct", False),
        ),
    },
    {
        "id": "wrong_dns_server",
        "category": "wrong_dns_server",
        "incident": "A laptop can browse by typing raw IP addresses, but no website loads by name.",
        "key_tool": "ip_configuration",
        "network": _HEALTHY_NETWORK,
        "ip_config": {"ip": "192.168.1.42", "prefix": 24, "gateway": "192.168.1.1", "dns": "203.0.113.53"},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Resolver unavailable"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("Gateway (192.168.1.1) and IP configuration are otherwise correct", False),
            ("Ping and ARP to the gateway both succeed", False),
            ("DNS server is configured as 203.0.113.53, not the network's usual resolver", True),
            ("Recursive resolution can't even begin - the configured resolver isn't reachable", True),
        ),
    },
    {
        "id": "dns_unavailable",
        "category": "dns_unavailable",
        "incident": "A laptop can reach IP addresses directly, including known-good external ones, but domain names fail intermittently across many devices.",
        "key_tool": "dns",
        "network": _HEALTHY_NETWORK,
        "ip_config": {"ip": "192.168.1.42", "prefix": 24, "gateway": "192.168.1.1", "dns": "192.168.1.1"},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Authoritative server unavailable"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("IP configuration, including the DNS server address, is entirely normal", False),
            ("Ping and ARP to the gateway both succeed", False),
            ("Ping to an external IP address (8.8.8.8) succeeds", False),
            ("The resolver reaches the hierarchy, but the authoritative server never responds", True),
        ),
    },
    {
        "id": "invalid_ip_config",
        "category": "invalid_ip_config",
        "incident": "A laptop shows as \"connected\" to Wi-Fi, but every connectivity test fails immediately.",
        "key_tool": "ip_configuration",
        "network": _HEALTHY_NETWORK,
        "ip_config": {"ip": "169.254.23.5", "prefix": 16, "gateway": "", "dns": ""},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Normal"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("Host address is 169.254.23.5/16 - a self-assigned (APIPA) address", True),
            ("No valid default gateway is configured", True),
            ("No valid DNS server is configured", True),
            ("This address range is never assigned by a working DHCP server", True),
        ),
    },
    {
        "id": "duplicate_ip",
        "category": "duplicate_ip",
        "incident": "Two employees report intermittent, unpredictable connectivity issues on the same office network.",
        "key_tool": "network_graph",
        "network": _DUPLICATE_IP_NETWORK,
        "ip_config": {"ip": "192.168.1.42", "prefix": 24, "gateway": "192.168.1.1", "dns": "192.168.1.1"},
        "dns_config": {"domain": "example.com", "record_type": "A", "simulate_mode": "Normal"},
        "arp_target_ip": "192.168.1.1",
        "icmp_destination": "router",
        "evidence": (
            ("The laptop's own IP configuration looks entirely normal", False),
            ("The network graph shows a second, unexpected device", True),
            ("That second device is also configured with 192.168.1.42", True),
            ("Traffic meant for one device could be answered by either", True),
        ),
    },
)

_SCENARIOS_BY_ID = {scenario["id"]: scenario for scenario in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("network_graph", "🗺️ Network Graph"),
    ("ip_configuration", "🧮 IP Configuration"),
    ("icmp", "📡 Ping / ICMP"),
    ("arp", "🔎 ARP"),
    ("dns", "🔍 DNS"),
)
_TOOL_LABELS = dict(TOOLS)
_PLACEHOLDER_TOOL = "— Select a tool —"


# --- State (pure logic, no Streamlit) --------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("diagnostic_challenge_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    """Start a fresh attempt: a new random scenario and a new attempt number.

    The attempt number is folded into every widget key and embedded-tool
    instance_id for this attempt (see _render_tool_selector), so a "New
    Scenario" click can never inherit a stale tool selection or a stale
    ARP/ICMP/DNS sub-instance - including the edge case where the random
    pick happens to repeat the same scenario as before.
    """
    counters = st.session_state.setdefault("diagnostic_challenge_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    return {
        "scenario_id": random.choice(SCENARIOS)["id"],
        "tools_used": set(),
        "submitted": False,
        "selected_category": None,
        "correct": None,
        "score": None,
        "score_breakdown": None,
        "attempt": counters[instance_id],
    }


def _compute_score(
    scenario: dict[str, Any], tools_used: set[str], selected_category: str,
) -> tuple[int, list[str]]:
    """Return (score, breakdown_lines). Mirrors the spec's simple point model,
    kept transparent (shown to the student) rather than a hidden number.
    """
    correct = selected_category == scenario["category"]
    breakdown: list[str] = []
    score = 0

    if correct:
        score += 100
        breakdown.append("+100 - correct diagnosis")
    else:
        breakdown.append("+0 - diagnosis was not correct")

    key_tool = scenario["key_tool"]
    if key_tool in tools_used:
        score += 20
        breakdown.append(f"+20 - used a tool directly relevant to this fault ({_TOOL_LABELS[key_tool]})")

    if correct and len(tools_used) >= 2:
        score += 20
        breakdown.append("+20 - diagnosis was backed by more than one piece of evidence")

    extra_tools = max(0, len(tools_used) - 3)
    if extra_tools:
        penalty = 5 * extra_tools
        score -= penalty
        breakdown.append(f"-{penalty} - broad, unfocused exploration ({len(tools_used)} tools checked)")

    return score, breakdown


def is_complete(instance_id: str) -> bool:
    """Whether this instance has a submitted diagnosis. Used by the Mission
    Engine to gate stage progression.
    """
    state = st.session_state.get("diagnostic_challenge_instances", {}).get(instance_id)
    return bool(state and state["submitted"])


# --- Rendering ----------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the diagnostic challenge.

    config:
        instance_id: namespaces state (default "default").
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.markdown("#### 🧭 Diagnose the Problem")
    st.info(scenario["incident"])
    st.caption(
        "Use any of the tools below, in any order, to gather evidence before diagnosing. "
        "All five tools are always available, regardless of what's actually wrong."
    )

    _render_tool_selector(instance_id, state, scenario)
    st.divider()
    _render_diagnosis_panel(instance_id, state, scenario)


def _render_tool_selector(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("###### 🔧 Investigation")
    options = [_PLACEHOLDER_TOOL] + [label for _, label in TOOLS]
    chosen_label = st.selectbox(
        "Choose a tool to use", options, key=f"diag_{instance_id}_{state['attempt']}_tool_select"
    )

    if chosen_label == _PLACEHOLDER_TOOL:
        st.caption("Pick a tool above to start gathering evidence.")
        return

    tool_id = next(tid for tid, label in TOOLS if label == chosen_label)
    state["tools_used"].add(tool_id)

    tool_instance_id = f"{instance_id}_{state['attempt']}_{tool_id}"
    with st.container(border=True):
        if tool_id == "network_graph":
            network_graph.render({**scenario["network"], "instance_id": tool_instance_id})
        elif tool_id == "ip_configuration":
            ip_configuration.render({**scenario["ip_config"], "instance_id": tool_instance_id})
        elif tool_id == "icmp":
            icmp_simulator.render({
                "instance_id": tool_instance_id,
                "source": "laptop",
                "destination": scenario["icmp_destination"],
                "network": scenario["network"],
            })
        elif tool_id == "arp":
            arp_simulator.render({
                "instance_id": tool_instance_id,
                "source": "laptop",
                "target_ip": scenario["arp_target_ip"],
                "network": scenario["network"],
            })
        elif tool_id == "dns":
            dns_explorer.render({**scenario["dns_config"], "instance_id": tool_instance_id})

    st.caption(f"Tools checked so far: {', '.join(_TOOL_LABELS[t] for t in sorted(state['tools_used']))}")


def _render_diagnosis_panel(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("###### 🩺 Submit a Diagnosis")

    if state["submitted"]:
        _render_result(state, scenario)
        if st.button("🔄 New Scenario", key=f"diag_{instance_id}_{state['attempt']}_new_scenario"):
            st.session_state["diagnostic_challenge_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["tools_used"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"diag_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diagnosis_choice")

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        score, breakdown = _compute_score(scenario, state["tools_used"], selected_category)
        state["submitted"] = True
        state["selected_category"] = selected_category
        state["correct"] = selected_category == scenario["category"]
        state["score"] = score
        state["score_breakdown"] = breakdown
        st.rerun()


def _render_result(state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("**Diagnosis**")
    if state["correct"]:
        st.success(f"Correct - {CATEGORY_LABELS[scenario['category']]}.")
    else:
        st.error(
            f"Not quite. You diagnosed **{CATEGORY_LABELS[state['selected_category']]}**, but the "
            f"actual cause was **{CATEGORY_LABELS[scenario['category']]}**."
        )

    st.markdown("**Evidence**")
    for observation, is_problem in scenario["evidence"]:
        marker = "✗" if is_problem else "✓"
        st.markdown(f"{marker} {observation}")

    st.markdown("**Concept review**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    st.markdown("**Score**")
    for line in state["score_breakdown"]:
        st.caption(line)
    st.markdown(f"Total: **{state['score']}**")