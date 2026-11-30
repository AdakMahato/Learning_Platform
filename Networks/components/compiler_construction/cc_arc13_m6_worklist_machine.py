"""Mission 13.6 "The Worklist Machine": iteration, the worklist, fixed points and cycles.

Stage modes (config["mode"]):

    one_pass_fails 13.6.1       cycle_sends_facts_back 13.6.2   meet_the_worklist 13.6.3     process_one_block 13.6.4
    enqueue_what_changed 13.6.5 process_the_next_block 13.6.6   watch_a_fact_return 13.6.7   iteration_counter 13.6.8
    nothing_changed 13.6.9      fixed_point 13.6.10             detect_the_worklist_bug 13.6.11   build_the_schedule 13.6.12

The learner operates a REAL worklist solver on cyclic IR examples (labelled as IR-level: ForgeLang V1 has no loop syntax). They see one pass fail, the back edge send facts around the cycle, process blocks
one at a time and watch what a processing step changes and enqueues, see a fact return, count iterations, find the step after which nothing changes, understand a fixed point (and that it is not
termination), find a deliberate worklist bug and finally operate a whole analysis to its fixed point.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_mission_kit as mk
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V

NAMESPACE = "cc_arc13_m6"
YES, NO = mk.YES, mk.NO
PID = "ir_countdown"


def _note() -> None:
    st.info(mk.F.IR_NOTE)


def _after(p, k: int, kind: str = MD.RD, **kw) -> ui.Session:
    return ui.fold_solver(p, kind, [("step",)] * k, **kw)


def one_pass_fails(ctx: mk.Ctx) -> None:
    ctx.header("1️⃣", "One Pass Fails", "Process every block once and stop. Is that an analysis? Run exactly one pass of the real solver and compare it with the facts that finally stop changing.")
    _note()
    p = ctx.prog(PID)
    n = len(mk.graph(p).blocks)
    full = mk.rd(p)
    ui.show_program(p)
    ok, _ = ui.solver_task(ctx.inst, "walk", p, MD.RD, lambda s: s.state.count >= n, goal_text=f"process {n} blocks, one pass", show=lambda s: mk.show_session(ctx, s, name="w"))
    if not ok:
        return
    again = tuple(dict.fromkeys(s.block for s in full.steps[n:]))
    items = [ui.Item("How many block processings does the finished analysis take in total?", mk.numeric_options(full.step_count, n, n + 1, 2 * n), str(full.step_count), "Count the steps of the complete run."),
             ui.Item("Which blocks had to be processed AGAIN after the first pass? (select all)", mk.block_choices(p), again, "Look at the blocks that appear again after the first four steps.", multi=True),
             ui.Item("Does one pass over every block finish the analysis?", (NO, YES), NO, "Some blocks were processed before the facts that affect them had arrived."),
             ui.Item("Why was extra work needed?", ("a block's input changed after the block had been processed", "the first block was wrong", "blocks were processed in the wrong order", "facts are random"), "a block's input changed after the block had been processed", "On a cycle, a late block sends facts back to an early one.")]
    solved = ui.choice_task(ctx.inst, "walk_q", items)
    ctx.complete_if(solved, "Saw that one pass does not finish an analysis on a cycle.")


def cycle_sends_facts_back(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "The Cycle Sends Facts Back", "A BACK EDGE leads to a block that came earlier. Find the back edge, and the definitions that reach the top of the loop only because of it.")
    _note()
    p = ctx.prog("ir_loop")
    g, res = mk.graph(p), mk.rd(p)
    d = mk.du(p)
    edges = [(b, s) for b in g.blocks for s in g.succ(b)]
    back = [(b, s) for b, s in edges if g.blocks.index(s) <= g.blocks.index(b)]
    head = back[0][1]
    first_pass = res.OUT(g.pred(head)[0])
    only_back = res.IN(head) - first_pass
    ui.show_program(p)
    ui.show_blocks(p)
    lab = mk.label_of(p, MD.RD)
    items = [ui.Item("Which edge is the back edge?", tuple(f"{b} → {s}" for b, s in edges), f"{back[0][0]} → {back[0][1]}", "A back edge goes to a block that is not later in the program order."),
             ui.Item(f"Which definitions reach the start of {head} ONLY through the back edge (not from the block before the loop)? (select all)", lab(mk.domain(p, MD.RD)), lab(only_back), "Compare IN of the loop head with OUT of the block that leads into the loop from above.", multi=True),
             ui.Item("Do those definitions come from code that runs before or after the loop head in one trip?", ("after: they are made inside the loop body", "before the loop", "they are never made", "they are made by the print"), "after: they are made inside the loop body", "They are written in the body and travel back along the back edge."),
             ui.Item("The back edge makes a block's input depend on", ("the block's own output (through the cycle)", "nothing", "only the entry", "the number of instructions"), "the block's own output (through the cycle)", "The loop head receives what the body produced.")]
    solved = ui.choice_task(ctx.inst, "back", items)
    ctx.complete_if(solved, "Found the back edge and what travels along it.")


def meet_the_worklist(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Meet the Worklist", "The worklist is the list of blocks whose facts might be out of date. The analysis repeatedly takes the first block, recomputes it, and adds back whatever depends on it if its facts changed.")
    _note()
    p = ctx.prog(PID)
    s0 = ui.fold_solver(p, MD.RD, [])
    ui.show_program(p)
    V.worklist_conveyor(ctx.inst, s0, name="conv")
    full = mk.rd(p)
    items = [ui.Item("How many blocks are on the worklist at the start?", mk.numeric_options(len(s0.pending), 1, 2, 5), str(len(s0.pending)), "Count the pending blocks in the queue."),
             ui.Item("Which block is processed first?", mk.block_choices(p), s0.pending[0], "The first block in the queue."),
             ui.Item("A block is put back on the worklist when", ("a block it depends on has changed its facts", "it is printed", "it has no successors", "the analysis starts"), "a block it depends on has changed its facts", "Its input is now out of date."),
             ui.Item("The analysis stops when", ("the worklist is empty", "the first block is done", "every block was processed once", "a time limit passes"), "the worklist is empty", "Nothing is left whose facts may be out of date.")]
    solved = ui.choice_task(ctx.inst, "wl", items)
    ctx.complete_if(solved, "Met the worklist.")


def process_one_block(ctx: mk.Ctx) -> None:
    ctx.header("⚙️", "Process One Block", "Processing a block recomputes its incoming fact from its neighbours, applies its transfer function and compares the result with what it had before. Predict one step, then see it.")
    _note()
    p = ctx.prog(PID)
    s0 = ui.fold_solver(p, MD.RD, [])
    nxt = s0.peek()
    dom = mk.domain(p, MD.RD)
    ui.show_program(p)
    V.worklist_conveyor(ctx.inst, s0, name="conv0")
    items = [ui.PItem("The block processed is", mk.block_choices(p), nxt.block), ui.PItem("Its incoming fact (the merge from its predecessors) is", mk.set_options(nxt.incoming, dom), ui.fmt(nxt.incoming)),
             ui.PItem("Its outgoing fact is", mk.set_options(nxt.outgoing, dom), ui.fmt(nxt.outgoing)), ui.PItem("Did its outgoing fact CHANGE (it started empty)?", (YES, NO), mk.yes_no(nxt.changed))]
    solved = ui.prediction_task(ctx.inst, "one", items, reveal=lambda: V.worklist_conveyor(ctx.inst, _after(p, 1), name="conv1"))
    ctx.complete_if(solved, "Predicted and saw one block processed.")


def enqueue_what_changed(ctx: mk.Ctx) -> None:
    ctx.header("📥", "Enqueue What Changed", "When a block's outgoing fact changes, the blocks that depend on it are out of date. Press PROCESS NEXT until a processing step puts a block back on the worklist.")
    _note()
    p = ctx.prog(PID)
    ui.show_program(p)
    ok, sess = ui.solver_task(ctx.inst, "q", p, MD.RD, lambda s: any(r.enqueued for r in s.steps), goal_text="process blocks until one step enqueues another block", allow_run=False, show=lambda s: mk.show_session(ctx, s, name="s"))
    if not ok:
        return
    rec = next(r for r in mk.rd(p).steps if r.enqueued)
    items = [ui.Item("At which step did a block first put another block back on the worklist?", mk.numeric_options(rec.n, 1, 2, 5), str(rec.n), "Find the first step with something enqueued."),
             ui.Item("Which block was processed at that step?", mk.block_choices(p), rec.block, "Read the Block column."),
             ui.Item("Which block was enqueued? (select all)", mk.block_choices(p), rec.enqueued, "Read the Enqueued column.", multi=True),
             ui.Item("Why was it enqueued?", ("the facts of a block it depends on changed after it was already processed", "it was empty", "it has a print", "it comes last"), "the facts of a block it depends on changed after it was already processed", "Its input is out of date.")]
    solved = ui.choice_task(ctx.inst, "q_q", items)
    ctx.complete_if(solved, "Saw a changed block enqueue its dependents.")


def process_the_next_block(ctx: mk.Ctx) -> None:
    ctx.header("⏭️", "Process the Next Block", "The analysis is part-way through. Look at the queue and predict the next step before it happens.")
    _note()
    p = ctx.prog(PID)
    full = mk.rd(p)
    k = next(r.n for r in full.steps if r.enqueued)
    cur = _after(p, k)
    nxt = cur.peek()
    ui.show_program(p)
    V.worklist_conveyor(ctx.inst, cur, name="conv_now")
    items = [ui.PItem("The next block processed will be", mk.block_choices(p), nxt.block), ui.PItem("Its outgoing fact will", ("CHANGE", "stay the SAME"), "CHANGE" if nxt.changed else "stay the SAME"),
             ui.PItem("Blocks put on the worklist by this step", tuple(dict.fromkeys([", ".join(nxt.enqueued) or "(nothing)", "(nothing)", "B1", "B2, B3", "B3"])), ", ".join(nxt.enqueued) or "(nothing)")]
    solved = ui.prediction_task(ctx.inst, "nxt", items, reveal=lambda: V.worklist_conveyor(ctx.inst, _after(p, k + 1), name="conv_after"))
    ctx.complete_if(solved, "Predicted the worklist's next step.")


def watch_a_fact_return(ctx: mk.Ctx) -> None:
    ctx.header("↩️", "Watch a Fact Return", "A definition made in the loop body reaches the loop head again, one trip later. Find the step at which it arrives and trace how.")
    _note()
    p = ctx.prog(PID)
    d, res = mk.du(p), mk.rd(p)
    body_def = next(x for x in d.defs if x.block == "B2")
    head = "B1"
    at = A.introduced_at(res, head, "IN", body_def.did)
    ui.show_program(p)
    items = [ui.Item(f"At which processing step does {body_def.did} (written in the loop body) first appear in the incoming fact of {head}?", mk.numeric_options(at, 1, 2, 4, 6), str(at), "Find the first step at the loop head whose incoming fact contains it."),
             ui.Item(f"Was {head} processed BEFORE {body_def.did} could reach it?", (YES, NO), mk.yes_no(any(s.block == head and s.n < at for s in res.steps)), "The head was processed early with an empty back-edge input."),
             ui.Item("Which block sent it back?", mk.block_choices(p), body_def.block, "It is generated in the body and carried along the back edge."),
             ui.Item("What had to happen for the loop head to see it?", ("the head had to be processed again", "the program had to be run", "the definition had to be deleted", "nothing"), "the head had to be processed again", "The change in the body re-enqueued the head.")]
    solved = ui.choice_task(ctx.inst, "ret", items)
    if solved:
        V.reaching_flow(ctx.inst, p, res, name="flow", key_extra="r")
    ctx.complete_if(solved, "Watched a fact return around a cycle.")


def iteration_counter(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "The Iteration Counter", "Count the work the analysis did: how many processing steps, how many changed something, and how many waves of re-checking the cycle needed.")
    _note()
    p = ctx.prog("ir_loop")
    res = mk.rd(p)
    changed = sum(1 for s in res.steps if s.changed)
    waves = max(s.wave for s in res.steps) + 1
    ui.show_program(p)
    V.fixed_point_timeline(ctx.inst, p, res, name="tl")
    items = [ui.Item("How many block processings did the analysis take?", mk.numeric_options(res.step_count, 4, 6, 9), str(res.step_count), "Count the rows of the timeline."),
             ui.Item("How many of those changed a block's facts?", mk.numeric_options(changed, 3, 5, 8), str(changed), "Count the CHANGED rows."),
             ui.Item("How many of them changed nothing?", mk.numeric_options(res.step_count - changed, 0, 1, 3), str(res.step_count - changed), "Count the UNCHANGED rows."),
             ui.Item("How many waves of processing were there (0 is the initial worklist)?", mk.numeric_options(waves, 1, 2, 4), str(waves), "Read the highest wave in the timeline and add one."),
             ui.Item("Why is the number of steps larger than the number of blocks?", ("blocks on the cycle had to be processed more than once", "blocks are counted twice", "every block is processed twice", "steps include prints"), "blocks on the cycle had to be processed more than once", "Compare with the number of blocks.")]
    solved = ui.choice_task(ctx.inst, "it", items)
    ctx.complete_if(solved, "Counted the iterations of a real analysis.")


def nothing_changed(ctx: mk.Ctx) -> None:
    ctx.header("😴", "Nothing Changed", "Run the analysis to the end and look for a processing step that changed nothing. Does such a step mean the analysis is finished?")
    _note()
    p = ctx.prog(PID)
    ui.show_program(p)
    ok, _ = ui.solver_task(ctx.inst, "run", p, MD.RD, lambda s: s.done, goal_text="run the analysis until the worklist is empty", show=lambda s: mk.show_session(ctx, s, name="r"))
    if not ok:
        return
    res = mk.rd(p)
    quiet = [s_ for s_ in res.steps if not s_.changed]
    first = quiet[0]
    items = [ui.Item("How many processing steps left the block's facts UNCHANGED?", mk.numeric_options(len(quiet), 0, 2, 4), str(len(quiet)), "Count the UNCHANGED rows of the run."),
             ui.Item("At which step was a block re-checked and found to have nothing new?", mk.numeric_options(first.n, 1, 3, res.step_count), str(first.n), "Find the first UNCHANGED row."),
             ui.Item("Which block was it?", mk.block_choices(p), first.block, "Read the Block column of that row."),
             ui.Item("Was the worklist already empty after that step?", (NO, YES), mk.yes_no(not first.pending_after), "Look at what was still pending after it."),
             ui.Item("So does one step that changes nothing mean the analysis is finished?", (NO, YES), NO, "A block can be re-checked without changing while other blocks are still waiting. The analysis is finished only when the worklist is empty.")]
    solved = ui.choice_task(ctx.inst, "run_q", items)
    ctx.complete_if(solved, "Saw that a step that changes nothing is not the end: only an empty worklist is.")


def fixed_point(ctx: mk.Ctx) -> None:
    ctx.header("📌", "Fixed Point", "When one more complete sweep of the equations changes nothing, the facts are a FIXED POINT. Check it - and see that an analysis can converge on a program that never stops running.")
    _note()
    p = ctx.prog("ir_loop")
    res = mk.rd(p)
    viol = A.fixed_point_violations(p, res)
    ui.show_program(p)
    V.fixed_point_timeline(ctx.inst, p, res, name="tl")
    st.markdown("**A program that never stops**")
    q = ctx.prog("ir_two_loops")
    run = M.execute(q)
    qres = mk.rd(q)
    ui.show_program(q)
    items = [ui.Item("If you apply the equations once more to the finished facts, does any block's fact change?", (NO, YES), mk.yes_no(bool(viol)), "That is what 'fixed point' means: applying the rule again returns the same facts."),
             ui.Item("The machine runs this second program. How does the run end?", tuple(dict.fromkeys([MD11.STATUS_TEXT[run.final.status], MD11.STATUS_TEXT["HALTED"], MD11.STATUS_TEXT["FAULTED"]])), MD11.STATUS_TEXT[run.final.status], "The inner loop's condition is always true: the machine stops only because of its step limit."),
             ui.Item("What is the status of the analysis of that same program?", (qres.status, "SAFETY LIMIT", "NOT CONVERGED"), qres.status, "The analysis reasons about the graph, not about one endless run."),
             ui.Item("Does reaching a fixed point mean the program terminates?", (NO, YES), NO, "Convergence is a fact about the analysis; the program may still loop forever.")]
    solved = ui.choice_task(ctx.inst, "fp", items)
    ctx.complete_if(solved, "Understood a fixed point, and that it is not termination.")


def detect_the_worklist_bug(ctx: mk.Ctx) -> None:
    ctx.header("🪲", "Detect the Worklist Bug", "A submitted analysis finished with an EMPTY worklist and looks complete - but some block's facts are wrong. Run it, read its worklist, find the missing enqueue.")
    _note()
    p = ctx.prog(PID)
    fb = FL.build(p, MD.RD, FL.SKIP_ENQUEUE)
    ui.show_program(p)
    ok, sess = ui.solver_task(ctx.inst, "bug", p, MD.RD, lambda s: s.done, goal_text="run the submitted analysis until its worklist is empty", policy=fb.policy, show=lambda s: mk.show_session(ctx, s, name="b"))
    if not ok:
        return
    div = fb.divergence
    skipped = fb.policy.skip_enqueue[0]
    wrong = tuple(b for b in mk.blocks(p) if fb.faulty.IN(b) != fb.truth.IN(b) or fb.faulty.OUT(b) != fb.truth.OUT(b))
    items = [ui.Item("Which block changed its facts but did not put its dependents back on the worklist?", mk.block_choices(p), skipped, "Find a CHANGED step whose Enqueued column is empty although another block depends on it and was already processed."),
             ui.Item("Which blocks end with wrong facts? (select all)", mk.block_choices(p), wrong, "Compare each block's facts with what the equations require.", multi=True),
             ui.Item("Is an empty worklist enough to show an analysis is correct?", (NO, YES), NO, "It is only enough if every change enqueued everything that depends on it."),
             ui.Item("What kind of error is this?", ("a worklist error: a change did not re-enqueue its dependents", "a wrong merge", "a wrong boundary", "a wrong GEN set"), "a worklist error: a change did not re-enqueue its dependents", "The transfer functions and merges are right; the scheduling is not.")]
    solved = ui.choice_task(ctx.inst, "bug_q", items)
    if not solved:
        return
    ok2, fixes = ui.repair_task(ctx.inst, "fix", fb, show=lambda r, v: V.program_fact_map(ctx.inst, p, r, name="fixed"))
    ctx.complete_if(ok2, "Found and repaired a worklist bug.")
    mk.incident_from_fault(ctx, "cc13_incident_worklist", "A changed block did not re-enqueue its dependents", fb, fixes, assumption="An empty worklist means the analysis is finished and correct.",
                           takeaway="Every change to a block's facts must put the blocks that depend on it back on the worklist; an empty worklist is only trustworthy if that rule is followed.")


def build_the_schedule(ctx: mk.Ctx) -> None:
    ctx.header("🗓️", "Build the Analysis Schedule", "Operate a whole cyclic analysis yourself, then reconstruct the schedule the solver followed.")
    _note()
    p = ctx.prog(PID)
    res = mk.rd(p)
    ui.show_program(p)
    ok, sess = ui.solver_task(ctx.inst, "op", p, MD.RD, lambda s: s.done and s.status == MD.CONVERGED, goal_text="operate the analysis until it CONVERGES", show=lambda s: mk.show_session(ctx, s, name="o"))
    if not ok:
        return
    seen: dict[str, int] = {}
    labels = []
    for r in res.steps:
        seen[r.block] = seen.get(r.block, 0) + 1
        labels.append((f"s{r.n}", f"{r.block} (processing no. {seen[r.block]})"))
    st.markdown("**The schedule the solver followed** - put the processings in order:")
    ok2 = ui.arrange_task(ctx.inst, "sched", list(reversed(labels)), [k for k, _ in labels], hint="The worklist starts with every block in order; a changed block re-enqueues its dependents at the end of the queue.")
    if not ok2:
        return
    lab = mk.labels(p, MD.RD)
    ok3 = ui.fact_table_task(ctx.inst, "fix", [(b, f"IN[{b}] at the fixed point") for b in mk.blocks(p)], mk.domain(p, MD.RD), {b: res.IN(b) for b in mk.blocks(p)}, labels=lab, check_label="Check the fixed point",
                             principle="At the fixed point, IN is the union of the predecessors' OUT, and the back edge's contribution is included.")
    ctx.complete_if(ok3, "Operated a real cyclic analysis to a fixed point.")
    mk.save_to_forge(ctx, principles=(("FIXED_POINT", "An iterative analysis ends when the worklist is empty: a fixed point of the equations. Convergence is a property of the analysis, not termination of the program."),), model=True,
                     verified=("cc13_rd_countdown", p, res))


MODES = {"one_pass_fails": one_pass_fails, "cycle_sends_facts_back": cycle_sends_facts_back, "meet_the_worklist": meet_the_worklist, "process_one_block": process_one_block,
         "enqueue_what_changed": enqueue_what_changed, "process_the_next_block": process_the_next_block, "watch_a_fact_return": watch_a_fact_return, "iteration_counter": iteration_counter,
         "nothing_changed": nothing_changed, "fixed_point": fixed_point, "detect_the_worklist_bug": detect_the_worklist_bug, "build_the_schedule": build_the_schedule}
render, is_complete = mk.component(NAMESPACE, MODES)
