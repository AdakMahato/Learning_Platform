"""Mission 12.7 "Build the Optimizer": the whole optimization pipeline.

Stage modes (config["mode"]):

    meet_pipeline 12.7.1     choose_rule 12.7.2        match_pattern 12.7.3       check_preconditions 12.7.4
    transform     12.7.5     validate_new_ir 12.7.6    execute_baseline 12.7.7    execute_candidate 12.7.8
    compare_behavior 12.7.9  compare_cost 12.7.10      accept_or_reject 12.7.11   run_pipeline_new 12.7.12

Optimization is an engineering PROCESS - discover an opportunity, establish its conditions, transform, validate, execute both versions, compare behavior, measure cost, accept or reject, record
provenance - not "find a rewrite and replace the text". The learner performs each stage on one real program and finally runs the bounded pipeline on a new one.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_mission_kit as mk
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc12_visuals as V
from components.compiler_construction import cc_arc11_model as MD11

NAMESPACE = "cc_arc12_m7"
YES, NO = mk.YES, mk.NO
PID = "pipe_demo"
STAGES = ("MATCH", "CHECK", "TRANSFORM", "VALIDATE", "EXECUTE", "COMPARE", "MEASURE", "ACCEPT / REJECT")


def _opps(p):
    return [c for c in R.find(p) if c.classification == MD.SAFE]


def meet_pipeline(ctx: mk.Ctx) -> None:
    ctx.header("🏭", "Meet the Optimization Pipeline", "An optimization is not one step. The pipeline below shows every stage one real candidate goes through, with the real status of each.")
    p = ctx.prog(PID)
    ui.show_source(p.source)
    first = _opps(p)[-1]
    cand = O.candidate(p, first.match.rule_id, first.match.index, first.match.aux)
    ev = O.evaluate_candidate(cand)
    f = V.pipeline_view(ctx.inst, check=cand.check, result=ev, name="pipe")
    items = [ui.Item("How many stages does the pipeline have?", mk.numeric_options(len(f["stages"]), 4, 6, 10), str(len(f["stages"])), "Count the rows of the table."),
             ui.Item("Which stage runs the baseline and the candidate on the machine?", STAGES, "EXECUTE", "The stage that produces both executions."),
             ui.Item("Which stage uses the Arc 9 validator?", STAGES, "VALIDATE", "The stage that checks the new IR is well-formed."),
             ui.Item("Which stage looks at the rule's preconditions?", STAGES, "CHECK", "The stage that classifies the candidate SAFE / UNSAFE / NOT APPLICABLE."),
             ui.Item("What is this candidate's final verdict?", mk.verdicts(), ev.verdict, "Read the last row."),
             ui.Item("Does the pipeline accept a candidate merely because its IR validates?", (NO, YES), NO, "Validation is one stage of eight; behavior and cost are checked after it.")]
    solved = ui.choice_task(ctx.inst, "meet", items)
    ctx.complete_if(solved, "Walked one candidate through the whole pipeline.")


def choose_rule(ctx: mk.Ctx) -> None:
    ctx.header("🧰", "Choose the Rule", "The optimizer has a closed set of rules. Which ones have a safe opportunity in this program right now?")
    p = ctx.prog(PID)
    opps = _opps(p)
    ui.show_program(p)
    V.opportunity_lens(ctx.inst, p, opps, reveal=True, name="opp")
    rules = tuple(dict.fromkeys(c.match.rule_id for c in opps))
    c = opps[-1]
    items = [ui.Item("Which rules have a SAFE opportunity right now? (select all)", mk.rule_names(), tuple(mk.rname(r) for r in rules), "Read the Rule column of the table.", multi=True),
             ui.Item("How many SAFE opportunities are there in total?", mk.numeric_options(len(opps), 1, 2, 5), str(len(opps)), "Count the rows."),
             ui.Item(f"Which rule applies at instruction {c.match.index} (`{p.instructions[c.match.index].text()}`)?", mk.rule_names(), mk.rname(c.match.rule_id), "Read the row for that instruction."),
             ui.Item("Which rule looks for 'a BIN or UN whose operand temporaries are all defined by a CONST'?", mk.rule_names(), mk.rname(MD.CONST_FOLD), "Match the sentence with the rule's pattern.")]
    solved = ui.choice_task(ctx.inst, "choose", items)
    ctx.complete_if(solved, "Chose the rules that apply.")


def match_pattern(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Match the Pattern", "A pattern is what a rule looks for in the instructions. For each instruction, which rule's pattern matches there?")
    p = ctx.prog(PID)
    ui.show_program(p)
    anchors, seen = [], set()
    for c in R.find(p):
        if c.match.rule_id in (MD.UNREACHABLE_BLOCK, MD.UNUSED_LABEL, MD.JUMP_CLEANUP):
            continue
        if c.classification == MD.SAFE and c.match.rule_id not in seen:
            anchors.append((c.match.index, mk.rname(c.match.rule_id)))
            seen.add(c.match.rule_id)
    pr = next(n for n, i in enumerate(p.instructions) if i.kind == "PRINT")
    anchors.append((pr, "no rule matches"))
    opts = mk.rule_names() + ("no rule matches",)
    truth = {(str(n), "r"): ans for n, ans in anchors}
    solved = ui.grid_task(ctx.inst, "grid", [(str(n), f"instruction {n}: {p.instructions[n].text()}") for n, _ in anchors], [("r", "The rule whose pattern matches here", opts)], truth,
                          principle="Compare the instruction with each rule's pattern: a BIN with constant operands, a READ after a write of a constant, a CJUMP with a constant condition...")
    ctx.complete_if(solved, "Matched rules to the instructions they look for.")


def check_preconditions(ctx: mk.Ctx) -> None:
    ctx.header("🧾", "Check Preconditions", "A matching pattern is not permission. Check the preconditions of this candidate.")
    p = ctx.prog(PID)
    opps = _opps(p)
    c = next((x for x in opps if x.match.rule_id != MD.CONST_PROP), opps[0])
    ui.show_program(p, "ForgeIR", {c.match.index: "the candidate"})
    V.preconditions_inspector(ctx.inst, c, reveal=False, name="pre")
    items = [ui.Item(f"Does this hold? {pr.text}", (YES, NO), YES if pr.holds else NO, "Look at the instructions that define the operands.") for pr in c.preconditions]
    items.append(ui.Item("So the candidate is", mk.classes(), c.classification, "All preconditions hold, so it is safe."))
    solved = ui.choice_task(ctx.inst, "pre", items)
    if solved:
        V.preconditions_inspector(ctx.inst, c, reveal=True, name="pre2")
    ctx.complete_if(solved, "Checked every precondition of a candidate.")


def transform(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Transform", "Choose one of the optimizer's opportunities and apply it. The next stages work on YOUR candidate.")
    p = ctx.prog(PID)
    ok, sess = ui.workbench_task(ctx.inst, "wb", p, lambda s: bool(s.steps) and not any(x.forced for x in s.steps) and s.result.behavior_status == MD.EQUIVALENT and s.result.validation_status == MD.VALID,
                                 goal_text="apply at least one safe rewrite, keeping the program valid and its behavior identical", reveal=True)
    ctx.complete_if(ok, "Produced a candidate with a real, safe rewrite.")


def validate_new_ir(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Validate the New IR", "Before running anything, the candidate must be well-formed ForgeIR. Compare your candidate with one a broken optimizer produced.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (5,)):
        return
    mine = mk.learner_workbench(ctx, 5, "wb", p).current
    inj = FL.enumerate_injections(p, (FL.REMOVE_REFERENCED_LABEL,))[0]
    rm, rb = O.validate(mine), O.validate(inj.candidate)
    ui.show_program(inj.candidate, "Candidate B (from a broken optimizer)")
    items = [ui.Item("Is YOUR candidate valid ForgeIR?", (YES, NO), YES if rm.valid else NO, "Run the validator."),
             ui.Item("Is Candidate B valid ForgeIR?", (YES, NO), YES if rb.valid else NO, "A jump names a label no instruction defines."),
             ui.Item("Which validator code reports Candidate B's problem?", ("UNKNOWN_LABEL", "DUPLICATE_LABEL", "USE_BEFORE_DEF", "OPERAND_TYPE", "UNKNOWN_SYMBOL"), rb.issues[0].code, "The code names the invariant that failed."),
             ui.Item("What invariant does that code protect?", tuple(dict.fromkeys(V9_INV[c] for c in ("UNKNOWN_LABEL", "DUPLICATE_LABEL", "USE_BEFORE_DEF", "OPERAND_TYPE"))), V9_INV[rb.issues[0].code], "Read the invariant of the code."),
             ui.Item("Does valid IR guarantee the same behavior?", (NO, YES), NO, "Validity is structure; behavior needs the machine.")]
    solved = ui.choice_task(ctx.inst, "val", items)
    ctx.complete_if(solved, "Validated candidates before running them.")


from components.compiler_construction import cc_arc9_validator as _V9  # noqa: E402

V9_INV = _V9.INVARIANTS


def execute_baseline(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Execute the Baseline", "Run the original program on the machine. This is the behavior every candidate must preserve.")
    p = ctx.prog(PID)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == "HALTED", goal_text="run the baseline until it halts", show=lambda s: mk.show_machine(s))
    if not ok:
        return
    run = O.run_of(p)
    items = [ui.Item("What does the baseline print?", mk.output_choices(run.output, "1", "2", "22, 1"), mk.out_text(run.output), "Read the output of the run."),
             ui.Item("How many steps does it take?", mk.numeric_options(run.final.step_count, 10, 20, 30), str(run.final.step_count), "Read the step count."),
             ui.Item("How does it end?", mk.status_options(), mk.status_word(run.final.status), "Read the final status."),
             ui.Item("Which branch of the `if` did it take?", ("the then-branch", "the else-branch"), "the then-branch" if run.output[0] == "1" else "the else-branch", "The first printed value tells which branch ran.")]
    solved = ui.choice_task(ctx.inst, "base", items)
    ctx.complete_if(solved, "Recorded the baseline's behavior.")


def execute_candidate(ctx: mk.Ctx) -> None:
    ctx.header("⏩", "Execute the Candidate", "Run YOUR candidate on the same machine.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (5,)):
        return
    mine = mk.learner_workbench(ctx, 5, "wb", p).current
    ok, sess = ui.machine_goal_task(ctx.inst, "m", mine, lambda s: s.state.status == "HALTED", goal_text="run your candidate until it halts", show=lambda s: mk.show_machine(s))
    if not ok:
        return
    run, base = O.run_of(mine), O.run_of(p)
    items = [ui.Item("What does your candidate print?", mk.output_choices(run.output, "1", "2", "22, 1"), mk.out_text(run.output), "Read the output of the run."),
             ui.Item("How many steps does it take?", mk.numeric_options(run.final.step_count, base.final.step_count, 10, 30), str(run.final.step_count), "Read the step count."),
             ui.Item("Does it print the same as the baseline?", (YES, NO), YES if run.output == base.output else NO, "Compare the two outputs.")]
    solved = ui.choice_task(ctx.inst, "cand", items)
    ctx.complete_if(solved, "Ran the candidate.")


def compare_behavior(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Compare Behavior", "The comparison that decides whether the candidate may be accepted.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (5,)):
        return
    mine = mk.learner_workbench(ctx, 5, "wb", p).current
    ev = O.evaluate(p, mine, None)
    f = V.behavior_lens(ctx.inst, ev.equivalence, name="beh")
    items = [ui.Item("Is the observable behavior preserved?", (YES, NO), YES if f["behavior_equal"] else NO, "Compare status, output and final symbols."),
             ui.Item("Are the traces identical?", (NO, YES), YES if f["trace_equal"] else NO, "A rewrite changes at least one executed instruction."),
             ui.Item("Are the programs' instructions identical?", (NO, YES), YES if f["representation_equal"] else NO, "Your candidate differs from the baseline."),
             ui.Item("Which of the three levels of equality does an optimization have to keep?", ("observable behavior", "the instructions", "the trace", "the temporary names"), "observable behavior", "The other two are allowed to change.")]
    solved = ui.choice_task(ctx.inst, "beh", items)
    ctx.complete_if(solved, "Compared behavior at the right level.")


def compare_cost(ctx: mk.Ctx) -> None:
    ctx.header("📏", "Compare Cost", "Measure your candidate under the course's abstract cost model, with each objective.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (5,)):
        return
    mine = mk.learner_workbench(ctx, 5, "wb", p).current
    ev = O.evaluate(p, mine, None)
    evd = O.evaluate(p, mine, None, O.DEFAULT_POLICY, "dynamic")
    f = V.cost_panel(ctx.inst, ev.baseline_cost, ev.candidate_cost, name="cost")
    items = [ui.Item("Under the STATIC objective (instruction count), the verdict is", mk.verdicts(), ev.verdict, "Read the verdict for the static objective."),
             ui.Item("Under the DYNAMIC objective (machine steps), the verdict is", mk.verdicts(), evd.verdict, "Read the verdict for the dynamic objective."),
             ui.Item("By how much did the static count change?", mk.numeric_options(f["static"][2], 0, -1, -2, -3), str(f["static"][2]), "Subtract Before from After."),
             ui.Item("Is 'safe' the same as 'worth applying'?", (NO, YES), NO, "A rewrite can be safe and still not lower the declared cost.")]
    solved = ui.choice_task(ctx.inst, "cost", items)
    ctx.complete_if(solved, "Measured a candidate under both objectives.")


def accept_or_reject(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Accept or Reject", "Four candidates for the same program. For each: what does the optimizer decide, and why?")
    p = ctx.prog(PID)
    ca = O.candidate(p, MD.CONST_FOLD, next(c.match.index for c in _opps(p) if c.match.rule_id == MD.CONST_FOLD))
    cb = O.candidate(p, MD.CONST_PROP, next(c.match.index for c in _opps(p) if c.match.rule_id == MD.CONST_PROP))
    inj_w = FL.enumerate_injections(p, (FL.WRONG_FOLD_RESULT,))[0]
    inj_b = FL.enumerate_injections(p, (FL.UNPROVEN_BRANCH,))[0]
    evs = {"A": O.evaluate_candidate(ca), "B": O.evaluate_candidate(cb), "C": FL.injection_result(inj_w), "D": FL.injection_result(inj_b)}
    desc = {"A": f"{mk.rname(ca.rule_id)} at instruction {ca.check.match.index}", "B": f"{mk.rname(cb.rule_id)} at instruction {cb.check.match.index}",
            "C": f"{mk.rname(inj_w.rule_id)} at instruction {inj_w.index} (built by a broken optimizer)", "D": f"{mk.rname(inj_b.rule_id)} at instruction {inj_b.index} (built by a broken optimizer)"}
    truth = {}
    for k, e in evs.items():
        truth[(k, "dec")] = "Accept" if e.accepted else "Reject"
        truth[(k, "why")] = e.verdict
    solved = ui.grid_task(ctx.inst, "grid", [(k, f"Candidate {k}: {desc[k]}") for k in evs],
                          [("dec", "Decision", ("Accept", "Reject")), ("why", "The optimizer's verdict", mk.verdicts())], truth,
                          principle="Accept only a candidate whose IR is valid, whose observable behavior is preserved, whose rule's preconditions held and whose declared cost went down.")
    ctx.complete_if(solved, "Decided on four candidates from the evidence.")


def run_pipeline_new(ctx: mk.Ctx) -> None:
    ctx.header("🚀", "Run the Pipeline on a New Program", "Now run the whole bounded pipeline on a program you have not seen. Choose the order of the passes and read what happened; there is no 'best order' - the question is what your order did.")
    p = ctx.prog("pipe_area")
    ui.show_source(p.source)
    ok, res = ui.pass_order_task(ctx.inst, "pipe", p, MD.PASS_ORDER, lambda r: bool(r.result and r.result.accepted and r.stable), goal_text="choose the passes so that the pipeline reaches a stable program that the optimizer ACCEPTS",
                                 show=lambda r: V.pipeline_view(ctx.inst, pipeline=r, name="pv"))
    if not ok or res is None:
        return
    items = [ui.Item("How many rewrites did the pipeline apply?", mk.numeric_options(len(res.steps), 3, 6, 9, 12), str(len(res.steps)), "Count the rows of the provenance table."),
             ui.Item("How many rounds did it take?", mk.numeric_options(res.rounds, 1, 2, 3, 6), str(res.rounds), "Read the summary line."),
             ui.Item("How many instructions does the optimized program have?", mk.numeric_options(len(res.final), 4, 8, 12, 20), str(len(res.final)), "Count the final listing."),
             ui.Item("Is the result stable (another round would change nothing)?", (YES, NO), YES if res.stable else NO, "A normal form is one that further passes do not change."),
             ui.Item("Does the optimized program print what the original prints?", (YES, NO), YES if res.result.behavior_status == MD.EQUIVALENT else NO, "Compare the observable behavior.")]
    solved = ui.choice_task(ctx.inst, "read", items)
    ctx.complete_if(solved, "Ran a bounded optimization pipeline and read its provenance.")
    mk.save_to_forge(ctx, principles=(("OPTIMIZATION_IS_A_PROCESS", "Optimization is a process: match, check preconditions, transform, validate, execute both versions, compare behavior, measure cost, accept or reject, record provenance."),),
                     model=True, rules=tuple(dict.fromkeys(r for r, _ in res.counts)))


MODES = {"meet_pipeline": meet_pipeline, "choose_rule": choose_rule, "match_pattern": match_pattern, "check_preconditions": check_preconditions, "transform": transform, "validate_new_ir": validate_new_ir,
         "execute_baseline": execute_baseline, "execute_candidate": execute_candidate, "compare_behavior": compare_behavior, "compare_cost": compare_cost, "accept_or_reject": accept_or_reject,
         "run_pipeline_new": run_pipeline_new}
render, is_complete = mk.component(NAMESPACE, MODES)
