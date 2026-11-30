"""Mission 11.8 "The Execution Review": the capstone. An execution has gone wrong; investigate it end to end and verify the repair.

Stage modes (config["mode"]):

    read_case 11.8.1       expected_behavior 11.8.2   starting_state 11.8.3     first_step 11.8.4
    replay_trace 11.8.5    localize 11.8.6            classify 11.8.7           propose_repair 11.8.8
    apply_repair 11.8.9    rerun 11.8.10              verify 11.8.11            submit_dossier 11.8.12

The learner opens ONE case file (six deterministic cases: a wrong branch, a wrong read, a missing store, a jump with no target, a hidden extra step, a missing output).
Everything downstream is derived from the learner's own work: the case they open, the snapshot they reconstruct, the repair they apply to the real program and the machine's
re-run of THAT repaired program. `execution_ready` is recorded only after every stage was solved, the repair is verified by the machine, and the dossier is submitted.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_faults as FL
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_mission_kit as mk
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_paths as PA
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction import cc_arc11_visuals as V

NAMESPACE = "cc_arc11_m8"
YES, NO = "yes", "no"
FILE_LABEL = "File the execution review in the Compiler Forge"
OPEN_LABEL = "Open this case file"
NO_CASE = "Open a case file in stage 11.8.1 first - every later stage investigates the case you opened."


# ------------------------------------------------------------------------------------------------ the opened case
def _case(ctx: mk.Ctx) -> FL.Case | None:
    rec = ui.state(ctx.stage_inst(1)).get("case")
    return FL.case_of(rec["case_id"]) if rec else None


def _programs(case: FL.Case):
    canon, bad = FL.build_case(case.case_id)
    return canon, bad, M.execute(canon), M.execute(bad)


def _need(ctx: mk.Ctx, stages: tuple[int, ...]) -> bool:
    missing = [k for k in stages if not any(v.get("solved") for v in ui.state(ctx.stage_inst(k)).values() if isinstance(v, dict))]
    if missing:
        st.info(f"Complete stage(s) {', '.join(f'11.8.{k}' for k in missing)} first - this stage works on the investigation you built there.")
        return False
    return True


def _opened(ctx: mk.Ctx) -> FL.Case | None:
    case = _case(ctx)
    if case is None:
        st.info(NO_CASE)
    return case


def _learner_repair(ctx: mk.Ctx):
    """The learner's own repaired program (their last version in stage 11.8.9), or None."""
    s = ui.state(ctx.stage_inst(9)).get("fix", {})
    return s["versions"][-1] if s.get("solved") and len(s.get("versions", [])) > 1 else None


def divergence_kind(actual: M.RunResult, expected: M.RunResult, k: int | None) -> str:
    if k is None:
        return "nothing differs"
    if k >= len(actual.events) or k >= len(expected.events):
        return "one execution ends while the other continues"
    a, b = actual.events[k], expected.events[k]
    if a.instruction != b.instruction:
        return "a different instruction executes"
    if a.writes != b.writes or a.output != b.output or a.fault != b.fault or a.reads != b.reads:
        return "the same instruction has a different effect"
    return "the next pc differs"


DIV_KINDS = ("a different instruction executes", "the same instruction has a different effect", "the next pc differs", "one execution ends while the other continues")


# ------------------------------------------------------------------------------------------------ the stages
def read_case(ctx: mk.Ctx) -> None:
    ctx.header("📂", "Read the Case", "The control room reports unexpected behavior. Six case files are open; choose one to investigate. You will carry it through the whole review.")
    st.caption(mk.SCOPE_NOTE)
    s = ui.state(ctx.inst)
    if "case" not in s:
        titles = {c.title: c for c in FL.CASES}
        pick = st.selectbox("Case file", list(titles), index=None, key=ctx.key("case_pick"), placeholder="Choose a case...")
        if pick is not None:
            st.markdown(f"_{titles[pick].blurb}_")
        if st.button(OPEN_LABEL, key=ctx.key("case_open")):
            if pick is None:
                st.warning("Choose a case first.")
            else:
                s["case"] = {"case_id": titles[pick].case_id}
                st.rerun()
        return
    case = FL.case_of(s["case"]["case_id"])
    canon, bad, exp, act = _programs(case)
    st.markdown(f"**Case:** {case.title} - _{case.blurb}_")
    ui.show_source(canon.source, "SOURCE (the program under review)")
    ui.show_program(bad, "ForgeIR under review")
    st.dataframe([{"Symbol": sid, "Location": cell} for sid, cell in bad.symbol_cells], hide_index=True, width="stretch")
    st.caption(f"Execution configuration: step budget {M.DEFAULT_POLICY.max_steps}; every run starts from the machine's initial state.")
    st.markdown(f"**Observed execution:** status {MD.STATUS_TEXT[act.final.status]}, {act.final.step_count} completed step(s), output {list(act.output)}")
    items = [ui.Item("How many instructions does the ForgeIR under review contain?", mk.numeric_options(len(bad), len(bad) - 1, len(bad) + 2), str(len(bad)), "Count the listing."),
             ui.Item("How many symbols does the storage map bind to locations?", mk.numeric_options(len(bad.symbol_cells), 1, 5), str(len(bad.symbol_cells)), "Count the rows of the storage table."),
             ui.Item("What step budget is the machine configured with?", mk.numeric_options(M.DEFAULT_POLICY.max_steps, 100, 10), str(M.DEFAULT_POLICY.max_steps), "Read the execution configuration."),
             ui.Item("What status did the observed execution end with?", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[act.final.status], "Read the observed execution line.")]
    solved = ui.choice_task(ctx.inst, "readcase", items)
    ctx.complete_if(solved, "Read the case file.")


def expected_behavior(ctx: mk.Ctx) -> None:
    ctx.header("📐", "State the Expected Behavior", "Before looking at any trace, say what the SOURCE program is supposed to do. Reason from the source's meaning, then commit.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1,)):
        return
    canon, bad, exp, act = _programs(case)
    ui.show_source(canon.source)
    exp_out = ", ".join(exp.output) or ui.NOTHING
    obs_out = ", ".join(act.output) or ui.NOTHING
    outs = tuple(dict.fromkeys([exp_out, obs_out, ui.NOTHING, "0", "7", "3, 7", "0, 5", "5"]))
    branch = next(e for e in exp.events if e.kind == "CJUMP").branch
    items = [ui.PItem("The program should print", outs, exp_out),
             ui.PItem("A correct execution should end", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[exp.final.status]),
             ui.PItem("A correct execution should print how many values?", mk.numeric_options(len(exp.output), 0, 3), str(len(exp.output))),
             ui.PItem("A correct execution should take which branch of the if / else?", ("the then-branch", "the else-branch"), "the then-branch" if branch.selected == branch.true_label else "the else-branch")]
    solved = ui.prediction_task(ctx.inst, "exp", items, reveal=lambda: st.markdown(f"**The expected execution** ends {MD.STATUS_TEXT[exp.final.status]} with output {list(exp.output)} after {exp.final.step_count} steps."))
    ctx.complete_if(solved, "Stated the expected behavior from the source's meaning.")


def starting_state(ctx: mk.Ctx) -> None:
    ctx.header("🔌", "Inspect the Starting State", "Every execution starts from the machine's initial state over the storage binding. Read it for this case.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1,)):
        return
    canon, bad, exp, act = _programs(case)
    s0 = M.initial_state(bad)
    V.machine_state_panel(ctx.inst, bad, s0, title="Initial state of the machine under review", name="msp")
    sid0, cell0 = bad.symbol_cells[0]
    items = [ui.Item("The initial pc is", mk.pc_choices(bad), str(s0.pc), "Execution starts at the first instruction."),
             ui.Item("How many storage locations hold a value at the start?", mk.numeric_options(len(s0.storage), 1, 3), str(len(s0.storage)), "Nothing has been stored yet."),
             ui.Item(f"Which symbol is bound to {cell0}?", tuple(s for s, _ in bad.symbol_cells), sid0, "Read the storage table."),
             ui.Item("The machine's status at the start is", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[s0.status], "Nothing has run, halted or failed yet.")]
    solved = ui.choice_task(ctx.inst, "start", items)
    ctx.complete_if(solved, "Read the starting state of the execution under review.")


def first_step(ctx: mk.Ctx) -> None:
    ctx.header("👣", "Identify the First Execution Step", "Name exactly what the machine's first step does in the execution under review.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1,)):
        return
    canon, bad, exp, act = _programs(case)
    ui.show_program(bad)
    e0 = act.events[0]
    items = [ui.Item("Which instruction executes first?", mk.instr_choices(bad), e0.instruction, "The machine starts at pc 0."),
             ui.Item("Which temporary does the first step define?", tuple(sorted({i.dest.name for i in bad.instructions if i.dest is not None}, key=MD.temp_key))[:5], e0.writes[0].target, "Read the instruction's destination."),
             ui.Item("What value does it hold afterwards?", mk.numeric_options(e0.writes[0].after, e0.writes[0].after + 1, e0.writes[0].after - 1), str(e0.writes[0].after), "A CONST carries its literal."),
             ui.Item("Where is the pc after the first step?", mk.pc_choices(bad), str(e0.pc_after), "An ordinary step moves to the next position.")]
    solved = ui.choice_task(ctx.inst, "first", items)
    ctx.complete_if(solved, "Identified the first execution step.")


def replay_trace(ctx: mk.Ctx) -> None:
    ctx.header("⏪", "Replay the Trace", "Replay the observed trace in your head: reconstruct the machine's complete state after the first six steps (or the whole run, if it is shorter).")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1,)):
        return
    canon, bad, exp, act = _programs(case)
    ui.show_program(bad)
    k = min(6, len(act.events))
    target = act.states[k]
    temps = tuple(sorted({e.writes[0].target for e in act.events if e.writes and e.writes[0].space == "temp"}, key=MD.temp_key))
    pool = ui.value_choices(*(w.after for e in act.events for w in e.writes))
    solved = ui.snapshot_task(ctx.inst, "snap", bad, target, pc_options=mk.pc_choices(bad), value_pool=pool, out_options=ui.output_choices(act.final.output_text()) if act.output else (ui.NOTHING,), temp_names=temps)
    ctx.complete_if(solved, f"Reconstructed the machine state after {k} steps of the observed trace.")


def localize(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Localize the Divergence", "Compare the expected execution with the observed one, step by step, and find where they part ways.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1, 2)):
        return
    canon, bad, exp, act = _programs(case)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Expected execution**")
        st.dataframe(ui.trace_rows(exp), hide_index=True, width="stretch")
    with c2:
        st.markdown("**Observed execution**")
        st.dataframe(ui.trace_rows(act), hide_index=True, width="stretch")
    k = C.first_divergence(act, exp)
    steps = tuple(f"step {i}" for i in range(max(len(exp.events), len(act.events)) + 1))
    items = [ui.Item("At which step do the two executions first differ?", steps, f"step {k}", "Walk both traces from step 0; everything before the first difference is identical."),
             ui.Item("What differs at that step?", DIV_KINDS, divergence_kind(act, exp, k), "Compare the two rows at that step: the instruction, its effect, then the next pc."),
             ui.Item("Is the instruction at the divergent step the root CAUSE, or can the cause lie earlier or later?", ("it can be a symptom: the cause may be a different instruction", "it is always the cause"), "it can be a symptom: the cause may be a different instruction", "The first visible difference is where evidence appears; diagnosis then decides which instruction must change.")]
    solved = ui.choice_task(ctx.inst, "loc", items)
    ctx.complete_if(solved, "Localized the first divergent step.")


def classify(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Classify the Failure", "Name how this execution fails, using the machine's own evidence.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1, 6)):
        return
    canon, bad, exp, act = _programs(case)
    V.fault_evidence_inspector(ctx.inst, act, name="fault")
    cat = C.classify_failure(act, exp)
    same_out = act.final.output_text() == exp.final.output_text()
    items = [ui.Item("How does this execution fail?", tuple(MD.INCIDENT_CATEGORIES), cat, "A faulted machine names its fault; a machine that halts with different printed values differs in its OUTPUT; one that halts with the right output but took different steps differs only in its TRACE; one that never finishes within its budget ran out of steps."),
             ui.Item("Is the observed OUTPUT identical to the expected output?", (YES, NO), YES if same_out else NO, "Compare the two output lists."),
             ui.Item("Is the observed TRACE identical to the expected trace?", (YES, NO), NO, "The executions diverge at some step."),
             ui.Item("Is this a compile-time or a run-time failure?", ("compile-time: an earlier stage should have rejected it", "run-time: the machine executed and the execution is wrong"), "run-time: the machine executed and the execution is wrong", "The program reached the machine and was executed; the failure shows in the execution."),
             ui.Item("Does correct output guarantee a correct execution?", (YES, NO), NO, "Two executions can print the same thing while taking different steps; the trace is the full evidence.")]
    solved = ui.choice_task(ctx.inst, "cls", items)
    ctx.complete_if(solved, "Classified the failure from the machine's evidence.")


def propose_repair(ctx: mk.Ctx) -> None:
    ctx.header("💡", "Propose a Repair", "Decide what kind of edit repairs the program, and where. You will apply it in the next stage.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1, 6, 7)):
        return
    canon, bad, exp, act = _programs(case)
    ui.show_program(bad, "ForgeIR under review")
    e = FL.repair_edit(case.case_id)
    items = [ui.Item("Which kind of edit repairs the program?", (af.REPLACE, af.INSERT, af.DELETE), e.op, "Replace an instruction that is wrong, insert one that is missing, delete one that should not be there."),
             ui.Item("At which position?", tuple(f"position {n}" for n in range(len(bad) + 1)), f"position {e.index}", "Use the divergent step and the evidence to find which instruction (or missing instruction) causes it.")]
    solved = ui.choice_task(ctx.inst, "plan", items)
    ctx.complete_if(solved, "Proposed a repair from the evidence.")


def apply_repair(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "Apply the Repair", "Apply your repair to the real program, one edit at a time. After every edit the machine re-runs the program.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1, 6, 7, 8)):
        return
    canon, bad, exp, act = _programs(case)
    ui.show_source(canon.source, "SOURCE (the intended meaning)")
    solved, _ = ui.machine_repair_task(ctx.inst, "fix", canon, bad, diagnose=False)
    ctx.complete_if(solved, "Applied a repair that the machine verified.")
    mk.incident_from_log(ctx, f"cc11_capstone_repair_{case.case_id}", f"Execution Review repair: {case.title}", C.classify_failure(act, exp) or MD.TRACE_MISMATCH, "fix", source=canon.source, construct=case.title,
                         invariant=MD.FAULT_INVARIANT.get(C.classify_failure(act, exp) or "", "the executed behavior equals the expected behavior"), assumption="The execution was fine because the machine finished.",
                         takeaway="Compare an execution with the expected one, find the first divergent step, repair the program, and verify by re-running it.")


def rerun(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Re-run the Machine", "Run YOUR repaired program on the machine from the beginning and compare it with the expected execution.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1, 9)):
        return
    repaired = _learner_repair(ctx)
    if repaired is None:
        st.info("Complete the repair in stage 11.8.9 first.")
        return
    canon, bad, exp, act = _programs(case)

    ok, sess = ui.machine_goal_task(ctx.inst, "m", repaired, lambda s: s.state.status in (MD.HALTED, MD.FAULTED, MD.STEP_LIMIT_REACHED), goal_text="run your repaired program until the machine stops", show=lambda s: mk.show_machine(ctx, s, rail=False, panel=False))
    if not ok:
        return
    run = M.execute(repaired)
    V.execution_timeline(ctx.inst, run, name="tl")
    items = [ui.Item("How does the re-run end?", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[run.final.status], "Read the final status."),
             ui.Item("What does the repaired program print?", tuple(dict.fromkeys([", ".join(run.output) or ui.NOTHING, ", ".join(act.output) or ui.NOTHING, "0", "7", "3, 7", "0, 5"])), ", ".join(run.output) or ui.NOTHING, "Read the output."),
             ui.Item("Does it print the same output as the expected execution?", (YES, NO), YES if run.output == exp.output else NO, "Compare with the expected output."),
             ui.Item("Does it complete the same number of steps as the expected execution?", (YES, NO), YES if run.final.step_count == exp.final.step_count else NO, "Compare the step counts.")]
    solved = ui.choice_task(ctx.inst, "rr", items)
    ctx.complete_if(solved, "Re-ran the repaired program on the machine.")


def verify(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Verify Output and State", "A repair is verified by the machine's final state, not by how the program looks. Reconstruct the final state the repaired program must reach.")
    case = _opened(ctx)
    if case is None or not _need(ctx, (1, 9, 10)):
        return
    repaired = _learner_repair(ctx)
    if repaired is None:
        st.info("Complete the repair in stage 11.8.9 first.")
        return
    canon, bad, exp, act = _programs(case)
    run = M.execute(repaired)
    ui.show_program(repaired, "Your repaired ForgeIR")
    pool = ui.value_choices(*(v for _, v in run.final.storage), *(w.after for e in run.events for w in e.writes))
    snap = ui.snapshot_task(ctx.inst, "final", repaired, run.final, pc_options=mk.pc_choices(repaired), value_pool=pool, out_options=ui.output_choices(run.final.output_text()) if run.output else (ui.NOTHING,), temp_names=())
    items = [ui.Item("Is the repair verified?", (YES, NO), YES if ui.repair_complete(canon, repaired) else NO, "A repair is verified when the machine re-runs the repaired program to the expected behavior and its instructions match the intended program."),
             ui.Item("Which facts justify calling the repair verified? (select all)", ("the machine re-ran the repaired program and it ended with the expected status", "the re-run printed the expected output",
                                                                                         "the repaired instructions equal the intended program up to renaming", "the program looks tidier", "the step budget was raised"),
                     ("the machine re-ran the repaired program and it ended with the expected status", "the re-run printed the expected output", "the repaired instructions equal the intended program up to renaming"),
                     "Verification is evidence from the machine and from comparing with the intended program, not appearance or a bigger budget.", multi=True),
             ui.Item("Which final status must the repaired execution have?", tuple(MD.STATUS_TEXT[x] for x in MD.STATUSES), MD.STATUS_TEXT[M.execute(canon).final.status], "The expected execution is what the repaired one must reproduce.")]
    ok2 = ui.choice_task(ctx.inst, "ver", items)
    ctx.complete_if(snap and ok2, "Verified the repaired execution's output and final state.")


def submit_dossier(ctx: mk.Ctx) -> None:
    ctx.header("📬", "Submit the Execution Dossier", "Collect the evidence of your review into the dossier, then file it. The dossier is built from YOUR investigation.")
    case = _opened(ctx)
    if case is None or not _need(ctx, tuple(range(1, 12))):
        return
    repaired = _learner_repair(ctx)
    canon, bad, exp, act = _programs(case)
    if repaired is None:
        st.info("Complete the repair in stage 11.8.9 first.")
        return
    run = M.execute(repaired)
    log = ui.state(ctx.stage_inst(9)).get("fix", {}).get("log", [])
    last = next((r for r in reversed(log) if r["verified"]), log[-1] if log else None)
    k = C.first_divergence(act, exp)
    cat = C.classify_failure(act, exp)
    an = P11.analyze_program(canon)
    titles = tuple(dict.fromkeys(c.title for c in FL.CASES))
    decoys = tuple(dict.fromkeys(["replace the instruction at position 0", "delete the instruction at position 1", "insert an instruction before position 3"]))
    edit_opts = tuple(dict.fromkeys(((last["edit"],) if last else ()) + decoys))
    items = [ui.Item("Which case did you investigate?", titles, case.title, "The case you opened in stage 11.8.1."),
             ui.Item("Expected behavior: the program should print", tuple(dict.fromkeys([", ".join(exp.output) or ui.NOTHING, ", ".join(act.output) or ui.NOTHING, "0", "5"])), ", ".join(exp.output) or ui.NOTHING, "From the source's meaning."),
             ui.Item("Execution path: which blocks does the EXPECTED execution run? (select all)", tuple(b.id for b in an.cfg.blocks), tuple(an.paths.blocks_executed), "The blocks the expected trace entered.", multi=True),
             ui.Item("First divergent step", tuple(f"step {i}" for i in range(max(len(exp.events), len(act.events)) + 1)), f"step {k}", "The first step where the observed trace differs from the expected one."),
             ui.Item("Failure category", tuple(MD.INCIDENT_CATEGORIES), cat, "How the observed execution fails."),
             ui.Item("Repair applied", edit_opts, last["edit"] if last else decoys[0], "The edit recorded in YOUR repair log."),
             ui.Item("Post-repair output", tuple(dict.fromkeys([", ".join(run.output) or ui.NOTHING, ", ".join(act.output) or ui.NOTHING, "0", "5"])), ", ".join(run.output) or ui.NOTHING, "The output of the machine's re-run of your repaired program."),
             ui.Item("Why does the repair work?", ("the machine's re-run of the repaired program reproduces the expected execution", "the program now looks better", "the storage map was rebuilt", "the step budget was increased"),
                     "the machine's re-run of the repaired program reproduces the expected execution", "A repair is justified by the machine's verified re-run, not by appearance.")]
    solved = ui.choice_task(ctx.inst, "dossier", items)
    if not solved:
        return
    st.markdown("**Dossier ready** - program, expected behavior, path, first divergence, category, evidence, repair, post-repair trace and output are all consistent with your investigation.")
    if not ui.is_done(ctx.inst, ctx.namespace):
        if st.button(FILE_LABEL, key=ctx.key("file")):
            _file(ctx, case, canon, act, exp, repaired, run, k, cat, last)
            ui.mark_done(ctx.inst, ctx.namespace)
            st.rerun()
    else:
        st.success("Execution review filed: the Compiler Forge execution contract is EXECUTION READY, and the incident is in the canonical Incident Log.")
        ui.forge_status_panel()


def _file(ctx: mk.Ctx, case, canon, act, exp, repaired, run, k, cat, last) -> None:
    from components.compiler_construction import cc_forge_state as forge
    an = P11.analyze_program(repaired)
    fp = PR.fingerprints(repaired)
    forge.set_execution_model(MD.MACHINE_VERSION, MD.SEMANTICS_VERSION, f"max_steps {MD.DEFAULT_MAX_STEPS}")
    forge.add_execution_principle("VERIFIED_BY_REPLAY", "A repair is verified by re-running the repaired program on the machine and comparing with the expected execution.")
    forge.add_verified_execution(f"cc11_capstone_{case.case_id}", canon.source, P11.compact_summary(P11.analyze_program(canon)))
    forge.set_last_execution(f"cc11_capstone_{case.case_id}", MD.STATUS_TEXT[run.final.status], list(run.output), fp,
                             {"steps": run.final.step_count, "path": PA.path_fingerprint(run), "branches": sum(1 for e in run.events if e.branch is not None)})
    forge.record_incident_keyed(
        f"cc11_capstone_{case.case_id}", f"Execution Review: {case.title}", initial_assumption="The execution was fine because the machine finished.",
        observed_evidence=f"Case {case.case_id}; the observed execution ended {MD.STATUS_TEXT[act.final.status]} with output {list(act.output)}; it first differed from the expected execution at step {k}.",
        diagnosis=f"Failure category {cat}. Repair applied: {last['edit'] if last else 'n/a'}. The machine's re-run of the repaired program reproduced the expected behavior (output {list(run.output)}).",
        learning_takeaway="Compare an execution with the expected one, find the first divergent step, repair the program and verify by re-running it.",
        details={"category": "CAPSTONE_EXECUTION_REVIEW", "case": case.case_id, "failure": cat, "first_divergent_step": k, "repair": last["edit"] if last else None, "verified": True})
    forge.set_execution_capstone_dossier({"case_id": case.case_id, "failure": cat, "first_divergent_step": k, "repair": last["edit"] if last else None, "post_repair_output": list(run.output),
                                          "status": "verified", "fingerprint": an.fingerprint})
    forge.set_execution_status("execution_ready")
    forge.set_arc_status("Arc 11 complete")


MODES = {"read_case": read_case, "expected_behavior": expected_behavior, "starting_state": starting_state, "first_step": first_step, "replay_trace": replay_trace, "localize": localize,
         "classify": classify, "propose_repair": propose_repair, "apply_repair": apply_repair, "rerun": rerun, "verify": verify, "submit_dossier": submit_dossier}
render, is_complete = mk.component(NAMESPACE, MODES)
