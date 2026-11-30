"""Control Unit Lab: the Arc 4 engine for Experiences 4.7-4.8.

    control_signals  - 4.7: control signals introduced one at a time
                       through the real problem of executing ADD, then
                       generalized - opcode -> decoder -> control signals,
                       explicitly reusing the Arc 2 decoder/MUX mechanisms.
    timing_sequence  - 4.8: the reusable timing table - one instruction's
                       full T0/T1/... microoperation sequence with every
                       control signal named, never an unexplained
                       abbreviation.

    Arc 4 experiences 4.7-4.8
          v
    components.computer_architecture.isa_model - the one authoritative ISA
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import OPCODES, control_signals, microop_sequence

_SIGNAL_MEANING: dict[str, str] = {
    "RegWrite": "1 = the destination register should load a new value this instruction; 0 = it should not change",
    "ALUSrc": "0 = the ALU's second input is a register (Rs2); 1 = it's the immediate field (imm7) - a MUX select, exactly like Arc 2's MUX",
    "ALUOp": "which operation the ALU actually performs this instruction (ADD / SUB / AND / PASS-through)",
    "MemRead": "1 = read data memory at the computed effective address this instruction",
    "MemWrite": "1 = write data memory at the computed effective address this instruction",
    "MemToReg": "0 = the value written back to the register is the ALU's result; 1 = it's the data just read from memory - another MUX select",
    "Halt": "1 = stop advancing the instruction cycle entirely",
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "control_signals")
    renderer = {
        "control_signals": _render_control_signals,
        "timing_sequence": _render_timing_sequence,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown control_unit_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "ctrllab")


# --- Experience 4.7: Who Controls the Datapath? -----------------------------


def _render_control_signals(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎛️ Who Controls the Datapath?")
    key = f"ctrllab_{instance_id}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick an opcode and watch exactly which control signals turn on to make the datapath perform it - one signal added at a time, never all ten at once.",
            why="The datapath already knows how to add, subtract, and move values - something still has to tell it WHICH of those to do, right now, for this instruction.",
        )
    st.session_state[key] = True

    op = st.selectbox("Opcode", [o for o in OPCODES if o != "HALT"], key=f"{key}_op",
                       on_change=interaction_tracking.make_touch_callback(f"{key}_op"))
    sig = control_signals(op)

    st.markdown(f"**To execute {op}, exactly these signals matter:**")
    active = {k: v for k, v in sig.items() if v not in (0, "-") or k == "ALUOp"}
    for name, value in active.items():
        st.markdown(f"- **{name} = {value}** — {_SIGNAL_MEANING[name]}")

    st.divider()
    st.markdown("**Full signal set (0/inactive signals included, for completeness)**")
    st.code("\n".join(f"{k:10s} = {v}" for k, v in sig.items()), language=None)

    st.divider()
    st.markdown("**DATA vs. CONTROL vs. TIME - a deliberate three-layer distinction**")
    st.code(
        "DATA:    the actual values moving through the datapath (register contents, ALU results, memory words)\n"
        "CONTROL: signals telling the hardware WHAT to do this instruction (RegWrite, ALUOp, MemRead, ...)\n"
        "TIME:    WHEN each signal/action takes effect - which cycle or micro-step it belongs to",
        language=None,
    )

    if config.get("show_arc2_callback", True):
        st.divider()
        st.markdown("**You already built the mechanism that generates these**")
        st.caption(
            "opcode -> DECODER -> control signals is exactly Arc 2's decoder, now activating hardware behavior instead of a display line. "
            "ALUSrc and MemToReg are exactly Arc 2's MUX select bits, now choosing a datapath path instead of a MUX input."
        )

    if interaction_tracking.was_touched(f"{key}_op"):
        interaction_tracking.mark_interacted(instance_id, "ctrllab")


# --- Experience 4.8: Turn Control into a Sequence ---------------------------


def _render_timing_sequence(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⏱️ Turn Control into a Sequence")
    key = f"ctrllab_{instance_id}_timing"
    default_op = config.get("opcode", "LOAD")
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"{default_op} needs more than one datapath action to complete. Step through its full timing table and see why the actions must happen in this specific order.",
            why="Some instructions need a computed address before they can read memory, and need the memory read to finish before a register can be written - these cannot all happen at once.",
        )
    st.session_state[key] = True

    op = st.selectbox("Instruction to sequence", [o for o in OPCODES if o != "HALT"], index=[o for o in OPCODES if o != "HALT"].index(default_op),
                       key=f"{key}_op", on_change=interaction_tracking.make_touch_callback(f"{key}_op"))
    seq = microop_sequence(op)

    step = st.session_state.get(f"{key}_step", 0)
    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶ Next micro-step", key=f"{key}_next", disabled=step >= len(seq)):
            st.session_state[f"{key}_step"] = step + 1
            st.rerun()
    with b2:
        if st.button("↺ Restart", key=f"{key}_restart"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    st.markdown("**Timing table**")
    header = f"{'Time':6s} {'Microoperation':38s} {'Control'}"
    lines = [header, "-" * len(header)]
    for i, s in enumerate(seq):
        marker = "-> " if i == step else ("   " if i > step else "[done] ")
        lines.append(f"{marker}{s['t']:4s} {s['microop']:38s} {s['control']}")
    st.code("\n".join(lines), language=None)

    if step >= len(seq):
        st.success(f"**{op}'s complete sequence executed - {len(seq)} micro-step(s), in order, none skipped or reordered.**")
        interaction_tracking.mark_interacted(instance_id, "ctrllab")

    if config.get("show_sequencing_explanation", True) and step >= len(seq) and len(seq) > 1:
        st.divider()
        guidance_panel.render_explanation(
            f"{op} needs {len(seq)} micro-steps specifically because a later step depends on an earlier one's result - "
            + ("an effective address must exist before memory can be read or written, and (for LOAD) the memory read must finish before the register write can use its result."
               if op in ("LOAD", "STORE") else "the ALU's result must exist before it can be written into the destination register.")
            + " This is exactly why a SEQUENCE is needed: a complex instruction is built from several simple datapath actions, run in the order their real dependencies require."
        )
