"""DMA Lab: the Arc 11 engine for Experience 11.6 (centerpiece).

    cpu_driven_transfer_cost - motivate the problem: the CPU moving an
                        8 MiB block one word at a time, fully costed.
    dma_configuration   - a REAL DMA controller: configure source,
                        destination, direction, count, then start it.
                        configure_dma() / start_dma() are genuinely
                        called - not simulated in the UI layer.
    dma_transfer_execution - step/run the configured transfer via
                        dma_step / simulate_dma against real state.
    dma_vs_cpu_numerical - the full comparison: CPU-driven cycles vs.
                        DMA transfer time vs. DMA CPU setup/completion
                        cost, plus the break-even numerical.
    dma_not_free_misconception - explicit block: DMA does not mean zero
                        CPU involvement (setup + completion + bus
                        contention still cost something).

    Arc 11 experience 11.6
          v
    components.computer_architecture.io_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.io_model import (
    new_dma_controller, configure_dma, start_dma, dma_step, simulate_dma,
    dma_transfer_time, dma_cpu_cost, cpu_driven_transfer_cost, dma_breakeven_units,
)

_NAMESPACE = "dma"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "dma_configuration")
    renderer = {
        "cpu_driven_transfer_cost": _render_cpu_driven_cost,
        "dma_configuration": _render_configuration,
        "dma_transfer_execution": _render_execution,
        "dma_vs_cpu_numerical": _render_comparison,
        "dma_not_free_misconception": _render_not_free,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown dma_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_cpu_driven_cost(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🐌 Moving 8 MiB, One Word at a Time")
    key = f"{_NAMESPACE}_{instance_id}_cpu"
    size_bytes = config.get("size_bytes", 8 * 2**20)
    unit_bytes = config.get("unit_bytes", 8)
    cycles_per_unit = config.get("cycles_per_unit", 6)
    clock_ghz = config.get("clock_ghz", 2.0)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"An {size_bytes // 2**20} MiB block needs to move from a device into memory. The CPU moves {unit_bytes}-byte "
            f"units, {cycles_per_unit} cycles each. Predict roughly how many CPU cycles this takes in total, BEFORE calculating.",
            why="Arc 10 treated a large data transfer as a black box. This opens it: what does moving that much data one unit at a time actually cost the CPU?",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict total CPU cycles (in millions):", min_value=0.0, step=0.5, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        cdt = cpu_driven_transfer_cost(size_bytes, unit_bytes, cycles_per_unit)
        seconds = cdt["cycles"] / (clock_ghz * 1e9)
        st.code(
            f"units  = {size_bytes:,} bytes / {unit_bytes} bytes = {cdt['units']:,.0f} units\n"
            f"cycles = {cdt['units']:,.0f} x {cycles_per_unit} = {cdt['cycles']:,.0f} cycles\n"
            f"time @ {clock_ghz} GHz = {cdt['cycles']:,.0f} / {clock_ghz*1e9:,.0f} = {seconds*1000:.3f} ms",
            language=None,
        )
        got_millions = cdt["cycles"] / 1e6
        if abs(guess - got_millions) < 0.5:
            guidance_panel.render_success(f"Correct order of magnitude: ≈{got_millions:.3f} million cycles (≈{seconds*1000:.3f} ms).")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}M; it's ≈{got_millions:.3f} million cycles (≈{seconds*1000:.3f} ms).")
        guidance_panel.render_explanation(
            "Every one of those units is an instruction the CPU actually executes to move data it isn't otherwise "
            "using. Predict: could something else move this data while the CPU works on something unrelated?"
        )


def _render_configuration(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚙️ Configure a Real DMA Transfer")
    key = f"{_NAMESPACE}_{instance_id}_cfg"

    if f"{key}_dma" not in st.session_state:
        st.session_state[f"{key}_dma"] = new_dma_controller()

    dma = st.session_state[f"{key}_dma"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A DMA controller needs to be told exactly what to move: source, destination, direction, and how much. "
            "Configure a real transfer below.",
            why="These four fields are genuinely required before start_dma() will accept anything - just like a real controller.",
        )
    st.session_state[key] = True

    st.markdown(f"**Controller state:** `configured={dma['configured']}` · `active={dma['active']}` · `completed={dma['completed']}`")

    if not dma["configured"]:
        c1, c2 = st.columns(2)
        with c1:
            source = st.text_input("Source", value="DISK_CONTROLLER", key=f"{key}_src")
            direction = st.selectbox("Direction", ["device_to_memory", "memory_to_device"], key=f"{key}_dir")
        with c2:
            destination = st.text_input("Destination (memory address)", value="0x9000", key=f"{key}_dst")
            count = st.number_input("Count (bytes)", min_value=1, value=1024, step=1, key=f"{key}_count")
        if st.button("Configure DMA", key=f"{key}_configure"):
            try:
                configure_dma(dma, source=source, destination=destination, direction=direction, count=int(count))
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.rerun()
            except ValueError as e:
                st.error(f"Configuration rejected: {e}")
    else:
        st.success(f"✅ Configured: {dma['source']} → {dma['destination']} ({dma['direction']}, {dma['count']} bytes)")
        if not dma["active"] and not dma["completed"]:
            if st.button("Start DMA", key=f"{key}_start"):
                start_dma(dma)
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.rerun()
        elif dma["active"]:
            st.info("DMA is active - proceed to the transfer-execution step to run it.")
        if st.button("Reset controller", key=f"{key}_reset"):
            st.session_state[f"{key}_dma"] = new_dma_controller()
            st.rerun()


def _render_execution(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ▶️ Run the Transfer - CPU Uninvolved in the Byte-Moving")
    key = f"{_NAMESPACE}_{instance_id}_exec"
    chunk = config.get("chunk", 128)

    if f"{key}_dma" not in st.session_state:
        dma = new_dma_controller()
        configure_dma(dma, source="DISK_CONTROLLER", destination="0x9000", direction="device_to_memory", count=1024)
        start_dma(dma)
        st.session_state[f"{key}_dma"] = dma

    dma = st.session_state[f"{key}_dma"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"A DMA transfer of {dma['count'] if not dma['completed'] else 1024} bytes is active. Step it forward "
            f"{chunk} bytes at a time and watch the count fall - the CPU is not involved in any of these steps.",
            why="Each 'Step transfer' click calls the real DMA-stepping function - no CPU cycle is spent per byte.",
        )
    st.session_state[key] = True

    st.progress(0.0 if dma["completed"] else max(0.0, 1 - dma["count"] / 1024))
    st.markdown(f"**Remaining count:** `{dma['count']}` · **active:** `{dma['active']}` · **completed:** `{dma['completed']}`")

    if not dma["completed"]:
        if st.button(f"Step transfer (+{chunk} bytes)", key=f"{key}_step"):
            dma_step(dma, chunk=chunk)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        if st.button("Run to completion", key=f"{key}_run"):
            simulate_dma(dma, chunk=chunk)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    else:
        st.success("✅ Transfer complete. The DMA controller will typically raise an interrupt now to notify the CPU the bulk transfer is done.")
        if st.button("Restart", key=f"{key}_restart"):
            dma2 = new_dma_controller()
            configure_dma(dma2, source="DISK_CONTROLLER", destination="0x9000", direction="device_to_memory", count=1024)
            start_dma(dma2)
            st.session_state[f"{key}_dma"] = dma2
            st.rerun()


def _render_comparison(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 CPU-Driven vs. DMA-Driven - The Full Comparison")
    key = f"{_NAMESPACE}_{instance_id}_cmp"
    size_bytes = config.get("size_bytes", 8 * 2**20)
    unit_bytes = config.get("unit_bytes", 8)
    cycles_per_unit = config.get("cycles_per_unit", 6)
    clock_ghz = config.get("clock_ghz", 2.0)
    dma_rate_bytes_per_sec = config.get("dma_rate_bytes_per_sec", 400 * 2**20)
    dma_setup_cycles = config.get("dma_setup_cycles", 1000)
    dma_completion_cycles = config.get("dma_completion_cycles", 300)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Same 8 MiB transfer. Predict which costs the CPU MORE cycles: moving it word-by-word, or configuring a "
            "DMA transfer and letting the controller do the moving.",
            why="This is the real payoff comparison - not an assumption that DMA 'is obviously better'.",
        )
    st.session_state[key] = True

    guess = st.radio("Which costs the CPU more cycles?", ["CPU-driven, word-by-word", "DMA setup + completion", "About the same"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Compare", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        cdt = cpu_driven_transfer_cost(size_bytes, unit_bytes, cycles_per_unit)
        dma_cycles = dma_cpu_cost(dma_setup_cycles, dma_completion_cycles)
        dma_time = dma_transfer_time(size_bytes, dma_rate_bytes_per_sec)
        cpu_time = cdt["cycles"] / (clock_ghz * 1e9)
        st.code(
            f"CPU-driven: {cdt['units']:,.0f} units x {cycles_per_unit} cycles = {cdt['cycles']:,.0f} CPU cycles (~{cpu_time*1000:.3f} ms of CPU time)\n\n"
            f"DMA setup+completion CPU cost = {dma_setup_cycles} + {dma_completion_cycles} = {dma_cycles:.0f} CPU cycles\n"
            f"DMA wall-clock transfer time  = {size_bytes:,} / {dma_rate_bytes_per_sec:,} = {dma_time*1000:.1f} ms (device/bus time, NOT CPU cycles)",
            language=None,
        )
        if guess == "CPU-driven, word-by-word":
            guidance_panel.render_success(f"Correct - CPU-driven costs {cdt['cycles']:,.0f} CPU cycles vs. only {dma_cycles:.0f} CPU cycles for DMA setup/completion.")
        else:
            guidance_panel.render_think_again(f"CPU-driven costs {cdt['cycles']:,.0f} CPU cycles; DMA only costs the CPU {dma_cycles:.0f} cycles of setup/completion.")

        be = dma_breakeven_units(dma_cycles, cycles_per_unit)
        st.markdown(
            f"**Break-even:** DMA overhead ({dma_cycles:.0f} cycles) ÷ CPU cost per unit ({cycles_per_unit} cycles) "
            f"= **{be:.2f} → {int(be) + 1} units**. Below that many units, CPU-driven transfer can actually cost "
            "the CPU less - DMA's fixed setup/completion overhead isn't worth paying for a tiny transfer."
        )
        guidance_panel.render_explanation(
            f"Notice the units: the {cdt['cycles']:,.0f}-cycle figure is CPU cycles the CPU cannot spend elsewhere. "
            f"The DMA wall-clock time ({dma_time*1000:.1f} ms) is real elapsed time, but it is NOT CPU cycles - the "
            "CPU is free to do other work during it. CPU cost and wall-clock time are not the same quantity."
        )


def _render_not_free(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ❗ DMA Is Not 'Zero CPU Involvement'")
    key = f"{_NAMESPACE}_{instance_id}_notfree"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict: once a DMA transfer starts, is the CPU's involvement with that transfer reduced to exactly zero cycles?",
            why="This is one of the most common false universals about DMA, and it's worth blocking explicitly.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "Is DMA truly zero CPU involvement?",
        ["Yes - once started, the CPU spends exactly zero cycles related to this transfer", "No - the CPU still pays setup cycles to configure it, completion cycles to handle the finish interrupt, and may contend with the DMA controller for shared bus bandwidth"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("No"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("DMA removes the CPU from moving individual bytes - it does not remove setup cycles, completion/interrupt-handling cycles, or bus contention.")
        st.markdown(
            "**What DMA actually removes:** the CPU executing one instruction per data unit to move bytes.\n\n"
            "**What DMA does NOT remove:** configuration cycles, completion handling (often via interrupt), and "
            "contention for the shared bus - the DMA controller and CPU can compete for the same interconnect, "
            "which the next experience makes concrete."
        )
        guidance_panel.render_explanation(
            "This sets up the next question directly: if the DMA controller and the CPU can both want the bus at "
            "the same time, who actually gets to use it?"
        )


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 DMA Lab")
    st.caption("Configure a transfer's size and cost parameters and watch CPU-driven vs. DMA cost recompute live.")
    key = f"{_NAMESPACE}_{instance_id}_free"

    c1, c2 = st.columns(2)
    with c1:
        size_mib = st.slider("Transfer size (MiB)", 1, 64, 8, key=f"{key}_size")
        unit_bytes = st.slider("CPU transfer unit (bytes)", 1, 64, 8, key=f"{key}_unit")
        cycles_per_unit = st.slider("CPU cycles per unit", 1, 20, 6, key=f"{key}_cpu_cyc")
    with c2:
        dma_rate_mib = st.slider("DMA transfer rate (MiB/s)", 10, 2000, 400, key=f"{key}_rate")
        setup_cycles = st.slider("DMA setup cycles", 0, 5000, 1000, key=f"{key}_setup")
        completion_cycles = st.slider("DMA completion cycles", 0, 2000, 300, key=f"{key}_completion")
    clock_ghz = st.slider("Clock rate (GHz)", 0.5, 5.0, 2.0, step=0.1, key=f"{key}_clock")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    size_bytes = size_mib * 2**20
    cdt = cpu_driven_transfer_cost(size_bytes, unit_bytes, cycles_per_unit)
    dma_cycles = dma_cpu_cost(setup_cycles, completion_cycles)
    dma_time = dma_transfer_time(size_bytes, dma_rate_mib * 2**20)
    cpu_time = cdt["cycles"] / (clock_ghz * 1e9)
    be = dma_breakeven_units(dma_cycles, cycles_per_unit)

    st.code(
        f"CPU-driven: {cdt['units']:,.0f} units x {cycles_per_unit} cycles = {cdt['cycles']:,.0f} CPU cycles (~{cpu_time*1000:.3f} ms)\n"
        f"DMA setup+completion CPU cost = {dma_cycles:.0f} cycles\n"
        f"DMA wall-clock transfer time  = {dma_time*1000:.3f} ms\n"
        f"Break-even: {be:.2f} -> {int(be) + 1} units",
        language=None,
    )
    if size_bytes / unit_bytes > be:
        st.info("At this size, **DMA** costs the CPU fewer cycles than a CPU-driven transfer.")
    else:
        st.info("At this size, the transfer is small enough that **CPU-driven** could cost fewer cycles than paying DMA's fixed setup/completion overhead.")
