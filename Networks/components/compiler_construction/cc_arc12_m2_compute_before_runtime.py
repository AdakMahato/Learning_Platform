"""Mission 12.2 "Compute It Before Runtime": constant folding.

Stage modes (config["mode"]):

    known_at_compile_time 12.2.1   what_does_bin_need 12.2.2   three_values_or_one 12.2.3   predict_fold 12.2.4
    fold_addition         12.2.5   fold_another_operation 12.2.6   catch_unsafe_fold 12.2.7   fold_only_valid 12.2.8
    watch_trace_shrink    12.2.9   prove_output_survives 12.2.10   transfer_unfamiliar 12.2.11   build_folding_rule 12.2.12

The idea is not "evaluate everything early": it is "THIS part is known at compile time". The learner identifies the constants, the operator semantics, the unsafe fold and finally builds the rule.
Every executable fact (what an operator does, whether a fold is safe, what a rewrite produces) comes from the real machine and the real optimizer.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_mission_kit as mk
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc12_visuals as V

NAMESPACE = "cc_arc12_m2"
YES, NO = mk.YES, mk.NO
FOLD = MD.CONST_FOLD


def _micro(*lines):
    """Run a tiny ForgeIR program on the real machine and return its RunResult."""
    return O.run_of(PR.from_lines(list(lines)))


def known_at_compile_time(ctx: mk.Ctx) -> None:
    ctx.header("🧊", "Known at Compile Time", "Some values are fixed before the program ever runs: a literal is known the moment the compiler reads it. Which temporaries are like that here?")
    p = ctx.prog("fold_chain")
    ui.show_source(p.source)
    ui.show_program(p)
    bins = [n for n, i in enumerate(p.instructions) if i.kind == "BIN"]
    consts = tuple(sorted({i.dest.name for i in p.instructions if i.kind == "CONST"}))
    temps = tuple(sorted({i.dest.name for i in p.instructions if i.dest is not None}))
    first, second = bins
    c2 = R.check_at(p, FOLD, second)
    bad = next(p.instructions[second].a.name if x.pid == "OPERAND_A_CONSTANT" else p.instructions[second].b.name for x in c2.preconditions if x.pid in ("OPERAND_A_CONSTANT", "OPERAND_B_CONSTANT") and not x.holds)
    after_first = O.candidate(p, FOLD, first).program
    items = [ui.Item("Which temporaries hold a value that is known before the program runs? (select all)", temps, consts, "A temporary is known at compile time when a CONST defines it.", multi=True),
             ui.Item(f"Are both operands of the BIN at instruction {first} known at compile time?", (YES, NO), YES if R.check_at(p, FOLD, first).classification == MD.SAFE else NO, "Check how each operand temporary is defined."),
             ui.Item(f"Which operand of the BIN at instruction {second} is NOT yet known at compile time?", tuple(sorted({p.instructions[second].a.name, p.instructions[second].b.name})), bad, "It is defined by an operation, not by a CONST."),
             ui.Item("After the first fold, can the second BIN be folded too?", (YES, NO), YES if any(c.classification == MD.SAFE for c in R.find(after_first, (FOLD,))) else NO, "Folding turns an operation's result into a CONST, which may make the next operation's operands known.")]
    solved = ui.choice_task(ctx.inst, "known", items)
    ctx.complete_if(solved, "Told compile-time constants from values that are not yet known.")


def what_does_bin_need(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "What Does BIN Need?", "Before folding an operation you must know exactly what it does at run time - not what arithmetic says, what ForgeMachine does. Test it.")
    ev = MD11.INSTRUCTION_EFFECTS["BIN"]
    faults = tuple(x.strip() for x in ev["faults"].split(","))
    r_mixed = _micro("CONST t0, 1", "CONST t1, true", "BIN t2, t0, +, t1")
    r_zero = _micro("CONST t0, 5", "CONST t1, 0", "BIN t2, t0, /, t1")
    r_pos = _micro("CONST t0, 7", "CONST t1, 2", "BIN t2, t0, /, t1", "PRINT t2")
    r_neg = _micro("CONST t0, -7", "CONST t1, 2", "BIN t2, t0, /, t1", "PRINT t2")
    st.caption("These four tiny programs were run on the real machine: 1 + true, 5 / 0, 7 / 2 and -7 / 2.")
    items = [ui.Item("What does `1 + true` do on the machine?", faults + ("HALTED",), r_mixed.final.fault.code, "The machine reports what happened: look at the final status and fault of the run."),
             ui.Item("What does `5 / 0` do on the machine?", faults + ("HALTED",), r_zero.final.fault.code, "A zero divisor is a run-time fault."),
             ui.Item("What does `7 / 2` print?", mk.numeric_options(int(r_pos.output[0]), 2, 4, 3), r_pos.output[0], "Integer division drops the fraction."),
             ui.Item("What does `-7 / 2` print?", mk.numeric_options(int(r_neg.output[0]), -4, -3, 3), r_neg.output[0], "Division truncates toward zero, not downward."),
             ui.Item("Which faults can a BIN raise? (select all)", MD11.FAULT_CODES, faults, "The machine's own table of instruction effects lists them.", multi=True),
             ui.Item("Does a BIN write to storage?", (NO, YES), YES if "location written" in ev["storage"] else NO, "A BIN reads two temporaries and defines one new temporary.")]
    solved = ui.choice_task(ctx.inst, "bin", items)
    ctx.complete_if(solved, "Learned what BIN really does before trying to fold it.")


def three_values_or_one(ctx: mk.Ctx) -> None:
    ctx.header("3️⃣", "Three Values or One?", "A fold replaces an operation and the constants feeding it with the single constant it computes. Count what that saves.")
    p = ctx.prog("fold_chain")
    cand, ev = mk.evaluated(p, FOLD)
    ui.show_program(p, "Before")
    ui.show_program(cand.program, "After one fold (built by the real optimizer)")
    items = [ui.Item("How many instructions do the three replaced instructions become?", mk.numeric_options(len(cand.transform.after), 1, 2, 3), str(len(cand.transform.after)), "Read the instruction(s) that stand in for them."),
             ui.Item("How many instructions does the whole program have after the fold?", mk.numeric_options(len(cand.program), 3, 4, 5), str(len(cand.program)), "Count the listing above."),
             ui.Item("How many steps does the machine take after the fold?", mk.numeric_options(ev.candidate_cost.dynamic, 3, 4, 6), str(ev.candidate_cost.dynamic), "Run it: the candidate's dynamic cost."),
             ui.Item("How many temporaries does the program define after the fold?", mk.numeric_options(ev.candidate_cost.temps, 2, 3, 5), str(ev.candidate_cost.temps), "Count the distinct temporaries defined."),
             ui.Item("Does the fold change what the program prints?", (NO, YES), NO if ev.behavior_status == MD.EQUIVALENT else YES, "Compare the two outputs.")]
    solved = ui.choice_task(ctx.inst, "tv", items)
    ctx.complete_if(solved, "Counted what one fold saves.")


def predict_fold(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict the Fold", "Predict this fold exactly: which constant it produces, what replaces the operation, and whether more can follow. Then lock it and let the optimizer answer.")
    p = ctx.prog("fold_chain")
    cand, ev = mk.evaluated(p, FOLD)
    new = cand.transform.after[0]
    value = new.split(", ")[-1]
    second = any(c.classification == MD.SAFE for c in R.find(cand.program, (FOLD,)))
    items = [ui.PItem("The operation will be replaced by", tuple(dict.fromkeys([new, "CONST t3, 7", "CONST t3, 5", "BIN t3, t1, +, t2", "CONST t3, 3"])), new),
             ui.PItem("The constant it computes is", mk.numeric_options(int(value), 5, 7, 9), value),
             ui.PItem("After this fold the program has this many instructions", mk.numeric_options(len(cand.program), 3, 4, 6), str(len(cand.program))),
             ui.PItem("A second fold will then be possible", (YES, NO), YES if second else NO),
             ui.PItem("The program's output will", ("stay the same", "change"), "stay the same" if ev.behavior_status == MD.EQUIVALENT else "change")]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.ir_diff_view(ctx.inst, p, cand.program, title="The real fold", name="d"))
    ctx.complete_if(solved, "Predicted a fold and checked it.")


def fold_addition(ctx: mk.Ctx) -> None:
    ctx.header("➕", "Fold a Constant Addition", "Apply the fold to `print(7 + 5)` yourself.")
    p = ctx.prog("lit_sum")
    ok, sess = ui.workbench_task(ctx.inst, "wb", p, lambda s: s.applied(FOLD) >= 1 and s.result.accepted, goal_text="fold the addition so that the optimizer ACCEPTS the result", rules=(FOLD,), reveal=True,
                                 show=lambda s: V.cost_panel(ctx.inst, s.result.baseline_cost, s.result.candidate_cost, name="c") if s.steps else None)
    ctx.complete_if(ok, "Folded an addition.")


def fold_another_operation(ctx: mk.Ctx) -> None:
    ctx.header("🔣", "Fold Another Supported Operation", "Folding is not only for addition. Comparison, logic, negation and division of literals are folded with the language's own semantics. Fold them all.")
    p = ctx.prog("fold_kinds")
    ok, sess = ui.workbench_task(ctx.inst, "wb", p, lambda s: not any(c.classification == MD.SAFE for c in R.find(s.current, (FOLD,))) and s.applied(FOLD) >= 4 and s.result.accepted,
                                 goal_text="fold every operation so that no safe fold remains and the optimizer ACCEPTS the result", rules=(FOLD,), reveal=True)
    if ok:
        run = O.run_of(sess.current)
        st.caption(f"The folded program prints {list(run.output)}: the same values, computed before the program ran.")
    ctx.complete_if(ok, "Folded comparison, logic, negation and division.")


def catch_unsafe_fold(ctx: mk.Ctx) -> None:
    ctx.header("🚧", "Catch the Unsafe Fold", "One of these operations looks foldable but must not be folded. Say, for each operation, what the optimizer should do.")
    p = ctx.prog("fold_mix")
    bins = [n for n, i in enumerate(p.instructions) if i.kind == "BIN"]
    ui.show_source(p.source)
    ui.show_program(p)
    truth = {(str(n), "cls"): R.check_at(p, FOLD, n).classification for n in bins}
    solved = ui.grid_task(ctx.inst, "grid", [(str(n), f"instruction {n}: {p.instructions[n].text()}") for n in bins], [("cls", "Folding it is", mk.classes())], truth,
                          principle="A fold is SAFE when both operands are constants and the operation is defined on them; if the operation would fault, folding would hide the fault.")
    if not solved:
        return
    bad = next(n for n in bins if R.check_at(p, FOLD, n).classification == MD.UNSAFE)
    chk = R.check_at(p, FOLD, bad)
    V.preconditions_inspector(ctx.inst, chk, name="pre")
    forced = O.candidate(p, FOLD, bad)
    fe = O.evaluate_candidate(forced)
    failing = chk.failed()[0].text
    texts = tuple(t for _, t in MD.RULE_PRECONDITIONS[FOLD])
    items = [ui.Item("Which precondition fails for the unsafe operation?", texts, failing, "Read the preconditions table above."),
             ui.Item("If it were folded anyway, what would happen to the run's observable behavior?", ("the fault disappears and the program ends differently", "nothing changes", "the program faults earlier", "the output gets longer"),
                     "the fault disappears and the program ends differently" if fe.behavior_status == MD.DIFFERENT else "nothing changes", "Compare the baseline's status with the status of the forced candidate."),
             ui.Item("Does the unsafe fold shorten the program?", (YES, NO), YES if fe.candidate_cost.static < fe.baseline_cost.static else NO, "Compare the two instruction counts."),
             ui.Item("Is shorter a good enough reason to apply it?", (NO, YES), NO, "A rewrite must preserve behavior; a fault is part of the behavior.")]
    solved2 = ui.choice_task(ctx.inst, "why", items)
    ctx.complete_if(solved2, "Caught a fold that would have hidden a fault.")


def fold_only_valid(ctx: mk.Ctx) -> None:
    ctx.header("✂️", "Fold Only Valid Expressions", "Fold everything that can be folded and nothing that must not be. The menu no longer tells you which is which: use what you learned.")
    p = ctx.prog("fold_mix")
    target = O.optimize(p, order=(FOLD,)).final

    def goal(s: ui.WBSession) -> bool:
        return ir.equivalent(tuple(s.current.instructions), tuple(target.instructions)) and s.result.accepted and not any(x.forced for x in s.steps)

    ok, sess = ui.workbench_task(ctx.inst, "wb", p, goal, goal_text="fold every safe operation, apply no unsafe fold, and have the optimizer ACCEPT the result", rules=(FOLD,), reveal=False)
    ctx.complete_if(ok, "Folded exactly the valid expressions.")


def watch_trace_shrink(ctx: mk.Ctx) -> None:
    ctx.header("🧵", "Watch the Trace Shrink", "Fold every operation of this program and compare the two executions step by step.")
    p = ctx.prog("fold_chain")
    pl = O.optimize(p, order=(FOLD,))
    rb, rc = O.run_of(p), O.run_of(pl.final)
    f = V.trace_delta_view(ctx.inst, rb, rc, name="delta")
    ev = pl.result
    items = [ui.Item("How many steps does the baseline execute?", mk.numeric_options(f["baseline_steps"], 3, 4, 7), str(f["baseline_steps"]), "Read the baseline count."),
             ui.Item("How many steps does the folded program execute?", mk.numeric_options(f["candidate_steps"], 1, 2, 3, 4), str(f["candidate_steps"]), "Read the candidate count."),
             ui.Item("How many baseline steps have no counterpart in the folded run?", mk.numeric_options(f["counts"]["baseline only"], 1, 3, 4, 5), str(f["counts"]["baseline only"]), "Count the 'only the baseline' rows."),
             ui.Item("Are the executions identical?", (NO, YES), YES if EQ.compare(p, rb, pl.final, rc).trace_equal else NO, "The folded program does not execute the CONST and BIN steps."),
             ui.Item("Does the folded program still print the same value?", (YES, NO), YES if ev.behavior_status == MD.EQUIVALENT else NO, "Compare the outputs.")]
    solved = ui.choice_task(ctx.inst, "shrink", items)
    ctx.complete_if(solved, "Saw the executed trace shrink while the output stayed.")


def prove_output_survives(ctx: mk.Ctx) -> None:
    ctx.header("🧾", "Prove the Output Survives", "A shorter trace is not evidence that the optimization is right. What is?")
    p = ctx.prog("fold_chain")
    pl = O.optimize(p, order=(FOLD,))
    V.behavior_lens(ctx.inst, pl.result.equivalence, name="beh")
    items = [ui.Item("Which facts together establish that the fold preserved observable behavior? (select all)", ("the final status is the same", "the printed output is the same, in order", "the final value of every variable is the same", "the program has fewer instructions", "the trace is shorter"),
                     ("the final status is the same", "the printed output is the same, in order", "the final value of every variable is the same"), "Behavior is status, output and final state; shorter code and shorter traces are things that changed, not evidence.", multi=True),
             ui.Item("Is the verdict for this folded program EQUIVALENT?", (YES, NO), YES if pl.result.behavior_status == MD.EQUIVALENT else NO, "Read the verdict line."),
             ui.Item("Would matching output alone be enough to call a rewrite safe?", (NO, YES), NO, "Output can match by luck on one run while the rule's preconditions do not hold; the final state and the preconditions matter too."),
             ui.Item("Is one successful run a proof that folding is always correct?", (NO, YES), NO, "It is evidence for this program only; the rule's preconditions are what make it safe in general.")]
    solved = ui.choice_task(ctx.inst, "proof", items)
    ctx.complete_if(solved, "Separated evidence from proof.")


def transfer_unfamiliar(ctx: mk.Ctx) -> None:
    ctx.header("🧳", "Transfer to an Unfamiliar Expression", "No menu this time: edit the instructions yourself so the program does less work and still prints the same value. The validator and the machine judge each edit.")
    p = ctx.prog("new_expr")
    ui.show_source(p.source)
    ok, cur = ui.edit_task(ctx.inst, "edit", p, p, lambda c, r: r.accepted, goal_text="edit the program until the optimizer ACCEPTS it: valid IR, the same behavior, fewer instructions")
    ctx.complete_if(ok, "Built a verified folding by hand on an unfamiliar expression.")


STEPS = ("Find a BIN or UN instruction", "Check that every operand is a compile-time constant (defined by a CONST in the same straight-line block)", "Check that the operation is defined on those constants (no zero divisor, types fit)",
         "Compute the result with the language's own operator semantics", "Replace the operation with a CONST that holds the result", "Drop operand CONSTs that nothing else uses", "Validate the new IR",
         "Run both versions and compare observable behavior", "Measure the cost and accept only if it went down")


def build_folding_rule(ctx: mk.Ctx) -> None:
    ctx.header("📜", "Build the Folding Rule", "You have folded, refused to fold and edited by hand. Now write down the rule: put the procedure of the constant-folding rule in order.")
    if not mk.need(ctx, (5, 8)):
        return
    pre_ids = [t for _, t in MD.RULE_PRECONDITIONS[FOLD]]
    items = [(f"s{k}", text) for k, text in sorted(enumerate(STEPS), key=lambda kv: (kv[0] * 5) % 9)]
    solved = ui.arrange_task(ctx.inst, "rule", items, [f"s{k}" for k in range(len(STEPS))], hint="A rule first finds where it could apply, then checks its preconditions, then rewrites, and only then verifies.")
    if not solved:
        return
    c = R.check_at(ctx.prog("lit_sum"), FOLD, 2)
    items2 = [ui.Item("Which of these are the PRECONDITIONS of constant folding? (select all)", tuple(pre_ids) + ("the result is smaller than the operands", "the operation appears in the source twice"), tuple(pre_ids), "The rule's own precondition table lists them.", multi=True),
              ui.Item("On `print(7 + 5)` is the fold SAFE?", mk.classes(), c.classification, "Check every precondition for that instruction."),
              ui.Item("Fold and then verify - or verify and then fold?", ("fold, then verify the result against the baseline", "verify first, then fold without checking", "folding needs no verification", "verify only if the fold was long"),
                      "fold, then verify the result against the baseline", "Every accepted transformation is checked: valid IR, equal observable behavior, lower cost.")]
    solved2 = ui.choice_task(ctx.inst, "contract", items2)
    ctx.complete_if(solved2, "Wrote the constant-folding rule from experience.")
    mk.save_to_forge(ctx, principles=(("FOLD_NEEDS_DEFINED_OPERATION", "Constant folding is safe only when both operands are compile-time constants and the operation is defined on them; a fold must never hide a fault."),),
                     rules=(FOLD,))


MODES = {"known_at_compile_time": known_at_compile_time, "what_does_bin_need": what_does_bin_need, "three_values_or_one": three_values_or_one, "predict_fold": predict_fold, "fold_addition": fold_addition,
         "fold_another_operation": fold_another_operation, "catch_unsafe_fold": catch_unsafe_fold, "fold_only_valid": fold_only_valid, "watch_trace_shrink": watch_trace_shrink,
         "prove_output_survives": prove_output_survives, "transfer_unfamiliar": transfer_unfamiliar, "build_folding_rule": build_folding_rule}
render, is_complete = mk.component(NAMESPACE, MODES)
