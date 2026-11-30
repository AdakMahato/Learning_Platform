"""Mission 12.5 "Collapse the Path": control-flow optimization.

Stage modes (config["mode"]):

    known_branch_answer 12.5.1   constant_condition 12.5.2   predict_chosen_edge 12.5.3   simplify_cjump 12.5.4
    inspect_new_cfg     12.5.5   find_unreachable 12.5.6     remove_unreachable 12.5.7    check_jump_targets 12.5.8
    repair_control_flow 12.5.9   execute_before_after 12.5.10  compare_paths 12.5.11      explain_untaken_disappears 12.5.12

A branch whose condition is known makes one path dead. The learner simplifies the CJUMP, reads the new control-flow graph, finds the statically unreachable block, removes it, checks the jump
targets and repairs a broken edit. The key distinction is the course's: NOT EXECUTED IN THIS RUN is not the same as STATICALLY UNREACHABLE. Everything is read from the Arc 9 CFG and the Arc 11 machine.
"""

from __future__ import annotations

import re

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_paths as PA
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_mission_kit as mk
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc12_visuals as V

NAMESPACE = "cc_arc12_m5"
YES, NO = mk.YES, mk.NO
BR, UN = MD.BRANCH_SIMPLIFY, MD.UNREACHABLE_BLOCK


def _cjump(p):
    return next(n for n, i in enumerate(p.instructions) if i.kind == ir.CJUMP)


def _deps(p, i) -> list[int]:
    """The instructions (in the same straight-line block, nearest definitions) that together decide the value of the condition of the CJUMP at i, in program order."""
    ins = p.instructions
    out: set[int] = set()
    todo = [ins[i].a.name]
    while todo:
        name = todo.pop()
        j = R._def_in_block(ins, i, name)
        if j is None or j in out:
            continue
        out.add(j)
        todo += [u.name for u in ins[j].uses() if isinstance(u, ir.Temp)]
    return sorted(out)


def known_branch_answer(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "A Branch With a Known Answer", "This `if` asks a question whose answer is written in the program. Does the machine really need to ask it?")
    p = ctx.prog("branch_const")
    run = O.run_of(p)
    ui.show_source(p.source)
    ui.show_program(p)
    ev = next(e for e in run.events if e.kind == "CJUMP")
    cond_def = next(e for e in run.events if e.writes and e.writes[0].target == ev.branch.cond)
    reads = any(e.kind == "READ" for e in run.events)
    items = [ui.Item("What value does the condition of the CJUMP have when the machine reaches it?", ("true", "false"), mk.vt(ev.branch.value), "Read the condition temporary in the trace."),
             ui.Item("Which label does the machine jump to?", tuple(sorted({i.a.name for i in p.instructions if i.kind == "LABEL"})), ev.branch.selected, "True goes to the true label, false to the false label."),
             ui.Item("Does the condition depend on a value read from storage?", (NO, YES), YES if reads else NO, "Look for READ steps in the run: here the condition is made of literals only."),
             ui.Item("Could the answer ever be different on another run of the same program?", (NO, YES), NO, "ForgeLang V1 programs read no input: a condition built from literals is the same every time."),
             ui.Item("Which instruction computed the condition?", mk.instr_choices(p), cond_def.instruction, "Find the event whose destination is the CJUMP's condition.")]
    solved = ui.choice_task(ctx.inst, "known", items)
    ctx.complete_if(solved, "Saw a branch whose answer is known before the program runs.")


def constant_condition(ctx: mk.Ctx) -> None:
    ctx.header("🧊", "Constant Condition", "A branch can be simplified only if the optimizer can see that its condition is a constant. What does it see here?")
    p = ctx.prog("branch_const")
    i = _cjump(p)
    deps = _deps(p, i)
    folded = O.optimize(p, order=(MD.CONST_FOLD,)).final
    items = [ui.Item("Which instructions together decide the CJUMP's condition? (select all)", mk.instr_choices(p), tuple(p.instructions[n].text() for n in deps), "Follow the condition temporary back through the operations that define it.", multi=True),
             ui.Item("Right now, can the optimizer simplify the CJUMP?", (NO, YES), YES if R.check_at(p, BR, i).classification == MD.SAFE else NO, "The condition is the result of an operation, not a CONST."),
             ui.Item("Which rule must run first to make the condition a constant?", mk.rule_names(), mk.rname(MD.CONST_FOLD), "Folding turns the comparison of two literals into a single constant."),
             ui.Item("After that rule has run, can the CJUMP be simplified?", (YES, NO), YES if any(c.classification == MD.SAFE for c in R.find(folded, (BR,))) else NO, "The condition is now defined by a CONST."),
             ui.Item("This is an example of", ("one transformation exposing another opportunity", "two unrelated rewrites", "a rewrite that failed", "a runtime fault"), "one transformation exposing another opportunity", "The fold created the known value the branch rule needs.")]
    solved = ui.choice_task(ctx.inst, "cond", items)
    ctx.complete_if(solved, "Saw a fold make a branch simplifiable.")


def predict_chosen_edge(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict the Chosen Edge", "Predict which way the CJUMP goes and what that means for the rest of the program, then lock and let the machine answer.")
    p = ctx.prog("branch_const")
    run = O.run_of(p)
    cfg = PA.cfg_of(p)
    ev = next(e for e in run.events if e.kind == "CJUMP")
    executed = PA.executed_blocks(run, cfg)
    never = [b.id for b in cfg.blocks if b.id not in executed]
    items = [ui.PItem("The CJUMP takes the edge", ("true", "false"), "true" if ev.branch.value else "false"),
             ui.PItem("The pc after the CJUMP will be", mk.index_choices(p, 1), str(ev.pc_after)),
             ui.PItem("This many blocks of the CFG will execute", mk.numeric_options(len(executed), 1, 2, 4), str(len(executed))),
             ui.PItem("This many blocks will never execute in this run", mk.numeric_options(len(never), 0, 1, 2), str(len(never))),
             ui.PItem("The program will print", ("1, 9", "2, 9", "1, 2, 9", "9"), ", ".join(run.output))]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: st.caption("Executed blocks: " + ", ".join(executed) + " · never executed: " + (", ".join(never) or "none")))
    ctx.complete_if(solved, "Predicted the chosen edge and the path.")


def simplify_cjump(ctx: mk.Ctx) -> None:
    ctx.header("✂️", "Simplify the CJUMP", "The condition of this `if` is the literal `true`. Replace the CJUMP with the unconditional JUMP it always amounts to.")
    p = ctx.prog("branch_known")
    ok, sess = ui.workbench_task(ctx.inst, "wb", p, lambda s: s.applied(BR) >= 1 and s.result.accepted and not any(x.forced for x in s.steps), goal_text="simplify the branch so that the optimizer ACCEPTS the result",
                                 rules=(BR,), reveal=True)
    ctx.complete_if(ok, "Replaced a CJUMP with a JUMP.")


def inspect_new_cfg(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Inspect the New CFG", "Compare the control-flow graph before and after your simplification.")
    p = ctx.prog("branch_known")
    if not mk.need(ctx, (4,)):
        return
    cand = mk.learner_workbench(ctx, 4, "wb", p).current
    f = V.cfg_diff_view(ctx.inst, p, cand, name="cfg")
    lost_dst = tuple(sorted({e[1] for e in f["removed_edges"]}))
    items = [ui.Item("How many control-flow edges does the program have after the simplification?", mk.numeric_options(f["edges"][1], f["edges"][0], f["edges"][0] - 2, f["edges"][0] + 1), str(f["edges"][1]), "Read the Edges line."),
             ui.Item("How many edges were removed?", mk.numeric_options(len(f["removed_edges"]), 0, 1, 2, 3), str(len(f["removed_edges"])), "Count the REMOVED EDGE rows."),
             ui.Item("Which block lost the edge that led to it? (select all)", tuple(sorted({e[1] for e in f["removed_edges"]} | {b for b in f["removed_blocks"]} | {"ENTRY"})), lost_dst, "Read the destination of each removed edge.", multi=True),
             ui.Item("Is the program's block count the same?", (YES, NO), YES if f["blocks"][0] == f["blocks"][1] else NO, "The simplification changes a transfer; it does not remove a block."),
             ui.Item("Did the CJUMP change?", (YES, NO), YES if f["changed_transfers"] else NO, "Look for a CHANGED TRANSFER row.")]
    solved = ui.choice_task(ctx.inst, "cfg", items)
    ctx.complete_if(solved, "Read how the simplification changed the control-flow graph.")


def find_unreachable(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Find the Unreachable Block", "A block is unreachable when no path of control-flow edges from the entry leads to it. That is a fact about the graph - not about one run.")
    p = ctx.prog("branch_known")
    if not mk.need(ctx, (4,)):
        return
    cand = mk.learner_workbench(ctx, 4, "wb", p).current
    cfg = PA.cfg_of(cand)
    q = ctx.prog("unreach_region")
    qc = PA.cfg_of(q)
    run_q = O.run_of(q)
    else1 = next(n for n, i in enumerate(q.instructions) if i.kind == "LABEL" and i.a.name == "L_else1")
    b_else1 = qc.block_of[else1]
    executed = PA.executed_blocks(run_q, qc)
    ui.show_program(cand, "Your simplified program")
    items = [ui.Item("Which blocks of your simplified program are statically unreachable? (select all)", tuple(b.id for b in cfg.blocks), tuple(cfg.unreachable), "Follow the edges from the entry block; a block with no path leading to it is unreachable.", multi=True),
             ui.Item("In the program with two if / else statements, the else-block of the SECOND one does not run in this execution. Did it execute?", (NO, YES), YES if b_else1 in executed else NO, "Check the blocks the machine entered."),
             ui.Item("Is that else-block statically unreachable?", (NO, YES), YES if b_else1 not in qc.reachable else NO, "A different value of n would send execution there: an edge leads to it."),
             ui.Item("'Not executed in this run' and 'statically unreachable' mean", ("different things", "the same thing", "that the block must be deleted", "that the block is wrong"), "different things", "Only the absence of any path from the entry makes a block removable.")]
    solved = ui.choice_task(ctx.inst, "unreach", items)
    ctx.complete_if(solved, "Told unreachable from merely untaken.")


def remove_unreachable(ctx: mk.Ctx) -> None:
    ctx.header("🗑️", "Remove the Unreachable Region", "Remove the block that can never run. The menu offers every block as a candidate: only the right one is safe.")
    p = ctx.prog("branch_known")
    if not mk.need(ctx, (4,)):
        return
    start = mk.learner_workbench(ctx, 4, "wb", p).current
    ok, sess = ui.workbench_task(ctx.inst, "wb", start, lambda s: s.applied(UN) >= 1 and s.result.accepted and not any(x.forced for x in s.steps),
                                 goal_text="remove only the statically unreachable block so that the optimizer ACCEPTS the result", rules=(UN,), reveal=False)
    ctx.complete_if(ok, "Removed code that can never run.")


def check_jump_targets(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Check Jump Targets", "A broken optimizer removed the wrong block from the `if (true)` program. Is the result still valid ForgeIR?")
    p = ctx.prog("branch_known")
    inj = next(i for i in FL.enumerate_injections(p, (FL.DELETE_REACHABLE_BLOCK,)))
    rep = O.validate(inj.candidate)
    ui.show_program(inj.candidate, "The broken candidate")
    defined = {i.a.name for i in inj.candidate.instructions if i.kind == "LABEL"}
    missing = sorted({lab.name for i in inj.candidate.instructions for lab in i.labels_referenced() if lab.name not in defined})
    base_labels = tuple(sorted({i.a.name for i in p.instructions if i.kind == "LABEL"}))
    ev = FL.injection_result(inj)
    items = [ui.Item("Is the broken candidate valid ForgeIR?", (NO, YES), YES if rep.valid else NO, "Run the validator: every jump target must name a defined label."),
             ui.Item("Which validator code reports the problem?", ("UNKNOWN_LABEL", "DUPLICATE_LABEL", "USE_BEFORE_DEF", "MALFORMED_BRANCH", "OPERAND_TYPE"), rep.issues[0].code, "The code names the invariant that failed."),
             ui.Item("Which label does a jump still name although no instruction defines it?", base_labels, missing[0], "Compare the labels the jumps name with the labels that are defined."),
             ui.Item("What verdict does the optimizer's comparison give the candidate?", mk.verdicts(), ev.verdict, "Read the real verdict."),
             ui.Item("Was the removed block reachable?", (YES, NO), YES, "A jump led to its label: the block was on a path from the entry.")]
    solved = ui.choice_task(ctx.inst, "tgt", items)
    ctx.complete_if(solved, "Found the jump whose target no longer exists.")


def repair_control_flow(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "Repair the Control Flow", "A broken optimizer deleted a label that a jump still names. Repair the candidate by editing it: the unchanged baseline is the reference, and the validator and the machine judge each edit.")
    p = ctx.prog("branch_known")
    inj = next(i for i in FL.enumerate_injections(p, (FL.REMOVE_REFERENCED_LABEL,)))
    ui.show_program(p, "The baseline (never edited)")
    ok, cur = ui.edit_task(ctx.inst, "fix", p, inj.candidate, lambda c, r: FL.repair_complete(inj, c), goal_text="make the candidate valid, behavior-preserving, and equal to the baseline or the correct optimization (up to renaming)")
    ctx.complete_if(ok, "Repaired a broken control-flow edit and verified it.")


def execute_before_after(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Execute Before and After", "Run the original program and its fully optimized form.")
    p = ctx.prog("branch_known")
    pl = O.optimize(p)
    ok = ui.run_pair_task(ctx.inst, "pair", p, pl.final)
    if not ok:
        return
    rb, rc = O.run_of(p), O.run_of(pl.final)
    V.trace_delta_view(ctx.inst, rb, rc, name="delta")
    items = [ui.Item("Do the two versions print the same output?", (YES, NO), YES if rb.output == rc.output else NO, "Compare the runs."),
             ui.Item("How many steps does the original take?", mk.numeric_options(rb.final.step_count, 5, 7, 9), str(rb.final.step_count), "Read the run."),
             ui.Item("How many steps does the optimized program take?", mk.numeric_options(rc.final.step_count, 2, 3, 5), str(rc.final.step_count), "Read the run."),
             ui.Item("How many instructions does the optimized program have?", mk.numeric_options(len(pl.final), 2, 3, 4, 6), str(len(pl.final)), "Count the listing."),
             ui.Item("Which rules did the pipeline use? (select all)", mk.rule_names(), tuple(mk.rname(r) for r, _ in pl.counts), "Read the pipeline's log of rewrites.", multi=True)]
    solved = ui.choice_task(ctx.inst, "both", items)
    ctx.complete_if(solved, "Ran a collapsed program against its original.")


def compare_paths(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Compare Paths and Behavior", "Paths and behavior are different things: the path is how execution got there; the behavior is what it did.")
    p = ctx.prog("branch_known")
    pl = O.optimize(p)
    rb, rc = O.run_of(p), O.run_of(pl.final)
    cb, cc = PA.cfg_of(p), PA.cfg_of(pl.final)
    bp, cp = PA.block_path(rb, cb), PA.block_path(rc, cc)
    ev = pl.result
    jo = ctx.prog("ir_jump_over")
    jc = O.candidate(jo, UN, next(c.match.index for c in R.find(jo, (UN,)) if c.classification == MD.SAFE))
    jev = O.evaluate_candidate(jc)
    which = "static count only" if (jev.candidate_cost.static < jev.baseline_cost.static and jev.candidate_cost.dynamic == jev.baseline_cost.dynamic) else "both counts"
    st.caption(f"Original path through the blocks: {' → '.join(bp)} · optimized path: {' → '.join(cp)}")
    items = [ui.Item("How many blocks does the original's path pass through?", mk.numeric_options(len(bp), 1, 2, 4), str(len(bp)), "Count the blocks in the original path."),
             ui.Item("How many blocks does the optimized program's path pass through?", mk.numeric_options(len(cp), 1, 2, 4), str(len(cp)), "Count the blocks in the optimized path."),
             ui.Item("Is the observable behavior the same?", (YES, NO), YES if ev.behavior_status == MD.EQUIVALENT else NO, "Compare output and status."),
             ui.Item("Removing the IR example's jumped-over PRINT (code that can never run) changes", ("the static count only", "the dynamic count only", "both counts", "neither count"), "the static count only" if which == "static count only" else "both counts",
                     "Code that never executes costs nothing at run time; it only makes the listing longer."),
             ui.Item("So an unreachable block's removal is a benefit in", ("the static count", "the dynamic count", "both", "neither"), "the static count" if which == "static count only" else "both", "It shortens the text without changing the steps taken.")]
    solved = ui.choice_task(ctx.inst, "paths", items)
    ctx.complete_if(solved, "Compared paths with behavior and static with dynamic cost.")


def explain_untaken_disappears(ctx: mk.Ctx) -> None:
    ctx.header("📜", "Explain Why the Untaken Block Can Disappear", "Two else-blocks do not run in this program. One may be deleted, the other may not. Justify the difference.")
    q = ctx.prog("unreach_region")
    if not mk.need(ctx, (7, 9)):
        return
    labels = {i.a.name: n for n, i in enumerate(q.instructions) if i.kind == "LABEL"}
    first, second = labels["L_else0"], labels["L_else1"]
    # the first else-block becomes statically unreachable once its branch is simplified
    simplified = O.optimize(q, order=(BR,)).final
    f_else = next(n for n, i in enumerate(simplified.instructions) if i.kind == "LABEL" and i.a.name == "L_else0")
    c1 = R.check_at(simplified, UN, f_else)
    c2 = R.check_at(q, UN, second)
    reasons = tuple(t for pid, t in MD.RULE_PRECONDITIONS[UN] if pid != "NOT_ENTRY")
    decoys = ("it was not executed in this run", "it looks unused")
    V.preconditions_inspector(ctx.inst, c1, reveal=False, name="p1")
    items = [ui.Item("After the first `if (true)` is simplified, the first else-block may be removed. Classification?", mk.classes(), c1.classification, "Check the block's preconditions."),
             ui.Item("The second else-block does not run in this execution either. May it be removed?", mk.classes(), c2.classification, "Is there still an edge leading to it?"),
             ui.Item("Which facts justify removing a block? (select all)", reasons + decoys, reasons, "The rule's preconditions: unreachable by the graph, nothing names its labels, nothing outside uses its temporaries.", multi=True),
             ui.Item("What does the second else-block have that the first no longer has?", ("a control-flow edge leading to it", "a longer body", "a PRINT", "a label"), "a control-flow edge leading to it", "A path from the entry still reaches it."),
             ui.Item("Would deleting the second else-block be safe if the program were run on another value of n?", (NO, YES), NO, "Another value would send execution into it.")]
    solved = ui.choice_task(ctx.inst, "why", items)
    ctx.complete_if(solved, "Justified removing an unreachable block - and not an untaken one.")
    mk.save_to_forge(ctx, principles=(("UNEXECUTED_IS_NOT_UNREACHABLE", "A block that did not run in one execution is not statically unreachable; only a missing path from the entry makes it removable."),), rules=(BR, UN))


MODES = {"known_branch_answer": known_branch_answer, "constant_condition": constant_condition, "predict_chosen_edge": predict_chosen_edge, "simplify_cjump": simplify_cjump, "inspect_new_cfg": inspect_new_cfg,
         "find_unreachable": find_unreachable, "remove_unreachable": remove_unreachable, "check_jump_targets": check_jump_targets, "repair_control_flow": repair_control_flow,
         "execute_before_after": execute_before_after, "compare_paths": compare_paths, "explain_untaken_disappears": explain_untaken_disappears}
render, is_complete = mk.component(NAMESPACE, MODES)
