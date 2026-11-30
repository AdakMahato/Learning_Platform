"""Firewall troubleshooting: 3 guided incidents, then the final independent investigation.

Mirrors the architecture of this platform's other diagnostic challenges
(components.computer_networks.diagnostic_challenge, components.computer_networks.website_diagnostic_challenge,
components.computer_networks.game_diagnostic_challenge, components.computer_networks.routing_diagnostic_challenge,
components.computer_networks.dhcp_failure_lab, components.computer_networks.cli_challenge, components.computer_networks.nat_troubleshooting):
a scenario bank with genuinely distinct root causes, free investigation
order, and detailed evidence-based feedback.

    Investigation
          v
    Scenario bank (this module) - each scenario's rules and NAT/routing
    state, evaluated through components.computer_networks.firewall_basics/firewall_rule_builder's
    real evaluation logic
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.firewall_basics import evaluate_first_match
from components.computer_networks.firewall_rule_builder import format_rule

CATEGORIES: tuple[str, ...] = (
    "firewall_blocks_port", "rule_order_deny_first", "port_forward_but_firewall_blocks",
    "wrong_source_allowed", "routing_not_firewall",
)

CATEGORY_LABELS: dict[str, str] = {
    "firewall_blocks_port": "A firewall rule blocks the destination port outright",
    "rule_order_deny_first": "Rule order: an earlier DENY matches before the intended ALLOW is ever reached",
    "port_forward_but_firewall_blocks": "NAT/port forwarding is configured correctly, but the firewall still blocks it",
    "wrong_source_allowed": "The firewall allows the wrong source subnet, not the one that actually needs access",
    "routing_not_firewall": "The real problem is routing, not the firewall at all",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "firewall_blocks_port": (
        "No rule matching a required port means implicit deny",
        "Exactly like the SSH example from earlier: without an explicit ALLOW for this port, it's "
        "denied by default - the fix is adding a rule that actually matches this traffic.",
    ),
    "rule_order_deny_first": (
        "First-match semantics again",
        "An ALLOW rule that would otherwise work is never reached because a broader DENY rule earlier "
        "in the list already matched the same traffic first - the fix is reordering, not rewriting the rule itself.",
    ),
    "port_forward_but_firewall_blocks": (
        "NAT and firewall are independent - both have to say yes",
        "The port-forwarding mapping is completely correct; the firewall is the actual blocker. Fixing "
        "NAT again would accomplish nothing here - only a firewall rule change resolves this.",
    ),
    "wrong_source_allowed": (
        "A rule can be present, active, and still wrong",
        "The firewall isn't malfunctioning - it's doing exactly what its rule says, and that rule "
        "simply doesn't cover the source that actually needs access.",
    ),
    "routing_not_firewall": (
        "Not every connectivity failure is a firewall problem",
        "The firewall rules are entirely correct here - the packet never even reaches the firewall "
        "with a valid path. Jumping straight to 'must be the firewall' would have wasted time chasing the wrong cause.",
    ),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "firewall_blocks_port", "category": "firewall_blocks_port",
        "incident": "HTTPS works. SSH does not.",
        "rules": [{"id": 1, "action": "ALLOW", "protocol": "TCP", "dest_port": "443"}],
        "route_ok": True,
        "test_packet": {"source_ip": "192.168.10.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "22"},
    },
    {
        "id": "rule_order_deny_first", "category": "rule_order_deny_first",
        "incident": "A rule that should allow this traffic exists - but the connection still fails.",
        "rules": [
            {"id": 1, "action": "DENY", "source": "192.168.10.0/24"},
            {"id": 2, "action": "ALLOW", "protocol": "TCP", "dest_port": "443"},
        ],
        "route_ok": True,
        "test_packet": {"source_ip": "192.168.10.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"},
    },
    {
        "id": "port_forward_but_firewall_blocks", "category": "port_forward_but_firewall_blocks",
        "incident": "External users cannot reach a server. Internal users can. NAT/port forwarding is configured.",
        "rules": [{"id": 1, "action": "DENY", "protocol": "TCP", "dest_port": "8080"}],
        "route_ok": True,
        "test_packet": {"source_ip": "198.51.100.7", "destination_ip": "192.168.1.50", "protocol": "TCP", "destination_port": "8080"},
        "port_forward_configured": True,
    },
    {
        "id": "wrong_source_allowed", "category": "wrong_source_allowed",
        "incident": "The Faculty subnet can reach the server. The Student subnet, which actually needs access, cannot.",
        "rules": [{"id": 1, "action": "ALLOW", "source": "192.168.30.0/24", "protocol": "TCP", "dest_port": "443"}],
        "route_ok": True,
        "test_packet": {"source_ip": "192.168.10.20", "destination_ip": "10.20.30.50", "protocol": "TCP", "destination_port": "443"},
    },
    {
        "id": "routing_not_firewall", "category": "routing_not_firewall",
        "incident": "A department cannot reach another department at all - not even a ping.",
        "rules": [{"id": 1, "action": "ALLOW"}],
        "route_ok": False,
        "test_packet": {"source_ip": "192.168.40.20", "destination_ip": "192.168.50.50", "protocol": "TCP", "destination_port": "443"},
    },
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("firewall_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("firewall_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "guided_incident_1")
    if section == "guided_incident_1":
        _render_guided_incident_1(instance_id)
    elif section == "guided_incident_2":
        _render_guided_incident_2(instance_id)
    elif section == "guided_incident_3":
        _render_guided_incident_3(instance_id)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown firewall_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("firewall_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("firewall_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("firewall_ts_viewed", {})[instance_id] = True


# --- Guided Incident 1: straightforward port block ------------------------


def _render_guided_incident_1(instance_id: str) -> None:
    st.markdown("#### 🔎 Guided Incident 1: HTTPS Works, SSH Doesn't")
    guidance_panel.render_task_intro(
        "Walk through a systematic troubleshooting process for this exact incident.",
        why="Following a consistent order - host, route, service, then firewall - prevents jumping to conclusions.",
        look_for="Where in this process the actual cause becomes visible.",
    )
    _mark_viewed(instance_id)

    scenario = _SCENARIOS_BY_ID["firewall_blocks_port"]
    with st.expander("1️⃣ Is the host configured correctly?"):
        st.success("Yes - IP configuration is valid.")
    with st.expander("2️⃣ Is routing working?"):
        st.success("Yes - a valid route exists to the destination.")
    with st.expander("3️⃣ Which firewall rules are on the path?"):
        for r in scenario["rules"]:
            st.code(f"{r['id']}. {format_rule(r)}", language=None)
    with st.expander("4️⃣ Does any rule match the SSH packet?"):
        decision = evaluate_first_match(scenario["rules"], scenario["test_packet"])
        st.markdown(f"Packet: destination port `{scenario['test_packet']['destination_port']}`")
        if decision is None:
            st.error("No rule matches - implicit deny.")

    st.success(f"**Diagnosis:** {CATEGORY_LABELS['firewall_blocks_port']}")
    guidance_panel.render_explanation(
        "Host and routing were both fine - ruling those out first meant the remaining, narrower "
        "question was purely about firewall rules. Only one rule exists, and it simply doesn't cover "
        "SSH at all."
    )
    guidance_panel.render_next_step("The next incident looks similar on the surface, but has a different actual cause.")


# --- Guided Incident 2: port forwarding + firewall ------------------------


def _render_guided_incident_2(instance_id: str) -> None:
    st.markdown("#### 🔎 Guided Incident 2: External Users Can't Reach a Server")
    guidance_panel.render_task_intro(
        "Walk through this incident - NAT and port forwarding are already confirmed configured.",
        why="This directly extends a lesson from the NAT Investigation: a correct mapping doesn't guarantee permitted traffic.",
        look_for="Whether the actual blocker is NAT-side or firewall-side.",
    )
    _mark_viewed(instance_id)

    scenario = _SCENARIOS_BY_ID["port_forward_but_firewall_blocks"]
    with st.expander("1️⃣ Is NAT/port forwarding configured?"):
        st.success("Yes - public 8080 maps to 192.168.1.50:80.")
    with st.expander("2️⃣ Which firewall rules apply to this inbound traffic?"):
        for r in scenario["rules"]:
            st.code(f"{r['id']}. {format_rule(r)}", language=None)
    with st.expander("3️⃣ Test the actual packet"):
        decision = evaluate_first_match(scenario["rules"], scenario["test_packet"])
        st.error(f"Matched rule {decision['id']} → {decision['action']}")

    st.success(f"**Diagnosis:** {CATEGORY_LABELS['port_forward_but_firewall_blocks']}")
    guidance_panel.render_explanation(
        "NAT is completely correct here and was never the problem - the firewall has an explicit DENY "
        "for exactly this port. NAT existing doesn't mean traffic is allowed; these are independent "
        "checks, and both have to pass."
    )
    guidance_panel.render_next_step("One more guided example - this time, the firewall might not even be the actual cause.")


# --- Guided Incident 3: routing, not firewall ------------------------------


def _render_guided_incident_3(instance_id: str) -> None:
    st.markdown("#### 🔎 Guided Incident 3: Don't Assume It's the Firewall")
    guidance_panel.render_task_intro(
        "Walk through an incident where the instinctive answer ('must be the firewall') is actually wrong.",
        why="Real troubleshooting requires ruling things out in order, not jumping to the most recently-learned concept.",
        look_for="Where this investigation actually breaks down, compared to the previous two guided incidents.",
    )
    _mark_viewed(instance_id)

    scenario = _SCENARIOS_BY_ID["routing_not_firewall"]
    with st.expander("1️⃣ Is the host configured correctly?"):
        st.success("Yes.")
    with st.expander("2️⃣ Is routing working?"):
        st.error("No - no valid route exists between these two department subnets at all.")
    with st.expander("3️⃣ Would the firewall even be reached?"):
        st.warning("No - without a valid route, the packet never gets far enough to reach firewall evaluation in the first place.")

    st.success(f"**Diagnosis:** {CATEGORY_LABELS['routing_not_firewall']}")
    guidance_panel.render_explanation(
        "The firewall's rules are completely correct and irrelevant here - the actual failure is "
        "earlier in the process, in routing. Checking systematically, in order, caught this; assuming "
        "\"it's probably the firewall\" (a very natural assumption right after finishing a firewall "
        "investigation) would have wasted real troubleshooting time."
    )
    guidance_panel.render_next_step("Now do this yourself, independently, on a new randomized scenario with no guidance.")


# --- Final Independent Challenge -------------------------------------

TOOLS: tuple[tuple[str, str], ...] = (
    ("routing", "🧭 Routing Status"),
    ("nat", "🔀 NAT / Port Forwarding"),
    ("rules", "🛡️ Firewall Rules"),
    ("test", "📦 Test the Packet"),
)


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ Diagnose the Blocked Connection")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info(f"**INCIDENT**\n\n{scenario['incident']}")
    st.caption("Investigate using any of the tools below, in any order, before submitting a diagnosis.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"firewall_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "routing":
                st.success("Route exists to destination.") if scenario["route_ok"] else st.error("No valid route exists to the destination.")
            elif tool_id == "nat":
                if scenario.get("port_forward_configured"):
                    st.success("Port-forwarding rule confirmed: public 8080 → 192.168.1.50:80.")
                else:
                    st.caption("No NAT/port-forwarding configuration is relevant to this incident.")
            elif tool_id == "rules":
                for r in scenario["rules"]:
                    st.code(f"{r['id']}. {format_rule(r)}", language=None)
            elif tool_id == "test":
                if not scenario["route_ok"]:
                    st.error("Packet never reaches firewall evaluation - no valid route.")
                else:
                    decision = evaluate_first_match(scenario["rules"], scenario["test_packet"])
                    p = scenario["test_packet"]
                    st.markdown(f"Packet: `{p['source_ip']}` → `{p['destination_ip']}:{p['destination_port']}` ({p['protocol']})")
                    if decision:
                        st.success(f"Matched rule {decision['id']} → {decision['action']}") if decision["action"] == "ALLOW" else st.error(f"Matched rule {decision['id']} → {decision['action']}")
                    else:
                        st.error("No rule matched → DENY (implicit)")
        st.caption(f"Tools used so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"firewall_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["firewall_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"firewall_ts_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diag")
    fix = st.text_area("Proposed fix", key=f"{key}_fix", height=80)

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

    st.markdown("**Rule evaluation**")
    if scenario["route_ok"]:
        decision = evaluate_first_match(scenario["rules"], scenario["test_packet"])
        if decision:
            st.markdown(f"Packet matched rule **{decision['id']}** (`{format_rule(decision)}`) → **{decision['action']}**")
        else:
            st.markdown("No rule matched the packet → implicit **DENY**")
    else:
        st.markdown("No valid route exists - the packet never reaches firewall rule evaluation at all.")

    st.markdown("**Mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("With the fix applied, the same packet would be replayed against the corrected configuration and should now reach the expected ALLOW/DENY outcome.")