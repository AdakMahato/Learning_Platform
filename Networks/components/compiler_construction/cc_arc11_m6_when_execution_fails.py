"""Mission 11.6 "When Execution Fails": runtime faults, evidence, diagnosis, repair, replay.

Stage modes (config["mode"]):

    not_every_failure 11.6.1    fault_record 11.6.2        division_by_zero 11.6.3    invalid_pc 11.6.4
    missing_target    11.6.5    uninitialized 11.6.6       inactive_storage 11.6.7    typed_operand 11.6.8
    first_bad_step    11.6.9    repair_execution 11.6.10   replay_after_repair 11.6.11  incident_evidence 11.6.12

A RUNTIME fault is something that goes wrong while the machine EXECUTES a program the earlier stages accepted. Lexical, syntax, semantic and IR-validation problems happen
before the machine exists. A fault never erases the successful trace prefix: the steps before it are still evidence.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_fixtures as F9
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_faults as FL
from components.compiler_construction import cc_arc11_fixtures as F
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_mission_kit as mk
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

NAMESPACE = "cc_arc11_m6"
YES, NO = "yes", "no"
NEVER_RUNS, RUNS = "never reaches the machine (an earlier stage rejects it)", "reaches the machine"


def _fault_run(p: MD.ExecutionProgram) -> M.RunResult:
    return M.execute(p)


def not_every_failure(ctx: mk.Ctx) -> None:
    ctx.header("🚦", "Not Every Failure Happens While Running", "A program can fail at many points between source text and execution. Which of these ever reach the machine at all?")
    cases = [("a program with a syntax error", F9.INVALID_SOURCES["syntax"]), ("a program that uses an undeclared variable", F9.INVALID_SOURCES["undeclared"]),
             ("a program that assigns a boolean to an int variable", F9.INVALID_SOURCES["type_mismatch"]), ("a valid program that divides by zero when it runs", F.source_of("divzero")),
             ("a valid program that prints 3", F.source_of("first"))]
    items = []
    for label, src in cases:
        ui.show_source(src, label.capitalize())
        items.append(ui.Item(f"{label.capitalize()}:", (NEVER_RUNS, RUNS), RUNS if PR.prepare(src).ready else NEVER_RUNS, "The machine only receives programs the lexer, parser, semantic analysis and IR stages accepted; a failure there is not a runtime fault."))
    solved = ui.choice_task(ctx.inst, "stage", items)
    ctx.complete_if(solved, "Separated failures before execution from failures during execution.")


def fault_record(ctx: mk.Ctx) -> None:
    ctx.header("🗃️", "Meet the Runtime Fault Record", "When an instruction cannot execute, the machine does not crash: it records a structured FAULT and stops. Read the record of this run.")
    p = ctx.prog("ex_capstone_zero")
    run = M.execute(p)
    f = run.final.fault
    ui.show_source(p.source)
    ui.show_program(p)
    V.fault_evidence_inspector(ctx.inst, run, name="fault")
    items = [ui.Item("Which fault category is recorded?", tuple(MD.FAULT_CODES), f.code, "Match what went wrong to its category."),
             ui.Item("At which step did the fault happen?", mk.numeric_options(f.step, f.step - 1, f.step + 2), str(f.step), "The fault record names the attempted step."),
             ui.Item("At which pc?", mk.pc_choices(p), str(f.pc), "The fault record names the pc of the faulting instruction."),
             ui.Item("Which instruction faulted?", mk.instr_choices(p), f.instruction, "The fault record quotes the instruction."),
             ui.Item("How many completed steps does the trace still preserve?", mk.numeric_options(f.step, f.step - 1, f.step + 3), str(run.final.step_count), "A fault keeps every successful step before it.")]
    solved = ui.choice_task(ctx.inst, "rec", items)
    ctx.complete_if(solved, "Read a structured runtime fault record.")


def division_by_zero(ctx: mk.Ctx) -> None:
    ctx.header("➗", "Division by Zero", "Run the program. It passed every earlier stage, so this failure belongs to execution. Collect the evidence.")
    p = ctx.prog("ex_capstone_zero")
    ui.show_program(p)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == MD.FAULTED, goal_text="run the program until the machine faults", show=lambda s: mk.show_machine(ctx, s, rail=False, panel=False))
    if not ok or sess.state.fault is None:
        return
    run = mk.session_run(sess)
    V.fault_evidence_inspector(ctx.inst, run, name="fault")
    f = sess.state.fault
    last = run.events[-1]
    divisor = last.reads[1][1]
    items = [ui.Item("What was the divisor?", mk.numeric_options(divisor, 1, 2, 8), str(divisor), "Read the second operand the faulting BIN consumed."),
             ui.Item("Was anything printed before the fault?", (YES, NO), YES if run.final.output else NO, "Look at the output panel."),
             ui.Item("Would an earlier compiler stage have reported this as an error?", (YES, NO), NO, "The program is valid ForgeLang V1: the divisor's value only exists while the machine runs."),
             ui.Item("What is the machine's status now?", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[sess.state.status], "A faulted machine stops.")]
    solved = ui.choice_task(ctx.inst, "dz", items)
    ctx.complete_if(solved, "Collected the evidence for a division-by-zero fault.")


def invalid_pc(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Invalid PC", "Normally the pc always names an instruction. Force it somewhere impossible: set the pc outside the program and press Step.")
    p = ctx.prog("first")

    def show(s: ui.Session) -> None:
        mk.show_machine(ctx, s, rail=False)
        if s.state.running:
            ui.machine_pc_edit(ctx.inst, "m", p, s)

    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.fault is not None and s.state.fault.code == MD.EXECUTION_PC_ERROR, goal_text="set the pc outside the program (for example -1 or past the end + 2) and Step",
                                    allow_run=False, show=show)
    if not ok or sess.state.fault is None:
        return
    run = mk.session_run(sess)
    V.fault_evidence_inspector(ctx.inst, run, name="fault")
    f = sess.state.fault
    at_end = M.step(p, M.set_pc(M.initial_state(p), len(p)))
    items = [ui.Item("Which category was recorded?", tuple(MD.FAULT_CODES), f.code, "The pc was outside the valid positions."),
             ui.Item("Which instruction does the fault event name?", ("(none: there was no instruction to fetch)",) + mk.instr_choices(p), "(none: there was no instruction to fetch)" if f.instruction is None else f.instruction, "With the pc outside the program there is nothing to fetch."),
             ui.Item(f"Is a pc equal to {len(p)} (one past the last instruction) a fault?", (YES, NO), NO if (at_end[0].status == MD.HALTED and at_end[1] is None) else YES, "That position means 'nothing left to run', which is a normal halt."),
             ui.Item("Could the machine reach an invalid pc just by executing this program from the start?", (YES, NO), NO, "Every jump target is the position of a label, so a valid program never leaves the valid positions; the pc had to be edited.")]
    solved = ui.choice_task(ctx.inst, "pc", items)
    ctx.complete_if(solved, "Saw an invalid program counter become a structured fault.")


def missing_target(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Missing Control Target", "Here a JUMP names a label that exists nowhere in the program. Run it and read the evidence.")
    base = ctx.prog("branch_then")
    p = FL.inject(base, FL.MISSING_LABEL)
    ui.show_program(p)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == MD.FAULTED, goal_text="run the program until the machine faults", show=lambda s: mk.show_machine(ctx, s, rail=False, panel=False))
    if not ok or sess.state.fault is None:
        return
    run = mk.session_run(sess)
    V.fault_evidence_inspector(ctx.inst, run, name="fault")
    f = sess.state.fault
    jump = p.instructions[f.pc]
    after = [e for e in run.events if e.pc_before > f.pc]
    items = [ui.Item("Which category was recorded?", tuple(MD.FAULT_CODES), f.code, "A jump needs its target label to resolve to exactly one position."),
             ui.Item("Which label could not be found?", tuple(sorted({i.a.name for i in base.instructions if i.kind == "LABEL"} | {jump.a.name})), jump.a.name, "Read the faulting JUMP's operand."),
             ui.Item("Did any instruction after the JUMP execute?", (YES, NO), YES if after else NO, "A faulted machine stops at the faulting step."),
             ui.Item("How many steps completed before the fault?", mk.numeric_options(f.step, f.step - 1, f.step + 2), str(run.final.step_count), "The successful prefix is preserved.")]
    solved = ui.choice_task(ctx.inst, "tgt", items)
    ctx.complete_if(solved, "Collected the evidence for a missing control target.")


def uninitialized(ctx: mk.Ctx) -> None:
    ctx.header("🕳️", "Uninitialized Runtime Read", "A READ asks a location for its value, but nothing ever stored one there. Run the program and find out why.")
    base = ctx.prog("ex_capstone")
    p = FL.inject(base, FL.DELETE_WRITE)
    ui.show_program(p)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == MD.FAULTED, goal_text="run the program until the machine faults", show=lambda s: mk.show_machine(ctx, s, rail=False, panel=False))
    if not ok or sess.state.fault is None:
        return
    run = mk.session_run(sess)
    V.fault_evidence_inspector(ctx.inst, run, name="fault")
    f = sess.state.fault
    ins = p.instructions[f.pc]
    items = [ui.Item("Which category was recorded?", tuple(MD.FAULT_CODES), f.code, "A read of a location nothing has written yet."),
             ui.Item("Which location was read?", tuple(c for _, c in p.symbol_cells), p.cell_of(ins.a.sid), "The faulting READ names a symbol; the storage map gives its location."),
             ui.Item("At which step did the machine FAULT (the step that could not complete)?", mk.numeric_options(f.step, f.step - 1, f.step + 1), str(f.step), "The fault record names the step where the machine could not continue; the cause may lie earlier."),
             ui.Item("What was the root cause?", ("the initializing WRITE for that symbol never ran (it is missing)", "the storage map is wrong", "the pc was invalid", "the output was full"), "the initializing WRITE for that symbol never ran (it is missing)", "A location holds a value only after a WRITE stores one.")]
    solved = ui.choice_task(ctx.inst, "uninit", items)
    ctx.complete_if(solved, "Traced an uninitialized read to its missing store.")


def inactive_storage(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Inactive Storage Access", "A symbol's storage is only usable while its scope is active. Here an instruction reaches for storage after the block that owns it has ended.")
    base = ctx.prog("nested_scope")
    p = FL.inject(base, FL.INACTIVE_READ)
    ui.show_source(base.source, "SOURCE (the intended meaning)")
    ui.show_program(p)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == MD.FAULTED, goal_text="run the program until the machine faults", show=lambda s: mk.show_machine(ctx, s, rail=False, panel=False))
    if not ok or sess.state.fault is None:
        return
    run = mk.session_run(sess)
    V.fault_evidence_inspector(ctx.inst, run, name="fault")
    f = sess.state.fault
    ins = p.instructions[f.pc]
    active = p.chain(p.scope_of_instr[f.pc])
    items = [ui.Item("Which category was recorded?", tuple(MD.FAULT_CODES), f.code, "The storage's scope is not active at that instruction."),
             ui.Item("Which symbol's storage was touched?", tuple(s for s, _ in p.symbol_cells), ins.a.sid, "Read the faulting instruction's symbol operand."),
             ui.Item("Which scopes are active at the faulting instruction? (select all)", tuple(s for s, _ in p.scope_parents), tuple(active), "The scope of the instruction and every scope that encloses it.", multi=True),
             ui.Item("Why is the access invalid?", ("the symbol's declaring scope is not active at that instruction", "the location holds no value", "the label does not exist", "the pc is outside the program"), "the symbol's declaring scope is not active at that instruction", "Storage lives with its scope: outside the block, its symbols are inactive.")]
    solved = ui.choice_task(ctx.inst, "inact", items)
    ctx.complete_if(solved, "Read an inactive-storage fault.")


def typed_operand(ctx: mk.Ctx) -> None:
    ctx.header("🔠", "Malformed or Wrongly Typed Operand", "An instruction needs operands of a particular type. Here a boolean operation receives an integer. Run it and read the evidence.")
    base = ctx.prog("calc")
    p = FL.inject(base, FL.TYPE_ERROR)
    ui.show_program(p)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == MD.FAULTED, goal_text="run the program until the machine faults", show=lambda s: mk.show_machine(ctx, s, rail=False, panel=False))
    if not ok or sess.state.fault is None:
        return
    run = mk.session_run(sess)
    V.fault_evidence_inspector(ctx.inst, run, name="fault")
    f = sess.state.fault
    last = run.events[-1]
    items = [ui.Item("Which category was recorded?", tuple(MD.FAULT_CODES), f.code, "An operand had the wrong type for its operator."),
             ui.Item("Which instruction faulted?", mk.instr_choices(p), f.instruction, "Read the fault record."),
             ui.Item("What value did its operand hold?", ("1", "true", "0", ui.UNDEFINED), mk.vt(last.reads[0][1]), "Read the operand the faulting step consumed."),
             ui.Item("Was the output printed BEFORE the fault lost?", (YES, NO), NO if run.final.output else YES, "The earlier PRINT already ran: a fault preserves the successful prefix, including its output.")]
    solved = ui.choice_task(ctx.inst, "typ", items)
    ctx.complete_if(solved, "Read a runtime type error.")


def first_bad_step(ctx: mk.Ctx) -> None:
    ctx.header("📌", "Locate the First Bad Step", "Two broken executions of the same intended program. For each, compare with the expected execution and find the FIRST step where they differ.")
    items = []
    for n, case_id in enumerate(("uninitialized", "missing_output"), 1):
        canon, bad = FL.build_case(case_id)
        exp, act = M.execute(canon), M.execute(bad)
        k = C.first_divergence(act, exp)
        cat = C.classify_failure(act, exp)
        with st.expander(f"Case {n}: expected execution vs broken execution", expanded=(n == 1)):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Expected**")
                st.dataframe(ui.trace_rows(exp), hide_index=True, width="stretch")
            with c2:
                st.markdown("**Broken**")
                st.dataframe(ui.trace_rows(act), hide_index=True, width="stretch")
        steps = tuple(f"step {i}" for i in range(max(len(exp.events), len(act.events)) + 1))
        items.append(ui.Item(f"Case {n}: at which step does the broken execution first differ?", steps, f"step {k}", "Walk both traces from step 0; the first differing instruction, effect or next pc is the divergence."))
        items.append(ui.Item(f"Case {n}: how does it fail?", tuple(MD.INCIDENT_CATEGORIES), cat, "A faulted machine names its fault; a machine that halts normally with different printed values differs in its output."))
    solved = ui.choice_task(ctx.inst, "first", items)
    ctx.complete_if(solved, "Located the first divergent step in two broken executions.")


def repair_execution(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair the Broken Execution", "This program faults because an instruction is missing. Diagnose it, repair it with ONE edit, and let the real machine re-run it.")
    canon, bad = FL.build_case("uninitialized")
    ui.show_source(canon.source, "SOURCE (the intended meaning)")
    solved, _ = ui.machine_repair_task(ctx.inst, "fix", canon, bad)
    ctx.complete_if(solved, "Diagnosed and repaired a runtime fault, verified by the machine.")
    mk.incident_from_log(ctx, "cc11_uninitialized", "A Read Before Any Write", MD.UNINITIALIZED_STORAGE, "fix", source=canon.source, construct="READ of an uninitialized location",
                         invariant=MD.FAULT_INVARIANT[MD.UNINITIALIZED_STORAGE], assumption="The program was complete because every statement had been lowered.",
                         takeaway="A location holds a value only after a WRITE stores one: a missing initializing store becomes a runtime fault at the first read.")


def replay_after_repair(ctx: mk.Ctx) -> None:
    ctx.header("⏪", "Replay After Repair", "A repair is only verified when the machine runs the repaired program again from the beginning. Replay YOUR repaired program from the previous stage.")
    prev = ui.state(ctx.stage_inst(10)).get("fix", {})
    canon, _ = FL.build_case("uninitialized")
    if not prev.get("solved"):
        st.info("Complete stage 11.6.10 first - this stage replays the repair you built there.")
        return
    repaired = prev["versions"][-1]

    def goal(s: ui.Session) -> bool:
        acts = ui.state(ctx.inst).get("m", {}).get("actions", [])
        return any(a[0] == "reset" for a in acts) and s.state.status == MD.HALTED and any(a[0] == "run" for a in acts[acts.index(next(a for a in acts if a[0] == "reset")):])

    ok, sess = ui.machine_goal_task(ctx.inst, "m", repaired, goal, goal_text="press Replay (reset and run again) until the repaired program halts", show=lambda s: mk.show_machine(ctx, s, rail=False))
    if not ok:
        return
    exp, run = M.execute(canon), M.execute(repaired)
    twice = C.compare_runs(M.replay(repaired), M.replay(repaired)).trace_equal
    items = [ui.Item("Does the replayed repaired program finish with the same status as the expected execution?", (YES, NO), YES if run.final.status == exp.final.status else NO, "A verified repair restores the expected behavior."),
             ui.Item("Does it print the same output as the expected execution?", (YES, NO), YES if run.output == exp.output else NO, "Compare the two outputs."),
             ui.Item("If you replay the repaired program a second time, will the trace be identical to the first replay?", (YES, NO), YES if twice else NO, "The machine is deterministic."),
             ui.Item("Is the repair verified by the fact that the program 'looks right'?", (YES, NO), NO, "Only a re-run on the machine verifies a repair.")]
    solved = ui.choice_task(ctx.inst, "rep", items)
    ctx.complete_if(solved, "Replayed a repaired program and verified it.")


def incident_evidence(ctx: mk.Ctx) -> None:
    ctx.header("📝", "Write the Incident Evidence", "An incident report is only as good as its evidence. For this faulted run, decide what belongs in the report.")
    base = ctx.prog("branch_then")
    p = FL.inject(base, FL.MISSING_LABEL)
    run = M.execute(p)
    f = run.final.fault
    ui.show_program(p)
    V.fault_evidence_inspector(ctx.inst, run, name="fault")
    relevant = ("the fault category", "the faulting step number", "the faulting pc", "the faulting instruction", "how many steps completed before the fault")
    irrelevant = ("the colour of the status text", "the browser window width", "the label of the Step button")
    items = [ui.Item("Which evidence belongs in the incident report? (select all)", relevant + irrelevant, relevant, "A report records what the machine and trace established, not how it was displayed.", multi=True),
             ui.Item("The category to record is", tuple(MD.FAULT_CODES), f.code, "Use the recorded fault category."),
             ui.Item("The step to record is", mk.numeric_options(f.step, f.step - 1, f.step + 1), str(f.step), "The fault record names it."),
             ui.Item("The instruction to record is", mk.instr_choices(p), f.instruction, "The fault record quotes it.")]
    solved = ui.choice_task(ctx.inst, "ev", items)
    ctx.complete_if(solved, "Collected incident evidence from a real fault record.")
    mk.incident_from_run(ctx, "cc11_fault_evidence", "A Jump With Nowhere To Go", run, source=base.source, construct="JUMP to a missing label", assumption="The jump target existed because the listing contained labels.",
                         takeaway="A control transfer must resolve to exactly one label position; an unresolved target is a runtime fault with a preserved trace prefix.")
    mk.save_to_forge(ctx, principles=(("RUNTIME_FAULTS", "A runtime fault is a structured record (category, step, pc, instruction) with a preserved trace prefix; it is different from errors found before execution."),), model=True)


MODES = {"not_every_failure": not_every_failure, "fault_record": fault_record, "division_by_zero": division_by_zero, "invalid_pc": invalid_pc, "missing_target": missing_target,
         "uninitialized": uninitialized, "inactive_storage": inactive_storage, "typed_operand": typed_operand, "first_bad_step": first_bad_step, "repair_execution": repair_execution,
         "replay_after_repair": replay_after_repair, "incident_evidence": incident_evidence}
render, is_complete = mk.component(NAMESPACE, MODES)
