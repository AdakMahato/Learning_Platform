"""CPU Equation Lab: the Arc 9 engine for Experience 9.2.

    derivation       - derive CPU Time = IC x CPI x Cycle Time from first
                        principles, one real step at a time (never
                        presented pre-assembled).
    variable_change   - four genuine "what happens if..." predictions:
                        IC doubles, CPI drops, clock rate doubles, and the
                        required trap - clock rate up AND CPI up together.
    tradeoff_example  - a realistic OLD vs. NEW design changing all three
                        terms at once; predict, then verify by calculation.

    Arc 9 experience 9.2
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
    compute_cpu_time_from_clock_rate, cycle_time_from_clock_rate, compute_total_cycles, compute_speedup,
)

_NAMESPACE = "cpueq"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "derivation")
    renderer = {
        "derivation": _render_derivation,
        "variable_change": _render_variable_change,
        "tradeoff_example": _render_tradeoff,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown cpu_equation_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_derivation(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧩 What Exactly Is CPU Time Made Of?")
    key = f"{_NAMESPACE}_{instance_id}_deriv"
    ic = config.get("instruction_count", 1_000_000)
    cpi = config.get("cpi", 1.2)
    ghz = config.get("clock_ghz", 3.0)

    st.markdown(f"**A program executes {ic:,} instructions, on a machine with CPI = {cpi} at {ghz} GHz.**")

    # --- Checkpoint A: total cycles (gates Step 1's reveal) ---
    st.markdown("**Step 1 - how many total clock cycles does the whole program need?**")
    guess_a = st.radio(
        "Predict the relationship BEFORE it's revealed:", ["Total Cycles = Instruction Count + CPI",
        "Total Cycles = Instruction Count × CPI", "Total Cycles = Instruction Count / CPI"],
        index=None, key=f"{key}_qa",
    )
    if guess_a is not None and st.button("Reveal Step 1", key=f"{key}_reveal_a"):
        st.session_state[f"{key}_a_revealed"] = True
        st.session_state[f"{key}_a_guess"] = guess_a
        st.rerun()

    a_revealed = st.session_state.get(f"{key}_a_revealed", False)
    if a_revealed:
        correct_a = "Total Cycles = Instruction Count × CPI"
        if st.session_state.get(f"{key}_a_guess") == correct_a:
            guidance_panel.render_success("Correct - each instruction needs, on average, CPI cycles, so the whole program needs Instruction Count × CPI cycles.")
        else:
            guidance_panel.render_think_again("Each instruction needs, on average, CPI cycles - so the whole program needs Instruction Count × CPI cycles, not + or /.")
        st.code(f"Total Cycles = Instruction Count × CPI = {ic:,} × {cpi} = {compute_total_cycles(ic, cpi):,.0f}", language=None)

    # --- Checkpoint B: cycle time (gates Step 2's reveal) ---
    if a_revealed:
        st.divider()
        st.markdown("**Step 2 - how long does ONE cycle actually last?**")
        guess_b = st.radio(
            "Which relationship is correct?", ["Cycle Time = Clock Rate", "Cycle Time = 1 / Clock Rate", "Cycle Time = Clock Rate²"],
            index=None, key=f"{key}_qb",
        )
        if guess_b is not None and st.button("Reveal Step 2", key=f"{key}_reveal_b"):
            st.session_state[f"{key}_b_revealed"] = True
            st.session_state[f"{key}_b_guess"] = guess_b
            st.rerun()

    b_revealed = st.session_state.get(f"{key}_b_revealed", False)
    cycle_time = cycle_time_from_clock_rate(ghz * 1e9)
    if b_revealed:
        correct_b = "Cycle Time = 1 / Clock Rate"
        if st.session_state.get(f"{key}_b_guess") == correct_b:
            guidance_panel.render_success("Correct - clock rate is cycles per second, so cycle time (seconds per cycle) is its reciprocal.")
        else:
            guidance_panel.render_think_again("Clock rate is cycles per second; cycle time is its RECIPROCAL, 1 / Clock Rate - not the rate itself or its square.")
        st.code(f"Cycle Time = 1 / Clock Rate = 1 / ({ghz}×10⁹ Hz) = {cycle_time*1e9:.4f} ns", language=None)

    # --- Step 3: combine (no new checkpoint - two genuine ones already given) ---
    if b_revealed:
        st.divider()
        st.markdown("**Step 3 - combine: total cycles × time per cycle = total time**")
        if st.button("Combine into CPU Time", key=f"{key}_combine"):
            st.session_state[f"{key}_combined"] = True
            st.rerun()

    if st.session_state.get(f"{key}_combined"):
        cpu_time = compute_cpu_time_from_clock_rate(ic, cpi, ghz * 1e9)
        st.code(
            f"CPU Time = Total Cycles × Cycle Time = {compute_total_cycles(ic, cpi):,.0f} × {cycle_time*1e9:.4f} ns "
            f"= {cpu_time*1e3:.4f} ms",
            language=None,
        )
        st.markdown("**Therefore, the CPU Performance Equation:**")
        st.code("CPU Time = Instruction Count × CPI × Cycle Time  =  (Instruction Count × CPI) / Clock Rate", language=None)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.divider()
        guidance_panel.render_explanation(
            "Every term is physical: Instruction Count is how much WORK the program is (workload-dependent, not "
            "hardware-dependent alone). CPI is how many cycles the hardware needs per instruction ON AVERAGE for this "
            "workload. Cycle Time is how long one hardware clock tick lasts. None of the three is optional, and none "
            "alone determines CPU time."
        )


def _render_variable_change(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔬 What Happens If...?")
    key = f"{_NAMESPACE}_{instance_id}_varchange"
    ic = config.get("instruction_count", 1_000_000)
    cpi = config.get("cpi", 1.2)
    ghz = config.get("clock_ghz", 3.0)
    base_time = compute_cpu_time_from_clock_rate(ic, cpi, ghz * 1e9)
    st.markdown(f"**Baseline:** IC = {ic:,}, CPI = {cpi}, clock = {ghz} GHz -> CPU Time = {base_time*1e3:.4f} ms")

    scenarios = [
        ("ic_doubles", "IC doubles (same CPI, same clock)", dict(ic=ic*2, cpi=cpi, ghz=ghz),
         "Doubling instruction count exactly doubles CPU time - twice the work, same rate of doing it."),
        ("cpi_drops", "CPI drops to half (same IC, same clock)", dict(ic=ic, cpi=cpi/2, ghz=ghz),
         "Halving CPI exactly halves CPU time - the same instructions now cost half as many cycles each."),
        ("clock_doubles", "Clock rate doubles (same IC, same CPI)", dict(ic=ic, cpi=cpi, ghz=ghz*2),
         "Doubling clock rate exactly halves CPU time - each cycle is half as long, and the same number of cycles run in half the time."),
        ("clock_and_cpi_up", "Clock rate increases 50% AND CPI increases 50% together", dict(ic=ic, cpi=cpi*1.5, ghz=ghz*1.5),
         "The two changes cancel exactly in this case (both ×1.5, one in the numerator's CPI, one in the denominator's clock rate) - CPU time is UNCHANGED, even though the clock rate genuinely went up."),
    ]

    for skey, question, params, _explain in scenarios:
        st.markdown(f"**{question}**")
        guess = st.radio("Predict what happens to CPU time:", ["Increases", "Decreases", "Stays the same"],
                          index=None, key=f"{key}_{skey}_guess", horizontal=True)
        if guess is not None:
            new_time = compute_cpu_time_from_clock_rate(params["ic"], params["cpi"], params["ghz"] * 1e9)
            ratio = new_time / base_time
            actual = "Increases" if ratio > 1.0001 else ("Decreases" if ratio < 0.9999 else "Stays the same")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            if guess == actual:
                guidance_panel.render_success(f"Correct - new CPU Time = {new_time*1e3:.4f} ms ({actual.lower()}, ×{ratio:.2f}).")
            else:
                guidance_panel.render_think_again(f"You predicted '{guess}'; new CPU Time = {new_time*1e3:.4f} ms - it actually {actual.lower()}.")
            st.caption(_explain)
        st.divider()

    guidance_panel.render_explanation(
        "The last case is the one real architects must never forget: raising clock rate is NOT automatically a win if "
        "it comes bundled with a CPI increase (e.g. a deeper, more error-prone pipeline). Only the PRODUCT of CPI and "
        "cycle time (equivalently, CPI / clock rate) determines the cycles-to-time conversion - each term alone proves nothing."
    )


def _render_tradeoff(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ Did the New Design Actually Get Faster?")
    key = f"{_NAMESPACE}_{instance_id}_tradeoff"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A real architectural change rarely moves just one term. Predict whether this redesign is actually faster "
            "before calculating.",
            why="IC, CPI, and clock rate can all move at once in a real redesign - only the combined CPU time tells you who really won.",
        )
    st.session_state[key] = True

    old = config.get("old", {"ic": 1.0e9, "cpi": 1.2, "ghz": 3.0})
    new = config.get("new", {"ic": 1.05e9, "cpi": 1.0, "ghz": 3.2})
    st.markdown(f"**OLD design:** IC = {old['ic']:,.0f}, CPI = {old['cpi']}, clock = {old['ghz']} GHz")
    st.markdown(f"**NEW design:** IC = {new['ic']:,.0f}, CPI = {new['cpi']}, clock = {new['ghz']} GHz")

    guess = st.radio("Did the new design actually become faster?", ["Yes, faster", "No, actually slower", "No real change"],
                      index=None, key=f"{key}_guess")
    if guess is not None and st.button("Calculate both", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        t_old = compute_cpu_time_from_clock_rate(old["ic"], old["cpi"], old["ghz"] * 1e9)
        t_new = compute_cpu_time_from_clock_rate(new["ic"], new["cpi"], new["ghz"] * 1e9)
        sp = compute_speedup(t_old, t_new)
        st.code(
            f"OLD CPU Time = {old['ic']:,.0f} × {old['cpi']} / ({old['ghz']}×10⁹) = {t_old*1e3:.4f} ms\n"
            f"NEW CPU Time = {new['ic']:,.0f} × {new['cpi']} / ({new['ghz']}×10⁹) = {t_new*1e3:.4f} ms\n"
            f"Speedup = OLD / NEW = {sp:.3f}×",
            language=None,
        )
        actual = "Yes, faster" if sp > 1.001 else ("No, actually slower" if sp < 0.999 else "No real change")
        if guess == actual:
            guidance_panel.render_success(f"Correct - {actual.lower()}, at {sp:.2f}×.")
        else:
            guidance_panel.render_think_again(f"You predicted '{guess}'; the real result is '{actual}' ({sp:.2f}×).")
        guidance_panel.render_explanation(
            f"IC went UP slightly ({new['ic']/old['ic']:.2%} of old), CPI went DOWN, and clock rate went UP - three "
            "simultaneous changes, two favorable and one unfavorable to raw cycle count. Only computing the full CPU "
            "Time settles it; eyeballing any single term would not have been reliable here."
        )
