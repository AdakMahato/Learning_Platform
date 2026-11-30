"""Performance Capstone Lab: the Arc 9 engine for Experience 9.8, the
arc's final synthesis.

    baseline           - Phase 1: compute effective CPI and CPU time for
                          a real, fully-specified workload.
    find_bottleneck     - Phase 2: real CPI-stack evidence (never a named
                          answer) -> diagnose the largest ACTIONABLE
                          contribution.
    quantify_candidates - Phases 3-5: six generic candidate architectural
                          changes, each with a REAL calculable effect via
                          performance_model.compute_workload_performance -
                          nothing pre-computed or hardcoded per candidate.
                          Exploring the branch-predictor candidate
                          surfaces its own hidden tradeoff (lower branch
                          CPI, slightly longer cycle time) live.
    choose_and_justify  - Phase 6: pick a final optimization; checked
                          against the REAL best candidate for the ACTIVE
                          workload, computed fresh, never leaked in
                          advance.
    workload_switch     - Phase 7: a second/third workload with a
                          genuinely different profile; the best candidate
                          can differ, and does - verified by real
                          numbers, not by label.
    misleading_claim    - Phase 8: "clock rate +30% -> 30% faster?" is
                          tested against the real, multi-term model.
    final_report        - Phase 9: a real summary compiled from the
                          learner's OWN choices this session (not a
                          fixed multiple-choice ending).

    Arc 9 experience 9.8 (capstone)
          v
    components.computer_architecture.performance_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.performance_model import (
    compute_workload_performance, compute_workload_speedup, compute_effective_cpi,
)
from components.computer_architecture.cpi_stack_lab import _render_bar_html

_NAMESPACE = "perfcapstone"

WORKLOADS: dict[str, dict[str, Any]] = {
    "branch_heavy": dict(instruction_count=1e9, base_cpi=1.0, clock_rate_hz=3.0e9,
                          branch_frequency=0.35, misprediction_rate=0.20, misprediction_penalty=10,
                          mem_instruction_fraction=0.15, miss_rate=0.03, miss_penalty_cycles=30),
    "memory_heavy": dict(instruction_count=1e9, base_cpi=1.0, clock_rate_hz=3.0e9,
                          branch_frequency=0.10, misprediction_rate=0.10, misprediction_penalty=6,
                          mem_instruction_fraction=0.40, miss_rate=0.08, miss_penalty_cycles=60),
    "parallel_friendly": dict(instruction_count=1e9, base_cpi=1.6, clock_rate_hz=3.0e9,
                               branch_frequency=0.08, misprediction_rate=0.08, misprediction_penalty=5,
                               mem_instruction_fraction=0.10, miss_rate=0.02, miss_penalty_cycles=20),
}
_WORKLOAD_LABELS = {"branch_heavy": "Workload 1", "memory_heavy": "Workload 2", "parallel_friendly": "Workload 3"}


def _apply_A(p):
    p = dict(p); p["clock_rate_hz"] *= 1.20; return p


def _apply_B(p):
    p = dict(p); p["misprediction_rate"] = 0.05; p["clock_rate_hz"] *= 0.98; return p


def _apply_C(p):
    p = dict(p); p["miss_rate"] *= 0.5; return p


def _apply_D(p):
    p = dict(p); p["miss_penalty_cycles"] *= 0.6; return p


def _apply_E(p):
    p = dict(p); p["instruction_count"] *= 0.90; return p


def _apply_F(p):
    p = dict(p); p["base_cpi"] *= 0.75; return p


CANDIDATES: dict[str, dict[str, Any]] = {
    "A": {"label": "Increase clock rate by 20% (more aggressive frequency scaling)", "apply": _apply_A},
    "B": {"label": "Upgrade the branch predictor to a 5% misprediction rate (adds prediction logic - cycle time rises ~2%)", "apply": _apply_B},
    "C": {"label": "Cut the cache miss rate by 50% (larger or smarter cache)", "apply": _apply_C},
    "D": {"label": "Add memory interleaving, cutting the effective miss penalty by 40%", "apply": _apply_D},
    "E": {"label": "Reduce instruction count by 10% (better compiler code generation)", "apply": _apply_E},
    "F": {"label": "Widen instruction issue to exploit more ILP, cutting base CPI by 25%", "apply": _apply_F},
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "baseline")
    renderer = {
        "baseline": _render_baseline,
        "find_bottleneck": _render_bottleneck,
        "quantify_candidates": _render_quantify,
        "choose_and_justify": _render_choose,
        "workload_switch": _render_workload_switch,
        "misleading_claim": _render_misleading_claim,
        "final_report": _render_final_report,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown performance_capstone_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _real_best(workload_key: str) -> tuple[str, float]:
    base = WORKLOADS[workload_key]
    base_result = compute_workload_performance(base)
    speedups = {cid: compute_workload_speedup(base_result, compute_workload_performance(c["apply"](base))) for cid, c in CANDIDATES.items()}
    best = max(speedups, key=speedups.get)
    return best, speedups[best]


def _render_baseline(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏁 Phase 1 - Baseline: What Is This Machine Actually Doing?")
    key = f"{_NAMESPACE}_{instance_id}_baseline"
    workload_key = config.get("workload", "branch_heavy")
    p = WORKLOADS[workload_key]
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A real workload, fully specified below. Predict roughly what effective CPI this produces before revealing the exact number.",
            why="Every later phase in this capstone builds on this one real baseline - get it from real numbers, not intuition.",
        )
    st.session_state[key] = True

    st.markdown(
        f"**Givens:** IC = {p['instruction_count']:,.0f}, base CPI = {p['base_cpi']}, clock = {p['clock_rate_hz']/1e9:.1f} GHz, "
        f"branch frequency = {p['branch_frequency']:.0%}, misprediction rate = {p['misprediction_rate']:.0%}, "
        f"misprediction penalty = {p['misprediction_penalty']} cycles, memory-instruction fraction = {p['mem_instruction_fraction']:.0%}, "
        f"miss rate = {p['miss_rate']:.0%}, miss penalty = {p['miss_penalty_cycles']} cycles"
    )
    guess = st.number_input("Predict the effective CPI", min_value=0.0, value=0.0, step=0.01, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = compute_workload_performance(p)
        st.code(
            f"Branch contribution = {p['branch_frequency']} × {p['misprediction_rate']} × {p['misprediction_penalty']} = {result['branch_contribution']:.3f}\n"
            f"Memory contribution = {p['mem_instruction_fraction']} × {p['miss_rate']} × {p['miss_penalty_cycles']} = {result['memory_contribution']:.3f}\n"
            f"Effective CPI = {p['base_cpi']} + {result['branch_contribution']:.3f} + {result['memory_contribution']:.3f} = {result['effective_cpi']:.3f}\n"
            f"CPU Time = {p['instruction_count']:,.0f} × {result['effective_cpi']:.3f} / {p['clock_rate_hz']/1e9:.1f}e9 = {result['cpu_time']*1e3:.2f} ms",
            language=None,
        )
        if abs(guess - result["effective_cpi"]) < 0.05:
            guidance_panel.render_success(f"Correct: effective CPI = {result['effective_cpi']:.3f}, CPU time = {result['cpu_time']*1e3:.2f} ms.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; effective CPI is actually {result['effective_cpi']:.3f} (CPU time = {result['cpu_time']*1e3:.2f} ms).")
        st.session_state[f"baseline_{workload_key}"] = result


def _render_bottleneck(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔎 Phase 2 - Where Is the Largest ACTIONABLE Problem?")
    key = f"{_NAMESPACE}_{instance_id}_bottleneck"
    workload_key = config.get("workload", "branch_heavy")
    p = WORKLOADS[workload_key]
    result = compute_workload_performance(p)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Here's the same machine's real CPI stack. Don't guess from the labels - look at the evidence.",
            why="This is the same diagnostic reasoning Arc 9.3 built: evidence first, diagnosis second.",
        )
    st.session_state[key] = True

    st.markdown(_render_bar_html(p["base_cpi"], result["branch_contribution"], result["memory_contribution"], 0.0, result["effective_cpi"]), unsafe_allow_html=True)
    guess = st.radio("Which contribution represents the largest realistic opportunity?",
                      ["Base CPI (a deeper architectural design choice, not a simple parameter tweak)", "Branch contribution", "Memory contribution"],
                      index=None, key=f"{key}_guess")
    if guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = "Branch contribution" if result["branch_contribution"] > result["memory_contribution"] else "Memory contribution"
        if guess == actual:
            guidance_panel.render_success(f"Correct - {actual} ({result['branch_contribution'] if actual=='Branch contribution' else result['memory_contribution']:.3f} cyc/instr) is the largest addressable contribution here.")
        else:
            guidance_panel.render_think_again(f"{actual} is actually the larger addressable contribution for this workload.")
        guidance_panel.render_explanation(
            "Some CPI contributions come from the machine's fundamental design and usually need a deeper "
            "architectural change rather than a simple parameter tweak - base CPI is typically one of these. That "
            "doesn't rule it out forever; it just means the bar for improving it is higher. For THIS workload, the "
            "more immediately addressable question is which of branch or memory is the bigger contribution - the "
            "next phase will let you quantify what a deeper change to any of them, including base CPI, is actually worth."
        )


def _render_quantify(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Phases 3-5 - Quantify Every Candidate")
    key = f"{_NAMESPACE}_{instance_id}_quantify"
    workload_key = config.get("workload", "branch_heavy")
    p = WORKLOADS[workload_key]
    base_result = compute_workload_performance(p)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Six real candidate changes. Pick each one and see its ACTUAL recomputed effect - not a guess, the real model run again with that one change.",
            why="Some candidates change more than one term at once - the model recomputes the FULL chain every time, so any hidden tradeoff shows up automatically.",
        )
    st.session_state[key] = True

    # Workload-scoped (not instance-scoped): Phase 6's choose step, in a
    # different stage instance, needs to see the SAME explored set to
    # enforce "quantify before choosing" (fix P2-2).
    explored_key = f"explored_{workload_key}"
    explored = st.session_state.setdefault(explored_key, set())

    choice = st.selectbox("Pick a candidate to quantify", list(CANDIDATES.keys()), format_func=lambda c: f"{c}: {CANDIDATES[c]['label']}", key=f"{key}_pick", index=None, placeholder="Choose a candidate")
    if choice is not None:
        explored.add(choice)
        if len(explored) >= 3:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        new_params = CANDIDATES[choice]["apply"](p)
        new_result = compute_workload_performance(new_params)
        sp = compute_workload_speedup(base_result, new_result)
        st.code(
            f"Baseline CPU time = {base_result['cpu_time']*1e3:.2f} ms, effective CPI = {base_result['effective_cpi']:.3f}\n"
            f"Candidate {choice} CPU time = {new_result['cpu_time']*1e3:.2f} ms, effective CPI = {new_result['effective_cpi']:.3f}\n"
            f"Speedup = {sp:.3f}×",
            language=None,
        )
        if choice == "B":
            st.caption(
                f"Notice: branch contribution dropped ({base_result['branch_contribution']:.3f} -> {new_result['branch_contribution']:.3f}) "
                f"AND cycle time rose (clock rate ×0.98) - both real effects of this ONE candidate, both included in the {sp:.3f}× above."
            )
    st.caption(f"Explored so far: {', '.join(sorted(explored)) if explored else 'none yet'} ({len(explored)}/6)")
    if len(explored) >= 3:
        st.session_state[f"quantify_done_{workload_key}"] = True
        st.success("You've quantified enough candidates to move on to choosing one.")


def _render_choose(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ✅ Phase 6 - Choose and Justify")
    key = f"{_NAMESPACE}_{instance_id}_choose"
    workload_key = config.get("workload", "branch_heavy")
    if not st.session_state.get(f"quantify_done_{workload_key}"):
        st.warning("Quantify at least 3 candidates in the previous step before choosing.")
        return
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick the ONE candidate you'd actually deploy for this workload.",
            why="This is the real engineering decision the whole capstone has been building toward - based on numbers you calculated yourself, not a hint.",
        )
    st.session_state[key] = True

    explored = st.session_state.get(f"explored_{workload_key}", set())
    pick = st.radio("Final choice for this workload:", list(CANDIDATES.keys()), format_func=lambda c: f"{c}: {CANDIDATES[c]['label']}", index=None, key=f"{key}_pick")
    if pick is not None and pick not in explored:
        st.warning(f"Quantify candidate {pick} in the previous step before choosing it - go back and pick it from the dropdown there first.")
    elif pick is not None and st.button("Submit choice", key=f"{key}_submit"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        best, best_speedup = _real_best(workload_key)
        p = WORKLOADS[workload_key]
        base_result = compute_workload_performance(p)
        chosen_result = compute_workload_performance(CANDIDATES[pick]["apply"](p))
        chosen_speedup = compute_workload_speedup(base_result, chosen_result)
        st.session_state[f"choice_{workload_key}"] = {"pick": pick, "speedup": chosen_speedup, "best": best, "best_speedup": best_speedup}
        if pick == best:
            guidance_panel.render_success(f"Correct - candidate {pick} gives the best real speedup for this workload ({chosen_speedup:.3f}×).")
        else:
            guidance_panel.render_think_again(f"Candidate {pick} gives {chosen_speedup:.3f}×; candidate {best} actually does better here, at {best_speedup:.3f}×.")


def _render_workload_switch(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 Phase 7 - A Different Workload, the Same Machine's Design Choices")
    key = f"{_NAMESPACE}_{instance_id}_switch"
    workload_key = config.get("workload", "memory_heavy")
    p = WORKLOADS[workload_key]
    base_result = compute_workload_performance(p)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"{_WORKLOAD_LABELS[workload_key]} has a genuinely different profile. Quantify a few candidates again, then pick your best choice for THIS workload.",
            why="An optimization that won for the last workload is not guaranteed to win here - verify with real numbers, don't assume.",
        )
    st.session_state[key] = True

    st.markdown(_render_bar_html(p["base_cpi"], base_result["branch_contribution"], base_result["memory_contribution"], 0.0, base_result["effective_cpi"]), unsafe_allow_html=True)

    explored_key = f"{key}_explored"
    explored = st.session_state.setdefault(explored_key, set())
    choice = st.selectbox("Quantify a candidate", list(CANDIDATES.keys()), format_func=lambda c: f"{c}: {CANDIDATES[c]['label']}", key=f"{key}_pick", index=None, placeholder="Choose a candidate")
    if choice is not None:
        explored.add(choice)
        new_result = compute_workload_performance(CANDIDATES[choice]["apply"](p))
        sp = compute_workload_speedup(base_result, new_result)
        st.code(f"Candidate {choice}: speedup = {sp:.3f}×", language=None)

    if len(explored) >= 2:
        final = st.radio("Best choice for THIS workload:", list(CANDIDATES.keys()), format_func=lambda c: f"{c}: {CANDIDATES[c]['label']}", index=None, key=f"{key}_final")
        if final is not None and final not in explored:
            st.warning(f"Quantify candidate {final} above before choosing it.")
        elif final is not None and st.button("Submit", key=f"{key}_submit"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            best, best_speedup = _real_best(workload_key)
            chosen_speedup = compute_workload_speedup(base_result, compute_workload_performance(CANDIDATES[final]["apply"](p)))
            st.session_state[f"choice_{workload_key}"] = {"pick": final, "speedup": chosen_speedup, "best": best, "best_speedup": best_speedup}
            prev_workload = "branch_heavy" if workload_key != "branch_heavy" else "memory_heavy"
            prev_best = st.session_state.get(f"choice_{prev_workload}", {}).get("best")
            if final == best:
                extra = f" Notice: the best choice here ({best}) differs from the previous workload's best ({prev_best})." if prev_best and prev_best != best else ""
                guidance_panel.render_success(f"Correct - candidate {final} wins here ({chosen_speedup:.3f}×).{extra}")
            else:
                guidance_panel.render_think_again(f"Candidate {final} gives {chosen_speedup:.3f}×; candidate {best} does better here ({best_speedup:.3f}×).")


def _render_misleading_claim(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚩 Phase 8 - Test the Claim")
    key = f"{_NAMESPACE}_{instance_id}_claim"
    base = config.get("claim_base", dict(
        instruction_count=1e9, base_cpi=1.0, clock_rate_hz=3.0e9,
        branch_frequency=0.20, misprediction_rate=0.15, misprediction_penalty=8,
        mem_instruction_fraction=0.25, miss_rate=0.05, miss_penalty_cycles=40,
    ))
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Claim: 'We increased clock rate by 30%, so the CPU is 30% faster.' The redesign also needed a deeper pipeline, "
            "which raised base CPI by 22%. Test the claim with the real numbers before accepting it.",
            why="A clock-rate change never travels alone in a real redesign - the model must recompute the WHOLE chain.",
        )
    st.session_state[key] = True
    st.markdown(f"**Claim:** clock rate +30%, base CPI +22% (both from the same redesign)")
    guess = st.radio("Is the claim (\"30% faster\") accurate?", ["Yes, it's exactly 30% faster", "No - the real speedup is different"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Test it", key=f"{key}_test"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if st.session_state.get(f"{key}_revealed"):
        new = dict(base); new["clock_rate_hz"] *= 1.30; new["base_cpi"] *= 1.22
        r_base, r_new = compute_workload_performance(base), compute_workload_performance(new)
        sp = compute_workload_speedup(r_base, r_new)
        st.code(f"Baseline CPU time = {r_base['cpu_time']*1e3:.2f} ms\nNew CPU time = {r_new['cpu_time']*1e3:.2f} ms\nActual speedup = {sp:.3f}× (claimed: 1.30×)", language=None)
        actual = "No - the real speedup is different" if abs(sp - 1.30) > 0.01 else "Yes, it's exactly 30% faster"
        if guess == actual:
            guidance_panel.render_success(f"Correct - the real speedup is {sp:.3f}×, not 1.30×.")
        else:
            guidance_panel.render_think_again(f"The real speedup is {sp:.3f}×, not the claimed 1.30×.")
        guidance_panel.render_explanation("A clock-rate increase raises CPU time's denominator, but the accompanying CPI increase raises its numerator - the two must be combined through the full CPU-time equation, never taken as independent, addable percentages.")


def _render_final_report(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📋 Phase 9 - Final Performance Report")
    any_choice = False
    for wkey, wlabel in _WORKLOAD_LABELS.items():
        choice = st.session_state.get(f"choice_{wkey}")
        if not choice:
            continue
        any_choice = True
        base_result = st.session_state.get(f"baseline_{wkey}") or compute_workload_performance(WORKLOADS[wkey])
        st.markdown(f"**{wlabel}**")
        st.code(
            f"Baseline CPU time: {base_result['cpu_time']*1e3:.2f} ms\n"
            f"Chosen optimization: {choice['pick']} - {CANDIDATES[choice['pick']]['label']}\n"
            f"Resulting speedup: {choice['speedup']:.3f}×\n"
            f"Best available: {choice['best']} at {choice['best_speedup']:.3f}× "
            f"({'matched' if choice['pick'] == choice['best'] else 'not matched'})",
            language=None,
        )
    if not any_choice:
        st.info("Complete the earlier phases (choose an optimization for at least one workload) to generate your report.")
    else:
        guidance_panel.render_explanation(
            "This report was assembled from YOUR OWN choices and their real, recomputed speedups this session - not a "
            "template. Performance engineering is exactly this cycle: measure, diagnose, choose, quantify, verify - "
            "then repeat for the next workload, because the best answer is never fixed in advance."
        )
        st.divider()
        if st.button("I've reviewed my performance report", key=f"{_NAMESPACE}_{instance_id}_ack"):
            st.session_state[f"{_NAMESPACE}_{instance_id}_acked"] = True
        if st.session_state.get(f"{_NAMESPACE}_{instance_id}_acked"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Reviewed.")
