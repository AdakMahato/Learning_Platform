"""Instruction Format Lab: the Arc 4 engine for Experiences 4.1-4.3.

    motivate_instruction - 4.1: manually control the Arc 3 datapath for
                            R3<-R1+R2, then define what information would
                            need to be remembered to repeat it - deriving
                            "instruction" from a real need, not a definition.
    human_to_fields       - 4.2: map human-readable operations to opcode/
                            operand fields, both directions.
    encode_decode         - 4.3: the reusable Instruction Format Tool -
                            field-sizing math, full bit-packing derivation,
                            reverse decoding, and a field-width tradeoff
                            explorer.

    Arc 4 experiences 4.1-4.3
          v
    components.computer_architecture.isa_model - the one authoritative ISA
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import (
    OPCODES, R_TYPE_OPS, assemble, control_signals, decode, disassemble, encode, field_sizing,
    imm_range, to_hex,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "encode_decode")
    renderer = {
        "motivate_instruction": _render_motivate,
        "human_to_fields": _render_human_to_fields,
        "encode_decode": _render_encode_decode,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown instruction_format_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "ifmtlab")


# --- Experience 4.1: The Machine Needs Instructions -------------------------


def _render_motivate(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧩 Manually Controlling the Datapath")
    key = f"ifmtlab_{instance_id}_motivate"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "R1=7 and R2=5 sit in registers. Manually choose every control decision needed to compute R3 <- R1 + R2 on your Arc 3 datapath.",
            why="Before instructions can be motivated, the tedium of manual control has to be felt directly, not just described.",
        )
    st.session_state[key] = True

    st.markdown("**Register state:** R1 = 7, R2 = 5, R3 = 0")
    touch = interaction_tracking.make_touch_callback(f"{key}_choices")
    c1, c2, c3 = st.columns(3)
    src_a = c1.selectbox("Source A", ["R1", "R2", "R3"], key=f"{key}_srca", on_change=touch)
    op = c2.selectbox("ALU operation", ["ADD", "SUB", "AND"], key=f"{key}_op", on_change=touch)
    dest = c3.selectbox("Destination", ["R1", "R2", "R3"], key=f"{key}_dest", on_change=touch)
    src_b = st.selectbox("Source B", ["R1", "R2", "R3"], key=f"{key}_srcb", on_change=touch)

    if st.button("Run this manual control setting", key=f"{key}_run"):
        st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        vals = {"R1": 7, "R2": 5, "R3": 0}
        a, b = vals[src_a], vals[src_b]
        result = {"ADD": a + b, "SUB": a - b, "AND": a & b}[op]
        st.code(f"{dest} <- {src_a}({a}) {op} {src_b}({b}) = {result}", language=None)
        if src_a == "R1" and src_b == "R2" and op == "ADD" and dest == "R3":
            st.success("That's the R3 <- R1 + R2 you were asked for.")
        else:
            st.info("That's a valid manual setting - but not the one you were asked for. Try Source A=R1, Source B=R2, ADD, Destination=R3.")

    st.divider()
    st.markdown("**Now the actual question**")
    st.caption("Every one of those four choices (Source A, operation, Source B, destination) had to be set by hand, every single time. If the machine needed to repeat this exact computation later, what would it need to remember?")
    answer = st.text_area(
        "What information would the machine need to store to repeat R3 <- R1 + R2 later, without you re-choosing it by hand?",
        key=f"{key}_answer", height=80,
    )

    if answer.strip():
        st.session_state[f"{key}_answered"] = True
        guidance_panel.render_observation(
            "Whatever you wrote almost certainly includes: which operation to perform, and which values (sources) and which destination it involves. "
            "That compact package - the operation plus the values/locations it needs - is exactly what's about to be named."
        )

    if config.get("show_reveal", True) and st.session_state.get(f"{key}_answered"):
        st.divider()
        st.markdown("**The reveal**")
        st.info(
            "That compact, storable package is called an **instruction**. The part naming WHICH operation is the **opcode** "
            "(short for \"operation code\"). The values/locations it operates on are its **operands**. "
            "R3 <- R1 + R2 needs exactly three pieces of information stored together: the opcode (ADD), and its operands (R1, R2, R3)."
        )

    if interaction_tracking.was_touched(f"{key}_choices") and st.session_state.get(f"{key}_answered"):
        interaction_tracking.mark_interacted(instance_id, "ifmtlab")


# --- Experience 4.2: From Human Idea to Machine Instruction -----------------

_EXAMPLE_INSTRUCTIONS: dict[str, dict[str, Any]] = {
    "ADD R3, R1, R2": {"opcode": "ADD", "operands": {"destination": "R3", "source 1": "R1", "source 2": "R2"}},
    "MOV R2, R1": {"opcode": "MOV", "operands": {"destination": "R2", "source 1": "R1"}},
    "LOAD R1, [20]": {"opcode": "LOAD", "operands": {"destination": "R1", "memory address": "20"}},
    "STORE R3, [22]": {"opcode": "STORE", "operands": {"source (to store)": "R3", "memory address": "22"}},
    "ADDI R1, R1, #5": {"opcode": "ADDI", "operands": {"destination": "R1", "source 1": "R1", "immediate": "5"}},
}


def _render_human_to_fields(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔤 Human Idea ↔ Instruction Fields")
    key = f"ifmtlab_{instance_id}_h2f"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Pick a human-readable instruction and see its opcode and operands broken out - then try the reverse: given fields, name the instruction.",
            why="Every human-readable instruction is shorthand for an opcode plus a specific set of operands - the syntax is convenient for us, never something the machine itself parses.",
        )
    st.session_state[key] = True

    choice = st.selectbox("Human-readable instruction", list(_EXAMPLE_INSTRUCTIONS.keys()), key=f"{key}_choice",
                           on_change=interaction_tracking.make_touch_callback(f"{key}_choice"))
    info = _EXAMPLE_INSTRUCTIONS[choice]
    st.markdown(f"**Opcode:** `{info['opcode']}`")
    st.markdown("**Operands:**")
    for role, value in info["operands"].items():
        st.markdown(f"- {role}: `{value}`")

    st.divider()
    st.markdown("**Reverse direction: fields → human-readable**")
    st.caption("Given only these fields, write the instruction they describe.")
    quiz_op = config.get("quiz_opcode", "STORE")
    quiz_operands = _EXAMPLE_INSTRUCTIONS[[k for k, v in _EXAMPLE_INSTRUCTIONS.items() if v["opcode"] == quiz_op][0]]["operands"]
    st.code(f"opcode = {quiz_op}\n" + "\n".join(f"{role} = {value}" for role, value in quiz_operands.items()), language=None)
    guess = st.text_input("Write the human-readable instruction these fields describe", key=f"{key}_guess")
    if st.button("Check", key=f"{key}_check"):
        if not guess.strip():
            st.info("Write your answer above first.")
        else:
            st.session_state[f"{key}_checked"] = guess.strip()

    checked = st.session_state.get(f"{key}_checked")
    if checked:
        correct_text = [k for k, v in _EXAMPLE_INSTRUCTIONS.items() if v["opcode"] == quiz_op][0]
        normalize = lambda s: "".join(s.split()).upper().replace(",", ",")
        if normalize(checked) == normalize(correct_text):
            st.success(f"Correct - `{correct_text}`.")
        else:
            st.error(f"Not quite - the fields describe `{correct_text}`. Compare each field to the operand roles shown above.")

    if interaction_tracking.was_touched(f"{key}_choice") and checked:
        interaction_tracking.mark_interacted(instance_id, "ifmtlab")


# --- Experience 4.3: Pack the Instruction into Bits -------------------------


def _render_encode_decode(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 The Instruction Format Tool")
    key = f"ifmtlab_{instance_id}_encdec"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Build one instruction field by field and watch it get packed into 16 real bits - then reverse the process on a hex value.",
            why="The machine only ever stores bits - every field, every width, is a specific design decision for OUR teaching computer.",
        )
    st.session_state[key] = True

    st.markdown("**Step 1 - How many bits does each field need?**")
    n_ops = len(OPCODES)
    n_regs = 8
    op_sizing = field_sizing(n_ops)
    reg_sizing = field_sizing(n_regs)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**{n_ops} possible operations**")
        lines = [f"2^{k} = {v}" + ("  <- enough" if v >= n_ops else "  <- not enough") for k, v in op_sizing["powers_tried"]]
        st.code("\n".join(lines) + f"\n\nOpcode field width = {op_sizing['k']} bits", language=None)
    with c2:
        st.markdown(f"**{n_regs} possible registers**")
        lines = [f"2^{k} = {v}" + ("  <- enough" if v >= n_regs else "  <- not enough") for k, v in reg_sizing["powers_tried"]]
        st.code("\n".join(lines) + f"\n\nRegister field width = {reg_sizing['k']} bits", language=None)

    st.divider()
    st.markdown("**Step 2 - Build an instruction**")
    touch = interaction_tracking.make_touch_callback(f"{key}_build")
    op = st.selectbox("Opcode", [o for o in OPCODES if o != "HALT"], key=f"{key}_op", on_change=touch)
    is_r_type = op in R_TYPE_OPS
    if op == "MOV":
        rd = st.number_input("Rd (destination)", 0, 7, 2, key=f"{key}_rd", on_change=touch)
        rs1 = st.number_input("Rs1 (source)", 0, 7, 1, key=f"{key}_rs1", on_change=touch)
        rs2, imm = 0, 0
    elif is_r_type:
        c1, c2, c3 = st.columns(3)
        rd = c1.number_input("Rd (destination)", 0, 7, 2, key=f"{key}_rd", on_change=touch)
        rs1 = c2.number_input("Rs1 (source 1)", 0, 7, 1, key=f"{key}_rs1", on_change=touch)
        rs2 = c3.number_input("Rs2 (source 2)", 0, 7, 3, key=f"{key}_rs2", on_change=touch)
        imm = 0
    else:
        c1, c2, c3 = st.columns(3)
        role = "source (to store)" if op == "STORE" else "destination"
        rd = c1.number_input(f"Rd ({role})", 0, 7, 1, key=f"{key}_rd", on_change=touch)
        rs1 = c2.number_input("Rs1 (base register)", 0, 7, 0, key=f"{key}_rs1", on_change=touch)
        low, high = imm_range()
        imm = c3.number_input(f"imm7 ({low}..{high})", low, high, 20, key=f"{key}_imm", on_change=touch)
        rs2 = 0

    bits = encode(op, rd=rd, rs1=rs1, rs2=rs2, imm=imm)
    st.markdown("**Step 3 - Field placement and final encoding**")
    d = decode(bits)
    if is_r_type:
        st.code(
            f"opcode={d['opcode_bits']}({op})  Rd={d['rd_bits']}({rd})  Rs1={d['rs1_bits']}({rs1})  Rs2={bits[9:12]}({rs2 if op != 'MOV' else 0})  unused=0000\n"
            f"Full 16 bits: {bits}\nHexadecimal: {to_hex(bits)}",
            language=None,
        )
    else:
        st.code(
            f"opcode={d['opcode_bits']}({op})  Rd={d['rd_bits']}({rd})  Rs1={d['rs1_bits']}({rs1})  imm7={bits[9:16]}({imm})\n"
            f"Full 16 bits: {bits}\nHexadecimal: {to_hex(bits)}",
            language=None,
        )
    st.success(f"**{disassemble(bits)}  →  {to_hex(bits)}**")

    st.divider()
    st.markdown("**Step 4 - Reverse it: decode a hex value back to an instruction**")
    default_hex = config.get("decode_hex", to_hex(bits))
    hex_input = st.text_input("Hex instruction (4 digits)", value=default_hex, key=f"{key}_hexin",
                                on_change=interaction_tracking.make_touch_callback(f"{key}_hexin"))
    try:
        decode_bits = format(int(hex_input.strip().lstrip("0x").lstrip("0X"), 16), "016b")
        st.code(f"{decode_bits}  →  {disassemble(decode_bits)}", language=None)
    except (ValueError, KeyError):
        st.warning("Enter a valid 4-digit hex value whose top 3 bits name a real opcode (000-110, or 111 for HALT).")

    if config.get("show_tradeoff", True):
        st.divider()
        st.markdown("**Design tradeoff: what if the fields were sized differently?**")
        st.caption("Our teaching computer uses 3 opcode bits + 3 register bits + 3 register bits + 7 immediate bits (I-type) inside a fixed 16-bit instruction. Explore what changes if the opcode field were wider.")
        alt_opcode_bits = st.slider("Alternative opcode field width (bits)", 2, 6, 3, key=f"{key}_alt")
        max_ops = 1 << alt_opcode_bits
        remaining = 16 - alt_opcode_bits - 3 - 3
        st.code(
            f"Opcode field: {alt_opcode_bits} bits -> up to {max_ops} distinct operations\n"
            f"Remaining bits for an I-type immediate (after 2 register fields): {remaining} bits -> range "
            f"{-(1 << (remaining - 1))} to {(1 << (remaining - 1)) - 1}" if remaining >= 1 else
            f"Opcode field: {alt_opcode_bits} bits -> up to {max_ops} distinct operations\n"
            f"Remaining bits for an I-type immediate: {remaining} bits - not enough room left for register fields and an immediate in 16 bits at all!",
            language=None,
        )
        guidance_panel.render_explanation(
            "More opcode bits allow more distinct operations, but every extra opcode bit is one fewer bit available somewhere else - "
            "in this format, directly out of the immediate field's range. Our teaching computer's 3/3/3/7 split is a deliberate compromise: "
            "8 operations and 8 registers are both exactly met with no wasted bits, leaving the maximum possible immediate range."
        )

    if (interaction_tracking.was_touched(f"{key}_build") or interaction_tracking.was_touched(f"{key}_hexin")):
        interaction_tracking.mark_interacted(instance_id, "ifmtlab")
