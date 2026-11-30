"""Parallel Performance Lab: the Arc 12 engine for Experience 12.7.

    scaling_prediction        - 1/2/4/8/16 cores -> predict speedup.
    ideal_parallelism_demo    - N cores -> N x ideal, explicitly framed
                              as idealized.
    amdahl_numerical          - two worked serial-fraction examples,
                              explicit Arc 9 callback.
    scaling_curve_interactive - cores (x) vs speedup (y), serial
                              fraction as a live control.
    efficiency_numerical      - speedup / cores.
    load_balance_numerical    - 100/40/40/40 vs. balanced 55s.
    memory_contention_numerical - 4x400 MB/s vs. 1 GB/s.
    synchronization_overhead_model - ideal + overhead = actual.
    simd_intro                - SIMD = one instruction, many data.
    simd_vs_multicore_comparison - persistent comparison table.
    simd_numerical            - 800/8 = 100 vector ops.
    cpu_vs_gpu_bridge         - controlled modern bridge.
    numa_bridge               - brief large-system note.
    free_explore               - Sandbox: Multicore Performance Engineer.

    Arc 12 experience 12.7
          v
    components.computer_architecture.multicore_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.multicore_model import (
    compute_amdahl_speedup, compute_parallel_efficiency, compute_load_imbalance,
    simulate_bus, compute_total_execution_time, compute_speedup, compute_simd_operations,
    analyze_scalability, analyze_bottleneck,
)

_NAMESPACE = "perflab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "scaling_curve_interactive")
    renderer = {
        "scaling_prediction": _render_scaling_prediction,
        "ideal_parallelism_demo": _render_ideal_parallelism,
        "amdahl_numerical": _render_amdahl_numerical,
        "scaling_curve_interactive": _render_scaling_curve,
        "efficiency_numerical": _render_efficiency_numerical,
        "load_balance_numerical": _render_load_balance,
        "memory_contention_numerical": _render_memory_contention,
        "synchronization_overhead_model": _render_sync_overhead,
        "simd_intro": _render_simd_intro,
        "simd_vs_multicore_comparison": _render_simd_vs_multicore,
        "simd_numerical": _render_simd_numerical,
        "cpu_vs_gpu_bridge": _render_cpu_gpu_bridge,
        "numa_bridge": _render_numa_bridge,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown parallel_performance_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_scaling_prediction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📈 1, 2, 4, 8, 16 Cores - Predict the Speedups")
    key = f"{_NAMESPACE}_{instance_id}_predict"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict the speedup trend as core count goes 1 -> 2 -> 4 -> 8 -> 16, for a REAL (not perfectly "
            "parallel) workload.",
            why="You already know the ideal case is Nx. Real workloads don't get there - the question is why, and by how much.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "What do you expect for a real (not perfectly parallel) workload?",
        ["Speedup keeps growing exactly proportional to core count forever", "Speedup grows but increasingly falls short of core count, flattening out"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("Speedup grows but"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("Real speedup curves flatten - the rest of this experience derives exactly why.")
        guidance_panel.render_explanation("This is the Arc 9 lesson again: changing the hardware does not guarantee proportional performance. Now you'll compute exactly why.")


def _render_ideal_parallelism(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🌟 The Idealized Case")
    key = f"{_NAMESPACE}_{instance_id}_ideal"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown("For a perfectly parallel workload with N cores: **N x ideal speedup**.")
    guidance_panel.render_explanation("This is an idealized model - no real workload is perfectly parallel, which is exactly what the rest of this experience quantifies.")


def _render_amdahl_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Amdahl's Law, Applied to Hardware Parallelism")
    key = f"{_NAMESPACE}_{instance_id}_amdahl"
    serial_fraction = config.get("serial_fraction", 0.10)
    cores = config.get("cores", 8)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Serial fraction = {serial_fraction*100:.0f}%. Cores = {cores}. Predict the speedup BEFORE calculating.",
            why="You learned this law in Arc 9 for software execution. Now we're applying the exact same law to hardware parallelism.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the speedup:", min_value=0.0, step=0.1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        speedup = compute_amdahl_speedup(serial_fraction, cores)
        st.code(
            f"speedup = 1 / (serial_fraction + (1 - serial_fraction) / cores)\n"
            f"        = 1 / ({serial_fraction} + {1 - serial_fraction}/{cores})\n"
            f"        = {speedup:.2f}x",
            language=None,
        )
        if abs(guess - speedup) < 0.05:
            guidance_panel.render_success(f"Correct: {speedup:.2f}x.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; it's {speedup:.2f}x.")
        guidance_panel.render_explanation(f"Even with {cores} cores, the {serial_fraction*100:.0f}% that cannot be parallelized caps the achievable speedup well below {cores}x.")


def _render_scaling_curve(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📉 The Scaling Curve")
    key = f"{_NAMESPACE}_{instance_id}_curve"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    serial_fraction = st.slider("Serial fraction", 0.0, 1.0, 0.10, step=0.01, key=f"{key}_sf")
    max_cores = st.slider("Max core count", 2, 64, 16, key=f"{key}_maxcores")
    core_counts = [1, 2, 4, 8, 16, 32, 64]
    core_counts = [c for c in core_counts if c <= max_cores] or [1]
    scal = analyze_scalability(serial_fraction, core_counts)

    try:
        import pandas as pd
        df = pd.DataFrame(scal).set_index("cores")
        st.line_chart(df)
    except Exception:
        st.code("\n".join(f"{s['cores']} cores -> {s['speedup']:.2f}x" for s in scal), language=None)

    guidance_panel.render_explanation(f"With serial fraction = {serial_fraction:.2f}, the curve bends further below the diagonal (ideal Nx line) as core count grows - drag the slider to see the serial fraction alone determine how flat the curve becomes.")


def _render_efficiency_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Parallel Efficiency")
    key = f"{_NAMESPACE}_{instance_id}_eff"
    cores = config.get("cores", 8)
    speedup = config.get("speedup", 5.6)

    if key not in st.session_state:
        guidance_panel.render_task_intro(f"{cores} cores achieve {speedup}x speedup. Predict the efficiency (%) BEFORE calculating.", why="Efficiency tells you how much of the THEORETICAL parallel capacity was actually realized.")
    st.session_state[key] = True

    guess = st.number_input("Predict efficiency (%):", min_value=0.0, max_value=100.0, step=1.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        eff = compute_parallel_efficiency(speedup, cores)
        st.code(f"efficiency = speedup / cores = {speedup} / {cores} = {eff:.2f} = {eff*100:.0f}%", language=None)
        if abs(guess - eff * 100) < 1:
            guidance_panel.render_success(f"Correct: {eff*100:.0f}%.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}%; it's {eff*100:.0f}%.")
        guidance_panel.render_explanation(f"Only {eff*100:.0f}% of the theoretical parallel capacity was realized here - the rest was lost to whatever isn't captured by ideal scaling.")


def _render_load_balance(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Load Balance")
    key = f"{_NAMESPACE}_{instance_id}_lb"
    work = config.get("work", [100, 40, 40, 40])

    if key not in st.session_state:
        guidance_panel.render_task_intro(f"Work assigned: {work}. All cores must finish before the workload completes. Predict when the workload finishes.", why="Completion time is bounded by the SLOWEST core, not the average.")
    st.session_state[key] = True

    guess = st.number_input("Predict completion time (units):", min_value=0.0, step=5.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        imb = compute_load_imbalance(work)
        st.code(f"work = {work}\nactual completion (max) = {imb['actual_completion']}\nideal balanced completion (mean) = {imb['ideal_completion']:.2f}\nimbalance ratio = {imb['imbalance_ratio']:.2f}", language=None)
        if abs(guess - imb["actual_completion"]) < 1:
            guidance_panel.render_success(f"Correct: {imb['actual_completion']} units.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; it's {imb['actual_completion']} units - bounded by the busiest core, not the average.")
        total = sum(work)
        balanced = [total / len(work)] * len(work)
        st.markdown(f"If perfectly balanced instead: `{[round(b,1) for b in balanced]}` -> completion = **{balanced[0]:.1f} units**.")
        guidance_panel.render_explanation("The idle time on the lighter-loaded cores while Core 0 keeps working is exactly what load imbalance costs.")


def _render_memory_contention(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Memory Contention")
    key = f"{_NAMESPACE}_{instance_id}_mem"
    demands = config.get("demands", {"Core 0": 400, "Core 1": 400, "Core 2": 400, "Core 3": 400})
    capacity = config.get("capacity", 1000)

    if key not in st.session_state:
        guidance_panel.render_task_intro(f"4 cores each demand 400 MB/s. Interconnect/memory capacity = {capacity} MB/s. Predict what happens to the extra requested traffic.", why="Total demand exceeds capacity here - same shape as 12.2's bandwidth problem, now with more cores.")
    st.session_state[key] = True

    guess = st.radio("What happens to the extra requested traffic?", ["It's simply dropped and lost", "Achievable throughput per core is reduced below its full request (contention/queueing)"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = simulate_bus(demands, capacity)
        st.code(f"total demand = {result['total_demand']} MB/s vs capacity = {capacity} MB/s\nachieved per core = { {k: round(v,1) for k,v in result['achieved'].items()} }", language=None)
        if guess.startswith("Achievable"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("Data isn't silently dropped in this model - achievable throughput per requester is reduced by contention/queueing.")
        guidance_panel.render_explanation("More cores means more aggregate memory demand - and that demand still has to fit through the same finite interconnect.")


def _render_sync_overhead(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Synchronization Overhead's Effect on Total Time")
    key = f"{_NAMESPACE}_{instance_id}_sync"
    ideal_time = config.get("ideal_time", 125)
    sync_overhead = config.get("sync_overhead", 25)

    if key not in st.session_state:
        guidance_panel.render_task_intro(f"1000 units of work, ideal 8-core parallel time = {ideal_time} units. Synchronization overhead adds {sync_overhead} units. Predict the actual total time.", why="This is a teaching model - ideal parallel time plus real overheads, not one universal architecture equation.")
    st.session_state[key] = True

    guess = st.number_input("Predict actual total time (units):", min_value=0.0, step=5.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        actual = compute_total_execution_time(ideal_time, synchronization_overhead=sync_overhead)
        ideal_speedup = 1000 / ideal_time
        actual_speedup = compute_speedup(1000, actual)
        eff = compute_parallel_efficiency(actual_speedup, 8)
        st.code(f"actual time = {ideal_time} + {sync_overhead} = {actual} units\nideal speedup = 1000/{ideal_time} = {ideal_speedup:.2f}x\nactual speedup = 1000/{actual} = {actual_speedup:.2f}x\nefficiency = {actual_speedup:.2f}/8 = {eff*100:.1f}%", language=None)
        if abs(guess - actual) < 1:
            guidance_panel.render_success(f"Correct: {actual} units.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}; it's {actual} units.")
        guidance_panel.render_explanation("The gap between ideal speedup and actual speedup here is entirely attributable to synchronization overhead - a concrete, quantified cost, not a vague hand-wave.")


def _render_simd_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧬 SIMD: One Instruction, Multiple Data")
    key = f"{_NAMESPACE}_{instance_id}_simd"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.code("A = [1 2 3 4]\nB = [5 6 7 8]\n\nvector add ->\n[6 8 10 12]", language=None)
    st.markdown("**SIMD (Single Instruction, Multiple Data)** - one instruction can conceptually operate on multiple data elements at once.")
    guidance_panel.render_explanation("This is a different KIND of parallelism than multicore - it comes from data width, not from multiple execution streams.")


def _render_simd_vs_multicore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🆚 SIMD vs. Multicore")
    key = f"{_NAMESPACE}_{instance_id}_svm"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown("| Technique | Parallelism source |\n|---|---|\n| Multicore | multiple execution streams |\n| SIMD | multiple data elements per instruction |")
    guidance_panel.render_explanation("These can be combined - a multicore machine where each core also has SIMD units gets both kinds of parallelism at once. SIMD is not 'just multicore with a different name.'")


def _render_simd_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 SIMD Instruction-Count Reduction")
    key = f"{_NAMESPACE}_{instance_id}_simdnum"
    elements = config.get("elements", 800)
    width = config.get("simd_width", 8)

    if key not in st.session_state:
        guidance_panel.render_task_intro(f"{elements} scalar elements, SIMD width = {width}. Predict the number of vector operations needed, BEFORE calculating.", why="This is an idealized instruction-count comparison, not a guaranteed real speedup.")
    st.session_state[key] = True

    guess = st.number_input("Predict vector-operation count:", min_value=0, step=1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        ops = compute_simd_operations(elements, width)
        st.code(f"{elements} / {width} = {ops} SIMD operations\n(compare: {elements} scalar operations)", language=None)
        if int(guess) == ops:
            guidance_panel.render_success(f"Correct: {ops} SIMD operations.")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess)}; it's {ops}.")
        guidance_panel.render_explanation("This is an idealized instruction-count comparison, not a guarantee of 8x real execution speed - real performance still depends on memory, instruction throughput, and other overhead.")


def _render_cpu_gpu_bridge(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🌉 CPU vs. GPU / Accelerator")
    key = f"{_NAMESPACE}_{instance_id}_gpu"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown(
        "**CPU** - flexible control, general-purpose, handles varied workloads well.\n\n"
        "**GPU / accelerator** - often optimized for highly parallel, data-parallel workloads (heavy SIMD-style execution across many simple cores)."
    )
    guidance_panel.render_explanation("This course does not teach GPU microarchitecture - the point is only that SIMD-style data parallelism scales into a distinct class of hardware built specifically for it.")


def _render_numa_bridge(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🌉 Enrichment: NUMA")
    key = f"{_NAMESPACE}_{instance_id}_numa"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown("**NUMA (Non-Uniform Memory Access)** - in larger shared-memory machines, access cost can depend on WHICH memory region is being accessed, not just how busy the interconnect is.")
    guidance_panel.render_explanation("The point here is only to prevent the assumption that all memory is equally close to every core - NUMA programming itself is out of scope.")


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 Multicore Performance Engineer")
    st.caption("Configure the full parallel-performance model and see execution time, speedup, efficiency, and bottleneck recompute live.")
    key = f"{_NAMESPACE}_{instance_id}_free"

    c1, c2 = st.columns(2)
    with c1:
        cores = st.slider("Core count", 1, 64, 8, key=f"{key}_cores")
        serial_fraction = st.slider("Serial fraction", 0.0, 1.0, 0.10, step=0.01, key=f"{key}_sf")
        sync_overhead = st.slider("Synchronization overhead (units)", 0, 200, 20, key=f"{key}_sync")
    with c2:
        memory_demand_per_core = st.slider("Memory demand per core (MB/s)", 50, 1000, 400, key=f"{key}_memdemand")
        interconnect_capacity = st.slider("Interconnect capacity (MB/s)", 100, 4000, 1000, key=f"{key}_cap")
        simd_width = st.slider("SIMD width", 1, 16, 4, key=f"{key}_simd")

    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    total_work = 1000
    ideal_time = total_work * (serial_fraction + (1 - serial_fraction) / cores)
    actual_time = compute_total_execution_time(ideal_time, synchronization_overhead=sync_overhead)
    speedup = compute_speedup(total_work, actual_time)
    efficiency = compute_parallel_efficiency(speedup, cores)
    bus = simulate_bus({f"Core {i}": memory_demand_per_core for i in range(cores)}, interconnect_capacity)
    bottleneck = analyze_bottleneck({
        "serial_work": total_work * serial_fraction,
        "synchronization": sync_overhead,
        "memory_contention": max(0, bus["total_demand"] - interconnect_capacity),
    })

    st.code(
        f"ideal_time = {ideal_time:.1f}, actual_time = {actual_time:.1f}\n"
        f"speedup = {speedup:.2f}x, efficiency = {efficiency*100:.1f}%\n"
        f"interconnect oversubscribed = {bus['oversubscribed']}\n"
        f"bottleneck = {bottleneck['bottleneck']} ({bottleneck['share']*100:.0f}% of tracked contributions)\n"
        f"SIMD: {compute_simd_operations(800, simd_width)} vector ops for 800 elements",
        language=None,
    )
