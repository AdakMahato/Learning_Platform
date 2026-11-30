"""Mission 12.4 "Simplify Without Lying": algebraic simplification and semantic safety.

Stage modes (config["mode"]):

    mathematics_isnt_everything 12.4.1   meet_identity_rule 12.4.2   predict_x_plus_zero 12.4.3   predict_x_times_one 12.4.4
    looks_right_but_isnt        12.4.5   inspect_semantics 12.4.6    side_effects_matter 12.4.7   faults_matter 12.4.8
    safe_unsafe_na              12.4.9   execute_safe_rewrite 12.4.10   compare_observable 12.4.11   write_rule_contract 12.4.12

Every rule here is justified by the ForgeIR semantics the machine really has, not by school algebra. `x + 0 -> x` needs x to be an integer (a boolean would fault); `x / x -> 1` needs x to be
a non-zero integer (zero faults). The learner meets the identities, finds the one that looks right and is not, and writes a rule contract.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_mission_kit as mk
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc12_visuals as V

NAMESPACE = "cc_arc12_m4"
YES, NO = mk.YES, mk.NO
ADD0, MUL1, DIVS = MD.ALG_ADD_ZERO, MD.ALG_MUL_ONE, MD.ALG_DIV_SELF


def _micro(*lines):
    return PR.from_lines(list(lines))


def mathematics_isnt_everything(ctx: mk.Ctx) -> None:
    ctx.header("➗", "Mathematics Isn't the Whole Language", "In arithmetic, x + 0 equals x. In ForgeIR, `+` is an instruction with run-time rules. Try the 'obvious' rewrite on the one value that breaks it.")
    st.caption(F.IR_NOTE)
    base = _micro("CONST t0, true", "CONST t1, 0", "BIN t2, t0, +, t1", "PRINT t2")
    cand = _micro("CONST t0, true", "PRINT t0")
    rb, rc = O.run_of(base), O.run_of(cand)
    ui.show_program(base, "Original: true + 0")
    ui.show_program(cand, "After deleting the + : print the operand itself")
    ev = O.evaluate(base, cand, None)
    items = [ui.Item("What does the original do on the machine?", mk.status_options(), mk.status_word(rb.final.status), "Run it: read the final status."),
             ui.Item("What does the 'simplified' program do?", mk.status_options(), mk.status_word(rc.final.status), "Run it: read the final status."),
             ui.Item("Which fault does the original raise?", MD11.FAULT_CODES, rb.final.fault.code, "The machine names it."),
             ui.Item("Is the rewrite behavior-preserving here?", (NO, YES), YES if ev.behavior_status == MD.EQUIVALENT else NO, "Compare statuses, outputs and faults."),
             ui.Item("What is the lesson?", ("an identity from mathematics is only valid if the language guarantees its assumptions (here: an integer)", "identities are always safe", "faults never matter", "booleans cannot be added to anything"),
                     "an identity from mathematics is only valid if the language guarantees its assumptions (here: an integer)", "The rewrite changed a run-time fault into a printed value.")]
    solved = ui.choice_task(ctx.inst, "math", items)
    ctx.complete_if(solved, "Saw a mathematical identity fail in the language.")


def meet_identity_rule(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Meet an Identity Rule", "An identity rule has a pattern (which operator, which operand is the identity) and preconditions. Test which expressions the rules actually cover - on the real optimizer.")
    pats = MD.RULE_PATTERN
    st.markdown(f"**Add / subtract zero:** {pats[ADD0]}  \n**Multiply / divide by one:** {pats[MUL1]}")

    def covered(lines, rule, i):
        return YES if R.check_at(_micro(*lines), rule, i).classification != MD.NOT_APPLICABLE else NO

    items = [ui.Item("Is `x - 0` covered by the add-zero rule?", (YES, NO), covered(("CONST t0, 5", "CONST t1, 0", "BIN t2, t0, -, t1", "PRINT t2"), ADD0, 2), "The zero is on the right of a subtraction."),
             ui.Item("Is `0 - x` covered by the add-zero rule?", (YES, NO), covered(("CONST t0, 5", "CONST t1, 0", "BIN t2, t1, -, t0", "PRINT t2"), ADD0, 2), "Subtracting x FROM zero is not x."),
             ui.Item("Is `0 + x` covered by the add-zero rule?", (YES, NO), covered(("CONST t0, 5", "CONST t1, 0", "BIN t2, t1, +, t0", "PRINT t2"), ADD0, 2), "Addition does not care about the order of its operands."),
             ui.Item("Is `x / 1` covered by the multiply-by-one rule?", (YES, NO), covered(("CONST t0, 5", "CONST t1, 1", "BIN t2, t0, /, t1", "PRINT t2"), MUL1, 2), "One is on the right of a division."),
             ui.Item("Is `1 / x` covered by the multiply-by-one rule?", (YES, NO), covered(("CONST t0, 5", "CONST t1, 1", "BIN t2, t1, /, t0", "PRINT t2"), MUL1, 2), "One divided by x is not x."),
             ui.Item("Is `x * 0` covered by the multiply-by-one rule?", (YES, NO), covered(("CONST t0, 5", "CONST t1, 0", "BIN t2, t0, *, t1", "PRINT t2"), MUL1, 2), "Zero is not the identity of a product.")]
    solved = ui.choice_task(ctx.inst, "rule", items)
    ctx.complete_if(solved, "Learned which expressions the identity rules cover.")


def predict_x_plus_zero(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict x + 0", "`n + 0` appears after a branch. Predict what the optimizer says and does - then lock and see.")
    p = ctx.prog("alg_join")
    i = next(c.match.index for c in R.find(p, (ADD0,)))
    chk = R.check_at(p, ADD0, i)
    cand = O.candidate(p, ADD0, i)
    ev = O.evaluate_candidate(cand)
    ui.show_source(p.source)
    ui.show_program(p, "ForgeIR", {i: "n + 0"})
    items = [ui.PItem("For the BIN `n + 0` the optimizer's classification is", mk.classes(), chk.classification),
             ui.PItem("After the rewrite the program has this many instructions", mk.numeric_options(len(cand.program), len(p) - 2, len(p) - 1, len(p)), str(len(cand.program))),
             ui.PItem("Which instructions disappear?", ("the BIN and the CONST 0", "only the BIN", "only the CONST 0", "the PRINT"), "the BIN and the CONST 0" if len(p) - len(cand.program) == 2 else "only the BIN"),
             ui.PItem("The program's output will", ("stay the same", "change"), "stay the same" if ev.behavior_status == MD.EQUIVALENT else "change"),
             ui.PItem("The optimizer's verdict will be", mk.verdicts(), ev.verdict)]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.preconditions_inspector(ctx.inst, chk, name="pre"))
    ctx.complete_if(solved, "Predicted an identity rewrite.")


def predict_x_times_one(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict x * 1", "Same idea, new operators. `1 * n` and `n / 1` both appear after the branch below.")
    p = ctx.prog("alg_mul")
    ui.show_source(p.source)
    cs = R.find(p, (MUL1,))
    ui.show_program(p, "ForgeIR", {c.match.index: "identity" for c in cs})
    first, second = cs[0], cs[1]
    both = O.optimize(p, order=(MUL1,))
    ev = both.result
    items = [ui.PItem("The optimizer's classification of the first identity is", mk.classes(), first.classification),
             ui.PItem("The optimizer's classification of the second identity is", mk.classes(), second.classification),
             ui.PItem("After both rewrites the program has this many instructions", mk.numeric_options(len(both.final), len(p) - 4, len(p) - 2, len(p)), str(len(both.final))),
             ui.PItem("The program's output will", ("stay the same", "change"), "stay the same" if ev.behavior_status == MD.EQUIVALENT else "change"),
             ui.PItem("The optimizer's verdict will be", mk.verdicts(), ev.verdict)]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.ir_diff_view(ctx.inst, p, both.final, title="Both identity rewrites", name="d"))
    ctx.complete_if(solved, "Predicted the multiply-by-one and divide-by-one rewrites.")


def looks_right_but_isnt(ctx: mk.Ctx) -> None:
    ctx.header("🪤", "Find a Rule That Looks Right but Isn't", "Dividing a number by itself gives 1. The optimizer lists two candidates for this program. Which are really safe?")
    p = ctx.prog("alg_trap")
    ui.show_source(p.source)
    checks = O.find(p, (MD.CONST_PROP, DIVS))
    labels = {ui.match_label(p, c, False): c for c in checks}
    ui.show_program(p)
    zero = O.run_of(_micro("CONST t0, 0", "BIN t1, t0, /, t0"))
    safe = tuple(lab for lab, c in labels.items() if c.classification == MD.SAFE)
    items = [ui.Item("Which of the optimizer's candidates are SAFE? (select all)", tuple(labels), safe, "Check each candidate's preconditions; `x / x` needs to know x is not zero.", multi=True),
             ui.Item("What does `0 / 0` do on the machine?", MD11.FAULT_CODES + ("HALTED",), zero.final.fault.code, "Run it."),
             ui.Item("Why is replacing `x / x` by 1 not safe here?", ("x might be zero, and then the division faults while the rewrite would not", "1 is smaller than a division", "the PRINT would run twice", "division is not supported"),
                     "x might be zero, and then the division faults while the rewrite would not", "A rewrite must preserve a fault as well as a value."),
             ui.Item("Can the optimizer prove x is not zero from the instructions just before the division?", (NO, YES), YES if R.check_at(p, DIVS, next(c.match.index for c in checks if c.match.rule_id == DIVS)).holds("OPERAND_NONZERO") else NO,
                     "x was read after a label, so nothing known about it survives.")]
    solved = ui.choice_task(ctx.inst, "trap", items)
    ctx.complete_if(solved, "Found the identity that looks right and is not.")


def inspect_semantics(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Inspect the Semantics", "Make the failure visible. Change a literal of the baseline and run both versions: for which values does `x / x -> 1` break?")
    p = ctx.prog("alg_trap")
    inj = FL.enumerate_injections(p, (FL.DIV_SELF_UNPROVEN,))[0]
    ok, rows = ui.counterexample_task(ctx.inst, "cex", inj, need_agreement=True)
    if not ok:
        return
    diff = tuple(str(r.value) for r in rows if not r.equivalent)
    agree = tuple(str(r.value) for r in rows if r.equivalent)
    zero_row = next((r for r in rows if not r.equivalent), None)
    items = [ui.Item("For which values you tried does the rewrite change the behavior? (select all)", tuple(str(r.value) for r in rows), diff, "Read the Behavior column.", multi=True),
             ui.Item("What does the ORIGINAL do for such a value?", mk.status_options(), mk.status_word(zero_row.baseline.status), "Read the Baseline column."),
             ui.Item("What does the REWRITTEN program do for it?", mk.status_options(), mk.status_word(zero_row.candidate.status), "Read the Candidate column."),
             ui.Item("The rewrite agrees with the original for some values. Does that make it safe?", (NO, YES), NO, "A rule is safe only if it works for every value its preconditions allow.")]
    solved = ui.choice_task(ctx.inst, "sem", items)
    ctx.complete_if(solved, "Used a counterexample to expose a hidden assumption.")


def side_effects_matter(ctx: mk.Ctx) -> None:
    ctx.header("🌐", "Side Effects Matter", "A rewrite may only delete an instruction if deleting it cannot change the program's effect on the world. Which ForgeIR instructions have effects, and which can fault?")
    kinds = tuple(MD11.INSTRUCTION_EFFECTS)
    fx = MD11.INSTRUCTION_EFFECTS
    truth = {}
    for k in kinds:
        truth[(k, "fault")] = YES if fx[k]["faults"] != "none" else NO
        truth[(k, "obs")] = YES if (fx[k]["output"] != "none" or "location written" in fx[k]["storage"]) else NO
    solved = ui.grid_task(ctx.inst, "grid", [(k, k) for k in kinds], [("fault", "Can it fault?", (YES, NO)), ("obs", "Writes storage or prints?", (YES, NO))], truth,
                          principle="Use the machine's own table of instruction effects: faults, storage written and output produced.")
    if not solved:
        return
    items = [ui.Item("An identity rewrite deletes a BIN. Does a BIN print or write storage by itself?", (NO, YES), truth[("BIN", "obs")], "A BIN only defines a temporary."),
             ui.Item("Can deleting a BIN still change the program's behavior?", (YES, NO), truth[("BIN", "fault")], "A BIN can fault, and a fault is part of the behavior."),
             ui.Item("Which deleted instruction could NEVER change the behavior by faulting?", ("CONST", "BIN", "READ", "CJUMP"), "CONST" if truth[("CONST", "fault")] == NO else "BIN", "Only an instruction that cannot fault is free to delete.")]
    solved2 = ui.choice_task(ctx.inst, "why", items)
    ctx.complete_if(solved2, "Told effects and faults apart for every instruction kind.")


def faults_matter(ctx: mk.Ctx) -> None:
    ctx.header("💥", "Faults Matter", "This IR has no source, so the optimizer is not told what type the symbol holds. The rewrite happens to print the same value here. Is it safe?")
    st.caption(F.IR_NOTE)
    p = ctx.prog("ir_unknown_type")
    i = next(n for n, x in enumerate(p.instructions) if x.kind == "BIN")
    chk = R.check_at(p, ADD0, i)
    cand = O.candidate(p, ADD0, i)
    ev = O.evaluate_candidate(cand)
    ui.show_program(p, "ForgeIR", {i: "x + 0"})
    items = [ui.Item("What does the optimizer say about `x + 0` here?", mk.classes(), chk.classification, "Check the preconditions."),
             ui.Item("Which precondition fails?", tuple(t for _, t in MD.RULE_PRECONDITIONS[ADD0]), chk.failed()[0].text, "Read the failing row of the preconditions."),
             ui.Item("If the rewrite is applied anyway, does THIS run's output change?", (NO, YES), YES if ev.behavior_status == MD.DIFFERENT else NO, "Run both versions."),
             ui.Item("Does matching output make the rewrite safe?", (NO, YES), NO, "The rule's preconditions are what make it safe for every possible value; one matching run is only luck."),
             ui.Item("What is the optimizer's verdict for the forced candidate?", mk.verdicts(), ev.verdict, "Read the verdict.")]
    solved = ui.choice_task(ctx.inst, "fault", items)
    if solved:
        V.pipeline_view(ctx.inst, check=chk, result=ev, name="pipe")
    ctx.complete_if(solved, "Saw that equal output does not make an unsafe rewrite safe.")


def safe_unsafe_na(ctx: mk.Ctx) -> None:
    ctx.header("🔖", "SAFE / UNSAFE / NOT APPLICABLE", "Seven expressions, one rule each. Classify each: SAFE (pattern matches and every precondition holds), UNSAFE (it looks applicable but a precondition fails) or NOT APPLICABLE (the pattern is absent).")
    rows = [(str(k), f"{label}  [{MD.RULE_NAMES[rule]}]") for k, (label, _, rule, _) in enumerate(F.ALG_CASES)]
    truth = {(str(k), "c"): R.check_at(F.alg_case_program(k), rule, i).classification for k, (_, _, rule, i) in enumerate(F.ALG_CASES)}
    solved = ui.grid_task(ctx.inst, "grid", rows, [("c", "Classification", mk.classes())], truth,
                          principle="First: does the pattern even match? Then: does every safety precondition hold (known integer, known non-zero, uses local)?")
    ctx.complete_if(solved, "Classified seven algebraic cases.")


def execute_safe_rewrite(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Execute the Safe Rewrite", "Apply the identity rewrites the optimizer can justify in this program.")
    p = ctx.prog("alg_join")
    ok, sess = ui.workbench_task(ctx.inst, "wb", p, lambda s: s.applied(ADD0) >= 1 and s.applied(MUL1) >= 1 and s.result.accepted and not any(x.forced for x in s.steps),
                                 goal_text="apply the add-zero and the multiply-by-one rewrites so that the optimizer ACCEPTS the result", rules=(ADD0, MUL1), reveal=True)
    ctx.complete_if(ok, "Applied safe algebraic rewrites.")


def compare_observable(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Compare Observable Behavior", "Your rewritten program against the baseline: status, output, final state - and the traces.")
    p = ctx.prog("alg_join")
    if not mk.need(ctx, (10,)):
        return
    cand = mk.learner_workbench(ctx, 10, "wb", p).current
    ev = O.evaluate(p, cand, None)
    f = V.behavior_lens(ctx.inst, ev.equivalence, name="beh")
    items = [ui.Item("Is the observable behavior preserved?", (YES, NO), YES if f["behavior_equal"] else NO, "Compare status, output and final values."),
             ui.Item("Are the executed traces the same?", (NO, YES), YES if f["trace_equal"] else NO, "Deleted instructions no longer execute."),
             ui.Item("How many fewer steps does the rewritten program take?", mk.numeric_options(ev.baseline_cost.dynamic - ev.candidate_cost.dynamic, 1, 2, 4), str(ev.baseline_cost.dynamic - ev.candidate_cost.dynamic), "Subtract the two dynamic counts."),
             ui.Item("Which of these changed?", ("the number of instructions", "the printed values", "the final value of n", "the final status"), "the number of instructions", "Only the instruction count (and steps) changed; the observable behavior did not.")]
    solved = ui.choice_task(ctx.inst, "obs", items)
    ctx.complete_if(solved, "Compared the observable behavior of an algebraic rewrite.")


def write_rule_contract(ctx: mk.Ctx) -> None:
    ctx.header("📜", "Write the Rule Contract", "A rule contract says exactly when a rewrite may be applied. Write the contract of the add-zero rule, then use it on new cases.")
    if not mk.need(ctx, (10,)):
        return
    pre = tuple(t for _, t in MD.RULE_PRECONDITIONS[ADD0])
    decoys = ("the result is used at most once", "the operands have different names", "the program contains a PRINT")
    c_unknown = R.check_at(F.alg_case_program(2), MUL1, 3)
    c_nonlocal = R.check_at(F.alg_case_program(5), ADD0, 2)
    c_na = R.check_at(F.alg_case_program(1), ADD0, 2)
    items = [ui.Item("Which are the conditions of the add-zero rule? (select all)", pre + decoys, pre, "The rule's own list: an identity operand, a known integer, local uses.", multi=True),
             ui.Item("`x * 1` where x came from storage after a label: the contract says", mk.classes(), c_unknown.classification, "x's type is not known there."),
             ui.Item("`x + 0` whose result is used after a label: the contract says", mk.classes(), c_nonlocal.classification, "The replacement operand is not guaranteed to be defined where the result is used."),
             ui.Item("`0 - x`: the contract says", mk.classes(), c_na.classification, "Zero is not on the right of the subtraction, so the pattern is absent."),
             ui.Item("A rule that skips its integer check would be wrong because", ("a boolean operand would fault in the original and not in the rewrite", "integers cannot be negative", "zero is not an integer", "the PRINT would be skipped"),
                     "a boolean operand would fault in the original and not in the rewrite", "The rewrite must preserve faults.")]
    solved = ui.choice_task(ctx.inst, "contract", items)
    ctx.complete_if(solved, "Wrote and applied a rule contract.")
    mk.save_to_forge(ctx, principles=(("ALGEBRA_NEEDS_SEMANTICS", "An algebraic identity is applied only when the language's own semantics (types, faults, where results are used) justify it."),), rules=(ADD0, MUL1))


MODES = {"mathematics_isnt_everything": mathematics_isnt_everything, "meet_identity_rule": meet_identity_rule, "predict_x_plus_zero": predict_x_plus_zero, "predict_x_times_one": predict_x_times_one,
         "looks_right_but_isnt": looks_right_but_isnt, "inspect_semantics": inspect_semantics, "side_effects_matter": side_effects_matter, "faults_matter": faults_matter, "safe_unsafe_na": safe_unsafe_na,
         "execute_safe_rewrite": execute_safe_rewrite, "compare_observable": compare_observable, "write_rule_contract": write_rule_contract}
render, is_complete = mk.component(NAMESPACE, MODES)
