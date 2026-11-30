"""Mission 14.8 "The Compiler Rescue Operation": the capstone. Six builds misbehave; each is investigated with the SAME twelve stages.

Stage modes (config["mode"]) - each stage works on the ACTIVE case, chosen at the top of the stage:

    open_the_incident 14.8.1          establish_the_expected_behavior 14.8.2   follow_the_program_evidence 14.8.3   run_the_candidate_build 14.8.4
    compare_the_intermediate_forms 14.8.5   inspect_runtime_and_analysis_state 14.8.6   read_the_target_program 14.8.7   locate_the_first_divergence 14.8.8
    build_a_repair_hypothesis 14.8.9  apply_the_repair 14.8.10                 verify_and_regress 14.8.11           file_the_incident 14.8.12

The six cases (A The Calculated Result, B The Two Paths, C The Crowded Block, D The Stored Value, E The Long Chain, F The Final Build) have NEUTRAL titles and blurbs: nothing the learner can see before
running the evidence - a title, a blurb, a status word, the number, shape or length of an answer option - says what is wrong. Every case is judged by the real backend: the expected behavior is the IR's run,
the observed behavior is the build's, the audits are the real boundary probes, the repair rebuilds the real pipeline and the regression corpus is rebuilt by the repaired generator. A case is RESOLVED only when
its repair is verified equivalent, the verification is current for the listing on file, the whole corpus passes and its incident is filed. The mission is complete only when all six are.

Case status model: OPEN -> EXPECTED-BEHAVIOR-ESTABLISHED -> EVIDENCE-GATHERED -> FIRST-DIVERGENCE-LOCATED -> REPAIR-HYPOTHESIS-RECORDED -> REPAIR-APPLIED -> VERIFIED -> REGRESSION-VERIFIED -> RESOLVED.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc14_audit as AU
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_pipeline as PL
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V

NAMESPACE = "cc_arc14_m8"
YES, NO = mk.YES, mk.NO
LOWERING = (AU.STORAGE, AU.SELECTION, AU.BRANCH, AU.REGISTERS)
NO_DIFF = "(no difference)"
ALL = CS.case_ids()


# ------------------------------------------------------------------------------------------------ the per-case record
def _cs(ctx: mk.Ctx) -> dict:
    return ui.state(f"{ctx.mission}_cases")


def _mark(ctx: mk.Ctx, cid: str, stage: int) -> None:
    done = _cs(ctx).setdefault("done", {}).setdefault(cid, [])
    if stage not in done:
        done.append(stage)


def _done(ctx: mk.Ctx, cid: str) -> set[int]:
    return set(_cs(ctx).setdefault("done", {}).get(cid, []))


def _repairs(ctx: mk.Ctx, cid: str) -> list:
    rec = ui.state(ctx.stage_inst(10)).get(f"repair_{cid}") or {}
    return list(rec.get("repairs") or [])


def _config(ctx: mk.Ctx, cid: str) -> CS.Config:
    cfg = CS.case(cid).config
    for b, m in _repairs(ctx, cid):
        cfg = CS.apply_repair(cid, CS.Repair(b, m), cfg)
    return cfg


def _filed(cid: str) -> bool:
    from components.compiler_construction import cc_forge_state as forge
    return forge.incident_id_for_key(f"arc14_rescue_{cid}") is not None


def status_of(ctx: mk.Ctx, cid: str) -> str:
    """The case's status from what the learner has actually done (never from the case's hidden facts)."""
    if _filed(cid):
        return CS.RESOLVED
    if _repairs(ctx, cid):
        cfg = _config(ctx, cid)
        v, r = CS.verify(cid, cfg), CS.regression(cid, cfg)
        if v.status == EQ.EQUIVALENT and r.ok and cfg.faithful:
            return CS.REGRESSED
        if v.status == EQ.EQUIVALENT:
            return CS.VERIFIED
        return CS.REPAIRED
    d = _done(ctx, cid)
    if 9 in d:
        return CS.HYPOTHESIS
    if 8 in d:
        return CS.LOCATED
    if {3, 4, 5, 6, 7} <= d:
        return CS.EVIDENCE
    if 2 in d:
        return CS.EXPECTED
    return CS.OPEN


def _panel(ctx: mk.Ctx) -> str:
    """The case table, and the selector for the active case. Returns the active case id."""
    cs = _cs(ctx)
    cs.setdefault("active", ALL[0])
    rows = [{"Case": CS.case(c).letter, "Title": CS.case(c).title, "Report": CS.case(c).blurb, "Status": status_of(ctx, c)} for c in ALL]
    st.dataframe(rows, hide_index=True, width="stretch")
    labels = {f"{CS.case(c).letter} - {CS.case(c).title}": c for c in ALL}
    cur = next(k for k, v in labels.items() if v == cs["active"])
    pick = st.selectbox("Active case", list(labels), index=list(labels).index(cur), key=ctx.key("active"))
    cs["active"] = labels[pick]
    return cs["active"]


def _need_repair(ctx: mk.Ctx, cid: str) -> bool:
    if not _repairs(ctx, cid):
        st.info(f"Apply a repair for case {CS.case(cid).letter} in stage 14.8.10 first - this stage judges what you did there.")
        return False
    return True


# ------------------------------------------------------------------------------------------------ the twelve stages
def open_the_incident(ctx: mk.Ctx) -> None:
    ctx.header("🚨", "Open the Incident", "Six builds were reported as misbehaving. Each report says only what was seen. Choose a case; every case is investigated with the same twelve stages. Open it by separating what was REPORTED from what anyone has concluded.")
    cid = _panel(ctx)
    c = CS.case(cid)
    items = [ui.Item("Which of these is a report of something OBSERVED, not a diagnosis?", ("the build's behavior is reported to differ from what the program should do", "the operand order of one instruction in the build is wrong", "the optimizer made an unsafe change to the program", "the analysis the allocator read is out of date"), "the build's behavior is reported to differ from what the program should do", "A report says what was seen; the other statements already name a cause nobody has yet shown."),
             ui.Item("What is the first thing to establish before judging a build?", ("what the program SHOULD do", "which register to change", "which pass to blame", "how long the listing is"), "what the program SHOULD do", "Without an expected behavior there is nothing to compare the build with."),
             ui.Item("How many programs are in this case's regression corpus?", mk.numeric_options(len(c.corpus), 4, 5, 8), str(len(c.corpus)), "The corpus is listed in the case's regression set: count its programs."),
             ui.Item("What counts as the case being resolved?", ("a verified repair, a passing corpus and a filed incident", "the first failing program passing its test again", "a longer listing with more explanatory comments", "a ticket closed by the person who opened it"), "a verified repair, a passing corpus and a filed incident", "Resolved is a claim backed by evidence: verification, regression and a record.")]
    solved = ui.choice_task(ctx.inst, f"open_{cid}", items)
    if solved:
        _mark(ctx, cid, 1)
    ctx.complete_if(solved, "Opened a case by separating the report from any conclusion.")


def establish_the_expected_behavior(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Establish the Expected Behavior", "Run the program's IR on the ForgeIR machine: that is what the build is supposed to do. Predict it, lock the prediction, then compare it with the real run.")
    cid = _panel(ctx)
    a = CS.faulty(cid)
    exp = CS.expected_observable(cid)
    ui.show_source(a.baseline.source)
    ui.show_ir(a.baseline)
    faults = ("(none)", "DIVIDE_BY_ZERO", "UNINITIALIZED_STORAGE", "EXECUTION_PC_ERROR")
    pitems = [ui.PItem("What does the IR run print?", mk.output_options(exp.output), ", ".join(exp.output) if exp.output else ui.NOTHING_PRINTED), ui.PItem("How does the IR run end?", ("HALTED", "FAULTED", "STEP_LIMIT_REACHED", "RUNNING"), exp.status),
              ui.PItem("Which fault, if any, does the IR run end with?", faults, exp.fault or "(none)")]
    ok = ui.prediction_task(ctx.inst, f"expected_{cid}", pitems, reveal=lambda: st.markdown("**IR run:** " + (", ".join(exp.output) or ui.NOTHING_PRINTED) + f" · {exp.status}"))
    if ok:
        _mark(ctx, cid, 2)
    ctx.complete_if(ok, "Established the expected behavior from the IR run.")


def follow_the_program_evidence(ctx: mk.Ctx) -> None:
    ctx.header("📚", "Follow the Program Evidence", "Read the program the build was made from: its size, its blocks, its variables. These are facts about the program, not about the build.")
    cid = _panel(ctx)
    a = CS.faulty(cid)
    p = a.baseline
    cfg = CG.cfg_of(p)
    ui.show_source(p.source)
    ui.show_ir(p)
    dec = any(x.kind == "CJUMP" for x in p.instructions)
    items = [ui.Item("How many ForgeIR instructions does the program have?", mk.numeric_options(len(p), 8, 16, 30), str(len(p)), "Count the lines of the IR listing."),
             ui.Item("How many basic blocks does it have?", mk.numeric_options(len(cfg.blocks), 1, 2, 4), str(len(cfg.blocks)), "A block ends at a jump or before a label."),
             ui.Item("How many program variables does it declare?", mk.numeric_options(len(p.symbol_cells), 1, 2, 4), str(len(p.symbol_cells)), "Count the variable cells in the storage map."),
             ui.Item("Does it contain a decision (a conditional jump)?", (NO, YES), mk.yes_no(dec), "Look for a CJUMP in the IR.")]
    solved = ui.choice_task(ctx.inst, f"program_{cid}", items)
    if solved:
        _mark(ctx, cid, 3)
    ctx.complete_if(solved, "Read the facts of the program the build came from.")


def run_the_candidate_build(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Run the Candidate Build", "Now the build under suspicion. Predict what it does, lock the prediction, then see its real run.")
    cid = _panel(ctx)
    a = CS.faulty(cid)
    obs, exp = CS.observed_observable(cid), CS.expected_observable(cid)
    ui.show_asm(a.gen.items, "The build's ForgeASM")
    faults = ("(none)", "DIVIDE_BY_ZERO", "UNINITIALIZED_STORAGE", "UNINITIALIZED_REGISTER")
    same = "the same as the expected behavior" if (obs.status, obs.output, obs.symbols, obs.fault) == (exp.status, exp.output, exp.symbols, exp.fault) else "different from the expected behavior"
    pitems = [ui.PItem("What does the build print?", mk.output_options(obs.output), ", ".join(obs.output) if obs.output else ui.NOTHING_PRINTED), ui.PItem("How does the build's run end?", ("HALTED", "FAULTED", "STEP_LIMIT_REACHED", "RUNNING"), obs.status),
              ui.PItem("Which fault, if any, does the build end with?", faults, obs.fault or "(none)"), ui.PItem("Compared with the expected behavior, the build's behavior is", ("the same as the expected behavior", "different from the expected behavior", "cannot be compared"), same)]
    ok = ui.prediction_task(ctx.inst, f"build_{cid}", pitems, reveal=lambda: ui.show_state(a.run.final))
    if ok:
        _mark(ctx, cid, 4)
    ctx.complete_if(ok, "Predicted and ran the candidate build.")


def compare_the_intermediate_forms(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "Compare the Intermediate Forms", "Between the source and the target the program passed through an optimized form. Run the optimizer audit: does the optimized IR behave like the IR it was made from?")
    cid = _panel(ctx)
    a = CS.faulty(cid)
    rep = CS.probe_report(cid, AU.OPTIMIZER)
    st.dataframe([{"Requirement": r.required, "The optimized IR": r.actual, "Result": "match" if r.ok else "MISMATCH"} for r in rep.rows], hide_index=True, width="stretch")
    fields = ("the output", "the final status", "the final variable values", "the fault", NO_DIFF)
    bad = [r for r in rep.rows if not r.ok]
    first = NO_DIFF if not bad else {"final status": fields[1], "output": fields[0], "final symbol values": fields[2], "fault": fields[3]}[next(k for k in ("final status", "output", "final symbol values", "fault") if bad[0].required.startswith(k))]
    changed = len(a.optimized) != len(a.baseline) or a.optimized.texts() != a.baseline.texts()
    items = [ui.Item("Does the optimized IR behave like the IR it was made from?", (YES, NO), mk.yes_no(rep.passed), "Read the result column of the audit."),
             ui.Item("Which observable field is the first to differ between the IR and the optimized IR?", fields, first, "Compare the four rows in order: status, output, final variable values, fault."),
             ui.Item("Is the optimized IR different from the IR in this build?", (NO, YES), mk.yes_no(changed), "Compare the two listings."),
             ui.Item("How many instructions does the optimized IR have?", mk.numeric_options(len(a.optimized), len(a.baseline), 8, 20), str(len(a.optimized)), "Count the lines of the optimized IR.")]
    solved = ui.choice_task(ctx.inst, f"forms_{cid}", items)
    if solved:
        _mark(ctx, cid, 5)
    ctx.complete_if(solved, "Compared the IR with the optimized IR using the audit.")


def inspect_runtime_and_analysis_state(ctx: mk.Ctx) -> None:
    ctx.header("🗂️", "Inspect the Runtime and Analysis State", "Two more pieces of evidence: is every artifact in the chain made from the artifact now on file (the freshness audit), and do the final variable values of the IR run and the build agree?")
    cid = _panel(ctx)
    a = CS.faulty(cid)
    rep = CS.probe_report(cid, AU.FRESHNESS)
    st.dataframe([{"Requirement": r.required, "Evidence": r.actual, "Result": "current" if r.ok else "STALE"} for r in rep.rows], hide_index=True, width="stretch")
    exp, obs = CS.expected_observable(cid), CS.observed_observable(cid)
    st.dataframe([{"Variable": sid, "IR run": v, "Build": dict(obs.symbols).get(sid, "-")} for sid, v in exp.symbols], hide_index=True, width="stretch")
    stale = [f.artifact for f in PL.check_chain(a)]
    which = ("the optimized IR", "the analysis", "the target listing", "(none)")
    pick = {"optimized IR": which[0], "analysis": which[1], "ForgeASM": which[2]}
    items = [ui.Item("Is every artifact made from the artifact now on file?", (YES, NO), mk.yes_no(rep.passed), "The audit lists each dependency as current or stale."),
             ui.Item("Which artifact, if any, is out of date?", which, which[3] if not stale else pick[stale[0]], "Read the audit's rows for a row marked STALE."),
             ui.Item("Do the final variable values of the IR run and the build agree?", (YES, NO), mk.yes_no(exp.symbols == obs.symbols), "Compare the two columns of the table."),
             ui.Item("How many program variables are compared?", mk.numeric_options(len(exp.symbols), 1, 2, 4), str(len(exp.symbols)), "Count the table's rows.")]
    solved = ui.choice_task(ctx.inst, f"state_{cid}", items)
    if solved:
        _mark(ctx, cid, 6)
    ctx.complete_if(solved, "Inspected artifact freshness and the final variable values.")


def read_the_target_program(ctx: mk.Ctx) -> None:
    ctx.header("📖", "Read the Target Program", "Four audits each check one contract of the generated listing. Run each audit yourself, read what it found, then say which audits found a mismatch. An audit reports evidence; it never says what is wrong.")
    cid = _panel(ctx)
    a = CS.faulty(cid)
    V.assembly_listing_annotator(ctx.inst, a.gen, name=f"annot_{cid}", selectable=False)
    ran = _cs(ctx).setdefault("probes", {}).setdefault(cid, [])
    cols = st.columns(len(LOWERING))
    for c_, p in zip(cols, LOWERING):
        with c_:
            if st.button(f"Run: {AU.PROBE_TITLES[p]}", key=ctx.key("probe", cid, p)):
                if p not in ran:
                    ran.append(p)
                st.rerun()
    reps = {p: CS.probe_report(cid, p) for p in ran}
    if reps:
        st.dataframe([{"Audit": r.title, "Question": r.question, "Items checked": r.checked, "Verdict": r.verdict} for r in reps.values()], hide_index=True, width="stretch")
    if len(ran) < len(LOWERING):
        st.caption(f"Run all four audits to continue ({len(ran)} of {len(LOWERING)} run).")
        return
    failed = frozenset(p for p, r in reps.items() if not r.passed)
    ok = ui.fact_table_task(ctx.inst, f"which_{cid}", [("bad", "Audits that found a mismatch")], LOWERING, {"bad": failed}, labels={p: AU.PROBE_TITLES[p] for p in LOWERING}, principle="Read each audit's verdict: 'no mismatch found' or a count of items that do not match.")
    if ok:
        _mark(ctx, cid, 7)
    ctx.complete_if(ok, "Ran the four audits on the target program and read their verdicts.")


def locate_the_first_divergence(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Locate the First Divergence", "Compare the sequence of observable effects of the IR run and of the build. The FIRST effect at which they differ is where the investigation starts.")
    cid = _panel(ctx)
    a = CS.faulty(cid)
    div = CS.divergence(cid)
    st.markdown(f"**First divergence:** {CS.first_divergence_text(div)}")
    opts, good = mk.line_options(a.gen, div.target_pc, cid)
    kind = (div.target or div.source).kind
    kinds = ("a store to a program variable", "a print", "a fault", "the way the run ended")
    items = [ui.Item("Which target instruction made the first effect that differs from the IR's?", opts, good, "Find the instruction named in the divergence line."),
             ui.Item("What kind of effect is the first difference?", kinds, {"write": kinds[0], "print": kinds[1], "fault": kinds[2], "end": kinds[3]}[kind], "The divergence names its kind."),
             ui.Item("Which instruction of the IR the backend compiled was that target instruction made from?", mk.numeric_options(div.ir_index, 0, 3, 9), str(div.ir_index), "Read the provenance of the instruction."),
             ui.Item("Is the instruction at the first divergence necessarily the CAUSE? (hand-stated)", (NO, YES), NO, "It is where the difference first shows; the cause is whatever made it compute or do the wrong thing.")]
    solved = ui.choice_task(ctx.inst, f"div_{cid}", items)
    if solved:
        _mark(ctx, cid, 8)
    ctx.complete_if(solved, "Located the first observable divergence.")


def build_a_repair_hypothesis(ctx: mk.Ctx) -> None:
    ctx.header("💡", "Build a Repair Hypothesis", "From the evidence, say where the defect lives and what you would try first. This is a hypothesis: the next stage tests it by really rebuilding.")
    cid = _panel(ctx)
    c = CS.case(cid)
    titles = tuple(CS.BOUNDARY_TITLES[b] for b in CS.BOUNDARIES)
    items = [ui.Item("At which boundary does the evidence say the defect lives?", titles, CS.BOUNDARY_TITLES[c.layer], "Use the audits and the first divergence: the audit for the right boundary found a mismatch and the evidence earlier in the pipeline was clean."),
             ui.Item("Which evidence supports that hypothesis?", ("the audit for that boundary found a mismatch, and the boundaries before it were clean", "the output looks odd and the listing is unusually long", "the source program contains an error the parser missed", "a colleague believes this boundary is usually the culprit"), "the audit for that boundary found a mismatch, and the boundaries before it were clean", "A hypothesis rests on audits, not on how a listing looks."),
             ui.Item("What would you try first?", ("correct the rule at that boundary and rebuild", "edit the generated listing by hand until it passes", "run the build again and hope the result changes", "change the source program to avoid the problem"), "correct the rule at that boundary and rebuild", "Repairing the rule fixes every program the rule builds; a hand edit fixes one listing.")]
    solved = ui.choice_task(ctx.inst, f"hyp_{cid}", items)
    if solved:
        _mark(ctx, cid, 9)
    ctx.complete_if(solved, "Recorded a repair hypothesis from the evidence.")


def apply_the_repair(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Apply the Repair", "Choose the boundary to repair and the kind of repair. The real backend is rebuilt under your repair and judged by the equivalence check and the regression corpus. A fix at the wrong boundary changes nothing; a hand patch repairs one program only.")
    cid = _panel(ctx)
    ok, cfg = ui.repair_task(ctx.inst, f"repair_{cid}", cid)
    if ok:
        _mark(ctx, cid, 10)
    ctx.complete_if(ok, "Repaired a case at the layer where its defect lived.")


def verify_and_regress(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Verify and Regress", "Check what your repair really achieved: is this program now equivalent, is the verification current for the listing now on file, and does the whole regression corpus pass?")
    cid = _panel(ctx)
    if not _need_repair(ctx, cid):
        return
    cfg = _config(ctx, cid)
    art = CS.repaired_artifacts(cid, cfg)
    ver, reg = CS.verify(cid, cfg), CS.regression(cid, cfg)
    st.dataframe([{"Program": r.title, "Status": r.status} for r in reg.rows], hide_index=True, width="stretch")
    st.caption(f"This program: **{ver.status}** · verified listing {ver.target_fp} · corpus {reg.passed} of {len(reg.rows)}")
    items = [ui.Item("Is this case's own program now equivalent to the IR?", (YES, NO), mk.yes_no(ver.status == EQ.EQUIVALENT), "Read the verification status."),
             ui.Item("Is the verification current for the listing now on file?", (YES, NO), mk.yes_no(ver.current(art)), "A verification belongs to the listing it checked; it is current while that listing is the one on file."),
             ui.Item("How many regression-corpus programs are equivalent?", mk.numeric_options(reg.passed, 0, 3, len(reg.rows)), str(reg.passed), "Count the EQUIVALENT rows of the table."),
             ui.Item("Does the repaired build pass the whole corpus?", (YES, NO), mk.yes_no(reg.ok), "Every program must be equivalent.")]
    solved = ui.choice_task(ctx.inst, f"verify_{cid}", items)
    if solved:
        _mark(ctx, cid, 11)
    ctx.complete_if(solved, "Verified a repair against the case and the whole corpus.")


def file_the_incident(ctx: mk.Ctx) -> None:
    ctx.header("🗄️", "File the Incident", "A repaired case is not closed until its record is filed with the evidence. File the incident for this case. The operation is complete when all six cases are filed.")
    cid = _panel(ctx)
    if not _need_repair(ctx, cid):
        return
    cfg = _config(ctx, cid)
    reps = _repairs(ctx, cid)
    last = CS.Repair(*reps[-1])
    entry = CS.incident_entry(cid, last, cfg)
    V.rescue_dossier(ctx.inst, {"Expected behavior": ", ".join(CS.expected_observable(cid).output) or ui.NOTHING_PRINTED, "Observed behavior": ", ".join(CS.observed_observable(cid).output) or ui.NOTHING_PRINTED,
                                "Evidence gathered": ", ".join(AU.PROBE_TITLES[p] for p in CS.failing_probes(cid)) or "(no audit found a mismatch)", "First divergence": entry.first_divergence, "Repair hypothesis": entry.boundary,
                                "Repair applied": entry.repair, "Verification": f"listing {entry.verification_fp}", "Regression": entry.regression, "Incident record": entry.status}, name=f"dossier_{cid}")
    if entry.status == CS.RESOLVED:
        mk.file_incident_for_case(ctx, cid, last, cfg)
    else:
        st.info("This repair does not yet qualify as RESOLVED (a verified equivalent build, a passing corpus and a faithful generator are required). Return to stage 14.8.10.")
    filed = [c for c in ALL if _filed(c)]
    st.caption(f"Cases filed: {len(filed)} of {len(ALL)}.")
    ui.forge_status_panel()
    done = len(filed) == len(ALL)
    ctx.complete_if(done, "All six cases are resolved and filed.")
    if done:
        from components.compiler_construction import cc_forge_state as forge
        bc = forge.ensure_project()["backend_contract"]
        if st.button("File the backend readiness review in the Compiler Forge", key=ctx.key("ready")):
            forge.set_backend_capstone_dossier({"cases_resolved": len(filed), "cases": list(ALL), "last_translation": ui.last_translation_freshness(bc)})
            if ui.last_translation_freshness(bc) == "CURRENT":
                forge.set_backend_status("backend_ready")
            ui.state(ctx.inst)["ready_filed"] = True
        if ui.state(ctx.inst).get("ready_filed") or forge.is_backend_ready():
            st.caption("✓ Filed. " + ("Your backend is recorded as ready." if ui.backend_ready(forge.ensure_project()["backend_contract"]) else "Save a verified translation in Mission 14.7 to let the backend be marked ready."))


MODES = {"open_the_incident": open_the_incident, "establish_the_expected_behavior": establish_the_expected_behavior, "follow_the_program_evidence": follow_the_program_evidence,
         "run_the_candidate_build": run_the_candidate_build, "compare_the_intermediate_forms": compare_the_intermediate_forms, "inspect_runtime_and_analysis_state": inspect_runtime_and_analysis_state,
         "read_the_target_program": read_the_target_program, "locate_the_first_divergence": locate_the_first_divergence, "build_a_repair_hypothesis": build_a_repair_hypothesis,
         "apply_the_repair": apply_the_repair, "verify_and_regress": verify_and_regress, "file_the_incident": file_the_incident}
render, is_complete = mk.component(NAMESPACE, MODES)
