"""ATLAS Multicore Lab: the Arc 13 (final capstone) engine for Phase 6
(Multicore Diagnosis) and Phase 7 (Repair & Validate).

    race_case              - the real lost-update interleaving (final=1,
                            expected=2).
    sync_repair_case       - the same workload, now lock-protected
                            (final=2).
    broken_lock_case       - a genuine non-atomic acquisition producing
                            a real double-acquisition.
    coherence_case         - a genuinely stale cached copy, diagnosed
                            and repaired via real invalidation/refill.
    sync_vs_coherence_case - two short situations that force the
                            synchronization != coherence distinction.
    load_balance_case      - 100/20/20/20 -> redistribute -> verify
                            improved completion time.
    interconnect_contention_case - 4x400 MB/s vs. 1 GB/s capacity.

    Arc 13 (final capstone) Phase 6 / Phase 7
          v
    components.computer_architecture.final_capstone_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture import final_capstone_model as fc
import components.computer_architecture.multicore_model as mc

_NAMESPACE = "atlasmulticore"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "race_case")
    renderer = {
        "race_case": _render_race_case,
        "sync_repair_case": _render_sync_repair,
        "broken_lock_case": _render_broken_lock,
        "coherence_case": _render_coherence_case,
        "sync_vs_coherence_case": _render_sync_vs_coherence,
        "load_balance_case": _render_load_balance,
        "interconnect_contention_case": _render_interconnect_contention,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown atlas_multicore_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_race_case(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🧩 Two Cores, One Shared Counter")
    key = f"{_NAMESPACE}_{instance_id}_race"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Shared counter=0. Core 0 and Core 1 each increment it once, using the interleaving "
            "READ0 READ1 ADD0 ADD1 WRITE0 WRITE1. Predict the final value.",
            why="Two cores incrementing once each - the same race-condition mechanism from Arc 12, now inside ATLAS's own concurrent workload.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the final counter value:", value=0, step=1, key=f"{key}_guess")
    if st.button("Run the real interleaving", key=f"{key}_run"):
        st.session_state[f"{key}_result"] = fc.race_condition_case()
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_result"):
        result = st.session_state[f"{key}_result"]["result"]
        st.code(f"history = {result['history']}\nfinal counter = {result['final_shared']['counter']}", language=None)
        if int(guess) == result["final_shared"]["counter"]:
            guidance_panel.render_success(f"Correct: {result['final_shared']['counter']} - a lost update.")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess)}; ATLAS actually produced {result['final_shared']['counter']} (expected 2).")


def _render_sync_repair(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔐 Repair: Synchronize the Update")
    key = f"{_NAMESPACE}_{instance_id}_sync"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Add lock-protection around each core's increment: acquire -> increment -> release. Predict the final value now.", why="Same workload, same two cores - now with mutual exclusion.")
    st.session_state[key] = True

    guess = st.number_input("Predict the final counter value with synchronization:", value=0, step=1, key=f"{key}_guess")
    if st.button("Run the synchronized schedule", key=f"{key}_run"):
        st.session_state[f"{key}_result"] = fc.synchronized_repair_case()
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_result"):
        result = st.session_state[f"{key}_result"]["result"]
        st.code(f"final counter = {result['final_shared']['counter']}\nmutual-exclusion violations = {result['violations']}", language=None)
        if int(guess) == result["final_shared"]["counter"] == 2:
            guidance_panel.render_success("Correct: 2, with zero violations.")
        else:
            guidance_panel.render_think_again(f"The synchronized result is {result['final_shared']['counter']}.")


def _render_broken_lock(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### ⚠️ A Genuinely Broken Lock")
    key = f"{_NAMESPACE}_{instance_id}_lockfault"
    phase = st.session_state.get(f"{key}_phase", "evidence")

    if phase == "evidence":
        case = fc.broken_lock_case()
        st.code(f"Core 0 read lock -> {case['reads_before_any_write'][0]}\nCore 1 read lock -> {case['reads_before_any_write'][1]}   (both read BEFORE any write)\nfinal owner = {case['lock']['owner']}", language=None)
        st.session_state[f"{key}_case"] = case
        if st.button("Predict the cause", key=f"{key}_p1"):
            st.session_state[f"{key}_phase"] = "diagnose"
            st.rerun()
    elif phase == "diagnose":
        diag = st.radio("Diagnose:", ["The lock variable is corrupted", "The acquisition sequence is not atomic"], index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p2"):
            if diag.startswith("The acquisition"):
                guidance_panel.render_success("Correct - both reads returned False before either write occurred.")
                st.session_state[f"{key}_phase"] = "repair"
                st.rerun()
            else:
                st.warning("The lock's final state is well-formed - look at WHEN each read happened relative to the writes.")
    elif phase == "repair":
        if st.button("Apply atomic_test_and_set for both cores", key=f"{key}_apply"):
            fixed_lock = mc.new_lock()
            got0 = mc.acquire_lock(fixed_lock, "Core 0")
            got1 = mc.acquire_lock(fixed_lock, "Core 1")
            st.session_state[f"{key}_fixed"] = (fixed_lock, got0, got1)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.session_state[f"{key}_phase"] = "verify"
            st.rerun()
    elif phase == "verify":
        fixed_lock, got0, got1 = st.session_state[f"{key}_fixed"]
        st.code(f"Core 0 atomic acquire -> {got0}\nCore 1 atomic acquire -> {got1}", language=None)
        if got0 != got1:
            guidance_panel.render_success("✅ Verified - exactly one core acquired the lock; at most one owner.")


def _render_coherence_case(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🗃️ A Genuinely Stale Cache")
    key = f"{_NAMESPACE}_{instance_id}_coherence"
    phase = st.session_state.get(f"{key}_phase", "evidence")

    if phase == "evidence":
        case = fc.coherence_stale_case()
        st.code(f"Memory X = {case['memory']['value']}\nCache 0 X = {case['cache_0']['value']} {case['cache_0']['state']}\nCache 1 X = {case['cache_1']['value']} {case['cache_1']['state']}", language=None)
        st.session_state[f"{key}_case"] = case
        if st.button("Predict the cause", key=f"{key}_p1"):
            st.session_state[f"{key}_phase"] = "diagnose"
            st.rerun()
    elif phase == "diagnose":
        diag = st.radio("Diagnose:", ["Core 1's cache hardware is broken", "Core 1 holds a stale cached copy"], index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p2"):
            if diag.startswith("Core 1 holds"):
                guidance_panel.render_success("Correct - memory and Cache 0 agree; only Cache 1 disagrees.")
                st.session_state[f"{key}_phase"] = "repair"
                st.rerun()
            else:
                st.warning("Compare all three values above - which one disagrees with the other two?")
    elif phase == "repair":
        if st.button("Apply invalidation + refill", key=f"{key}_apply"):
            case = st.session_state[f"{key}_case"]
            mc.coherence_write(case["cache_0"], case["memory"], [case["cache_1"]], case["memory"]["value"], mode="invalidate")
            mc.cache_read(case["cache_1"], case["memory"])
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.session_state[f"{key}_phase"] = "verify"
            st.rerun()
    elif phase == "verify":
        case = st.session_state[f"{key}_case"]
        st.code(f"Memory X={case['memory']['value']}, Cache 0 X={case['cache_0']['value']}, Cache 1 X={case['cache_1']['value']}", language=None)
        if case["cache_0"]["value"] == case["cache_1"]["value"] == case["memory"]["value"]:
            guidance_panel.render_success("✅ Verified - all three now agree.")


def _render_sync_vs_coherence(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🧭 Synchronization ≠ Coherence")
    key = f"{_NAMESPACE}_{instance_id}_svc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Two short situations. Situation A: coherence is working correctly, but a race STILL occurs. Situation B: "
            "synchronization is correct, but a stale cache STILL exists. Explain why each is possible.",
            why="This is the required, explicit synchronization-vs-coherence distinction - two different mechanisms, two different failure modes.",
        )
    st.session_state[key] = True

    st.markdown(
        "**Situation A:** Coherence is correct (every write is properly propagated/invalidated), but the program is "
        "STILL incorrect."
    )
    ans_a = st.text_area("Why can the program still be wrong here?", key=f"{key}_a")
    st.markdown(
        "**Situation B:** Synchronization is correct (mutual exclusion holds, no race), but the data can STILL be wrong."
    )
    ans_b = st.text_area("Why can the data still be wrong here?", key=f"{key}_b")

    if st.button("Record your reasoning", key=f"{key}_submit"):
        if ans_a.strip() and ans_b.strip():
            st.session_state[f"{key}_submitted"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        else:
            st.warning("Answer both situations before continuing.")

    if st.session_state.get(f"{key}_submitted"):
        st.success("Response recorded.")
        guidance_panel.render_explanation(
            "A: Coherence keeps CACHED COPIES consistent - it does nothing to control WHO may access shared state at "
            "a given moment. Two cores can still race on a coherent value if nothing enforces mutual exclusion "
            "between their read-modify-write sequences.\n\n"
            "B: Synchronization controls ACCESS ORDERING - it does nothing to keep multiple cached copies of the "
            "SAME location consistent. A core can safely hold a lock and still read a stale value if coherence "
            "itself isn't working."
        )


def _render_load_balance(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### ⚖️ Load Imbalance")
    key = f"{_NAMESPACE}_{instance_id}_lb"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Work: Core 0=100, Core 1=20, Core 2=20, Core 3=20. Predict the completion time.", why="Completion time is bounded by the busiest core, not the average.")
    st.session_state[key] = True

    guess = st.number_input("Predict completion time (units):", value=0.0, step=5.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        case = fc.load_balance_case()
        imb = case["imbalance"]
        st.code(f"work = {case['work']}\nactual completion = {imb['actual_completion']}\nideal balanced completion = {imb['ideal_completion']:.2f}", language=None)
        if abs(guess - imb["actual_completion"]) < 1:
            guidance_panel.render_success(f"Correct: {imb['actual_completion']} units.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; it's {imb['actual_completion']} units.")

        if st.button("Redistribute work evenly", key=f"{key}_redistribute"):
            total = sum(case["work"])
            new_work = [total / 4] * 4
            st.session_state[f"{key}_new_completion"] = mc.compute_parallel_time(new_work)
            st.rerun()
        if st.session_state.get(f"{key}_new_completion"):
            new_completion = st.session_state[f"{key}_new_completion"]
            st.code(f"redistributed completion = {new_completion:.1f} (was {imb['actual_completion']})", language=None)
            if new_completion < imb["actual_completion"]:
                guidance_panel.render_success(f"✅ Verified - completion time dropped from {imb['actual_completion']} to {new_completion:.1f} with the SAME total work.")


def _render_interconnect_contention(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🚏 Shared-Memory / Interconnect Contention")
    key = f"{_NAMESPACE}_{instance_id}_contention"
    if key not in st.session_state:
        guidance_panel.render_task_intro("4 cores each demand 400 MB/s against a 1 GB/s interconnect. Predict whether the bottleneck is compute or communication.", why="Adding cores adds demand - and demand has to fit through a real, finite interconnect.")
    st.session_state[key] = True

    guess = st.radio("What's the actual bottleneck here?", ["Compute - the cores themselves are too slow", "Shared-memory/interconnect - aggregate demand exceeds capacity"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = fc.interconnect_contention_case()
        st.code(f"total_demand = {result['total_demand']} MB/s vs capacity = {result['capacity']} MB/s\noversubscribed = {result['oversubscribed']}\nachieved = {result['achieved']}", language=None)
        if guess.startswith("Shared-memory"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again(f"Total demand ({result['total_demand']} MB/s) exceeds capacity ({result['capacity']} MB/s) - this is a communication bottleneck, not a compute one.")
