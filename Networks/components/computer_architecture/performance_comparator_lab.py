"""Performance Comparator Lab: the Arc 9 engine for Experience 9.1 (and the
"Performance Comparator" Sandbox tool).

    two_machines_predict - two machines with deliberately non-obvious
                            specs (higher GHz vs. lower CPI); predict the
                            winner on a real workload BEFORE any number is
                            revealed, then work the full CPU-time
                            calculation, then confront the "higher GHz
                            always wins" misconception directly.
    workload_dependence   - the SAME two machines, a DIFFERENT workload
                             (different CPI per machine, since the mix of
                             instructions executed changed) - the ranking
                             can flip. Performance is not a fixed property
                             printed on either machine.
    free_explore          - Sandbox mode: two freely configurable
                             machines (IC/CPI/clock rate each), always
                             recomputed from performance_model, no
                             prediction gate (exploratory, not guided).

    Arc 9 experience 9.1 (+ Sandbox "Performance Comparator")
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
    compute_cpu_time_from_clock_rate, cycle_time_from_clock_rate, compute_total_cycles,
)

_NAMESPACE = "perfcompare"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "two_machines_predict")
    renderer = {
        "two_machines_predict": _render_two_machines,
        "workload_dependence": _render_workload_dependence,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown performance_comparator_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _machine_row(label: str, clock_ghz: float, cpi: float, ic: float) -> dict[str, Any]:
    clock_hz = clock_ghz * 1e9
    cycle_time = cycle_time_from_clock_rate(clock_hz)
    total_cycles = compute_total_cycles(ic, cpi)
    cpu_time = compute_cpu_time_from_clock_rate(ic, cpi, clock_hz)
    return {"label": label, "clock_ghz": clock_ghz, "cpi": cpi, "ic": ic,
            "cycle_time_ns": cycle_time * 1e9, "total_cycles": total_cycles, "cpu_time_s": cpu_time}


def _render_two_machines(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏁 Which Machine Actually Finishes First?")
    key = f"{_NAMESPACE}_{instance_id}_two"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Machine A: 3.5 GHz, CPI = 2.0. Machine B: 2.8 GHz, CPI = 1.0. Both run the SAME workload of "
            f"{int(config.get('instruction_count', 2_000_000_000)):,} instructions. Predict which one finishes first - "
            "before any number is calculated.",
            why="A clock-rate number alone tells you nothing about how much WORK each cycle actually accomplishes.",
        )
    st.session_state[key] = True

    ic = config.get("instruction_count", 2_000_000_000)
    a_ghz = config.get("machine_a_ghz", 3.5)
    a_cpi = config.get("machine_a_cpi", 2.0)
    b_ghz = config.get("machine_b_ghz", 2.8)
    b_cpi = config.get("machine_b_cpi", 1.0)

    c1, c2 = st.columns(2)
    c1.metric("Machine A", f"{a_ghz} GHz", f"CPI = {a_cpi}")
    c2.metric("Machine B", f"{b_ghz} GHz", f"CPI = {b_cpi}")

    guess = st.radio("Which machine finishes this workload first?", ["Machine A (higher GHz)", "Machine B (lower GHz)", "They tie"],
                      index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal the real calculation", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        a = _machine_row("A", a_ghz, a_cpi, ic)
        b = _machine_row("B", b_ghz, b_cpi, ic)
        st.markdown("**Givens:** instruction count (same workload on both), clock rate, CPI, for each machine")
        st.markdown("**Asked:** CPU Time for each machine — `CPU Time = IC × CPI × Cycle Time`, `Cycle Time = 1 / Clock Rate`")
        for m in (a, b):
            st.code(
                f"Machine {m['label']}: Cycle Time = 1 / {m['clock_ghz']}e9 Hz = {m['cycle_time_ns']:.3f} ns\n"
                f"Total Cycles = {ic:,} × {m['cpi']} = {m['total_cycles']:,.0f}\n"
                f"CPU Time = {m['total_cycles']:,.0f} × {m['cycle_time_ns']:.3f} ns = {m['cpu_time_s']:.4f} s",
                language=None,
            )
        winner = "A" if a["cpu_time_s"] < b["cpu_time_s"] else ("B" if b["cpu_time_s"] < a["cpu_time_s"] else "tie")
        winner_label = {"A": "Machine A (higher GHz)", "B": "Machine B (lower GHz)", "tie": "They tie"}[winner]
        if guess == winner_label:
            guidance_panel.render_success(f"Correct - {winner_label} actually finishes first, at {min(a['cpu_time_s'], b['cpu_time_s']):.4f} s.")
        else:
            guidance_panel.render_think_again(
                f"You predicted {guess}; the real winner is {winner_label} "
                f"(A: {a['cpu_time_s']:.4f} s, B: {b['cpu_time_s']:.4f} s)."
            )
        st.divider()
        st.markdown("**The trap, named directly**")
        trap = st.radio("Machine A has the higher GHz rating. Is it necessarily faster?",
                         ["Yes - higher clock rate always wins", "No - it depends on CPI and instruction count too, not clock rate alone"],
                         index=None, key=f"{key}_trap")
        if trap is not None:
            if trap.startswith("No"):
                guidance_panel.render_success(
                    f"Right. Machine A runs {a['total_cycles']/b['total_cycles']:.2f}× as many total cycles as B for this "
                    "workload (its higher CPI more than cancels its clock-rate edge) - CPU time, not GHz, is what actually matters."
                )
            else:
                guidance_panel.render_think_again(
                    f"Machine A's own CPU time here is {a['cpu_time_s']:.4f} s - {'slower' if a['cpu_time_s']>b['cpu_time_s'] else 'faster'} than "
                    f"B's {b['cpu_time_s']:.4f} s, despite the higher GHz. Clock rate is only one of three terms in CPU time."
                )
        guidance_panel.render_explanation(
            "LATENCY is the time for ONE job to finish; THROUGHPUT is how much work completes per unit time. Comparing two "
            "machines' CPU time for one whole program is a latency comparison - and clock rate alone never determines it, "
            "because CPI (how much WORK each cycle actually gets done) can move in the opposite direction just as far."
        )


def _render_workload_dependence(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 Same Two Machines, a Different Program")
    key = f"{_NAMESPACE}_{instance_id}_workload"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Same Machine A (3.5 GHz) and Machine B (2.8 GHz) - but running a DIFFERENT program, whose instruction mix gives "
            "each machine a different CPI than before. Predict the winner again, from scratch.",
            why="Performance isn't a fixed property printed on a CPU box - it depends on what the machine is actually asked to run.",
        )
    st.session_state[key] = True

    ic = config.get("instruction_count", 2_000_000_000)
    a_ghz, b_ghz = config.get("machine_a_ghz", 3.5), config.get("machine_b_ghz", 2.8)
    a_cpi2 = config.get("machine_a_cpi_workload2", 1.0)
    b_cpi2 = config.get("machine_b_cpi_workload2", 1.6)
    st.markdown(f"**New workload's CPI:** Machine A = {a_cpi2}, Machine B = {b_cpi2} (same clock rates as before)")

    guess = st.radio("Which machine finishes THIS workload first?", ["Machine A", "Machine B", "They tie"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        a = _machine_row("A", a_ghz, a_cpi2, ic)
        b = _machine_row("B", b_ghz, b_cpi2, ic)
        st.code(
            f"Machine A: CPU Time = {ic:,} × {a_cpi2} × {a['cycle_time_ns']:.3f} ns = {a['cpu_time_s']:.4f} s\n"
            f"Machine B: CPU Time = {ic:,} × {b_cpi2} × {b['cycle_time_ns']:.3f} ns = {b['cpu_time_s']:.4f} s",
            language=None,
        )
        winner = "Machine A" if a["cpu_time_s"] < b["cpu_time_s"] else "Machine B"
        if guess == winner:
            guidance_panel.render_success(f"Correct - {winner} wins THIS workload.")
        else:
            guidance_panel.render_think_again(f"{winner} actually wins this workload - the ranking flipped from before.")
        guidance_panel.render_explanation(
            "Nothing about either machine's hardware changed between the two comparisons - only the PROGRAM did, and that "
            "alone was enough to change which machine is faster. Performance is a relationship between a machine and a "
            "workload, never a single permanent number stamped on either one."
        )


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Performance Comparator")
    st.caption("Configure two machines freely and compare real CPU time - exploratory, no fixed answer.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Machine 1**")
        ic1 = st.number_input("Instruction count", min_value=1.0, value=float(config.get("ic1", 1_000_000_000)), step=1e8, key=f"{instance_id}_ic1", format="%.0f")
        cpi1 = st.number_input("CPI", min_value=0.01, value=float(config.get("cpi1", 1.0)), step=0.1, key=f"{instance_id}_cpi1")
        ghz1 = st.number_input("Clock rate (GHz)", min_value=0.01, value=float(config.get("ghz1", 3.0)), step=0.1, key=f"{instance_id}_ghz1")
    with c2:
        st.markdown("**Machine 2**")
        ic2 = st.number_input("Instruction count", min_value=1.0, value=float(config.get("ic2", 1_000_000_000)), step=1e8, key=f"{instance_id}_ic2", format="%.0f")
        cpi2 = st.number_input("CPI", min_value=0.01, value=float(config.get("cpi2", 1.2)), step=0.1, key=f"{instance_id}_cpi2")
        ghz2 = st.number_input("Clock rate (GHz)", min_value=0.01, value=float(config.get("ghz2", 3.2)), step=0.1, key=f"{instance_id}_ghz2")

    m1 = _machine_row("1", ghz1, cpi1, ic1)
    m2 = _machine_row("2", ghz2, cpi2, ic2)
    if (ic1, cpi1, ghz1) != (config.get("ic1", 1_000_000_000), config.get("cpi1", 1.0), config.get("ghz1", 3.0)) or \
       (ic2, cpi2, ghz2) != (config.get("ic2", 1_000_000_000), config.get("cpi2", 1.2), config.get("ghz2", 3.2)):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    r1, r2 = st.columns(2)
    r1.metric("Machine 1 CPU time", f"{m1['cpu_time_s']:.4f} s", f"{m1['total_cycles']:,.0f} cycles")
    r2.metric("Machine 2 CPU time", f"{m2['cpu_time_s']:.4f} s", f"{m2['total_cycles']:,.0f} cycles")
    faster = "Machine 1" if m1["cpu_time_s"] < m2["cpu_time_s"] else ("Machine 2" if m2["cpu_time_s"] < m1["cpu_time_s"] else "Tie")
    st.info(f"🏁 {faster} finishes first.")
