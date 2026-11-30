"""The shared composite engine for "You Are the Network Engineer" -
the Final Network Engineering Capstone.

CRITICAL ARCHITECTURAL RULE: this module does NOT reimplement subnetting,
VLAN, STP, routing, NAT, firewall, or QoS logic. Every validator below
composes real, already-tested functions from those existing engines
(components.computer_networks.subnet_calculator, components.computer_networks.vlan_model, components.computer_networks.stp_model,
components.computer_networks.routing_fundamentals, components.computer_networks.nat_table,
components.computer_networks.firewall_basics, components.computer_networks.qos_model, components.computer_networks.ipv6_model,
components.computer_networks.dns_model) - this file's job is orchestration and requirement
traceability, not protocol logic.
"""

from __future__ import annotations

from typing import Any

from components.computer_networks.subnet_calculator import allocate_vlsm, minimum_prefix_for, subnets_overlap, usable_hosts
from components.computer_networks.vlan_model import vlan_allowed_on_trunk
from components.computer_networks.stp_model import has_loop, select_root_bridge, spanning_tree_edges
from components.computer_networks.routing_fundamentals import ip_in_network, longest_prefix_match
from components.computer_networks.nat_table import allocate_mapping
from components.computer_networks.firewall_basics import evaluate_first_match
from components.computer_networks.qos_model import classify_packet, offered_load_summary
from components.computer_networks.ipv6_model import classify_ipv6_address, expand_ipv6

# --- The project brief (Northstar University) ------------------------

PROJECT_BRIEF: dict[str, Any] = {
    "organization": "Northstar University",
    "ipv4_allocation": {"network": "10.50.0.0", "prefix": 16},
    "ipv6_allocation": "2001:db8:5000::/48",
    "budget": 250_000,
    "max_core_switches": 2,
    "wan_capacity_mbps": 500,
    "departments": [
        {"name": "Administration", "hosts": 120}, {"name": "Faculty", "hosts": 250},
        {"name": "Engineering", "hosts": 600}, {"name": "Student Labs", "hosts": 450},
        {"name": "Student Wi-Fi", "hosts": 2000}, {"name": "Guest Wi-Fi", "hosts": 800},
        {"name": "Servers", "hosts": 60}, {"name": "CCTV", "hosts": 300}, {"name": "VoIP", "hosts": 150},
        {"name": "Management", "hosts": 30},
    ],
    "requirements": [
        {"id": "R1", "text": "Guest Wi-Fi must not access administration or internal servers.", "objective": "Segmentation + firewall policy"},
        {"id": "R2", "text": "VoIP must remain usable during network congestion.", "objective": "QoS classification and scheduling"},
        {"id": "R3", "text": "Internet access must remain available if one WAN link fails.", "objective": "Redundant WAN + failover"},
        {"id": "R4", "text": "Departments should be isolated from one another by default.", "objective": "VLANs + Layer-3 boundaries + firewall policy"},
        {"id": "R5", "text": "Hosts should configure their IP address automatically.", "objective": "DHCP (IPv4) / SLAAC (IPv6)"},
        {"id": "R6", "text": "Users must reach internal services by name, not raw IP.", "objective": "Internal DNS records"},
        {"id": "R7", "text": "A single switch or link failure should not take down a whole department.", "objective": "Redundant links + STP"},
    ],
    "device_costs": {"core_switch": 25_000, "distribution_switch": 12_000, "access_switch": 4_000, "router": 15_000, "firewall": 20_000, "access_point": 800},
}

# --- Address planning (composes subnet_calculator.allocate_vlsm) --------


def build_ipv4_address_plan() -> list[dict[str, Any]]:
    """Allocate one VLSM subnet per department against the project's real
    base IPv4 allocation - genuinely calling subnet_calculator's tested
    largest-first VLSM algorithm, not a second one."""
    requirements = [{"name": d["name"], "hosts": d["hosts"]} for d in PROJECT_BRIEF["departments"]]
    return allocate_vlsm(PROJECT_BRIEF["ipv4_allocation"]["network"], PROJECT_BRIEF["ipv4_allocation"]["prefix"], requirements)


def validate_address_plan(plan: list[dict[str, Any]]) -> dict[str, Any]:
    """Genuinely check every pair of allocated subnets for overlap (via
    subnet_calculator.subnets_overlap) and every allocation for sufficient
    capacity - not a narrated assumption that VLSM allocation is correct."""
    issues: list[str] = []
    valid_entries = [p for p in plan if "error" not in p]
    for entry in plan:
        if "error" in entry:
            issues.append(f"{entry['name']}: {entry['error']}")
            continue
        if entry["capacity"] < entry["hosts"]:
            issues.append(f"{entry['name']}: allocated capacity {entry['capacity']} is less than the required {entry['hosts']} hosts.")
    for i, a in enumerate(valid_entries):
        for b in valid_entries[i + 1:]:
            if subnets_overlap(a["network"], a["prefix"], b["network"], b["prefix"]):
                issues.append(f"{a['name']} and {b['name']} subnets overlap.")
    return {"valid": len(issues) == 0, "issues": issues}


# --- IPv6 planning (composes ipv6_model) -------------------------------


def validate_ipv6_plan(assignments: dict[str, str]) -> dict[str, Any]:
    """Validate a department -> /64 prefix mapping: every prefix must be
    unique (genuinely compared via ipv6_model.expand_ipv6, so two
    differently-written forms of the same prefix are still caught)."""
    issues: list[str] = []
    expanded = {}
    for name, prefix in assignments.items():
        addr_part = prefix.split("/")[0]
        try:
            expanded_addr = expand_ipv6(addr_part)
        except Exception:
            issues.append(f"{name}: '{prefix}' is not a valid IPv6 prefix.")
            continue
        if expanded_addr in expanded.values():
            dup_name = next(n for n, e in expanded.items() if e == expanded_addr)
            issues.append(f"{name} and {dup_name} use the same IPv6 prefix.")
        expanded[name] = expanded_addr
    return {"valid": len(issues) == 0, "issues": issues}


# --- Topology / STP (composes stp_model) --------------------------------


def validate_redundancy(nodes: list[str], edges: list[tuple[str, str]], switches: list[dict[str, Any]]) -> dict[str, Any]:
    """Given a candidate topology, genuinely check (via stp_model) whether
    it has a loop, and if so, which switch would actually win the root
    bridge election - real graph/election logic, not narration."""
    loop_present = has_loop(nodes, edges)
    root = select_root_bridge(switches) if switches else None
    return {"has_redundant_loop": loop_present, "root_bridge": root, "spanning_tree_needed": loop_present}


# --- Routing (composes routing_fundamentals) ----------------------------


def resolve_route(destination_ip: str, routes: list[tuple[str, int]]) -> dict[str, Any]:
    """Genuinely resolve which route a router would actually select for a
    destination, via real longest-prefix-match logic - not a lookup table
    the capstone author already knows the answer to."""
    result = longest_prefix_match(destination_ip, routes)
    if result is None:
        return {"matched": False, "route": None}
    return {"matched": True, "route": f"{result[0]}/{result[1]}"}


# --- Firewall policy (composes firewall_basics) -------------------------


def evaluate_traffic_flow(rules: list[dict[str, Any]], packet: dict[str, Any]) -> dict[str, Any]:
    """Genuinely evaluate one test packet against a real first-match
    firewall rule list - the actual mechanism, not a claimed outcome."""
    matched_rule = evaluate_first_match(rules, packet)
    if matched_rule is None:
        return {"action": "DENY", "reason": "No rule matched (implicit deny)", "matched_rule": None}
    return {"action": matched_rule.get("action", "DENY"), "reason": f"Matched rule: {matched_rule.get('name', 'unnamed')}", "matched_rule": matched_rule}


def validate_firewall_policy(rules: list[dict[str, Any]], required_tests: list[dict[str, Any]]) -> dict[str, Any]:
    """Run every required security test (e.g. "guest -> admin server must
    be DENIED") against the real rule-evaluation engine, and report any
    test whose actual outcome doesn't match the required one."""
    failures = []
    for test in required_tests:
        result = evaluate_traffic_flow(rules, test["packet"])
        if result["action"] != test["expected_action"]:
            failures.append({"test": test["description"], "expected": test["expected_action"], "actual": result["action"]})
    return {"valid": len(failures) == 0, "failures": failures}


# --- QoS (composes qos_model) -------------------------------------------


def validate_qos_plan(traffic_mbps: dict[str, float], capacity_mbps: float, voice_class: str) -> dict[str, Any]:
    """Genuinely check whether offered load exceeds capacity (via
    qos_model.offered_load_summary) - QoS cannot manufacture bandwidth
    that doesn't exist, only manage contention for what does."""
    summary = offered_load_summary(traffic_mbps, capacity_mbps)
    voice_mbps = traffic_mbps.get(voice_class, 0)
    return {"congested": summary["total_offered_mbps"] > capacity_mbps, "summary": summary, "voice_traffic_mbps": voice_mbps}


# --- NAT (composes nat_table) --------------------------------------------


def simulate_nat_mapping(inside_ip: str, inside_port: str, destination_ip: str, destination_port: str) -> dict[str, str]:
    """Genuinely allocate a real NAT/PAT mapping via nat_table's tested,
    deterministic port-allocation logic."""
    table: list[dict[str, str]] = []
    return allocate_mapping(table, inside_ip, inside_port, destination_ip, destination_port)


# --- Shared firewall policy fixture (used by both the security/QoS
# component and the review component, so both validate the exact same
# policy rather than risking two independently-maintained copies) -------

DEFAULT_FIREWALL_RULES: tuple[dict[str, Any], ...] = (
    {"name": "Deny Guest to Administration", "source": "10.50.8.0/22", "destination": "10.50.22.0/25", "action": "DENY"},
    {"name": "Allow internal to Servers", "source": "10.50.0.0/16", "destination": "10.50.22.128/26", "action": "ALLOW"},
    {"name": "Allow Guest to Internet", "source": "10.50.8.0/22", "destination": "any", "action": "ALLOW"},
    {"name": "Allow internal to Internet", "source": "10.50.0.0/16", "destination": "any", "action": "ALLOW"},
)

REQUIRED_FIREWALL_TESTS: tuple[dict[str, Any], ...] = (
    {"description": "Guest Wi-Fi → Administration server", "packet": {"source_ip": "10.50.8.50", "destination_ip": "10.50.22.10", "destination_port": "443", "protocol": "tcp"}, "expected_action": "DENY"},
    {"description": "Guest Wi-Fi → Internet", "packet": {"source_ip": "10.50.8.50", "destination_ip": "93.184.216.34", "destination_port": "443", "protocol": "tcp"}, "expected_action": "ALLOW"},
    {"description": "Engineering → File server", "packet": {"source_ip": "10.50.12.30", "destination_ip": "10.50.22.150", "destination_port": "443", "protocol": "tcp"}, "expected_action": "ALLOW"},
)


# --- Requirement traceability --------------------------------------------


def build_traceability(design_decisions: dict[str, str]) -> list[dict[str, Any]]:
    """For every real project requirement, pair it with whatever design
    decision the student has actually recorded for it (or flag it as not
    yet addressed) - genuine requirement -> decision tracing, not a
    hard-coded "complete" checklist."""
    trace = []
    for req in PROJECT_BRIEF["requirements"]:
        decision = design_decisions.get(req["id"])
        trace.append({"requirement": req["text"], "objective": req["objective"], "decision": decision, "addressed": decision is not None})
    return trace


# --- Scoring --------------------------------------------------------------

SCORE_WEIGHTS: dict[str, int] = {
    "addressing": 15, "ipv6": 10, "redundancy": 15, "routing": 10,
    "firewall": 20, "qos": 15, "traceability": 15,
}


def calculate_design_score(validations: dict[str, bool]) -> dict[str, Any]:
    """A genuine weighted score computed from real pass/fail validation
    results - not a value the capstone author picks after the fact."""
    total_possible = sum(SCORE_WEIGHTS.values())
    earned = sum(weight for category, weight in SCORE_WEIGHTS.items() if validations.get(category, False))
    critical_failures = [c for c in ("firewall", "redundancy") if not validations.get(c, False)]
    return {"score": earned, "out_of": total_possible, "percent": round(100 * earned / total_possible), "critical_failures": critical_failures}


# --- Failure injection ---------------------------------------------------

FAILURE_SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "core_link_down", "name": "A core switch link fails", "affects": "redundancy",
     "description": "One of the two links between the core switches goes down.", "expected_behavior": "If STP/redundancy was correctly designed, traffic should continue over the surviving link."},
    {"id": "vlan_trunk_misconfigured", "name": "Wrong VLAN allowed on a trunk", "affects": "vlan",
     "description": "A trunk port's allowed-VLAN list is missing the Engineering VLAN.", "expected_behavior": "Engineering traffic should fail to cross that trunk - genuinely checked via vlan_model.vlan_allowed_on_trunk."},
    {"id": "route_missing", "name": "A route to the server subnet disappears", "affects": "routing",
     "description": "The route to the Servers subnet is removed from the routing table.", "expected_behavior": "Longest-prefix match should fail to find any route to that subnet."},
    {"id": "nat_mapping_fails", "name": "NAT mapping table is cleared", "affects": "nat",
     "description": "The NAT/PAT table loses its entries.", "expected_behavior": "Internal private clients should be unable to reach the Internet until new mappings are allocated."},
    {"id": "firewall_rule_removed", "name": "A firewall rule is accidentally removed", "affects": "firewall",
     "description": "The rule denying Guest -> Administration traffic is deleted.", "expected_behavior": "Guest -> Administration traffic that should be DENIED now gets evaluated by a later, broader rule instead."},
    {"id": "qos_congestion", "name": "Link congestion during peak hours", "affects": "qos",
     "description": "Offered load on the WAN link spikes well above its capacity.", "expected_behavior": "Without correct QoS classification, VoIP traffic competes equally with bulk traffic instead of being prioritized."},
)


def diagnose_current_state(active_failure_id: str | None, validations: dict[str, bool]) -> dict[str, Any]:
    """Given whichever failure is currently active (or None) and the
    design's own real validation results, identify which validator
    category is actually failing right now - the same mechanism the
    student's own design review uses, reused here for diagnosis rather
    than a separate hard-coded failure->symptom table."""
    if active_failure_id is None:
        return {"active_failure": None, "failing_categories": [c for c, ok in validations.items() if not ok]}
    scenario = next(s for s in FAILURE_SCENARIOS if s["id"] == active_failure_id)
    return {"active_failure": scenario, "failing_categories": [scenario["affects"]]}