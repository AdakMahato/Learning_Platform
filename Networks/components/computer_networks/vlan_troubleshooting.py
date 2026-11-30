"""VLAN troubleshooting: the systematic workflow, guided failures, and the final independent challenge.

Mirrors the architecture of this platform's other diagnostic challenges:
a scenario bank with genuinely distinct root causes, free investigation
order, and detailed evidence-based feedback - built entirely on
components.computer_networks.vlan_model.diagnose_link, the same full-stack (L2 -> L3 ->
policy) diagnostic pass used throughout this Lab.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.vlan_model import diagnose_link, frame_crosses_link

_WORKFLOW_STEPS = [
    "Is the physical link working?", "Is the switch port in the correct mode?",
    "Is the port assigned to the correct VLAN?", "Does the VLAN exist?",
    "Is the VLAN allowed on the trunk?", "Is the trunk operating correctly?",
    "Does the host have the correct subnet?", "Does DHCP work?",
    "Is the default gateway correct?", "Is inter-VLAN routing configured?",
    "Is an ACL/firewall blocking traffic?",
]

CATEGORIES: tuple[str, ...] = (
    "wrong_access_vlan", "vlan_not_on_trunk", "access_trunk_mismatch", "wrong_gateway", "policy_blocks",
)

CATEGORY_LABELS: dict[str, str] = {
    "wrong_access_vlan": "A host's access port is assigned to the wrong VLAN",
    "vlan_not_on_trunk": "The required VLAN isn't in the trunk's allowed-VLAN list",
    "access_trunk_mismatch": "One end of the link is access mode, the other is trunk mode",
    "wrong_gateway": "The host is configured with the wrong default gateway",
    "policy_blocks": "VLAN and routing are both correct, but a firewall/ACL rule blocks the traffic",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "wrong_access_vlan": ("VLAN membership", "A port's VLAN assignment directly determines which logical network a connected device belongs to - this device simply isn't where it's expected to be."),
    "vlan_not_on_trunk": ("Trunk allowed-VLAN policy", "A trunk's allowed-VLAN list is an independent gate - the VLAN existing elsewhere on the network doesn't guarantee it can cross this specific link."),
    "access_trunk_mismatch": ("Port mode compatibility", "Both ends of a link need compatible expectations - one side expecting tagged multi-VLAN frames while the other expects untagged single-VLAN frames is a fundamental mismatch."),
    "wrong_gateway": ("Default gateway correctness", "Layer-2 connectivity within the VLAN was never the problem - the host simply can't reach anything beyond its own subnet without the correct gateway."),
    "policy_blocks": ("VLAN/routing vs. security policy", "This is exactly the Firewall Investigation's lesson again: correct segmentation and correct routing don't guarantee permitted traffic - policy is a separate, independent decision."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "wrong_access_vlan", "category": "wrong_access_vlan",
     "port_a": {"mode": "access", "vlan": 10}, "port_b": {"mode": "access", "vlan": 20}, "vlan_id": 10,
     "gateway_configured": None, "expected_gateway": None, "firewall_allows": True},
    {"id": "vlan_not_on_trunk", "category": "vlan_not_on_trunk",
     "port_a": {"mode": "trunk", "allowed_vlans": [10, 20]}, "port_b": {"mode": "trunk", "allowed_vlans": [10, 20]}, "vlan_id": 30,
     "gateway_configured": None, "expected_gateway": None, "firewall_allows": True},
    {"id": "access_trunk_mismatch", "category": "access_trunk_mismatch",
     "port_a": {"mode": "trunk", "allowed_vlans": [10]}, "port_b": {"mode": "access", "vlan": 10}, "vlan_id": 10,
     "gateway_configured": None, "expected_gateway": None, "firewall_allows": True},
    {"id": "wrong_gateway", "category": "wrong_gateway",
     "port_a": {"mode": "access", "vlan": 20}, "port_b": {"mode": "access", "vlan": 20}, "vlan_id": 20,
     "gateway_configured": "192.168.10.1", "expected_gateway": "192.168.20.1", "firewall_allows": True},
    {"id": "policy_blocks", "category": "policy_blocks",
     "port_a": {"mode": "access", "vlan": 10}, "port_b": {"mode": "access", "vlan": 10}, "vlan_id": 10,
     "gateway_configured": "192.168.10.1", "expected_gateway": "192.168.10.1", "firewall_allows": False},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("ports", "🔌 Port Configuration"), ("gateway", "🚪 Gateway Configuration"),
    ("test", "📦 Test the Link"), ("firewall", "🛡️ Firewall Status"),
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "troubleshooting_workflow")
    if section == "troubleshooting_workflow":
        _render_workflow(instance_id)
    elif section.startswith("guided_failure_"):
        _render_guided_failure(instance_id, section)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown vlan_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("vlan_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("vlan_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("vlan_ts_viewed", {})[instance_id] = True


# --- Section: Troubleshooting Workflow ------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 VLAN Troubleshooting Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic order for diagnosing a VLAN connectivity problem.",
        why="Checking in a consistent order - link, then VLAN, then routing, then policy - prevents jumping to conclusions.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_explanation(
        "Notice the order: physical and Layer-2 questions come first, then addressing/DHCP, then "
        "Layer-3 routing, then security policy last. A problem at an earlier step usually explains "
        "everything after it - no point checking firewall rules if the VLAN assignment itself is wrong."
    )
    guidance_panel.render_next_step("Apply this workflow to several guided examples, each with a genuinely different cause.")


# --- Guided Failures -----------------------------------------------------

_GUIDED_FAILURES: dict[str, str] = {
    "guided_failure_1": "wrong_access_vlan", "guided_failure_2": "vlan_not_on_trunk",
    "guided_failure_3": "access_trunk_mismatch", "guided_failure_4": "wrong_gateway",
}


def _render_guided_failure(instance_id: str, section: str) -> None:
    category = _GUIDED_FAILURES[section]
    scenario = _SCENARIOS_BY_ID[category]
    st.markdown(f"#### 🔎 Guided Failure: {CATEGORY_LABELS[category]}")
    guidance_panel.render_task_intro(
        "Walk through the diagnosis for this specific fault, step by step.",
        why="Seeing exactly how each specific fault type surfaces as evidence prepares you for the independent challenge, where nothing will be labeled.",
    )
    _mark_viewed(instance_id)

    with st.expander("🔧 Check port configuration"):
        st.json({"port_a": scenario["port_a"], "port_b": scenario["port_b"]})
    with st.expander("📦 Test the link"):
        result = diagnose_link(scenario["vlan_id"], scenario["port_a"], scenario["port_b"],
                                scenario["gateway_configured"], scenario["expected_gateway"], scenario["firewall_allows"])
        st.error(result["reason"]) if not result["ok"] else st.success(result["reason"])

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided failure, or move on to the independent challenge once you've seen enough.")


# --- Final Independent Challenge -------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("vlan_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("vlan_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ Diagnose the VLAN Fault")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info(
        "**INCIDENT**\n\nA device on this partially-built campus network can't reach where it should. "
        "Investigate the port configuration, gateway configuration, firewall status, and a live link "
        "test - in any order - before diagnosing the root cause."
    )
    st.caption("Not every symptom necessarily points to the same layer of the problem.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"vlan_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "ports":
                st.json({"port_a": scenario["port_a"], "port_b": scenario["port_b"]})
            elif tool_id == "gateway":
                if scenario["gateway_configured"] is not None:
                    st.markdown(f"Configured gateway: `{scenario['gateway_configured']}`")
                    st.markdown(f"Expected gateway: `{scenario['expected_gateway']}`")
                else:
                    st.caption("No gateway-related configuration is relevant to this incident.")
            elif tool_id == "test":
                ok, reason = frame_crosses_link(scenario["vlan_id"], scenario["port_a"], scenario["port_b"])
                st.success(reason) if ok else st.error(reason)
            elif tool_id == "firewall":
                st.markdown(f"Firewall status: {'ALLOW' if scenario['firewall_allows'] else 'DENY - rule blocks this traffic'}")
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"vlan_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["vlan_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"vlan_ts_{instance_id}_{state['attempt']}"
    labels = [CATEGORY_LABELS[c] for c in CATEGORIES]
    selected_label = st.radio("What's the root cause?", labels, key=f"{key}_diag")
    fix = st.text_area("Proposed fix", key=f"{key}_fix", height=70)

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

    st.markdown("**Full diagnostic pass**")
    result = diagnose_link(scenario["vlan_id"], scenario["port_a"], scenario["port_b"],
                            scenario["gateway_configured"], scenario["expected_gateway"], scenario["firewall_allows"])
    st.markdown(f"Layer where the problem was found: **{result['layer'] or 'none - everything correct'}**")
    st.caption(result["reason"])

    st.markdown("**Mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("With the fix applied, re-testing the same link should now succeed at every layer.")