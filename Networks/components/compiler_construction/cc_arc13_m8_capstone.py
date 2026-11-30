"""Mission 13.8 "The Program Analysis Review": the capstone. A static analysis result has been submitted to the compiler pipeline; review it independently and decide.

Stage modes (config["mode"]):

    read_case 13.8.1             inspect_cfg 13.8.2            inspect_defuse 13.8.3          reconstruct_fact 13.8.4
    compare_submitted 13.8.5     locate_difference 13.8.6      identify_error 13.8.7          decide_optimization 13.8.8
    repair_or_reject 13.8.9      rerun_analysis 13.8.10        rerun_verification 13.8.11     file_review 13.8.12

The learner opens ONE case file (six deterministic cases: a correct analysis, a missing KILL, a wrong merge in liveness, an unfinished cycle, an edge nobody followed, and a correct analysis whose
transformation is wrong). Which is which is decided by the real engine, the independent comparison and the Arc 12 evaluation - never by this file. Everything downstream derives from the learner's own work:
the case they open, the facts they reconstruct, the diagnosis they make, the action they choose, the repair they apply to the REAL solver's policy and the engine's re-run. `analysis_ready` is recorded only
after every stage was solved, the corrected analysis validates and is CURRENT, the final program is verified by the real comparison and the review is filed.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc12_model as MD12
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_mission_kit as mk
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V

NAMESPACE = "cc_arc13_m8"
YES, NO = mk.YES, mk.NO
FILE_LABEL = "File the program analysis review in the Compiler Forge"
OPEN_LABEL = "Open this case file"
NO_CASE = "Open a case file in stage 13.8.1 first - every later stage reviews the case you opened."
APPROVE, REPAIR, REJECT = "Approve the analysis and the decision as submitted", "Repair the analysis, then decide again from the corrected facts", "Reject the optimization decision"
NONE_ERR = "none: the submitted analysis matches the equations"
NO_DIFF = "none: no difference"


# ------------------------------------------------------------------------------------------------ the opened case
def _build(ctx: mk.Ctx) -> FL.CaseBuild | None:
    rec = ui.state(ctx.stage_inst(1)).get("case")
    return FL.build_case(rec["case_id"]) if rec else None


def _opened(ctx: mk.Ctx) -> FL.CaseBuild | None:
    b = _build(ctx)
    if b is None:
        st.info(NO_CASE)
    return b


def _correct_action(b: FL.CaseBuild) -> str:
    if not b.analysis_correct:
        return REPAIR
    return APPROVE if b.decision_sound else REJECT


def _fixes(ctx: mk.Ctx) -> tuple[str, ...]:
    return tuple(ui.state(ctx.stage_inst(9)).get("fix", {}).get("fixes", ()))


def _action(ctx: mk.Ctx) -> str | None:
    rec = ui.state(ctx.stage_inst(9)).get("action")
    return rec["choice"] if rec and rec.get("solved") else None


def _final(ctx: mk.Ctx, b: FL.CaseBuild):
    """The program the learner's review leaves in place (None until stage 13.8.9 is solved)."""
    act = _action(ctx)
    if act is None:
        return None
    if b.fault is not None and not FL.repair_complete(b.fault, _fixes(ctx)):
        return None
    return FL.case_final_program(b, _fixes(ctx), "reject" if act == REJECT else "")


def _incoming_side(b: FL.CaseBuild) -> str:
    return "IN" if b.truth.direction == MD.FORWARD else "OUT"


def _rows(b: FL.CaseBuild):
    return mk.blocks(b.program), _incoming_side(b)


def _fp_options(b: FL.CaseBuild, attr: str) -> tuple[str, ...]:
    others = [getattr(FL.build_case(c).truth, attr) for c in FL.CASE_IDS if c != b.case.case_id][:2]
    return tuple(dict.fromkeys([getattr(b.truth, attr), *others]))


def _decision_text(b: FL.CaseBuild) -> str:
    """The decision under review in plain words (the rule's identifier is an engine name, not something the learner has been taught)."""
    x = b.program.instructions[b.index]
    return (f"replace the read at instruction {b.index} (`{x.text()}`) by a constant" if b.rule == D.GLOBAL_CONST else f"remove the store at instruction {b.index} (`{x.text()}`)")


def _loc(b: FL.CaseBuild, d: MD.Divergence | None) -> str:
    return f"{d.block} {d.side}" if d is not None else NO_DIFF


# ------------------------------------------------------------------------------------------------ the stages
def read_case(ctx: mk.Ctx) -> None:
    ctx.header("📂", "Read the Analysis Case", "A static analysis result has been submitted to the compiler pipeline, but the control-room reviewer suspects something is wrong. Six case files are open; choose one to review. You will carry it through the whole review.")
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
    b = FL.build_case(s["case"]["case_id"])
    st.markdown(f"**Case:** {b.case.title} - _{b.case.blurb}_")
    if b.program.source:
        ui.show_source(b.program.source, "SOURCE (the program under review)")
    else:
        st.info(mk.F.IR_NOTE)
    ui.show_program(b.program, "ForgeIR")
    st.markdown(f"**Pipeline log:** using the submitted {MD.KIND_NAMES[b.case.kind].lower()} result, the pipeline considered whether to **{_decision_text(b)}**" + (" and did it." if b.case.taken else " and declined to do it."))
    items = [ui.Item("Which analysis was submitted?", tuple(MD.KIND_NAMES[k] for k in MD.KINDS), MD.KIND_NAMES[b.case.kind], "Read the pipeline log."),
             ui.Item("How many instructions does the program have?", mk.numeric_options(len(b.program), len(b.program) - 2, len(b.program) + 3), str(len(b.program)), "Count the listing."),
             ui.Item("How many basic blocks does it have?", mk.numeric_options(len(mk.blocks(b.program)), 1, 2, 7), str(len(mk.blocks(b.program))), "Count the block ids."),
             ui.Item("At which instruction is the decision under review?", mk.index_choices_(b.program), str(b.index), "Read the pipeline log."),
             ui.Item("Did the pipeline apply the decision?", ("it applied it", "it declined to apply it"), "it applied it" if b.case.taken else "it declined to apply it", "Read the last words of the pipeline log.")]
    solved = ui.choice_task(ctx.inst, "readcase", items)
    ctx.complete_if(solved, "Read the case file.")


def inspect_cfg(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Inspect the CFG", "Before judging any fact, know the graph the facts live on.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1,)):
        return
    g = mk.graph(b.program)
    edges = [(x, y) for x in g.blocks for y in g.succ(x)]
    back = [(x, y) for x, y in edges if g.blocks.index(y) <= g.blocks.index(x)]
    ui.show_blocks(b.program)
    items = [ui.Item("How many edges does the control-flow graph have?", mk.numeric_options(len(edges), 2, 4, 7), str(len(edges)), "Count the successors in the table."),
             ui.Item("Does the graph contain a cycle (a back edge)?", (YES, NO), mk.yes_no(bool(back)), "An edge to a block that is not later in program order closes a cycle."),
             ui.Item("Which blocks have more than one predecessor (joins)? (select all)", g.blocks, tuple(x for x in g.blocks if len(g.pred(x)) > 1), "Read the Predecessors column.", multi=True),
             ui.Item("Which block holds the decision under review?", g.blocks, g.block_of(b.index), "Find the block whose instructions include that index."),
             ui.Item("Are any blocks statically unreachable?", (YES, NO), mk.yes_no(bool(g.unreachable)), "Read the Reachable column.")]
    solved = ui.choice_task(ctx.inst, "cfg", items)
    ctx.complete_if(solved, "Inspected the control-flow graph.")


def inspect_defuse(ctx: mk.Ctx) -> None:
    ctx.header("📒", "Inspect Definitions and Uses", "The facts are about definitions and uses. Check the ledger before trusting any fact built on it.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 2)):
        return
    d = mk.du(b.program)
    V.defuse_ledger(ctx.inst, b.program, name="ledger")
    subj = mk.var_of(b.program, b.case.symbol) if not b.case.symbol.startswith("S_") else b.case.symbol
    items = [ui.Item("How many definitions does the program contain?", mk.numeric_options(len(d.defs), 1, 2, 7), str(len(d.defs)), "Count the Defines column."),
             ui.Item("How many uses does it contain?", mk.numeric_options(len(d.uses), 1, 2, 7), str(len(d.uses)), "Count the Uses column."),
             ui.Item("Which variable is the decision under review about?", tuple(dict.fromkeys([v.label for v in d.vars] + ["a temporary of the instruction", "a block label"])), d.var(subj).label, "Read the instruction at the decision's location."),
             ui.Item("How many definitions of that variable are there?", mk.numeric_options(len(d.defs_of(subj)), 1, 2, 5), str(len(d.defs_of(subj))), "Count the definitions of the variable in the ledger.")]
    solved = ui.choice_task(ctx.inst, "du", items)
    ctx.complete_if(solved, "Inspected the definitions and uses.")


def reconstruct_fact(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Reconstruct the Baseline Fact", "Do not look at the submission yet. Rebuild, from the program and the equations, the facts the analysis must give - at the side where each block merges its neighbours.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 2, 3)):
        return
    blocks, side = _rows(b)
    kind = b.case.kind
    ui.show_blocks(b.program)
    st.markdown(f"Analysis: **{MD.KIND_NAMES[kind]}** ({b.truth.direction.lower()}, {b.truth.merge.lower()}, boundary {b.truth.boundary.lower()}). Equations: " + " · ".join(MD.EQUATION[kind]))
    lab = mk.labels(b.program, kind)
    ok = ui.fact_table_task(ctx.inst, "base", [(x, f"{'IN' if side == 'IN' else 'OUT'}[{x}]" + (" (reaching definitions)" if kind == MD.RD else " (live variables)")) for x in blocks], mk.domain(b.program, kind),
                            {x: (b.truth.IN(x) if side == "IN" else b.truth.OUT(x)) for x in blocks}, labels=lab, check_label="Check my reconstruction",
                            principle="Apply the equations block by block: merge the neighbours' facts, then the transfer function. For a cycle, repeat until nothing changes.")
    ctx.complete_if(ok, "Reconstructed the baseline facts from the equations.")


def compare_submitted(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Compare the Submitted Analysis", "Now look at the submitted facts. For each block, do they match the facts you reconstructed?")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 4)):
        return
    sub = b.submitted
    V.program_fact_map(ctx.inst, b.program, sub, name="sub")
    MATCH, DIFF = "matches the equations", "differs from the equations"
    blocks = mk.blocks(b.program)
    truth = {(x, "s"): (MATCH if (sub.IN(x) == b.truth.IN(x) and sub.OUT(x) == b.truth.OUT(x)) else DIFF) for x in blocks}
    ok = ui.grid_task(ctx.inst, "cmp", [(x, f"Block {x}: both IN and OUT") for x in blocks], [("s", "The submitted facts", (MATCH, DIFF))], truth, principle="Compare each block's submitted IN and OUT with the facts you reconstructed - every member counts.")
    if not ok:
        return
    items = [ui.Item("How many blocks have wrong facts?", mk.numeric_options(sum(1 for v in truth.values() if v == DIFF), 0, 1, 2, 4), str(sum(1 for v in truth.values() if v == DIFF)), "Count the 'differs' rows."),
             ui.Item("Is the submitted analysis correct?", (YES, NO), mk.yes_no(b.analysis_correct), "It is correct only if every block matches."),
             ui.Item("Does the submitted analysis CLAIM to have converged?", (YES, NO), mk.yes_no(sub.status == MD.CONVERGED), "Read the status under the table.")]
    solved = ui.choice_task(ctx.inst, "cmp_q", items)
    ctx.complete_if(solved, "Compared the submitted analysis with the reconstructed facts.")


def locate_difference(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Locate the First Difference", "Where does the submitted analysis first leave the equations, in the order the analysis visits the blocks?")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 5)):
        return
    div = A.first_divergence(b.truth, b.submitted)
    lab = mk.labels(b.program, b.case.kind)
    pts = (NO_DIFF,) + mk.point_choices(b.program)
    NODIFF = "(no difference)"
    diff_facts = (div.missing | div.extra) if div else frozenset()
    items = [ui.Item("The first block boundary where the submitted facts differ is", pts, _loc(b, div), "Walk the blocks in the analysis's order and compare IN, then OUT, for each."),
             ui.Item("Which facts make up the difference there, whether the submission lacks them or has them in addition? (select all; choose '(no difference)' if there is none)", tuple(lab[x] for x in mk.domain(b.program, b.case.kind)) + (NODIFF,),
                     tuple(lab[x] for x in sorted(diff_facts, key=ui._natural)) or (NODIFF,), "Compare the submitted set with the set the equations give at that boundary: every member in one but not the other counts.", multi=True),
             ui.Item("Is the difference a fact the submission LACKS, a fact it has IN ADDITION, or neither?", ("it lacks a fact", "it has an extra fact", "both", "neither: there is no difference"),
                     "neither: there is no difference" if div is None else ("both" if div.missing and div.extra else ("it lacks a fact" if div.missing else "it has an extra fact")), "A fact in the equations' set but not in the submitted one is lacking; the reverse is extra.")]
    solved = ui.choice_task(ctx.inst, "loc", items)
    if solved and div is not None:
        V.analysis_diff_view(ctx.inst, b.program, b.truth, b.submitted, title="Correct analysis versus the submitted one", name="diff")
    ctx.complete_if(solved, "Located the first difference - or the absence of one.")


def identify_error(ctx: mk.Ctx) -> None:
    ctx.header("🩺", "Identify the Analysis Error", "Name what went wrong. A diagnosis needs evidence; a correct analysis has nothing to diagnose.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 5, 6)):
        return
    cats = tuple(c for c in MD.INCIDENT_CATEGORIES if c != MD.ANALYSIS_CAPSTONE_REVIEW)
    faults = tuple(FL.FAULT_META[f][0] for f in FL.FAULTS)
    sub = b.submitted
    viol = A.fixed_point_violations(b.program, sub)
    items = [ui.Item("The analysis error category is", cats + (NONE_ERR,), b.fault.category if b.fault else NONE_ERR, "Choose the category whose meaning matches the evidence you found."),
             ui.Item("What went wrong in the analysis?", faults + (NONE_ERR,), FL.FAULT_META[b.fault.fault][0] if b.fault else NONE_ERR, "Compare the first difference with the equations: a set that was ignored, a merge, a boundary, a schedule."),
             ui.Item("Do the submitted facts satisfy the equations as a fixed point?", (YES, NO), mk.yes_no(not viol), "Recompute one more sweep of the equations over the submitted facts: does anything change?"),
             ui.Item("Is the submitted analysis's own status trustworthy?", (YES, NO), mk.yes_no(not viol and sub.status == MD.CONVERGED), "A status of CONVERGED is only as good as the facts: check them.")]
    solved = ui.choice_task(ctx.inst, "err", items)
    ctx.complete_if(solved, "Diagnosed the analysis error from evidence.")


def decide_optimization(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Determine Whether the Optimization Decision Is Safe", "Two separate questions: is the ANALYSIS right, and is the DECISION built on it sound? They can have different answers. Judge the decision from the true facts and the machine.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 7)):
        return
    jd = b.judgement
    ev = jd.evaluation if jd is not None else None
    ui.show_program(b.candidate, "The program after the pipeline's decision") if b.candidate is not None else st.info("The pipeline declined, so no candidate exists.")
    NOTAKEN = "no decision was taken"
    items = [ui.Item("Is the submitted analysis correct?", (YES, NO), mk.yes_no(b.analysis_correct), "You compared it with the equations."),
             ui.Item(f"Judged by the TRUE facts, the decision to {_decision_text(b)} is", mk.classes_options(), b.true_check.classification, "Check its preconditions against the correct analysis."),
             ui.Item("What did Arc 12's comparison of the pipeline's candidate with the baseline find?", (MD12.EQUIVALENT, MD12.DIFFERENT, NOTAKEN), ev.behavior_status if ev else NOTAKEN, "Run both programs and compare status, output and final values."),
             ui.Item("Is the decision the pipeline took sound?", (YES, NO), mk.yes_no(b.decision_sound), "Sound means: the true preconditions hold AND the candidate preserves observable behavior. Declining is always sound."),
             ui.Item("Does a correct analysis guarantee a correct optimization?", (NO, YES), NO, "The transformation itself can still be wrong."),
             ui.Item("Does matching output on this one run prove the decision safe?", (NO, YES), NO, "One run is evidence for one execution; the preconditions are what make it safe in general.")]
    solved = ui.choice_task(ctx.inst, "dec", items)
    ctx.complete_if(solved, "Judged the analysis and the decision separately.")


def repair_or_reject(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair the Analysis or Reject the Optimization", "Choose your action. If the analysis is wrong, repair it with the real solver; if the analysis is right but the decision is wrong, reject the optimization; if both are right, approve.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 8)):
        return
    s = ui.state(ctx.inst).setdefault("action", {"choice": None, "solved": False})
    pick = st.selectbox("Your action", (APPROVE, REPAIR, REJECT), index=None, key=ctx.key("act"), placeholder="Choose an action...")
    if st.button("Take this action", key=ctx.key("act_go")):
        if pick is None:
            st.warning("Choose an action first.")
        else:
            s["choice"] = pick
            s["solved"] = pick == _correct_action(b)
            s["fails"] = s.get("fails", 0) + (0 if s["solved"] else 1)
            st.rerun()
    if s["choice"] is not None and not s["solved"]:
        why = {APPROVE: "Approving needs a correct analysis AND a sound decision. Re-check both.", REPAIR: "Repair is for an analysis that does not match the equations. Does this one?", REJECT: "Rejecting the optimization is for a correct analysis whose decision is unsound. Is that the situation?"}[s["choice"]]
        st.caption("[action:✗] " + (why if s.get("fails", 0) <= ui.DETAIL_ATTEMPTS else "Not yet correct."))
    if not s["solved"]:
        return
    st.caption("[action:✓] That is the action the evidence supports.")
    if b.fault is None:
        ctx.complete_if(True, "Chose the action the evidence supports.")
        return
    st.markdown("**Repair the analysis.** The real solver re-runs under each repair you choose; the facts are recomputed, not edited.")
    ok, fixes = ui.repair_task(ctx.inst, "fix", b.fault, show=lambda r, v: V.program_fact_map(ctx.inst, b.program, r, name="fixed"))
    ctx.complete_if(ok, "Repaired the analysis.")


def rerun_analysis(ctx: mk.Ctx) -> None:
    ctx.header("♻️", "Re-run the Analysis", "Re-run the analysis for the program you stand behind and read what the engine says about the submitted one and about the corrected one.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 9)):
        return
    fixes = _fixes(ctx)
    again = FL.repaired_result(b.fault, fixes) if b.fault is not None else A.solve(b.program, b.case.kind, MD.VARS_SYMBOLS, b.case.boundary)
    v_sub, v_new = A.validate(b.program, b.submitted), A.validate(b.program, again)
    fresh = A.freshness(A.record_of(again), b.program, b.case.kind, MD.VARS_SYMBOLS)
    V.program_fact_map(ctx.inst, b.program, again, name="again")
    items = [ui.Item("Does the re-run analysis equal the analysis that was submitted?", (YES, NO), mk.yes_no(again.digest() == b.submitted.digest()), "Compare the two fact maps."),
             ui.Item("Does the SUBMITTED analysis pass the engine's validation?", (YES, NO), mk.yes_no(v_sub.valid), "Validation rechecks the fingerprints, convergence and the equations."),
             ui.Item("Does the RE-RUN analysis pass the engine's validation?", (YES, NO), mk.yes_no(v_new.valid), "It was produced by the faithful equations."),
             ui.Item("How many block processings did the re-run take?", mk.numeric_options(again.step_count, 1, 3, 12), str(again.step_count), "Read the analysis status under the table."),
             ui.Item("The re-run analysis is", MD.FRESHNESS, fresh, "It was computed for exactly this program and graph."),
             ui.Item("Did the re-run analysis converge by reaching a fixed point?", (YES, NO), mk.yes_no(again.converged and not A.fixed_point_violations(b.program, again)), "The worklist emptied AND one more sweep changes nothing.")]
    solved = ui.choice_task(ctx.inst, "rerun", items)
    ctx.complete_if(solved, "Re-ran the analysis and read the engine's validation.")


def rerun_verification(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Re-run the Execution and Optimization Check", "Verify the program you stand behind with Arc 12's comparison against the unchanged baseline, from scratch.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, (1, 9, 10)):
        return
    final = _final(ctx, b)
    if final is None:
        st.info("Complete stage 13.8.9 first.")
        return
    res = O.evaluate(b.program, final, None)
    rb, rf = O.run_of(b.program), O.run_of(final)
    ui.show_program(final, "The program you stand behind")
    items = [ui.Item("Is the final program valid ForgeIR?", (YES, NO), mk.yes_no(res.validation_status == MD12.VALID), "Run the validator."),
             ui.Item("Is its observable behavior the baseline's?", (YES, NO), mk.yes_no(res.behavior_status == MD12.EQUIVALENT), "Compare status, output and final values."),
             ui.Item("Arc 12's verdict for the final program against the baseline is", MD12.VERDICTS, res.verdict, "Read the real verdict."),
             ui.Item("The final program prints", mk.output_choices_(rb.output, "0", "9"), mk.output_choices_(rf.output)[0], "Read the final program's output."),
             ui.Item("The final program has this many instructions", mk.numeric_options(len(final), len(b.program), len(b.program) - 1, len(b.program) + 3), str(len(final)), "Count the listing."),
             ui.Item("The analysis you rely on is", MD.FRESHNESS, A.freshness(A.record_of(b.truth), b.program, b.case.kind, MD.VARS_SYMBOLS), "It is computed for exactly this program.")]
    solved = ui.choice_task(ctx.inst, "ver", items)
    if solved and _action(ctx) != REJECT:
        V.analysis_bridge(ctx.inst, b.program, b.truth, D.judge(b.program, b.rule, b.index, b.truth), name="bridge")
    ctx.complete_if(solved and res.validation_status == MD12.VALID and res.behavior_status == MD12.EQUIVALENT, "Verified the final program against the baseline.")


def file_review(ctx: mk.Ctx) -> None:
    ctx.header("📬", "File the Program Analysis Review", "Collect the evidence of your review into the dossier, then file it. The dossier is built from YOUR investigation.")
    b = _opened(ctx)
    if b is None or not mk.need(ctx, tuple(range(1, 12))):
        return
    final = _final(ctx, b)
    if final is None:
        st.info("Complete stage 13.8.9 first.")
        return
    act = _action(ctx)
    fixes = _fixes(ctx)
    truth, sub = b.truth, b.submitted
    div = A.first_divergence(truth, sub)
    fres = O.evaluate(b.program, final, None)
    val = A.validate(b.program, sub)
    repair = (" + ".join(FL.FIXES[f][0] for f in fixes) if fixes else "none") if act == REPAIR else ("none: the transformation was rejected" if act == REJECT else "none: approved as submitted")
    impl = {APPROVE: "the decision is supported by the facts and was approved", REJECT: "the analysis is correct but the decision is unsound: the optimization was rejected",
            REPAIR: "the decision was re-examined from the corrected facts" + (": it is supported" if b.true_check.classification == MD12.SAFE else ": it is not supported, so it was rejected")}[act]
    freshness = A.freshness(A.record_of(truth), b.program, b.case.kind, MD.VARS_SYMBOLS)
    st.markdown("**The identifiers of what you reviewed** (the dossier below is completed from your own investigation)")
    st.code(chr(10).join([f"program fingerprint   {truth.program_fp}", f"CFG fingerprint       {truth.cfg_fp}", f"analysis fingerprint  {truth.analysis_fp}"]), language=None)
    err = b.fault.category if b.fault else NONE_ERR
    items = [ui.Item("Which case did you review?", tuple(c.title for c in FL.CASES), b.case.title, "The case you opened in stage 13.8.1."),
             ui.Item("Analysis type", tuple(MD.KIND_NAMES[k] for k in MD.KINDS), MD.KIND_NAMES[b.case.kind], "From the pipeline log."),
             ui.Item("Program fingerprint", _fp_options(b, "program_fp"), truth.program_fp, "The fingerprint of the program the facts describe."),
             ui.Item("CFG fingerprint", _fp_options(b, "cfg_fp"), truth.cfg_fp, "The fingerprint of its control-flow graph."),
             ui.Item("Analysis fingerprint", _fp_options(b, "analysis_fp"), truth.analysis_fp, "The fingerprint of the analysis problem."),
             ui.Item("Fact under review (first divergent location)", (NO_DIFF,) + mk.point_choices(b.program), _loc(b, div), "From your comparison."),
             ui.Item("Analysis error", tuple(c for c in MD.INCIDENT_CATEGORIES if c != MD.ANALYSIS_CAPSTONE_REVIEW) + (NONE_ERR,), err, "From your diagnosis."),
             ui.Item("Repair", tuple(dict.fromkeys([repair, "none: approved as submitted", "none: the transformation was rejected", FL.FIXES["use_union"][0]])), repair, "From your action."),
             ui.Item("Iteration / convergence evidence of the submitted analysis", tuple(dict.fromkeys([f"{sub.step_count} processings, {sub.status}", f"{truth.step_count} processings, {truth.status}", "0 processings, NOT CONVERGED", f"{sub.step_count + 3} processings, {sub.status}"])),
                     f"{sub.step_count} processings, {sub.status}", "From the analysis status."),
             ui.Item("Optimization implication", tuple(dict.fromkeys([impl, "the decision is supported by the facts and was approved", "the analysis is correct but the decision is unsound: the optimization was rejected", "nothing follows from the analysis"])), impl, "From your decisions."),
             ui.Item("Arc 12 verification of the final program", tuple(dict.fromkeys([f"{fres.verdict} (behavior {fres.behavior_status})", "ACCEPTED (behavior EQUIVALENT)", "BEHAVIOR MISMATCH (behavior DIFFERENT)", "INVALID CANDIDATE (behavior DIFFERENT)"])), f"{fres.verdict} (behavior {fres.behavior_status})", "From the comparison."),
             ui.Item("Final decision", (APPROVE, REPAIR, REJECT), act, "From your action."),
             ui.Item("What justifies the final program?", ("the engine's re-run analysis, the true preconditions and the comparison with the baseline's observable behavior", "the submitted analysis's own status", "the program looks shorter", "the number of processings"),
                     "the engine's re-run analysis, the true preconditions and the comparison with the baseline's observable behavior", "A review is justified by re-derived, checked evidence, not by the submission's own claims.")]
    solved = ui.choice_task(ctx.inst, "dossier", items)
    if not solved:
        return
    V.review_dossier(ctx.inst, program=b.program, submitted=sub, truth=truth, validation=val, decision=act, optimization=impl, repair=repair, freshness=freshness, execution=f"{fres.verdict} (behavior {fres.behavior_status})", name="dos")
    again = FL.repaired_result(b.fault, fixes) if b.fault is not None else truth
    verified = A.validate(b.program, again).valid and A.freshness(A.record_of(again), b.program, b.case.kind, MD.VARS_SYMBOLS) == MD.CURRENT and fres.validation_status == MD12.VALID and fres.behavior_status == MD12.EQUIVALENT
    st.markdown("**Dossier ready** - program, graph, analysis fingerprints, first divergence, error, repair, convergence evidence, optimization implication and verification are all consistent with your investigation.")
    if not ui.is_done(ctx.inst, ctx.namespace):
        if st.button(FILE_LABEL, key=ctx.key("file"), disabled=not verified):
            _file(ctx, b, again, fres, final, act, repair, impl, div, err)
            ui.mark_done(ctx.inst, ctx.namespace)
            st.rerun()
        if not verified:
            st.warning("The corrected analysis or the final program is not verified; the review cannot be filed.")
    else:
        st.success("Program analysis review filed: the Compiler Forge program-analysis contract is ANALYSIS READY, and the review is in the canonical Incident Log.")
        ui.done_caption(ctx.inst, ctx.namespace, "Filed the program analysis review.")
        ui.forge_status_panel()


def _file(ctx: mk.Ctx, b: FL.CaseBuild, again: MD.AnalysisResult, fres, final, act: str, repair: str, impl: str, div, err: str) -> None:
    from components.compiler_construction import cc_forge_state as forge
    aid = f"cc13_capstone_{b.case.case_id}"
    forge.add_analysis_principle("VERIFY_THE_ANALYSIS_THEN_THE_DECISION", "An analysis result is accepted only after its facts are re-derived from the equations; a decision built on it is accepted only after its own preconditions and the comparison with the baseline's behavior agree.")
    mk.record_verified(aid, b.program, again, last=True, decision=act)
    forge.set_analysis_capstone_dossier({"case_id": b.case.case_id, "analysis_kind": b.case.kind, "decision": act, "analysis_error": err, "repair": repair, "program_fingerprint": again.program_fp,
                                         "cfg_fingerprint": again.cfg_fp, "analysis_fingerprint": again.analysis_fp, "final_verdict": fres.verdict, "status": "verified"})
    forge.record_incident_keyed(
        aid, f"Program Analysis Review: {b.case.title}", initial_assumption="A submitted analysis result can be trusted because it says it converged.",
        observed_evidence=(f"Case {b.case.case_id}; {MD.KIND_NAMES[b.case.kind]} on program {again.program_fp}, graph {again.cfg_fp}; the submitted analysis digest {b.submitted.digest()} against the equations' {again.digest()}; "
                           f"first divergence {_loc(b, div)}; the pipeline's decision {b.rule} at instruction {b.index} was {'applied' if b.case.taken else 'declined'}."),
        diagnosis=f"Decision: {act}. Analysis error: {err}. Repair: {repair}. {impl}. The final program's verdict against the baseline: {fres.verdict} (behavior {fres.behavior_status}).",
        learning_takeaway="Review an analysis from re-derived evidence: the equations, the fixed point and the decision's own preconditions - then approve, repair or reject. A correct analysis does not make every optimization correct.",
        details={"category": MD.ANALYSIS_CAPSTONE_REVIEW, "case": b.case.case_id, "analysis_kind": b.case.kind, "analysis_error": err, "decision": act, "program_fingerprint": again.program_fp, "cfg_fingerprint": again.cfg_fp,
                 "analysis_fingerprint": again.analysis_fp, "first_divergent_location": [div.block, div.side] if div else None, "iterations": b.submitted.step_count, "convergence": b.submitted.status,
                 "final_verdict": fres.verdict, "verified": True})
    forge.set_analysis_status("analysis_ready")
    forge.set_arc_status("Arc 13 complete")


MODES = {"read_case": read_case, "inspect_cfg": inspect_cfg, "inspect_defuse": inspect_defuse, "reconstruct_fact": reconstruct_fact, "compare_submitted": compare_submitted,
         "locate_difference": locate_difference, "identify_error": identify_error, "decide_optimization": decide_optimization, "repair_or_reject": repair_or_reject, "rerun_analysis": rerun_analysis,
         "rerun_verification": rerun_verification, "file_review": file_review}
render, is_complete = mk.component(NAMESPACE, MODES)
