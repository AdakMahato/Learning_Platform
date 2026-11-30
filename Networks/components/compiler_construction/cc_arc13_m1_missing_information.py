"""Mission 13.1 "The Missing Information": a local view cannot answer a whole-program question.

Stage modes (config["mode"]):

    local_isnt_enough 13.1.1     one_block_many_paths 13.1.2      meet_analysis_fact 13.1.3      definitions_and_uses 13.1.4
    mark_definitions 13.1.5      mark_uses 13.1.6                 build_first_links 13.1.7       static_vs_runtime 13.1.8
    what_could_reach_here 13.1.9 what_might_be_needed_later 13.1.10  why_one_walk_fails 13.1.11  the_analysis_problem 13.1.12

High guidance. The learner meets a read whose value depends on the path, sees why one block (Arc 12's local window) cannot answer, learns what a definition, a use and an analysis FACT are, links
uses to definitions, separates a static fact from one run, and builds a first fact map. Terminology (reaching definitions, liveness, dataflow) arrives after the observation.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_mission_kit as mk
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V

NAMESPACE = "cc_arc13_m1"
YES, NO = mk.YES, mk.NO
PID = "a13_branch"


def local_isnt_enough(ctx: mk.Ctx) -> None:
    ctx.header("🔭", "Local Isn't Enough", "Arc 12 optimized one straight-line block at a time. Here is a read whose value that window cannot know. Look at which block holds the read and where x is written.")
    p = ctx.prog(PID)
    ui.show_source(p.source)
    ui.show_program(p)
    d, g = mk.du(p), mk.graph(p)
    xv = mk.var_of(p, "x")
    use = next(u for u in d.uses if u.var == xv)
    wblocks = tuple(dict.fromkeys(x.block for x in d.defs if x.var == xv))
    inblock = sum(1 for x in d.defs if x.var == xv and x.block == use.block)
    items = [ui.Item("Which block contains the READ of x that feeds the print?", mk.block_choices(p), use.block, "Find the READ of x just before PRINT and read its block id."),
             ui.Item("How many instructions of THAT block write x?", mk.numeric_options(inblock, 1, 2, 3), str(inblock), "Count the WRITEs to x that lie inside the block holding the read."),
             ui.Item("Which blocks contain a WRITE of x? (select all)", mk.block_choices(p), wblocks, "Look for WRITE S_3 (the variable x) in every block.", multi=True),
             ui.Item("Looking only at the block that holds the read, can you tell which write supplies its value?", (NO, YES), NO, "The write that matters is in a different block, and which one counts depends on the path taken."),
             ui.Item("What can a one-block (local) window say about this READ?", ("it cannot tell which write supplies the value", "it knows the value is 1", "it knows the value is 2", "it knows the READ is never executed"),
                     "it cannot tell which write supplies the value", "The block contains no write of x; the information lives in other blocks.")]
    solved = ui.choice_task(ctx.inst, "local", items)
    ctx.complete_if(solved, "Saw that a local window cannot answer a whole-program question.")


def one_block_many_paths(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "One Block, Many Paths", "A block can be reached by more than one path. Follow each path from the entry to the read and find which write of x was the last one on it.")
    p = ctx.prog(PID)
    d, g = mk.du(p), mk.graph(p)
    xv = mk.var_of(p, "x")
    use = next(u for u in d.uses if u.var == xv)
    paths = mk.acyclic_paths(p, use.block)
    pname = lambda path: " → ".join(path)  # noqa: E731
    ui.show_program(p)
    ui.show_blocks(p)
    st.markdown(f"Every path from the entry block {g.blocks[0]} to block {use.block}:")
    truth = {(pname(pa), "def"): (mk.path_reaching(p, pa, xv) or "none") for pa in paths}
    cols = [("def", "Definition of x that supplies the read on this path", tuple(mk.defs_of_name(p, "x")) + ("none",))]
    ok = ui.grid_task(ctx.inst, "paths", [(pname(pa), pname(pa)) for pa in paths], cols, truth, principle="Walk the blocks of the path in order; the LAST write of x before the read is the one that supplies it.")
    if not ok:
        return
    vals = {v for (_, _), v in truth.items()}
    longest = max(paths, key=len)
    options = tuple(dict.fromkeys([pname(pa) for pa in paths] + [pname(tuple(reversed(longest)))]))
    items = [ui.Item("How many different paths lead to the read?", mk.numeric_options(len(paths), 1, 2, 3, 4), str(len(paths)), "Count the rows of the table."),
             ui.Item("Which of these is a real path through the graph? (select all)", options, tuple(pname(pa) for pa in paths), "A path follows the edges in their direction, from the entry.", multi=True),
             ui.Item("Does the answer to 'which write supplies the read' depend on the path taken?", (YES, NO), mk.yes_no(len(vals) > 1), "Compare the definitions in the right-hand column."),
             ui.Item("To describe the read for EVERY possible run, what must we do?", ("consider all the paths that can reach it", "pick one path and assume it", "run the program once", "look at the read's own block only"),
                     "consider all the paths that can reach it", "A whole-program statement must hold however control reaches the read.")]
    solved = ui.choice_task(ctx.inst, "paths_q", items)
    ctx.complete_if(solved, "Saw that the answer depends on the path, so it must be given for all paths.")


def meet_analysis_fact(ctx: mk.Ctx) -> None:
    ctx.header("📌", "Meet the Analysis Fact", "Compilers record what they can conclude as FACTS attached to places in the program. A fact is a precise statement about a program point, true for every possible execution.")
    p = ctx.prog(PID)
    res = mk.rd(p)
    g = mk.graph(p)
    lab = mk.labels(p, MD.RD)
    dom = mk.domain(p, MD.RD)
    pairs = [(b, x) for b in g.blocks for x in dom]
    true = [(b, x) for b, x in pairs if x in res.IN(b)]
    false = [(b, x) for b, x in pairs if x not in res.IN(b)]
    pick = true[1::2][:2] + false[1::2][:2]
    stm = lambda b, x: f"{lab[x]} may reach the start of block {b}"  # noqa: E731
    ui.show_program(p)
    ui.show_blocks(p)
    items = [ui.Item("Which of these statements are true analysis facts for this program? (select all)", tuple(stm(b, x) for b, x in pick), tuple(stm(b, x) for b, x in pick if x in res.IN(b)),
                     "A fact is true when some path from the entry to that point carries the definition without a later write of the same variable.", multi=True),
             ui.Item("What does a fact like 'D2 may reach the start of B2' describe?", ("a possible execution: some path carries it there", "what happened on the last run", "the value of x", "an instruction that was deleted"),
                     "a possible execution: some path carries it there", "'May' means on at least one path - it is a claim about possibilities, not about one run."),
             ui.Item("What two things does every fact have?", ("a location in the program and a statement about it", "a color and a size", "a runtime value and a time", "a source line and an output"),
                     "a location in the program and a statement about it", "'Reaches the start of B2' names a place and says something about it."),
             ui.Item("Is a fact like this a runtime value?", (NO, YES), NO, "It names a definition (a place in the program), not the number x holds.")]
    solved = ui.choice_task(ctx.inst, "fact", items)
    ctx.complete_if(solved, "Separated a static analysis fact from a runtime value.")


def definitions_and_uses(ctx: mk.Ctx) -> None:
    ctx.header("✍️", "Definitions and Uses", "Two kinds of instruction matter for these questions: one that WRITES a variable (a definition) and one that READS it (a use). Temporaries are scratch space and are not tracked.")
    p = ctx.prog("a13_redefine")
    d = mk.du(p)
    ui.show_source(p.source)
    rows = [(str(i), f"{i}: {x.text()}") for i, x in enumerate(p.instructions)]
    cat = lambda i: "a definition of a variable" if d.def_at(i) is not None else ("a use of a variable" if d.instr_use_vars[i] else "neither")  # noqa: E731
    truth = {(str(i), "cat"): cat(i) for i in range(len(p.instructions))}
    cols = [("cat", "This instruction is", ("a definition of a variable", "a use of a variable", "neither"))]
    ok = ui.grid_task(ctx.inst, "cat", rows, cols, truth, principle="A WRITE to a variable defines it; a READ of a variable uses it; instructions that only compute with temporaries are neither.")
    if not ok:
        return
    items = [ui.Item("How many definitions of variables does the program contain?", mk.numeric_options(len(d.defs), 1, 3, 4), str(len(d.defs)), "Count the instructions you marked as definitions."),
             ui.Item("How many uses of variables does it contain?", mk.numeric_options(len(d.uses), 0, 2, 3), str(len(d.uses)), "Count the instructions you marked as uses."),
             ui.Item("How many DIFFERENT variables are written?", mk.numeric_options(len(d.vars), 2, 3, 4), str(len(d.vars)), "Count the distinct variables, not the writes."),
             ui.Item("Can one variable have several definitions?", (YES, NO), YES, "Writing x twice gives two definitions of the one variable x.")]
    solved = ui.choice_task(ctx.inst, "cat_q", items)
    ctx.complete_if(solved, "Told definitions from uses.")


def mark_definitions(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Mark the Definitions", "Mark every instruction of this program that defines a variable. Each one becomes a numbered definition D1, D2, ... in program order.")
    p = ctx.prog(PID)
    d = mk.du(p)
    ui.show_program(p)
    opts = tuple(str(i) for i, x in enumerate(p.instructions) if x.kind != "LABEL")
    labels = {str(i): f"{i}: {p.instructions[i].text()}" for i in map(int, opts)}
    ok = ui.fact_table_task(ctx.inst, "defs", [("defs", "Instructions that define a variable")], opts, {"defs": frozenset(str(x.instr) for x in d.defs)}, labels=labels, check_label="Check my definitions",
                            principle="A definition is an instruction that writes a variable. Check every WRITE; CONST, READ and BIN only fill temporaries.")
    if not ok:
        return
    st.markdown("**The definitions, numbered in program order**")
    items = [ui.Item(f"Which id does the definition at instruction {x.instr} get?", tuple(f"D{k}" for k in range(1, len(d.defs) + 2)), x.did, "Number the definitions 1, 2, 3 ... in instruction order.") for x in d.defs]
    items.append(ui.Item("The variable x has how many definitions?", mk.numeric_options(len(mk.defs_of_name(p, "x")), 1, 2, 3), str(len(mk.defs_of_name(p, "x"))), "Count the WRITEs to x."))
    solved = ui.choice_task(ctx.inst, "ids", items)
    ctx.complete_if(solved, "Marked and numbered the definitions.")


def mark_uses(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Mark the Uses", "Now the uses. Careful: this program has two different variables that are both spelled x. A variable is identified by where it was declared, not by its name.")
    p = ctx.prog("a13_shadow")
    d = mk.du(p)
    ui.show_source(p.source)
    ui.show_program(p)
    outer, inner = d.defs[0].var, d.defs[1].var
    opts = tuple(str(u.instr) for u in d.uses)
    opts_all = tuple(str(i) for i, x in enumerate(p.instructions) if x.kind == "READ")
    labels = {str(i): f"{i}: {p.instructions[i].text()}" for i in map(int, opts_all)}
    ok = ui.fact_table_task(ctx.inst, "uses", [("outer", "Reads of the OUTER x (declared first)"), ("inner", "Reads of the INNER x (declared inside the braces)")], opts_all,
                            {"outer": frozenset(str(u.instr) for u in d.uses if u.var == outer), "inner": frozenset(str(u.instr) for u in d.uses if u.var == inner)}, labels=labels,
                            principle="Match each read to the variable it names: the READ symbol id says which x it is, whatever the spelling.")
    if not ok:
        return
    items = [ui.Item("How many different variables are spelled x here?", mk.numeric_options(len({u.var for u in d.uses}), 1, 3, 4), str(len({u.var for u in d.uses})), "Count the distinct symbol ids."),
             ui.Item("Is the read inside the braces a use of the same variable as the final read?", (NO, YES), NO, "They read different symbol ids: two declarations, two variables."),
             ui.Item("Could an analysis that identifies variables by spelling be right here?", (NO, YES), NO, "It would merge the two variables and report facts that belong to only one."),
             ui.Item("What identifies a variable for analysis?", ("its symbol id (its declaration)", "its spelling", "the line it appears on", "its value"), "its symbol id (its declaration)", "The spelling is only a label for the reader.")]
    solved = ui.choice_task(ctx.inst, "uses_q", items)
    ctx.complete_if(solved, "Marked uses by variable identity, not by spelling.")


def build_first_links(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Build the First Def-Use Links", "Each use gets its value from a definition. In a straight line of code that is easy to see: the last write before the read. Link every use to its definition.")
    p = ctx.prog("a13_chain")
    d, res = mk.du(p), mk.rd(p)
    ui.show_source(p.source)
    ui.show_program(p)
    ud = A.use_def_chains(p, res)
    lab = mk.labels(p, MD.RD)
    rows = [(u.uid, f"{u.uid}: the read of {d.var(u.var).name} at instruction {u.instr}") for u in d.uses]
    ok = ui.fact_table_task(ctx.inst, "links", rows, mk.domain(p, MD.RD), {u.uid: frozenset(ud[u.uid]) for u in d.uses}, labels=lab, check_label="Check my links",
                            principle="A use is supplied by a definition of THE SAME variable that comes before it and has not been overwritten.")
    if not ok:
        return
    du_ = A.def_use_chains(p, res)
    first = d.defs[0].did
    items = [ui.Item(f"Which uses read the value written by {first}?", tuple(u.uid for u in d.uses) + ("none",), du_[first][0] if du_[first] else "none", "Look for the use that names the same variable as the definition, after it."),
             ui.Item("A link from a use back to its definition is called a use-def link. The same link read from the definition forward is a", ("def-use link", "use-use link", "def-def link", "block link"), "def-use link", "Same link, other direction."),
             ui.Item("In this straight-line program, how many definitions can supply each use?", mk.numeric_options(1, 0, 2, 3), "1", "There is only one path, so each use has one supplier.")]
    solved = ui.choice_task(ctx.inst, "links_q", items)
    ctx.complete_if(solved, "Linked every use to its definition.")


def static_vs_runtime(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Static Facts vs Runtime Values", "The analysis talks about what MAY happen. Arc 11's machine shows what DID happen on one run. Predict both for the same read, then compare.")
    p = ctx.prog(PID)
    d = mk.du(p)
    xv = mk.var_of(p, "x")
    use = next(u for u in d.uses if u.var == xv)
    res = mk.rd(p)
    static = frozenset(x for x in mk.defs_of_name(p, "x") if x in res.before[use.instr])
    dyn = frozenset(A.dynamic_reaching(p).get(use.instr, frozenset()))
    dom = frozenset(mk.defs_of_name(p, "x"))
    ui.show_source(p.source)
    ui.show_program(p)
    items = [ui.PItem("The analysis says these definitions of x MAY reach the final read", mk.set_options(static, tuple(sorted(dom))), mk.set_text(static)),
             ui.PItem("On this one run, the definitions of x that actually supplied the final read were", mk.set_options(dyn, tuple(sorted(dom))), mk.set_text(dyn)),
             ui.PItem("Is the run's set contained in the analysis's set?", (YES, NO), mk.yes_no(dyn <= static)),
             ui.PItem("Does the run show that the other definition can never reach the read?", (NO, YES), NO)]
    solved = ui.prediction_task(ctx.inst, "sd", items, reveal=lambda: V.reaching_flow(ctx.inst, p, res, name="flow", explain=False))
    if not solved:
        return
    q = ctx.prog("a13_branch_skipped")
    qd = mk.du(q)
    qres = mk.rd(q)
    quse = next(u for u in qd.uses if u.var == mk.var_of(q, "x"))
    qs = frozenset(x for x in mk.defs_of_name(q, "x") if x in qres.before[quse.instr])
    qdyn = frozenset(A.dynamic_reaching(q).get(quse.instr, frozenset()))
    st.markdown("**The same program shape, a different run** (the condition is false this time)")
    ui.show_source(q.source)
    items2 = [ui.Item("The analysis's set for the final read is now", mk.set_options(qs, tuple(sorted(dom))), mk.set_text(qs), "The control-flow graph is the same, so the possible paths are the same."),
              ui.Item("The run's set is now", mk.set_options(qdyn, tuple(sorted(dom))), mk.set_text(qdyn), "Only the path taken on this run counts for the run."),
              ui.Item("So one run can tell us", ("what happened on that path only", "everything that can ever happen", "nothing at all", "what the compiler will do"), "what happened on that path only", "A run is evidence about one path, never about all of them.")]
    solved2 = ui.choice_task(ctx.inst, "sd2", items2)
    ctx.complete_if(solved2, "Separated what may happen from what did happen.")


def what_could_reach_here(ctx: mk.Ctx) -> None:
    ctx.header("❓", "What Could Reach Here?", "Both arms of this branch write x. Before any machinery: which definitions of x could possibly supply the final read?")
    p = ctx.prog("a13_arms")
    d, res = mk.du(p), mk.rd(p)
    xv = mk.var_of(p, "x")
    use = next(u for u in d.uses if u.var == xv)
    ud = A.use_def_chains(p, res)
    ui.show_source(p.source)
    ui.show_program(p)
    xdefs = mk.defs_of_name(p, "x")
    lab = mk.label_of(p, MD.RD)
    items = [ui.Item("Which definitions of x could supply the final read? (select all)", lab(xdefs), lab(ud[use.uid]), "A definition counts only if some path carries it to the read without another write of x in between.", multi=True),
             ui.Item(f"Could the first write of x ({xdefs[0]}) supply the final read?", (NO, YES), mk.yes_no(xdefs[0] in ud[use.uid]), "Both arms write x again before the join."),
             ui.Item("How many definitions of x could supply it?", mk.numeric_options(len(ud[use.uid]), 1, 2, 3), str(len(ud[use.uid])), "Count the definitions you selected."),
             ui.Item("Which part of the program decides which of them it is on a given run?", ("the branch condition", "the print", "the first write", "the number of blocks"), "the branch condition", "Which arm runs depends on the condition; the analysis keeps both possibilities.")]
    solved = ui.choice_task(ctx.inst, "could", items)
    ctx.complete_if(solved, "Found what could reach a use across a branch.")


def what_might_be_needed_later(ctx: mk.Ctx) -> None:
    ctx.header("⏭️", "What Might Be Needed Later?", "The opposite question looks forward in the program: after this point, which variables might still be read? Here we assume nothing is needed once the program ends.")
    p = ctx.prog("a13_use_arms")
    res = mk.lv(p)
    g = mk.graph(p)
    lab = mk.labels(p, MD.LV)
    ui.show_source(p.source)
    ui.show_program(p)
    rows = [(b, f"After block {b}, which variables might still be needed?") for b in g.blocks]
    ok = ui.fact_table_task(ctx.inst, "later", rows, mk.domain(p, MD.LV), {b: res.OUT(b) for b in g.blocks}, labels=lab, check_label="Check my sets",
                            principle="A variable is needed after a block if SOME path from the block reads it before writing it again.")
    if not ok:
        return
    items = [ui.Item("What one variable is needed after the first block only because of the left arm?", tuple(lab[x] for x in mk.domain(p, MD.LV)), lab[sorted(res.IN("B1"))[0]], "Look at what the left arm reads."),
             ui.Item("Is a variable needed after a block if only ONE of the following paths reads it?", (YES, NO), YES, "'Might be needed' means on at least one path."),
             ui.Item("Does a value that has already been used count as needed later?", (NO, YES), NO, "Needed-later looks only at the future.")]
    solved = ui.choice_task(ctx.inst, "later_q", items)
    ctx.complete_if(solved, "Found what might still be needed.")


def why_one_walk_fails(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Why One Walk Fails", "This IR program has a loop. Process each block exactly once, in order, as a single walk would - then compare with the facts that finally stop changing.")
    st.info(F.IR_NOTE)
    p = ctx.prog("ir_countdown")
    n = len(mk.graph(p).blocks)
    ui.show_program(p)
    ui.show_blocks(p)
    final = mk.rd(p)
    ok, sess = ui.solver_task(ctx.inst, "walk", p, MD.RD, lambda s: s.state.count >= n, goal_text=f"process {n} blocks (one walk over every block)", show=lambda s: mk.show_session(ctx, s, name="w", map_=True))
    if not ok:
        return
    sess = ui.fold_solver(p, MD.RD, [("step",)] * n)
    now = sess.facts()
    g = mk.graph(p)
    differs = tuple(b for b in g.blocks if now[(b, "IN")] != final.IN(b))
    lab = mk.labels(p, MD.RD)
    items = [ui.Item("After one walk, did the facts reach their final values?", (NO, YES), mk.yes_no(not differs), "Compare the IN fact of each block now with the finished analysis."),
             ui.Item("For which blocks does IN still differ from the final answer? (select all)", mk.block_choices(p), differs, "Compare block by block with what the analysis finally settles on.", multi=True),
             ui.Item("Why can a single walk miss a fact?", ("a back edge carries a fact to a block that was already processed", "the first block is always wrong", "the walk visits blocks in the wrong order", "facts are random"),
                     "a back edge carries a fact to a block that was already processed", "A definition made late in the loop reaches the top of the loop only along the back edge, after the top was processed."),
             ui.Item("So what must the analysis do?", ("keep processing until nothing changes", "walk once and trust it", "run the program", "delete the loop"), "keep processing until nothing changes", "Repeat until the facts are stable.")]
    solved = ui.choice_task(ctx.inst, "walk_q", items)
    ctx.complete_if(solved, "Saw that one walk is not enough when control flow cycles.")


def the_analysis_problem(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "The Analysis Problem", "Put it together. For every block of this small graph, decide which definitions MAY reach its start. That table of facts - one set per block entry and exit - is the answer a compiler wants from a whole-program analysis.")
    p = ctx.prog(PID)
    res = mk.rd(p)
    g = mk.graph(p)
    lab = mk.labels(p, MD.RD)
    ui.show_source(p.source)
    ui.show_program(p)
    ui.show_blocks(p)
    ok = ui.fact_table_task(ctx.inst, "map", [(b, f"Definitions that MAY reach the start of {b}") for b in g.blocks], mk.domain(p, MD.RD), {b: res.IN(b) for b in g.blocks}, labels=lab,
                            check_label="Check my fact map", principle="Follow each path into the block: a definition reaches the start of a block if it can arrive along at least one incoming path without being overwritten.")
    if ok:
        V.program_fact_map(ctx.inst, p, res, name="done")
        st.markdown("**You have built a fact map.** A compiler needs this for every program: a systematic way to compute such facts, whatever the shape of the graph. That is **dataflow analysis**.")
        items = [ui.Item("What does a whole-program analysis produce?", ("a fact at every program point, true for every execution", "the output of one run", "a faster program", "a list of source lines"), "a fact at every program point, true for every execution", "A fact map, not a run."),
                 ui.Item("What did one block alone not tell us?", ("which definitions arrive from other blocks", "how many instructions it has", "its name", "its output"), "which definitions arrive from other blocks", "That is exactly what the other blocks' facts supply.")]
        solved = ui.choice_task(ctx.inst, "map_q", items)
        ctx.complete_if(solved, "Built a fact map over a small control-flow graph.")
        mk.save_to_forge(ctx, principles=(("STATIC_FACTS", "A static analysis fact is a statement about a program point that holds for every possible execution; it is not the value of one run."),), model=True, verified=("cc13_first_map", p, res))


MODES = {"local_isnt_enough": local_isnt_enough, "one_block_many_paths": one_block_many_paths, "meet_analysis_fact": meet_analysis_fact, "definitions_and_uses": definitions_and_uses,
         "mark_definitions": mark_definitions, "mark_uses": mark_uses, "build_first_links": build_first_links, "static_vs_runtime": static_vs_runtime, "what_could_reach_here": what_could_reach_here,
         "what_might_be_needed_later": what_might_be_needed_later, "why_one_walk_fails": why_one_walk_fails, "the_analysis_problem": the_analysis_problem}
render, is_complete = mk.component(NAMESPACE, MODES)
