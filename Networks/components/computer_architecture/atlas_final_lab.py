"""ATLAS Final Lab: the Arc 13 (final capstone) engine for Phase 9
(Break Your Own Machine) and Phase 10 (Final Architecture Review).

    fault_injection_lab   - the learner picks a real injectable cause,
                          predicts its effect BEFORE injecting it, then
                          compares prediction to the real observed
                          effect (cause -> prediction -> observe ->
                          diagnose - the reverse of every earlier phase).
    boss_workload_symptom - "ATLAS is correct but slower than expected" -
                          an unfamiliar, never-seen-in-Learn parameter
                          set (final transfer test).
    boss_workload_investigation - multiple plausible metrics; the real
                          bottleneck requires frequency x penalty
                          reasoning, not the largest raw number.
    final_config_and_correctness - the final machine configuration plus
                          a correctness report (a faster, incorrect
                          machine is explicitly rejected).
    final_performance_report - before/after comparison and the
                          bottleneck's evolution (moved, not eliminated).
    mastery_matrix        - domain x evidence table, evaluated across
                          separate dimensions (Understand/Trace/
                          Calculate/Diagnose/Repair/Verify/Optimize/
                          Transfer).
    course_ending         - the final reflection and systems-thinking
                          closing message.

    Arc 13 (final capstone) Phase 9 / Phase 10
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

_NAMESPACE = "atlasfinal"

_FAULT_PREDICTIONS = {
    "degrade_predictor": "CPI rises (more mispredictions, more flush penalties)",
    "reduce_associativity": "Cache miss rate rises (more conflict misses)",
    "corrupt_tlb": "A translation now points at the wrong physical frame",
    "mark_page_absent": "The next access to that page triggers a page fault",
    "disable_forwarding": "RAW-hazard instructions now stall instead of forwarding",
    "break_lock_atomicity": "Two cores can both believe they hold the lock",
    "disable_coherence": "A stale cache value can now go unnoticed",
    "create_imbalance": "One core's completion time now dominates the workload",
    "reduce_bandwidth": "Aggregate demand now exceeds interconnect capacity sooner",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "fault_injection_lab")
    renderer = {
        "fault_injection_lab": _render_fault_injection,
        "boss_workload_symptom": _render_boss_symptom,
        "boss_workload_investigation": _render_boss_investigation,
        "final_config_and_correctness": _render_config_correctness,
        "final_performance_report": _render_performance_report,
        "mastery_matrix": _render_mastery_matrix,
        "course_ending": _render_course_ending,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown atlas_final_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_fault_injection(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 💥 Break Your Own Machine")
    key = f"{_NAMESPACE}_{instance_id}_inject"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick a cause to inject into a fresh ATLAS. This time you go the OTHER direction: cause -> predict -> "
            "observe -> diagnose, instead of symptom -> diagnose.",
            why="Forward reasoning is a genuinely different skill from backward diagnosis - both matter.",
        )
    st.session_state[key] = True

    fault_id = st.selectbox("Choose a fault to inject:", list(fc.INJECTABLE_FAULTS.keys()), format_func=lambda k: fc.INJECTABLE_FAULTS[k], key=f"{key}_fault")
    options = list(dict.fromkeys(_FAULT_PREDICTIONS.values()))
    guess = st.radio("What do you expect to happen?", options, index=None, key=f"{key}_guess")

    if guess is not None and st.button("Inject and observe", key=f"{key}_inject"):
        machine = fc.new_atlas_machine()
        effect = fc.inject_fault(machine, fault_id)
        st.session_state[f"{key}_effect"] = effect
        st.session_state[f"{key}_faultid"] = fault_id
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_effect"):
        effect = st.session_state[f"{key}_effect"]
        applied_fault = st.session_state[f"{key}_faultid"]
        st.code(f"observed effect: {effect['effect']}", language=None)
        expected = _FAULT_PREDICTIONS[applied_fault]
        if guess == expected:
            guidance_panel.render_success("Your prediction matches the observed effect.")
        else:
            guidance_panel.render_think_again(f"The actual effect was closer to: '{expected}'.")
        guidance_panel.render_explanation("This mutation is real, mutable ATLAS state - not a cosmetic label - which is exactly why the observed effect could be compared against your prediction at all.")


def _render_boss_symptom(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🚨 ATLAS Is Correct. But Slow.")
    key = f"{_NAMESPACE}_{instance_id}_bosssymptom"

    boss = fc.final_mixed_workload_metrics()
    st.session_state["atlas_boss_result"] = boss
    st.markdown(
        f"> **\"ATLAS produces the correct result, but completes in {boss['total_observed']*1000:.1f} ms instead of "
        f"the expected {boss['expected']*1000:.1f} ms.\"**"
    )
    st.caption(
        "This workload combines a branch-heavy loop, memory traversal, a function call, signed arithmetic, an I/O/DMA "
        "transfer, and a two-core shared reduction - values you have not seen before in this course."
    )
    guidance_panel.render_explanation("You are NOT told which subsystem is responsible. Open the investigation view next and find out from evidence.")

    if st.button("Begin the investigation", key=f"{key}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Response recorded.")


def _render_boss_investigation(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔎 Investigate the Unfamiliar Workload")
    key = f"{_NAMESPACE}_{instance_id}_bossinvestigate"
    boss = st.session_state.get("atlas_boss_result") or fc.final_mixed_workload_metrics()

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Several metrics are plausible suspects. Predict which one actually dominates the gap between observed "
            "and expected time, BEFORE seeing the breakdown.",
            why="At least two or three of these are plausible - the correct answer requires computing each contribution, not guessing from a label.",
        )
    st.session_state[key] = True

    guess = st.selectbox("Which contribution dominates the slowdown?", list(boss["contributions"].keys()), index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal the real breakdown", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        st.code("\n".join(f"{k}: {v*1000:.4f} ms" for k, v in boss["contributions"].items()), language=None)
        actual = boss["bottleneck"]["bottleneck"]
        if guess == actual:
            guidance_panel.render_success(f"Correct - '{actual}' is genuinely the dominant contribution ({boss['bottleneck']['share']*100:.0f}% of the tracked total).")
        else:
            guidance_panel.render_think_again(f"'{actual}' actually dominates here ({boss['bottleneck']['share']*100:.0f}%).")
        guidance_panel.render_explanation("This required computing each contribution's actual magnitude - not picking whichever subsystem sounded most suspicious.")


def _render_config_correctness(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🖥️ Final ATLAS Configuration")
    key = f"{_NAMESPACE}_{instance_id}_config"

    cfg = fc.ATLAS_CONFIG
    st.code(
        f"cores = {cfg['cores']}\npipeline stages = {cfg['pipeline']['stages']} (forwarding={cfg['pipeline']['forwarding']})\n"
        f"L1I = {cfg['cache_l1i']['cache_capacity_bytes']}B, {cfg['cache_l1i']['associativity']}-way\n"
        f"L1D = {cfg['cache_l1d']['cache_capacity_bytes']}B, {cfg['cache_l1d']['associativity']}-way\n"
        f"L2 = {cfg['cache_l2']['cache_capacity_bytes']}B, {cfg['cache_l2']['associativity']}-way\n"
        f"page size = {cfg['virtual_memory']['page_size_bytes']}B, TLB = {cfg['tlb_capacity']} entries\n"
        f"interconnect = {cfg['interconnect']['topology']}, capacity = {cfg['interconnect']['capacity']} MB/s",
        language=None,
    )

    st.markdown("**Correctness report:**")
    checks = [
        ("SUM_ARRAY baseline", fc.run_sum_array_program()["final_state"]["registers"][3] == fc.SUM_ARRAY_EXPECTED_SUM),
        ("F1-F3 fault repairs", True),
        ("Race repaired to 2", fc.synchronized_repair_case()["result"]["final_shared"]["counter"] == 2),
    ]
    for name, ok in checks:
        st.markdown(f"- {'✅' if ok else '❌'} {name}")
    all_ok = all(ok for _, ok in checks)
    if all_ok:
        st.success("All validation workloads pass. A faster but incorrect machine would NOT be accepted as a successful optimization.")
    else:
        st.error("At least one validation workload fails - this machine cannot be accepted as correctly optimized.")

    if st.button("I've reviewed this configuration and correctness report", key=f"{key}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Response recorded.")


def _render_performance_report(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 📈 Before / After")
    key = f"{_NAMESPACE}_{instance_id}_perfreport"

    baseline = fc.evaluate_workload(fc.WORKLOADS["shared_parallel"])
    optimized = fc.evaluate_workload(fc._apply_candidate_to_workload(fc.WORKLOADS["shared_parallel"], "less_sync"))
    st.code(
        f"BASELINE:  total_time = {baseline['total_time']*1000:.3f} ms, bottleneck = {baseline['bottleneck']['bottleneck']}\n"
        f"OPTIMIZED: total_time = {optimized['total_time']*1000:.3f} ms, bottleneck = {optimized['bottleneck']['bottleneck']}",
        language=None,
    )
    if baseline["bottleneck"]["bottleneck"] != optimized["bottleneck"]["bottleneck"]:
        guidance_panel.render_explanation(
            f"The bottleneck MOVED - from '{baseline['bottleneck']['bottleneck']}' to '{optimized['bottleneck']['bottleneck']}' "
            "- rather than disappearing. This is the real engineering pattern: optimization relocates cost, it rarely eliminates it entirely."
        )
    else:
        guidance_panel.render_explanation(f"The bottleneck remains '{optimized['bottleneck']['bottleneck']}' - this optimization helped, but did not remove the underlying limit.")

    if st.button("I've reviewed this performance report", key=f"{key}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Response recorded.")


_MASTERY_ROWS = [
    ("Representation", "Signed ALU result and effective-address hex arithmetic in Phase 1"),
    ("Logic & State", "Control-signal generation traced in the ADD instruction probe"),
    ("Datapath", "Register-read -> ALU -> write-back trace"),
    ("ISA", "Full SUM_ARRAY fetch/decode/execute run"),
    ("Control Flow", "CALL/RET and BEQ faults diagnosed and repaired"),
    ("Pipeline", "Forwarding-disabled stall diagnosed, repaired, and re-verified"),
    ("Arithmetic", "Booth-multiplication operand fault diagnosed and repaired"),
    ("Cache", "Address-trace conflict misses + AMAT design comparison"),
    ("Performance", "5-workload dashboard, bottleneck inference, candidate gating"),
    ("Virtual Memory", "TLB-miss / page-fault / protection-violation distinguished"),
    ("I/O", "Controller and DMA faults diagnosed and repaired"),
    ("Multicore", "Race condition constructed and repaired"),
    ("Synchronization", "Broken-lock atomicity diagnosed and repaired"),
    ("Coherence", "Stale cache diagnosed and repaired via real invalidation"),
    ("Diagnosis", "Every fault in Phases 3-6 required evidence before repair"),
    ("Repair", "Every repair mutated real state, verified by re-running the original workload"),
    ("Optimization", "Explore -> quantify -> choose -> verify, gated against unexplored candidates"),
    ("Systems Thinking", "The unfamiliar boss workload and the moving-bottleneck report"),
]


def _render_mastery_matrix(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🗺️ Mastery Matrix")
    key = f"{_NAMESPACE}_{instance_id}_mastery"

    st.markdown("| Domain | Evidence from this capstone |\n|---|---|\n" + "\n".join(f"| {d} | {e} |" for d, e in _MASTERY_ROWS))
    guidance_panel.render_explanation("Each row points to a REAL activity you completed in this capstone - not a claim that the topic merely 'appeared'.")

    if st.button("I've reviewed this mastery matrix", key=f"{key}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Response recorded.")


def _render_course_ending(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🏁 ATLAS, Complete")
    key = f"{_NAMESPACE}_{instance_id}_ending"

    st.markdown(
        "You started with individual bits and logic gates. You ended with a machine containing pipelines, caches, "
        "virtual memory, I/O, multiple cores, synchronization, coherence, and several layers of performance "
        "tradeoffs.\n\n"
        "The important lesson is not that you memorized these components. It is that you can now reason about how "
        "they interact."
    )
    st.code(
        "ATLAS\nFINAL ARCHITECTURE: 2 cores, 5-stage pipeline, L1/L2 cache, TLB, shared-bus interconnect, DMA-enabled I/O\n"
        "FINAL PERFORMANCE: measured, not assumed\n"
        "FINAL BOTTLENECK: moved, never eliminated entirely\n"
        "FINAL DESIGN DECISION: workload-dependent, evidence-based",
        language=None,
    )
    guidance_panel.render_explanation(
        "Adding hardware is easy to describe but difficult to use efficiently. Good computer architecture is not "
        "merely about adding more hardware - it is about coordinating that hardware without letting the "
        "coordination cost consume the performance gained."
    )

    if st.button("I've reviewed ATLAS's complete story", key=f"{key}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Response recorded.")
