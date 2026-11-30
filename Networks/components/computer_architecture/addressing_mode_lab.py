"""Addressing Mode Lab: the Arc 4 engine for Experiences 4.4-4.5.

    operand_location - 4.4: register / immediate / memory operands,
                       distinguished by a real example each, plus the
                       finite immediate range (reusing Arc 1 directly).
    addressing_modes - 4.5: the reusable Addressing Mode Explorer -
                       every mode this ISA supports shown as a special
                       case of ONE effective-address formula, operated
                       side by side.

    Arc 4 experiences 4.4-4.5
          v
    components.computer_architecture.isa_model - the one authoritative ISA
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import addressing_mode_of, effective_address, imm_range


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "addressing_modes")
    renderer = {
        "operand_location": _render_operand_location,
        "addressing_modes": _render_addressing_modes,
        "predict_ea": _render_predict_ea,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown addressing_mode_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "addrmode")


# --- Experience 4.4: Where Is the Data? -------------------------------------


def _render_operand_location(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📍 Where Is the Data?")
    key = f"addrmode_{instance_id}_location"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Three instructions, three different places their operands actually live. Pick each one and see exactly where its data comes from.",
            why="An instruction field can hold a register NUMBER, a literal VALUE, or an ADDRESS to go fetch a value from - three genuinely different things that look similar in text.",
        )
    st.session_state[key] = True

    scenario = st.selectbox(
        "Instruction", ["ADD R1, R2, R3", "ADDI R1, R1, #5", "LOAD R1, [20]"], key=f"{key}_scenario",
        on_change=interaction_tracking.make_touch_callback(f"{key}_scenario"),
    )
    if scenario == "ADD R1, R2, R3":
        st.markdown("**Register operands**")
        st.code("R2 and R3 are register operands - the VALUES currently stored in R2 and R3 are the operands, read directly, no extra step.", language=None)
    elif scenario == "ADDI R1, R1, #5":
        st.markdown("**Immediate operand**")
        st.code("5 is an immediate operand - the VALUE 5 is the operand itself, written directly into the instruction. Nothing is looked up anywhere.", language=None)
    else:
        st.markdown("**Memory operand**")
        st.code("20 is a memory ADDRESS, not the operand's value - the operand is whatever value currently lives at Memory[20], which must actually be fetched.", language=None)

    st.divider()
    st.markdown("**Immediate operands are finite, not unlimited**")
    low, high = imm_range()
    guidance_panel.render_explanation(
        f"Our teaching ISA's immediate field is 7 bits, signed two's complement - exactly Arc 1's range formula, applied here: "
        f"-2^6 to 2^6-1, which is {low} to {high}. An immediate outside that range simply cannot be encoded in one instruction."
    )
    test_val = st.number_input("Try a value - can it fit in the 7-bit signed immediate field?", -200, 200, 70, key=f"{key}_test",
                                 on_change=interaction_tracking.make_touch_callback(f"{key}_test"))
    if low <= test_val <= high:
        st.success(f"{test_val} fits - it's within {low}..{high}.")
    else:
        st.error(f"{test_val} does NOT fit - it's outside {low}..{high}. This value could not be used as an immediate operand in one instruction.")

    if interaction_tracking.was_touched(f"{key}_scenario") and interaction_tracking.was_touched(f"{key}_test"):
        interaction_tracking.mark_interacted(instance_id, "addrmode")


def _render_predict_ea(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Compute the Effective Address Yourself")
    key = f"addrmode_{instance_id}_predict"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Before the explorer computes one for you, work this one out by hand using EA = base + offset.",
            why="Typing the number yourself, before any tool checks it, is what actually tests whether you can apply the formula - not just recognize it in a multiple-choice list.",
        )
    st.session_state[key] = True

    base = config.get("base", 200)
    offset = config.get("offset", -15)
    st.code(f"Given: base = {base}, offset = {offset}\nFormula: EA = base + offset", language=None)
    guess = st.text_input("Your answer for EA", key=f"{key}_guess",
                           on_change=interaction_tracking.make_touch_callback(f"{key}_guess"))
    actual = effective_address(base, offset)
    if guess.strip():
        try:
            if int(guess.strip()) == actual:
                st.success(f"Correct - EA = {base} + ({offset}) = {actual}.")
            else:
                st.error(f"Not quite. EA = {base} + ({offset}) = {actual}. A negative offset moves the effective address backward from the base.")
        except ValueError:
            st.warning("Enter a whole number.")

    if interaction_tracking.was_touched(f"{key}_guess") and guess.strip():
        interaction_tracking.mark_interacted(instance_id, "addrmode")


# --- Experience 4.5: The Many Ways an Instruction Can Find Data -------------

_MODE_INFO: dict[str, dict[str, str]] = {
    "immediate": {
        "problem": "The operand is a small constant known when the program was written - no need to store it anywhere else.",
        "syntax": "ADDI R1, R1, #5",
        "use_case": "Adding a fixed constant, initializing a register to a known value.",
        "limitation": "Only fits values within the immediate field's finite range.",
    },
    "register": {
        "problem": "The operand is already sitting in a register from a previous computation.",
        "syntax": "ADD R1, R2, R3",
        "use_case": "Combining two values already being worked with.",
        "limitation": "Only 8 registers exist - values that don't fit must live in memory instead.",
    },
    "direct": {
        "problem": "The operand lives at one specific, fixed memory location, known in advance.",
        "syntax": "LOAD R1, [20]",
        "use_case": "Reading a value from a fixed, known memory location (Rs1=R0, which is always 0).",
        "limitation": "The address is baked into the instruction - it can't be computed or varied at runtime.",
    },
    "register indirect": {
        "problem": "The operand's address is itself stored in a register, computed earlier.",
        "syntax": "LOAD R1, [R4]",
        "use_case": "Following a computed address - e.g. a location worked out by a previous instruction.",
        "limitation": "Requires an extra register just to hold the address.",
    },
    "base + offset (indexed)": {
        "problem": "The operand is a known, fixed distance away from an address already held in a register.",
        "syntax": "LOAD R1, [R2+8]",
        "use_case": "Accessing one field of a structured block of memory located via a register.",
        "limitation": "The offset is still fixed at instruction-writing time, limited to the immediate field's range.",
    },
}


def _render_addressing_modes(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🗺️ Addressing Mode Explorer")
    key = f"addrmode_{instance_id}_modes"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Change the base register and offset below and watch which addressing mode results, and where the effective address actually points.",
            why="Every addressing mode below is the SAME formula, EA = value(Rs1) + imm7 - not five separate mechanisms to memorize.",
        )
    st.session_state[key] = True

    st.markdown("**Illustrative example first: the general formula**")
    st.code("Given: base = 1000, offset = 24\nFormula: EA = base + offset\nSubstituting: EA = 1000 + 24\nResult: EA = 1024\n-> Memory[1024] is the location actually accessed.", language=None)
    guidance_panel.render_explanation("That's the formula in the abstract, with round illustrative numbers. Our teaching computer's actual memory is small, so its real instructions use small addresses - the formula is identical either way.")

    st.divider()
    st.markdown("**Now operate it on our teaching computer**")
    touch = interaction_tracking.make_touch_callback(f"{key}_operate")
    registers = config.get("registers", {1: 4, 2: 30, 4: 50})
    c1, c2 = st.columns(2)
    rs1 = c1.selectbox("Base register (Rs1)", [0] + list(registers.keys()), format_func=lambda r: f"R{r}" + (" (always 0)" if r == 0 else f" = {registers.get(r, 0)}"), key=f"{key}_rs1", on_change=touch)
    imm = c2.slider("Immediate / offset (imm7)", -20, 20, 8, key=f"{key}_imm", on_change=touch)

    rs1_val = 0 if rs1 == 0 else registers.get(rs1, 0)
    ea = effective_address(rs1_val, imm)
    detected_mode = addressing_mode_of(rs1, imm)

    st.code(f"EA = value(R{rs1})({rs1_val}) + imm({imm}) = {ea}", language=None)
    st.success(f"**Addressing mode: {detected_mode}**")

    info = _MODE_INFO[detected_mode]
    st.markdown(f"**Problem it solves:** {info['problem']}")
    st.markdown(f"**Typical syntax:** `{info['syntax']}`")
    st.markdown(f"**Use case:** {info['use_case']}")
    st.markdown(f"**Limitation:** {info['limitation']}")

    if config.get("show_comparison", True):
        st.divider()
        st.markdown("**Side-by-side comparison, operated - not just a static table**")
        rows = []
        for label, (rs1_c, imm_c) in {
            "Immediate": (None, None), "Register": (None, None),
            "Direct  (LOAD R1,[20])": (0, 20),
            "Register indirect  (LOAD R1,[R4])": (4, 0),
            "Base+offset  (LOAD R1,[R2+8])": (2, 8),
        }.items():
            if rs1_c is None:
                rows.append(f"{label:35s} no memory access at all - operand is the field itself")
                continue
            v = 0 if rs1_c == 0 else registers.get(rs1_c, 0)
            m = addressing_mode_of(rs1_c, imm_c)
            rows.append(f"{label:35s} EA = {v}+{imm_c} = {v + imm_c}   ({m}, 1 memory access)")
        st.code("\n".join(rows), language=None)
        guidance_panel.render_explanation("Immediate and register modes need zero memory accesses - the operand is right there. Every memory-operand mode here needs exactly one memory access, once EA is computed; none of this ISA's modes chain multiple memory lookups together.")

    if interaction_tracking.was_touched(f"{key}_operate"):
        interaction_tracking.mark_interacted(instance_id, "addrmode")
