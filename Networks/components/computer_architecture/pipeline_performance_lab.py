"""Pipeline Performance Lab: the Arc 6 engine for Experience 6.3 (and reused
inside 6.7's capstone performance report).

    timing_calc     - T_nonpipeline vs. T_pipeline vs. speedup, fully
                      guided (givens -> formula -> substitution ->
                      intermediate values -> result -> interpretation),
                      plus the latency-vs-throughput distinction.
    stage_imbalance - five stages with DIFFERENT real times; the learner
                      finds the clock period the slow stage forces on
                      every stage, then compares to splitting it.
    cpi_calc        - CPI, then effective CPI built up term by term
                      (base + stall + branch + structural contributions).

TECHNOLOGY NOTE: this is entirely guided numeric computation - plain
st.columns/st.metric/st.code communicate a sequence of formulas and
substitutions more clearly than any richer visualization would.

    Arc 6 experience 6.3 (+ reused in 6.7)
          v
    components.computer_architecture.pipeline_model (performance functions)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.pipeline_model import (
    nonpipeline_time, pipeline_time_ideal, speedup, clock_period_from_stages,
    branch_contribution, effective_cpi,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "timing_calc")
    renderer = {
        "timing_calc": _render_timing,
        "stage_imbalance": _render_imbalance,
        "cpi_calc": _render_cpi,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown pipeline_performance_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "pipeperf")


def _render_timing(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏱️ What Did the Pipeline Actually Buy Us?")
    key = f"pipeperf_{instance_id}_timing"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "n=20 instructions, k=5 stages, t=1 ns per stage. Work out the non-pipelined time, the ideal pipelined time, and the real speedup - "
            "predict the speedup BEFORE revealing it.",
            why="Every one of these three numbers has a precise formula with defined symbols - no jumping straight from the givens to an answer.",
        )
    st.session_state[key] = True

    n = config.get("n", 20)
    k = config.get("k", 5)
    t = config.get("t", 1.0)
    st.markdown(f"**Givens:** n = {n} instructions, k = {k} stages, t = {t} ns per stage")

    guess = st.number_input("Predict the speedup S (a plain number, e.g. 3.5)", min_value=0.0, value=0.0, step=0.1, key=f"{key}_guess")
    if st.button("Reveal the full calculation", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, "pipeperf")
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        t_non = nonpipeline_time(n, k, t)
        t_pipe = pipeline_time_ideal(n, k, t)
        s = speedup(t_non, t_pipe)
        st.markdown("**Non-pipelined: `T_nonpipeline = n × k × t`** (n=whole program run serially, one instruction fully finishes before the next starts)")
        st.code(f"T_nonpipeline = {n} × {k} × {t} ns = {t_non:.0f} ns", language=None)
        st.markdown("**Ideal pipelined: `T_pipeline = (k + n − 1) × t`** (k−1 cycles to fill, then one instruction finishes every single cycle)")
        st.code(f"T_pipeline = ({k} + {n} − 1) × {t} ns = {k + n - 1} × {t} ns = {t_pipe:.0f} ns", language=None)
        st.markdown("**Speedup: `S = T_nonpipeline / T_pipeline`**")
        st.code(f"S = {t_non:.0f} / {t_pipe:.0f} = {s:.2f}", language=None)
        if abs(guess - s) < 0.1:
            guidance_panel.render_success(f"Your prediction ({guess}) matches: S ≈ {s:.2f}.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; the actual speedup is S ≈ {s:.2f}.")

        st.divider()
        st.markdown("**Why isn't S exactly k = 5?**")
        st.caption(
            f"Because {k + n - 1} is NOT {n} × {k} / {k} = {n} (which would give exactly 5×) - the pipeline still pays the (k−1) = {k-1}-cycle "
            "fill/drain overhead every single run, and that overhead doesn't shrink as n grows, but it also never fully disappears. "
            "As n gets very large, S approaches k more and more closely, but a real, finite program never reaches it exactly."
        )

        st.divider()
        st.markdown("**Latency vs. throughput - not the same thing**")
        st.code(
            f"LATENCY (time for ONE instruction to go in-to-out): still k × t = {k} × {t} ns = {k*t:.0f} ns EVEN in the pipeline - "
            "a single instruction is not faster.\n"
            f"THROUGHPUT (rate of instructions completing once steady): one instruction every t = {t} ns, once the pipeline is full.",
            language=None,
        )
        guidance_panel.render_explanation(
            "This is the single most common pipelining misconception: 'pipelining makes every instruction individually faster.' It does not - "
            "any ONE instruction still takes the same k×t nanoseconds start to finish. What improves is how often a NEW instruction finishes, "
            "once the pipeline is full - that's throughput, and it's a completely different quantity from any one instruction's own latency."
        )


def _render_imbalance(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ The Slowest Stage Sets the Clock for Everyone")
    key = f"pipeperf_{instance_id}_imbalance"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Real stages don't all take equally long. Given these five stage times, work out the clock period the WHOLE pipeline is forced to "
            "run at.",
            why="A shared clock means every stage gets the SAME time slice each cycle - so the slowest one decides the period for all five.",
        )
    st.session_state[key] = True

    stage_times = config.get("stage_times", {"IF": 2.0, "ID": 1.0, "EX": 3.0, "MEM": 2.0, "WB": 1.0})
    st.markdown("**Given stage times (ns)**")
    cols = st.columns(5)
    for (stage, t), col in zip(stage_times.items(), cols):
        col.metric(stage, f"{t} ns")

    guess = st.selectbox("Which stage constrains the clock period?", list(stage_times.keys()), index=None, placeholder="Pick a stage",
                          key=f"{key}_guess")
    if guess is not None:
        interaction_tracking.mark_interacted(instance_id, "pipeperf")
        t_clock = clock_period_from_stages(stage_times)
        slowest = max(stage_times, key=stage_times.get)
        if guess == slowest:
            guidance_panel.render_success(f"Correct - EX at {stage_times[slowest]} ns is the slowest stage.")
        else:
            guidance_panel.render_think_again(f"The slowest stage is {slowest} at {stage_times[slowest]} ns, not {guess}.")
        st.markdown("**`T_clock ≥ max(T_stage)`** (assuming zero register overhead here, for a clean first pass)")
        st.code(f"T_clock = max({', '.join(f'{v}' for v in stage_times.values())}) ns = {t_clock:.0f} ns", language=None)
        st.caption(
            f"Every stage - even the ones that could finish in 1 ns - is stuck waiting the full {t_clock:.0f} ns each cycle, because all five "
            "advance on the SAME shared clock edge. A 1 ns stage isn't 3x faster just because it could be; it's exactly as fast as the cycle allows."
        )
        st.divider()
        st.markdown("**What if the slow stage were split in two?**")
        half = stage_times[slowest] / 2
        new_times = dict(stage_times)
        del new_times[slowest]
        new_times[f"{slowest}a"] = half
        new_times[f"{slowest}b"] = half
        new_clock = clock_period_from_stages(new_times)
        st.code(
            f"Splitting {slowest} ({stage_times[slowest]} ns) into two {half:.1f} ns half-stages -> new slowest stage is "
            f"{max(new_times, key=new_times.get)} at {max(new_times.values()):.1f} ns -> T_clock could drop to {new_clock:.1f} ns.\n"
            "Cost: one MORE pipeline stage (one more pipeline register, more total instructions in flight, a larger branch penalty if this stage "
            "is anywhere near branch resolution) - a real tradeoff, not a free win.",
            language=None,
        )


def _render_cpi(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 CPI: What Actually Happens Over a Real Program")
    key = f"pipeperf_{instance_id}_cpi"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "An ideal, hazard-free pipeline completes one instruction per cycle once full - CPI ≈ 1. Real programs have stalls and branches. "
            "Build up the EFFECTIVE CPI term by term from a realistic workload.",
            why="CPI_effective is not a single mysterious number - it's the base CPI plus each hazard's own separately-computed contribution.",
        )
    st.session_state[key] = True

    total_instr = config.get("total_instructions", 1000)
    base_cpi = config.get("base_cpi", 1.0)
    pct_loads = config.get("pct_loads", 0.15)
    pct_load_stall = config.get("pct_load_use_stall", 0.20)
    pct_branch = config.get("pct_branches", 0.20)
    pct_taken = config.get("pct_taken", 0.60)
    branch_penalty = config.get("branch_penalty", 2)
    structural_stalls = config.get("structural_stalls", 5)

    st.markdown(
        f"**Givens:** {total_instr} instructions, base CPI = {base_cpi}, {pct_loads:.0%} are loads (of which {pct_load_stall:.0%} cause a "
        f"1-cycle load-use stall), {pct_branch:.0%} are branches ({pct_taken:.0%} taken, {branch_penalty}-cycle penalty when taken), "
        f"and {structural_stalls} structural stalls total."
    )

    if st.button("Work through every term", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, "pipeperf")
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        n_loads = total_instr * pct_loads
        load_use_stall_cycles = n_loads * pct_load_stall * 1
        st.markdown("**Step 1 - load-use stall cycles**")
        st.code(
            f"loads = {total_instr} × {pct_loads:.0%} = {n_loads:.0f}\n"
            f"of those, {pct_load_stall:.0%} cause a 1-cycle stall -> {n_loads:.0f} × {pct_load_stall:.0%} × 1 = {load_use_stall_cycles:.0f} stall cycles",
            language=None,
        )
        branch_extra = branch_contribution(pct_branch, pct_taken, branch_penalty)
        branch_cycles = branch_extra * total_instr
        st.markdown("**Step 2 - branch penalty cycles: `branch frequency × taken rate × penalty`**")
        st.code(
            f"per-instruction contribution = {pct_branch:.2f} × {pct_taken:.2f} × {branch_penalty} = {branch_extra:.2f} cycles/instruction\n"
            f"total branch cycles = {branch_extra:.2f} × {total_instr} = {branch_cycles:.0f} cycles",
            language=None,
        )
        st.markdown("**Step 3 - structural stall cycles (given directly)**")
        st.code(f"structural stall cycles = {structural_stalls}", language=None)

        base_cycles = total_instr * base_cpi
        total_cycles = base_cycles + load_use_stall_cycles + branch_cycles + structural_stalls
        cpi_eff = effective_cpi(base_cpi, load_use_stall_cycles / total_instr, branch_extra, structural_stalls / total_instr)
        st.markdown("**Step 4 - total cycles and CPI_effective**")
        st.code(
            f"base cycles = {total_instr} × {base_cpi} = {base_cycles:.0f}\n"
            f"total cycles = {base_cycles:.0f} + {load_use_stall_cycles:.0f} + {branch_cycles:.0f} + {structural_stalls} = {total_cycles:.0f}\n"
            f"CPI_effective = total cycles / instructions = {total_cycles:.0f} / {total_instr} = {cpi_eff:.3f}",
            language=None,
        )
        c1, c2, c3 = st.columns(3)
        c1.metric("Load-use contribution", f"{load_use_stall_cycles / total_instr:.4f} cyc/instr")
        c2.metric("Branch contribution", f"{branch_extra:.4f} cyc/instr")
        c3.metric("Structural contribution", f"{structural_stalls / total_instr:.4f} cyc/instr")
        st.caption(
            "CPI must never be assumed to be exactly 1 for a real program - it only starts at 1 as the ideal, hazard-free baseline, then grows "
            "by exactly the sum of every real stall/penalty source, each independently computable."
        )
