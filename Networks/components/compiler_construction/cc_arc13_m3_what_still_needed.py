"""Mission 13.3 "What Will the Program Still Need?": liveness.

Stage modes (config["mode"]):

    future_matters 13.3.1       find_a_use 13.3.2           walk_backward 13.3.3        live_or_dead 13.3.4
    build_use 13.3.5            build_def 13.3.6            predict_live_out 13.3.7     predict_live_in 13.3.8
    definition_becomes_dead 13.3.9   add_a_new_use 13.3.10  liveness_expands 13.3.11    write_the_equation 13.3.12

Guided backward reasoning. The learner asks the forward-looking question (what might still be read?), finds uses, walks backward, classifies values as live or dead, builds USE and DEF, predicts
LIVE-OUT and LIVE-IN, watches a definition become dead when both paths overwrite it, adds a hypothetical use and watches liveness expand (and the old analysis go stale), and verifies a complete
liveness analysis. In this mission nothing is assumed to be needed once the program ends (the EMPTY boundary); the boundary itself is the subject of Mission 13.5.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_mission_kit as mk
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V

NAMESPACE = "cc_arc13_m3"
YES, NO = mk.YES, mk.NO
LIVE, DEAD = "LIVE (may still be needed)", "DEAD (never needed again)"


def future_matters(ctx: mk.Ctx) -> None:
    ctx.header("⏭️", "The Future Matters", "Reaching definitions looked at the past: where could a value have come from? A second question looks at the future: after this point, might the program still need this value?")
    p = ctx.prog("a13_chain")
    d, res = mk.du(p), mk.lv(p)
    lab = mk.labels(p, MD.LV)
    ui.show_source(p.source)
    ui.show_program(p)
    w = [x for x in d.defs]
    i0, i2 = w[0].instr, w[2].instr
    items = [ui.Item(f"Right after the write at instruction {i0} (the variable a), which variables might still be needed? (select all)", tuple(lab[x] for x in mk.domain(p, MD.LV)), tuple(lab[x] for x in sorted(res.after[i0])),
                     "A variable is needed if something later reads it before writing it again.", multi=True),
             ui.Item("Is c needed after its own write?", (YES, NO), mk.yes_no(w[2].var in res.after[i2]), "Look for a later read of c."),
             ui.Item(f"Is a needed after instruction {i2}?", (NO, YES), mk.yes_no(w[0].var in res.after[i2]), "Nothing after that point reads a."),
             ui.Item("To find what is needed later, in which direction do you read the program?", ("from the end toward the start", "from the start toward the end", "from the middle outward", "in any order"), "from the end toward the start", "A need comes from a read that lies ahead, so you start at the reads and look back.")]
    solved = ui.choice_task(ctx.inst, "future", items)
    ctx.complete_if(solved, "Asked what a program will still need.")


def find_a_use(ctx: mk.Ctx) -> None:
    ctx.header("🔦", "Find a Use", "A need starts at a USE: an instruction that reads a variable. Find them, variable by variable.")
    p = ctx.prog("a13_use_arms")
    d = mk.du(p)
    ui.show_source(p.source)
    ui.show_program(p)
    opts = tuple(str(i) for i, x in enumerate(p.instructions) if x.kind == "READ")
    labels = {o: f"{o}: {p.instructions[int(o)].text()}" for o in opts}
    a, b = mk.var_of(p, "a"), mk.var_of(p, "b")
    ok = ui.fact_table_task(ctx.inst, "uses", [("a", "Reads of the variable a"), ("b", "Reads of the variable b")], opts, {"a": frozenset(str(u.instr) for u in d.uses if u.var == a), "b": frozenset(str(u.instr) for u in d.uses if u.var == b)},
                            labels=labels, principle="A use is a READ of the variable. Check the symbol id in each READ against the variable.")
    if not ok:
        return
    items = [ui.Item("In which block is a read?", mk.block_choices(p), next(u.block for u in d.uses if u.var == a), "Find the READ of a and read its block."),
             ui.Item("Does a use of a in one arm make a needed in the OTHER arm?", (NO, YES), NO, "The other arm never reads it."),
             ui.Item("What does a use create?", ("a need for the value before the use", "a new value", "a new block", "a faster program"), "a need for the value before the use", "A read needs the value that is there when it runs.")]
    solved = ui.choice_task(ctx.inst, "uses_q", items)
    ctx.complete_if(solved, "Found the uses that create needs.")


def walk_backward(ctx: mk.Ctx) -> None:
    ctx.header("⏪", "Walk Backward", "Information about the future flows from the uses back toward the start. Visit the blocks in the order a backward analysis would: begin where nothing follows.")
    p = ctx.prog("a13_use_arms")
    ctx0 = A.make_ctx(p, MD.LV, boundary=mk.EMPTY)
    ui.show_blocks(p)
    items = [(b, b) for b in sorted(mk.blocks(p), reverse=False)]
    ok = ui.arrange_task(ctx.inst, "order", items, list(ctx0.order), hint="A block's need depends on what comes after it, so process the blocks that follow before the blocks that lead to them.")
    if not ok:
        return
    V.direction_compass(ctx.inst, p, MD.LV, name="compass")
    res = mk.lv(p)
    lab = mk.labels(p, MD.LV)
    dom = mk.domain(p, MD.LV)
    items2 = [ui.Item("Going backward, when you reach block B1 you carry in what block B3 needs. What is that (OUT of B1)?", mk.set_options(res.OUT("B1"), dom), mk.set_text(res.OUT("B1")), "B1's only successor is B3; its LIVE-IN is what B1 must be given."),
              ui.Item("Information in a backward analysis flows toward a block's", ("predecessors", "successors", "children", "callers"), "predecessors", "Needs travel against the direction of execution."),
              ui.Item("Which block is processed first?", mk.block_choices(p), ctx0.order[0], "The one with no successor: nothing after it can need anything (here).")]
    solved = ui.choice_task(ctx.inst, "walk_q", items2)
    ctx.complete_if(solved, "Walked the graph backward.")


def live_or_dead(ctx: mk.Ctx) -> None:
    ctx.header("💡", "Live or Dead?", "A variable is LIVE at a point if some path from it reads the variable before writing it again; otherwise it is DEAD there. Decide for each variable and point.")
    p = ctx.prog("a13_dead_store")
    d, res = mk.du(p), mk.lv(p)
    ui.show_source(p.source)
    ui.show_program(p)
    pts = [(x.instr, x.var) for x in d.defs]
    rows = [(f"{i}:{v}", f"{d.label(v)} right AFTER instruction {i}") for i, v in pts]
    truth = {(f"{i}:{v}", "s"): (LIVE if v in res.after[i] else DEAD) for i, v in pts}
    ok = ui.grid_task(ctx.inst, "ld", rows, [("s", "Status", (LIVE, DEAD))], truth, principle="Follow every path from the point to the end: live if some path reads the variable before any write of it; dead if every path writes it first (or never reads it).")
    if not ok:
        return
    first = d.defs[0]
    items = [ui.Item(f"{d.label(first.var)} is written at instruction {first.instr}. Why is it dead right after?", ("both arms write it again before it is read", "it is never read anywhere", "it is read immediately", "the write is wrong"), "both arms write it again before it is read", "Check what each path does to x before the final read."),
             ui.Item("Can a variable be live at one point and dead at another?", (YES, NO), YES, "Liveness depends on the point: what lies ahead of it."),
             ui.Item("Is a dead value always an instruction that can be deleted?", (NO, YES), NO, "Dead means no later READ needs it. Whether deleting the write is safe also depends on what else the instruction does and on what is observable at the end of the program (Mission 13.7).")]
    solved = ui.choice_task(ctx.inst, "ld_q", items)
    ctx.complete_if(solved, "Classified values as live or dead.")


def build_use(ctx: mk.Ctx) -> None:
    ctx.header("📥", "Build USE", "To compute liveness for whole blocks, summarize each block. USE of a block is the set of variables it reads BEFORE writing them: the block needs them from outside.")
    p = ctx.prog("a13_use_arms")
    g, f = mk.graph(p), mk.fx(p)
    lab = mk.labels(p, MD.LV)
    ui.show_source(p.source)
    ui.show_program(p)
    ok = ui.fact_table_task(ctx.inst, "use", [(b, f"USE[{b}]") for b in g.blocks], mk.domain(p, MD.LV), {b: f.USE(b) for b in g.blocks}, labels=lab, check_label="Check my USE sets",
                            principle="USE[B] holds the variables read in B before any write of them in B - what B needs to be given from earlier.")
    if not ok:
        return
    q = ctx.prog("a13_redefine")
    qf = mk.fx(q)
    items = [ui.Item("In `int x = 1; x = 2; print(x);` (one block) how many variables are in USE?", mk.numeric_options(len(qf.USE("B0")), 1, 2, 3), str(len(qf.USE("B0"))), "x is written before it is read inside the block, so the block needs nothing from outside."),
             ui.Item("If a block reads x and then writes x, is x in USE?", (YES, NO), YES, "The read happens first, with the value from before the block."),
             ui.Item("If a block writes x and then reads x, is x in USE?", (NO, YES), NO, "The read sees the block's own write.")]
    solved = ui.choice_task(ctx.inst, "use_q", items)
    ctx.complete_if(solved, "Built USE sets (the upward-exposed reads).")


def build_def(ctx: mk.Ctx) -> None:
    ctx.header("📤", "Build DEF", "DEF of a block is the set of variables the block writes. A write STOPS an earlier value of that variable from being needed beyond it.")
    p = ctx.prog("a13_else_use")
    g, f = mk.graph(p), mk.fx(p)
    lab = mk.labels(p, MD.LV)
    ui.show_source(p.source)
    ui.show_program(p)
    ok = ui.fact_table_task(ctx.inst, "def", [(b, f"DEF[{b}]") for b in g.blocks], mk.domain(p, MD.LV), {b: f.DEF(b) for b in g.blocks}, labels=lab, check_label="Check my DEF sets",
                            principle="DEF[B] holds every variable that B writes, wherever in the block the write happens.")
    if not ok:
        return
    items = [ui.Item("Which variable written in the if-body stops the earlier value of x from being needed on that path?", tuple(lab[x] for x in mk.domain(p, MD.LV)), lab[mk.var_of(p, "x")], "The if-body writes x before anything reads it."),
             ui.Item("Does DEF remove a variable from the program?", (NO, YES), NO, "It only ends the need for the OLD value."),
             ui.Item("Is DEF the same as GEN from reaching definitions?", (NO, YES), NO, "GEN names definitions (writes); DEF names the variables written.")]
    solved = ui.choice_task(ctx.inst, "def_q", items)
    ctx.complete_if(solved, "Built DEF sets.")


def predict_live_out(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict LIVE-OUT", "LIVE-OUT of a block is what its successors still need: the merge of their LIVE-IN sets. Predict it for three blocks, then see the real result.")
    p = ctx.prog("a13_nested")
    res = mk.lv(p)
    dom = mk.domain(p, MD.LV)
    bs = ("B0", "B1", "B5")
    ui.show_source(p.source)
    ui.show_blocks(p)
    items = [ui.PItem(f"LIVE-OUT[{b}] is", mk.set_options(res.OUT(b), dom), mk.set_text(res.OUT(b))) for b in bs]
    solved = ui.prediction_task(ctx.inst, "out", items, reveal=lambda: V.merge_junction_view(ctx.inst, p, res, "B1", name="mj"))
    ctx.complete_if(solved, "Predicted LIVE-OUT from the successors.")


def predict_live_in(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict LIVE-IN", "LIVE-IN of a block is USE plus whatever the block passes through unchanged: LIVE-OUT minus the variables it writes. Predict it, then compare.")
    p = ctx.prog("a13_nested")
    res = mk.lv(p)
    dom = mk.domain(p, MD.LV)
    bs = ("B2", "B3", "B1")
    ui.show_source(p.source)
    ui.show_blocks(p)
    items = [ui.PItem(f"LIVE-IN[{b}] is", mk.set_options(res.IN(b), dom), mk.set_text(res.IN(b))) for b in bs]
    solved = ui.prediction_task(ctx.inst, "in", items, reveal=lambda: V.gen_kill_lens(ctx.inst, p, res, "B2", name="lens"))
    ctx.complete_if(solved, "Predicted LIVE-IN from USE, DEF and LIVE-OUT.")


def definition_becomes_dead(ctx: mk.Ctx) -> None:
    ctx.header("💀", "Watch a Definition Become Dead", "The same first write of x is needed in one program and not needed in another. Predict both, then see what the paths do.")
    a, b = ctx.prog("a13_live_store"), ctx.prog("a13_dead_store")
    da, db = mk.du(a), mk.du(b)
    fa = next(x for x in da.defs if da.var(x.var).name == "x")
    fb = next(x for x in db.defs if db.var(x.var).name == "x")
    ra, rb = mk.lv(a), mk.lv(b)
    ui.show_source(a.source, "PROGRAM 1")
    ui.show_source(b.source, "PROGRAM 2")
    items = [ui.PItem("In program 1, is x LIVE right after the FIRST write of x?", (LIVE, DEAD), LIVE if fa.var in ra.after[fa.instr] else DEAD),
             ui.PItem("In program 2, is x LIVE right after the FIRST write of x?", (LIVE, DEAD), LIVE if fb.var in rb.after[fb.instr] else DEAD)]
    solved = ui.prediction_task(ctx.inst, "dead", items, reveal=lambda: V.live_value_radar(ctx.inst, b, rb, name="radar"))
    if not solved:
        return
    items2 = [ui.Item("What makes the first write dead in program 2?", ("every path writes x again before any read", "no path reads x", "the write is unreachable", "x is never printed"), "every path writes x again before any read", "In program 1 one path skips the new write and reads the first one."),
              ui.Item("How many paths must keep a value alive for it to be live?", ("at least one", "all of them", "exactly one", "none"), "at least one", "Liveness is a may-fact: one reading path is enough.")]
    solved2 = ui.choice_task(ctx.inst, "dead_q", items2)
    ctx.complete_if(solved2, "Saw a definition become dead when every path overwrites it.")


def add_a_new_use(ctx: mk.Ctx) -> None:
    ctx.header("➕", "Add a New Use", "This is a hypothetical edit in a private copy. Insert a read of a variable so that the FIRST write of x becomes needed again. The old analysis will no longer describe the new program.")
    p = ctx.prog("a13_dead_store")
    d = mk.du(p)
    first_x = lambda prog: next(x for x in mk.du(prog).defs if mk.du(prog).var(x.var).name == "x")  # noqa: E731
    syms = tuple((v.vid, v.name) for v in d.vars)
    res0 = mk.lv(p)

    def goal(orig, edited):
        fx_ = first_x(edited)
        return fx_.var in mk.lv(edited).after[fx_.instr]

    def show(orig, edited):
        ui.show_program(edited, "The hypothetical program")
        e_res = mk.lv(edited)
        fr = A.freshness(A.record_of(res0), edited, MD.LV, MD.VARS_SYMBOLS) if edited is not orig else MD.CURRENT
        st.markdown(f"**The analysis of the ORIGINAL program is {fr} for this program**" + (" - it must be computed again." if fr != MD.CURRENT else "."))
        if edited is not orig:
            V.live_value_radar(ctx.inst, edited, e_res, name="r2")

    ok, edited = ui.use_edit_task(ctx.inst, "uses", p, goal, goal_text="make x LIVE right after its first write", symbols=syms, show=show)
    if not ok:
        return
    ui.show_source(p.source)
    items = [ui.Item("After your edit, is x LIVE right after its first write?", (YES, NO), mk.yes_no(goal(p, edited)), "Your inserted read can be reached from that write with no new write of x in between."),
             ui.Item("Is the analysis of the original program still valid for the edited program?", (NO, YES), NO, "The program changed, so its fingerprint changed: the old result is STALE."),
             ui.Item("What must be done before trusting liveness facts for the edited program?", ("compute the analysis again", "reuse the old result", "run the program once", "nothing"), "compute the analysis again", "A result is current only for the exact program it was computed for.")]
    solved = ui.choice_task(ctx.inst, "uses_q", items)
    ctx.complete_if(solved, "Added a use, saw the old analysis go stale and the new one recompute.")


def liveness_expands(ctx: mk.Ctx) -> None:
    ctx.header("📈", "Watch Liveness Expand", "A single new use can make a variable live over a long stretch of the program, all the way back to its definition. Predict how far.")
    p = ctx.prog("a13_chain")
    d = mk.du(p)
    a = d.defs[0].var
    reads = [i for i, x in enumerate(p.instructions) if x.kind == "PRINT"]
    edited = ui.fold_use_edits(p, [(reads[0], a)])
    r0, r1 = mk.lv(p), mk.lv(edited)
    n0 = sum(1 for i in range(len(p)) if a in r0.after[i])
    n1 = sum(1 for i in range(len(edited)) if a in r1.after[i])
    ui.show_program(p, "Original")
    ui.show_program(edited, "With one more read of a just before the print")
    items = [ui.PItem("In the ORIGINAL program, after how many instructions is a live?", mk.numeric_options(n0, 0, 1, 2, 5), str(n0)),
             ui.PItem("With the extra read, after how many instructions is a live?", mk.numeric_options(n1, n0, n0 + 2, 9, 12), str(n1)),
             ui.PItem("Does the extra read change whether the FIRST write of a is needed?", (NO, YES), NO)]
    solved = ui.prediction_task(ctx.inst, "exp", items, reveal=lambda: V.live_value_radar(ctx.inst, edited, r1, name="radar"))
    if solved:
        items2 = [ui.Item("Why does the live range of a grow back toward its write?", ("every point between the write and the new read can reach the read without rewriting a", "the new read changes the old reads", "variables live longer when printed", "liveness is random"), "every point between the write and the new read can reach the read without rewriting a", "Liveness walks backward from the use until a write of the variable stops it."),
                  ui.Item("What stops the live range going back further?", ("a write of the variable", "the start of a block", "another variable", "a print"), "a write of the variable", "Before its definition there is no value to need.")]
        solved = ui.choice_task(ctx.inst, "exp_q", items2)
    ctx.complete_if(solved, "Watched a new use expand a live range.")


def write_the_equation(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Write the Liveness Equation", "Complete the liveness analysis of a whole program, block by block, from the last block backward. Then the pattern gets a name.")
    p = ctx.prog("a13_nested")
    res, g = mk.lv(p), mk.graph(p)
    lab = mk.labels(p, MD.LV)
    ui.show_source(p.source)
    ui.show_blocks(p)
    ok = ui.fact_table_task(ctx.inst, "all", [(b, f"LIVE-IN[{b}]") for b in reversed(g.blocks)], mk.domain(p, MD.LV), {b: res.IN(b) for b in g.blocks}, labels=lab, check_label="Check the whole analysis",
                            principle="From the last block backward: OUT is the union of the successors' IN; IN is USE plus (OUT minus DEF). Here nothing is needed after the exit.")
    if not ok:
        return
    st.markdown("**The pattern you applied, written down**")
    st.code(chr(10).join(MD.EQUATION[MD.LV]) + chr(10) + "boundary: OUT[exit] = { }  (assumed here: nothing is needed after the program ends)", language=None)
    items = [ui.Item("Complete: IN[B] = USE[B] ∪ (OUT[B] − ?)", ("DEF[B]", "USE[B]", "IN[B]", "KILL[B]"), "DEF[B]", "A write ends the need for the old value."),
             ui.Item("Complete: OUT[B] = the ? of the IN sets of B's successors", ("union", "intersection", "difference", "count"), "union", "Needed on at least one path means needed."),
             ui.Item("Which way does this analysis flow?", ("backward: from successors to predecessors", "forward: from predecessors to successors"), "backward: from successors to predecessors", "Needs come from later reads."),
             ui.Item("Does 'live' mean the value was already used?", (NO, YES), NO, "Live means it MAY be needed in the future.")]
    solved = ui.choice_task(ctx.inst, "eq", items)
    ctx.complete_if(solved, "Performed a complete backward liveness analysis.")
    mk.save_to_forge(ctx, principles=(("LIVENESS_EQUATION", "Liveness is a backward may-analysis: IN = USE ∪ (OUT − DEF), OUT = the union of the successors' IN."),), model=True, verified=("cc13_lv_nested", p, res))


MODES = {"future_matters": future_matters, "find_a_use": find_a_use, "walk_backward": walk_backward, "live_or_dead": live_or_dead, "build_use": build_use, "build_def": build_def,
         "predict_live_out": predict_live_out, "predict_live_in": predict_live_in, "definition_becomes_dead": definition_becomes_dead, "add_a_new_use": add_a_new_use,
         "liveness_expands": liveness_expands, "write_the_equation": write_the_equation}
render, is_complete = mk.component(NAMESPACE, MODES)
