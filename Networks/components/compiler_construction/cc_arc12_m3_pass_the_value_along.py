"""Mission 12.3 "Pass the Value Along": constant propagation and bounded, local copy propagation.

Stage modes (config["mode"]):

    where_did_value_come_from 12.3.1   track_known_value 12.3.2    constant_or_not 12.3.3        follow_definition 12.3.4
    predict_propagation       12.3.5   apply_rewrite 12.3.6        check_intervening_change 12.3.7   reject_unsafe_propagation 12.3.8
    execute_before_after      12.3.9   compare_results 12.3.10     find_counterexample 12.3.11   state_preconditions 12.3.12

A value can be propagated only when we know which value is valid AT THE USE. The learner follows a value back to the write that supplied it, applies safe propagations, meets a propagation
that an intervening write invalidates, finds the counterexample and states the preconditions. All of it is bounded and local - one straight-line block - not whole-program dataflow.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_mission_kit as mk
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc12_visuals as V

NAMESPACE = "cc_arc12_m3"
YES, NO = mk.YES, mk.NO
PROP, COPY = MD.CONST_PROP, MD.COPY_PROP


def where_did_value_come_from(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Where Did This Value Come From?", "A READ fetches whatever a location holds right now. To know that value without running the program you have to follow it back to where it was put there.")
    p = ctx.prog("first")
    ui.show_source(p.source)
    ui.show_program(p)
    c = mk.safe_matches(p, PROP)[0]
    ins = p.instructions
    wr = ins[c.match.aux]
    const_def = next(i for i in ins if i.kind == "CONST" and i.dest.name == wr.b.name)
    items = [ui.Item(f"Which instruction put into storage the value that `{ins[c.match.index].text()}` reads?", mk.instr_choices(p), wr.text(), "Find the WRITE to the same location that comes before the READ."),
             ui.Item("Which instruction created the value that was written?", mk.instr_choices(p), const_def.text(), "Follow the WRITE's source temporary back to the instruction that defined it."),
             ui.Item("What value does the READ return?", mk.numeric_options(const_def.a.value, 1, 3, 5), str(const_def.a.value), "It is the literal of the CONST."),
             ui.Item("To know that value without running the program, what must be true?", ("an earlier WRITE to the location stored a known constant and nothing wrote to it since", "the variable has a short name", "the READ appears before the PRINT", "the program has no jumps at all"),
                     "an earlier WRITE to the location stored a known constant and nothing wrote to it since", "Knowing a value means knowing which write supplied it and that no later write replaced it.")]
    solved = ui.choice_task(ctx.inst, "src", items)
    ctx.complete_if(solved, "Followed a read back to the write that supplied it.")


def track_known_value(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Track a Known Value", "One variable, three reads. Track what the optimizer can prove about each of them.")
    p = ctx.prog("prop_chain")
    ui.show_source(p.source)
    ui.show_program(p)
    safe = mk.safe_matches(p, PROP)
    out = O.optimize(p, order=(PROP,))
    reads_after = sum(1 for i in out.final.instructions if i.kind == "READ")
    ev = out.result
    items = [ui.Item("How many of the READs can be replaced by a known constant?", mk.numeric_options(len(safe), 0, 1, 2, 4), str(len(safe)), "Count the READs that the optimizer reports as safe to propagate into."),
             ui.Item("Which WRITE supplies all of them?", mk.instr_choices(p), p.instructions[safe[0].match.aux].text(), "They all follow the same single WRITE, with no other write between."),
             ui.Item("After propagating, how many READs remain in the program?", mk.numeric_options(reads_after, 1, 2, 3), str(reads_after), "Each propagated READ became a CONST."),
             ui.Item("After propagating, how many instructions does the program have?", mk.numeric_options(len(out.final), len(p) - 1, len(p) + 1, len(p) + 2), str(len(out.final)), "A READ turned into a CONST is still one instruction."),
             ui.Item("Does propagating constants, by itself, make the program shorter?", (NO, YES), YES if ev.cost_status == MD.IMPROVED else NO, "Compare the instruction counts before and after.")]
    solved = ui.choice_task(ctx.inst, "track", items)
    ctx.complete_if(solved, "Tracked one known value through several uses.")


def constant_or_not(ctx: mk.Ctx) -> None:
    ctx.header("❓", "Constant or Not?", "At each READ, is the value known here? Remember what the optimizer can see: only the straight-line code just before the instruction.")
    p = ctx.prog("copy_join")
    ui.show_source(p.source)
    ui.show_program(p)
    reads = [n for n, i in enumerate(p.instructions) if i.kind == "READ"]
    known = {c.match.index for c in mk.safe_matches(p, PROP)}
    truth = {(str(n), "k"): "known constant here" if n in known else "not known here" for n in reads}
    solved = ui.grid_task(ctx.inst, "grid", [(str(n), f"instruction {n}: {p.instructions[n].text()}") for n in reads], [("k", "The value read is", ("known constant here", "not known here"))], truth,
                          principle="The optimizer only knows what an earlier WRITE in the same straight-line block stored; a label ends that block, and a value stored from another READ is not a constant.")
    ctx.complete_if(solved, "Told known values from unknown ones.")


def follow_definition(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Follow the Definition", "The same location is written twice. Which write does the last READ see?")
    p = ctx.prog("prop_write")
    ui.show_source(p.source)
    ui.show_program(p)
    c = R.check_at(p, PROP, max(n for n, i in enumerate(p.instructions) if i.kind == "READ"))
    writes = [i.text() for i in p.instructions if i.kind == "WRITE"]
    wr = p.instructions[c.match.aux]
    const_def = next(i for i in p.instructions if i.kind == "CONST" and i.dest.name == wr.b.name)
    items = [ui.Item("Which WRITE supplies the value of the last READ?", mk.instr_choices(p), wr.text(), "The READ sees the most recent write to the location."),
             ui.Item("What value does the last READ return?", mk.numeric_options(const_def.a.value, 1, 3, 5), str(const_def.a.value), "The value of the CONST the most recent write stored."),
             ui.Item("Does the FIRST write influence the value the last READ returns?", (NO, YES), NO, "The second write replaced it before the READ."),
             ui.Item("How many writes to this location come before the last READ?", mk.numeric_options(len(writes), 1, 3, 4), str(len(writes)), "Count the WRITE instructions.")]
    solved = ui.choice_task(ctx.inst, "def", items)
    ctx.complete_if(solved, "Found the write a read actually sees.")


def predict_propagation(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict the Propagation", "Predict what propagating every known constant does to this program, then let the optimizer answer.")
    p = ctx.prog("calc")
    out = O.optimize(p, order=(PROP,))
    ev = out.result
    folds_now = sum(1 for c in R.find(out.final, (MD.CONST_FOLD,)) if c.classification == MD.SAFE)
    items = [ui.PItem("This many READs will be replaced by constants", mk.numeric_options(len(out.steps), 2, 3, 6), str(len(out.steps))),
             ui.PItem("The program will have this many instructions", mk.numeric_options(len(out.final), len(p) - 4, len(p) - 1, len(p) + 2), str(len(out.final))),
             ui.PItem("The optimizer's verdict will be", mk.verdicts(), ev.verdict),
             ui.PItem("Afterwards this many constant folds become possible", mk.numeric_options(folds_now, 0, 1, 4), str(folds_now)),
             ui.PItem("The program's output will", ("stay the same", "change"), "stay the same" if ev.behavior_status == MD.EQUIVALENT else "change")]
    solved = ui.prediction_task(ctx.inst, "pred", items, reveal=lambda: V.pipeline_view(ctx.inst, pipeline=out, name="p"))
    ctx.complete_if(solved, "Predicted what propagation does - and what it makes possible.")


def apply_rewrite(ctx: mk.Ctx) -> None:
    ctx.header("✏️", "Apply the Rewrite", "Apply the propagations yourself, one READ at a time.")
    p = ctx.prog("calc")
    ok, sess = ui.workbench_task(ctx.inst, "wb", p, lambda s: s.applied(PROP) >= 4 and s.result.behavior_status == MD.EQUIVALENT and not any(x.forced for x in s.steps),
                                 goal_text="replace every READ whose value is known, keeping the behavior identical", rules=(PROP,), reveal=True)
    if not ok:
        return
    ev = sess.result
    items = [ui.Item("What is the optimizer's verdict on the propagated program?", mk.verdicts(), ev.verdict, "Behavior is preserved but the instruction count did not go down."),
             ui.Item("Is propagation useless, then?", ("no: it makes folding possible", "yes: it changes nothing", "yes: it makes the program longer", "no: it removes the WRITEs"), "no: it makes folding possible", "Once a READ is a CONST, the operations that use it may become foldable.")]
    solved = ui.choice_task(ctx.inst, "after", items)
    ctx.complete_if(solved, "Applied safe propagation and saw why it matters.")


def check_intervening_change(ctx: mk.Ctx) -> None:
    ctx.header("🚦", "Check for an Intervening Change", "Someone proposes to replace the last READ by the FIRST write's constant. Decide, precondition by precondition, whether that is allowed.")
    p = ctx.prog("prop_write")
    last = max(n for n, i in enumerate(p.instructions) if i.kind == "READ")
    first_write = next(n for n, i in enumerate(p.instructions) if i.kind == "WRITE")
    chk = R.check_at(p, PROP, last, first_write)
    ui.show_program(p, "The program", {last: "the READ", first_write: "the proposed source"})
    V.preconditions_inspector(ctx.inst, chk, reveal=False, name="pre")
    items = [ui.Item(f"Does this hold? {pr.text}", (YES, NO), YES if pr.holds else NO, "Look at the instructions between the proposed WRITE and the READ.") for pr in chk.preconditions]
    items.append(ui.Item("So the proposal is", mk.classes(), chk.classification, "A precondition fails, so applying it would not be safe."))
    solved = ui.choice_task(ctx.inst, "pre", items)
    if solved:
        V.preconditions_inspector(ctx.inst, chk, reveal=True, name="pre2")
    ctx.complete_if(solved, "Found the intervening write that invalidates a propagation.")


def reject_unsafe_propagation(ctx: mk.Ctx) -> None:
    ctx.header("🛑", "Reject the Unsafe Propagation", "The menu offers two propagations for the last READ and no longer says which is safe. Apply the right one; if you apply the wrong one, the real comparison will show it, and you can undo.")
    p = ctx.prog("prop_write")
    target = O.optimize(p, order=(PROP,)).final
    ok, sess = ui.workbench_task(ctx.inst, "wb", p, lambda s: ir.equivalent(tuple(s.current.instructions), tuple(target.instructions)) and not any(x.forced for x in s.steps) and s.result.behavior_status == MD.EQUIVALENT,
                                 goal_text="propagate only where it is safe: the final program matches the safe propagation and no unsafe rewrite remains applied", rules=(PROP,), reveal=False)
    ctx.complete_if(ok, "Applied the safe propagation and rejected the outdated one.")


def execute_before_after(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Execute Before and After", "Run the baseline and your safe propagation.")
    p = ctx.prog("prop_write")
    if not mk.need(ctx, (8,)):
        return
    cand = mk.learner_workbench(ctx, 8, "wb", p).current
    ok = ui.run_pair_task(ctx.inst, "pair", p, cand)
    if not ok:
        return
    rb, rc = O.run_of(p), O.run_of(cand)
    ev = O.evaluate(p, cand, None)
    items = [ui.Item("Do both versions print the same output?", (YES, NO), YES if rb.output == rc.output else NO, "Compare the two runs."),
             ui.Item("Do the two versions take the same number of steps?", (YES, NO), YES if rb.final.step_count == rc.final.step_count else NO, "A READ replaced by a CONST is still one step."),
             ui.Item("Do they execute the same instructions?", (NO, YES), YES if ev.equivalence.trace_equal else NO, "One READ became a CONST, so one executed instruction differs."),
             ui.Item("Is observable behavior preserved?", (YES, NO), YES if ev.behavior_status == MD.EQUIVALENT else NO, "Status, output and final symbol values are all unchanged.")]
    solved = ui.choice_task(ctx.inst, "both", items)
    ctx.complete_if(solved, "Ran a safe propagation against its baseline.")


def compare_results(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Compare the Result", "Two candidate rewrites of the same program. Which of them behave like the original?")
    p = ctx.prog("copy_changed")
    ui.show_source(p.source)
    cands = [O.candidate(p, c.match.rule_id, c.match.index, c.match.aux) for c in R.find(p, (PROP, COPY))]
    letters = [chr(65 + k) for k in range(len(cands))]
    for letter, c in zip(letters, cands):
        st.markdown(f"**Candidate {letter}** - {mk.rname(c.check.match.rule_id)} at instruction {c.check.match.index}")
        ui.show_program(c.program, f"Candidate {letter}")
    base_out = O.run_of(p).output
    evs = [O.evaluate_candidate(c) for c in cands]
    opts = tuple(f"Candidate {x}" for x in letters)
    good = tuple(f"Candidate {x}" for x, e in zip(letters, evs) if e.behavior_status == MD.EQUIVALENT)
    items = [ui.Item(f"The baseline prints {list(base_out)}. Which candidates behave like it? (select all)", opts, good, "Run each candidate: compare its status, output and final values with the baseline's.", multi=True)]
    outs = tuple(dict.fromkeys([mk.out_text(O.run_of(p).output)] + [mk.out_text(O.run_of(c.program).output) for c in cands] + [ui.NOTHING]))
    for x, c, e in zip(letters, cands, evs):
        items.append(ui.Item(f"What does Candidate {x} print?", outs, mk.out_text(O.run_of(c.program).output), "Run the candidate and read its output."))
    items.append(ui.Item("Which candidate does the optimizer call UNSAFE?", opts + ("neither",), next((f"Candidate {x}" for x, c in zip(letters, cands) if c.check.classification == MD.UNSAFE), "neither"), "The unsafe rewrite is the one whose preconditions fail."))
    solved = ui.choice_task(ctx.inst, "cmp", items)
    ctx.complete_if(solved, "Compared candidate rewrites by running them.")


def find_counterexample(ctx: mk.Ctx) -> None:
    ctx.header("🧪", "Find a Counterexample", "Redirecting the last read to the original variable looks harmless. Change a literal of the baseline and run both versions: for which values is the rewrite wrong, and for which does it get away with it?")
    p = ctx.prog("copy_changed")
    inj = FL.enumerate_injections(p, (FL.STALE_COPY,))[0]
    ok, rows = ui.counterexample_task(ctx.inst, "cex", inj, need_agreement=True)
    if not ok:
        return
    agree = tuple(str(r.value) for r in rows if r.equivalent)
    diff = tuple(str(r.value) for r in rows if not r.equivalent)
    items = [ui.Item("For which of the values you tried does the rewritten program still behave like the baseline? (select all)", tuple(str(r.value) for r in rows), agree, "Read the Behavior column.", multi=True),
             ui.Item("Does a value for which they agree show the rewrite is safe?", (NO, YES), NO, "One agreeing value is luck; a rewrite is safe only when its preconditions hold for EVERY value."),
             ui.Item("How many of the values you tried exposed the problem?", mk.numeric_options(len(diff), 1, 2, 3, 4), str(len(diff)), "Count the DIFFERENT rows.")]
    solved = ui.choice_task(ctx.inst, "cex2", items)
    ctx.complete_if(solved, "Found where the outdated rewrite is wrong, and where it hides.")


def state_preconditions(ctx: mk.Ctx) -> None:
    ctx.header("📜", "State the Preconditions", "You have applied propagation, rejected an outdated one and found a counterexample. Now state, for each rule, the conditions that make it safe.")
    if not mk.need(ctx, (8,)):
        return
    cp = tuple(t for _, t in MD.RULE_PRECONDITIONS[PROP])
    cc = tuple(t for _, t in MD.RULE_PRECONDITIONS[COPY])
    decoys = ("the variable has the same name as another one", "the value is small", "the READ is the last instruction")
    items = [ui.Item("Which conditions must hold before a READ may be replaced by a constant? (select all)", cp + decoys, cp, "The rule's own precondition list states them.", multi=True),
             ui.Item("Which conditions must hold before a READ of a copy may be redirected to the original? (select all)", cc + decoys, cc, "The rule's own precondition list states them.", multi=True),
             ui.Item("Which rule's preconditions mention 'the original symbol'?", (mk.rname(PROP), mk.rname(COPY)), mk.rname(COPY), "Only copy propagation involves a second symbol."),
             ui.Item("Two symbols are spelled the same but are different variables (one is shadowed). Can a write to one count as the supply for a read of the other?", (NO, YES), NO, "The optimizer follows the symbol's identity and its storage location, never its spelling.")]
    solved = ui.choice_task(ctx.inst, "pre", items)
    ctx.complete_if(solved, "Stated the preconditions of both propagation rules.")
    mk.save_to_forge(ctx, principles=(("PROPAGATE_ONLY_WHAT_IS_VALID_AT_THE_USE", "A value may be propagated only when we know which write supplies it at the use and nothing has changed it since."),), rules=(PROP, COPY))


MODES = {"where_did_value_come_from": where_did_value_come_from, "track_known_value": track_known_value, "constant_or_not": constant_or_not, "follow_definition": follow_definition,
         "predict_propagation": predict_propagation, "apply_rewrite": apply_rewrite, "check_intervening_change": check_intervening_change, "reject_unsafe_propagation": reject_unsafe_propagation,
         "execute_before_after": execute_before_after, "compare_results": compare_results, "find_counterexample": find_counterexample, "state_preconditions": state_preconditions}
render, is_complete = mk.component(NAMESPACE, MODES)
