"""Fetch Cycle Lab: the Arc 4 engine for Experience 4.6.

Traces one real instruction's fetch, from the Program Counter through
Memory into the Instruction Register, then the PC's own advance -
reusing Arc 3's incrementer conceptually for that advance, exactly as
Arc 4 is meant to feel like the control layer sitting on Arc 3's hardware.

TECHNOLOGY NOTE: the PC -> Memory -> IR flow is now also rendered as a
small inline HTML/CSS grid, reusing the exact same box/grid technique
`living_computer.py` already built and justified for Experience 4.9 (see
that file's own docstring for the full evaluation against Graphviz/
NetworkX). Porting an already-proven, dependency-free pattern here keeps
the two experiences visually consistent instead of inventing a second
technique. The plain-text metrics are kept alongside it, so the
information never depends on the diagram rendering correctly.

    Arc 4 experience 4.6
          v
    components.computer_architecture.isa_model.fetch
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import assemble, decode, disassemble, fetch, to_hex


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "fetch_trace")
    renderer = {"fetch_trace": _render_fetch_trace}.get(mode)
    if renderer is None:
        st.error(f"Unknown fetch_cycle_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "fetchlab")


_GRID_CSS = """
<style>
.fc-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; font-family: monospace;
           font-size: 0.85em; margin: 8px 0; }
.fc-box { border: 2px solid #888; border-radius: 6px; padding: 10px; text-align: center; background: #f5f5f5; color: #222; }
.fc-box.active { border-color: #d97706; background: #fef3c7; color: #222; font-weight: bold; }
.fc-label { font-size: 0.75em; opacity: 0.7; }
.fc-arrow { text-align: center; font-size: 1.2em; opacity: 0.6; padding-top: 18px; }
</style>
"""


def _box(title: str, value: str, active: bool) -> str:
    cls = "fc-box active" if active else "fc-box"
    return f'<div class="{cls}"><div class="fc-label">{title}</div>{value}</div>'


def _render_pc_mem_ir_grid(pc_val: Any, mem_word: str, ir_val: Any, active: str) -> None:
    """active is one of: 'mem', 'pc', 'ir', or '' for none yet highlighted."""
    ir_text = to_hex(ir_val) if ir_val else "(empty)"
    html = _GRID_CSS + '<div class="fc-grid">'
    html += _box("MEMORY[PC]", mem_word, active == "mem")
    html += _box("PC", str(pc_val), active == "pc")
    html += _box("IR", ir_text, active == "ir")
    html += "</div>"
    st.markdown(html, unsafe_allow_html=True)


def _run_one_fetch(key: str, pc: int, instruction: str, show_pc_callback: bool) -> None:
    memory = {pc: int(assemble(instruction), 2)}

    step = st.session_state.get(f"{key}_step", 0)
    steps = [
        ("Step 1: MAR/address = PC", "The machine reads the address currently held in PC - this teaching computer has no separate address register, PC's value is used directly."),
        ("Step 2: IR <- Memory[PC]", "The word stored at that memory address is copied into the Instruction Register - the machine now HOLDS the instruction, ready to work out what it means."),
        ("Step 3: PC <- PC + 1", "PC advances to the next instruction's address - reusing exactly the incrementer you built in Arc 3, doing exactly the +1 it always did."),
    ]
    active = ["mem", "mem", "ir", "pc"][min(step, 3)]

    st.markdown("**Current state**")
    _render_pc_mem_ir_grid(pc, to_hex(format(memory.get(pc, 0), "016b")), st.session_state.get(f"{key}_ir_display"), active if step < len(steps) else "")
    c1, c2 = st.columns(2)
    c1.metric("PC", pc)
    c2.metric("IR", st.session_state.get(f"{key}_ir_display", "(empty)"))
    st.caption(f"Memory[{pc}] = {to_hex(format(memory.get(pc, 0), '016b'))} (this is what PC currently points at)")

    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶ Next fetch step", key=f"{key}_next", disabled=step >= len(steps)):
            st.session_state[f"{key}_step"] = step + 1
            st.rerun()
    with b2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_step"] = 0
            st.session_state.pop(f"{key}_ir_display", None)
            st.rerun()

    for i in range(step):
        st.code(f"{steps[i][0]}\n{steps[i][1]}", language=None)

    if step >= len(steps):
        state, fetch_trace = fetch({"pc": pc, "memory": memory, "registers": {}, "ir": None, "halted": False, "cycle": 0})
        st.session_state[f"{key}_ir_display"] = fetch_trace["ir"]
        st.divider()
        st.markdown("**After fetch - every value changed, shown explicitly**")
        _render_pc_mem_ir_grid(fetch_trace["pc_after"], to_hex(format(memory.get(pc, 0), "016b")), fetch_trace["ir"], "")
        c1, c2, c3 = st.columns(3)
        c1.metric("PC (before)", fetch_trace["pc_before"])
        c2.metric("PC (after)", fetch_trace["pc_after"])
        c3.metric("IR", to_hex(fetch_trace["ir"]))
        st.success(f"**IR now holds: {to_hex(fetch_trace['ir'])} = {disassemble(fetch_trace['ir'])}** (decode comes next, in the next investigation)")
        guidance_panel.render_explanation(
            "This teaching computer's fetch sequence is exactly two register-transfer steps: IR <- Memory[PC], then PC <- PC+1 "
            "(this design has no separate address register - PC's value is used directly). A different teaching computer could define fetch differently; "
            "this is OUR teaching computer's specific rule, not a universal law."
        )
        if show_pc_callback:
            st.divider()
            st.markdown("**Remember the incrementer you built?**")
            st.caption("PC <- PC + 1 is exactly Arc 3's incrementer - the same ripple-carry-with-B-fixed-to-1 hardware, now advancing an address instead of a data value.")


_SECOND_SCENARIOS: dict[str, tuple[int, str]] = {
    "PC = 104, STORE R1, [10]": (104, "STORE R1, [10]"),
    "PC = 200, HALT": (200, "HALT"),
    "PC = 150, ADDI R2, R0, #9": (150, "ADDI R2, R0, #9"),
}


def _render_fetch_trace(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📥 The First Instruction Cycle - Fetch")
    key = f"fetchlab_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "PC names where the next instruction lives. Step through fetching it - watch PC, Memory, and IR all update, in order.",
            why="Nothing about executing an instruction can start until the machine first knows where it is and has it in hand.",
        )
    st.session_state[key] = True

    pc = config.get("pc", 100)
    instruction = config.get("instruction", "ADD R2, R1, R3")
    _run_one_fetch(key, pc, instruction, config.get("show_pc_callback", True))

    first_done = st.session_state.get(f"{key}_step", 0) >= 3
    if first_done:
        st.divider()
        st.markdown("**Now trace a genuinely different fetch, one you choose**")
        st.caption("Same two-step sequence, a different PC and a different instruction - so you're tracing the mechanism, not just re-reading one memorized example.")
        choice = st.selectbox("Pick a scenario", list(_SECOND_SCENARIOS.keys()), key=f"{key}_second_scenario",
                               on_change=interaction_tracking.make_touch_callback(f"{key}_second_scenario"))
        pc2, instr2 = _SECOND_SCENARIOS[choice]
        key2 = f"{key}_second_{pc2}"
        _run_one_fetch(key2, pc2, instr2, show_pc_callback=False)

        if st.session_state.get(f"{key2}_step", 0) >= 3:
            interaction_tracking.mark_interacted(instance_id, "fetchlab")
