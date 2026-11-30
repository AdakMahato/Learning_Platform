"""Branch Lab: the Arc 5 engine for Experience 5.7.

    target_calc - JUMP's absolute target vs. BEQ's PC-RELATIVE target,
                  with a worked numerical example the learner reproduces
                  by hand before the machine confirms it.
    loop_trace  - a real CMP + BEQ + JUMP loop (countdown), stepped
                  instruction by instruction, closing the "how does a
                  machine repeat something" question this course has
                  left open since Arc 2's state-machine work.

TECHNOLOGY NOTE: control flow is shown as the SAME annotated address
listing already established in program_tracer.py (an arrow marks the
current PC), extended with a plain-text note on which line a taken
branch jumped FROM/TO. A flowchart/graph renderer would need real
auto-layout for something this small program already shows unambiguously
via its own address order plus one text annotation - no new dependency
is justified.

    Arc 5 experience 5.7
          v
    components.computer_architecture.isa_model (v2 JUMP/BEQ/CMP)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import assemble_v2, initial_state_v2, step_v2


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "target_calc")
    renderer = {"target_calc": _render_target_calc, "loop_trace": _render_loop_trace}.get(mode)
    if renderer is None:
        st.error(f"Unknown branch_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "branchlab")


def _render_target_calc(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎯 Two Kinds of Target: Absolute and PC-Relative")
    key = f"branchlab_{instance_id}_target"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "JUMP names its target directly: JUMP 300 always means address 300, full stop. BEQ works differently - it names an OFFSET from where the machine already is. Work out BEQ's actual target by hand before checking it.",
            why="A PC-relative target keeps working correctly even if this whole block of code is later moved to a different address - an absolute target would not.",
        )
    st.session_state[key] = True

    pc_after_fetch = config.get("pc_after_fetch", 500)
    offset = config.get("offset", 12)
    st.code(f"BEQ #{offset}   (fetched from an earlier address; PC has already advanced to {pc_after_fetch} by the time this executes)", language=None)

    guess = st.number_input("If the branch is taken, what address does PC become?", value=0, step=1, key=f"{key}_guess")
    if st.button("Check", key=f"{key}_check"):
        interaction_tracking.mark_interacted(instance_id, "branchlab")
        actual = pc_after_fetch + offset
        st.session_state[f"{key}_result"] = {"guess": int(guess), "actual": actual}
        st.rerun()

    result = st.session_state.get(f"{key}_result")
    if result:
        st.code(f"target = PC({pc_after_fetch}) + offset({offset}) = {result['actual']}", language=None)
        if result["guess"] == result["actual"]:
            guidance_panel.render_success("Correct - BEQ's target is always computed relative to where the machine already is, not stated as a fixed address.")
        else:
            guidance_panel.render_think_again(f"You answered {result['guess']}; the target is PC + offset = {pc_after_fetch} + {offset} = {result['actual']}.")

    st.divider()
    st.markdown("**Contrast with JUMP, side by side**")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**JUMP 300 (absolute)**")
        st.code("target = 300\n(always 300, regardless of where JUMP itself sits in memory)", language=None)
    with c2:
        st.markdown(f"**BEQ #{offset} (PC-relative)**")
        st.code(f"target = PC_after_fetch + {offset}\n(changes automatically if this code moves)", language=None)
    guidance_panel.render_explanation(
        "This teaching machine uses PC-relative addressing only for its one conditional branch, and absolute addressing for CALL/JUMP - a real, deliberate choice, not a universal rule about how every branch instruction anywhere must work."
    )


def _build_memory(program: dict[int, str]) -> dict[int, int]:
    return {addr: int(assemble_v2(text), 2) for addr, text in program.items()}


def _render_loop_trace(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔄 A Real Loop: CMP + BEQ + JUMP")
    key = f"branchlab_{instance_id}_loop"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "STEP through a program that counts down from 3 to 0, storing each value along the way - a loop, built entirely from instructions you already understand.",
            why="A 'loop' isn't a new hardware feature - it's just a branch whose target lands BACKWARD, at an address the machine has already executed.",
        )
    st.session_state[key] = True

    pc0 = config.get("pc", 100)
    program = config.get("program", {
        100: "ADDI R1, R0, #3", 101: "ADDI R2, R0, #1", 102: "CMP R1, R0", 103: "BEQ #4",
        104: "SUB R1, R1, R2", 105: "STORE R1, [20]", 106: "JUMP 102", 108: "HALT",
    })
    registers = config.get("registers", {i: 0 for i in range(8)})
    memory = _build_memory(program)

    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = initial_state_v2(memory, registers, pc0)
        st.session_state[f"{key}_history"] = []
    state = st.session_state[f"{key}_state"]

    st.markdown("**Program**")
    lines = []
    for addr in sorted(program):
        marker = "-> " if addr == state["pc"] and not state["halted"] else "   "
        lines.append(f"{marker}{addr:3d}  {program[addr]}")
    st.code("\n".join(lines), language=None)

    c1, c2, c3 = st.columns(3)
    c1.metric("PC", state["pc"])
    c2.metric("R1", state["registers"][1])
    c3.metric("zero_flag", state["zero_flag"])

    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶ STEP", key=f"{key}_step", disabled=state["halted"]):
            new_state, trace = step_v2(state)
            st.session_state[f"{key}_state"] = new_state
            st.session_state[f"{key}_history"].append(trace)
            interaction_tracking.mark_interacted(instance_id, "branchlab")
            st.rerun()
    with b2:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_state"] = initial_state_v2(memory, registers, pc0)
            st.session_state[f"{key}_history"] = []
            st.rerun()

    history = st.session_state.get(f"{key}_history", [])
    if history:
        st.divider()
        last = history[-1]
        st.markdown("**Most recent cycle**")
        st.code(f"{last['disassembly']}\n  " + "\n  ".join(m["action"] for m in last["execute"]["microops"]), language=None)
        branch_cycles = [h for h in history if h["decoded"]["opcode"] == "BEQ"]
        if branch_cycles:
            st.markdown("**Every BEQ evaluated so far**")
            st.code("\n".join(f"Cycle {h['cycle']}: zero_flag={h['zero_flag_before']} -> " + ("branch taken" if h["execute"].get("branch_taken") else "fell through") for h in branch_cycles), language=None)

    if state["halted"]:
        st.success(f"Program halted. R1 counted all the way down to {state['registers'][1]}, and Memory[20] holds {state['memory'].get(20)} - the last value stored before the loop condition finally became true.")
        guidance_panel.render_explanation(
            "The loop body (CMP, BEQ, SUB, STORE, JUMP) never changed - the SAME five instructions executed multiple times, because JUMP 102 sent PC backward to an address already visited. Nothing about 'looping' required new hardware beyond the branch and jump you already have."
        )
