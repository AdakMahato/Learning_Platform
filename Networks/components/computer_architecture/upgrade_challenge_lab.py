"""Upgrade Challenge Lab: the Arc 5 engine for Experience 5.11, the arc's
mini-capstone ("Upgrade the Brain").

    integration - run a genuinely new program that exercises the register
                  file, the stack, a procedure call, and a branch loop
                  together - predicted first, then run to completion.
    diagnosis   - evidence-only fault presentation for THREE new v2-only
                  fault types (stack direction, return-address, branch
                  condition) - never naming the fault, following the
                  exact pattern established in Arc 2/3/4.

    Arc 5 experience 5.11 (mini-capstone)
          v
    components.computer_architecture.isa_model (v2, in full)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import (
    assemble_v2, control_signals_v2, decode_v2, disassemble_v2, fetch_v2, initial_state_v2, step_v2,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "integration")
    renderer = {"integration": _render_integration, "diagnosis": _render_diagnosis}.get(mode)
    if renderer is None:
        st.error(f"Unknown upgrade_challenge_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "upgradelab")


# --- integration -----------------------------------------------------------


def _build_memory(program: dict[int, str], data_memory: dict[int, int]) -> dict[int, int]:
    memory = dict(data_memory)
    for addr, text in program.items():
        memory[addr] = int(assemble_v2(text), 2)
    return memory


def _render_integration(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚀 Upgrade the Brain: A Complete New Program")
    key = f"upgradelab_{instance_id}_run"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This program uses the register file, the stack, a CALL/RET procedure, AND a CMP/BEQ/JUMP loop together. Predict the final value at the target address, then STEP through the whole thing.",
            why="Every one of Arc 5's pieces exists to cooperate, not to sit in isolation - this is the real test of whether they actually do.",
        )
    st.session_state[key] = True

    pc0 = config.get("pc", 100)
    program = config.get("program", {
        100: "ADDI R1, R0, #3",
        101: "CALL 200",
        102: "STORE R2, [20]",
        103: "HALT",
        200: "PUSH R1",
        201: "ADDI R2, R0, #0",
        202: "POP R3",
        203: "CMP R3, R0",
        204: "BEQ #4",
        205: "ADDI R2, R2, #1",
        206: "ADDI R3, R3, #-1",
        207: "PUSH R3",
        208: "JUMP 202",
        209: "RET",
    })
    data_memory = config.get("data_memory", {20: 0})
    registers = config.get("registers", {i: 0 for i in range(8)})
    sp0 = config.get("sp", 999)
    stack_limit = config.get("stack_limit", 990)
    target_addr = config.get("target_addr", 20)
    target_desc = config.get("target_desc", "Memory[20]")
    memory = _build_memory(program, data_memory)

    predicted = st.text_input(f"Predict the final value of {target_desc}", key=f"{key}_predicted")

    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = initial_state_v2(memory, registers, pc0, sp0, stack_limit)
        st.session_state[f"{key}_history"] = []
    state = st.session_state[f"{key}_state"]

    st.markdown("**Program**")
    lines = []
    for addr in sorted(program):
        marker = "-> " if addr == state["pc"] and not state["halted"] else "   "
        lines.append(f"{marker}{addr:3d}  {program[addr]}")
    st.code("\n".join(lines), language=None)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("PC", state["pc"])
    c2.metric("SP", state["sp"])
    c3.metric("zero_flag", state["zero_flag"])
    c4.metric("Cycle", state["cycle"])
    st.code("Registers: " + ", ".join(f"R{i}={v}" for i, v in state["registers"].items()), language=None)
    st.code(f"{target_desc} = {state['memory'].get(target_addr, 0)}", language=None)

    b1, b2, b3 = st.columns(3)
    with b1:
        step_disabled = state["halted"] or not predicted.strip()
        if st.button("▶ STEP", key=f"{key}_step", disabled=step_disabled):
            new_state, trace = step_v2(state)
            st.session_state[f"{key}_state"] = new_state
            st.session_state[f"{key}_history"].append(trace)
            st.rerun()
        if not predicted.strip():
            st.caption("Enter your prediction above first.")
    with b2:
        if st.button("⏩ CONTINUE to HALT", key=f"{key}_continue", disabled=step_disabled):
            s, hist = state, st.session_state[f"{key}_history"]
            for _ in range(200):
                if s["halted"]:
                    break
                s, trace = step_v2(s)
                hist.append(trace)
            st.session_state[f"{key}_state"] = s
            st.rerun()
    with b3:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_state"] = initial_state_v2(memory, registers, pc0, sp0, stack_limit)
            st.session_state[f"{key}_history"] = []
            st.rerun()

    history = st.session_state.get(f"{key}_history", [])
    if history:
        interaction_tracking.mark_interacted(instance_id, "upgradelab")
        st.divider()
        st.markdown("**Full cycle history**")
        st.code("\n".join(f"{h['cycle']}. {h['disassembly']}" for h in history), language=None)

    if state["halted"]:
        actual = state["memory"].get(target_addr, 0)
        st.divider()
        if predicted.strip():
            try:
                if int(predicted.strip()) == actual:
                    st.success(f"Correct - {target_desc} = {actual}, exactly as predicted.")
                else:
                    st.error(f"You predicted {predicted.strip()}, but {target_desc} = {actual}. Re-trace the history above.")
            except ValueError:
                st.warning("Enter a number to compare against the actual result.")
        st.success(f"**Program halted. {target_desc} = {actual}**")
        guidance_panel.render_explanation(
            "Trace what happened: R1 was PUSHed into a procedure, POPped back out inside it, counted down to 0 using CMP/BEQ/JUMP, and RET correctly returned to the exact instruction after the original CALL - the register file, the stack, procedures, and branching all cooperating in one program."
        )


# --- diagnosis ---------------------------------------------------------

_FAULT_LABELS: dict[str, str] = {
    "wrong_sp_direction": "PUSH updated SP in the wrong direction (grew the stack upward instead of downward)",
    "wrong_return_address": "CALL saved the wrong return address onto the stack",
    "branch_condition_inverted": "The branch's taken/not-taken condition was evaluated backwards",
    "correct": "Nothing is wrong - this cycle matches the specification",
}


def _faulty_step_v2(state: dict[str, Any], fault: str) -> dict[str, Any]:
    fetched_state, fetch_trace = fetch_v2(state)
    decoded = decode_v2(fetched_state["ir"])
    opcode = decoded["opcode"]
    new_state = dict(fetched_state)
    new_state["registers"] = dict(fetched_state["registers"])
    new_state["memory"] = dict(fetched_state["memory"])
    ctrl = control_signals_v2(opcode)

    if fault == "wrong_sp_direction" and opcode == "PUSH":
        reg, val = decoded["reg"], fetched_state["registers"][decoded["reg"]]
        wrong_sp = fetched_state["sp"] + 1  # should be -1
        new_state["sp"] = wrong_sp
        new_state["memory"][wrong_sp] = val
        microops = [
            {"action": f"SP <- SP({fetched_state['sp']}) + 1 = {wrong_sp}"},
            {"action": f"Memory[{wrong_sp}] <- R{reg}({val})"},
        ]
    elif fault == "wrong_return_address" and opcode == "CALL":
        wrong_ret = fetched_state["pc"] - 1  # should be fetched_state["pc"] (the real next instruction)
        wrong_sp = fetched_state["sp"] - 1
        new_state["sp"] = wrong_sp
        new_state["memory"][wrong_sp] = wrong_ret
        new_state["pc"] = decoded["addr"]
        microops = [
            {"action": f"SP <- SP({fetched_state['sp']}) - 1 = {wrong_sp}"},
            {"action": f"Memory[{wrong_sp}] <- {wrong_ret}"},
            {"action": f"PC <- {decoded['addr']}"},
        ]
    elif fault == "branch_condition_inverted" and opcode == "BEQ":
        taken = not bool(fetched_state["zero_flag"])  # inverted
        if taken:
            new_state["pc"] = fetched_state["pc"] + decoded["offset"]
        microops = [{"action": f"zero_flag={fetched_state['zero_flag']} -> branch " + ("TAKEN" if taken else "NOT TAKEN")}]
    else:
        from components.computer_architecture.isa_model import execute_decoded_v2
        new_state, exec_trace = execute_decoded_v2(fetched_state, decoded)
        microops = exec_trace["microops"]

    return {"state": new_state, "decoded": decoded, "control": ctrl, "fetch": fetch_trace, "microops": microops}


def _render_diagnosis(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🩺 Diagnose the Upgraded Machine")
    key = f"upgradelab_{instance_id}_diag"
    fault = config.get("fault", "wrong_sp_direction")
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "One cycle from this upgraded machine didn't produce the expected result. Below is only the raw evidence, exactly as before - no fault is named for you.",
            why="The new instructions (PUSH, CALL, BEQ) can fail in new ways - but the diagnostic discipline is identical to every fault you've already diagnosed this course.",
        )
    st.session_state[key] = True

    pc0 = config.get("pc", 100)
    instruction = config.get("instruction", "PUSH R1")
    memory = {pc0: int(assemble_v2(instruction), 2)}
    registers = config.get("registers", {1: 7})
    sp0 = config.get("sp", 999)
    stack_limit = config.get("stack_limit", 990)
    state = initial_state_v2(memory, registers, pc0, sp0, stack_limit)
    if "zero_flag" in config:
        state["zero_flag"] = config["zero_flag"]

    from components.computer_architecture.isa_model import execute_decoded_v2
    correct_fetched, _ = fetch_v2(state)
    correct_decoded = decode_v2(correct_fetched["ir"])
    correct_new_state, correct_exec = execute_decoded_v2(correct_fetched, correct_decoded)
    faulty = _faulty_step_v2(state, fault)

    st.markdown(f"**Instruction:** `{disassemble_v2(faulty['fetch']['ir'])}`")
    st.markdown("**Decoded fields**")
    st.code(str({k: v for k, v in faulty["decoded"].items() if k not in ("raw_bits",)}), language=None)
    st.markdown("**What actually happened, this cycle**")
    st.code("\n".join(m["action"] for m in faulty["microops"]), language=None)

    st.markdown("**Expected vs. actual state after this cycle**")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Expected**")
        st.code(f"SP={correct_new_state['sp']}, PC={correct_new_state['pc']}\n" +
                 "Registers: " + ", ".join(f"R{i}={v}" for i, v in correct_new_state["registers"].items()) +
                 "\nMemory: " + ", ".join(f"[{a}]={v}" for a, v in sorted(correct_new_state["memory"].items())), language=None)
    with c2:
        st.markdown("**Actual**")
        st.code(f"SP={faulty['state']['sp']}, PC={faulty['state']['pc']}\n" +
                 "Registers: " + ", ".join(f"R{i}={v}" for i, v in faulty["state"]["registers"].items()) +
                 "\nMemory: " + ", ".join(f"[{a}]={v}" for a, v in sorted(faulty["state"]["memory"].items())), language=None)

    diagnosis_options = ["wrong_sp_direction", "wrong_return_address", "branch_condition_inverted", "correct"]
    diagnosis = st.selectbox(
        "Based on this evidence, what actually went wrong?",
        diagnosis_options, format_func=lambda k: _FAULT_LABELS[k],
        key=f"{key}_select", index=None, placeholder="Pick a diagnosis",
    )
    if diagnosis is not None:
        if diagnosis == fault:
            st.success(f"Correct diagnosis: {_FAULT_LABELS[fault]}.")
            st.session_state[f"{key}_diagnosed"] = True
        else:
            st.error("Not quite - compare SP's direction of change, the address values themselves, and the branch decision against zero_flag.")

    if st.session_state.get(f"{key}_diagnosed"):
        st.divider()
        st.markdown("**Explanation, now that it's diagnosed**")
        if fault == "wrong_sp_direction":
            st.caption("SP moved UP instead of down - this stack's whole convention (descending, most-recent-push at the lowest occupied address) depends on PUSH always decrementing first.")
        elif fault == "wrong_return_address":
            st.caption("The address saved was one less than the real next instruction - RET would later return one instruction too early, silently re-executing part of the caller.")
        elif fault == "branch_condition_inverted":
            st.caption("The branch fired on exactly the opposite zero_flag value it should have - every loop or conditional built on this BEQ would run backwards.")
        st.success("✅ Repaired: with the correct control decision restored, this cycle now matches the expected state exactly.")

    if st.session_state.get(f"{key}_select") is not None:
        interaction_tracking.mark_interacted(instance_id, "upgradelab")
