"""Amdahl Lab: the Arc 9 engine for Experience 9.7 (and the "Amdahl
Explorer" Sandbox tool).

    failed_optimization    - a 90%-memory / 10%-other workload; propose a
                              10x arithmetic speedup and predict the
                              WHOLE-program speedup before any formula is
                              shown - creates the actual need for Amdahl's
                              Law.
    derivation              - derive Overall Speedup = 1 / ((1-f) + f/s)
                              from first principles, one real step at a
                              time.
    worked_example          - f=0.40, s=5, full Givens -> Interpretation.
    infinite_limit_slider   - a live f slider showing the speedup ceiling
                              1/(1-f) as s -> infinity, building
                              diminishing-returns intuition from real
                              recomputation, not a static picture.
    time_vs_instruction_fraction - blocks "20% of instructions = 20% of
                              execution time" with a concrete
                              disproportionate-cost counterexample.
    multi_variable_tradeoff - a change that helps one CPI term while
                              slightly hurting another; predict, then
                              verify via the full CPU-time chain, not
                              Amdahl in isolation.

    Arc 9 experience 9.7 (+ Sandbox "Amdahl Explorer")
          v
    components.computer_architecture.performance_model
          v
    Streamlit rendering
"""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.performance_model import (
    compute_amdahl_speedup, compute_amdahl_max_speedup, compute_workload_performance, compute_workload_speedup,
)

_NAMESPACE = "amdahl"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "derivation")
    renderer = {
        "failed_optimization": _render_failed_optimization,
        "derivation": _render_derivation,
        "worked_example": _render_worked_example,
        "infinite_limit_slider": _render_slider,
        "time_vs_instruction_fraction": _render_fraction_misconception,
        "multi_variable_tradeoff": _render_multi_variable,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown amdahl_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_failed_optimization(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🐢 Make the Arithmetic Unit 10× Faster - How Much Faster Is the Whole Program?")
    key = f"{_NAMESPACE}_{instance_id}_failed"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A workload spends 90% of its time in memory access, 10% in everything else (including arithmetic). "
            "Someone proposes making the arithmetic unit 10× faster. Predict the resulting WHOLE-PROGRAM speedup, "
            "before any formula is shown.",
            why="This is exactly the situation that makes Amdahl's Law necessary - a real, dramatic-sounding local improvement.",
        )
    st.session_state[key] = True

    f = config.get("improved_fraction", 0.10)
    s = config.get("improvement_factor", 10.0)
    st.markdown(f"**Given:** {f:.0%} of execution time is the part being sped up, by a factor of {s:.0f}×")
    guess = st.number_input("Predict the overall program speedup", min_value=0.0, value=0.0, step=0.1, key=f"{key}_guess")
    if st.button("Reveal the real result", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        speedup = compute_amdahl_speedup(f, s)
        st.code(f"Overall speedup = 1 / ((1 - {f}) + {f}/{s:.0f}) = 1 / {(1-f) + f/s:.4f} = {speedup:.3f}×", language=None)
        if abs(guess - speedup) < 0.05:
            guidance_panel.render_success(f"Correct: only {speedup:.2f}×, nowhere near {s:.0f}×.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}×; the real overall speedup is only {speedup:.2f}×.")
        guidance_panel.render_explanation(
            f"A 10× faster arithmetic unit barely moved the needle, because arithmetic was only {f:.0%} of the "
            "original time to begin with - the other 90% (memory access) is completely untouched and still takes just "
            "as long as before. This is exactly the gap Amdahl's Law exists to quantify precisely."
        )


def _render_derivation(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📐 Deriving Amdahl's Law")
    key = f"{_NAMESPACE}_{instance_id}_deriv"

    st.markdown("**Start: normalize the original execution time to exactly 1. A fraction `f` of it will be improved.**")
    st.code("original time = 1\nimproved fraction = f   (fraction of ORIGINAL TIME affected)", language=None)

    # --- Checkpoint A: unchanged fraction ---
    guess_a = st.radio(
        "If f of the execution time can be improved, what fraction is left completely UNCHANGED?",
        ["f", "1 - f", "f / s"], index=None, key=f"{key}_qa",
    )
    if guess_a is not None and st.button("Reveal", key=f"{key}_reveal_a"):
        st.session_state[f"{key}_a_revealed"] = True
        st.session_state[f"{key}_a_guess"] = guess_a
        st.rerun()

    a_revealed = st.session_state.get(f"{key}_a_revealed", False)
    if a_revealed:
        if st.session_state.get(f"{key}_a_guess") == "1 - f":
            guidance_panel.render_success("Correct - if f of the time is improved, exactly 1 - f is left untouched, by definition.")
        else:
            guidance_panel.render_think_again("The improved and unchanged fractions must add up to the whole (1) - so the unchanged fraction is 1 - f, not f or f/s.")
        st.code("unchanged fraction = 1 - f", language=None)

    # --- Checkpoint B: improved portion's new time ---
    if a_revealed:
        st.divider()
        st.markdown("**The improved portion is `f` of the ORIGINAL time. After a speedup of `s`, what fraction of the ORIGINAL time does it now take?**")
        guess_b = st.radio("Predict:", ["f × s", "f / s", "1 - f"], index=None, key=f"{key}_qb")
        if guess_b is not None and st.button("Reveal", key=f"{key}_reveal_b"):
            st.session_state[f"{key}_b_revealed"] = True
            st.session_state[f"{key}_b_guess"] = guess_b
            st.rerun()

    b_revealed = st.session_state.get(f"{key}_b_revealed", False)
    if b_revealed:
        if st.session_state.get(f"{key}_b_guess") == "f / s":
            guidance_panel.render_success("Correct - a portion that used to take f, now s times faster, takes f/s.")
        else:
            guidance_panel.render_think_again("A speedup of s means DIVIDING the old time by s - the improved portion's new time is f/s, not f×s (which would mean it got SLOWER) or 1-f (that's the other, unchanged portion).")
        st.code("improved portion's new time = f / s", language=None)

    # --- Combine (no new checkpoint - two genuine ones already given) ---
    if b_revealed:
        st.divider()
        st.markdown("**The unchanged portion is untouched, and the improved portion now takes f/s - combine them into the new TOTAL time:**")
        if st.button("Combine into new total time", key=f"{key}_combine"):
            st.session_state[f"{key}_combined"] = True
            st.rerun()

    combined = st.session_state.get(f"{key}_combined", False)
    if combined:
        st.code("new time = (1 - f) + f/s", language=None)

    # --- Checkpoint C: a concrete numerical connection before the final formula ---
    if combined:
        st.divider()
        st.markdown("**Concretely: f = 0.4, s = 5. What is the new execution time, relative to the original (= 1)?**")
        guess_c = st.radio("Predict:", ["0.68", "1.40", "2.00", "5.00"], index=None, key=f"{key}_qc")
        if guess_c is not None and st.button("Reveal the final law", key=f"{key}_reveal_c"):
            st.session_state[f"{key}_c_revealed"] = True
            st.session_state[f"{key}_c_guess"] = guess_c
            st.rerun()

    if st.session_state.get(f"{key}_c_revealed"):
        new_time_check = (1 - 0.4) + 0.4 / 5
        if st.session_state.get(f"{key}_c_guess") == "0.68":
            guidance_panel.render_success(f"Correct - new time = (1 - 0.4) + 0.4/5 = 0.6 + 0.08 = {new_time_check:.2f}.")
        else:
            guidance_panel.render_think_again(f"new time = (1 - 0.4) + 0.4/5 = 0.6 + 0.08 = {new_time_check:.2f}, not {st.session_state.get(f'{key}_c_guess')}.")
        st.markdown("**And speedup is always old time / new time - with old time = 1:**")
        st.code("Overall Speedup = 1 / ((1 - f) + f/s)", language=None)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.divider()
        guidance_panel.render_explanation(
            "Nothing here was pulled from memory as a formula to substitute into - every piece is derived: the "
            "unchanged fraction is untouched by definition, and the improved fraction's new time is exactly its old "
            "time divided by how much faster it became."
        )


def _render_worked_example(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Worked Example: f = 0.40, s = 5")
    key = f"{_NAMESPACE}_{instance_id}_worked"
    f, s = config.get("improved_fraction", 0.40), config.get("improvement_factor", 5.0)
    if key not in st.session_state:
        guidance_panel.render_task_intro(f"40% of execution time is sped up 5×. Predict the overall speedup before revealing.",
                                          why="This concrete pair of numbers is the standard textbook check - work it by hand, then verify.")
    st.session_state[key] = True

    guess = st.number_input("Predict the overall speedup", min_value=0.0, value=0.0, step=0.05, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if st.session_state.get(f"{key}_revealed"):
        new_time = (1 - f) + f / s
        speedup = compute_amdahl_speedup(f, s)
        st.markdown("**Formula:** Overall Speedup = 1 / ((1 - f) + f/s)")
        st.markdown(f"**Symbols:** f = improved fraction = {f}, s = improvement factor = {s}")
        st.code(
            f"New time = (1 - {f}) + {f}/{s} = {1-f} + {f/s} = {new_time:.2f}\n"
            f"Speedup = 1 / {new_time:.2f} = {speedup:.3f}×",
            language=None,
        )
        if abs(guess - speedup) < 0.02:
            guidance_panel.render_success(f"Correct: {speedup:.2f}×.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}×; the real speedup is {speedup:.2f}×.")
        st.markdown(f"**Interpretation:** a 5× faster component only made the WHOLE program run in about {new_time:.0%} of its original time - roughly {speedup:.2f}× faster overall, NOT 5× faster overall.")


def _render_slider(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ♾️ The Speedup Ceiling")
    key = f"{_NAMESPACE}_{instance_id}_slider"
    f = st.slider("Improved fraction f", 0.0, 0.99, config.get("improved_fraction", 0.5), 0.01, key=f"{key}_f")
    if f != config.get("improved_fraction", 0.5):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    max_speedup = compute_amdahl_max_speedup(f)
    st.metric("Maximum possible speedup as s → ∞", f"{max_speedup:.2f}×")
    st.markdown("**As the improvement factor s grows without bound, speedup approaches `1 / (1 - f)` - never beyond it.**")
    for s_demo in (2, 10, 100, 1000):
        st.code(f"s = {s_demo:>4}: speedup = {compute_amdahl_speedup(f, float(s_demo)):.3f}×", language=None)
    st.code(f"s -> infinity: speedup -> {max_speedup:.3f}×  (the ceiling, driven entirely by f)", language=None)
    guidance_panel.render_explanation(
        f"With f = {f:.0%}, no improvement to that portion - however extreme - can ever push the whole program faster "
        f"than {max_speedup:.2f}×, because the other {1-f:.0%} of the time is never touched at all. A larger improved "
        "fraction raises the ceiling; a larger improvement FACTOR alone cannot."
    )


def _render_fraction_misconception(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚠️ 20% of Instructions ≠ 20% of Time")
    key = f"{_NAMESPACE}_{instance_id}_fracmisc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A workload's multiply/divide instructions are only 20% of all instructions executed, but each one takes "
            "far longer than a simple ADD. Predict what fraction of TOTAL execution TIME they actually occupy.",
            why="Amdahl's f is a fraction of TIME, never a fraction of instruction count - the two can differ enormously.",
        )
    st.session_state[key] = True

    total_instr = config.get("total_instructions", 1000)
    pct_mul = config.get("pct_multiply_divide", 0.20)
    cycles_simple = config.get("cycles_simple", 1)
    cycles_muldiv = config.get("cycles_muldiv", 20)

    n_mul = total_instr * pct_mul
    n_simple = total_instr - n_mul
    time_mul = n_mul * cycles_muldiv
    time_simple = n_simple * cycles_simple
    total_time = time_mul + time_simple
    real_fraction = time_mul / total_time

    guess = st.number_input("Predict the multiply/divide instructions' share of TOTAL execution TIME (0-1)", min_value=0.0, max_value=1.0, value=0.20, step=0.01, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        st.code(
            f"{total_instr} instructions total: {n_mul:.0f} multiply/divide ({pct_mul:.0%} of INSTRUCTION COUNT), "
            f"{n_simple:.0f} simple ({1-pct_mul:.0%})\n"
            f"Time: multiply/divide = {n_mul:.0f} × {cycles_muldiv} cyc = {time_mul:.0f} cyc; "
            f"simple = {n_simple:.0f} × {cycles_simple} cyc = {time_simple:.0f} cyc\n"
            f"Multiply/divide's share of TOTAL TIME = {time_mul:.0f} / {total_time:.0f} = {real_fraction:.1%}",
            language=None,
        )
        if abs(guess - real_fraction) < 0.02:
            guidance_panel.render_success(f"Correct: {real_fraction:.0%} of TIME, even though it's only {pct_mul:.0%} of INSTRUCTIONS.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess:.0%}; the real time fraction is {real_fraction:.0%} - far more than the {pct_mul:.0%} instruction-count share.")
        guidance_panel.render_explanation(
            "The 20% of instructions that are multiply/divide cost 20 cycles each, vs. 1 cycle for everything else - "
            f"so despite being a minority of instructions, they dominate execution TIME ({real_fraction:.0%}). Amdahl's "
            "f must always be measured this way - as a time fraction, never assumed equal to an instruction-count fraction."
        )


def _render_multi_variable(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 One Change, Two Effects - Still Worth It?")
    key = f"{_NAMESPACE}_{instance_id}_multivar"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A better branch predictor lowers the branch CPI contribution - but the extra prediction logic also makes "
            "the clock cycle very slightly longer. Predict whether the change is STILL worthwhile, before computing "
            "through the full CPU-time chain.",
            why="A single-variable Amdahl calculation on just the branch term would miss the cycle-time cost entirely - only the full IC × CPI × cycle-time chain settles it.",
        )
    st.session_state[key] = True

    base_params = config.get("base_params", dict(
        instruction_count=1_000_000_000, base_cpi=1.0, clock_rate_hz=3.0e9,
        branch_frequency=0.20, misprediction_rate=0.20, misprediction_penalty=6,
        mem_instruction_fraction=0.30, miss_rate=0.05, miss_penalty_cycles=40,
    ))
    new_params = dict(base_params)
    new_params["misprediction_rate"] = config.get("improved_misprediction_rate", 0.05)
    new_params["clock_rate_hz"] = base_params["clock_rate_hz"] * config.get("clock_rate_penalty_factor", 0.98)

    guess = st.radio("Is the new predictor still worthwhile overall?", ["Yes, still an overall win", "No, the cycle-time cost cancels it out"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Compute the full chain", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        base_result = compute_workload_performance(base_params)
        new_result = compute_workload_performance(new_params)
        speedup = compute_workload_speedup(base_result, new_result)
        st.code(
            f"Baseline: branch contribution = {base_result['branch_contribution']:.3f}, effective CPI = {base_result['effective_cpi']:.3f}, "
            f"CPU time = {base_result['cpu_time']*1e3:.3f} ms\n"
            f"New:      branch contribution = {new_result['branch_contribution']:.3f}, effective CPI = {new_result['effective_cpi']:.3f}, "
            f"CPU time = {new_result['cpu_time']*1e3:.3f} ms (clock rate reduced {(1-config.get('clock_rate_penalty_factor', 0.98)):.0%})\n"
            f"Speedup = {speedup:.3f}×",
            language=None,
        )
        actual = "Yes, still an overall win" if speedup > 1.0 else "No, the cycle-time cost cancels it out"
        if guess == actual:
            guidance_panel.render_success(f"Correct - {actual.lower()} ({speedup:.3f}×).")
        else:
            guidance_panel.render_think_again(f"The real result is '{actual}' ({speedup:.3f}×).")
        guidance_panel.render_explanation(
            "Improving one CPI contribution while quietly worsening cycle time means you must return to the FULL "
            "CPU-time equation - IC × CPI × cycle time - rather than judging the branch term in isolation. A change "
            "that looks purely beneficial in one dimension can still lose (or barely win) once every term is included."
        )
