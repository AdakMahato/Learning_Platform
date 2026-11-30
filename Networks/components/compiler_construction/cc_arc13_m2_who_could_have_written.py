"""Mission 13.2 "Who Could Have Written This?": reaching definitions.

Stage modes (config["mode"]):

    meet_definition_ids 13.2.1      one_definition_reaches 13.2.2   two_paths_two_definitions 13.2.3   reaching_set 13.2.4
    build_gen 13.2.5                build_kill 13.2.6               predict_out 13.2.7                 merge_incoming 13.2.8
    follow_across_blocks 13.2.9     find_reaching_definition 13.2.10  catch_missing_kill 13.2.11       write_the_equation 13.2.12

Guided set construction. The learner names definitions, builds reaching sets point by point, derives GEN and KILL for blocks, predicts OUT, merges at a join, follows a definition across blocks, finds the
reaching definitions of uses, catches a missing KILL in a submitted analysis and finally constructs and verifies a complete reaching-definitions analysis. The equation arrives after the construction.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_mission_kit as mk
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V

NAMESPACE = "cc_arc13_m2"
YES, NO = mk.YES, mk.NO


def meet_definition_ids(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Meet Definition IDs", "To talk about WHICH write supplied a value, every definition gets an id: D1, D2, ... in program order. The id names the write itself, not the value it stores.")
    p = ctx.prog("a13_arms")
    d = mk.du(p)
    ui.show_source(p.source)
    V.defuse_ledger(ctx.inst, p, name="ledger")
    xs = mk.defs_of_name(p, "x")
    lab = mk.label_of(p, MD.RD)
    items = [ui.Item("Which id does the LAST definition in the program get?", tuple(x.did for x in d.defs), d.defs[-1].did, "Ids are numbered in instruction order, so the last write has the largest number."),
             ui.Item("How many definitions of the variable x are there?", mk.numeric_options(len(xs), 1, 2, 5), str(len(xs)), "Count the WRITEs to x in the ledger."),
             ui.Item("Which definitions are definitions of x? (select all)", lab(tuple(x.did for x in d.defs)), lab(xs), "Look at the variable named in each row of the ledger.", multi=True),
             ui.Item("Does the id D3 say what number was stored?", (NO, YES), NO, "An id names a write; the number it stores is a separate matter.")]
    solved = ui.choice_task(ctx.inst, "ids", items)
    ctx.complete_if(solved, "Named the definitions.")


def one_definition_reaches(ctx: mk.Ctx) -> None:
    ctx.header("➡️", "One Definition Reaches a Use", "A definition REACHES a point if some path carries it there without another write of the same variable in between. Start with the simplest case: one path.")
    p = ctx.prog("a13_redefine")
    d, res = mk.du(p), mk.rd(p)
    ud = A.use_def_chains(p, res)
    u = d.uses[0]
    lab = mk.label_of(p, MD.RD)
    ui.show_source(p.source)
    V.defuse_ledger(ctx.inst, p, name="ledger")
    items = [ui.Item("Which definitions of x reach the print? (select all)", lab(mk.defs_of_name(p, "x")), lab(ud[u.uid]), "A write is overwritten by the next write of the same variable on the same path.", multi=True),
             ui.Item(f"Does {d.defs[0].did} (the first write) reach the print?", (NO, YES), mk.yes_no(d.defs[0].did in ud[u.uid]), "Something rewrites x before the print."),
             ui.Item("What happened to the first definition?", ("the second write replaced it before the read", "it was never executed", "the print read it", "it reached but was ignored"), "the second write replaced it before the read", "Two writes of x in a row: only the last one is still there when the read happens."),
             ui.Item("How many definitions reach the print?", mk.numeric_options(len(ud[u.uid]), 0, 2, 3), str(len(ud[u.uid])), "Count the definitions you selected.")]
    solved = ui.choice_task(ctx.inst, "one", items)
    if solved:
        V.reaching_flow(ctx.inst, p, res, name="flow")
    ctx.complete_if(solved, "Found the one definition that reaches a use.")


def two_paths_two_definitions(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Two Paths, Two Definitions", "When the program branches, a read can be reached by different definitions along different paths. The analysis keeps every one that is possible.")
    p = ctx.prog("a13_branch")
    d, res = mk.du(p), mk.rd(p)
    ud = A.use_def_chains(p, res)
    xv = mk.var_of(p, "x")
    u = next(u for u in d.uses if u.var == xv)
    ui.show_source(p.source)
    ui.show_program(p)
    xs = mk.defs_of_name(p, "x")
    lab = mk.label_of(p, MD.RD)
    items = [ui.Item("Which definitions of x may reach the final read? (select all)", lab(xs), lab(ud[u.uid]), "One path goes through the if-body, the other skips it.", multi=True),
             ui.Item("How many definitions may reach it?", mk.numeric_options(len(ud[u.uid]), 1, 2, 3), str(len(ud[u.uid])), "Count them."),
             ui.Item("The condition is true on this program's run. Does that remove a definition from the analysis's answer?", (NO, YES), NO, "The analysis does not choose a path; the graph still has both."),
             ui.Item("The set of definitions that may reach a point is a statement about", ("all the paths that lead there", "the path of the last run", "the instruction count", "the machine's output"), "all the paths that lead there", "A union over every incoming path.")]
    solved = ui.choice_task(ctx.inst, "two", items)
    ctx.complete_if(solved, "Kept both definitions across a branch.")


def reaching_set(ctx: mk.Ctx) -> None:
    ctx.header("🗂️", "The Reaching-Definitions Set", "Now name the set. At any point of the program, the set of definitions that may reach it is that point's REACHING-DEFINITIONS SET. Build it at three places.")
    p = ctx.prog("a13_branch")
    res = mk.rd(p)
    ui.show_program(p)
    pts = [4, 10, 12]
    lab = mk.labels(p, MD.RD)
    rows = [(str(i), f"Reaching set just BEFORE instruction {i}: {p.instructions[i].text()}") for i in pts]
    ok = ui.fact_table_task(ctx.inst, "sets", rows, mk.domain(p, MD.RD), {str(i): res.before[i] for i in pts}, labels=lab, check_label="Check my reaching sets",
                            principle="Walk forward from the entry along every path that reaches the point; keep a definition unless a later write of its variable replaces it on that path.")
    if not ok:
        return
    items = [ui.Item("What is the name of the set you just built at each point?", ("the reaching-definitions set", "the live set", "the GEN set", "the trace"), "the reaching-definitions set", "It is the set of definitions that reach that point."),
             ui.Item("Is the reaching set before the first instruction of the program empty?", (YES, NO), mk.yes_no(not res.before[0]), "Nothing has been written before the program starts."),
             ui.Item("Does the set change from one point to the next?", (YES, NO), YES, "Passing a write adds one definition and removes the others of the same variable.")]
    solved = ui.choice_task(ctx.inst, "sets_q", items)
    ctx.complete_if(solved, "Built reaching-definition sets at program points.")


def build_gen(ctx: mk.Ctx) -> None:
    ctx.header("➕", "Build GEN", "To compute facts for whole blocks, summarize what each block does. GEN of a block is the set of definitions the block creates that are still there at its end.")
    p = ctx.prog("a13_arms")
    g, f = mk.graph(p), mk.fx(p)
    lab = mk.labels(p, MD.RD)
    ui.show_source(p.source)
    ui.show_program(p)
    ok = ui.fact_table_task(ctx.inst, "gen", [(b, f"GEN[{b}]") for b in g.blocks], mk.domain(p, MD.RD), {b: f.GEN(b) for b in g.blocks}, labels=lab, check_label="Check my GEN sets",
                            principle="GEN[B] holds the definitions made in B that survive to the end of B: if B writes the same variable twice, only the last write counts.")
    if not ok:
        return
    q = ctx.prog("a13_redefine")
    qf = mk.fx(q)
    qlab = mk.label_of(q, MD.RD)
    items = [ui.Item("In `int x = 1; x = 2; print(x);` (one block) which definitions are in GEN?", qlab(mk.domain(q, MD.RD)), qlab(qf.GEN("B0")), "Both writes happen in the block, but the second replaces the first before the block ends.", multi=True),
             ui.Item("Does a block that never writes anything have an empty GEN?", (YES, NO), YES, "GEN lists definitions the block creates."),
             ui.Item("Does GEN depend on which blocks come before this one?", (NO, YES), NO, "GEN looks only inside the block.")]
    solved = ui.choice_task(ctx.inst, "gen_q", items)
    ctx.complete_if(solved, "Built GEN sets from the blocks themselves.")


def build_kill(ctx: mk.Ctx) -> None:
    ctx.header("➖", "Build KILL", "A block that writes x also removes every OTHER definition of x from the flow: the new write replaces them. KILL of a block is that set of replaced definitions.")
    p = ctx.prog("a13_arms")
    g, f = mk.graph(p), mk.fx(p)
    lab = mk.labels(p, MD.RD)
    ui.show_source(p.source)
    ui.show_program(p)
    ok = ui.fact_table_task(ctx.inst, "kill", [(b, f"KILL[{b}]") for b in g.blocks], mk.domain(p, MD.RD), {b: f.KILL(b) for b in g.blocks}, labels=lab, check_label="Check my KILL sets",
                            principle="KILL[B] holds every OTHER definition, anywhere in the program, of a variable that B defines. It does not include B's own definitions.")
    if not ok:
        return
    items = [ui.Item("Does KILL make a variable disappear from the program?", (NO, YES), NO, "It removes OTHER definitions of the variable from the flow; the variable and its new definition remain."),
             ui.Item("Does a block's own definition belong to its own KILL set?", (NO, YES), NO, "It is in GEN; KILL holds the others."),
             ui.Item("Does a block that writes no variable kill anything?", (NO, YES), NO, "Nothing is replaced, so KILL is empty."),
             ui.Item("What decides whether a block's KILL contains D2?", ("whether the block writes the same variable D2 defines", "whether the block comes after D2", "whether D2 is used", "the block's size"), "whether the block writes the same variable D2 defines", "Replacing is per variable.")]
    solved = ui.choice_task(ctx.inst, "kill_q", items)
    ctx.complete_if(solved, "Built KILL sets from the blocks themselves.")


def predict_out(ctx: mk.Ctx) -> None:
    ctx.header("🔮", "Predict the OUT Set", "A block receives the definitions that reach its start (IN), removes what it KILLS and adds what it GENERATES. Predict what leaves each block (OUT), then see the real result.")
    p = ctx.prog("a13_arms")
    res, g = mk.rd(p), mk.graph(p)
    dom = mk.domain(p, MD.RD)
    bs = ("B0", "B1", "B2")
    items = [ui.PItem(f"OUT[{b}] is", mk.set_options(res.OUT(b), dom), mk.set_text(res.OUT(b))) for b in bs]
    ui.show_program(p)
    ui.show_blocks(p)
    solved = ui.prediction_task(ctx.inst, "out", items, reveal=lambda: V.gen_kill_lens(ctx.inst, p, res, "B1", name="lens"))
    ctx.complete_if(solved, "Predicted OUT from IN, KILL and GEN.")


def merge_incoming(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Merge Incoming Definitions", "Block B3 can be entered from two places. A definition reaches its start if it arrives along EITHER edge. Build the merged set from the two incoming facts.")
    p = ctx.prog("a13_arms")
    res = mk.rd(p)
    lab = mk.labels(p, MD.RD)
    ui.show_source(p.source)
    V.merge_junction_view(ctx.inst, p, res, "B3", reveal=False, name="mj")
    ok = ui.fact_table_task(ctx.inst, "merge", [("B3", "IN[B3] - the merged set")], mk.domain(p, MD.RD), {"B3": res.IN("B3")}, labels=lab, check_label="Check the merge",
                            principle="IN[B] is the union of the OUT sets of all predecessors: keep a definition if it appears in at least one of them.")
    if not ok:
        return
    V.merge_junction_view(ctx.inst, p, res, "B3", name="mj2")
    items = [ui.Item("Which operator combined the incoming facts?", ("union (a definition arrives on at least one path)", "intersection (it arrives on every path)", "difference", "concatenation"), "union (a definition arrives on at least one path)", "A definition reaches if it can arrive by SOME path."),
             ui.Item("Does the first write of x (D2) reach B3?", (NO, YES), mk.yes_no("D2" in res.IN("B3")), "Both arms replace x before the join."),
             ui.Item("Was a definition that arrives along only ONE edge kept?", (YES, NO), YES, "One edge is enough for a 'may' fact.")]
    solved = ui.choice_task(ctx.inst, "merge_q", items)
    ctx.complete_if(solved, "Merged the facts arriving at a join.")


def follow_across_blocks(ctx: mk.Ctx) -> None:
    ctx.header("🧵", "Follow Definitions Across Blocks", "Pick one definition and follow it: it enters a block, may survive it and leaves toward the next blocks. Find every block where one definition is present.")
    p = ctx.prog("a13_nested")
    d, res, g = mk.du(p), mk.rd(p), mk.graph(p)
    tgt = d.defs[3]
    ui.show_source(p.source)
    ui.show_blocks(p)
    st.markdown(f"Follow **{d.def_label(tgt.did)}**.")
    ok = ui.fact_table_task(ctx.inst, "follow", [("in", f"Blocks whose IN contains {tgt.did}"), ("out", f"Blocks whose OUT contains {tgt.did}")], g.blocks,
                            {"in": frozenset(b for b in g.blocks if tgt.did in res.IN(b)), "out": frozenset(b for b in g.blocks if tgt.did in res.OUT(b))},
                            principle="A definition is in OUT of the block that generates it, and in IN of every block it can be carried to along the edges - until a write of the same variable replaces it.")
    if not ok:
        return
    V.reaching_flow(ctx.inst, p, res, name="flow", key_extra="f")
    items = [ui.Item(f"In which block is {tgt.did} generated?", g.blocks, tgt.block, "It is the block that contains the write."),
             ui.Item(f"Is {tgt.did} in IN of the block that generates it?", (NO, YES), mk.yes_no(tgt.did in res.IN(tgt.block)), "Nothing carries it there before it exists on a path that reaches the block."),
             ui.Item("What decides how far a definition travels?", ("the edges, until a later write of its variable replaces it", "the instruction count", "its id number", "the block's name"), "the edges, until a later write of its variable replaces it", "Facts travel along edges and are removed by KILL.")]
    solved = ui.choice_task(ctx.inst, "follow_q", items)
    ctx.complete_if(solved, "Followed a definition across blocks.")


def find_reaching_definition(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "Find the Reaching Definition", "Use what you can now compute to find, for each read of a variable, the definitions that may have written the value it sees.")
    p = ctx.prog("a13_nested")
    d, res = mk.du(p), mk.rd(p)
    ud = A.use_def_chains(p, res)
    lab = mk.labels(p, MD.RD)
    ui.show_source(p.source)
    ui.show_program(p)
    xy = [u for u in d.uses if d.var(u.var).name in ("x", "y")]
    ok = ui.fact_table_task(ctx.inst, "find", [(u.uid, f"{u.uid}: the read of {d.var(u.var).name} at instruction {u.instr}") for u in xy], mk.domain(p, MD.RD), {u.uid: frozenset(ud[u.uid]) for u in xy}, labels=lab,
                            check_label="Check my links", principle="Take the reaching set before the read and keep only the definitions of the variable that is read.")
    if not ok:
        return
    c = ctx.prog("ir_countdown")
    cd, cres = mk.du(c), mk.rd(c)
    cud = A.use_def_chains(c, cres)
    cu = cd.uses[0]
    clab = mk.label_of(c, MD.RD)
    st.info(mk.F.IR_NOTE)
    ui.show_program(c)
    items = [ui.Item(f"In this loop, which definitions may reach the read at instruction {cu.instr} (the top of the loop)? (select all)", clab(mk.domain(c, MD.RD)), clab(cud[cu.uid]), "On the first pass only the write before the loop arrives; later passes also bring the write inside the loop around the back edge.", multi=True),
             ui.Item("Can a definition reach a read that comes EARLIER in the text?", (YES, NO), YES, "Yes, around a back edge: later code can run before earlier code runs again.")]
    solved = ui.choice_task(ctx.inst, "find_q", items)
    ctx.complete_if(solved, "Found the reaching definitions of uses, including around a loop.")


def catch_missing_kill(ctx: mk.Ctx) -> None:
    ctx.header("🪤", "Catch the Missing KILL", "A submitted reaching-definitions analysis looks plausible. Check it against what you know. Where does it first keep a definition that something has already replaced?")
    p = ctx.prog("a13_arms")
    fb = FL.build(p, MD.RD, FL.MISSING_KILL)
    div = fb.divergence
    lab = mk.labels(p, MD.RD)
    ui.show_source(p.source)
    ui.show_program(p)
    V.program_fact_map(ctx.inst, p, fb.faulty, name="sub")
    items = [ui.Item("Where does the submitted analysis FIRST differ from the correct one (in the order the blocks are processed)?", mk.point_choices(p), f"{div.block} {div.side}", "Check each block's OUT against IN, KILL and GEN, starting at the entry."),
             ui.Item("Which definitions does it wrongly keep or add there? (select all)", tuple(lab[x] for x in mk.domain(p, MD.RD)), tuple(lab[x] for x in sorted(div.extra)), "Find a definition of a variable the block rewrites.", multi=True),
             ui.Item("Which part of the block's effect did the analyzer ignore?", ("KILL", "GEN", "the merge", "the boundary"), "KILL", "The extra definition is one that the block's own write should have removed.")]
    solved = ui.choice_task(ctx.inst, "diag", items)
    if not solved:
        return
    st.markdown("**Repair it.** The real solver re-runs under each repair you choose.")
    ok, fixes = ui.repair_task(ctx.inst, "fix", fb, show=lambda r, v: V.program_fact_map(ctx.inst, p, r, name="fixed"))
    ctx.complete_if(ok, "Found and repaired a missing KILL.")
    mk.incident_from_fault(ctx, "cc13_incident_missing_kill", "Reaching definitions kept a replaced definition", fb, fixes, assumption="Every definition a block receives continues past the block.",
                           takeaway="A block replaces the other definitions of the variables it writes: its KILL set must be part of its effect.")


def write_the_equation(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Write the Reaching-Definitions Equation", "You have computed GEN, KILL, OUT and merged IN by hand. Complete the whole analysis of a program with five blocks and a join - then the pattern gets a name.")
    p = ctx.prog("a13_nested")
    res, g = mk.rd(p), mk.graph(p)
    lab = mk.labels(p, MD.RD)
    ui.show_source(p.source)
    ui.show_blocks(p)
    ok = ui.fact_table_task(ctx.inst, "all", [(b, f"OUT[{b}]") for b in g.blocks], mk.domain(p, MD.RD), {b: res.OUT(b) for b in g.blocks}, labels=lab, check_label="Check the whole analysis",
                            principle="For each block in order: IN is the union of the predecessors' OUT; OUT is GEN plus (IN minus KILL). The entry block starts from the empty set.")
    if not ok:
        return
    st.markdown("**The pattern you applied, written down**")
    st.code(chr(10).join(MD.EQUATION[MD.RD]) + chr(10) + "boundary: IN[entry] = { }  (nothing has been defined yet)", language=None)
    items = [ui.Item("Complete: OUT[B] = GEN[B] ∪ (IN[B] − ?)", ("KILL[B]", "GEN[B]", "OUT[B]", "USE[B]"), "KILL[B]", "From IN remove what the block replaces."),
             ui.Item("Complete: IN[B] = the ? of the OUT sets of B's predecessors", ("union", "intersection", "difference", "count"), "union", "A definition may reach if it arrives on at least one path."),
             ui.Item("What is IN of the entry block?", ("the empty set", "all definitions", "GEN of the entry", "undefined"), "the empty set", "No definition has happened before the program starts."),
             ui.Item("Is this a forward or a backward analysis?", ("forward: information flows to successors", "backward: information flows to predecessors"), "forward: information flows to successors", "Definitions travel in the direction of execution.")]
    solved = ui.choice_task(ctx.inst, "eq", items)
    ctx.complete_if(solved, "Constructed and verified a complete reaching-definitions analysis.")
    mk.save_to_forge(ctx, principles=(("REACHING_DEFINITIONS_EQUATION", "Reaching definitions are a forward may-analysis: OUT = GEN ∪ (IN − KILL), IN = the union of the predecessors' OUT, starting from the empty set."),), model=True,
                     verified=("cc13_rd_nested", p, res))


MODES = {"meet_definition_ids": meet_definition_ids, "one_definition_reaches": one_definition_reaches, "two_paths_two_definitions": two_paths_two_definitions, "reaching_set": reaching_set, "build_gen": build_gen,
         "build_kill": build_kill, "predict_out": predict_out, "merge_incoming": merge_incoming, "follow_across_blocks": follow_across_blocks, "find_reaching_definition": find_reaching_definition,
         "catch_missing_kill": catch_missing_kill, "write_the_equation": write_the_equation}
render, is_complete = mk.component(NAMESPACE, MODES)
