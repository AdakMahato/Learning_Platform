"""Mission 12.1 "The Redundant Workbench": correct and necessary are different properties.

Stage modes (config["mode"]):

    correct_not_necessary 12.1.1   meet_candidate 12.1.2    count_instructions 12.1.3   watch_run 12.1.4
    find_repeated_work    12.1.5   predict_simplification 12.1.6   apply_first_transformation 12.1.7   compare_ir 12.1.8
    run_both              12.1.9   compare_behavior 12.1.10 compare_cost 12.1.11        what_improved 12.1.12

The learner starts from a program that is CORRECT and still does work it did not need to do, finds the candidate the optimizer reports, predicts, applies ONE real rewrite, runs both
versions and measures the same behavior at a lower abstract cost. Terminology (optimization, transformation, cost model) arrives after the observation.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc11_compare as C11
from components.compiler_construction import cc_arc12_cost as K
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_mission_kit as mk
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc12_visuals as V

NAMESPACE = "cc_arc12_m1"
YES, NO = mk.YES, mk.NO
PID = "redundant_sum"


def _single(p):
    """The one real candidate this mission works on: the first SAFE constant fold of the program."""
    return mk.evaluated(p, MD.CONST_FOLD)


def correct_not_necessary(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Correct Doesn't Mean Necessary", "This program is correct. Before any new vocabulary, look at what the machine does to produce its answer.")
    p = ctx.prog(PID)
    run = O.run_of(p)
    ui.show_source(p.source)
    ui.show_program(p)
    chk = mk.safe_matches(p, MD.CONST_FOLD)[0]
    region = mk.region_texts(p, chk)
    src = C11.compare_with_source(p, run)
    items = [ui.Item("What does the program print?", mk.numeric_options(int(run.output[0]), 1, 3, 6), run.output[0], "Read the output of the machine's run."),
             ui.Item("How many instructions does the machine execute to print it?", mk.numeric_options(run.final.step_count, 3, 4, 5, 9), str(run.final.step_count), "Count the executed steps of the trace; this program has no jumps."),
             ui.Item("Is the program correct (does the machine's output match what the source means)?", (YES, NO), YES if src.match else NO, "Compare the machine's output with the value the source describes."),
             ui.Item("Some instructions only compute a value that was already known before the program started. Which? (select all)", mk.instr_choices(p), region, "Look for temporaries whose value is a literal and an operation that combines only such temporaries.", multi=True),
             ui.Item("Which statement is true?", ("a correct program can still contain work it did not need to do", "a correct program never contains unnecessary work", "unnecessary work always changes the output", "only incorrect programs can be made shorter"),
                     "a correct program can still contain work it did not need to do", "Correct is about the answer. Necessary is about whether each step was needed to reach it.")]
    solved = ui.choice_task(ctx.inst, "cn", items)
    ctx.complete_if(solved, "Separated a correct program from a necessary one.")


def meet_candidate(ctx: mk.Ctx) -> None:
    ctx.header("🔦", "Meet the Optimization Candidate", "The compiler can look for places where work could be avoided. Each place it finds is a CANDIDATE: somewhere a rule's pattern matches the instructions.")
    p = ctx.prog(PID)
    found = O.find(p)
    V.opportunity_lens(ctx.inst, p, found, reveal=True, name="opp")
    c = found[0]
    items = [ui.Item("How many optimization candidates does the optimizer report for this program?", mk.numeric_options(len(found), 0, 2, 4), str(len(found)), "Count the rows of the table."),
             ui.Item("Which rule matches?", mk.rule_names(), mk.rname(c.match.rule_id), "Read the Rule column."),
             ui.Item("At which instruction does the pattern match?", mk.index_choices(p), str(c.match.index), "Read the Instruction column."),
             ui.Item("What is an optimization candidate?", ("a place where a rule's pattern matches the instructions", "an instruction that is wrong", "a program that has been optimized", "the instruction the machine runs last"),
                     "a place where a rule's pattern matches the instructions", "A candidate is only a place where a rule could apply; whether applying it is a good idea is decided later.")]
    solved = ui.choice_task(ctx.inst, "cand", items)
    ctx.complete_if(solved, "Found the optimizer's candidate.")


def count_instructions(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Count the Instructions", "There are two honest ways to count a program's work. One counts the instructions written down; the other counts the steps the machine takes.")
    p = ctx.prog(PID)
    run = O.run_of(p)
    cost = K.cost_of(p, run)
    ui.show_program(p)
    kinds = dict(cost.kinds)
    items = [ui.Item("How many instructions are written in the program (the static count)?", mk.numeric_options(cost.static, 4, 5, 8), str(cost.static), "Count the lines of the listing."),
             ui.Item("How many steps does the machine take when it runs it (the dynamic count)?", mk.numeric_options(cost.dynamic, 4, 5, 8), str(cost.dynamic), "Count the events of the machine's trace."),
             ui.Item("How many distinct temporaries does the program define?", mk.numeric_options(cost.temps, 2, 3, 5), str(cost.temps), "Count the different destination temporaries."),
             ui.Item("How many of the executed steps are CONST instructions?", mk.numeric_options(kinds.get("CONST", 0), 1, 3, 4), str(kinds.get("CONST", 0)), "Count the CONST events in the trace."),
             ui.Item("Must the static count and the dynamic count always be equal?", ("no: a jump can skip instructions or repeat them", "yes: every instruction runs exactly once", "yes: the machine counts the listing", "no: the dynamic count is always smaller"),
                     "no: a jump can skip instructions or repeat them", "They agree here only because this program has no jumps.")]
    solved = ui.choice_task(ctx.inst, "cnt", items)
    ctx.complete_if(solved, "Counted a program two ways.")


def watch_run(ctx: mk.Ctx) -> None:
    ctx.header("🎬", "Watch the Same Program Run", "Step the machine yourself and watch where the answer comes from. Nothing here is new: it is the Arc 11 machine.")
    p = ctx.prog(PID)
    ok, sess = ui.machine_goal_task(ctx.inst, "m", p, lambda s: s.state.status == "HALTED", goal_text="run the program until it halts", show=lambda s: mk.show_machine(s))
    if not ok:
        return
    run = O.run_of(p)
    pr = next(e for e in run.events if e.kind == "PRINT")
    printed = pr.reads[0][0]
    definer = next(e.instruction for e in run.events if e.writes and e.writes[0].target == printed)
    wr = next(e for e in run.events if e.kind == "WRITE")
    binev = next(e for e in run.events if e.kind == "BIN")
    between = pr.step - binev.step - 1
    items = [ui.Item("Which instruction defined the temporary that PRINT printed?", mk.instr_choices(p), definer, "Find the event whose destination is the printed temporary."),
             ui.Item("What value did the WRITE store?", mk.numeric_options(int(mk.vt(wr.writes[0].after)), 2, 3, 6), mk.vt(wr.writes[0].after), "Read the value written in the WRITE event."),
             ui.Item(f"The sum, {mk.vt(binev.writes[0].after)}, is stored and read back before it is printed. How many steps lie between the addition and the PRINT?", mk.numeric_options(between, 1, 3, 4), str(between),
                     "Count the trace steps after the BIN and before the PRINT.")]
    solved = ui.choice_task(ctx.inst, "watch", items)
    ctx.complete_if(solved, "Followed one value through the whole run.")


def find_repeated_work(ctx: mk.Ctx) -> None:
    ctx.header("♻️", "Find the Repeated Work", "Some work happens again and again although its answer never changes. Look at a program that reads the same variable three times.")
    p = ctx.prog("prop_chain")
    run = O.run_of(p)
    ui.show_source(p.source)
    ui.show_program(p)
    reads = [i.text() for i in p.instructions if i.kind == "READ"]
    known = tuple(p.instructions[c.match.index].text() for c in mk.safe_matches(p, MD.CONST_PROP))
    items = [ui.Item("How many times does the machine READ the variable k from storage?", mk.numeric_options(len(reads), 1, 2, 5), str(len(reads)), "Count the READ steps of the trace."),
             ui.Item("Which READs fetch a value the optimizer can prove is the constant that was stored? (select all)", tuple(dict.fromkeys(reads + [i.text() for i in p.instructions if i.kind == "WRITE"])), known,
                     "The optimizer proves it when an earlier WRITE in the same straight-line block stored a constant and nothing wrote to the location since.", multi=True),
             ui.Item("What does k hold at every one of those reads?", mk.numeric_options(4, 3, 5, 8), "4", "Read the CONST that was written."),
             ui.Item("Is the repeated READ wrong?", (NO, YES), NO, "The output is correct; the READs are simply not needed to know the value.")]
    solved = ui.choice_task(ctx.inst, "rep", items)
    ctx.complete_if(solved, "Spotted work that repeats although its answer is known.")


def predict_simplification(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict the Simplification", "Predict what the optimizer's one candidate will do to this program, then lock the prediction and let the real optimizer and machine answer.")
    p = ctx.prog(PID)
    cand, ev = _single(p)
    new_run = O.run_of(cand.program)
    new_instr = cand.transform.after[0]
    items = [ui.PItem("The three instructions will be replaced by", tuple(dict.fromkeys([new_instr, "CONST t2, 6", "CONST t2, 2", "BIN t2, t0, +, t1", "PRINT t2"])), new_instr),
             ui.PItem("The program will have this many instructions", mk.numeric_options(len(cand.program), 3, 4, 6), str(len(cand.program))),
             ui.PItem("The program will print", mk.output_choices(new_run.output, "6", "2, 3"), mk.out_text(new_run.output)),
             ui.PItem("The machine will take this many steps", mk.numeric_options(new_run.final.step_count, 3, 5, 6), str(new_run.final.step_count)),
             ui.PItem("The printed output will be the same as before", (YES, NO), YES if ev.behavior_status == MD.EQUIVALENT else NO)]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.ir_diff_view(ctx.inst, p, cand.program, title="What the real rewrite did", name="d"))
    ctx.complete_if(solved, "Predicted a simplification and checked it against the real optimizer.")


def apply_first_transformation(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Apply the First Transformation", "A TRANSFORMATION rewrites the instructions. Apply the optimizer's real rewrite yourself. The baseline stays exactly as it is.")
    p = ctx.prog(PID)
    ok, sess = ui.workbench_task(ctx.inst, "wb", p, lambda s: s.applied(MD.CONST_FOLD) >= 1 and s.result.accepted, goal_text="apply the safe constant fold so that the optimizer ACCEPTS the result",
                                 rules=(MD.CONST_FOLD,), reveal=True)
    if ok:
        st.markdown(f"**Verdict for your candidate: {sess.result.verdict}** - {sess.result.evidence[0] if sess.result.evidence else ''}")
    ctx.complete_if(ok, "Applied a real, verified transformation.")


def compare_ir(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Compare Before and After IR", "Your candidate and the untouched baseline, side by side. A structural diff says exactly what was removed, added and changed.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (7,)):
        return
    sess = mk.learner_workbench(ctx, 7, "wb", p)
    cand = sess.current
    d = V.ir_diff_view(ctx.inst, p, cand, name="d")
    c = d["counts"]
    items = [ui.Item("How many instructions were removed?", mk.numeric_options(c["removed"], 0, 1, 2, 3), str(c["removed"]), "Count the REMOVED rows."),
             ui.Item("How many instructions were added or changed?", mk.numeric_options(c["added"] + c["changed"], 0, 1, 2, 3), str(c["added"] + c["changed"]), "Count the ADDED and CHANGED rows."),
             ui.Item("How many instructions are unchanged?", mk.numeric_options(c["unchanged"], 1, 2, 3, 5), str(c["unchanged"]), "Count the UNCHANGED rows."),
             ui.Item("Did the PRINT instruction change?", (NO, YES), YES if any(r[0] != "unchanged" and "PRINT" in (r[1] + r[2]) for r in d["rows"]) else NO, "Look at the PRINT row."),
             ui.Item("Is the baseline listing still the original three-instruction sum?", (YES, NO), YES, "The optimizer builds a NEW candidate; it never overwrites the baseline.")]
    solved = ui.choice_task(ctx.inst, "cmp", items)
    ctx.complete_if(solved, "Read a structural before / after diff.")


def run_both(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Run Both Versions", "Run the baseline and your candidate on the same machine and compare what each one does.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (7,)):
        return
    cand = mk.learner_workbench(ctx, 7, "wb", p).current
    ok = ui.run_pair_task(ctx.inst, "pair", p, cand)
    if not ok:
        return
    rb, rc = O.run_of(p), O.run_of(cand)
    items = [ui.Item("Do the two versions print the same output?", (YES, NO), YES if rb.output == rc.output else NO, "Compare the two output lists above."),
             ui.Item("How many steps does the baseline take?", mk.numeric_options(rb.final.step_count, 3, 4, 5), str(rb.final.step_count), "Read the baseline's run."),
             ui.Item("How many steps does your candidate take?", mk.numeric_options(rc.final.step_count, 3, 4, 5), str(rc.final.step_count), "Read the candidate's run."),
             ui.Item("Do the two versions take the same steps?", (NO, YES), YES if C11.trace_signature(rb) == C11.trace_signature(rc) else NO, "The candidate has fewer instructions, so it executes different steps.")]
    solved = ui.choice_task(ctx.inst, "both", items)
    ctx.complete_if(solved, "Ran the baseline and the candidate.")


def compare_behavior(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Compare Their Behavior", "Two programs can have different instructions and different executions and still behave the same. Behavior here means the observable things: status, output and final state.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (7,)):
        return
    cand = mk.learner_workbench(ctx, 7, "wb", p).current
    ev = O.evaluate(p, cand, None)
    f = V.behavior_lens(ctx.inst, ev.equivalence, name="beh")
    items = [ui.Item("Is the observable behavior the same?", (YES, NO), YES if f["behavior_equal"] else NO, "Compare status, output and final symbol values."),
             ui.Item("Are the two programs' INSTRUCTIONS the same?", (NO, YES), YES if f["representation_equal"] else NO, "The candidate has fewer instructions."),
             ui.Item("Are the two EXECUTION TRACES the same?", (NO, YES), YES if f["trace_equal"] else NO, "The candidate executes fewer steps."),
             ui.Item("Does a different trace mean the optimization is wrong?", (NO, YES), NO, "An optimization is allowed to change how the answer is reached, not what the answer is."),
             ui.Item("Which of these are part of the observable behavior? (select all)", ("final status", "the printed output", "the final value of each variable", "the number of steps taken", "the names of the temporaries"),
                     ("final status", "the printed output", "the final value of each variable"), "Steps and temporary names are internal details; status, output and final values are what the program does.", multi=True)]
    solved = ui.choice_task(ctx.inst, "beh", items)
    ctx.complete_if(solved, "Separated observable behavior from internal execution.")


def compare_cost(ctx: mk.Ctx) -> None:
    ctx.header("📏", "Compare Their Cost", "Now measure. The course's COST MODEL is abstract: it counts ForgeIR instructions and ForgeMachine steps. It does not measure real time.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (7,)):
        return
    cand = mk.learner_workbench(ctx, 7, "wb", p).current
    ev = O.evaluate(p, cand, None)
    f = V.cost_panel(ctx.inst, ev.baseline_cost, ev.candidate_cost, name="cost")
    items = [ui.Item("By how many instructions did the static count decrease?", mk.numeric_options(-f["static"][2], 1, 2, 3, 4), str(-f["static"][2]), "Subtract the After value from the Before value."),
             ui.Item("By how many steps did the dynamic count decrease?", mk.numeric_options(-f["dynamic"][2], 1, 2, 3, 4), str(-f["dynamic"][2]), "Subtract the After value from the Before value."),
             ui.Item("Is this an improvement under the course's cost model?", (YES, NO), YES if ev.cost_status == MD.IMPROVED else NO, "Both counts went down."),
             ui.Item("Can you conclude from this how much faster a real computer runs the program?", (NO, YES), NO, "The model counts abstract instructions; it says nothing about real hardware."),
             ui.Item("Which sentence is a correct report of the benefit?", (f"Reduced the ForgeIR static instruction count from {f['static'][0]} to {f['static'][1]}.", "Reduced the instruction count by a third, so it runs a third faster.", "The optimization improved performance.", "The optimizer made the program better."),
                     f"Reduced the ForgeIR static instruction count from {f['static'][0]} to {f['static'][1]}.", "A correct report names the metric and both numbers.")]
    solved = ui.choice_task(ctx.inst, "cost", items)
    ctx.complete_if(solved, "Measured the benefit in the abstract cost model.")


def what_improved(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "What Did We Actually Improve?", "Put the pieces together. Your candidate is only an optimization because of what the machine and the comparison verified.")
    p = ctx.prog(PID)
    if not mk.need(ctx, (7,)):
        return
    sess = mk.learner_workbench(ctx, 7, "wb", p)
    ev = sess.result
    items = [ui.Item("Which three facts did the real checks establish about your candidate? (select all)", ("the rewritten IR is structurally valid", "the observable behavior is the same", "the abstract cost went down",
                                                                                                                   "the program is faster than before", "the trace is identical to the baseline's"),
                     ("the rewritten IR is structurally valid", "the observable behavior is the same", "the abstract cost went down"), "Re-read the verdict panel: validity, behavior and cost were all measured; hardware speed was not, and the trace did change.", multi=True),
             ui.Item("What is the verdict for your candidate?", mk.verdicts(), ev.verdict, "Read the verdict the real comparison gave."),
             ui.Item("If the output had changed but the program were shorter, would it be an optimization?", (NO, YES), NO, "A shorter program that changes behavior is a different program, not an optimized one."),
             ui.Item("Which pair of properties differ between the baseline and your candidate?", ("the instructions and the abstract cost", "the printed output and the final state", "the status and the output", "nothing at all"), "the instructions and the abstract cost",
                     "The behavior is preserved on purpose; the instructions and the cost are what changed.")]
    solved = ui.choice_task(ctx.inst, "wrap", items)
    ctx.complete_if(solved, "Summed up what a verified optimization changes and what it keeps.")
    mk.save_to_forge(ctx, principles=(("BEHAVIOR_AND_COST", "An optimization keeps observable behavior and lowers the declared abstract cost; both are verified, not assumed."),), model=True,
                     rules=(MD.CONST_FOLD,), verified=("cc12_first_fold", mk.ProgramPair(p, sess.current)))


MODES = {"correct_not_necessary": correct_not_necessary, "meet_candidate": meet_candidate, "count_instructions": count_instructions, "watch_run": watch_run, "find_repeated_work": find_repeated_work,
         "predict_simplification": predict_simplification, "apply_first_transformation": apply_first_transformation, "compare_ir": compare_ir, "run_both": run_both,
         "compare_behavior": compare_behavior, "compare_cost": compare_cost, "what_improved": what_improved}
render, is_complete = mk.component(NAMESPACE, MODES)
