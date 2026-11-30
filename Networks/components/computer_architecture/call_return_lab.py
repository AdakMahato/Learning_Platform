"""Call/Return Lab: the Arc 5 engine for Experiences 5.5-5.6.

    motivate_procedure - 5.5: the same block of instructions is needed
                          from several different places. If we just JUMP
                          into it, how does the machine know where to
                          come back to? Predict-first, before CALL/RET
                          are named.
    call_return_trace  - 5.6: CALL/RET stepped for real through
                          isa_model_v2, a nested-call example, and a
                          conceptual "stack frame" view built from the
                          actual return addresses sitting in memory.

TECHNOLOGY NOTE: nested calls are shown as an indented, address-labelled
text block (one line per still-active call, indentation = call depth) -
call depth in these small teaching programs never exceeds a handful of
frames, and indentation already encodes the one relationship that
matters (who called whom) without any node/edge layout computation.

    Arc 5 experiences 5.5-5.6
          v
    components.computer_architecture.isa_model (v2 CALL/RET)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.isa_model import assemble_v2, initial_state_v2, run_program_v2, step_v2


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "motivate_procedure")
    renderer = {"motivate_procedure": _render_motivate, "call_return_trace": _render_trace}.get(mode)
    if renderer is None:
        st.error(f"Unknown call_return_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "callret")


# --- Experience 5.5: motivate the problem ---------------------------------


def _render_motivate(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔁 The Same Code, Needed From Several Places")
    key = f"callret_{instance_id}_motivate"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A 5-instruction block at address 300 is needed from THREE different places in a program: once from address 100, once from address 150, and once from address 220. Before reading on, predict what a plain, unconditional JUMP into address 300 can and can't do here.",
            why="JUMP only ever goes to a fixed, hardcoded target - it never remembers where it came from.",
        )
    st.session_state[key] = True

    st.code(
        "100  JUMP 300      <- caller A\n"
        "...\n"
        "150  JUMP 300      <- caller B\n"
        "...\n"
        "220  JUMP 300      <- caller C\n"
        "...\n"
        "300  ...5 instructions of shared work...\n"
        "304  JUMP ?         <- back to... where, exactly?",
        language=None,
    )

    prediction = st.radio(
        "Can a plain JUMP at address 304 correctly send execution back to whichever of A, B, or C actually called it?",
        [
            "Yes - JUMP can be told which caller to return to",
            "No - JUMP 304 always has ONE fixed hardcoded target; it can't 'remember' which of A/B/C got here",
        ],
        key=f"{key}_predict", index=None,
    )
    if prediction is not None:
        interaction_tracking.mark_interacted(instance_id, "callret")
        if prediction.startswith("No"):
            guidance_panel.render_success(
                "Exactly right. JUMP's target is baked into the instruction itself - it cannot vary based on how execution arrived there. Returning correctly needs the ACTUAL return address REMEMBERED somewhere, at the moment of the call, not hardcoded in advance."
            )
        else:
            guidance_panel.render_think_again(
                "A JUMP instruction's target address is fixed at assembly time - one instruction, one destination, always. It has no way to vary its own target based on runtime history."
            )
        guidance_panel.render_explanation(
            "You already built exactly the mechanism this needs, in Experiences 5.3-5.4: a LIFO stack. If a call PUSHES its own return address before jumping, and the shared code POPS that address back into PC when it's done, the return always goes to whichever caller most recently called it - because that's exactly what a stack remembers."
        )
    if config.get("show_naming", True) and prediction is not None:
        st.divider()
        st.markdown("**Naming it**")
        st.caption("This exact pattern - save a return address, jump to shared code, later jump back to the saved address - is what CALL and RETURN (RET) do as single instructions, built entirely from mechanisms you already have.")

    if config.get("show_second_caller_failure", True) and prediction is not None:
        st.divider()
        st.markdown("**Try It for Real: Pick a Fixed Return, Then Run It**")
        st.caption(
            "Two real callers: caller A at address 100 (expects to land back at 101), caller B at address 150 "
            "(expects to land back at 151). Both JUMP into the same shared block at 300. Suppose the shared code's "
            "own final instruction is a plain JUMP, hardcoded to ONE fixed target. Pick which target it should be, "
            "then run the program starting from caller B and see exactly where execution actually lands."
        )
        choice_key = f"{key}_return_choice"
        target = st.radio(
            "The shared code's final instruction (address 301) is hardcoded to:",
            ["JUMP 101  (built to send caller A home)", "JUMP 151  (built to send caller B home)"],
            key=choice_key, index=None,
        )
        if target is not None and st.button("▶ Run this program, starting from caller B", key=f"{key}_run_fail"):
            fixed_target = 101 if target.startswith("JUMP 101") else 151
            program = {
                100: "JUMP 300", 101: "HALT",
                150: "JUMP 300", 151: "HALT",
                300: "ADDI R1, R0, #1", 301: f"JUMP {fixed_target}",
            }
            memory = _build_memory_v2(program)
            result = run_program_v2(memory, {i: 0 for i in range(8)}, pc=150, max_steps=10)
            landed = result["trace"][-1]["fetch"]["pc_before"]
            st.session_state[f"{key}_fail_result"] = {"fixed_target": fixed_target, "final_pc": landed}
            st.rerun()

        fail_result = st.session_state.get(f"{key}_fail_result")
        if fail_result is not None:
            landed = fail_result["final_pc"]
            st.code(
                f"Started at address 150 (caller B) -> JUMP 300 -> shared code runs -> "
                f"301  JUMP {fail_result['fixed_target']}\n"
                f"Execution halted with PC = {landed}",
                language=None,
            )
            if landed == 151:
                st.success(
                    "This specific run landed correctly at 151 - because you happened to hardcode the target that matches "
                    "THIS caller. But the hardcoded value never changed based on who called - if this exact shared code "
                    "were called from address 100 (caller A) instead, this same fixed JUMP 151 would send A to B's landing "
                    "spot (101 expected, 151 actual), which is exactly as wrong as what you'd see below with the other option."
                )
            else:
                st.error(
                    f"Caller B expected to land back at 151. Instead, execution landed at {landed} - caller A's landing "
                    "spot, not caller B's. The shared code has no way to know it was called from a different place this "
                    "time; a hardcoded JUMP target simply cannot vary based on who called."
                )
            guidance_panel.render_explanation(
                "No single hardcoded target works for every caller - whichever one you pick, it is only ever correct for "
                "the caller it happened to be built for. This is the real, concrete failure a return address genuinely "
                "solves, not just an abstract argument."
            )


# --- Experience 5.6: the real CALL/RET trace ------------------------------


def _build_memory_v2(program: dict[int, str], addl: dict[int, int] | None = None) -> dict[int, int]:
    memory = dict(addl or {})
    for addr, text in program.items():
        memory[addr] = int(assemble_v2(text), 2)
    return memory


def _call_stack_view(sp: int, sp_initial: int, memory: dict[int, int]) -> str:
    frames = []
    addr = sp
    depth = 0
    while addr < sp_initial:
        frames.append(f"{'  ' * depth}Frame {depth}: return address -> {memory.get(addr, 0)}")
        addr += 1
        depth += 1
    if not frames:
        return "(no active calls - stack is empty)"
    return "\n".join(frames)


def _render_trace(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📞 CALL and RETURN, Traced For Real")
    key = f"callret_{instance_id}_trace"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "STEP through a program that CALLs a procedure, which itself CALLs a second procedure, before either returns - watch the return-address stack grow and shrink.",
            why="Nested calls are the real test: does RETURN really go back to the RIGHT caller, every time, even when calls are stacked several deep?",
        )
    st.session_state[key] = True

    pc0 = config.get("pc", 100)
    program = config.get("program", {
        100: "CALL 200", 101: "HALT",
        200: "ADDI R1, R0, #1", 201: "CALL 210", 202: "ADDI R2, R0, #2", 203: "RET",
        210: "ADDI R3, R0, #3", 211: "RET",
    })
    sp_initial = config.get("sp", 999)
    stack_limit = config.get("stack_limit", 990)
    registers = config.get("registers", {i: 0 for i in range(8)})
    memory = _build_memory_v2(program)

    if f"{key}_state" not in st.session_state:
        st.session_state[f"{key}_state"] = initial_state_v2(memory, registers, pc0, sp_initial, stack_limit)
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
    c2.metric("SP", state["sp"])
    c3.metric("Cycle", state["cycle"])
    st.markdown("**Active call frames (return-address stack)**")
    st.code(_call_stack_view(state["sp"], state["sp_initial"], state["memory"]), language=None)
    st.code("Registers: " + ", ".join(f"R{i}={v}" for i, v in state["registers"].items()), language=None)

    b1, b2 = st.columns(2)
    with b1:
        if st.button("▶ STEP", key=f"{key}_step", disabled=state["halted"]):
            new_state, trace = step_v2(state)
            st.session_state[f"{key}_state"] = new_state
            st.session_state[f"{key}_history"].append(trace)
            interaction_tracking.mark_interacted(instance_id, "callret")
            st.rerun()
    with b2:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_state"] = initial_state_v2(memory, registers, pc0, sp_initial, stack_limit)
            st.session_state[f"{key}_history"] = []
            st.rerun()

    history = st.session_state.get(f"{key}_history", [])
    if history:
        st.divider()
        st.markdown("**Most recent cycle**")
        last = history[-1]
        st.code(f"{last['disassembly']}\n  " + "\n  ".join(m["action"] for m in last["execute"]["microops"]), language=None)

    if state["halted"]:
        st.success("Program halted. Trace the frame view above: every CALL grew it by one, every RET shrank it - and each RET returned to exactly the address its own matching CALL had pushed, never a different one.")

    if config.get("show_recursion_note", True):
        st.divider()
        guidance_panel.render_explanation(
            "**Recursion is not a new mechanism** - it's a procedure whose own code happens to CALL itself. Every recursive call pushes ANOTHER return address onto the exact same stack, exactly like calling any other procedure; the stack is what makes it possible to unwind correctly back through every nested call, in reverse order."
        )
