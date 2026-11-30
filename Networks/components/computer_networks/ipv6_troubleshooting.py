"""IPv6 troubleshooting: the systematic workflow, guided incidents, and the final independent challenge.

Mirrors the architecture of this platform's other diagnostic challenges,
built on components.computer_networks.ipv6_model's real diagnose_dual_stack/classify_ipv6_address
functions.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.ipv6_model import classify_ipv6_address, diagnose_dual_stack

_WORKFLOW_STEPS = [
    "Does the device have a link-local address at all?", "Did the device receive a Router Advertisement?",
    "Did SLAAC produce a global address?", "Is there a route to the destination?",
    "Does the destination even have an IPv6 address?", "Is DNS returning an AAAA record?",
    "Is IPv6-specific firewall/ACL policy blocking this traffic?", "Is IPv4 masking an underlying IPv6 problem, or vice versa?",
]

CATEGORIES: tuple[str, ...] = ("no_slaac", "no_ipv6_route", "destination_ipv4_only", "ipv4_masked")

CATEGORY_LABELS: dict[str, str] = {
    "no_slaac": "The client never received SLAAC configuration (no usable global address)",
    "no_ipv6_route": "The client has a valid IPv6 address, but no route to the destination",
    "destination_ipv4_only": "The destination has no IPv6 address at all",
    "ipv4_masked": "IPv6 is fine - the real problem is on the IPv4 side",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "no_slaac": ("SLAAC / Router Advertisement", "Without a Router Advertisement, a device never learns a prefix to combine with its interface ID - it's left with only its automatic link-local address, which isn't enough for real connectivity beyond the local link."),
    "no_ipv6_route": ("Routing is independent of addressing", "Having a valid, well-formed IPv6 address says nothing about whether a route to a specific destination actually exists - exactly the same routing/addressing distinction from the IPv4 Routing story."),
    "destination_ipv4_only": ("Dual stack is per-destination, not just per-client", "The client's own IPv6 configuration can be perfect - it doesn't matter if the destination itself was never given an IPv6 address in the first place."),
    "ipv4_masked": ("Dual-stack failures can hide each other", "A working IPv6 path can make an underlying IPv4 problem look invisible during casual testing, and vice versa - worth checking both explicitly, not just whichever one happens to succeed first."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "no_slaac", "category": "no_slaac", "client_address": "fe80::1a2b:3c4d:5e6f:7890",
     "ipv4_works": True, "ipv6_slaac_received": False, "ipv6_route_exists": True, "destination_has_ipv6": True},
    {"id": "no_ipv6_route", "category": "no_ipv6_route", "client_address": "2001:db8:acad:1::1a2b",
     "ipv4_works": True, "ipv6_slaac_received": True, "ipv6_route_exists": False, "destination_has_ipv6": True},
    {"id": "destination_ipv4_only", "category": "destination_ipv4_only", "client_address": "2001:db8:acad:1::1a2b",
     "ipv4_works": True, "ipv6_slaac_received": True, "ipv6_route_exists": True, "destination_has_ipv6": False},
    {"id": "ipv4_masked", "category": "ipv4_masked", "client_address": "2001:db8:acad:1::1a2b",
     "ipv4_works": False, "ipv6_slaac_received": True, "ipv6_route_exists": True, "destination_has_ipv6": True},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("client_address", "🔍 Client IPv6 Address"), ("route", "🧭 IPv6 Route Status"),
    ("destination", "🎯 Destination Address Info"), ("ipv4_status", "📶 IPv4 Status"),
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "workflow")
    if section == "workflow":
        _render_workflow(instance_id)
    elif section.startswith("guided_incident_"):
        _render_guided_incident(instance_id, section)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown ipv6_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ipv6_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("ipv6_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("ipv6_ts_viewed", {})[instance_id] = True


# --- Section: Workflow -----------------------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 IPv6 Troubleshooting Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic diagnostic order.",
        why="IPv6 connectivity problems can look similar on the surface but have genuinely different causes.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_next_step("Apply this workflow to several guided incidents, each with a genuinely different cause.")


# --- Guided Incidents ------------------------------------------------

_GUIDED_INCIDENTS = {
    "guided_incident_no_slaac": "no_slaac", "guided_incident_no_route": "no_ipv6_route", "guided_incident_dest_ipv4_only": "destination_ipv4_only",
}


def _render_guided_incident(instance_id: str, section: str) -> None:
    category = _GUIDED_INCIDENTS[section]
    scenario = _SCENARIOS_BY_ID[category]
    st.markdown(f"#### 🔎 Guided Incident: {CATEGORY_LABELS[category]}")
    guidance_panel.render_task_intro(
        "Walk through the evidence for this specific incident.",
        why="Seeing exactly how each cause surfaces prepares you for the final challenge, where nothing will be labeled.",
    )
    _mark_viewed(instance_id)

    with st.expander("🔧 Check client IPv6 address"):
        st.code(f"{scenario['client_address']}  ({classify_ipv6_address(scenario['client_address'])})", language=None)
    with st.expander("📦 Run the full diagnosis"):
        result = diagnose_dual_stack(scenario["ipv4_works"], scenario["ipv6_slaac_received"], scenario["ipv6_route_exists"], scenario["destination_has_ipv6"])
        st.error(result["reason"]) if result["cause"] else st.success(result["reason"])

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided incident, or move on to the independent challenge once you've seen enough.")


# --- Final Independent Challenge -------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ipv6_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("ipv6_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🕵️ Diagnose the Dual-Stack Fault")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info("**INCIDENT**\n\nA device can't reach a specific server. Investigate the client's IPv6 address, route status, the destination's own address info, and IPv4 status - in whatever order you choose - before diagnosing the root cause.")
    st.caption("It might not even be an IPv6 problem at all.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"ipv6_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "client_address":
                st.code(f"{scenario['client_address']}  ({classify_ipv6_address(scenario['client_address'])})", language=None)
            elif tool_id == "route":
                st.markdown("IPv6 route to destination: " + ("✅ present" if scenario["ipv6_route_exists"] else "❌ missing"))
            elif tool_id == "destination":
                st.markdown("Destination has IPv6 (AAAA record): " + ("✅ yes" if scenario["destination_has_ipv6"] else "❌ no - IPv4 only"))
            elif tool_id == "ipv4_status":
                st.markdown("IPv4 connectivity: " + ("✅ working" if scenario["ipv4_works"] else "❌ broken"))
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"ipv6_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["ipv6_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"ipv6_ts_{instance_id}_{state['attempt']}"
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

    st.markdown("**Mechanism**")
    topic, summary = CONCEPT_REVIEW[scenario["category"]]
    st.info(f"**{topic}.** {summary}")

    if state.get("fix", "").strip():
        st.markdown("**Your proposed fix**")
        st.caption(state["fix"])

    st.markdown("**Verification**")
    st.success("With the fix applied, re-checking the client address, route, destination, and IPv4 status should all show healthy, consistent results.")


_SECTION_RENDERERS = {"workflow": _render_workflow, "final_challenge": _render_final_challenge}