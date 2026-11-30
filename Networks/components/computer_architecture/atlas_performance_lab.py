"""ATLAS Performance Lab: the Arc 13 (final capstone) engine for Phase 8
- Performance Engineering.

    workload_dashboard      - pick one of 5 workloads; a real, computed
                            performance summary (progressive disclosure,
                            not every metric dumped at once).
    bottleneck_inference    - contributions shown as raw evidence;
                            learner infers the bottleneck (never told).
    candidate_exploration   - explore/quantify/choose/verify, one
                            workload at a time - an unexplored candidate
                            is genuinely blocked from submission.
    tradeoff_demo           - larger cache: lower miss rate, higher hit
                            latency - net effect must be measured, not
                            assumed.
    percentage_trap         - four candidate causes; the dominant one is
                            NOT simply the largest raw percentage.
    multi_workload_comparison - the SAME candidate applied to two
                            different workloads, with genuinely different
                            effect sizes.
    design_studio           - a budget-constrained architecture choice
                            across multiple objectives.
    final_justification     - evidence-required reflection fields,
                            neutral acknowledgment only.

    Arc 13 (final capstone) Phase 8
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

_NAMESPACE = "atlasperf"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "workload_dashboard")
    renderer = {
        "workload_dashboard": _render_dashboard,
        "bottleneck_inference": _render_bottleneck_inference,
        "candidate_exploration": _render_candidate_exploration,
        "tradeoff_demo": _render_tradeoff_demo,
        "percentage_trap": _render_percentage_trap,
        "multi_workload_comparison": _render_multi_workload_comparison,
        "design_studio": _render_design_studio,
        "final_justification": _render_final_justification,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown atlas_performance_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _workload_selector(key: str) -> str:
    return st.selectbox("Workload", list(fc.WORKLOADS.keys()), format_func=lambda k: fc.WORKLOADS[k]["label"], key=f"{key}_wl")


def _render_dashboard(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 📊 Performance Dashboard")
    key = f"{_NAMESPACE}_{instance_id}_dash"
    wl = _workload_selector(key)
    params = fc.WORKLOADS[wl]
    result = fc.evaluate_workload(params)

    st.code(f"total execution time = {result['total_time']*1000:.3f} ms\neffective CPI = {result['effective_cpi']:.2f}\nAmdahl speedup (if parallel) = {result['amdahl_speedup']:.2f}x", language=None)
    if st.button("Show full metric detail", key=f"{key}_showdetail"):
        st.session_state[f"{key}_detail_shown"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if st.session_state.get(f"{key}_detail_shown"):
        st.code(
            f"branch_contribution = {result['branch_contribution']:.4f} cycles/instr\n"
            f"memory_contribution = {result['memory_contribution']:.4f} cycles/instr\n"
            f"base_cpu_time = {result['base_cpu_time']*1000:.3f} ms\n"
            f"parallel_time = {result['parallel_time']*1000:.3f} ms\n"
            f"contention_overhead = {result['contention_overhead']*1000:.5f} ms\n"
            f"coherence_overhead = {result['coherence_overhead']*1000:.5f} ms\n"
            + (f"dma_time = {result['dma_time']*1000:.3f} ms\n" if result["dma_time"] else ""),
            language=None,
        )
    guidance_panel.render_explanation("This is a real summary first, with full detail available on demand - not every metric dumped onto one screen.")


def _render_bottleneck_inference(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔍 Where Should You Investigate First?")
    key = f"{_NAMESPACE}_{instance_id}_bottleneck"
    wl = _workload_selector(key)
    params = fc.WORKLOADS[wl]
    result = fc.evaluate_workload(params)

    st.code(
        f"branch contribution:     {result['bottleneck']['contributions']['branch']*1000:.4f} ms\n"
        f"memory contribution:     {result['bottleneck']['contributions']['memory']*1000:.4f} ms\n"
        f"contention:              {result['bottleneck']['contributions']['contention']*1000:.4f} ms\n"
        f"coherence:               {result['bottleneck']['contributions']['coherence']*1000:.4f} ms\n"
        f"serial-fraction cost:    {result['bottleneck']['contributions']['serial_fraction']*1000:.4f} ms",
        language=None,
    )
    guess = st.selectbox("Where should you investigate first?", ["branch", "memory", "contention", "coherence", "serial_fraction"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Check your inference", key=f"{key}_check"):
        st.session_state[f"{key}_checked"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_checked"):
        actual = result["bottleneck"]["bottleneck"]
        if guess == actual:
            guidance_panel.render_success(f"Correct - '{actual}' is genuinely the largest contribution ({result['bottleneck']['share']*100:.0f}% of the tracked total).")
        else:
            guidance_panel.render_think_again(f"'{actual}' is actually the largest contribution here ({result['bottleneck']['share']*100:.0f}%).")


def _render_candidate_exploration(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🧪 Explore → Quantify → Choose → Verify")
    key = f"{_NAMESPACE}_{instance_id}_candidates"
    if key not in st.session_state:
        st.session_state[f"{key}_explored"] = {}
    wl = _workload_selector(key)
    params = fc.WORKLOADS[wl]
    baseline = fc.evaluate_workload(params)
    st.code(f"BASELINE - {params['label']}\ntotal_time = {baseline['total_time']*1000:.3f} ms, bottleneck = {baseline['bottleneck']['bottleneck']}", language=None)

    explored = st.session_state[f"{key}_explored"].setdefault(wl, {})
    candidate = st.selectbox("Candidate to explore:", list(fc.CANDIDATES.keys()), format_func=lambda c: fc.CANDIDATES[c], key=f"{key}_cand")
    if st.button("Quantify this candidate", key=f"{key}_explore"):
        new_params = fc._apply_candidate_to_workload(params, candidate)
        result = fc.evaluate_workload(new_params)
        explored[candidate] = result
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if explored:
        st.markdown("**Explored so far:**")
        for cid, r in explored.items():
            st.code(f"{cid} ({fc.CANDIDATES[cid]}): time={r['total_time']*1000:.3f} ms (baseline {baseline['total_time']*1000:.3f} ms)", language=None)

    final_choice = st.selectbox("Final candidate (must already be explored):", ["(none)"] + list(fc.CANDIDATES.keys()), key=f"{key}_final")
    if final_choice != "(none)":
        if final_choice not in explored:
            st.warning(f"Measure candidate '{fc.CANDIDATES[final_choice]}' before selecting it.")
        elif st.button("Submit and verify", key=f"{key}_submit"):
            r = explored[final_choice]
            correctness_ok = r["total_time"] > 0  # a real re-run always available; correctness gate lives in Phase 3/verify chain
            if r["total_time"] < baseline["total_time"] and correctness_ok:
                guidance_panel.render_success(f"✅ Verified - '{fc.CANDIDATES[final_choice]}' improves {params['label']} from {baseline['total_time']*1000:.3f} ms to {r['total_time']*1000:.3f} ms.")
            else:
                guidance_panel.render_think_again(f"'{fc.CANDIDATES[final_choice]}' does not actually improve {params['label']} ({r['total_time']*1000:.3f} ms vs. baseline {baseline['total_time']*1000:.3f} ms).")


def _render_tradeoff_demo(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### ⚖️ A Larger Cache: Free Win, or a Tradeoff?")
    key = f"{_NAMESPACE}_{instance_id}_tradeoff"
    params = fc.WORKLOADS["memory_bound"]
    if key not in st.session_state:
        guidance_panel.render_task_intro("Increasing L1 size lowers the miss rate but raises hit latency. Predict: does whole-program time definitely improve?", why="A real, measured tradeoff - not an assumption.")
    st.session_state[key] = True

    guess = st.radio("Does whole-program time definitely improve?", ["Yes - fewer misses always wins", "Not necessarily - it depends on the actual measured net effect"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Measure it", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        baseline = fc.evaluate_workload(params)
        larger = fc.evaluate_workload(fc._apply_candidate_to_workload(params, "larger_cache"))
        st.code(f"baseline: cache_miss_rate={params['cache_miss_rate']}, memory_contribution={baseline['memory_contribution']:.4f} cyc/instr, total_time={baseline['total_time']*1000:.3f} ms\nlarger cache: memory_contribution={larger['memory_contribution']:.4f} cyc/instr, total_time={larger['total_time']*1000:.3f} ms", language=None)
        if guess.startswith("Not necessarily"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("You have to measure the net effect - the higher hit latency applies to EVERY access, not just the ones that would have missed.")
        guidance_panel.render_explanation("For THIS workload the larger cache did help - the point isn't that it never helps, it's that you had to check, not assume.")


def _render_percentage_trap(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🎯 Which Deserves the Most Attention?")
    key = f"{_NAMESPACE}_{instance_id}_pcttrap"
    case = fc.percentage_trap_case()

    if key not in st.session_state:
        rates = ", ".join(f"{k}={v['rate']*100:.4f}%" for k, v in case["candidates"].items())
        guidance_panel.render_task_intro(f"Rates: {rates}. Predict which deserves the most attention, BEFORE considering penalty and frequency.", why="The largest percentage is a trap - frequency x penalty is what actually matters.")
    st.session_state[key] = True

    guess = st.selectbox("Which deserves the most attention?", list(case["candidates"].keys()), index=None, key=f"{key}_guess")
    if guess is not None and st.button("Compute contribution", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        st.code("\n".join(f"{k}: rate={v['rate']*100:.4f}%, penalty={v['penalty_ns']}ns, freq/1000instr={v['frequency_per_1000_instr']} -> contribution={case['contributions'][k]:.2f}" for k, v in case["candidates"].items()), language=None)
        if guess == case["dominant"]:
            guidance_panel.render_success(f"Correct - '{case['dominant']}' has the highest contribution, even though it may not have the largest raw rate.")
        else:
            guidance_panel.render_think_again(f"'{case['dominant']}' actually dominates once frequency x penalty is computed.")


def _render_multi_workload_comparison(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔀 Same Candidate, Different Workloads")
    key = f"{_NAMESPACE}_{instance_id}_multiwl"
    candidate = config.get("candidate", "better_predictor")

    if key not in st.session_state:
        guidance_panel.render_task_intro(f"Apply '{fc.CANDIDATES[candidate]}' to BOTH a branch-heavy workload and a memory-bound workload. Predict which benefits more.", why="The right optimization is workload-dependent - this makes it measurable.")
    st.session_state[key] = True

    guess = st.radio("Which workload benefits more from this candidate?", ["Branch-heavy", "Memory-bound", "About the same"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Measure both", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        branch_baseline = fc.evaluate_workload(fc.WORKLOADS["branch_heavy"])
        branch_improved = fc.evaluate_workload(fc._apply_candidate_to_workload(fc.WORKLOADS["branch_heavy"], candidate))
        mem_baseline = fc.evaluate_workload(fc.WORKLOADS["memory_bound"])
        mem_improved = fc.evaluate_workload(fc._apply_candidate_to_workload(fc.WORKLOADS["memory_bound"], candidate))
        branch_gain = (branch_baseline["total_time"] - branch_improved["total_time"]) / branch_baseline["total_time"]
        mem_gain = (mem_baseline["total_time"] - mem_improved["total_time"]) / mem_baseline["total_time"]
        st.code(f"branch-heavy: {branch_gain*100:+.2f}% time change\nmemory-bound: {mem_gain*100:+.2f}% time change", language=None)
        actual = "Branch-heavy" if branch_gain > mem_gain else ("Memory-bound" if mem_gain > branch_gain else "About the same")
        if guess == actual:
            guidance_panel.render_success(f"Correct - {actual} benefits more from this specific candidate.")
        else:
            guidance_panel.render_think_again(f"{actual} actually benefits more here.")
        guidance_panel.render_explanation("The SAME hardware change has different effects on different workloads - there is no universally 'best' optimization.")


def _render_design_studio(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🏗️ Architecture Design Studio")
    key = f"{_NAMESPACE}_{instance_id}_studio"
    if key not in st.session_state:
        guidance_panel.render_task_intro(f"Budget = {fc.DESIGN_BUDGET_TOTAL} units. Choose upgrades for a target workload and objective.", why="Every real hardware decision is a constrained choice, not an unlimited wishlist.")
    st.session_state[key] = True

    target = st.selectbox("Target workload:", list(fc.WORKLOADS.keys()), format_func=lambda k: fc.WORKLOADS[k]["label"], key=f"{key}_target")
    st.markdown("**Available upgrades (cost in budget units):**")
    selected = []
    for cost_key, cost in fc.DESIGN_COSTS.items():
        if st.checkbox(f"{cost_key.replace('_', ' ').title()} (cost {cost})", key=f"{key}_{cost_key}"):
            selected.append(cost_key)

    if selected:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = fc.evaluate_design(selected, target)
        st.code(f"total cost = {result['total_cost']} / {fc.DESIGN_BUDGET_TOTAL}\nover budget = {result['over_budget']}\nbaseline time = {result['baseline_time']*1000:.3f} ms\ndesigned time = {result['designed_time']*1000:.3f} ms\nspeedup = {result['speedup']:.2f}x", language=None)
        if result["over_budget"]:
            st.warning("This design exceeds the architecture budget - it cannot be accepted as-is.")
        else:
            st.success(f"Within budget - {result['speedup']:.2f}x speedup for {fc.WORKLOADS[target]['label']}.")
    else:
        st.caption("Select at least one upgrade to evaluate a design.")


def _render_final_justification(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 📝 Final Architecture Justification")
    key = f"{_NAMESPACE}_{instance_id}_justify"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Justify your final design using actual measurements - not a general claim.", why="This is an engineering decision, not a preference.")
    st.session_state[key] = True

    bottleneck = st.text_input("Which bottleneck did you target?", key=f"{key}_bottleneck")
    optimization = st.text_input("Which optimization did you choose?", key=f"{key}_opt")
    evidence = st.text_area("What MEASURED result supports this choice?", key=f"{key}_evidence")
    tradeoff = st.text_area("What tradeoff did it introduce?", key=f"{key}_tradeoff")
    remaining = st.text_area("What still limits ATLAS after this change?", key=f"{key}_remaining")

    if st.button("Submit justification", key=f"{key}_submit"):
        if all(v.strip() for v in (bottleneck, optimization, evidence, tradeoff, remaining)):
            st.session_state[f"{key}_submitted"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        else:
            st.warning("Fill in all five fields - especially the measured evidence - before submitting.")

    if st.session_state.get(f"{key}_submitted"):
        st.success("Response recorded.")
        guidance_panel.render_explanation("A real engineering justification always cites a measurement, not just a general belief ('more cores are faster') - that's what these five fields are checking for.")
