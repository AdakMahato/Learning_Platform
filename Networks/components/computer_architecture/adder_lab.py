"""Adder Lab: the Arc 3 engine for Experiences 3.6-3.8.

    half_adder  - 3.6: derive Sum=A xor B, Carry=A and B from the truth
                  table itself, from Arc 2's own gates.
    full_adder  - 3.6: add Cin, built explicitly from two half adders.
    ripple_carry- 3.7: scale the full adder across a whole width, with
                  STEP/PLAY/RESET and every per-bit carry visible.
    incrementer - 3.7: the same chain, B fixed to 0...01.
    subtractor  - 3.8: the SAME adder reused for subtraction via
                  conditional inversion + Cin, with carry vs. overflow
                  kept explicitly distinct.

    Arc 3 experiences 3.6-3.8
          v
    components.computer_architecture.datapath_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.bits_model import to_binary
from components.computer_architecture.datapath_model import (
    add_sub_unit, conditional_invert, full_adder, half_adder, incrementer, ripple_carry_add,
    signed_overflow_from_add,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "half_adder")
    renderer = {
        "half_adder": _render_half_adder, "full_adder": _render_full_adder,
        "ripple_carry": _render_ripple_carry, "incrementer": _render_incrementer,
        "subtractor": _render_subtractor,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown adder_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "adderlab")


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, "adderlab")


# --- Experience 3.6: Half Adder ---------------------------------------------


def _render_half_adder(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ➕ The Half Adder")
    key = f"adderlab_{instance_id}_half"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Toggle A and B and watch Sum and Carry compute live. Then check the full 4-row table against the two Arc 2 gates that actually produce it.",
            why="Before any hardware can add multi-bit numbers, something has to add two single bits - this is that smallest possible piece.",
        )
    st.session_state[key] = True

    touch = interaction_tracking.make_touch_callback(f"{key}_inputs")
    col1, col2 = st.columns(2)
    a = int(col1.checkbox("A", key=f"{key}_a", on_change=touch))
    b = int(col2.checkbox("B", key=f"{key}_b", on_change=touch))
    result = half_adder(a, b)
    st.markdown(f"**A={a}, B={b} → Sum={result['sum']}, Carry={result['carry']}**")

    st.divider()
    st.markdown("**Full truth table**")
    rows = []
    for aa in (0, 1):
        for bb in (0, 1):
            r = half_adder(aa, bb)
            marker = "→ " if (aa, bb) == (a, b) else "   "
            rows.append(f"{marker}{aa} {bb} |  {r['sum']}    {r['carry']}")
    st.code("A B | Sum Carry\n" + "\n".join(rows), language=None)

    st.divider()
    st.markdown("**Derivation - not a coincidence, read straight off the table**")
    guidance_panel.render_explanation(
        "Sum is 1 on exactly the rows where A and B DIFFER (0,1) and (1,0) - that's precisely what XOR computes. "
        "Carry is 1 on exactly the one row where BOTH are 1 - that's precisely what AND computes. "
        "So: **Sum = A XOR B**, **Carry = A AND B** - the same two Arc 2 gates you already built, now doing real arithmetic."
    )

    st.divider()
    st.markdown("**Why this alone isn't enough**")
    st.caption("Adding bit 1 of a multi-bit number needs a THIRD input - whatever carried in from bit 0. A half adder has no input for that at all.")

    # Toggling A or B is the required interaction - the starting (0,0)
    # reading is not.
    if interaction_tracking.was_touched(f"{key}_inputs"):
        _mark(instance_id)


# --- Experience 3.6: Full Adder ---------------------------------------------


def _render_full_adder(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ➕ The Full Adder")
    key = f"adderlab_{instance_id}_full"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Toggle A, B, and Cin (carry-in) and watch Sum and Cout compute, built from two half adders underneath.",
            why="Every bit position except the very first one needs to account for whatever carried in from the position before it.",
        )
    st.session_state[key] = True

    touch = interaction_tracking.make_touch_callback(f"{key}_inputs")
    col1, col2, col3 = st.columns(3)
    a = int(col1.checkbox("A", key=f"{key}_a", on_change=touch))
    b = int(col2.checkbox("B", key=f"{key}_b", on_change=touch))
    cin = int(col3.checkbox("Cin (carry-in)", key=f"{key}_cin", on_change=touch))
    result = full_adder(a, b, cin)

    st.markdown("**Construction: two half adders, chained**")
    st.code(
        f"Half Adder 1: A={a}, B={b}  ->  sum={result['ha1']['sum']}, carry={result['ha1']['carry']}\n"
        f"Half Adder 2: (HA1 sum)={result['ha1']['sum']}, Cin={cin}  ->  sum={result['ha2']['sum']}, carry={result['ha2']['carry']}\n"
        f"Cout = HA1.carry OR HA2.carry = {result['ha1']['carry']} OR {result['ha2']['carry']} = {result['cout']}",
        language=None,
    )
    st.success(f"**Sum = {result['sum']}, Cout = {result['cout']}**")

    st.divider()
    st.markdown("**Formulas, with every symbol defined**")
    st.code(
        "S = A ⊕ B ⊕ Cin\n"
        "Cout = AB + A·Cin + B·Cin\n\n"
        "A, B    : the two bits being added\n"
        "Cin     : carry coming IN from the previous (less significant) bit position\n"
        "S       : this bit position's sum\n"
        "Cout    : carry going OUT to the next (more significant) bit position\n"
        "⊕       : XOR   |   juxtaposition (AB) : AND   |   +  : OR",
        language=None,
    )

    st.divider()
    st.markdown("**Full 8-row truth table**")
    rows = []
    for aa in (0, 1):
        for bb in (0, 1):
            for cc in (0, 1):
                r = full_adder(aa, bb, cc)
                marker = "→ " if (aa, bb, cc) == (a, b, cin) else "   "
                rows.append(f"{marker}{aa} {bb} {cc} |  {r['sum']}    {r['cout']}")
    st.code("A B Cin | Sum Cout\n" + "\n".join(rows), language=None)
    guidance_panel.render_explanation("Compare row by row against S = A⊕B⊕Cin and Cout = AB + ACin + BCin - every single row matches the formula exactly; nothing here is memorized separately from the equations.")

    # Toggling A, B, or Cin is the required interaction here.
    if interaction_tracking.was_touched(f"{key}_inputs"):
        _mark(instance_id)


# --- Experience 3.7: Ripple-Carry Adder + Incrementer -----------------------


def _render_step_stages(stages: list[dict[str, Any]], step: int, key: str, final_bits: str, carry_out: int) -> None:
    lines = []
    for s in stages:
        marker = "→ " if s["bit"] == step else ("✓ " if s["bit"] < step else "   ")
        lines.append(f"{marker}bit {s['bit']}: A={s['a']} B={s['b']} Cin={s['cin']}  ->  Sum={s['sum']}  Cout={s['cout']}")
    st.code("\n".join(lines), language=None)
    if step >= len(stages):
        st.success(f"**Final sum = {final_bits} (carry out of the top bit = {carry_out})**")


def _render_ripple_carry(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### 🔗 The Ripple-Carry Adder")
    key = f"adderlab_{instance_id}_ripple"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Step through an 8-bit addition one bit position at a time, from the least significant bit upward, and watch each carry feed the next stage.",
            why="One full adder handles one bit. A whole number needs one full adder PER bit, with the carry chained from each stage into the next.",
        )
    st.session_state[key] = True

    a_val = config.get("a", 13)
    b_val = config.get("b", 7)
    a_bits, b_bits = to_binary(a_val, width), to_binary(b_val, width)
    result = ripple_carry_add(a_bits, b_bits)

    st.markdown(f"**{a_val} + {b_val}**")
    st.code(f"A = {a_bits}\nB = {b_bits}", language=None)
    st.caption("Chain: FA0 → FA1 → FA2 → ... - each stage's Cout feeds the next stage's Cin.")

    step = st.session_state.get(f"{key}_step", 0)

    # Advancing past step 0 via a real "Step" click is the required
    # interaction - the chain simply rendering at step 0 is not.
    if step > 0:
        _mark(instance_id)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("▶ Step", key=f"{key}_step_btn", disabled=step >= width):
            st.session_state[f"{key}_step"] = step + 1
            st.rerun()
    with c2:
        if st.button("↺ Reset", key=f"{key}_reset_btn"):
            st.session_state[f"{key}_step"] = 0
            st.rerun()

    _render_step_stages(result["stages"], step, key, result["sum_bits"], result["carry_out"])

    if step >= width:
        st.divider()
        st.markdown(f"**{a_val} + {b_val} = {int(result['sum_bits'], 2)}** ({a_bits} + {b_bits} = {result['sum_bits']})")
        guidance_panel.render_explanation(
            "Every later stage's result depends on every earlier stage's carry having already been computed - this dependency chain is the ripple-carry adder's defining "
            "limitation. The answer is always correct, but the carry has to physically propagate stage by stage, which takes real time - worth remembering for later "
            "performance discussions, though a faster architecture isn't built here."
        )

    if config.get("show_max_carry_example", True) and step >= width:
        st.divider()
        st.markdown("**Edge case: maximum carry propagation**")
        max_result = ripple_carry_add("11111111", "00000001")
        st.code(f"11111111 + 00000001 = {max_result['sum_bits']}  (carry out = {max_result['carry_out']})\nEvery single stage had to carry - the longest possible ripple.", language=None)


def _render_incrementer(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### ➕1 The Incrementer")
    key = f"adderlab_{instance_id}_inc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This is the exact same ripple-carry chain, with B permanently wired to 0...01. Run it and watch the carry propagate exactly like general addition.",
            why="A+1 is common enough (stepping through memory, counting) that dedicating simpler, fixed hardware to it is worthwhile instead of always reaching for a full general-purpose adder.",
        )
    st.session_state[key] = True

    a_val = config.get("value", 47)
    a_bits = to_binary(a_val, width)

    st.code(f"  {a_bits}   ({a_val})\n+ {'0' * (width - 1)}1   (+1, permanently wired)", language=None)

    if st.button("Run the incrementer", key=f"{key}_go"):
        st.session_state[f"{key}_ran"] = True

    if st.session_state.get(f"{key}_ran"):
        # Clicking "Run the incrementer" is the required interaction -
        # the starting operands rendering on their own is not.
        _mark(instance_id)

        result = incrementer(a_bits)
        st.code(f"{'-' * (width + 2)}\n  {result['sum_bits']}", language=None)
        st.success(f"**{a_val} + 1 = {int(result['sum_bits'], 2)}**")

        with st.expander("🔎 Full carry trace"):
            lines = [f"bit {s['bit']}: A={s['a']} B={s['b']} Cin={s['cin']} -> Sum={s['sum']} Cout={s['cout']}" for s in result["stages"]]
            st.code("\n".join(lines), language=None)

        if config.get("show_wrap_example", True):
            st.divider()
            st.markdown("**Edge case: all-ones wraps to all-zeros**")
            wrap = incrementer("1" * width)
            st.code(f"{'1' * width} + 1 = {wrap['sum_bits']}  (carry out = {wrap['carry_out']}, discarded - fixed width has nowhere else for it to go)", language=None)


# --- Experience 3.8: Shared Add/Subtract Hardware ---------------------------


def _render_subtractor(instance_id: str, config: dict[str, Any]) -> None:
    width = config.get("width", 8)
    st.markdown("#### ➖ One Adder, Two Jobs")
    key = f"adderlab_{instance_id}_sub"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Toggle SUB and watch the SAME ripple-carry adder from Experience 3.7 compute either A+B or A-B - nothing about the adder itself changes.",
            why="A - B = A + (-B), and Arc 1 already showed -B = NOT(B) + 1 - so subtraction is just addition with B conditionally inverted and Cin set to 1.",
        )
    st.session_state[key] = True

    a_val, b_val = config.get("a", 7), config.get("b", 3)
    a_bits, b_bits = to_binary(a_val, width), to_binary(b_val, width)

    sub = st.toggle(
        "SUB (subtraction control line)", key=f"{key}_sub",
        on_change=interaction_tracking.make_touch_callback(f"{key}_sub"),
    )
    b_used = conditional_invert(b_bits, sub)

    st.markdown("**Control path**")
    st.code(
        f"B (as stored)     = {b_bits}\n"
        f"SUB = {int(sub)}  ->  B path = {'complement B' if sub else 'B unchanged'}\n"
        f"B (into adder)    = {b_used}\n"
        f"Cin (into adder)  = {1 if sub else 0}",
        language=None,
    )

    result = add_sub_unit(a_bits, b_bits, sub=sub)
    st.code(f"  {a_bits}\n+ {result['b_used']}   (Cin={1 if sub else 0})\n{'-' * (width + 2)}\n{result['sum_bits']}   carry-out={result['carry_out']}", language=None)

    if sub:
        st.success(f"**{a_val} - {b_val} = {int(result['sum_bits'], 2)}**")
    else:
        st.success(f"**{a_val} + {b_val} = {int(result['sum_bits'], 2)}**")

    if sub and config.get("show_invert_steps", True):
        st.divider()
        st.markdown(f"**Full derivation of -{b_val} (two's complement, from Arc 1)**")
        inverted = conditional_invert(b_bits, True)
        st.code(f"{b_val}:       {b_bits}\ninvert:    {inverted}\nadd 1:     {result['b_used']}   (this is what the adder actually receives as B, with Cin=1 doing the '+1')", language=None)

    st.divider()
    st.markdown("**Carry-out is NOT signed overflow - keep them separate**")
    overflow = signed_overflow_from_add(a_bits, result["b_used"], result["sum_bits"])
    c1, c2 = st.columns(2)
    c1.metric("Carry-out", result["carry_out"])
    c2.metric("Signed overflow?", "YES" if overflow else "no")
    guidance_panel.render_explanation(
        "Carry-out is just the bit that fell off the top of THIS fixed-width addition - completely normal and expected in unsigned arithmetic. "
        "Signed overflow is the separate, specific condition from Arc 1/Arc 2: same-sign operands producing an opposite-sign result. "
        "They can happen independently of each other - conflating them is exactly the misconception this comparison exists to rule out."
    )

    if config.get("show_zero_example", True):
        st.divider()
        st.markdown("**Edge case: A - A = 0**")
        zero_result = add_sub_unit(a_bits, a_bits, sub=True)
        st.code(f"{a_val} - {a_val} = {int(zero_result['sum_bits'], 2)}  (bits: {zero_result['sum_bits']})", language=None)

    # Toggling SUB away from its starting (addition) position is the
    # required interaction - the adder computing A+B by default is not.
    if interaction_tracking.was_touched(f"{key}_sub"):
        _mark(instance_id)
