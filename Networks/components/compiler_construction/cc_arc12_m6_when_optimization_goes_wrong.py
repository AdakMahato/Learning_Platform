"""Mission 12.6 "When Optimization Goes Wrong": optimizer debugging.

Stage modes (config["mode"]):

    wrong_result 12.6.1   original_vs_optimized 12.6.2   first_difference 12.6.3   inspect_transformation 12.6.4
    check_preconditions 12.6.5   invalid_assumption 12.6.6   build_counterexample 12.6.7   classify_bug 12.6.8
    repair_or_reject 12.6.9   rerun_both 12.6.10   verify_preservation 12.6.11   file_incident 12.6.12

One real incident carried through twelve stages: a broken optimizer propagated a stale constant. The learner establishes the baseline and the candidate, finds the first behavioral difference
from the machine's two traces, reads the optimizer's own provenance, finds the precondition that fails and the assumption behind it, builds a counterexample, classifies the bug, repairs or
rejects the candidate, re-runs both versions and files the incident. Nothing in the diagnosis is shown before the learner submits it.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_mission_kit as mk
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc12_visuals as V

NAMESPACE = "cc_arc12_m6"
YES, NO = mk.YES, mk.NO
PID = "inc_update"


def _incident(ctx: mk.Ctx) -> FL.Injection:
    return FL.enumerate_injections(ctx.prog(PID), (FL.STALE_PROPAGATION,))[0]


def _claim(inj: FL.Injection) -> MD.Check:
    return R.check_at(inj.baseline, inj.rule_id, inj.index, inj.aux)


def wrong_result(ctx: mk.Ctx) -> None:
    ctx.header("🚨", "The Optimized Program Is Wrong", "The build log says the optimizer worked on this program and the build passed. The program now prints the wrong number. Start from the facts.")
    inj = _incident(ctx)
    base, cand = inj.baseline, inj.candidate
    rb, rc = O.run_of(base), O.run_of(cand)
    ui.show_source(base.source, "SOURCE (what the program means)")
    items = [ui.Item("What should the program print?", mk.output_choices(rb.output, mk.out_text(rc.output), "0", "12"), mk.out_text(rb.output), "Run the baseline: it is the reference for what the program means."),
             ui.Item("What does the optimized program print?", mk.output_choices(rc.output, mk.out_text(rb.output), "0", "12"), mk.out_text(rc.output), "Run the candidate."),
             ui.Item("Did the optimized program crash (fault)?", (NO, YES), YES if rc.final.fault else NO, "Read its final status."),
             ui.Item("How does the optimized program end?", mk.status_options(), mk.status_word(rc.final.status), "Read the candidate's final status."),
             ui.Item("Is 'the program still halts normally' evidence that the optimization is correct?", (NO, YES), NO, "A program can halt normally and compute the wrong value.")]
    solved = ui.choice_task(ctx.inst, "wrong", items)
    ctx.complete_if(solved, "Established that the optimized program's behavior is wrong.")


def original_vs_optimized(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Original vs Optimized", "Put the two programs side by side. What exactly did the optimizer change?")
    inj = _incident(ctx)
    d = V.ir_diff_view(ctx.inst, inj.baseline, inj.candidate, name="d")
    changed = [r for r in d["rows"] if r[0] != "unchanged"]
    res = FL.injection_result(inj)
    items = [ui.Item("How many instructions differ between the two programs?", mk.numeric_options(len(changed), 0, 1, 2, 3), str(len(changed)), "Count the rows that are not UNCHANGED."),
             ui.Item("Which instruction of the ORIGINAL was replaced?", mk.instr_choices(inj.baseline), changed[0][1], "Read the Before column of the changed row."),
             ui.Item("What did it become?", mk.instr_choices(inj.candidate), changed[0][2], "Read the After column of the changed row."),
             ui.Item("Did the optimizer shorten the program?", (NO, YES), YES if res.candidate_cost.static < res.baseline_cost.static else NO, "Compare the instruction counts."),
             ui.Item("Did the program's instruction count change at all?", (NO, YES), YES if res.candidate_cost.static != res.baseline_cost.static else NO, "A READ replaced by a CONST is still one instruction.")]
    solved = ui.choice_task(ctx.inst, "diff", items)
    ctx.complete_if(solved, "Read exactly what the optimizer changed.")


def first_difference(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Find the First Behavioral Difference", "Two executions. Where do they first differ, and what is the first observable difference?")
    inj = _incident(ctx)
    base, cand = inj.baseline, inj.candidate
    rb, rc = O.run_of(base), O.run_of(cand)
    eq = EQ.compare(base, rb, cand, rc)
    V.trace_delta_view(ctx.inst, rb, rc, name="delta")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Baseline**")
        st.dataframe(ui.trace_rows(rb), hide_index=True, width="stretch")
    with c2:
        st.markdown("**Candidate**")
        st.dataframe(ui.trace_rows(rc), hide_index=True, width="stretch")
    steps = tuple(f"step {k}" for k in range(max(len(rb.events), len(rc.events)) + 1))
    items = [ui.Item("At which step do the two TRACES first differ?", steps, f"step {eq.first_divergent_step}", "Walk both traces from step 0; the first step whose instruction or effect differs."),
             ui.Item("What is the first OBSERVABLE difference?", ("output", "status", "symbols", "fault"), eq.first_difference_field, "Compare status, then fault, then the printed output, then the final values."),
             ui.Item("Is the instruction at the first differing step the root cause?", ("it may only be where the evidence first shows; the cause is the rewrite that produced it", "yes, always", "no, the PRINT is always the cause", "there is no cause"),
                     "it may only be where the evidence first shows; the cause is the rewrite that produced it", "The first visible difference shows where to start looking."),
             ui.Item("Are the two traces the same length?", (YES, NO), YES if len(rb.events) == len(rc.events) else NO, "Count the events of each.")]
    solved = ui.choice_task(ctx.inst, "first", items)
    ctx.complete_if(solved, "Located the first behavioral difference from two real traces.")


def inspect_transformation(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "Inspect the Transformation", "The optimizer keeps a log of what it did. Read its claim: which rule, where, using what.")
    inj = _incident(ctx)
    ui.show_program(inj.baseline, "Baseline", {inj.index: "rewritten", inj.aux: "the supply the optimizer used"})
    st.caption(f"Optimizer log: {inj.rule_id} at instruction {inj.index}, using the write at instruction {inj.aux}.")
    wr = inj.baseline.instructions[inj.aux]
    items = [ui.Item("Which rule did the optimizer claim to apply?", mk.rule_names(), mk.rname(inj.rule_id), "Read the first words of the log."),
             ui.Item("Which instruction did it rewrite?", mk.instr_choices(inj.baseline), inj.baseline.instructions[inj.index].text(), "The log gives the instruction number."),
             ui.Item("Which earlier instruction supplied the constant it used?", mk.instr_choices(inj.baseline), wr.text(), "The log gives the write it used."),
             ui.Item("What did the rewrite put in place of the READ?", mk.instr_choices(inj.candidate), inj.bad[0], "Read the candidate's changed instruction."),
             ui.Item("What pattern does this rule look for?", tuple(MD.RULE_PATTERN[r] for r in (MD.CONST_PROP, MD.CONST_FOLD, MD.BRANCH_SIMPLIFY, MD.UNUSED_LABEL)), MD.RULE_PATTERN[inj.rule_id], "Match the rule the log names with its pattern.")]
    solved = ui.choice_task(ctx.inst, "log", items)
    ctx.complete_if(solved, "Read the optimizer's claim.")


def check_preconditions(ctx: mk.Ctx) -> None:
    ctx.header("🧾", "Check Its Preconditions", "The rule says when it may be applied. Check the claim against each precondition yourself.")
    inj = _incident(ctx)
    chk = _claim(inj)
    ui.show_program(inj.baseline, "Baseline", {inj.index: "the READ", inj.aux: "the supply used"})
    V.preconditions_inspector(ctx.inst, chk, reveal=False, name="pre")
    items = [ui.Item(f"Does this hold? {pr.text}", (YES, NO), YES if pr.holds else NO, "Look at the instructions between the write the optimizer used and the READ.") for pr in chk.preconditions]
    items.append(ui.Item("So the optimizer's rewrite was", mk.classes(), chk.classification, "Any failing safety precondition makes the rewrite UNSAFE."))
    solved = ui.choice_task(ctx.inst, "pre", items)
    if solved:
        V.preconditions_inspector(ctx.inst, chk, reveal=True, name="pre2")
    ctx.complete_if(solved, "Found the failing precondition.")


def invalid_assumption(ctx: mk.Ctx) -> None:
    ctx.header("💭", "Find the Invalid Assumption", "Every unsafe rewrite rests on an assumption that is false. Which one did this optimizer make?")
    inj = _incident(ctx)
    chk = _claim(inj)
    others = [k for k in FL.KINDS if k != inj.kind][:3]
    opts = tuple(dict.fromkeys([FL.KIND_META[inj.kind][3]] + [FL.KIND_META[k][3] for k in others]))
    items = [ui.Item("Which description matches what this optimizer did wrong?", opts, FL.KIND_META[inj.kind][3], "Compare each description with the failing precondition and the log."),
             ui.Item("Which precondition's failure exposes the false assumption?", tuple(t for _, t in MD.RULE_PRECONDITIONS[inj.rule_id]), chk.failed()[0].text, "It is the one marked as failing."),
             ui.Item("What did the optimizer wrongly assume about the location?", ("that no other write changed it after the one it used", "that the location was never read", "that it holds a boolean", "that the program has no PRINT"),
                     "that no other write changed it after the one it used", "The latest write, not the first, decides the value a READ sees.")]
    solved = ui.choice_task(ctx.inst, "assume", items)
    ctx.complete_if(solved, "Named the invalid assumption.")


def build_counterexample(ctx: mk.Ctx) -> None:
    ctx.header("🧪", "Build the Counterexample", "A counterexample is a concrete situation where the rewrite goes wrong. Vary a literal of the baseline and run both versions; find where they disagree - and where they happen to agree.")
    inj = _incident(ctx)
    ok, rows = ui.counterexample_task(ctx.inst, "cex", inj, need_agreement=True)
    if not ok:
        return
    agree = tuple(f"{r.value}" for r in rows if r.equivalent)
    items = [ui.Item("For which of the values you tried did the rewritten program still match the baseline? (select all)", tuple(f"{r.value}" for r in rows), agree, "Read the Behavior column.", multi=True),
             ui.Item("Why does it match for those values?", ("the stale constant happens to equal the correct value there", "the optimizer was right", "the machine skipped the READ", "the PRINT was removed"), "the stale constant happens to equal the correct value there",
                     "The rewrite used an old value; for the values where the old and new values coincide, nothing shows."),
             ui.Item("Would testing only the values for which it agrees have exposed the bug?", (NO, YES), NO, "Testing only agreeing cases cannot reveal an unsafe rewrite.")]
    solved = ui.choice_task(ctx.inst, "cex2", items)
    ctx.complete_if(solved, "Built a counterexample and saw where the bug hides.")


def classify_bug(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Classify the Optimizer Bug", "Name the kind of incident, and say which check would have caught it before the output was wrong.")
    inj = _incident(ctx)
    chk = _claim(inj)
    items = [ui.Item("What category of optimization incident is this?", MD.INCIDENT_CATEGORIES, inj.category, "Match the false assumption with the category's meaning."),
             ui.Item("Which check would have caught it BEFORE any run?", ("checking the rule's preconditions", "counting the instructions", "validating that labels exist", "checking the trace length"), "checking the rule's preconditions", "The no-intervening-write precondition fails on the baseline alone."),
             ui.Item("Which check caught it AFTER the rewrite?", ("comparing observable behavior with the baseline", "validating the IR", "counting the instructions", "nothing caught it"), "comparing observable behavior with the baseline", "The candidate's output differs from the baseline's."),
             ui.Item("Did the Arc 9 validator reject the candidate?", (NO, YES), YES if O.validate(inj.candidate).status == MD.INVALID else NO, "The candidate is structurally valid ForgeIR."),
             ui.Item("Is structurally valid IR enough to accept a candidate?", (NO, YES), NO, "Valid IR can still compute the wrong thing.")]
    solved = ui.choice_task(ctx.inst, "cls", items)
    ctx.complete_if(solved, "Classified the incident and located the checks that catch it.")


def repair_or_reject(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "Repair the Rule or Reject the Candidate", "Make the program right again. You may restore what the optimizer wrongly replaced (rejecting the candidate): the unchanged baseline is the reference, and the validator and the machine judge each edit.")
    inj = _incident(ctx)
    ui.show_program(inj.baseline, "The baseline (never edited)")
    ok, cur = ui.edit_task(ctx.inst, "fix", inj.baseline, inj.candidate, lambda c, r: FL.repair_complete(inj, c), goal_text="make the candidate valid and behavior-preserving, equal to the baseline up to renaming")
    ctx.complete_if(ok, "Repaired the candidate and verified it.")


def rerun_both(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Re-run Both Versions", "Run the baseline and your repaired program.")
    inj = _incident(ctx)
    if not mk.need(ctx, (9,)):
        return
    fixed = mk.learner_edit(ctx, 9, "fix")
    ok = ui.run_pair_task(ctx.inst, "pair", inj.baseline, fixed, labels=("the baseline", "your repaired program"))
    if not ok:
        return
    rb, rf = O.run_of(inj.baseline), O.run_of(fixed)
    items = [ui.Item("What does your repaired program print?", mk.output_choices(rf.output, mk.out_text(O.run_of(inj.candidate).output)), mk.out_text(rf.output), "Run it."),
             ui.Item("Does it print what the baseline prints?", (YES, NO), YES if rb.output == rf.output else NO, "Compare the two outputs."),
             ui.Item("Do the two programs execute the same steps?", (YES, NO), YES if EQ.compare(inj.baseline, rb, fixed, rf).trace_equal else NO, "Compare the traces."),
             ui.Item("Does your repaired program still contain the broken rewrite?", (NO, YES), YES if inj.bad[0] in fixed.texts() else NO, "Look for the instruction the optimizer introduced.")]
    solved = ui.choice_task(ctx.inst, "both", items)
    ctx.complete_if(solved, "Re-ran the baseline and the repaired program.")


def verify_preservation(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Verify Behavior Preservation", "Verify the repair with the same comparison that should have caught the bug - and notice what happens to the OLD verification.")
    inj = _incident(ctx)
    if not mk.need(ctx, (9,)):
        return
    fixed = mk.learner_edit(ctx, 9, "fix")
    res = O.evaluate(inj.baseline, fixed, None)
    old = O.record_of(FL.injection_result(inj))
    fresh_old = O.freshness(old, inj.baseline, fixed)
    V.behavior_lens(ctx.inst, res.equivalence, name="beh")
    items = [ui.Item("Is the observable behavior of your repaired program the baseline's?", (YES, NO), YES if res.behavior_status == MD.EQUIVALENT else NO, "Compare status, output and final symbols."),
             ui.Item("Is the repaired program valid ForgeIR?", (YES, NO), YES if res.validation_status == MD.VALID else NO, "Run the validator."),
             ui.Item("What is the freshness of the verification that was recorded for the BROKEN candidate, now applied to your repaired program?", MD.FRESHNESS, fresh_old, "A verification belongs to the exact programs it verified."),
             ui.Item("May the old verification be shown as current for the repaired program?", (NO, YES), NO, "It describes different instructions; showing it as current would be false."),
             ui.Item("What is the optimizer's verdict for the repaired program?", mk.verdicts(), res.verdict, "Read the real verdict (a program that equals the baseline has no benefit).")]
    solved = ui.choice_task(ctx.inst, "ver", items)
    ctx.complete_if(solved, "Verified the repair and kept the old verification from posing as current.")


def file_incident(ctx: mk.Ctx) -> None:
    ctx.header("📬", "File the Optimization Incident", "Collect the evidence into the incident report. It is built from YOUR investigation: the first difference, the failing precondition, the category and the repair.")
    inj = _incident(ctx)
    if not mk.need(ctx, (9, 11)):
        return
    fixed = mk.learner_edit(ctx, 9, "fix")
    res = FL.injection_result(inj)
    fres = O.evaluate(inj.baseline, fixed, None)
    chk = _claim(inj)
    log = ui.state(ctx.stage_inst(9)).get("fix", {}).get("log", [])
    edit = log[-1]["edit"] if log else "restored the original instruction"
    items = [ui.Item("Rule the optimizer claimed", mk.rule_names(), mk.rname(inj.rule_id), "From the optimizer's log."),
             ui.Item("Instruction it rewrote", mk.index_choices(inj.baseline), str(inj.index), "From the optimizer's log."),
             ui.Item("Precondition that failed", tuple(t for _, t in MD.RULE_PRECONDITIONS[inj.rule_id]), chk.failed()[0].text, "From the preconditions check."),
             ui.Item("First observable difference", ("output", "status", "symbols", "fault"), res.equivalence.first_difference_field, "From the behavior comparison."),
             ui.Item("Incident category", MD.INCIDENT_CATEGORIES, inj.category, "From your classification."),
             ui.Item("Behavior of the repaired program", (MD.EQUIVALENT, MD.DIFFERENT), fres.behavior_status, "From the verification of your repair."),
             ui.Item("What justifies calling the repair verified?", ("the comparison with the baseline's observable behavior on the machine", "the program looks shorter", "the optimizer said it was fine", "the rule name"),
                     "the comparison with the baseline's observable behavior on the machine", "A repair is justified by the comparison, not by appearance.")]
    solved = ui.choice_task(ctx.inst, "dossier", items)
    ctx.complete_if(solved, "Collected the evidence of the incident.")
    if solved:
        st.caption(f"Repair applied: {edit}.")
        mk.incident_from_injection(ctx, f"cc12_incident_{inj.kind.lower()}", f"Optimization incident: {inj.title}", inj, repaired=fixed, assumption="The optimized program is fine because it validated and halted.",
                                   takeaway="Check a rule's preconditions before applying it, and verify every candidate against the baseline's observable behavior.")


MODES = {"wrong_result": wrong_result, "original_vs_optimized": original_vs_optimized, "first_difference": first_difference, "inspect_transformation": inspect_transformation,
         "check_preconditions": check_preconditions, "invalid_assumption": invalid_assumption, "build_counterexample": build_counterexample, "classify_bug": classify_bug,
         "repair_or_reject": repair_or_reject, "rerun_both": rerun_both, "verify_preservation": verify_preservation, "file_incident": file_incident}
render, is_complete = mk.component(NAMESPACE, MODES)
