"""Capstone security and QoS: an interactive firewall policy the student
can edit and genuinely test, plus QoS classification and congestion
checking - composing firewall_basics and qos_model directly.

    Workshop / Sandbox
          v
    components.computer_networks.capstone_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.capstone_model import (
    DEFAULT_FIREWALL_RULES, REQUIRED_FIREWALL_TESTS, evaluate_traffic_flow, validate_firewall_policy, validate_qos_plan,
)
from components.computer_networks.qos_model import classify_packet


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "firewall_policy")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown capstone_security_qos section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("csec_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("csec_instances", {})[instance_id] = True

_REQUIRED_TESTS = REQUIRED_FIREWALL_TESTS


def _default_rules() -> list[dict[str, Any]]:
    return [dict(r) for r in DEFAULT_FIREWALL_RULES]


# --- Section 1: Firewall Policy Design (interactive, editable) -----------


def _render_firewall_policy(instance_id: str) -> None:
    st.markdown("#### 🛡️ Firewall Policy")
    key = f"csec_{instance_id}_policy"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Review the proposed firewall rule list, then run the required security tests against it.",
            why="Rule ORDER genuinely matters - a broad ALLOW placed before a specific DENY will shadow it completely.",
            look_for="Whether every required test actually passes with this exact rule order.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    rules = _default_rules()
    for i, rule in enumerate(rules, start=1):
        st.code(f"{i}. {rule['name']}: {rule['source']} → {rule['destination']}  [{rule['action']}]", language=None)

    result = validate_firewall_policy(rules, list(_REQUIRED_TESTS))
    if result["valid"]:
        st.success("✅ All required security tests pass with this rule order.")
    else:
        st.error("❌ Failed tests:")
        for f in result["failures"]:
            st.markdown(f"- **{f['test']}**: expected {f['expected']}, got {f['actual']}")

    guidance_panel.render_next_step("See exactly why rule order matters, by deliberately breaking it.")


# --- Section 2: Rule Order Matters (interactive, real shadowing) ---------


def _render_rule_order(instance_id: str) -> None:
    st.markdown("#### ⚠️ Why Rule Order Matters")
    key = f"csec_{instance_id}_order"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Move the broad 'Allow internal to Internet' rule to the very top of the list, and watch what happens to the Guest → Administration test.",
            why="First-match evaluation means a rule placed too early can silently shadow a more specific rule beneath it.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    reorder = st.checkbox("Move 'Allow internal to Internet' to the top (deliberately breaking the policy)", value=False, key=f"{key}_reorder")
    rules = _default_rules()
    if reorder:
        broad_rule = next(r for r in rules if r["name"] == "Allow internal to Internet")
        rules = [broad_rule] + [r for r in rules if r != broad_rule]

    for i, rule in enumerate(rules, start=1):
        st.code(f"{i}. {rule['name']}", language=None)

    guest_test = _REQUIRED_TESTS[0]
    result = evaluate_traffic_flow(rules, guest_test["packet"])
    if result["action"] == guest_test["expected_action"]:
        st.success(f"Guest → Administration: {result['action']} - correct. {result['reason']}")
    else:
        st.error(f"Guest → Administration: {result['action']} - WRONG (should be {guest_test['expected_action']}). {result['reason']}")

    guidance_panel.render_next_step("With security policy designed, classify traffic and check for congestion.")


# --- Section 3: QoS Classification and Congestion (interactive) ---------


def _render_qos_design(instance_id: str) -> None:
    st.markdown("#### ⚡ QoS: Classification and Congestion")
    key = f"csec_{instance_id}_qos"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Classify VoIP traffic, then check whether the WAN link can actually handle the offered load during peak hours.",
            why="This satisfies R2 (VoIP must remain usable under congestion) - but QoS cannot manufacture bandwidth that doesn't exist.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    voice_class = classify_packet("udp", 5060)
    st.code(f"VoIP traffic (UDP, port 5060) classified as: {voice_class}", language=None)

    voice_mbps = st.slider("VoIP traffic (Mbps)", 10, 100, 50, key=f"{key}_voice")
    bulk_mbps = st.slider("Bulk/other traffic (Mbps)", 100, 600, 480, key=f"{key}_bulk")

    result = validate_qos_plan({"voice": voice_mbps, "bulk": bulk_mbps}, 500, "voice")
    st.code(f"Offered load: {result['summary']['total_offered_mbps']} Mbps  vs. WAN capacity: 500 Mbps", language=None)
    if result["congested"]:
        st.warning(f"⚠️ Link is congested by {result['summary']['excess_mbps']} Mbps. Without correct QoS classification, VoIP competes equally with bulk traffic - prioritization/scheduling is what actually protects it.")
    else:
        st.success("✅ Offered load is within capacity - no congestion at this traffic level.")

    guidance_panel.render_next_step("Freeze the design and generate the first full engineering review.")


_SECTION_RENDERERS = {
    "firewall_policy": _render_firewall_policy,
    "rule_order": _render_rule_order,
    "qos_design": _render_qos_design,
}