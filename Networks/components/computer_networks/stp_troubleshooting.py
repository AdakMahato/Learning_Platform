"""STP troubleshooting: the systematic workflow, guided cases, and the final independent challenge.

Mirrors the architecture of this platform's other diagnostic challenges:
a scenario bank with genuinely distinct root causes, free investigation
order, and detailed evidence-based feedback - built on
components.computer_networks.stp_model's real comparison/loop-detection functions.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.stp_model import has_loop, select_best_path, select_root_bridge, total_path_cost

_WORKFLOW_STEPS = [
    "Is the physical topology healthy?", "Are redundant Layer-2 paths present?",
    "Are the expected VLANs present?", "Are trunks carrying the VLAN?",
    "Who is the root?", "What are the root ports?", "Which ports are designated?",
    "Which ports are alternate/non-forwarding?", "What are the path costs?",
    "Is the topology stable?", "Is there evidence of MAC flapping?", "Did a topology change occur?",
]

CATEGORIES: tuple[str, ...] = ("unexpected_root", "wrong_path_preferred", "loop_configured", "backup_not_recovering")

CATEGORY_LABELS: dict[str, str] = {
    "unexpected_root": "An unintended switch became the root bridge",
    "wrong_path_preferred": "A higher-cost path is being preferred over a lower-cost one",
    "loop_configured": "Both redundant links are forwarding simultaneously - a real loop",
    "backup_not_recovering": "The primary link failed, but the backup path never became forwarding",
}

CONCEPT_REVIEW: dict[str, tuple[str, str]] = {
    "unexpected_root": ("Bridge ID comparison", "Root selection is a real comparison - lower priority wins, MAC breaks ties. A switch became root not by accident, but because its bridge ID genuinely won that comparison."),
    "wrong_path_preferred": ("Path cost comparison", "STP prefers the lowest total path cost, not the fewest hops or any other assumption - checking the actual arithmetic reveals exactly why one path lost to another."),
    "loop_configured": ("Loop-free forwarding", "This is the exact failure mode this entire story opened with - both redundant links actively forwarding at once, guaranteeing the same duplicate-frame and MAC-flapping symptoms."),
    "backup_not_recovering": ("Convergence failure", "Redundancy only has value if the backup path can actually take over - if it stays non-forwarding after the primary fails, the network has lost the benefit redundancy was supposed to provide."),
}

SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "unexpected_root", "category": "unexpected_root",
     "switches": [{"name": "A", "priority": 32768, "mac": "AA:AA:AA"}, {"name": "B", "priority": 24576, "mac": "BB:BB:BB"}],
     "expected_root": "A", "nodes": ["A", "B"], "all_edges": [{"a": "A", "b": "B", "cost": 4}],
     "configured_forwarding": [("A", "B")]},
    {"id": "wrong_path_preferred", "category": "wrong_path_preferred",
     "paths": [{"name": "Path via B", "costs": [4, 4]}, {"name": "Path via D", "costs": [2, 10]}],
     "configured_active": "Path via D", "switches": None,
     "nodes": ["C", "B", "D", "A"], "all_edges": [], "configured_forwarding": []},
    {"id": "loop_configured", "category": "loop_configured",
     "switches": None, "nodes": ["A", "B"], "all_edges": [{"a": "A", "b": "B", "cost": 4}, {"a": "A", "b": "B", "cost": 10}],
     "configured_forwarding": [("A", "B"), ("A", "B")]},
    {"id": "backup_not_recovering", "category": "backup_not_recovering",
     "switches": None, "nodes": ["A", "B"], "all_edges": [{"a": "A", "b": "B", "cost": 4}, {"a": "A", "b": "B", "cost": 10}],
     "configured_forwarding": [], "primary_failed": True},
)

_SCENARIOS_BY_ID = {s["id"]: s for s in SCENARIOS}

TOOLS: tuple[tuple[str, str], ...] = (
    ("bridge_ids", "👑 Bridge IDs"), ("path_costs", "🧮 Path Costs"),
    ("forwarding_state", "🚦 Forwarding State"), ("link_status", "🔌 Link Status"),
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "workflow")
    if section == "workflow":
        _render_workflow(instance_id)
    elif section.startswith("guided_case_"):
        _render_guided_case(instance_id, section)
    elif section == "final_challenge":
        _render_final_challenge(instance_id)
    else:
        st.error(f"Unknown stp_troubleshooting section: '{section}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("stp_ts_instances", {}).get(instance_id)
    if state is not None and "submitted" in state:
        return bool(state["submitted"])
    return instance_id in st.session_state.get("stp_ts_viewed", {})


def _mark_viewed(instance_id: str) -> None:
    st.session_state.setdefault("stp_ts_viewed", {})[instance_id] = True


# --- Section: Diagnostic Workflow -----------------------------------


def _render_workflow(instance_id: str) -> None:
    st.markdown("#### 🧭 STP Diagnostic Workflow")
    guidance_panel.render_task_intro(
        "Read through this systematic diagnostic order.",
        why="STP problems can look similar on the surface but have genuinely different causes - a consistent order prevents jumping to conclusions.",
    )
    _mark_viewed(instance_id)

    for i, step in enumerate(_WORKFLOW_STEPS, start=1):
        st.markdown(f"**{i}.** {step}")

    guidance_panel.render_next_step("Apply this to three guided cases, each with a genuinely different cause.")


# --- Guided Cases --------------------------------------------------------

_GUIDED_CASES = {
    "guided_case_wrong_root": "unexpected_root", "guided_case_cost": "wrong_path_preferred", "guided_case_failed_backup": "backup_not_recovering",
}


def _render_guided_case(instance_id: str, section: str) -> None:
    category = _GUIDED_CASES[section]
    scenario = _SCENARIOS_BY_ID[category]
    st.markdown(f"#### 🔎 Guided Case: {CATEGORY_LABELS[category]}")
    guidance_panel.render_task_intro(
        "Walk through the diagnosis for this specific case.",
        why="Seeing exactly how each cause surfaces as evidence prepares you for the final challenge, where nothing will be labeled.",
    )
    _mark_viewed(instance_id)

    if category == "unexpected_root":
        st.table({"Switch": [s["name"] for s in scenario["switches"]], "Priority": [s["priority"] for s in scenario["switches"]]})
        root = select_root_bridge(scenario["switches"])
        st.error(f"Switch {root['name']} is root, not Switch {scenario['expected_root']} as expected.")
        st.code(f"Compare priorities: {scenario['switches'][0]['priority']} vs {scenario['switches'][1]['priority']} -> lower wins -> {root['name']}", language=None)
    elif category == "wrong_path_preferred":
        for p in scenario["paths"]:
            st.code(f"{p['name']}: {' + '.join(str(c) for c in p['costs'])} = {total_path_cost(p['costs'])}", language=None)
        best = select_best_path(scenario["paths"])
        if best["name"] != scenario["configured_active"]:
            st.error(f"Currently active: {scenario['configured_active']} - but {best['name']} has the lower total cost ({best['total']}).")
    elif category == "backup_not_recovering":
        st.error("Primary link: DOWN. Backup link: still NON-FORWARDING (expected to have taken over).")

    st.success(f"**Diagnosis:** {CATEGORY_LABELS[category]}")
    topic, summary = CONCEPT_REVIEW[category]
    guidance_panel.render_explanation(f"**{topic}.** {summary}")
    guidance_panel.render_next_step("Continue to the next guided case, or move on to the final challenge once you've seen enough.")


# --- Final Independent Challenge -------------------------------------


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("stp_ts_instances", {})
    state = all_instances.get(instance_id)
    if state is None:
        state = _new_state(instance_id)
        all_instances[instance_id] = state
    return state


def _new_state(instance_id: str) -> dict[str, Any]:
    counters = st.session_state.setdefault("stp_ts_attempt_counters", {})
    counters[instance_id] = counters.get(instance_id, 0) + 1
    scenario = random.choice(SCENARIOS)
    return {"scenario_id": scenario["id"], "inspected": set(), "submitted": False, "attempt": counters[instance_id]}


def _render_final_challenge(instance_id: str) -> None:
    st.markdown("#### 🏫 The Redundant Campus Network")
    state = _get_state(instance_id)
    scenario = _SCENARIOS_BY_ID[state["scenario_id"]]

    st.info(
        "**INCIDENT**\n\nThe campus network has redundant links, multiple VLANs, and trunk links. "
        "Users report unstable connectivity. Investigate bridge IDs, path costs, forwarding state, "
        "and link status - in any order - before diagnosing the root cause."
    )
    st.caption("Nothing is pre-labeled - this could be a root-selection, cost, loop, or convergence problem.")

    tool_labels = ["— Select a tool —"] + [label for _, label in TOOLS]
    chosen = st.selectbox("Investigate", tool_labels, key=f"stp_ts_{instance_id}_{state['attempt']}_tool")
    if chosen != tool_labels[0]:
        tool_id = next(tid for tid, label in TOOLS if label == chosen)
        state["inspected"].add(tool_id)
        with st.container(border=True):
            if tool_id == "bridge_ids":
                if scenario.get("switches"):
                    st.table({"Switch": [s["name"] for s in scenario["switches"]], "Priority": [s["priority"] for s in scenario["switches"]]})
                else:
                    st.caption("No bridge-ID anomaly is relevant to this incident.")
            elif tool_id == "path_costs":
                if scenario.get("paths"):
                    for p in scenario["paths"]:
                        st.code(f"{p['name']}: {' + '.join(str(c) for c in p['costs'])} = {total_path_cost(p['costs'])}", language=None)
                else:
                    st.caption("No path-cost anomaly is relevant to this incident.")
            elif tool_id == "forwarding_state":
                loop = has_loop(scenario["nodes"], scenario["configured_forwarding"]) if scenario["configured_forwarding"] else False
                st.markdown(f"Currently forwarding: {scenario['configured_forwarding'] or '(none)'}")
                st.error("Loop detected in forwarding set!") if loop else st.success("No loop in current forwarding set.")
            elif tool_id == "link_status":
                st.markdown("Primary link: " + ("DOWN" if scenario.get("primary_failed") else "UP"))
        st.caption(f"Tools checked so far: {', '.join(t for t, _ in TOOLS if t in state['inspected'])}")

    st.divider()
    if state["submitted"]:
        _render_result(instance_id, state, scenario)
        if st.button("🔄 New Scenario", key=f"stp_ts_{instance_id}_{state['attempt']}_new"):
            st.session_state["stp_ts_instances"][instance_id] = _new_state(instance_id)
            st.rerun()
        return

    if not state["inspected"]:
        st.caption("Investigate with at least one tool before submitting a diagnosis.")
        return

    key = f"stp_ts_{instance_id}_{state['attempt']}"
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
    st.success("Normal operation → link failure → backup path forwarding → recovered communication, with no loop at any point.")


_SECTION_RENDERERS = {"workflow": _render_workflow, "final_challenge": _render_final_challenge}