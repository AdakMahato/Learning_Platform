"""Independent routing-fault diagnosis challenge (the story's final test).

Presents one randomly-chosen routing-table scenario at a time, showing a
realistic (but small) network and a test packet that fails to reach its
destination for a specific, diagnosable reason. The student inspects the
routing table and packet path themselves, then submits a diagnosis for
detailed, evidence-based feedback - mirroring the architecture of this
platform's other diagnostic challenges (components.computer_networks.diagnostic_challenge,
components.computer_networks.website_diagnostic_challenge, components.computer_networks.game_diagnostic_challenge)
closely, but built around routing-table faults specifically.

    Story
          v
    Scenario bank (this module) - a small routing table plus a
    deliberately faulty entry per scenario, and diagnosis/scoring state
          v
    components.computer_networks.routing_fundamentals.longest_prefix_match - the exact
    same lookup logic taught throughout the story, reused here rather
    than reimplemented
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components.computer_networks.routing_fundamentals import ip_in_network, longest_prefix_match

CATEGORIES: tuple[str, ...] = (
    "missing_route", "wrong_next_hop", "wrong_prefix", "broken_interface", "wrong_default_route",
)

CATEGORY_LABELS: dict[str, str] = {
    "missing_route": "Missing route (no route to the destination network at all)",
    "wrong_next_hop": "Wrong next hop configured on an otherwise-correct route",
    "wrong_prefix": "Incorrect prefix length - the route doesn't actually cover the intended network",
    "broken_interface": "The outgoing interface for the correct route is down",
    "wrong_default_route": "Incorrect default route sending unmatched traffic the wrong way",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "missing_route": (
        "Why routes don't appear on their own",
        "Static routes never configure themselves - if nobody added a route (and no dynamic "
        "protocol learned one), the destination is genuinely unreachable, exactly like the static "
        "routing failure demonstrated earlier in this story.",
    ),
    "wrong_next_hop": (
        "A route can match and still fail",
        "Longest-prefix matching only checks whether the *network* portion matches - it says "
        "nothing about whether the configured next hop is actually correct. A route can win the "
        "lookup and still send the packet nowhere useful.",
    ),
    "wrong_prefix": (
        "Prefix length changes what a route actually covers",
        "A route with the wrong prefix length doesn't cover the network an administrator intended - "
        "it might be too broad (accidentally matching addresses it shouldn't) or too narrow "
        "(missing addresses it should have covered), exactly the CIDR arithmetic from earlier.",
    ),
    "broken_interface": (
        "A correct route through a broken link still fails",
        "The routing table can be perfectly correct on paper while the underlying physical link "
        "listed as the outgoing interface is actually down - routing information and physical "
        "reality are two different things that both have to be true.",
    ),
    "wrong_default_route": (
        "The default route isn't special - it's just another entry",
        "An incorrect default route only affects traffic that has no more specific match, exactly "
        "as taught earlier - but for that unmatched traffic, a wrong default route sends it "
        "confidently in the wrong direction rather than failing loudly.",
    ),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "missing_route", "category": "missing_route",
        "incident": "Users in Network 192.168.10.0/24 report they cannot reach Server Y at 172.16.5.10.",
        "destination": "172.16.5.10",
        "routes": [("192.168.10.0", 24, "connected", "LAN1"), ("10.0.0.0", 30, "connected", "WAN1")],
        "evidence": (
            ("The source network's own connected route is present and correct", False),
            ("No route in the table covers 172.16.5.10 at all - not even a default route", True),
        ),
    },
    {
        "id": "wrong_next_hop", "category": "wrong_next_hop",
        "incident": "Users in Network 192.168.10.0/24 report they cannot reach Server Y at 172.16.5.10.",
        "destination": "172.16.5.10",
        "routes": [("192.168.10.0", 24, "connected", "LAN1"), ("172.16.5.0", 24, "10.0.0.99", "WAN1"), ("10.0.0.0", 30, "connected", "WAN1")],
        "evidence": (
            ("A route for 172.16.5.0/24 exists and correctly wins longest-prefix matching", True),
            ("Its next hop (10.0.0.99) is not a real, reachable neighbor on this link", True),
        ),
    },
    {
        "id": "wrong_prefix", "category": "wrong_prefix",
        "incident": "Users in Network 192.168.10.0/24 report they cannot reach Server Y at 172.16.5.10.",
        "destination": "172.16.5.10",
        "routes": [("192.168.10.0", 24, "connected", "LAN1"), ("172.16.5.16", 28, "10.0.0.2", "WAN1"), ("10.0.0.0", 30, "connected", "WAN1")],
        "evidence": (
            ("A route toward the 172.16.5.x range exists, with a real, correct-looking next hop", False),
            ("Its prefix is 172.16.5.16/28 (covering only .16-.31) - it does not actually include 172.16.5.10", True),
        ),
    },
    {
        "id": "broken_interface", "category": "broken_interface",
        "incident": "Users in Network 192.168.10.0/24 report they cannot reach Server Y at 172.16.5.10.",
        "destination": "172.16.5.10",
        "routes": [("192.168.10.0", 24, "connected", "LAN1"), ("172.16.5.0", 24, "10.0.0.2", "WAN1 (down)"), ("10.0.0.0", 30, "connected", "WAN1 (down)")],
        "evidence": (
            ("The route for 172.16.5.0/24 is entirely correct on paper - right prefix, right next hop", True),
            ("The outgoing interface (WAN1) is physically down", True),
        ),
    },
    {
        "id": "wrong_default_route", "category": "wrong_default_route",
        "incident": "Users in Network 192.168.10.0/24 report they cannot reach an external site at 8.8.8.8.",
        "destination": "8.8.8.8",
        "routes": [("192.168.10.0", 24, "connected", "LAN1"), ("10.0.0.0", 30, "connected", "WAN1"), ("0.0.0.0", 0, "10.0.0.250", "WAN1")],
        "evidence": (
            ("No specific route matches 8.8.8.8, so the default route is the only candidate", True),
            ("The default route's next hop (10.0.0.250) is not the actual ISP gateway - it's misconfigured", True),
        ),
    },
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("routing_diagnostic_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("routing_diagnostic_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {
        "scenario_id": scenario["id"], "inspected_table": False, "tested_packet": False,
        "submitted": False, "attempt": counters[instance_id],
    }


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("routing_diagnostic_instances", {}).get(instance_id)
    return bool(state and state["submitted"])


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.markdown("#### 🕵️ Diagnose the Routing Problem")
    st.info(f"**NETWORK INCIDENT**\n\n{scenario['incident']}")
    st.caption("Inspect the topology, the routing table, and the packet's path yourself - nothing here is pre-highlighted for you.")

    _render_investigation(instance_id, state, scenario)
    st.divider()
    _render_diagnosis_panel(instance_id, state, scenario)


def _render_investigation(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("###### 🔧 Investigation")

    with st.expander("📋 Inspect the routing table"):
        state["inspected_table"] = True
        st.table({
            "Destination": [f"{net}/{plen}" for net, plen, _, _ in scenario["routes"]],
            "Next hop": [nh for _, _, nh, _ in scenario["routes"]],
            "Interface": [iface for _, _, _, iface in scenario["routes"]],
        })

    with st.expander("📦 Test the packet path"):
        state["tested_packet"] = True
        dest = scenario["destination"]
        routes_as_tuples = [(net, plen) for net, plen, _, _ in scenario["routes"]]
        best = longest_prefix_match(dest, routes_as_tuples)
        st.markdown(f"**Testing destination:** `{dest}`")
        for net, plen, nh, iface in scenario["routes"]:
            matched = ip_in_network(dest, net, plen)
            st.markdown(f"`{net}/{plen}` {'✅ MATCH' if matched else '❌ no match'} - next hop `{nh}`, interface `{iface}`")
        if best:
            matched_route = next(r for r in scenario["routes"] if (r[0], r[1]) == best)
            st.markdown(f"**Selected route:** `{best[0]}/{best[1]}` via `{matched_route[2]}` on `{matched_route[3]}`")
            if "down" in matched_route[3]:
                st.error("🚫 That interface is down - the packet cannot actually be transmitted.")
            else:
                st.warning("⚠️ A route was selected - but check carefully whether its next hop and prefix are actually correct.")
        else:
            st.error(f"🚫 No route matches {dest} at all - not even a default route.")


def _render_diagnosis_panel(instance_id: str, state: dict[str, Any], scenario: dict[str, Any]) -> None:
    st.markdown("###### 🩺 Submit a Diagnosis")

    if state["submitted"]:
        _render_result(state, scenario)
        if st.button("🔄 New Scenario", key=f"routediag_{instance_id}_{state['attempt']}_new"):
            st.session_state["routing_diagnostic_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not (state["inspected_table"] and state["tested_packet"]):
        st.caption("Inspect both the routing table and the packet path above before submitting a diagnosis.")
        return

    key = f"routediag_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_choice")

    if st.button("Submit Diagnosis", key=f"{key}_submit"):
        selected_category = CATEGORIES[labels.index(selected_label)]
        state.update({
            "submitted": True, "selected_category": selected_category,
            "correct": selected_category == scenario["category"],
        })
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
    for observation, supports in scenario["evidence"]:
        st.markdown(f"{'✓' if supports else '○'} {observation}")

    st.markdown("**Correct behavior**")
    st.caption("Once fixed, the packet should match the intended route, use a real reachable next hop, and successfully transmit out a working interface.")

    st.markdown("**Deeper concept**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    st.markdown("**Common misconception**")
    st.caption(_misconception_note(scenario["category"]))


def _misconception_note(category: str) -> str:
    notes = {
        "missing_route": "It's easy to assume a router \"just knows\" how to reach any valid-looking IP address - it only knows what it was told, through connected interfaces, static configuration, or a routing protocol.",
        "wrong_next_hop": "A route appearing in the table and matching the destination doesn't guarantee it's actually correct - the next hop itself has to be validated too.",
        "wrong_prefix": "A route that looks like it's \"for\" a destination based on the network address alone can still exclude that exact destination once the prefix length is checked carefully.",
        "broken_interface": "A perfectly-configured routing table doesn't guarantee working connectivity - the underlying physical/logical path still has to actually be up.",
        "wrong_default_route": "The default route is easy to overlook as \"just a fallback\" - but a wrong default route actively misdirects every packet that relies on it, rather than simply doing nothing.",
    }
    return notes[category]