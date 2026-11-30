"""Mission 13.7 "Analysis Becomes Optimization": using analysis facts for compiler decisions, without a parallel optimizer.

Stage modes (config["mode"]):

    optimization_needs_information 13.7.1   arc12_local_limit 13.7.2      use_reaching_globally 13.7.3     use_liveness_globally 13.7.4
    find_redundant_value 13.7.5             check_if_live 13.7.6          inspect_observable_effects 13.7.7  propose_the_rewrite 13.7.8
    execute_baseline 13.7.9                 execute_candidate 13.7.10     compare_behavior 13.7.11         measure_the_benefit 13.7.12

Two decisions are supported, both built by Arc 12's rewriter and judged by Arc 12's evaluation against the unchanged baseline: replacing a read by a constant when every definition that may reach it stores
the same constant (reaching definitions) and removing a store whose value is not live and not observable (liveness). A correct analysis does not imply a correct optimization, and an analysis fact is not a
license: the decision's own preconditions, the freshness of the analysis and the machine's comparison all have to agree.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction import cc_arc12_model as MD12
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_mission_kit as mk
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V

NAMESPACE = "cc_arc13_m7"
YES, NO = mk.YES, mk.NO
LOOP_PID, DEAD_PID, FINAL_PID = "ir_const_in_loop", "a13_dead_store", "a13_final_value"


def _out(run) -> str:
    return ", ".join(run.output) if run.output else ui.NOTHING_PRINTED


def _safe_instr(p, rd, lv):
    return [(c.match.rule_id, c.match.index) for c in D.opportunities(p, rd, lv)]


def optimization_needs_information(ctx: mk.Ctx) -> None:
    ctx.header("🧠", "Optimization Needs Information", "Arc 12 could replace a read by a constant when it could SEE the write that supplies it. Here a constant is stored in one block and read in another. What would a compiler have to know?")
    p = ctx.prog("a13_merge_const")
    d, rd = mk.du(p), mk.rd(p)
    xv = mk.var_of(p, "x")
    use = next(u for u in d.uses if u.var == xv)
    ud = A.use_def_chains(p, rd)
    ui.show_source(p.source)
    ui.show_program(p)
    items = [ui.Item(f"In which block is the read of x ({use.uid}) - and in which block is x written?", ("in different blocks", "in the same block", "x is never written", "x is written by the print"), "in different blocks" if all(x.block != use.block for x in d.defs if x.var == xv) else "in the same block",
                     "Compare the block ids of the READ and of the WRITE of x."),
             ui.Item("To replace the read by the constant 5, what must the compiler know about the read?", ("every definition that may reach it stores the same constant", "the value is printed", "the block has a label", "it is the last instruction"), "every definition that may reach it stores the same constant", "If another write could reach it the value could differ."),
             ui.Item("Which analysis supplies the set of definitions that may reach a read?", ("reaching definitions", "liveness", "the trace", "the cost model"), "reaching definitions", "That is exactly its question."),
             ui.Item("How many definitions of x may reach the read here?", mk.numeric_options(len(ud[use.uid]), 0, 2, 3), str(len(ud[use.uid])), "Count the definitions in the use-def link.")]
    solved = ui.choice_task(ctx.inst, "need", items)
    ctx.complete_if(solved, "Saw what an optimization decision needs to know.")


def arc12_local_limit(ctx: mk.Ctx) -> None:
    ctx.header("🪟", "Revisit Arc 12's Local Limit", "Arc 12's pipeline works inside one straight-line block. Here a constant is written before a loop and read inside it. Predict what each approach can do.")
    st.info(mk.F.IR_NOTE)
    p = ctx.prog(LOOP_PID)
    loc, g = O.optimize(p), D.guided_optimize(p)
    first = g.analysis_steps[0]
    ui.show_program(p)
    items = [ui.PItem("Arc 12's local pipeline leaves this many instructions", mk.numeric_options(len(loc.final), len(p), len(p) - 2, len(p) - 6), str(len(loc.final))),
             ui.PItem("The analysis-guided optimization leaves this many", mk.numeric_options(len(g.final), len(p), len(p) - 2, len(p) - 6), str(len(g.final))),
             ui.PItem("The first analysis-guided decision is at instruction", mk.numeric_options(first.index, 5, 14, 17), str(first.index)),
             ui.PItem("Is the guided result valid and behavior-preserving (Arc 12's verdict)?", (YES, NO), mk.yes_no(g.evaluation.accepted))]
    solved = ui.prediction_task(ctx.inst, "lim", items)
    if not solved:
        return
    st.markdown("**Arc 12 versus Arc 13**")
    st.dataframe([{"": "Arc 12", "Looks at": "ONE straight-line block", "Knowledge": "limited to the window", "Here": f"{len(p)} → {len(loc.final)} instructions"},
                  {"": "Arc 13", "Looks at": "the WHOLE control-flow graph", "Knowledge": "facts flow across blocks and around cycles", "Here": f"{len(p)} → {len(g.final)} instructions"}], hide_index=True, width="stretch")
    items2 = [ui.Item("Why can't the local window replace the read inside the loop?", ("the write is in another block, outside its window", "the read is wrong", "the loop is infinite", "constants cannot be propagated"), "the write is in another block, outside its window", "The window ends at the label that starts the loop."),
              ui.Item("Why was Arc 13 necessary?", ("to know facts that hold across blocks and cycles", "to make code shorter", "to run faster", "to avoid analysis"), "to know facts that hold across blocks and cycles", "Whole-program facts need whole-graph analysis.")]
    solved2 = ui.choice_task(ctx.inst, "lim_q", items2)
    ctx.complete_if(solved2, "Saw where the local window ends and the global analysis begins.")


def _preconditions_items(chk, intro: str) -> list[ui.Item]:
    out = []
    for q in chk.preconditions:
        if q.is_pattern or q.holds is None:
            continue
        out.append(ui.Item(f"{intro} {q.text}", (YES, NO), mk.yes_no(bool(q.holds)), "Check the analysis result and the program at this location."))
    return out


def use_reaching_globally(ctx: mk.Ctx) -> None:
    ctx.header("🌐", "Use Reaching Definitions Globally", "Decide whether the read inside the loop may be replaced by a constant. First build the set of definitions that may reach it, then check the rule's preconditions against it.")
    st.info(mk.F.IR_NOTE)
    p = ctx.prog(LOOP_PID)
    rd = mk.rd(p)
    i = 10
    d = mk.du(p)
    use = next(u for u in d.uses if u.instr == i)
    ud = A.use_def_chains(p, rd)
    ui.show_program(p)
    lab = mk.labels(p, MD.RD)
    ok = ui.fact_table_task(ctx.inst, "reach", [("u", f"Definitions that may reach the read at instruction {i}")], mk.domain(p, MD.RD), {"u": frozenset(ud[use.uid])}, labels=lab,
                            principle="Take the reaching set before the read and keep the definitions of the variable that is read.")
    if not ok:
        return
    chk = D.check(p, D.GLOBAL_CONST, i, rd)
    items = _preconditions_items(chk, "Does this hold at the read?") + [ui.Item("So the decision is", mk.classes_options(), chk.classification, "SAFE only if every precondition holds.")]
    solved = ui.choice_task(ctx.inst, "pre", items)
    if solved:
        V.analysis_bridge(ctx.inst, p, rd, D.judge(p, D.GLOBAL_CONST, i, rd), name="bridge")
    ctx.complete_if(solved, "Used reaching definitions to justify a global decision.")


def use_liveness_globally(ctx: mk.Ctx) -> None:
    ctx.header("🌐", "Use Liveness Globally", "The other decision: can a store be removed? Only if its value is never needed afterwards - and the program's final values count as observable. Check the first write of x.")
    p = ctx.prog(DEAD_PID)
    lv = mk.lv_obs(p)
    d = mk.du(p)
    first = d.defs[0]
    ui.show_source(p.source)
    ui.show_program(p)
    lab = mk.labels(p, MD.LV)
    ok = ui.fact_table_task(ctx.inst, "live", [("a", f"Variables live right after the write at instruction {first.instr} (observable final state assumed)")], mk.domain(p, MD.LV), {"a": lv.after[first.instr]}, labels=lab,
                            principle="A variable is live after the write if some path reads it before writing it again, or if it is observable at the end of the program.")
    if not ok:
        return
    chk = D.check(p, D.DEAD_STORE, first.instr, lv)
    items = _preconditions_items(chk, "Does this hold at the write?") + [ui.Item("So the decision is", mk.classes_options(), chk.classification, "SAFE only if every precondition holds.")]
    solved = ui.choice_task(ctx.inst, "pre", items)
    if solved:
        V.analysis_bridge(ctx.inst, p, lv, D.judge(p, D.DEAD_STORE, first.instr, lv), name="bridge")
    ctx.complete_if(solved, "Used liveness to justify a global decision.")


def find_redundant_value(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "Find a Globally Redundant Value", "Every read could be replaced by a constant and every store could be removed - if the analysis supported it. For each, say what the analysis supports.")
    p = ctx.prog(DEAD_PID)
    rd, lv = mk.rd(p), mk.lv_obs(p)
    opts = ui.decision_options(p)
    rows, truth = [], {}
    for label, (rule, i) in opts.items():
        rows.append((str(i), label))
        truth[(str(i), "c")] = D.check(p, rule, i, rd if rule == D.GLOBAL_CONST else lv).classification
    ui.show_source(p.source)
    ui.show_program(p)
    ok = ui.grid_task(ctx.inst, "dec", rows, [("c", "What the analysis supports", (MD12.SAFE, MD12.UNSAFE))], truth, principle="A read is SAFE to replace when all reaching definitions store the same constant; a store is SAFE to remove when the value is not live after it.")
    if not ok:
        return
    safe = [i for (i, _), v in truth.items() if v == MD12.SAFE]
    items = [ui.Item("How many of the decisions does the analysis support?", mk.numeric_options(len(safe), 0, 1, 4), str(len(safe)), "Count the SAFE rows."),
             ui.Item("Is a read with two different constants reaching it a redundant value?", (NO, YES), NO, "Different constants can reach it: replacing it would fix only one of them."),
             ui.Item("Does 'the analysis supports X' mean X is the ONLY thing the compiler could do?", (NO, YES), NO, "An analysis finds opportunities; it does not enumerate every possible transformation.")]
    solved = ui.choice_task(ctx.inst, "dec_q", items)
    ctx.complete_if(solved, "Found what the analysis supports and what it does not.")


def check_if_live(ctx: mk.Ctx) -> None:
    ctx.header("💡", "Check Whether the Value Is Live", "The store at instruction 1 looks removable. Check its value: is it live after the write? Compare two assumptions about what happens when the program ends.")
    p = ctx.prog(DEAD_PID)
    e, o = mk.lv(p, MD.BOUNDARY_EMPTY), mk.lv_obs(p)
    d = mk.du(p)
    first = d.defs[0]
    ui.show_source(p.source)
    ui.show_program(p)
    LIVE, DEAD = "LIVE", "DEAD"
    items = [ui.Item(f"Is the variable written at instruction {first.instr} live after it?", (LIVE, DEAD), LIVE if first.var in o.after[first.instr] else DEAD, "Every path writes it again before any read."),
             ui.Item("Is the answer the same under the EMPTY boundary and the OBSERVABLE boundary?", (YES, NO), mk.yes_no((first.var in e.after[first.instr]) == (first.var in o.after[first.instr])), "Both boundaries only matter at the program's end; the overwrite happens long before it."),
             ui.Item("Is a dead value always removable?", (NO, YES), NO, "Removal also needs: the analysis is current, the symbol is active, and observable effects are kept (next stage)."),
             ui.Item("Which later writes (one in each arm) make the first one dead? (select all)", tuple(f"{x.instr}: {p.instructions[x.instr].text()}" for x in d.defs[1:]), tuple(f"{x.instr}: {p.instructions[x.instr].text()}" for x in d.defs if d.var(x.var).name == "x" and x.instr != first.instr),
                     "Look for writes of x in the arms of the branch.", multi=True)]
    solved = ui.choice_task(ctx.inst, "live", items)
    ctx.complete_if(solved, "Checked whether a value is live.")


def inspect_observable_effects(ctx: mk.Ctx) -> None:
    ctx.header("👁️", "Inspect Observable Effects", "A value nothing READS can still be OBSERVED: the final values of variables are part of what the program does. Look at a store nothing reads, under both boundary assumptions.")
    p = ctx.prog(FINAL_PID)
    d = mk.du(p)
    y = next(x for x in d.defs if d.var(x.var).name == "y")
    e, o = mk.lv(p, MD.BOUNDARY_EMPTY), mk.lv_obs(p)
    ce, co = D.check(p, D.DEAD_STORE, y.instr, e), D.check(p, D.DEAD_STORE, y.instr, o)
    je = D.judge(p, D.DEAD_STORE, y.instr, e)
    ui.show_source(p.source)
    items = [ui.Item("Does anything READ y?", (NO, YES), mk.yes_no(any(u.var == y.var for u in d.uses)), "Look for a read of y."),
             ui.Item("Using the EMPTY-boundary result, why does the decision check refuse to remove the store?", ("the analysis did not treat the final state as observable", "the value is live", "y is read", "the analysis is stale"), "the analysis did not treat the final state as observable",
                     "That precondition (BOUNDARY_OBSERVABLE) fails: the check refuses facts that ignore observable final values."),
             ui.Item("Using the OBSERVABLE-boundary result, is y live after its write?", (YES, NO), mk.yes_no(y.var in o.after[y.instr]), "Observable final state makes every variable live at the exit."),
             ui.Item("If the store WERE removed anyway (judged by the real machine comparison), the observable behavior would be", (MD12.DIFFERENT, MD12.EQUIVALENT), je.evaluation.behavior_status, "The final value of y changes."),
             ui.Item("So a dead value (by reads) can be removed only if", ("its final value is also not observable", "it is not printed", "it is in the first block", "it is a constant"), "its final value is also not observable", "Preserving behavior includes preserving observable state.")]
    solved = ui.choice_task(ctx.inst, "obs", items)
    if solved:
        V.analysis_bridge(ctx.inst, p, e, je, name="bridge")
    ctx.complete_if(solved, "Separated 'never read' from 'never observed'.")


def propose_the_rewrite(ctx: mk.Ctx) -> None:
    ctx.header("📝", "Propose an Analysis-Guided Rewrite", "Choose the decisions the analysis supports, then see what happens to a decision made from an OLD analysis after the program has changed.")
    p = ctx.prog(DEAD_PID)
    rd, lv = mk.rd(p), mk.lv_obs(p)
    safe = _safe_instr(p, rd, lv)
    opts = ui.decision_options(p)
    by = {v: k for k, v in opts.items()}
    ui.show_program(p)
    items = [ui.Item("Which decisions does the analysis support? (select all)", tuple(opts), tuple(by[t] for t in safe), "Use the classification you found before: SAFE only when every precondition holds.", multi=True)]
    ok = ui.choice_task(ctx.inst, "prop", items)
    if not ok:
        return
    edited = ui.fold_use_edits(p, [(1, mk.var_of(p, "n"))])
    okk, why, codes = D.authorize(edited, rd)
    chk = D.check(edited, D.GLOBAL_CONST, 5, rd)
    st.markdown("**Now the program is edited** (a hypothetical read is inserted near the start) **and the OLD reaching-definitions result is offered for a decision.**")
    ui.show_program(edited, "The edited program")
    items2 = [ui.Item("Is the old analysis result still valid for the edited program?", (NO, YES), mk.yes_no(okk), "It was computed for a different program."),
              ui.Item("Its freshness for the edited program is", MD.FRESHNESS, why, "Edited IR makes it STALE."),
              ui.Item("May the decision at the edited program be justified by the old result?", (NO, YES), mk.yes_no(chk.classification == MD12.SAFE), "A stale result never authorizes a decision."),
              ui.Item("What must happen before an analysis-guided decision on the edited program?", ("recompute the analysis for it", "reuse the old result", "ignore the analysis", "run the optimizer twice"), "recompute the analysis for it", "Facts are about the exact program they were computed for.")]
    solved = ui.choice_task(ctx.inst, "stale", items2)
    ctx.complete_if(solved, "Proposed supported decisions and refused a stale one.")


def _chosen(p):
    """The one decision this mission carries through execution and comparison: the removal of the first (dead) store."""
    lv = mk.lv_obs(p)
    d = mk.du(p)
    return D.judge(p, D.DEAD_STORE, d.defs[0].instr, lv)


def execute_baseline(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Execute the Baseline", "The decision will be judged by running both programs on the Arc 11 machine. Predict what the unchanged baseline does.")
    p = ctx.prog(DEAD_PID)
    run = O.run_of(p)
    ui.show_source(p.source)
    ui.show_program(p)
    items = [ui.PItem("The baseline prints", mk.output_choices_(run.output, "0", "1", "3"), _out(run)), ui.PItem("It ends", tuple(MD11.STATUS_TEXT[x] for x in MD11.STATUSES), MD11.STATUS_TEXT[run.final.status]),
             ui.PItem("It takes this many machine steps", mk.numeric_options(run.final.step_count, 5, 10, 25), str(run.final.step_count))]
    solved = ui.prediction_task(ctx.inst, "base", items)
    ctx.complete_if(solved, "Predicted the baseline's execution.")


def execute_candidate(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Execute the Candidate", "The candidate removes the first store of x. Predict how it differs from the baseline when it runs.")
    p = ctx.prog(DEAD_PID)
    jd = _chosen(p)
    rb, rc = O.run_of(p), O.run_of(jd.candidate)
    ui.show_program(jd.candidate, "The candidate (the dead store removed)")
    items = [ui.PItem("The candidate prints", mk.output_choices_(rb.output, "0", "1", "3"), _out(rc)), ui.PItem("The candidate has this many instructions", mk.numeric_options(len(jd.candidate), len(p), len(p) - 2, 5), str(len(jd.candidate))),
             ui.PItem("It takes this many machine steps", mk.numeric_options(rc.final.step_count, rb.final.step_count, 5, 25), str(rc.final.step_count)),
             ui.PItem("Its printed output compared with the baseline's is", ("the same", "different"), "the same" if rb.output == rc.output else "different")]
    solved = ui.prediction_task(ctx.inst, "cand", items)
    ctx.complete_if(solved, "Predicted the candidate's execution.")


def compare_behavior(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Compare Behavior", "Arc 12's evaluation compares the candidate with the unchanged baseline. Read its verdict for a supported decision - and for an unsupported one.")
    p = ctx.prog(DEAD_PID)
    good = _chosen(p)
    d = mk.du(p)
    live = next(x for x in d.defs[1:] if x.instr != d.defs[0].instr and d.var(x.var).name == "x")
    bad = D.judge(p, D.DEAD_STORE, live.instr, mk.lv_obs(p))
    ev, evb = good.evaluation, bad.evaluation
    ui.show_program(good.candidate, "Candidate A: the supported decision")
    ui.show_program(bad.candidate, f"Candidate B: removing the store at instruction {live.instr} (not supported)")
    items = [ui.Item("Candidate A: is its observable behavior the baseline's?", (YES, NO), mk.yes_no(ev.behavior_status == MD12.EQUIVALENT), "Compare status, output and final values."),
             ui.Item("Candidate A: the real verdict is", MD12.VERDICTS, ev.verdict, "Read Arc 12's verdict."),
             ui.Item("Candidate B: what does the analysis say about its decision?", mk.classes_options(), bad.check.classification, "The value of that store is still needed."),
             ui.Item("Candidate B: its observable behavior compared with the baseline is", (MD12.DIFFERENT, MD12.EQUIVALENT), evb.behavior_status, "The machine comparison shows it."),
             ui.Item("Candidate B: the real verdict is", MD12.VERDICTS, bad.verdict, "A decision the analysis does not support is rejected."),
             ui.Item("Is a candidate good because the analysis facts were correct?", (NO, YES), NO, "Correct analysis + a decision whose preconditions hold + preserved behavior are all needed.")]
    solved = ui.choice_task(ctx.inst, "cmp", items)
    if solved:
        V.analysis_bridge(ctx.inst, p, mk.lv_obs(p), good, name="bridge_a")
    ctx.complete_if(solved, "Compared a supported and an unsupported decision on the machine.")


def measure_the_benefit(ctx: mk.Ctx) -> None:
    ctx.header("📏", "Measure the Benefit", "Make a real analysis-guided decision and verify it. The goal: propose a decision that Arc 12's evaluation ACCEPTS (valid, behavior-preserving, cheaper), then compare the whole guided pipeline with Arc 12's local pipeline.")
    p = ctx.prog(DEAD_PID)
    rd, lv = mk.rd(p), mk.lv_obs(p)
    ui.show_source(p.source)
    ok, jds = ui.decision_task(ctx.inst, "make", p, rd, lv, lambda js: any(j.verdict == MD12.ACCEPTED for j in js), goal_text="propose a decision whose verdict is ACCEPTED", show=lambda jd: V.analysis_bridge(ctx.inst, p, rd if jd.rule == D.GLOBAL_CONST else lv, jd, name="bridge"))
    if not ok:
        return
    acc = next(j for j in jds if j.verdict == MD12.ACCEPTED)
    ev = acc.evaluation
    loc, g = O.optimize(p), D.guided_optimize(p)
    st.dataframe([{"Pipeline": "Arc 12 local pipeline only", "Instructions": f"{len(p)} → {len(loc.final)}", "Steps": f"{O.run_of(p).final.step_count} → {O.run_of(loc.final).final.step_count}"},
                  {"Pipeline": "analysis-guided decisions, then the local pipeline", "Instructions": f"{len(p)} → {len(g.final)}", "Steps": f"{O.run_of(p).final.step_count} → {O.run_of(g.final).final.step_count}"}], hide_index=True, width="stretch")
    items = [ui.Item("By how many instructions did YOUR accepted decision reduce the program?", mk.numeric_options(ev.baseline_cost.static - ev.candidate_cost.static, 0, 1, 2, 5), str(ev.baseline_cost.static - ev.candidate_cost.static), "Subtract the candidate's static count from the baseline's."),
             ui.Item("Which pipeline leaves fewer instructions here?", ("the analysis-guided decisions followed by the local pipeline", "the local pipeline alone", "they are equal", "neither changes the program"), "the analysis-guided decisions followed by the local pipeline" if len(g.final) < len(loc.final) else "they are equal", "Compare the two final instruction counts."),
             ui.Item("What does this cost measure say about the speed of a real processor?", ("nothing: it counts abstract ForgeIR instructions and machine steps", "it predicts it exactly", "it is the CPU frequency", "it is the cache size"), "nothing: it counts abstract ForgeIR instructions and machine steps", "The model is abstract."),
             ui.Item("Which conclusion is justified by the evidence?", ("the decision was valid, preserved behavior and lowered the abstract static cost", "the program is faster on any computer", "every redundancy was found", "the analysis was lucky"), "the decision was valid, preserved behavior and lowered the abstract static cost", "Validity, equivalence and the abstract metrics were measured; nothing else was.")]
    solved = ui.choice_task(ctx.inst, "ben", items)
    ctx.complete_if(solved, "Made and verified a real analysis-guided optimization decision.")
    mk.save_to_forge(ctx, principles=(("ANALYSIS_IS_NOT_A_LICENSE", "An analysis fact supports a compiler decision only when the decision's own preconditions hold, the analysis is current for the exact program, and the Arc 12 comparison preserves observable behavior."),), model=True,
                     verified=("cc13_lv_dead_store", p, lv))


MODES = {"optimization_needs_information": optimization_needs_information, "arc12_local_limit": arc12_local_limit, "use_reaching_globally": use_reaching_globally, "use_liveness_globally": use_liveness_globally,
         "find_redundant_value": find_redundant_value, "check_if_live": check_if_live, "inspect_observable_effects": inspect_observable_effects, "propose_the_rewrite": propose_the_rewrite,
         "execute_baseline": execute_baseline, "execute_candidate": execute_candidate, "compare_behavior": compare_behavior, "measure_the_benefit": measure_the_benefit}
render, is_complete = mk.component(NAMESPACE, MODES)
