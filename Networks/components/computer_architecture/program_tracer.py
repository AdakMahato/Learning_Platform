"""Program Tracer: the Arc 4 engine for Experiences 4.10-4.11 and the
mini-capstone "Bring the Machine to Life."

    run_program - STEP/CONTINUE/RESET through a real teaching-ISA
                  program, with the program view, full machine-state
                  view, and a "follow the instruction" breakdown of the
                  currently-executing instruction - the Arc 4 counterpart
                  to Arc 3's "follow the value."
    diagnosis   - a single faulty cycle presented as raw evidence only
                  (expected vs. actual state, decoded fields, control
                  signals) - never naming the fault before the learner
                  diagnoses it, following the same pattern already
                  established in Arc 2/Arc 3.

    Arc 4 experiences 4.10-4.11 (+ mini-capstone)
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
    alu_apply, assemble, control_signals, decode, disassemble, effective_address, fetch, initial_state, step, to_hex,
)


def _build_memory(program: list[str], data_memory: dict[int, int], pc0: int) -> tuple[dict[int, int], list[int]]:
    """Assemble a list of assembly-text lines into instruction memory
    starting at pc0, merged with any data memory - so no caller (mission
    YAML or Sandbox catalog) ever hand-computes an encoded integer by
    hand; `isa_model.assemble` is the only thing that ever does that."""
    memory = dict(data_memory)
    addrs = []
    for i, line in enumerate(program):
        addr = pc0 + i
        memory[addr] = int(assemble(line), 2)
        addrs.append(addr)
    return memory, addrs


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "run_program")
    renderer = {"run_program": _render_run_program, "diagnosis": _render_diagnosis}.get(mode)
    if renderer is None:
        st.error(f"Unknown program_tracer mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "progtracer")


# --- run_program -------------------------------------------------------


def _program_view(program_addrs: list[int], memory: dict[int, int], current_pc: int) -> str:
    lines = []
    for addr in program_addrs:
        marker = "-> " if addr == current_pc else "   "
        lines.append(f"{marker}{addr:3d}  {disassemble(fetch({'pc': addr, 'memory': memory, 'registers': {}, 'ir': None, 'halted': False, 'cycle': 0})[1]['ir'])}")
    return "\n".join(lines)


def _render_run_program(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ▶️ Run a Real Program")
    key = f"progtracer_{instance_id}_run"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict the final result, then STEP through the whole program one instruction cycle at a time - inspecting fetch, decode, control, and datapath for each one.",
            why="Watching a program run one traceable step at a time is the difference between reciting fetch-decode-execute and actually understanding it.",
        )
    st.session_state[key] = True

    pc0 = config.get("pc", 100)
    program = config.get("program", ["LOAD R1, [20]", "LOAD R2, [21]", "ADD R3, R1, R2", "STORE R3, [22]", "HALT"])
    data_memory = config.get("data_memory", {20: 7, 21: 5, 22: 0})
    memory, program_addrs = _build_memory(program, data_memory, pc0)
    registers = config.get("registers", {i: 0 for i in range(8)})
    target_addr = config.get("target_addr", 22)
    target_desc = config.get("target_desc", "the final memory result")

    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = initial_state(memory, registers, pc0)
        st.session_state[f"{key}_history"] = []

    state = st.session_state[f"{key}_state"]

    st.markdown("**Program**")
    st.code(_program_view(program_addrs, memory, state["pc"] if not state["halted"] else -1), language=None)

    predicted = st.text_input(f"Predict the final value of {target_desc} before running", key=f"{key}_predicted")

    st.markdown("**Machine state now**")
    c1, c2, c3 = st.columns(3)
    c1.metric("PC", state["pc"])
    c2.metric("IR", to_hex(state["ir"]) if state.get("ir") else "(empty)")
    c3.metric("Cycle", state["cycle"])
    st.code("Registers: " + ", ".join(f"R{i}={v}" for i, v in state["registers"].items()), language=None)
    if target_addr is not None:
        st.code(f"Memory[{target_addr}] = {state['memory'].get(target_addr, 0)}", language=None)

    b1, b2, b3 = st.columns(3)
    with b1:
        step_disabled = state["halted"] or not predicted.strip()
        if st.button("▶ STEP", key=f"{key}_step", disabled=step_disabled):
            new_state, trace = step(state)
            st.session_state[f"{key}_state"] = new_state
            st.session_state[f"{key}_history"].append(trace)
            st.rerun()
        if not predicted.strip():
            st.caption("Enter your prediction above first.")
    with b2:
        if st.button("⏩ CONTINUE to HALT", key=f"{key}_continue", disabled=step_disabled):
            s = state
            hist = st.session_state[f"{key}_history"]
            for _ in range(50):
                if s["halted"]:
                    break
                s, trace = step(s)
                hist.append(trace)
            st.session_state[f"{key}_state"] = s
            st.rerun()
    with b3:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_state"] = initial_state(memory, registers, pc0)
            st.session_state[f"{key}_history"] = []
            st.rerun()

    history = st.session_state[f"{key}_history"]
    if history:
        interaction_tracking.mark_interacted(instance_id, "progtracer")
        st.divider()
        st.markdown("**Follow the instruction — the most recent cycle, in full**")
        last = history[-1]
        st.code(
            f"Cycle {last['cycle']}: {last['disassembly']}\n\n"
            f"FETCH:    PC {last['fetch']['pc_before']} -> IR={to_hex(last['fetch']['ir'])}, PC -> {last['fetch']['pc_after']}\n"
            f"DECODE:   {last['decoded']}\n"
            f"CONTROL:  {last['execute']['control']}\n"
            f"DATAPATH:\n  " + "\n  ".join(m["action"] for m in last["execute"]["microops"]),
            language=None,
        )

        st.divider()
        st.markdown("**Full cycle history**")
        st.code("\n".join(f"{h['cycle']}. {h['disassembly']}" for h in history), language=None)

    if state["halted"] and target_addr is not None:
        actual = state["memory"].get(target_addr, 0)
        st.divider()
        if predicted.strip():
            try:
                if int(predicted.strip()) == actual:
                    st.success(f"Correct - {target_desc} = {actual}, exactly as predicted.")
                else:
                    st.error(f"You predicted {predicted.strip()}, but {target_desc} = {actual}. Re-trace the history above to see where it diverged from your expectation.")
            except ValueError:
                st.warning("Enter a number to compare against the actual result.")
        st.success(f"**Program halted. {target_desc} = {actual}**")


# --- diagnosis -----------------------------------------------------------

_FAULT_LABELS: dict[str, str] = {
    "wrong_alu_control": "The ALU was told to perform the wrong operation for this instruction",
    "wrong_destination": "The result was written into the wrong destination register",
    "wrong_memwrite_control": "A memory write that should have happened did not occur",
    "correct": "Nothing is wrong - this cycle matches the specification",
}


def _faulty_step(state: dict[str, Any], fault: str) -> dict[str, Any]:
    """Run one cycle with a specific fault injected purely for this
    diagnosis exercise - the correct path always goes through the real
    `isa_model.step`; only the faulty path substitutes a wrong control
    decision, mirroring exactly the pattern Arc 2/Arc 3 already use."""
    fetched_state, fetch_trace = fetch(state)
    decoded = decode(fetched_state["ir"])
    opcode = decoded["opcode"]
    new_state = dict(fetched_state)
    new_state["registers"] = dict(fetched_state["registers"])
    new_state["memory"] = dict(fetched_state["memory"])

    rd, rs1 = decoded["rd"], decoded["rs1"]
    rs1_val = fetched_state["registers"][rs1]

    if fault == "wrong_alu_control" and opcode in ("ADD", "SUB"):
        wrong_op = "SUB" if opcode == "ADD" else "ADD"
        rs2_val = fetched_state["registers"][decoded.get("rs2", 0)]
        result = alu_apply(wrong_op, rs1_val, rs2_val)
        new_state["registers"][rd] = result if rd != 0 else 0
        control = {**control_signals(opcode), "ALUOp": wrong_op}
    elif fault == "wrong_destination" and opcode in ("ADD", "SUB", "AND", "MOV", "ADDI", "LOAD"):
        wrong_rd = (rd + 1) % 8
        if opcode in ("ADD", "SUB", "AND"):
            rs2_val = fetched_state["registers"][decoded.get("rs2", 0)]
            result = alu_apply(opcode, rs1_val, rs2_val)
        elif opcode == "ADDI":
            result = alu_apply("ADD", rs1_val, decoded["imm"])
        elif opcode == "LOAD":
            ea = effective_address(rs1_val, decoded["imm"])
            result = fetched_state["memory"].get(ea, 0)
        else:
            result = rs1_val
        new_state["registers"][wrong_rd] = result if wrong_rd != 0 else 0
        control = control_signals(opcode)
    elif fault == "wrong_memwrite_control" and opcode == "STORE":
        control = {**control_signals(opcode), "MemWrite": 0}
        # memory left unchanged - the write simply never happens
    else:
        # Fault doesn't apply to this opcode - fall back to correct behavior.
        from components.computer_architecture.isa_model import execute_decoded
        new_state, exec_trace = execute_decoded(fetched_state, decoded)
        control = exec_trace["control"]

    return {"state": new_state, "decoded": decoded, "control": control, "fetch": fetch_trace}


def _render_diagnosis(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🩺 Diagnose the Faulty Cycle")
    key = f"progtracer_{instance_id}_diag"
    fault = config.get("fault", "wrong_alu_control")
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "One cycle of this program didn't produce the expected result. Below is only the raw evidence - the instruction, the decoded fields, the control signals that actually fired, and the resulting state. Diagnose it yourself.",
            why="A real engineer never gets told which control signal was wrong - only the observable symptom and the machine's own evidence.",
        )
    st.session_state[key] = True

    pc0 = config.get("pc", 100)
    instruction = config.get("instruction", "ADD R3, R1, R2")
    memory = {pc0: int(assemble(instruction), 2)}
    registers = config.get("registers", {1: 7, 2: 5, 3: 12})
    state = initial_state(memory, registers, pc0)

    correct_new_state, correct_trace = step(state)
    faulty = _faulty_step(state, fault)

    st.markdown(f"**Instruction:** `{disassemble(faulty['fetch']['ir'])}`")
    st.markdown("**Decoded fields**")
    st.code(str({k: v for k, v in faulty["decoded"].items() if k not in ("raw_bits",)}), language=None)
    st.markdown("**Control signals that actually fired this cycle**")
    st.code(", ".join(f"{k}={v}" for k, v in faulty["control"].items()), language=None)

    st.markdown("**Expected vs. actual state after this cycle**")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Expected**")
        st.code("Registers: " + ", ".join(f"R{i}={v}" for i, v in correct_new_state["registers"].items()) +
                 "\nMemory: " + ", ".join(f"[{a}]={v}" for a, v in sorted(correct_new_state["memory"].items())), language=None)
    with c2:
        st.markdown("**Actual**")
        st.code("Registers: " + ", ".join(f"R{i}={v}" for i, v in faulty["state"]["registers"].items()) +
                 "\nMemory: " + ", ".join(f"[{a}]={v}" for a, v in sorted(faulty["state"]["memory"].items())), language=None)

    diagnosis_options = ["wrong_alu_control", "wrong_destination", "wrong_memwrite_control", "correct"]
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
            st.error("Not quite - compare the control signals and the expected-vs-actual state field by field.")

    if st.session_state.get(f"{key}_diagnosed"):
        st.divider()
        st.markdown("**Explanation, now that it's diagnosed**")
        if fault == "wrong_alu_control":
            st.caption("Registers and destination both matched expectations - only the ALU's operation differed, which is exactly what produces a numerically wrong result with everything else correct.")
        elif fault == "wrong_destination":
            st.caption("The computed value itself was correct - it simply landed in a different register than the specification named.")
        elif fault == "wrong_memwrite_control":
            st.caption("Memory was left completely unchanged despite a STORE executing - MemWrite never actually asserted, so no write occurred at all.")
        st.success("✅ Repaired: with the correct control signal restored, this cycle now matches the expected state exactly.")

    if st.session_state.get(f"{key}_select") is not None:
        interaction_tracking.mark_interacted(instance_id, "progtracer")
