"""NAT/port-forwarding troubleshooting: guided walkthrough and final challenge.

Mirrors the architecture of this platform's other diagnostic challenges
(components.computer_networks.diagnostic_challenge, components.computer_networks.website_diagnostic_challenge,
components.computer_networks.game_diagnostic_challenge, components.computer_networks.routing_diagnostic_challenge,
components.computer_networks.dhcp_failure_lab, components.computer_networks.cli_challenge): a scenario bank
with genuinely distinct root causes, free investigation order, and
detailed evidence-based feedback - adapted for the "server works locally
but nobody on the Internet can reach it" port-forwarding incident.

    Investigation
          v
    Scenario bank (this module) - each scenario's port-forward rule and
    NAT-table state either matches the real internal server correctly or
    doesn't, reusing components.computer_networks.nat_types.match_port_forward directly
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.nat_types import match_port_forward

CATEGORIES: tuple[str, ...] = (
    "no_rule", "wrong_internal_ip", "wrong_internal_port", "wrong_public_port", "service_not_running",
)

CATEGORY_LABELS: dict[str, str] = {
    "no_rule": "No port-forwarding rule configured at all",
    "wrong_internal_ip": "Port-forwarding rule points to the wrong internal IP",
    "wrong_internal_port": "Port-forwarding rule points to the wrong internal port",
    "wrong_public_port": "The friend is trying the wrong public port",
    "service_not_running": "The rule is correct, but the internal service itself isn't running",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "no_rule": (
        "Inbound connections need an explicit rule",
        "Exactly as covered earlier: nothing internal requested this connection, so no NAT mapping "
        "exists automatically - without a configured port-forwarding rule, inbound traffic to this "
        "port has nowhere to go.",
    ),
    "wrong_internal_ip": (
        "A rule can exist and still be wrong",
        "The rule matching the public port doesn't guarantee it points anywhere useful - if the "
        "internal IP is wrong, traffic gets forwarded, just to the wrong device.",
    ),
    "wrong_internal_port": (
        "Every field in the rule matters",
        "Even with the correct internal device, the wrong internal port means the traffic arrives at "
        "that device but nothing is listening there to receive it.",
    ),
    "wrong_public_port": (
        "The client side of the rule matters too",
        "A perfectly correct rule is useless if the person trying to connect uses a different public "
        "port than the one actually configured.",
    ),
    "service_not_running": (
        "NAT and port forwarding get traffic to a destination - they don't guarantee anything's there",
        "The rule can be entirely correct, successfully deliver the packet to the right internal "
        "ip:port, and still fail if nothing is actually listening on that port.",
    ),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "no_rule", "category": "no_rule",
        "rule": None,
        "service_running": True,
        "friend_public_port": "8080",
    },
    {
        "id": "wrong_internal_ip", "category": "wrong_internal_ip",
        "rule": {"public_port": "8080", "internal_ip": "192.168.1.99", "internal_port": "80"},
        "service_running": True,
        "friend_public_port": "8080",
    },
    {
        "id": "wrong_internal_port", "category": "wrong_internal_port",
        "rule": {"public_port": "8080", "internal_ip": "192.168.1.50", "internal_port": "8000"},
        "service_running": True,
        "friend_public_port": "8080",
    },
    {
        "id": "wrong_public_port", "category": "wrong_public_port",
        "rule": {"public_port": "8080", "internal_ip": "192.168.1.50", "internal_port": "80"},
        "service_running": True,
        "friend_public_port": "9090",
    },
    {
        "id": "service_not_running", "category": "service_not_running",
        "rule": {"public_port": "8080", "internal_ip": "192.168.1.50", "internal_port": "80"},
        "service_running": False,
        "friend_public_port": "8080",
    },
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("nat_troubleshoot_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("nat_troubleshoot_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "guided_investigation")
    if section == "guided_investigation":
        _render_guided_investigation(instance_id)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown nat_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("nat_troubleshoot_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("nat_troubleshoot_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("nat_troubleshoot_viewed", {})[instance_id] = True


# --- Guided walkthrough (fixed example) --------------------------------


def _render_guided_investigation(instance_id: str) -> None:
    st.markdown("#### 🔎 Guided NAT Investigation")
    guidance_panel.render_task_intro(
        "Walk through diagnosing a fixed example: an internal web server that friends outside can't reach.",
        why="This is the same systematic order you'll use independently in a moment - worth seeing it once, guided, first.",
        look_for="How checking things in the right order narrows down the actual cause quickly.",
    )
    _mark_viewed(instance_id)

    scenario = _SCENARIOS_BY_ID["wrong_internal_port"]

    with st.expander("📋 Step 1: Is the service reachable locally?"):
        st.success("Yes - 192.168.1.50:80 responds normally from inside the home network.")
        st.caption("This rules out the service itself being down.")

    with st.expander("↪️ Step 2: Is there a port-forwarding rule?"):
        rule = scenario["rule"]
        st.code(f"Public port: {rule['public_port']}\nInternal host: {rule['internal_ip']}\nInternal port: {rule['internal_port']}", language=None)
        st.caption("A rule exists, and the internal IP looks correct - but check every field, not just some of them.")

    with st.expander("📦 Step 3: Test the actual inbound packet"):
        result = match_port_forward(rule, scenario["friend_public_port"])
        st.markdown(f"Incoming packet's destination port: `{scenario['friend_public_port']}`")
        if result:
            st.markdown(f"Rule forwards to: `{result['internal_ip']}:{result['internal_port']}`")
            st.error(f"But the actual web server is listening on port 80, not {result['internal_port']} - traffic is forwarded to the right device, on the wrong port.")

    st.success(f"**Diagnosis:** {CATEGORY_LABELS['wrong_internal_port']}")
    guidance_panel.render_explanation(
        "Notice the order mattered: confirming the service works *locally* first ruled out \"service "
        "not running,\" and the rule *existing* with a correct-looking IP could have led to a wrong "
        "guess if you stopped checking there. Only testing the actual forwarded port revealed the "
        "real mismatch."
    )
    guidance_panel.render_next_step("Now do this yourself, independently, on a new scenario with no guidance.")


# --- Final independent challenge --------------------------------------

TOOLS: tuple[tuple[str, str], ...] = (
    ("local_test", "🖥️ Test the Service Locally"),
    ("rule", "↪️ Port-Forwarding Rule"),
    ("packet_test", "📦 Test the Inbound Packet"),
)


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ Diagnose the Port-Forwarding Failure")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info(
        "**INCIDENT — \"The Server Works Locally, But Nobody on the Internet Can Reach It\"**\n\n"
        "A home user runs an internal server at `192.168.1.50:8080`... locally it works fine. "
        "Their public address is `203.0.113.10`. A friend on another network tries to reach "
        f"`203.0.113.10:{scenario['friend_public_port']}` and gets nothing."
    )
    st.caption("Investigate using any of the tools below, in any order, before submitting a diagnosis.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"nat_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "local_test":
                if scenario["service_running"]:
                    st.success("192.168.1.50:80 responds normally from inside the home network.")
                else:
                    st.error("No response from 192.168.1.50:80 - nothing appears to be listening.")
            elif tool_id == "rule":
                if scenario["rule"] is None:
                    st.error("No port-forwarding rule is configured at all.")
                else:
                    st.code(f"Public port: {scenario['rule']['public_port']}\nInternal host: {scenario['rule']['internal_ip']}\nInternal port: {scenario['rule']['internal_port']}", language=None)
            elif tool_id == "packet_test":
                st.markdown(f"Friend's request: `203.0.113.10:{scenario['friend_public_port']}`")
                if scenario["rule"] is None:
                    st.error("No rule matches this port - the packet is dropped.")
                else:
                    result = match_port_forward(scenario["rule"], scenario["friend_public_port"])
                    if result:
                        st.success(f"Rule matches - forwarded to `{result['internal_ip']}:{result['internal_port']}`")
                    else:
                        st.error(f"No rule matches port {scenario['friend_public_port']} - the packet is dropped.")
        st.caption(f"Tools used so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"nat_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["nat_troubleshoot_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"nat_ts_{instance_id}_{state['attempt']}"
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

    st.markdown("**Evidence**")
    if scenario["rule"] is None:
        st.markdown("○ No port-forwarding rule exists at all")
    else:
        st.markdown(f"✓ A rule exists: public port {scenario['rule']['public_port']} → {scenario['rule']['internal_ip']}:{scenario['rule']['internal_port']}")
    st.markdown(f"{'✓' if scenario['service_running'] else '○'} The internal service {'is' if scenario['service_running'] else 'is not'} running locally")
    st.markdown(f"{'✓' if scenario['friend_public_port'] == '8080' else '○'} The friend used public port {scenario['friend_public_port']}")

    st.markdown("**Mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("With the fix applied: friend → 203.0.113.10:8080 → port-forwarding rule matches → 192.168.1.50:80 → service responds → reply routes back through NAT to the friend.")