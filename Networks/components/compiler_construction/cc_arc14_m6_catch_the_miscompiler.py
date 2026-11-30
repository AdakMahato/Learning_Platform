"""Mission 14.6 "Catch the Miscompiler": the method for finding a wrong build, walked on a small known defect.

Stage modes (config["mode"]):

    the_machine_did_the_wrong_thing 14.6.1   what_should_have_happened 14.6.2    check_the_source_boundary 14.6.3   check_the_ir 14.6.4
    check_the_optimized_ir 14.6.5            check_the_analysis_evidence 14.6.6   check_the_target_code 14.6.7       find_the_first_divergence 14.6.8
    classify_the_failure 14.6.9              repair_the_right_layer 14.6.10       regression_not_just_success 14.6.11  miscompiler_review 14.6.12

A build prints something other than what the source asks for. The method: say what SHOULD have happened (from the IR), check each boundary of the pipeline in order with evidence, locate the FIRST divergence,
classify the failure, repair at the layer where the defect lives (not where the symptom shows), and verify against a regression corpus - not just against the program that failed. The three practice cases
here (P1 operand order, P2 branch sense, P3 shared storage cell) are not the six rescue cases of the capstone.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc14_audit as AU
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V
from components.compiler_construction import cc_arc12_optimizer as O12

NAMESPACE = "cc_arc14_m6"
YES, NO = mk.YES, mk.NO
P1 = "PRACTICE-1"
LOWERING = (AU.STORAGE, AU.SELECTION, AU.BRANCH, AU.REGISTERS)


def _txt(o) -> str:
    return ", ".join(o.output) if o.output else ui.NOTHING_PRINTED


def the_machine_did_the_wrong_thing(ctx: mk.Ctx) -> None:
    ctx.header("🚨", "The Machine Did the Wrong Thing", "A build of this program prints something that does not look right. Before touching anything, say what you can and cannot conclude from what you see.")
    c = CS.case(P1)
    a = CS.faulty(P1)
    ui.show_source(a.baseline.source)
    st.markdown(f"**Report:** {c.blurb}")
    obs = CS.observed_observable(P1)
    ui.show_asm(a.gen.items, "The build's ForgeASM")
    st.markdown(f"**Observed output of the build:** {_txt(obs)}")
    items = [ui.Item("What does the build print?", mk.output_choices_(obs.output, "5, 2, -5", "9, 4, 4"), _txt(obs), "Read the observed output above."),
             ui.Item("From this output alone, can you say WHICH part of the compiler is wrong?", (NO, YES), NO, "A wrong output is an observation; the cause could be in any layer that touches the value."),
             ui.Item("What do you need before you can call the output wrong?", ("what the program SHOULD have printed", "a faster machine", "a longer listing", "a different language"), "what the program SHOULD have printed", "A wrong result is a difference from an expected one."),
             ui.Item("Is changing the listing by hand a good first move? (hand-stated)", (NO, YES), NO, "A hand edit may hide the symptom while leaving the cause in place.")]
    solved = ui.choice_task(ctx.inst, "obs", items)
    ctx.complete_if(solved, "Separated what is observed from what is concluded.")


def what_should_have_happened(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "What Should Have Happened?", "The IR is the specification: run it on the ForgeIR machine. Predict what the IR run does, lock your prediction, then compare it with what the build did.")
    a = CS.faulty(P1)
    exp, obs = CS.expected_observable(P1), CS.observed_observable(P1)
    ui.show_source(a.baseline.source)
    pitems = [ui.PItem("What does the IR run print?", mk.output_choices_(exp.output, "-5, 0, 5", "9, 4, 4"), _txt(exp)), ui.PItem("What is the IR run's final status?", ("HALTED", "FAULTED"), exp.status), ui.PItem("Do the IR run and the build print the same?", ("yes", "no"), "yes" if exp.output == obs.output else "no")]
    ok = ui.prediction_task(ctx.inst, "exp", pitems, reveal=lambda: st.markdown(f"**IR run:** {_txt(exp)} · **build:** {_txt(obs)}"))
    if not ok:
        return
    first = next(k for k, (x, y) in enumerate(zip(exp.output, obs.output)) if x != y)
    items = [ui.Item("At which output position do the two first differ?", mk.numeric_options(first, 0, 1, 2), str(first), "Compare the two outputs from the first value."),
             ui.Item("Is the status different?", (NO, YES), mk.yes_no(exp.status != obs.status), "Both runs end HALTED: the difference is in the values."),
             ui.Item("Which observable field is the first to differ?", ("the output", "the final status", "the fault", "nothing"), "the output", "The equivalence check compares four fields in a fixed order; find the first one on which the two runs disagree.")]
    solved = ui.choice_task(ctx.inst, "exp_q", items)
    ctx.complete_if(solved, "Established the expected behavior from the IR and compared it with the build.")


def check_the_source_boundary(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Check the Source Boundary", "Start at the beginning of the pipeline. Did the source mean what the IR says? If the front end were wrong, the IR itself would already be wrong.")
    a = CS.faulty(P1)
    ui.show_source(a.baseline.source)
    fp = a.fps()
    items = [ui.Item("Did the source parse?", (YES, NO), mk.yes_no(a.parse_ok), "The pipeline records whether the parser accepted the source."),
             ui.Item("What is the status of the semantic analysis?", ("READY", "BLOCKED", "NOT READY"), a.semantic_status, "The lowering view reports its readiness."),
             ui.Item("Does the IR's own run give the output you expect from reading the source? (a - b, a / b, b - a with a = 9, b = 4)", (YES, NO), YES, "9 - 4 = 5, 9 / 4 = 2, 4 - 9 = -5: that is what the IR run printed."),
             ui.Item("So is the front end the cause of the wrong output?", (NO, YES), NO, "The IR already matches the source; the wrong value appears later."),
             ui.Item("What is the status of the IR fingerprint check?", ("CURRENT", "STALE"), "CURRENT" if not PLCHK(a) else "STALE", "No artifact in the chain is out of date.")]
    solved = ui.choice_task(ctx.inst, "src", items)
    ctx.complete_if(solved, "Cleared the source boundary with evidence.")


def PLCHK(a):
    from components.compiler_construction import cc_arc14_pipeline as PL
    return PL.check_chain(a)


def check_the_ir(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Check the IR", "The IR is the specification the backend must meet. Check that it is itself valid, and that running it gives the behavior the source describes.")
    a = CS.faulty(P1)
    v = O12.validate(a.baseline)
    ui.show_ir(a.baseline)
    exp = CS.expected_observable(P1)
    items = [ui.Item("What does the validator say about this IR?", ("VALID", "INVALID"), v.status, "The Arc 12 validator checks the IR's structure and use of temporaries."),
             ui.Item("What does the IR run print?", mk.output_choices_(exp.output, "-5, 0, 5"), _txt(exp), "Run the IR on the ForgeIR machine."),
             ui.Item("Is the IR the place the wrong value first appears?", (NO, YES), NO, "The IR already has the right values."),
             ui.Item("Where does that leave the investigation?", ("in a later stage of the pipeline", "in the source", "in the IR", "nowhere"), "in a later stage of the pipeline", "Source and IR are cleared; the optimizer, the analysis and the backend remain.")]
    solved = ui.choice_task(ctx.inst, "ir", items)
    ctx.complete_if(solved, "Cleared the IR boundary.")


def check_the_optimized_ir(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "Check the Optimized IR", "If an optimization changed the meaning, the backend would faithfully translate the wrong thing. Run the optimizer audit: does the optimized IR behave like the IR it was made from?")
    a = CS.faulty(P1)
    rep = CS.probe_report(P1, AU.OPTIMIZER)
    st.dataframe([{"Requirement": r.required, "The optimized IR": r.actual, "Result": "match" if r.ok else "MISMATCH"} for r in rep.rows], hide_index=True, width="stretch")
    same = a.optimized.texts() == a.baseline.texts()
    items = [ui.Item(f"How many of the {rep.checked} compared fields match?", mk.numeric_options(sum(1 for r in rep.rows if r.ok), 0, 2, 3), str(sum(1 for r in rep.rows if r.ok)), "Count the match rows."),
             ui.Item("Does the optimized IR behave like the IR?", (YES, NO), mk.yes_no(rep.passed), "Every compared field matches."),
             ui.Item("Was this program changed by the optimizer at all?", (NO, YES), mk.yes_no(not same), "This build compiled the IR as it was, with optimization off."),
             ui.Item("So is the optimizer the cause of the wrong output?", (NO, YES), mk.yes_no(not rep.passed), "The optimized IR is behaviorally the IR.")]
    solved = ui.choice_task(ctx.inst, "opt", items)
    ctx.complete_if(solved, "Cleared the optimizer boundary with an audit.")


def check_the_analysis_evidence(ctx: mk.Ctx) -> None:
    ctx.header("🗂️", "Check the Analysis Evidence", "A backend can be misled by an artifact that is out of date. Run the freshness audit: was every artifact in the chain made from the artifact now on file?")
    a = CS.faulty(P1)
    rep = CS.probe_report(P1, AU.FRESHNESS)
    st.dataframe([{"Requirement": r.required, "Evidence": r.actual, "Result": "current" if r.ok else "STALE"} for r in rep.rows], hide_index=True, width="stretch")
    V.pipeline_explorer(ctx.inst, a, name="pipe", selectable=False)
    items = [ui.Item(f"How many of the {rep.checked} dependency checks are current?", mk.numeric_options(sum(1 for r in rep.rows if r.ok), 0, 3, 8), str(sum(1 for r in rep.rows if r.ok)), "Count the rows marked current."),
             ui.Item("Is any artifact stale?", (NO, YES), mk.yes_no(not rep.passed), "Every artifact was made from the one now on file."),
             ui.Item("Does the register allocator's analysis matter for THIS build? (hand-stated)", ("it is current, so it cannot explain the wrong value", "it is stale and explains it", "this backend never reads it", "it is missing"), "it is current, so it cannot explain the wrong value", "A current analysis rules the analysis out."),
             ui.Item("What is left to check?", ("the target code the backend generated", "the source", "the parser", "the optimizer"), "the target code the backend generated", "The earlier boundaries are cleared.")]
    solved = ui.choice_task(ctx.inst, "fresh", items)
    ctx.complete_if(solved, "Cleared the analysis and artifact-freshness boundary.")


def check_the_target_code(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Check the Target Code", "The target listing is where the defect must be. Four audits each check one contract of the lowering. Read what each found - and notice that a failed audit tells you where to look, not what to change.")
    reps = {p: CS.probe_report(P1, p) for p in LOWERING}
    st.dataframe([{"Audit": r.title, "Question": r.question, "Items checked": r.checked, "Verdict": r.verdict} for r in reps.values()], hide_index=True, width="stretch")
    failed = frozenset(p for p, r in reps.items() if not r.passed)
    ok = ui.fact_table_task(ctx.inst, "which", [("bad", "Audits that found a mismatch")], LOWERING, {"bad": failed}, labels={p: reps[p].title for p in LOWERING}, principle="Read each audit's verdict: 'no mismatch found' or a count of items that do not match.")
    if not ok:
        return
    bad = reps[next(iter(failed))]
    row = bad.failed[0]
    items = [ui.Item("How many items did the failing audit find that do not match?", mk.numeric_options(len(bad.failed), 0, 1, 4), str(len(bad.failed)), "Read its verdict."),
             ui.Item("What did the failing audit require, and what did the listing do?", tuple(dict.fromkeys([f"required: {row.required}; the listing: {row.actual}", f"required: {row.required}; the listing: {row.required}", "required: nothing; the listing: nothing", f"required: {row.actual}; the listing: {row.required}"])), f"required: {row.required}; the listing: {row.actual}", "Each row states the requirement and what the artifact does."),
             ui.Item("Does a failed audit say what to change? (hand-stated)", (NO, YES), NO, "It names a boundary and an item; the repair is a separate decision."),
             ui.Item("Can a passing audit rule out a defect elsewhere? (hand-stated)", ("only the contract that audit checks", "every defect", "nothing", "only the source"), "only the contract that audit checks", "Each audit checks one contract.")]
    solved = ui.choice_task(ctx.inst, "which_q", items)
    ctx.complete_if(solved, "Ran the four lowering audits and read their evidence.")


def find_the_first_divergence(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Find the First Divergence", "The two runs - the IR's and the build's - produce a sequence of observable effects: stores to program variables, prints, a fault, the end. The FIRST effect at which they differ is where to start.")
    a = CS.faulty(P1)
    div = CS.divergence(P1)
    st.markdown(f"**First divergence:** {CS.first_divergence_text(div)}")
    opts, good = mk.line_options(a.gen, div.target_pc, P1)
    pitems_ = [ui.Item("Which target instruction made the first observable effect that differs from the IR's?", opts, good, "Find the instruction named in the divergence line above."),
               ui.Item("What kind of effect is the first difference?", ("a store to a program variable", "a print", "a fault", "the way the run ended"), {"write": "a store to a program variable", "print": "a print", "fault": "a fault", "end": "the way the run ended"}[(div.target or div.source).kind], "The divergence names its kind."),
               ui.Item("Is the instruction at that position necessarily the CAUSE? (hand-stated)", (NO, YES), NO, "It is where the difference first shows; the cause is whatever made that instruction compute the wrong thing."),
               ui.Item("Which IR instruction was that target instruction made from?", mk.numeric_options(div.ir_index, 0, 2, 9), str(div.ir_index), "Read the provenance of the instruction.")]
    solved = ui.choice_task(ctx.inst, "div", pitems_)
    V.assembly_listing_annotator(ctx.inst, a.gen, name="annot", selectable=False)
    ctx.complete_if(solved, "Located the first observable divergence and its IR parent.")


def classify_the_failure(ctx: mk.Ctx) -> None:
    ctx.header("🗃️", "Classify the Failure", "Failures come in kinds, and the kind points to where to look. Three builds went wrong in different ways. Classify each from what first differs between its run and the IR's.")
    from dataclasses import replace
    prog = mk.prog("a14_order")
    sw = CG.generate(prog, CG.BackendPolicy(defects=(CG.D_SWAP_NONCOMMUTATIVE,)))
    good = CG.generate(mk.prog("a14_sum"), CG.DEFAULT_POLICY)
    extra = replace(good, items=good.items[:-1] + (ISA.li("R0", 99), ISA.store("F0.slot0", "R0"), ISA.halt()))
    nohalt = replace(good, items=good.items[:-1])
    kinds = ("the output differs", "the output is right but a final variable value differs", "the output is right but the run ends differently (status or fault)")
    builds = (("Build 1", sw), ("Build 2", extra), ("Build 3", nohalt))
    rows, truth = [], {}
    for name, g in builds:
        eq = EQ.compare(g)
        run = MC.execute(list(g.items))
        rows.append((name, f"{name}: prints {', '.join(run.final.output_text()) or ui.NOTHING_PRINTED}, ends {MC.STATUS_TEXT[run.final.status]}"))
        truth[(name, "k")] = kinds[0] if eq.field == "output" else kinds[1] if eq.field == "symbols" else kinds[2]
    ok = ui.grid_task(ctx.inst, "class", rows, [("k", "The first observable difference from the IR's run", kinds)], truth, principle="The equivalence check compares the final status, the output, the final variable values and the fault, in that order: find the first on which the build differs from the IR.")
    if not ok:
        return
    items = [ui.Item("Why does the kind of failure matter? (hand-stated)", ("it narrows which boundary to examine first", "it decides the programming language", "it sets the number of registers", "it picks the output"), "it narrows which boundary to examine first", "A wrong final value points at storage; a wrong print at computation or control flow; a different ending at something missing."),
             ui.Item("Can two different defects have the same kind of symptom? (hand-stated)", (YES, NO), YES, "Yes: operand order and branch sense can both produce a wrong output. That is why audits, not symptoms, decide.")]
    solved = ui.choice_task(ctx.inst, "class_q", items)
    ctx.complete_if(solved, "Classified failures by their first observable difference.")


def repair_the_right_layer(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair the Right Layer", "Choose the boundary where the defect lives and the kind of repair. A fix at the wrong boundary changes nothing; a hand patch of the listing may repair this program and still leave the generator wrong. The real backend is rebuilt and judged.")
    st.markdown(f"**Case:** {CS.case(P1).title} - {CS.case(P1).blurb}")
    ok, cfg = ui.repair_task(ctx.inst, f"repair_{P1}", P1, show=lambda c, v, r: None)
    ctx.complete_if(ok, "Repaired the defect at the layer where it lived and verified the repair.")


def regression_not_just_success(ctx: mk.Ctx) -> None:
    ctx.header("🧪", "Regression, Not Just Success", "A repair that makes one program pass is not yet a repair. Rebuild every program in the regression corpus under the configuration you would leave behind. Predict which fail for a hand patch.")
    c = CS.case(P1)
    patch = CS.apply_repair(P1, CS.Repair(c.layer, CS.PATCH))
    fix = CS.apply_repair(P1, CS.Repair(c.layer, CS.FIX))
    rp, rf = CS.regression(P1, patch), CS.regression(P1, fix)
    labels = {r.pid: r.title for r in rp.rows}
    truth = frozenset(r.pid for r in rp.rows if r.status != EQ.EQUIVALENT)
    ok = ui.fact_table_task(ctx.inst, "fail", [("fail", "Corpus programs that FAIL after the hand patch")], tuple(labels), {"fail": truth}, labels=labels, principle="A hand patch fixes only the listing of the program it was applied to; every other program is still built by the same wrong generator.")
    if not ok:
        return
    st.dataframe([{"Program": r.title, "After the hand patch": r.status, "After the real fix": f.status} for r, f in zip(rp.rows, rf.rows)], hide_index=True, width="stretch")
    items = [ui.Item("How many corpus programs pass after the hand patch?", mk.numeric_options(rp.passed, 0, 1, 4), str(rp.passed), "Count the programs that stay EQUIVALENT."),
             ui.Item("How many pass after the real fix?", mk.numeric_options(rf.passed, 1, 2, 3), str(rf.passed), "Every program in the corpus is rebuilt by the repaired generator."),
             ui.Item("Is the hand patch a repair? (hand-stated)", (NO, YES), NO, "It fixes the symptom of one program; the cause is still in the generator."),
             ui.Item("What does regression testing protect against? (hand-stated)", ("a repair that fixes one case and leaves, or breaks, others", "a slow machine", "a long listing", "an unreadable source"), "a repair that fixes one case and leaves, or breaks, others", "It checks that the repair holds across programs, not just the one that failed.")]
    solved = ui.choice_task(ctx.inst, "fail_q", items)
    ctx.complete_if(solved, "Judged a repair by a regression corpus, not by one passing program.")


def miscompiler_review(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Miscompiler Review", "Review the method, then file the incident for this case with the evidence you gathered.")
    stm = {"say what SHOULD have happened before judging the output": True, "check the boundaries in pipeline order and keep the evidence": True, "the first divergence is where to start looking": True, "the first divergence is always the defect": False,
           "repair where the symptom appears": False, "repair at the layer where the defect lives": True, "one passing program proves a repair": False, "verify against a regression corpus": True}
    truth = frozenset(k for k, v in stm.items() if v)
    ok = ui.fact_table_task(ctx.inst, "review", [("true", "True statements about the method")], tuple(stm), {"true": truth}, principle="Check each statement against what you did in the last eleven stages.")
    if not ok:
        return
    c = CS.case(P1)
    cfg = CS.apply_repair(P1, CS.Repair(c.layer, CS.FIX))
    entry = CS.incident_entry(P1, CS.Repair(c.layer, CS.FIX), cfg)
    st.dataframe([{"Field": k, "Entry": v} for k, v in (("Case", entry.title), ("Symptom", entry.symptom), ("First divergence", entry.first_divergence), ("Boundary", entry.boundary), ("Repair", entry.repair),
                                                        ("Verified listing", entry.verification_fp), ("Regression", entry.regression), ("Status", entry.status))], hide_index=True, width="stretch")
    items = [ui.Item("What is the status of this incident?", (CS.RESOLVED, CS.REPAIRED, CS.OPEN), entry.status, "The repair is verified equivalent and the whole corpus passes."),
             ui.Item("What does the incident record let a later engineer do? (hand-stated)", ("reproduce the failure, see the evidence and trust the repair", "skip testing", "avoid the backend", "forget the cause"), "reproduce the failure, see the evidence and trust the repair", "Evidence, not memory, is the record.")]
    items.append(ui.Item("Transfer: a new build misbehaves only on programs with two nested decisions. Where do you begin?", ("with the expected behavior, then the boundary audits in order and the first divergence", "by editing the nested-decision listing by hand", "by rebuilding until it passes", "by changing the source program"), "with the expected behavior, then the boundary audits in order and the first divergence", "The method does not depend on the defect: expected behavior, evidence by boundary, first divergence."))
    solved = ui.choice_task(ctx.inst, "review_q", items)
    ctx.complete_if(solved, "Walked the method and had the repair verified by evidence.")
    if ui.is_done(ctx.inst, ctx.namespace):
        mk.file_incident_for_case(ctx, P1, CS.Repair(c.layer, CS.FIX), cfg)


MODES = {"the_machine_did_the_wrong_thing": the_machine_did_the_wrong_thing, "what_should_have_happened": what_should_have_happened, "check_the_source_boundary": check_the_source_boundary, "check_the_ir": check_the_ir,
         "check_the_optimized_ir": check_the_optimized_ir, "check_the_analysis_evidence": check_the_analysis_evidence, "check_the_target_code": check_the_target_code, "find_the_first_divergence": find_the_first_divergence,
         "classify_the_failure": classify_the_failure, "repair_the_right_layer": repair_the_right_layer, "regression_not_just_success": regression_not_just_success, "miscompiler_review": miscompiler_review}
render, is_complete = mk.component(NAMESPACE, MODES)
