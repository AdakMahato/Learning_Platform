"""Pipeline Lab: the Arc 6 engine for Experience 6.2 (and reused inside 6.7).

    basic_pipeline    - STEP/PLAY/RESET through a real multi-instruction
                        schedule on the five-stage teaching pipeline,
                        watching fill build up cycle by cycle.
    pipeline_registers - inspect IF/ID, ID/EX, EX/MEM, MEM/WB for the
                        CURRENT cycle of a running schedule - what each
                        one actually carries (instruction + control),
                        not "the whole CPU state."
    fill_drain        - vary the instruction count and directly watch
                        empty -> fill -> steady state -> drain in the
                        real timeline, not just be told the four names.

TECHNOLOGY NOTE: see pipeline_model.render_timeline_html's own docstring
for the full technology evaluation (native columns vs. Plotly vs. SVG vs.
HTML/CSS grid) - every mode here reuses that one decision.

    Arc 6 experience 6.2 (+ reused in 6.7)
          v
    components.computer_architecture.pipeline_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.pipeline_model import simulate_pipeline, render_timeline_html

_DEFAULT_PROGRAM = {
    100: "ADD R1, R2, R3", 101: "SUB R4, R5, R6", 102: "AND R7, R2, R3",
    103: "ADD R1, R1, R1", 104: "SUB R2, R2, R1",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "basic_pipeline")
    renderer = {
        "basic_pipeline": _render_basic,
        "pipeline_registers": _render_registers,
        "fill_drain": _render_fill_drain,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown pipeline_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "pipelab")


def _program(config: dict[str, Any], n: int | None = None) -> dict[int, str]:
    full = config.get("program", _DEFAULT_PROGRAM)
    if n is None:
        return full
    addrs = sorted(full)[:n]
    return {a: full[a] for a in addrs}


def _render_basic(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏭 Put Instructions on an Assembly Line")
    key = f"pipelab_{instance_id}_basic"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This is our teaching pipeline: five stages, IF-ID-EX-MEM-WB, always in this order. This is OUR teaching model - "
            "a deliberate simplification, not a claim that every real processor uses exactly these five stages. "
            "STEP through real instructions moving through it, one cycle at a time.",
            why="Seeing cycle 1 (only IF busy), cycle 2 (IF+ID busy), cycle 3 (IF+ID+EX busy)... build up is how 'fill' becomes real instead of a word.",
        )
    st.session_state[key] = True

    pc0 = config.get("pc", min(_program(config)))
    forwarding = config.get("forwarding", True)
    if f"{key}_cycle" not in st.session_state:
        st.session_state[f"{key}_cycle"] = 1
    schedule = simulate_pipeline(_program(config), pc0, forwarding=forwarding)
    total_cycles = schedule["counters"]["cycles"]
    cur = min(st.session_state[f"{key}_cycle"], total_cycles)

    b1, b2, b3, b4 = st.columns(4)
    with b1:
        if st.button("▶ STEP", key=f"{key}_step", disabled=cur >= total_cycles):
            st.session_state[f"{key}_cycle"] = cur + 1
            interaction_tracking.mark_interacted(instance_id, "pipelab")
            st.rerun()
    with b2:
        if st.button("⏭ PLAY to end", key=f"{key}_play"):
            st.session_state[f"{key}_cycle"] = total_cycles
            interaction_tracking.mark_interacted(instance_id, "pipelab")
            st.rerun()
    with b3:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_cycle"] = 1
            st.rerun()
    with b4:
        st.metric("Cycle", f"{cur} / {total_cycles}")

    partial = {"trace": schedule["trace"][:cur], "journeys": schedule["journeys"]}
    st.markdown(render_timeline_html(partial), unsafe_allow_html=True)

    if cur >= total_cycles:
        st.success(f"All {len(schedule['instructions'])} instructions have completed WB. Total cycles: {total_cycles}.")
        guidance_panel.render_explanation(
            "Notice cycle 1 had only IF busy, cycle 2 had IF+ID busy, and so on - it took several cycles before EVERY stage was busy at once. "
            "That ramp-up is the pipeline FILLING. Once every stage is occupied, that's STEADY STATE - the pipeline's best-case throughput."
        )


def _render_registers(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🗂️ What Do the Pipeline Registers Actually Hold?")
    key = f"pipelab_{instance_id}_regs"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "If I1's partial results have to survive while I2 moves through an earlier stage, something has to HOLD I1's data between "
            "stages. Pick a cycle and inspect exactly what sits in each of the four pipeline registers at that moment.",
            why="These are the same kind of state-holding idea you built in Arc 2 (flip-flops) and Arc 3 (registers) - now one register per stage boundary.",
        )
    st.session_state[key] = True

    pc0 = min(_program(config))
    schedule = simulate_pipeline(_program(config), pc0, forwarding=True)
    total_cycles = schedule["counters"]["cycles"]
    cycle = st.slider("Inspect cycle", 1, total_cycles, 1, key=f"{key}_cycle", on_change=interaction_tracking.make_touch_callback(f"{key}_cycle"))

    row = schedule["trace"][cycle - 1]
    st.markdown(render_timeline_html({"trace": schedule["trace"][:cycle], "journeys": schedule["journeys"]}), unsafe_allow_html=True)

    st.divider()
    st.markdown("**Pipeline register contents at this cycle** (what stage boundary each one sits at)")
    reg_map = {"IF/ID": row["stages"]["ID"], "ID/EX": row["stages"]["EX"], "EX/MEM": row["stages"]["MEM"], "MEM/WB": row["stages"]["WB"]}
    cols = st.columns(4)
    for (name, slot), col in zip(reg_map.items(), cols):
        with col:
            st.markdown(f"**{name}**")
            if slot.get("kind") == "instr":
                st.code(f"instruction: {slot['text']}\ncontrol signals carried\nforward for later stages", language=None)
            elif slot.get("kind") == "bubble":
                st.code(f"BUBBLE\nall control signals = 0\n(reason: {slot.get('reason')})", language=None)
            else:
                st.code("empty\n(nothing has\nreached here yet)", language=None)
    st.caption(
        "Each register carries only what the NEXT stages still need for THIS instruction - the decoded fields, any computed value, and the "
        "relevant control signals (RegWrite, MemRead, MemWrite, ALUOp...) - never a snapshot of the whole machine."
    )
    if interaction_tracking.was_touched(f"{key}_cycle"):
        interaction_tracking.mark_interacted(instance_id, "pipelab")


def _render_fill_drain(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📈 Empty → Fill → Steady State → Drain")
    key = f"pipelab_{instance_id}_filldrain"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Choose how many instructions run, then PLAY the whole schedule and watch the shape of the timeline: how many cycles does it take "
            "to fill up, how long does it stay full, and how long does it take to drain empty again at the end?",
            why="Fill and drain cost happens once per program, no matter how long it runs - only steady state scales with instruction count.",
        )
    st.session_state[key] = True

    max_n = len(_program(config))
    n = st.slider("Number of instructions", 1, max_n, max_n, key=f"{key}_n", on_change=interaction_tracking.make_touch_callback(f"{key}_n"))
    pc0 = min(_program(config))
    schedule = simulate_pipeline(_program(config, n), pc0, forwarding=True)
    st.markdown(render_timeline_html(schedule), unsafe_allow_html=True)

    total = schedule["counters"]["cycles"]
    fill = min(4, total)
    drain = min(4, total)
    steady = max(0, total - fill - drain)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Instructions", n)
    c2.metric("Fill (cycles 1-4)", f"{fill}")
    c3.metric("Steady-state cycles", f"{max(0, n - 4)}" if n > 4 else "0 (too short to reach it)")
    c4.metric("Total cycles", total)
    st.caption(
        f"Formula check: (k + n - 1) = (5 + {n} - 1) = {5 + n - 1} cycles - matches the {total} cycles simulated above. "
        "Fill and drain together always cost k-1 = 4 cycles, regardless of n; only the steady-state middle grows with more instructions."
    )
    if interaction_tracking.was_touched(f"{key}_n"):
        interaction_tracking.mark_interacted(instance_id, "pipelab")
