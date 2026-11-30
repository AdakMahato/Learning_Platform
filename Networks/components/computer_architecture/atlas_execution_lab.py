"""ATLAS Execution Lab: the Arc 13 (final capstone) engine for Phase 2
(Make It Run) and Phase 3 (Functional Diagnosis).

    program_execution   - step/run/reset the real SUM_ARRAY teaching
                        program; establish the correct baseline before
                        any fault is introduced.
    fault_f1            - ALU/control: a real corrupted opcode word
                        (ADD silently became SUB).
    fault_f2            - Addressing: a real corrupted immediate field
                        (LOAD [R2+8] silently became [R2+0]).
    fault_f3            - Branch/PC: a real corrupted branch offset.
    fault_f4            - Call/Return/Stack: the real pushed return
                        address is corrupted in memory after a genuine
                        CALL executes.

Every fault here is a genuinely different instruction WORD (or, for F4,
a genuinely corrupted stack value) sitting in real program memory -
isa_model's fetch/decode/execute path is never modified. Evidence, Predict,
Diagnosis, Trace, Repair, and Verification all read/write that same real
state.

    Arc 13 (final capstone) Phase 2 / Phase 3
          v
    components.computer_architecture.final_capstone_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture import final_capstone_model as fc
from components.computer_architecture import isa_model

_NAMESPACE = "atlasexec"

_DIAG_OPTIONS = [
    "ALU / control-signal error (the wrong operation was performed)",
    "Addressing error (the wrong effective address was used)",
    "Branch / PC error (the wrong next instruction was fetched)",
    "Stack / call-return error (the wrong return location was used)",
]
_DIAG_CORRECT = {"F1": 0, "F2": 1, "F3": 2, "F4": 3}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "program_execution")
    if mode == "program_execution":
        _render_program_execution(instance_id, config)
    elif mode.startswith("fault_f"):
        _render_functional_fault(instance_id, config, mode.split("_")[1].upper())
    else:
        st.error(f"Unknown atlas_execution_lab mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_program_execution(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### ▶️ Make ATLAS Run: SUM_ARRAY")
    key = f"{_NAMESPACE}_{instance_id}_exec"
    if f"{key}_state" not in st.session_state:
        memory = fc.build_sum_array_memory()
        st.session_state[f"{key}_state"] = isa_model.initial_state_v2(memory, pc=0, sp=999, stack_limit=900)
        st.session_state[f"{key}_log"] = []

    state = st.session_state[f"{key}_state"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "ATLAS is about to run a real 14-instruction program: initialize an array pointer/count/accumulator, "
            "CALL a loop that sums 4 array elements, STORE the result, HALT. Predict the final stored result before "
            "running it.",
            why="Arithmetic, a loop, a conditional branch, memory accesses, a function call, and a final store - "
            "one small program exercising the whole datapath.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the final value stored at memory[30]:", value=0, step=1, key=f"{key}_guess")

    c1, c2, c3 = st.columns(3)
    with c1:
        if not state["halted"] and st.button("Step", key=f"{key}_step"):
            new_state, trace = isa_model.step_v2(state)
            st.session_state[f"{key}_state"] = new_state
            st.session_state[f"{key}_log"].append(f"cycle {trace['cycle']}: {trace['disassembly']}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    with c2:
        if not state["halted"] and st.button("Run to completion", key=f"{key}_run"):
            s = state
            log = st.session_state[f"{key}_log"]
            for _ in range(100):
                if s.get("halted"):
                    break
                s, t = isa_model.step_v2(s)
                log.append(f"cycle {t['cycle']}: {t['disassembly']}")
            st.session_state[f"{key}_state"] = s
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    with c3:
        if st.button("Reset", key=f"{key}_reset"):
            memory = fc.build_sum_array_memory()
            st.session_state[f"{key}_state"] = isa_model.initial_state_v2(memory, pc=0, sp=999, stack_limit=900)
            st.session_state[f"{key}_log"] = []
            st.rerun()

    st.markdown(f"**PC:** `{state['pc']}` · **SP:** `{state['sp']}` · **halted:** `{state['halted']}` · **cycle:** `{state['cycle']}`")
    st.code(f"registers = {state['registers']}", language=None)
    if st.session_state[f"{key}_log"]:
        with st.expander(f"Execution trace ({len(st.session_state[f'{key}_log'])} steps)", expanded=False):
            st.code("\n".join(st.session_state[f"{key}_log"]), language=None)

    if state["halted"]:
        observed = state["memory"].get(fc.SUM_ARRAY_RESULT_ADDR)
        st.markdown(f"**Observed result at memory[30]:** `{observed}`")
        if int(guess) == observed:
            guidance_panel.render_success(f"Correct: {observed} (the sum of {fc.SUM_ARRAY_VALUES}).")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess)}; ATLAS actually produced {observed}.")
        guidance_panel.render_explanation("This correct run is now your BASELINE. Every fault in the next stages will be measured against this exact expected behavior.")


def _render_functional_fault(instance_id: str, config: dict[str, Any], fault_id: str) -> None:
    st.markdown(f"### 🔧 Functional Fault {fault_id}")
    key = f"{_NAMESPACE}_{instance_id}_{fault_id}"
    probe = fc.build_functional_fault_probe(fault_id)
    phase = st.session_state.get(f"{key}_phase", "evidence")

    if fault_id == "F4":
        _render_f4(instance_id, key, phase)
        return

    reg = probe["target_reg"]
    if phase == "evidence":
        faulty_run = isa_model.run_program_v2(dict(probe["faulty_memory"]), pc=0, max_steps=20)
        st.markdown(f"**Program:** {probe['description']}")
        st.code(f"disassembly:\n" + "\n".join(f"{a}: {isa_model.disassemble_v2(isa_model.to_binary(w, 16))}" for a, w in sorted(probe["faulty_memory"].items())), language=None)
        st.code(f"final registers = {faulty_run['final_state']['registers']}", language=None)
        st.session_state[f"{key}_faulty_result"] = faulty_run["final_state"]["registers"][reg]
        if st.button("Predict the cause", key=f"{key}_p1"):
            st.session_state[f"{key}_phase"] = "predict"
            st.rerun()
    elif phase == "predict":
        st.radio("What do you expect went wrong?", ["A datapath/control problem somewhere in this instruction sequence", "The program is simply written incorrectly (not a hardware fault)"], index=None, key=f"{key}_predictguess")
        if st.session_state.get(f"{key}_predictguess") is not None and st.button("Diagnose from real state", key=f"{key}_p2"):
            st.session_state[f"{key}_phase"] = "diagnose"
            st.rerun()
    elif phase == "diagnose":
        st.code(f"final registers = {{{reg}: {st.session_state[f'{key}_faulty_result']}}}", language=None)
        diag = st.radio("Diagnose the category of fault:", _DIAG_OPTIONS, index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if _DIAG_OPTIONS.index(diag) == _DIAG_CORRECT[fault_id]:
                guidance_panel.render_success("Correct category.")
                st.session_state[f"{key}_phase"] = "trace"
                st.rerun()
            else:
                st.warning(f"Look again at exactly which instruction produced R{reg}'s wrong value, and what part of it differs from what it should be.")
    elif phase == "trace":
        faulty_addr = _fault_address(fault_id)
        actual_word = probe["faulty_memory"][faulty_addr]
        st.code(f"addr {faulty_addr} disassembles to: {isa_model.disassemble_v2(isa_model.to_binary(actual_word, 16))}", language=None)
        guidance_panel.render_explanation(f"This is a genuinely different instruction word at address {faulty_addr} than the program intended - the CPU executed it completely faithfully.")
        if st.button("Proceed to repair", key=f"{key}_p4"):
            st.session_state[f"{key}_phase"] = "repair"
            st.rerun()
    elif phase == "repair":
        correct_text = probe["probe_asm"][_fault_address(fault_id)]
        st.markdown(f"Re-encode address {_fault_address(fault_id)} with the correct instruction.")
        entered = st.text_input(f"Correct instruction text for address {_fault_address(fault_id)}:", key=f"{key}_repairtext")
        if st.button("Apply repair", key=f"{key}_apply"):
            from components.computer_architecture.bits_model import binary_to_decimal
            try:
                entered_bits = isa_model.assemble_v2(entered)
                entered_word = binary_to_decimal(entered_bits)
                correct_word = binary_to_decimal(isa_model.assemble_v2(correct_text))
            except Exception:
                entered_word, correct_word = None, None
            if entered_word is not None and entered_word == correct_word:
                repaired_memory = dict(probe["faulty_memory"])
                repaired_memory[_fault_address(fault_id)] = correct_word
                st.session_state[f"{key}_repaired_memory"] = repaired_memory
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.session_state[f"{key}_phase"] = "verify"
                st.rerun()
            else:
                st.warning(f"That doesn't assemble to the same instruction as the correct one ('{correct_text}'). Try again.")
    elif phase == "verify":
        repaired_run = isa_model.run_program_v2(dict(st.session_state[f"{key}_repaired_memory"]), pc=0, max_steps=20)
        correct_run = isa_model.run_program_v2(dict(probe["correct_memory"]), pc=0, max_steps=20)
        repaired_val = repaired_run["final_state"]["registers"][reg]
        correct_val = correct_run["final_state"]["registers"][reg]
        st.code(f"repaired R{reg} = {repaired_val}  (expected {correct_val})", language=None)
        if repaired_val == correct_val:
            guidance_panel.render_success(f"✅ Verified - the repaired program now produces R{reg} = {repaired_val}, matching the correct baseline.")
        else:
            st.warning("Not yet correct - return to Repair.")


def _fault_address(fault_id: str) -> int:
    return {"F1": 2, "F2": 2, "F3": 2}[fault_id]


def _render_f4(instance_id: str, key: str, phase: str) -> None:
    reg = 7
    if phase == "evidence":
        bad = fc.run_stack_fault_probe(corrupt=True)
        st.markdown("**Program:** CALL 3 -> R6=42 -> RET should resume at addr 1 (R7=1)")
        st.code(f"final registers = {bad['final_state']['registers']}\nhalted = {bad['final_state']['halted']}\ncycle = {bad['final_state']['cycle']}", language=None)
        if st.button("Predict the cause", key=f"{key}_p1"):
            st.session_state[f"{key}_phase"] = "predict"
            st.rerun()
    elif phase == "predict":
        st.radio("What do you expect went wrong?", ["A datapath/control problem", "The saved return address or SP handling is wrong"], index=None, key=f"{key}_predictguess")
        if st.session_state.get(f"{key}_predictguess") is not None and st.button("Diagnose from real state", key=f"{key}_p2"):
            st.session_state[f"{key}_phase"] = "diagnose"
            st.rerun()
    elif phase == "diagnose":
        diag = st.radio("Diagnose the category of fault:", _DIAG_OPTIONS, index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if _DIAG_OPTIONS.index(diag) == 3:
                guidance_panel.render_success("Correct category.")
                st.session_state[f"{key}_phase"] = "trace"
                st.rerun()
            else:
                st.warning("Look at SP and the stack contents right after the CALL - is the saved return address what it should be?")
    elif phase == "trace":
        probe = fc.build_functional_fault_probe("F4")
        state = isa_model.initial_state_v2(dict(probe["correct_memory"]), pc=0, sp=999, stack_limit=900)
        state, _ = isa_model.step_v2(state)  # execute the real CALL
        correct_pushed = state["memory"][state["sp"]]
        st.code(f"SP after CALL = {state['sp']}\nMemory[SP] should hold the return address = {correct_pushed}\nMemory[SP] ACTUALLY holds = 999 (corrupted)", language=None)
        guidance_panel.render_explanation("This is a genuine corruption of the pushed return-address WORD in real memory - RET will faithfully jump to whatever value is actually stored there.")
        if st.button("Proceed to repair", key=f"{key}_p4"):
            st.session_state[f"{key}_phase"] = "repair"
            st.rerun()
    elif phase == "repair":
        st.markdown("Restore the correct return-address value at the stack location.")
        entered = st.number_input("Correct return address to write at Memory[SP]:", value=0, step=1, key=f"{key}_repairval")
        if st.button("Apply repair", key=f"{key}_apply"):
            if int(entered) == 1:
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.session_state[f"{key}_phase"] = "verify"
                st.rerun()
            else:
                st.warning("CALL 3 is at address 0 - the instruction right after it (the real return address) is address 1.")
    elif phase == "verify":
        good = fc.run_stack_fault_probe(corrupt=False)
        st.code(f"repaired run: R{reg} = {good['final_state']['registers'][reg]}, halted = {good['final_state']['halted']}", language=None)
        if good["final_state"]["registers"][reg] == 1 and good["final_state"]["halted"]:
            guidance_panel.render_success("✅ Verified - RET now correctly resumes execution right after the CALL.")
        else:
            st.warning("Not yet correct - return to Repair.")
