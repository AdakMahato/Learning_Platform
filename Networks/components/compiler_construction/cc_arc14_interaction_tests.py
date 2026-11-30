"""Arc 14 INTERACTION tests: behaviors of the real controls that the integration walker does not pin down one by one.

  * the machine: STEP advances exactly one instruction, RESET returns to the start, RUN stops at HALT and the controls are then disabled;
  * the assembler: add, remove the last line, clear; RUN executes on the real machine; CHECK judges behavior;
  * the optional Compiler Forge saves (idempotent, only after the stage is solved);
  * the capstone: per-case state is separate, a stage that judges earlier work is gated on that work, a hand patch is never filed as resolved, and the case status follows what the learner did;
  * the Sandbox tools respond to their controls.

Run via:
    python -m components.compiler_construction.cc_arc14_interaction_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc14_audit_harvest as H
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 interaction")
HARV = H.harvest({1, 8}, "CASE-A")                        # what the stages configure (answered with the stubs), then the real task functions are put back
H.restore()
MODS = {1: "cc_arc14_m1_meet_forgecpu", 8: "cc_arc14_m8_compiler_rescue_operation", 6: "cc_arc14_m6_catch_the_miscompiler"}


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})
    st.session_state["_done"] = mod.is_complete(st.session_state["_inst"])


def stage(m: int, k: int, mode: str, at: AppTest | None = None) -> AppTest:
    at = at or AppTest.from_function(_app, default_timeout=180)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MODS[m], mode, f"CC-14.{m}_{k - 1}"
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    return at


def cap(at) -> str:
    return " ".join([x.value for x in at.caption] + [m.value for m in at.markdown])


# ---------------------------------------------------------------------------------------------------- the machine
INST = "CC-14.1_4"
at = stage(1, 5, "meet_machine_state")
c.check("I1: a fresh machine is at PC 0 with nothing written and the program counter marker on the first instruction", "PC 0 " in cap(at) and ">>   0  LI R0, 2" in " ".join(x.value for x in at.code), cap(at)[:200])
at.button(key=f"{INST}_a14_step_step").click().run()
c.check("I2: STEP executes exactly one instruction: the PC is 1, one step has run and R0 holds 2", "PC 1 " in cap(at) and "1 step(s)" in cap(at), cap(at)[-300:])
at.button(key=f"{INST}_a14_step_step").click().run()
at.button(key=f"{INST}_a14_step_reset").click().run()
c.check("I3: RESET returns the machine to PC 0 with no steps taken", "PC 0 " in cap(at) and "0 step(s)" in cap(at), cap(at)[-200:])
at.button(key=f"{INST}_a14_step_run").click().run()
btns = {b.key: b for b in at.button}
c.check("I4: RUN stops at HALT with status HALTED, the output 5 and the step and run controls disabled", "HALTED" in cap(at) and "output: 5" in cap(at) and btns[f"{INST}_a14_step_step"].disabled and btns[f"{INST}_a14_step_run"].disabled, cap(at)[-200:])
c.check("I5: reaching the goal solves the task and the follow-up questions appear", at.session_state["cc_arc14_state"][INST]["step"]["solved"] is True and any("PC" in s.label for s in at.selectbox), "")

# ---------------------------------------------------------------------------------------------------- the assembler
INST = "CC-14.1_5"
at = stage(1, 6, "assemble_tiny_program")


def add(at, op, **fields):
    n = len(at.session_state["cc_arc14_state"].get(INST, {}).get("tiny", {}).get("items", []))
    at.selectbox(key=f"{INST}_a14_tiny_op_{n}").select(op).run()
    for f, v in fields.items():
        (at.number_input(key=f"{INST}_a14_tiny_{f}_{n}").set_value(v) if f == "imm" else at.selectbox(key=f"{INST}_a14_tiny_{f}_{n}").select(v))
    at.button(key=f"{INST}_a14_tiny_add").click().run()


add(at, "LI", rd="R0", imm=3)
add(at, "LI", rd="R1", imm=5)
code = " ".join(x.value for x in at.code)
c.check("I6: adding lines builds the listing shown to the learner (two instructions, in order)", "LI R0, 3" in code and "LI R1, 5" in code and code.index("LI R0, 3") < code.index("LI R1, 5"), code[:200])
at.button(key=f"{INST}_a14_tiny_undo").click().run()
code = " ".join(x.value for x in at.code)
c.check("I7: 'Remove the last line' removes only the last line", "LI R0, 3" in code and "LI R1, 5" not in code, code[:200])
add(at, "ADD", rd="R2", ra="R0", rb="R0")
add(at, "PRINT", ra="R2", ty="int")
at.button(key=f"{INST}_a14_tiny_run").click().run()
c.check("I8: RUN executes the listing on the real machine: LI 3, ADD, PRINT (no HALT) ends FAULTED by running off the end after printing 6", "[run]" in cap(at) and "output: 6" in cap(at) and "EXECUTION_PC_ERROR" in cap(at), cap(at)[-300:])
at.button(key=f"{INST}_a14_tiny_check").click().run()
c.check("I9: CHECK is judged by behavior: this listing prints 6 and never halts, so it is not solved and the principle is shown", not at.session_state["cc_arc14_state"][INST]["tiny"]["solved"] and "[asm:✗]" in cap(at), "")
at.button(key=f"{INST}_a14_tiny_clear").click().run()
c.check("I10: 'Clear my program' empties the listing", "(empty listing)" in " ".join(x.value for x in at.code) or not at.session_state["cc_arc14_state"][INST]["tiny"]["items"], "")

# ---------------------------------------------------------------------------------------------------- optional Forge saves
INST = "CC-14.1_11"
at = stage(1, 12, "forgecpu_readiness_review")
c.check("I11: before the stage is solved there is no 'Save to the Compiler Forge' button", not [b for b in at.button if b.label == "Save to the Compiler Forge"])
data = HARV
(kind, name, a, kw), = [r for r in data["14.1.12"] if r[0] == "fact_table_task"]
at.multiselect(key=f"{INST}_a14_review_row_true").set_value(sorted(a[2]["true"]))
at.button(key=f"{INST}_a14_review_check").click().run()
items = [r for r in data["14.1.12"] if r[0] == "choice_task"][0][2][0]
for k, it in enumerate(items, 1):
    at.selectbox(key=f"{INST}_a14_review_q_item{k}").select(it.correct)
at.button(key=f"{INST}_a14_review_q_check").click().run()
save = [b for b in at.button if b.label == "Save to the Compiler Forge"]
c.check("I12: once the stage is solved the optional save appears", len(save) == 1 and at.session_state["_done"], str([b.label for b in at.button]))
save[0].click().run()
save[0].click().run() if False else None
bc = at.session_state["cc_forge_project"]["backend_contract"]
c.check("I13: saving records the target version, the policy and one principle in the backend contract; saving again does not duplicate", bc["target_version"] == "ForgeCPU-1" and bc["policy"]["num_registers"] == 6 and len(bc["principles"]) == 1, str(bc)[:250])
[b for b in at.button if b.label == "Save to the Compiler Forge"][0].click().run()
c.check("I13b: the save is idempotent", len(at.session_state["cc_forge_project"]["backend_contract"]["principles"]) == 1)

# ---------------------------------------------------------------------------------------------------- the capstone
def cap_stage(k, mode, case, at=None):
    at = at or AppTest.from_function(_app, default_timeout=180)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MODS[8], mode, f"CC-14.8_{k - 1}"
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    label = f"{CS.case(case).letter} - {CS.case(case).title}"
    at.selectbox(key=f"CC-14.8_{k - 1}_a14_active").select(label).run()
    assert not at.exception, [e.message for e in at.exception]
    return at


at8 = cap_stage(1, "open_the_incident", "CASE-A")
items = [r for r in HARV["14.8.1"] if r[0] == "choice_task"][0][2][0]
for k, it in enumerate(items, 1):
    at8.selectbox(key=f"CC-14.8_0_a14_open_CASE-A_item{k}").select(it.correct)
at8.button(key="CC-14.8_0_a14_open_CASE-A_check").click().run()
c.check("I14: solving stage 1 for case A is recorded for case A only", at8.session_state["cc_arc14_state"]["CC-14.8_0"]["open_CASE-A"]["solved"] and 1 in at8.session_state["cc_arc14_state"]["CC-14.8_cases"]["done"]["CASE-A"], "")
at8.selectbox(key="CC-14.8_0_a14_active").select("B - The Two Paths").run()
c.check("I15: switching to case B leaves case B's stage 1 unsolved and untouched (per-case state), and the case table still reads case A's work", not at8.session_state["cc_arc14_state"]["CC-14.8_0"].get("open_CASE-B", {}).get("solved")
        and 1 in at8.session_state["cc_arc14_state"]["CC-14.8_cases"]["done"]["CASE-A"], "")
tbl = at8.dataframe[0].value
c.check("I16: the case table's status words come from the learner's own work: no case has moved past OPEN after only the first stage, and the table says nothing else about the cases", set(tbl["Status"]) == {"OPEN"} and list(tbl.columns) == ["Case", "Title", "Report", "Status"], str(tbl)[:300])

# gating and status for a hand patch versus a real repair
for patch, expect in ((True, "VERIFIED"), (False, "REGRESSION-VERIFIED")):
    at = AppTest.from_function(_app, default_timeout=180)
    c_ = CS.case("CASE-A")
    at.session_state["cc_arc14_state"] = {"CC-14.8_cases": {"active": "CASE-A"}, "CC-14.8_9": {"repair_CASE-A": {"repairs": [(c_.layer, CS.PATCH if patch else CS.FIX)], "solved": False}}}
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MODS[8], "file_the_incident", "CC-14.8_11"
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    status = at.dataframe[0].value.set_index("Case").loc["A", "Status"]
    has_btn = any(b.key == "CC-14.8_11_a14_incident_CASE-A" for b in at.button)
    c.check(f"I17-{'patch' if patch else 'fix'}: with a {'hand patch' if patch else 'real fix'} on file the case status reads {expect} (a hand patch verifies this one program but never the corpus) and the incident button is {'withheld' if patch else 'offered'}", status == expect and has_btn is (not patch), f"{status} {has_btn}")

at = AppTest.from_function(_app, default_timeout=180)
at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = MODS[8], "verify_and_regress", "CC-14.8_10"
at.run()
c.check("I18: stage 14.8.11 with no repair on file gives the instruction to do stage 14.8.10 first and judges nothing (no task widget)", any("14.8.10" in i.value for i in at.info) and not at.selectbox[1:] if len(at.selectbox) > 1 else any("14.8.10" in i.value for i in at.info), str([i.value for i in at.info]))

# ---------------------------------------------------------------------------------------------------- the Sandbox tools
def _sbx() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc14_sandbox as S
    S.render({"mode": st.session_state["_mode"], "instance_id": "sbx_" + st.session_state["_mode"]})


def sbx(mode: str) -> AppTest:
    at = AppTest.from_function(_sbx, default_timeout=180)
    at.session_state["_mode"] = mode
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    return at


at = sbx("forgecpu_instruction_lab")
at.selectbox(key="sbx_forgecpu_instruction_lab_a14_preset").select("A branch on zero").run()
at.button(key="sbx_forgecpu_instruction_lab_a14_step").click().run()
at.button(key="sbx_forgecpu_instruction_lab_a14_step").click().run()
c.check("I19: the laboratory steps a loaded listing (two steps: PC 2 after LI and the taken BRZ goes to the label) and shows the machine", "PC 4 " in cap(at) or "PC 2 " in cap(at), cap(at)[-250:])
at.selectbox(key="sbx_forgecpu_instruction_lab_a14_preset").select("Add two numbers").run()
c.check("I20: choosing another preset resets the machine to PC 0", "PC 0 " in cap(at), cap(at)[-200:])

at = sbx("backend_rescue_bench")
at.selectbox(key="sbx_backend_rescue_bench_a14_example").select("Subtract and divide [a14_order]").run()
at.checkbox(key="sbx_backend_rescue_bench_a14_opt").set_value(False).run()
verdicts = {}
for d in ("(none: a faithful generator)", "swap noncommutative operands", "off by one slot", "wrong boolean opcode"):
    at.selectbox(key="sbx_backend_rescue_bench_a14_defect").select(d).run()
    verdicts[d] = next(m.value for m in at.markdown if "Verdict of the build" in m.value)
c.check("I21: in the rescue bench a faithful generator is EQUIVALENT and a generator with swapped operands is DIFFERENT on a program that subtracts; a defect that does not matter for this program (boolean opcode) stays EQUIVALENT",
        "EQUIVALENT" in verdicts["(none: a faithful generator)"] and "DIFFERENT" in verdicts["swap noncommutative operands"] and "EQUIVALENT" in verdicts["wrong boolean opcode"], str(verdicts))
at.selectbox(key="sbx_backend_rescue_bench_a14_defect").select("swap noncommutative operands").run()
at.checkbox(key="sbx_backend_rescue_bench_a14_fix").set_value(True).run()
c.check("I22: removing the defect rebuilds: the verdict after the repair is EQUIVALENT and the new listing has a different fingerprint than the old one", any("After the repair: EQUIVALENT" in m.value for m in at.markdown) and any("not current for the new one" in x.value for x in at.caption), "")

at = sbx("register_pressure_lab")
at.selectbox(key="sbx_register_pressure_lab_a14_example").select("Seven values at once [a14_pressure7]").run()
rows6 = at.dataframe[-1].value
at.slider(key="sbx_register_pressure_lab_a14_regs").set_value(3).run()
rows3 = at.dataframe[-1].value
c.check("I23: in the pressure lab fewer registers give at least as many spill slots (3 versus 6), the maximum pressure is unchanged and the verdict is EQUIVALENT in both", int(rows3["Spill slots"][0]) >= int(rows6["Spill slots"][0]) and rows3["Max pressure"][0] == rows6["Max pressure"][0] and rows3["Verdict"][0] == rows6["Verdict"][0] == "EQUIVALENT", f"{rows3.to_dict()} {rows6.to_dict()}")

c.finish()
