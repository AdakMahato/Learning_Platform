"""Mission 6.7 "Stop the Cascade": multi-error diagnosis and provenance -
root vs consequence, strategy comparison, and preserved valid regions,
using a real cascade fixture.

Modes via config["mode"]:
    "one_error_many_messages" - 6.7.1
    "which_one_is_real"       - 6.7.2
    "root_vs_consequence"     - 6.7.3
    "recovery_provenance"     - 6.7.4
    "compare_strategies"      - 6.7.5
    "count_what_matters"      - 6.7.6
    "avoid_double_reporting"  - 6.7.7
    "preserve_good_regions"   - 6.7.8
    "multi_incident_timeline" - 6.7.9
    "strategy_selection"      - 6.7.10
    "incident_reconstruction" - 6.7.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc6_recovery_model as rm
from components.compiler_construction import cc_arc6_incident_model as im
from components.compiler_construction import cc_arc6_incident_visuals as viz
from components.compiler_construction import cc_arc6_runtime as rt

_NAMESPACE = "cc_arc6_cascade"
_CASCADE_SRC = "int x = 3\nprint(x;\nx = + 4;"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "one_error_many_messages": _render_one_error_many,
        "which_one_is_real": _render_which_real,
        "root_vs_consequence": _render_root_vs_consequence,
        "recovery_provenance": _render_provenance,
        "compare_strategies": _render_compare_strategies,
        "count_what_matters": _render_count_what_matters,
        "avoid_double_reporting": _render_avoid_double,
        "preserve_good_regions": _render_preserve_regions,
        "multi_incident_timeline": _render_multi_timeline,
        "strategy_selection": _render_strategy_selection,
        "incident_reconstruction": _render_reconstruction,
        "strategy_lab_sandbox": _render_strategy_lab_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc6_cascade mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 6.7.1: One Error, Many Messages --------------------------------------------


def _render_one_error_many(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📨 One Error, Many Messages")
    outcome = rt.cached_recovery(instance_id, _CASCADE_SRC, rm.STRATEGY_PANIC)
    st.markdown(f"Real incidents produced: {len(outcome.incidents)}")
    if st.button("I observed multiple real diagnostics from one recovery run", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed multiple real diagnostics arising from one recovery run.")


# --- 6.7.2: Which One Is Real? --------------------------------------------------


def _render_which_real(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Which One Is Real?")
    outcome = rt.cached_recovery(instance_id, _CASCADE_SRC, rm.STRATEGY_PANIC)
    labels = [f"Incident {inc.index}: {inc.failure.failure_kind}" for inc in outcome.incidents]
    picked = st.selectbox("Which incident is the PRIMARY (root) error?", labels, key=f"{instance_id}_pick")
    if st.button("Check", key=f"{instance_id}_check"):
        real_label = labels[0]
        if picked == real_label:
            st.success("Correct - the primary error is always the first real incident.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The real primary incident is: {real_label}")
    if is_complete(instance_id):
        st.caption("✓ Correctly identified the real primary (root) error.")


# --- 6.7.3: Root vs Consequence --------------------------------------------------


def _render_root_vs_consequence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌳 Root vs Consequence")
    outcome = rt.cached_recovery(instance_id, _CASCADE_SRC, rm.STRATEGY_PANIC)
    if len(outcome.incidents) < 2:
        st.info("This run only produced one incident.")
        return
    second = outcome.incidents[1]
    picked = st.radio(f"Incident 1's real provenance classification:", [rm.PROVENANCE_RECOVERY_CONSEQUENCE, rm.PROVENANCE_INDEPENDENT_AFTER_RECOVERY], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked == second.provenance:
            st.success(f"Correct - {second.provenance}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real provenance: {second.provenance}")
    if is_complete(instance_id):
        st.caption("✓ Correctly classified a real secondary incident's provenance.")


# --- 6.7.4: Recovery Provenance --------------------------------------------------


def _render_provenance(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧬 Recovery Provenance")
    outcome = rt.cached_recovery(instance_id, _CASCADE_SRC, rm.STRATEGY_PANIC)
    edges = im.build_genealogy(outcome)
    viz.render_genealogy(edges)
    if st.button("I inspected the real genealogy graph", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real incident genealogy graph.")


# --- 6.7.5: Compare Strategies --------------------------------------------------


def _render_compare_strategies(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Compare Strategies")
    comparison = rt.cached_comparison(instance_id, _CASCADE_SRC)
    for strat, outcome in comparison.items():
        st.markdown(f"**{strat}**: status={outcome.final_status}, incidents={len(outcome.incidents)}, discarded={len(outcome.discarded_tokens)}")
    if st.button("I compared all four real strategies on the same input", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared all four real recovery strategies on identical input.")


# --- 6.7.6: Count What Matters --------------------------------------------------


def _render_count_what_matters(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔢 Count What Matters")
    outcome = rt.cached_recovery(instance_id, _CASCADE_SRC, rm.STRATEGY_PANIC)
    st.caption("These are EVIDENCE metrics, not a score to optimize.")
    guess = st.number_input("How many REAL incidents occurred?", min_value=0, step=1, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if int(guess) == len(outcome.incidents):
            st.success(f"Correct - {len(outcome.incidents)}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real count: {len(outcome.incidents)}")
    if is_complete(instance_id):
        st.caption("✓ Correctly counted real incidents as evidence, not a game score.")


# --- 6.7.7: Avoid Double Reporting --------------------------------------------------


def _render_avoid_double(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 Avoid Double Reporting")
    outcome = rt.cached_recovery(instance_id, _CASCADE_SRC, rm.STRATEGY_PANIC)
    indices = [inc.index for inc in outcome.incidents]
    picked = st.radio("Are any incident indices duplicated in a real recovery run?",
                       ["Yes, duplicates can occur", "No - each incident index is unique, contiguous, and reported exactly once"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        no_dupes = len(indices) == len(set(indices))
        if picked.startswith("No") == no_dupes:
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real indices: {indices}")
    if is_complete(instance_id):
        st.caption("✓ Confirmed real incidents are never double-reported.")


# --- 6.7.8: Preserve Good Regions --------------------------------------------------


def _render_preserve_regions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛡️ Preserve Good Regions")
    outcome = rt.cached_recovery(instance_id, "int a = 1;\nprint(x;\nint b = 2;", rm.STRATEGY_PANIC)
    st.markdown(f"Discarded tokens: {[t.terminal for t in outcome.discarded_tokens]}")
    if st.button("I inspected whether valid surrounding code was preserved or discarded", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real evidence of valid-region preservation vs discard.")


# --- 6.7.9: Multi-Incident Timeline --------------------------------------------------


def _render_multi_timeline(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🕐 Multi-Incident Timeline")
    outcome = rt.cached_recovery(instance_id, _CASCADE_SRC, rm.STRATEGY_PANIC)
    pos_key = f"{instance_id}_pos"
    pos = st.session_state.get(pos_key, 0)
    new_pos = viz.render_incident_timeline(outcome, pos)
    if new_pos != pos:
        st.session_state[pos_key] = new_pos
    if st.button("I stepped through the real multi-incident timeline", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Stepped through a real multi-incident timeline.")


# --- 6.7.10: Recovery Strategy Selection --------------------------------------------------


def _render_strategy_selection(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎛️ Recovery Strategy Selection")
    comparison = rt.cached_comparison(instance_id, _CASCADE_SRC)
    best_for_continuation = max(comparison.items(), key=lambda kv: len(kv[1].incidents) if kv[1].final_status != rm.STATUS_BLOCKED else -1)
    picked = st.selectbox("Which strategy analyzed the MOST of this program (most incidents surfaced)?", list(rm.STRATEGIES), key=f"{instance_id}_pick")
    if st.button("Check", key=f"{instance_id}_check"):
        if picked == best_for_continuation[0]:
            st.success(f"Correct - {picked} surfaced the most incidents.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real answer: {best_for_continuation[0]} (incidents={len(best_for_continuation[1].incidents)})")
    if is_complete(instance_id):
        st.caption("✓ Selected a strategy based on real comparative evidence.")


# --- 6.7.11: Incident Reconstruction --------------------------------------------------


def _render_reconstruction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Incident Reconstruction")
    outcome = rt.cached_recovery(instance_id, _CASCADE_SRC, rm.STRATEGY_PANIC)
    if len(outcome.incidents) < 2:
        st.info("Need at least 2 incidents.")
        return
    inc1 = outcome.incidents[1]
    guess_kind = st.selectbox("Incident 1's real failure kind:", sorted({"TERMINAL_MISMATCH", "MISSING_TABLE_ACTION", "EARLY_EOF"}), key=f"{instance_id}_kind")
    guess_prov = st.selectbox("Incident 1's real provenance:", [rm.PROVENANCE_RECOVERY_CONSEQUENCE, rm.PROVENANCE_INDEPENDENT_AFTER_RECOVERY], key=f"{instance_id}_prov")
    if st.button("Check", key=f"{instance_id}_check"):
        if guess_kind == inc1.failure.failure_kind and guess_prov == inc1.provenance:
            st.success("Correct - fully reconstructed the real second incident.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real: kind={inc1.failure.failure_kind}, provenance={inc1.provenance}")
    if is_complete(instance_id):
        st.caption("✓ Fully reconstructed a real secondary incident from evidence.")


# --- Sandbox 4: Recovery Strategy Lab -----------------------------------------


_LAB_PROGRAMS = ["print(2;", "int x = 3", "print(2));", "int x = 3\nprint(x);", "int x = 3\nprint(x;\nx = + 4;"]


def _render_strategy_lab_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Recovery Strategy Lab")
    st.caption("Run the SAME real malformed program through all four strategies, from identical fresh state, and compare.")
    src = st.selectbox("Program", _LAB_PROGRAMS, key=f"{instance_id}_src")
    comparison = rt.cached_comparison(instance_id, src)
    for strat, outcome in comparison.items():
        with st.expander(f"{strat}: {outcome.final_status}"):
            st.markdown(f"- incidents: {len(outcome.incidents)}")
            st.markdown(f"- discarded tokens: {len(outcome.discarded_tokens)}")
            st.markdown(f"- virtual tokens: {len(outcome.virtual_tokens)}")
            st.markdown(f"- native_accepted: {outcome.native_accepted}")
    if st.button("I compared all four real strategies from identical fresh state", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
