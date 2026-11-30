"""Mission 12.8 "The Optimization Review": the capstone. An optimizer reports a transformation; review it independently and decide.

Stage modes (config["mode"]):

    read_case 12.8.1       baseline_behavior 12.8.2    inspect_candidate 12.8.3    predict_effect 12.8.4
    check_preconditions 12.8.5   execute_candidate 12.8.6   locate_difference 12.8.7   explain_transformation 12.8.8
    decide_validity 12.8.9   repair_or_approve 12.8.10   rerun_verify 12.8.11       file_review 12.8.12

The learner opens ONE case file (six deterministic cases: a literal division, a stale propagation, a division by itself, a decided branch, a dead region, a wrong branch target). Three
candidates deserve approval and three do not; which is which is decided by the real optimizer, validator and machine - never by this file. Everything downstream is derived from the learner's own
work: the case they open, the decision they take, the repair they apply to the real program and the machine's re-run of THAT program. `optimization_ready` is recorded only after every stage was
solved, the final program is verified by the real comparison and the review is filed.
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

NAMESPACE = "cc_arc12_m8"
YES, NO = mk.YES, mk.NO
FILE_LABEL = "File the optimization review in the Compiler Forge"
OPEN_LABEL = "Open this case file"
APPROVE_LABEL = "Approve the candidate as submitted"
NO_CASE = "Open a case file in stage 12.8.1 first - every later stage reviews the case you opened."
APPROVE, REJECT = "Approve the candidate", "Reject the candidate"


# ------------------------------------------------------------------------------------------------ the opened case
def _build(ctx: mk.Ctx) -> FL.CaseBuild | None:
    rec = ui.state(ctx.stage_inst(1)).get("case")
    return FL.build_case(rec["case_id"]) if rec else None


def _opened(ctx: mk.Ctx) -> FL.CaseBuild | None:
    b = _build(ctx)
    if b is None:
        st.info(NO_CASE)
    return b


def _need(ctx: mk.Ctx, stages: tuple[int, ...]) -> bool:
    return mk.need(ctx, stages)


def _final(ctx: mk.Ctx, b: FL.CaseBuild):
    """The program the learner stands behind: the candidate they approved, or their own repair (stage 12.8.10). None until that stage is solved."""
    res = FL.case_result(b)
    if res.accepted:
        return b.candidate if ui.state(ctx.stage_inst(10)).get("approval", {}).get("solved") else None
    fix = ui.state(ctx.stage_inst(10)).get("fix", {})
    return fix["versions"][-1] if fix.get("solved") and len(fix.get("versions", [])) > 1 else None


def _fp_options(b: FL.CaseBuild, *extra) -> tuple[str, ...]:
    others = [O.ir_fp(FL.build_case(c).baseline) for c in FL.CASE_IDS if c != b.case.case_id][:2]
    return tuple(dict.fromkeys([O.ir_fp(b.baseline), O.ir_fp(b.candidate), *extra, *others]))


EVIDENCE = ("the candidate IR is invalid", "the observable behavior differs", "a precondition of the claimed rule fails", "every check passes and the cost improved")


def _evidence_of(res) -> str:
    if res.verdict == MD.INVALID_CANDIDATE:
        return EVIDENCE[0]
    if res.verdict == MD.BEHAVIOR_MISMATCH:
        return EVIDENCE[1]
    if res.verdict in (MD.REJECTED_UNSAFE, MD.REJECTED_NOT_APPLICABLE, MD.WRONG_REWRITE):
        return EVIDENCE[2]
    return EVIDENCE[3]


# ------------------------------------------------------------------------------------------------ the stages
def read_case(ctx: mk.Ctx) -> None:
    ctx.header("📂", "Read the Optimization Case", "An optimizer reports that it transformed a program. Six case files are open; choose one to review. You will carry it through the whole review.")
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
    ui.show_source(b.baseline.source, "SOURCE (the program under review)")
    ui.show_program(b.baseline, "BASELINE ForgeIR (before the optimizer)")
    ui.show_program(b.candidate, "CANDIDATE ForgeIR (after the optimizer)")
    st.markdown(f"**Optimizer log:** claims **{mk.rname(b.claimed_rule)}** at instruction {b.claimed_index}" + (f", using the write at instruction {b.claimed_aux}" if b.claimed_aux >= 0 else "") + ".")
    st.caption(f"Execution configuration: step budget {O.DEFAULT_POLICY.max_steps}; every run starts from the machine's initial state.")
    items = [ui.Item("How many instructions does the BASELINE contain?", mk.numeric_options(len(b.baseline), len(b.baseline) - 2, len(b.baseline) + 3), str(len(b.baseline)), "Count the baseline listing."),
             ui.Item("How many instructions does the CANDIDATE contain?", mk.numeric_options(len(b.candidate), len(b.baseline), len(b.candidate) + 3), str(len(b.candidate)), "Count the candidate listing."),
             ui.Item("Which rule does the optimizer claim to have applied?", mk.rule_names(), mk.rname(b.claimed_rule), "Read the optimizer log."),
             ui.Item("What step budget is the machine configured with?", mk.numeric_options(O.DEFAULT_POLICY.max_steps, 100, 10), str(O.DEFAULT_POLICY.max_steps), "Read the execution configuration.")]
    solved = ui.choice_task(ctx.inst, "readcase", items)
    ctx.complete_if(solved, "Read the case file.")


def baseline_behavior(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Establish Baseline Behavior", "Before judging any change, know what the ORIGINAL program does. Predict it from the source, then lock and let the machine answer.")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1,)):
        return
    ui.show_source(b.baseline.source)
    run = O.run_of(b.baseline)
    items = [ui.PItem("The baseline will print", mk.output_choices(run.output, "0", "9", "1, 9", "6, 1"), mk.out_text(run.output)),
             ui.PItem("The baseline will end", mk.status_options(), mk.status_word(run.final.status)),
             ui.PItem("The baseline will take this many steps", mk.numeric_options(run.final.step_count, 5, 10, 15, 20), str(run.final.step_count)),
             ui.PItem("The baseline defines this many temporaries", mk.numeric_options(O.K.cost_of(b.baseline, run).temps, 3, 6, 9), str(O.K.cost_of(b.baseline, run).temps))]
    solved = ui.prediction_task(ctx.inst, "base", items, reveal=lambda: st.markdown(f"**The baseline's real run:** {mk.status_word(run.final.status)}, {run.final.step_count} steps, output {list(run.output)}."))
    ctx.complete_if(solved, "Established the baseline's behavior before judging the candidate.")


def inspect_candidate(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "Inspect the Candidate", "What exactly differs between the baseline and the candidate?")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 2)):
        return
    d = V.ir_diff_view(ctx.inst, b.baseline, b.candidate, name="d")
    c = d["counts"]
    changed = [r for r in d["rows"] if r[0] in ("changed", "added")]
    items = [ui.Item("How many instructions were REMOVED?", mk.numeric_options(c["removed"], 0, 1, 2, 4), str(c["removed"]), "Count the REMOVED rows."),
             ui.Item("How many instructions were ADDED or CHANGED?", mk.numeric_options(c["added"] + c["changed"], 0, 1, 2, 3), str(c["added"] + c["changed"]), "Count the ADDED and CHANGED rows."),
             ui.Item("How many instructions are UNCHANGED?", mk.numeric_options(c["unchanged"], 3, 6, 10, 16), str(c["unchanged"]), "Count the UNCHANGED rows."),
             ui.Item("Which instruction of the candidate is new or changed?", mk.instr_choices(b.candidate), changed[0][2] if changed else mk.instr_choices(b.candidate)[0], "Read the After column of the first ADDED or CHANGED row.")]
    solved = ui.choice_task(ctx.inst, "insp", items)
    ctx.complete_if(solved, "Read exactly what the candidate changed.")


def predict_effect(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict the Effect", "Now predict what the candidate will do. Lock the prediction, then compare with the real execution.")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 2, 3)):
        return
    res = FL.case_result(b)
    run = O.run_of(b.candidate)
    items = [ui.PItem("The candidate will print", mk.output_choices(run.output, mk.out_text(O.run_of(b.baseline).output), "0", "9"), mk.out_text(run.output)),
             ui.PItem("The candidate will end", mk.status_options(), mk.status_word(run.final.status)),
             ui.PItem("The candidate will contain this many instructions", mk.numeric_options(len(b.candidate), len(b.baseline), len(b.candidate) + 3), str(len(b.candidate))),
             ui.PItem("The candidate will take this many steps", mk.numeric_options(run.final.step_count, 5, 10, 15, 20), str(run.final.step_count)),
             ui.PItem("Its observable behavior on this run will be", (MD.EQUIVALENT, MD.DIFFERENT), res.behavior_status)]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.cost_panel(ctx.inst, res.baseline_cost, res.candidate_cost, name="c"))
    ctx.complete_if(solved, "Predicted the candidate's effect and compared it with the real run.")


def check_preconditions(ctx: mk.Ctx) -> None:
    ctx.header("🧾", "Check Preconditions", "The optimizer claims a rule at a location. Check the claim against the rule's preconditions yourself, on the program the rule was applied to.")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 2, 3)):
        return
    claim = FL.case_claim(b)
    ui.show_program(b.pre_state, "The program the claimed rewrite was applied to", {b.claimed_index: "the claimed location"})
    V.preconditions_inspector(ctx.inst, claim, reveal=False, name="pre")
    items = [ui.Item(f"Does this hold? {p.text}", (YES, NO), YES if p.holds else NO, "Check the instructions the rule looks at.") for p in claim.preconditions if p.holds is not None]
    items.append(ui.Item("So the claim is", mk.classes(), claim.classification, "If any safety precondition fails the claim is UNSAFE; if the rule's pattern and every precondition hold, SAFE."))
    solved = ui.choice_task(ctx.inst, "pre", items)
    if solved:
        V.preconditions_inspector(ctx.inst, claim, reveal=True, name="pre2")
    ctx.complete_if(solved, "Checked the optimizer's claim against the rule's preconditions.")


def execute_candidate(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Execute the Candidate", "Run the candidate on the machine yourself.")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 2, 3, 4)):
        return
    ok, sess = ui.machine_goal_task(ctx.inst, "m", b.candidate, lambda s: s.state.status in ("HALTED", "FAULTED", "STEP_LIMIT_REACHED"), goal_text="run the candidate until the machine stops", show=lambda s: mk.show_machine(s))
    if not ok:
        return
    run = O.run_of(b.candidate)
    items = [ui.Item("How does the candidate's run end?", mk.status_options(), mk.status_word(run.final.status), "Read the final status."),
             ui.Item("What does the candidate print?", mk.output_choices(run.output, mk.out_text(O.run_of(b.baseline).output), "0", "9"), mk.out_text(run.output), "Read the output."),
             ui.Item("How many steps does it take?", mk.numeric_options(run.final.step_count, 5, 10, 15, 20), str(run.final.step_count), "Read the step count.")]
    solved = ui.choice_task(ctx.inst, "cand", items)
    ctx.complete_if(solved, "Executed the candidate.")


def locate_difference(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Locate Any Difference", "Compare the two executions. Is there a behavioral difference in this run - and if so, where does it first show?")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 2, 3, 6)):
        return
    rb, rc = O.run_of(b.baseline), O.run_of(b.candidate)
    eq = EQ.compare(b.baseline, rb, b.candidate, rc)
    V.trace_delta_view(ctx.inst, rb, rc, name="delta")
    steps = tuple(f"step {k}" for k in range(max(len(rb.events), len(rc.events)) + 1))
    items = [ui.Item("Is there an OBSERVABLE difference between the two runs?", (YES, NO), YES if eq.status == MD.DIFFERENT else NO, "Compare status, output, final symbols and fault."),
             ui.Item("What is the first observable difference?", ("output", "status", "symbols", "fault", "none: the observable behavior is identical on this run"), eq.first_difference_field or "none: the observable behavior is identical on this run", "Compare status, then fault, then output, then final values."),
             ui.Item("At which step do the TRACES first differ?", steps, f"step {eq.first_divergent_step}", "Walk both traces from step 0."),
             ui.Item("Does 'no observable difference in this run' prove the candidate safe?", (NO, YES), NO, "One run is evidence for one execution; the rule's preconditions are what make a rewrite safe in general.")]
    solved = ui.choice_task(ctx.inst, "loc", items)
    ctx.complete_if(solved, "Located the difference - or the absence of one - from the two executions.")


def explain_transformation(ctx: mk.Ctx) -> None:
    ctx.header("📝", "Explain the Transformation", "Say what the rewrite did and what it relied on. This is the explanation the review will defend.")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 2, 3, 5)):
        return
    claim = FL.case_claim(b)
    d = EQ.diff_counts(EQ.ir_diff(b.baseline.instructions, b.candidate.instructions))
    removed_kinds = {r.old_text.split(" ")[0] for r in EQ.ir_diff(b.baseline.instructions, b.candidate.instructions) if r.kind in ("removed", "changed") and r.old_text}
    can_fault = any(MD11_FAULTS(k) for k in removed_kinds)
    rel = (claim.failed()[0].text if claim.failed() else next(t for pid, t in MD.RULE_PRECONDITIONS[b.claimed_rule] if pid not in MD.PATTERN_IDS[b.claimed_rule]))
    pool = tuple(dict.fromkeys([rel] + [t for _, t in MD.RULE_PRECONDITIONS[MD.CONST_FOLD]] + [t for _, t in MD.RULE_PRECONDITIONS[MD.BRANCH_SIMPLIFY]]))[:4]
    effects = tuple(dict.fromkeys([MD.RULE_EFFECT[b.claimed_rule]] + [MD.RULE_EFFECT[r] for r in (MD.CONST_FOLD, MD.UNREACHABLE_BLOCK, MD.UNUSED_LABEL, MD.CONST_PROP)]))[:4]
    items = [ui.Item("Which description matches the effect of the claimed rule?", effects, MD.RULE_EFFECT[b.claimed_rule], "Read the rule's effect."),
             ui.Item("Which condition does this rewrite most depend on?", pool, rel, "The rewrite is safe only if this condition holds (or it was violated, if the claim failed)."),
             ui.Item("Did the rewrite remove or replace an instruction that can fault?", (YES, NO), YES if can_fault else NO, "Look at the kinds of the instructions that disappear: a BIN or a READ can fault; a CONST cannot."),
             ui.Item("How many instructions disappeared in total (removed or changed)?", mk.numeric_options(d["removed"] + d["changed"], 0, 1, 2, 4), str(d["removed"] + d["changed"]), "Count the removed and changed rows of the diff.")]
    solved = ui.choice_task(ctx.inst, "expl", items)
    ctx.complete_if(solved, "Explained what the rewrite did and what it relied on.")


def MD11_FAULTS(kind: str) -> bool:
    from components.compiler_construction import cc_arc11_model as MD11
    return kind in MD11.INSTRUCTION_EFFECTS and MD11.INSTRUCTION_EFFECTS[kind]["faults"] != "none"


def decide_validity(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Decide Candidate Validity", "Decide: approve this candidate or reject it. Back the decision with the strongest evidence you have established.")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 2, 3, 4, 5, 6, 7, 8)):
        return
    res = FL.case_result(b)
    inj = b.injection
    items = [ui.Item("Your decision", (APPROVE, REJECT), APPROVE if res.accepted else REJECT, "Approve only a candidate whose IR is valid, whose behavior is preserved, whose rule's preconditions held and whose declared cost improved."),
             ui.Item("The optimizer's verdict on this candidate is", mk.verdicts(), res.verdict, "Read the real verdict for the candidate against the baseline."),
             ui.Item("The strongest evidence for your decision is", EVIDENCE, _evidence_of(res), "Prefer the evidence that is checked first: validity, then behavior, then preconditions, then cost."),
             ui.Item("If you reject it, the incident category is", MD.INCIDENT_CATEGORIES + ("none: it is approved",), (inj.category if inj is not None and not res.accepted else "none: it is approved") if not res.accepted or inj is None else "none: it is approved",
                     "Choose the category whose meaning matches the failure; approving needs none."),
             ui.Item("Would a candidate be acceptable if it were shorter but its behavior differed?", (NO, YES), NO, "A shorter program that changes behavior is a different program.")]
    solved = ui.choice_task(ctx.inst, "decide", items)
    ctx.complete_if(solved, "Decided the candidate's fate from the evidence.")


def repair_or_approve(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair or Approve", "Approve a sound candidate, or repair an unsound one. A repair is edited into the REAL program one instruction at a time, and the validator, the machine and the comparison judge each edit.")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 9)):
        return
    res = FL.case_result(b)
    if res.accepted:
        s = ui.state(ctx.inst).setdefault("approval", {"solved": False})
        V.pipeline_view(ctx.inst, result=res, name="pipe")
        st.markdown(f"Verdict: **{res.verdict}**. Approving records this candidate as the program you stand behind.")
        if not s["solved"] and st.button(APPROVE_LABEL, key=ctx.key("approve")):
            s["solved"] = True
            st.rerun()
        ctx.complete_if(bool(s["solved"]), "Approved a verified candidate.")
        return
    inj = b.injection
    ui.show_program(b.baseline, "The baseline (never edited)")
    ok, cur = ui.edit_task(ctx.inst, "fix", b.baseline, b.candidate, lambda c, r: FL.repair_complete(inj, c), goal_text="make the candidate valid and behavior-preserving, and equal (up to renaming) to the baseline or to the correct optimization")
    ctx.complete_if(ok, "Repaired the candidate and verified the repair.")
    if ok:
        mk.incident_from_injection(ctx, f"cc12_capstone_repair_{b.case.case_id}", f"Optimization Review repair: {b.case.title}", inj, repaired=cur, assumption="The optimizer's rewrite was fine because its IR validated.",
                                   takeaway="Check the rule's preconditions, compare the candidate with the baseline's observable behavior, and repair or reject what fails.")


def rerun_verify(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Re-run and Verify", "Verify the program you stand behind with the same comparison, from scratch.")
    b = _opened(ctx)
    if b is None or not _need(ctx, (1, 9, 10)):
        return
    final = _final(ctx, b)
    if final is None:
        st.info("Complete stage 12.8.10 first.")
        return
    res = O.evaluate(b.baseline, final, None)
    cand_res = FL.case_result(b)
    old = O.record_of(cand_res)
    fresh = O.freshness(old, b.baseline, final)
    V.behavior_lens(ctx.inst, res.equivalence, name="beh")
    items = [ui.Item("Is the final program valid ForgeIR?", (YES, NO), YES if res.validation_status == MD.VALID else NO, "Run the validator."),
             ui.Item("Is its observable behavior the baseline's?", (YES, NO), YES if res.behavior_status == MD.EQUIVALENT else NO, "Compare status, output, final symbols and fault."),
             ui.Item("The verdict for the final program against the baseline is", mk.verdicts(), res.verdict, "Read the real verdict."),
             ui.Item("The verification recorded for the ORIGINAL candidate, applied to the final program, is", MD.FRESHNESS, fresh, "A verification belongs to the exact programs it verified."),
             ui.Item("The final program has this many instructions", mk.numeric_options(len(final), len(b.baseline), len(b.candidate)), str(len(final)), "Count the listing.")]
    solved = ui.choice_task(ctx.inst, "ver", items)
    ctx.complete_if(solved and res.validation_status == MD.VALID and res.behavior_status == MD.EQUIVALENT, "Verified the final program against the baseline.")


def file_review(ctx: mk.Ctx) -> None:
    ctx.header("📬", "File the Optimization Review", "Collect the evidence of your review into the dossier, then file it. The dossier is built from YOUR investigation.")
    b = _opened(ctx)
    if b is None or not _need(ctx, tuple(range(1, 12))):
        return
    final = _final(ctx, b)
    if final is None:
        st.info("Complete stage 12.8.10 first.")
        return
    res = FL.case_result(b)
    fres = O.evaluate(b.baseline, final, None)
    claim = FL.case_claim(b)
    log = ui.state(ctx.stage_inst(10)).get("fix", {}).get("log", [])
    repair = (log[-1]["edit"] if log else "restored the baseline") if not res.accepted else "none: approved as submitted"
    pre_text = "all preconditions hold" if not claim.failed() else "fails: " + claim.failed()[0].text
    pre_opts = tuple(dict.fromkeys(["all preconditions hold"] + ["fails: " + t for _, t in MD.RULE_PRECONDITIONS[b.claimed_rule]]))
    outs = tuple(dict.fromkeys([mk.out_text(O.run_of(b.baseline).output), mk.out_text(O.run_of(b.candidate).output), "0", "9"]))
    V.review_dossier(ctx.inst, baseline=b.baseline, candidate=final, result=fres, check=claim, decision=APPROVE if res.accepted else REJECT, repair=repair, freshness=O.freshness(O.record_of(fres), b.baseline, final), name="dos")
    items = [ui.Item("Which case did you review?", tuple(c.title for c in FL.CASES), b.case.title, "The case you opened in stage 12.8.1."),
             ui.Item("Rule the optimizer claimed", mk.rule_names(), mk.rname(b.claimed_rule), "From the optimizer's log."),
             ui.Item("Claimed location", mk.index_choices(b.pre_state), str(b.claimed_index), "From the optimizer's log."),
             ui.Item("Result of checking the claim's preconditions", pre_opts, pre_text, "From your precondition check."),
             ui.Item("Baseline fingerprint", _fp_options(b), O.ir_fp(b.baseline), "The fingerprint of the original program."),
             ui.Item("Candidate fingerprint", _fp_options(b), O.ir_fp(b.candidate), "The fingerprint of the submitted candidate."),
             ui.Item("Baseline output", outs, mk.out_text(O.run_of(b.baseline).output), "From the baseline's run."),
             ui.Item("Candidate output", outs, mk.out_text(O.run_of(b.candidate).output), "From the candidate's run."),
             ui.Item("Static cost: baseline then candidate (instructions)", tuple(dict.fromkeys([f"{res.baseline_cost.static} → {res.candidate_cost.static}", f"{res.baseline_cost.static} → {res.baseline_cost.static + 3}", f"{res.candidate_cost.static + 3} → {res.baseline_cost.static}", f"{res.baseline_cost.static + 1} → {res.candidate_cost.static - 1}"])),
                     f"{res.baseline_cost.static} → {res.candidate_cost.static}", "From the cost comparison."),
             ui.Item("Equivalence of the candidate on this run", (MD.EQUIVALENT, MD.DIFFERENT), res.behavior_status, "From the behavior comparison."),
             ui.Item("Decision", (APPROVE, REJECT), APPROVE if res.accepted else REJECT, "From your decision."),
             ui.Item("Repair", tuple(dict.fromkeys([repair, "none: approved as submitted", "restored the baseline", "replaced a constant"])), repair, "From your repair log."),
             ui.Item("What justifies the final program?", ("the comparison of the final program with the baseline's observable behavior, plus the rule's preconditions", "the program looks shorter", "the optimizer's own log", "the number of rewrites"),
                     "the comparison of the final program with the baseline's observable behavior, plus the rule's preconditions", "A review is justified by checked evidence, not appearance or the optimizer's own claim.")]
    solved = ui.choice_task(ctx.inst, "dossier", items)
    if not solved:
        return
    st.markdown("**Dossier ready** - case, rule, location, preconditions, fingerprints, behaviors, costs, equivalence, decision, repair and verification evidence are all consistent with your investigation.")
    verified = fres.validation_status == MD.VALID and fres.behavior_status == MD.EQUIVALENT
    if not ui.is_done(ctx.inst, ctx.namespace):
        if st.button(FILE_LABEL, key=ctx.key("file"), disabled=not verified):
            _file(ctx, b, res, fres, final, repair)
            ui.mark_done(ctx.inst, ctx.namespace)
            st.rerun()
        if not verified:
            st.warning("The final program is not verified against the baseline; the review cannot be filed.")
    else:
        st.success("Optimization review filed: the Compiler Forge optimization contract is OPTIMIZATION READY, and the review is in the canonical Incident Log.")
        ui.done_caption(ctx.inst, ctx.namespace, "Filed the optimization review.")
        ui.forge_status_panel()


def _file(ctx: mk.Ctx, b: FL.CaseBuild, res, fres, final, repair: str) -> None:
    from components.compiler_construction import cc_forge_state as forge
    opt_id = f"cc12_capstone_{b.case.case_id}"
    forge.set_optimization_model(MD.MODEL_VERSION, MD.OPTIMIZER_VERSION)
    forge.add_optimization_principle("VERIFY_AGAINST_THE_BASELINE", "An optimization is accepted only after the candidate is compared with the unchanged baseline's observable behavior and its rule's preconditions are checked.")
    mk.record_verified(opt_id, b.baseline, final, last=True, rule=b.claimed_rule if res.accepted else None)
    if not res.accepted:
        forge.record_rejected_candidate(opt_id, b.claimed_rule, res.verdict)
    claim = FL.case_claim(b)
    forge.record_incident_keyed(
        f"cc12_capstone_{b.case.case_id}", f"Optimization Review: {b.case.title}", initial_assumption="The optimizer's report can be trusted because its checks passed.",
        observed_evidence=(f"Case {b.case.case_id}; the optimizer claimed {b.claimed_rule} at instruction {b.claimed_index}. Baseline {res.baseline_ir}, candidate {res.candidate_ir}; the candidate's verdict was {res.verdict}; "
                           f"baseline output {list(res.equivalence.baseline.output)}, candidate output {list(res.equivalence.candidate.output)}."),
        diagnosis=(f"Decision: {'approved' if res.accepted else 'rejected'}. Preconditions of the claim: {'all hold' if not claim.failed() else claim.failed()[0].text}. Repair: {repair}. The final program's verdict against the baseline: {fres.verdict} "
                   f"(behavior {fres.behavior_status})."),
        learning_takeaway="Review an optimization from its evidence: preconditions, the comparison of observable behavior, and the cost - then approve, repair or reject.",
        details={"category": MD.OPTIMIZATION_CAPSTONE_REVIEW, "case": b.case.case_id, "rule": b.claimed_rule, "location": b.claimed_index, "baseline_fingerprint": res.baseline_ir, "candidate_fingerprint": res.candidate_ir,
                 "final_fingerprint": fres.candidate_ir, "decision": "approved" if res.accepted else "rejected", "verdict": res.verdict, "failure_category": (b.injection.category if b.injection else None),
                 "static_cost": [res.baseline_cost.static, res.candidate_cost.static], "verified": True})
    forge.set_optimization_capstone_dossier({"case_id": b.case.case_id, "rule": b.claimed_rule, "decision": "approved" if res.accepted else "rejected", "verdict": res.verdict, "final_verdict": fres.verdict,
                                             "baseline_fingerprint": res.baseline_ir, "candidate_fingerprint": res.candidate_ir, "final_fingerprint": fres.candidate_ir, "status": "verified"})
    forge.set_optimization_status("optimization_ready")
    forge.set_arc_status("Arc 12 complete")


MODES = {"read_case": read_case, "baseline_behavior": baseline_behavior, "inspect_candidate": inspect_candidate, "predict_effect": predict_effect, "check_preconditions": check_preconditions,
         "execute_candidate": execute_candidate, "locate_difference": locate_difference, "explain_transformation": explain_transformation, "decide_validity": decide_validity,
         "repair_or_approve": repair_or_approve, "rerun_verify": rerun_verify, "file_review": file_review}
render, is_complete = mk.component(NAMESPACE, MODES)
