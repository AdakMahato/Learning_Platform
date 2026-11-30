"""Mission 13.5 "How Facts Travel": direction, transfer functions, the analysis equations and boundary conditions.

Stage modes (config["mode"]):

    forward_or_backward 13.5.1     block_changes_facts 13.5.2    meet_transfer_function 13.5.3   apply_forward_transfer 13.5.4
    apply_backward_transfer 13.5.5 genkill_as_filter 13.5.6      choose_the_boundary 13.5.7      initialize_the_analysis 13.5.8
    predict_one_block 13.5.9       predict_two_blocks 13.5.10    spot_the_wrong_transfer 13.5.11 build_the_equation 13.5.12

Equation and transfer reasoning. The learner decides the direction of each analysis, sees a block change the facts passing through it, meets the transfer function as a filter, applies it forward and
backward, chooses the boundary condition (and sees it change what a compiler may conclude), initializes an analysis, predicts a block and a two-block transfer and spots a wrong transfer in a submitted
analysis. The complete equation is assembled last, from the pieces they have each applied.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_mission_kit as mk
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V

NAMESPACE = "cc_arc13_m5"
YES, NO = mk.YES, mk.NO
PASS, REMOVED, CREATED, ABSENT = "passes through unchanged", "is removed (killed)", "is created (generated)", "is not there to begin with"


def forward_or_backward(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Forward or Backward?", "Reaching definitions need what happened BEFORE a point; liveness needs what will happen AFTER it. That decides which way information flows and which block to start with.")
    p = ctx.prog("a13_use_arms")
    cr, cl = A.make_ctx(p, MD.RD), A.make_ctx(p, MD.LV)
    ui.show_source(p.source)
    ui.show_blocks(p)
    truth = {("rd", "d"): MD.DIRECTION[MD.RD], ("lv", "d"): MD.DIRECTION[MD.LV], ("rd", "t"): "successors", ("lv", "t"): "predecessors"}
    ok = ui.grid_task(ctx.inst, "dir", [("rd", "Reaching definitions"), ("lv", "Liveness")], [("d", "Direction", (MD.FORWARD, MD.BACKWARD)), ("t", "Information flows toward a block's", ("successors", "predecessors"))], truth,
                      principle="Reaching definitions ask what came before (information follows execution); liveness asks what comes next (information goes against execution).")
    if not ok:
        return
    V.direction_compass(ctx.inst, p, MD.RD, name="c1")
    V.direction_compass(ctx.inst, p, MD.LV, name="c2")
    items = [ui.Item("Which block does the forward analysis process first?", mk.block_choices(p), cr.order[0], "Forward: start at the entry."),
             ui.Item("Which block does the backward analysis process first?", mk.block_choices(p), cl.order[0], "Backward: start at the exit."),
             ui.Item("Could the analysis of reaching definitions simply be run backward?", (NO, YES), NO, "It would answer a different question: facts would travel against the order in which writes happen.")]
    solved = ui.choice_task(ctx.inst, "dir_q", items)
    ctx.complete_if(solved, "Chose the direction from the question being asked.")


def block_changes_facts(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "The Block Changes the Facts", "A block is not a pipe: what leaves it is not what entered. Look at one block, what comes in and what goes out.")
    p = ctx.prog("a13_arms")
    res = mk.rd(p)
    b = "B1"
    lab = mk.label_of(p, MD.RD)
    dom = mk.domain(p, MD.RD)
    ui.show_source(p.source)
    ui.show_program(p)
    st.markdown(f"**IN[{b}] =** {ui.fmt(res.IN(b))}  →  *block {b}* →  **OUT[{b}] =** {ui.fmt(res.OUT(b))}")
    items = [ui.Item(f"Which definitions entered {b} but did not leave it? (select all)", lab(dom), lab(res.IN(b) - res.OUT(b)), "Compare IN with OUT: what is in IN and not in OUT?", multi=True),
             ui.Item(f"Which definitions left {b} that did not enter it? (select all)", lab(dom), lab(res.OUT(b) - res.IN(b)), "Compare OUT with IN: what is new?", multi=True),
             ui.Item("Which instruction of the block causes the change?", tuple(f"{i}: {p.instructions[i].text()}" for i in mk.graph(p).span(b)), f"{mk.du(p).defs[2].instr}: {p.instructions[mk.du(p).defs[2].instr].text()}", "Look for the write."),
             ui.Item("Are the facts leaving a block always the facts that entered?", (NO, YES), NO, "A block that writes a variable replaces its older definitions.")]
    solved = ui.choice_task(ctx.inst, "chg", items)
    ctx.complete_if(solved, "Saw a block change the facts passing through it.")


def meet_transfer_function(ctx: mk.Ctx) -> None:
    ctx.header("🧮", "Meet the Transfer Function", "A block acts on any set of incoming facts in the same way: remove what it kills, add what it generates. That rule - one function per block - is its TRANSFER FUNCTION.")
    p = ctx.prog("a13_arms")
    f = mk.fx(p)
    b = "B1"
    gen, kill = f.GEN(b), f.KILL(b)
    dom = mk.domain(p, MD.RD)
    ctxs = [frozenset(), frozenset({dom[0]}), frozenset(dom), frozenset({dom[1], dom[2]})]
    lab = mk.labels(p, MD.RD)
    st.markdown(f"Block {b}: **GEN = {ui.fmt(gen)}**, **KILL = {ui.fmt(kill)}**")
    ui.show_program(p)
    opts = tuple(dict.fromkeys(t for c in ctxs for t in mk.set_options(gen | (c - kill), dom)))
    rows = [(str(k), f"The block receives {ui.fmt(c)}") for k, c in enumerate(ctxs)]
    truth = {(str(k), "o"): ui.fmt(gen | (c - kill)) for k, c in enumerate(ctxs)}
    ok = ui.grid_task(ctx.inst, "tf", rows, [("o", "The block passes on", opts)], truth, principle="Take the incoming set, remove KILL, then add GEN.")
    if not ok:
        return
    items = [ui.Item("Is the transfer function of a block the same for every set it receives?", (YES, NO), YES, "It is one rule: remove KILL, add GEN."),
             ui.Item("What does the transfer function of a block depend on?", ("the block's own GEN and KILL", "the blocks before it", "the print statements", "the size of the program"), "the block's own GEN and KILL", "It summarizes only what the block does."),
             ui.Item("What does the empty set become when it passes through the block?", mk.set_options(gen, dom), ui.fmt(gen), "Nothing to remove; GEN is added.")]
    solved = ui.choice_task(ctx.inst, "tf_q", items)
    ctx.complete_if(solved, "Applied a block's transfer function to different inputs.")


def apply_forward_transfer(ctx: mk.Ctx) -> None:
    ctx.header("➡️", "Apply a Forward Transfer", "You are given what enters each block and the block's GEN and KILL. Compute what leaves it.")
    p = ctx.prog("a13_nested")
    res = mk.rd(p)
    lab = mk.labels(p, MD.RD)
    bs = ("B2", "B3")
    ui.show_source(p.source)
    for b in bs:
        V.gen_kill_lens(ctx.inst, p, res, b, reveal_out=False, name="l" + b)
    ok = ui.fact_table_task(ctx.inst, "fwd", [(b, f"OUT[{b}]") for b in bs], mk.domain(p, MD.RD), {b: res.OUT(b) for b in bs}, labels=lab, principle="OUT = GEN ∪ (IN − KILL): remove the killed definitions from IN, then add GEN.")
    ctx.complete_if(ok, "Applied a forward transfer function.")


def apply_backward_transfer(ctx: mk.Ctx) -> None:
    ctx.header("⬅️", "Apply a Backward Transfer", "Now the other direction. You are given what is needed after each block and the block's USE and DEF. Compute what is needed before it.")
    p = ctx.prog("a13_nested")
    res = mk.lv(p)
    lab = mk.labels(p, MD.LV)
    bs = ("B2", "B3")
    ui.show_source(p.source)
    for b in bs:
        V.gen_kill_lens(ctx.inst, p, res, b, reveal_out=False, name="l" + b)
    ok = ui.fact_table_task(ctx.inst, "bwd", [(b, f"LIVE-IN[{b}]") for b in bs], mk.domain(p, MD.LV), {b: res.IN(b) for b in bs}, labels=lab, principle="IN = USE ∪ (OUT − DEF): remove what the block defines from OUT, then add what it uses.")
    if not ok:
        return
    items = [ui.Item("Which analysis removes the block's own writes from the incoming facts, then adds the block's reads?", ("liveness (backward)", "reaching definitions (forward)"), "liveness (backward)", "A write ends the need for the old value; a read starts a need."),
             ui.Item("Do a forward and a backward transfer have the same shape?", (YES, NO), YES, "Both remove a set and add a set; only what the sets mean and the direction differ.")]
    solved = ui.choice_task(ctx.inst, "bwd_q", items)
    ctx.complete_if(solved, "Applied a backward transfer function.")


def genkill_as_filter(ctx: mk.Ctx) -> None:
    ctx.header("🪣", "GEN/KILL as a Filter", "Think of a block as a filter. For every definition in the program, say what the block does to it: pass it on, remove it, create it, or never see it.")
    p = ctx.prog("a13_arms")
    res, f = mk.rd(p), mk.fx(p)
    b = "B2"
    dom = mk.domain(p, MD.RD)
    lab = mk.labels(p, MD.RD)

    def status(x: str) -> str:
        if x in f.GEN(b):
            return CREATED
        if x in res.IN(b):
            return REMOVED if x in f.KILL(b) else PASS
        return ABSENT
    st.markdown(f"Block {b}: IN = {ui.fmt(res.IN(b))}")
    ui.show_program(p)
    ok = ui.grid_task(ctx.inst, "flt", [(x, lab[x]) for x in dom], [("s", f"What block {b} does to it", (PASS, REMOVED, CREATED, ABSENT))], {(x, "s"): status(x) for x in dom},
                      principle="Created: the block writes it. Removed: it arrives but the block rewrites its variable. Passes: it arrives and survives. Otherwise it never arrives.")
    if not ok:
        return
    labf = mk.label_of(p, MD.RD)
    items = [ui.Item("Which definitions form OUT of the block? (select all)", labf(dom), labf(res.OUT(b)), "Those passed through plus those created.", multi=True),
             ui.Item("Can a definition that was removed ever come back later?", (YES, NO), YES, "Along another path or around a loop it can arrive again.")]
    solved = ui.choice_task(ctx.inst, "flt_q", items)
    ctx.complete_if(solved, "Read a block as a GEN/KILL filter.")


def choose_the_boundary(ctx: mk.Ctx) -> None:
    ctx.header("🚧", "Choose the Boundary Condition", "Facts have to start somewhere. For liveness the question is: what is needed AFTER the program ends? Two assumptions give two answers - predict both for a value nothing reads.")
    p = ctx.prog("a13_final_value")
    d = mk.du(p)
    y = next(x for x in d.defs if d.var(x.var).name == "y")
    e, o = mk.lv(p, MD.BOUNDARY_EMPTY), mk.lv_obs(p)
    ui.show_source(p.source)
    LIVE, DEAD = "LIVE", "DEAD"
    items = [ui.PItem("If NOTHING is needed after the program ends (EMPTY boundary), is y live right after its write?", (LIVE, DEAD), LIVE if y.var in e.after[y.instr] else DEAD),
             ui.PItem("If the program's final variable values are OBSERVABLE (they are part of what the program does), is y live right after its write?", (LIVE, DEAD), LIVE if y.var in o.after[y.instr] else DEAD)]
    solved = ui.prediction_task(ctx.inst, "bd", items, reveal=lambda: (V.live_value_radar(ctx.inst, p, e, name="e"), V.live_value_radar(ctx.inst, p, o, name="o")))
    if not solved:
        return
    items2 = [ui.Item("Which boundary must a compiler use if it must preserve the program's observable behavior, including the final values of variables?", (MD.BOUNDARY_OBSERVABLE, MD.BOUNDARY_EMPTY), MD.BOUNDARY_OBSERVABLE, "If the final value of y can be observed, the write of y is still needed."),
              ui.Item("The boundary fact is part of the analysis problem. If it changes, the analysis result", ("changes (and is a different analysis)", "stays the same", "becomes a runtime value", "is deleted"), "changes (and is a different analysis)", "The start fact flows into everything downstream."),
              ui.Item("For reaching definitions, what is the fact at the entry?", ("the empty set: nothing has been defined yet", "every definition", "the last definition", "undefined"), "the empty set: nothing has been defined yet", "Before the program starts, no write has happened.")]
    solved2 = ui.choice_task(ctx.inst, "bd_q", items2)
    ctx.complete_if(solved2, "Chose a boundary condition from what the program must preserve.")


def initialize_the_analysis(ctx: mk.Ctx) -> None:
    ctx.header("🏁", "Initialize the Analysis", "Before any block is processed, an analysis fixes its starting point. Look at the starting state of a real analysis, then put the initialization steps in order.")
    p = ctx.prog("a13_arms")
    cx = A.make_ctx(p, MD.RD)
    s0 = A.initial_state(cx)
    ui.show_blocks(p)
    st.markdown(f"**Starting state:** every block's IN and OUT = {{ }}; worklist = {' → '.join(s0.pending)}; entry boundary = {ui.fmt(cx.boundary)}")
    items = [("s1", "Decide the direction and the merge operator"), ("s2", "Fix the boundary fact at the entry (or exit)"), ("s3", "Start every other block's facts at the empty set"), ("s4", "Put every block on the worklist"), ("s5", "Process blocks until the worklist is empty")]
    ok = ui.arrange_task(ctx.inst, "init", list(reversed(items)), [k for k, _ in items], hint="First define the problem (direction, operator, boundary), then the starting facts and the worklist, and only then iterate.")
    if not ok:
        return
    items2 = [ui.Item("What are all the other blocks' facts at the very start?", ("the empty set", "all definitions", "the boundary fact", "unknown"), "the empty set", "Nothing has been computed yet."),
              ui.Item("Which blocks are on the worklist at the start?", mk.block_choices(p), tuple(s0.pending), "Every block, so every block is processed at least once.", multi=True),
              ui.Item("In which order are they queued?", ("the order the analysis visits them (entry first for a forward analysis)", "alphabetical", "random", "last block first for a forward analysis"), "the order the analysis visits them (entry first for a forward analysis)", "The order is fixed so that the result is reproducible.")]
    solved = ui.choice_task(ctx.inst, "init_q", items2)
    ctx.complete_if(solved, "Initialized an analysis.")


def predict_one_block(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict One Complete Block", "Predict every set of one block's transfer: what enters, what it kills, what it generates, what leaves. Then compare with the engine.")
    p = ctx.prog("a13_nested")
    res, f = mk.rd(p), mk.fx(p)
    b = "B2"
    dom = mk.domain(p, MD.RD)
    ui.show_source(p.source)
    ui.show_blocks(p)
    items = [ui.PItem(f"IN[{b}] (the union of its predecessors' OUT) is", mk.set_options(res.IN(b), dom), ui.fmt(res.IN(b))),
             ui.PItem(f"KILL[{b}] is", mk.set_options(f.KILL(b), dom), ui.fmt(f.KILL(b))),
             ui.PItem(f"GEN[{b}] is", mk.set_options(f.GEN(b), dom), ui.fmt(f.GEN(b))),
             ui.PItem(f"OUT[{b}] is", mk.set_options(res.OUT(b), dom), ui.fmt(res.OUT(b)))]
    solved = ui.prediction_task(ctx.inst, "blk", items, reveal=lambda: V.gen_kill_lens(ctx.inst, p, res, b, name="lens"))
    ctx.complete_if(solved, "Predicted a complete block transfer.")


def predict_two_blocks(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict a Two-Block Transfer", "Facts leaving one block enter the next. Follow a fact through two blocks and a join.")
    p = ctx.prog("a13_nested")
    res = mk.rd(p)
    dom = mk.domain(p, MD.RD)
    ui.show_blocks(p)
    items = [ui.PItem("OUT[B2] is", mk.set_options(res.OUT("B2"), dom), ui.fmt(res.OUT("B2"))),
             ui.PItem("IN[B4] (the join of B2 and B3) is", mk.set_options(res.IN("B4"), dom), ui.fmt(res.IN("B4"))),
             ui.PItem("OUT[B4] is", mk.set_options(res.OUT("B4"), dom), ui.fmt(res.OUT("B4"))),
             ui.PItem("Does the definition made in B2 survive to OUT[B4]?", (YES, NO), mk.yes_no(any(x in res.OUT("B4") for x in res.OUT("B2") - res.IN("B2"))))]
    solved = ui.prediction_task(ctx.inst, "two", items, reveal=lambda: V.reaching_flow(ctx.inst, p, res, name="flow", explain=False))
    ctx.complete_if(solved, "Followed a transfer through two blocks and a join.")


def spot_the_wrong_transfer(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "Spot the Wrong Transfer", "A submitted analysis was computed with a faulty transfer for one block. For each block you can check: does what leaves it equal the transfer function applied to what entered? Find the block that breaks the rule.")
    p = ctx.prog("a13_arms")
    fb = FL.build(p, MD.RD, FL.EXTRA_KILL) or FL.build(p, MD.RD, FL.MISSING_GEN)
    f = mk.fx(p)
    sub = fb.faulty
    lab = mk.labels(p, MD.RD)
    bad = tuple(b for b in mk.blocks(p) if sub.OUT(b) != f.GEN(b) | (sub.IN(b) - f.KILL(b)))
    ui.show_source(p.source)
    V.program_fact_map(ctx.inst, p, sub, name="sub")
    for b in mk.blocks(p):
        st.caption(f"{b}: GEN {ui.fmt(f.GEN(b))} · KILL {ui.fmt(f.KILL(b))}")
    items = [ui.Item("Which block's OUT is NOT GEN ∪ (IN − KILL) for the block's own GEN, KILL and the IN shown? (select all)", mk.block_choices(p), bad, "Apply the transfer function to each block's IN and compare with its OUT.", multi=True),
             ui.Item("What kind of error is this?", ("a wrong transfer function (GEN or KILL) for a block", "a wrong merge", "a wrong boundary", "a wrong direction"), "a wrong transfer function (GEN or KILL) for a block", "The block's OUT disagrees with its own IN, KILL and GEN.")]
    solved = ui.choice_task(ctx.inst, "wrong", items)
    if not solved:
        return
    ok, fixes = ui.repair_task(ctx.inst, "fix", fb, show=lambda r, v: V.program_fact_map(ctx.inst, p, r, name="fixed"))
    ctx.complete_if(ok, "Found and repaired a wrong transfer function.")
    mk.incident_from_fault(ctx, "cc13_incident_wrong_transfer", "A block's transfer function was wrong", fb, fixes, assumption="A block's GEN and KILL sets are whatever the analyzer says.",
                           takeaway="Check a block's OUT against its own IN, KILL and GEN: the transfer function is derived from the block's instructions, not chosen.")


def build_the_equation(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Build the Complete Analysis Equation", "Verify one complete block calculation end to end, including where its incoming fact comes from, then assemble the equation from the pieces.")
    p = ctx.prog("a13_nested")
    res, f = mk.rd(p), mk.fx(p)
    b = "B3"
    lab = mk.labels(p, MD.RD)
    ui.show_source(p.source)
    ui.show_blocks(p)
    ok = ui.fact_table_task(ctx.inst, "calc", [("in", f"IN[{b}] (from its predecessors)"), ("kill", f"KILL[{b}]"), ("gen", f"GEN[{b}]"), ("out", f"OUT[{b}]")], mk.domain(p, MD.RD),
                            {"in": res.IN(b), "kill": f.KILL(b), "gen": f.GEN(b), "out": res.OUT(b)}, labels=lab, check_label="Check the whole calculation",
                            principle="IN is the union of the predecessors' OUT; KILL is the other definitions of the variables the block writes; GEN the last of its own; OUT = GEN ∪ (IN − KILL).")
    if not ok:
        return
    steps = [("e1", "IN[B] = the merge (union) of the OUT facts of B's predecessors"), ("e2", "Remove KILL[B] from IN[B]"), ("e3", "Add GEN[B]"), ("e4", "The result is OUT[B], which successors merge")]
    st.markdown("**Put the calculation in the order it is carried out**")
    ok2 = ui.arrange_task(ctx.inst, "order", list(reversed(steps)), [k for k, _ in steps], hint="Facts first arrive (merge), are filtered (KILL), enriched (GEN) and then leave.")
    if not ok2:
        return
    st.code(chr(10).join(MD.EQUATION[MD.RD]) + chr(10) + chr(10).join(MD.EQUATION[MD.LV]), language=None)
    items = [ui.Item("Which equations change when the direction changes from forward to backward?", ("which neighbours are merged and which side is the result", "the use of sets", "nothing", "the number of blocks"), "which neighbours are merged and which side is the result", "Forward merges predecessors' OUT into IN; backward merges successors' IN into OUT."),
             ui.Item("Does a complete analysis need the boundary fact?", (YES, NO), YES, "Without a starting fact the entry (or exit) has no IN (or OUT)."),
             ui.Item("Is an analysis finished after one block is computed?", (NO, YES), NO, "Every block's facts must be consistent with the others'.")]
    solved = ui.choice_task(ctx.inst, "eq_q", items)
    ctx.complete_if(solved, "Built and verified one complete block transfer calculation.")
    mk.save_to_forge(ctx, principles=(("BOUNDARY_AND_DIRECTION", "An analysis is defined by its direction, merge, transfer function and boundary fact; liveness for a compiler that preserves observable behavior starts from the observable final state."),), model=True)


MODES = {"forward_or_backward": forward_or_backward, "block_changes_facts": block_changes_facts, "meet_transfer_function": meet_transfer_function, "apply_forward_transfer": apply_forward_transfer,
         "apply_backward_transfer": apply_backward_transfer, "genkill_as_filter": genkill_as_filter, "choose_the_boundary": choose_the_boundary, "initialize_the_analysis": initialize_the_analysis,
         "predict_one_block": predict_one_block, "predict_two_blocks": predict_two_blocks, "spot_the_wrong_transfer": spot_the_wrong_transfer, "build_the_equation": build_the_equation}
render, is_complete = mk.component(NAMESPACE, MODES)
