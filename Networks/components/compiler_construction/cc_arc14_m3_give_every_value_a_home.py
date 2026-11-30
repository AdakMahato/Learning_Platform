"""Mission 14.3 "Give Every Value a Home": runtime storage seen from the target.

Stage modes (config["mode"]):

    value_is_not_a_register 14.3.1   read_the_storage_map 14.3.2     build_a_target_storage_map 14.3.3   the_memory_only_backend 14.3.4
    follow_a_temporary 14.3.5        what_can_stay_in_a_register 14.3.6   storage_at_a_block_boundary 14.3.7   shadowing_changes_identity 14.3.8
    same_value_different_home 14.3.9 repair_the_broken_storage_map 14.3.10   measure_the_baseline 14.3.11      storage_mapping_review 14.3.12

A value (a variable or a temporary) is not a register. It has a canonical HOME in memory (F0.slotN for a variable, F0.tempN for a temporary), may be COPIED into a register while it is being used, and may be
PARKED in a spill slot (F0.spillN) when registers are short. The learner reads and builds the storage map, sees why variables are identified by their declaration (not their spelling), and measures what
the simplest backend - everything in memory - costs.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V
from components.compiler_construction.cc_arc11_program import from_lines

NAMESPACE = "cc_arc14_m3"
YES, NO = mk.YES, mk.NO
MEM = CG.MEMORY
CROSS = ["CONST t0, 5", "CONST t1, 6", "BIN t2, t0, +, t1", "JUMP L1", "LABEL L1", "PRINT t2"]


def _label_of(program, sid: str) -> str:
    nm = CG.names_of(program).get(sid, sid)
    return f"{nm} ({sid})"


def value_is_not_a_register(ctx: mk.Ctx) -> None:
    ctx.header("🪪", "A Value Is Not a Register", "Registers are few and are reused. A value is something the program computes; a register is only where it sits for a moment. Watch the allocator hand the same register to different values.")
    a = mk.art("a14_calc", optimize=False)
    ev = [e for e in a.gen.events if e.kind == "assign"]
    values = sorted({e.value for e in ev}, key=RA.AM_key)
    r0_vals = sorted({e.value for e in ev if e.reg == "R0"}, key=RA.AM_key)
    ui.show_source(a.baseline.source)
    ui.show_asm(a.gen.items, "ForgeASM (register backend)")
    _tbl = [{"Value": e.value, "Register": e.reg, "Defined by IR instruction": e.ir_index} for e in ev]
    st.dataframe(_tbl, hide_index=True, width="stretch")
    items = [ui.Item("How many different temporaries (values) does this program compute?", mk.numeric_options(len(values), 4, 6, 8), str(len(values)), "Count the rows of the table above: one per defined value."),
             ui.Item("How many registers does the target have?", mk.numeric_options(ISA.NUM_REGISTERS, 2, 4, 8), str(ISA.NUM_REGISTERS), "The architecture has R0 up to R5."),
             ui.Item("How many DIFFERENT values were held in R0 at some time?", mk.numeric_options(len(r0_vals), 1, 3, 12), str(len(r0_vals)), "Count the distinct values in the table's R0 rows."),
             ui.Item("Can two different values share one register? (hand-stated)", (YES, NO), YES, "Yes - at different times: a register is released when its value is no longer needed."),
             ui.Item("Is 'R0' the name of a value? (hand-stated)", (NO, YES), NO, "R0 names a place; a value is what the place holds for a while.")]
    solved = ui.choice_task(ctx.inst, "value", items)
    ctx.complete_if(solved, "Separated a value from the register that holds it for a while.")


def read_the_storage_map(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Read the Storage Map", "Before any code is generated, the storage map assigns every variable and every temporary a home. Read it for a program whose two variables are both spelled x.")
    a = mk.art("a14_shadow_calc", allocation=MEM, optimize=False)
    p = a.optimized
    ui.show_source(p.source)
    V.storage_operand_map(ctx.inst, a.gen, name="map")
    names = CG.names_of(p)
    xs = [sid for sid, _ in p.symbol_cells if names.get(sid) == "x"]
    ynm = next(sid for sid, _ in p.symbol_cells if names.get(sid) == "y")
    items = [ui.Item("How many variable cells does the map assign?", mk.numeric_options(len(p.symbol_cells), 1, 2, 4), str(len(p.symbol_cells)), "One per variable DECLARED - count the program variable rows."),
             ui.Item("How many of those variables are spelled x?", mk.numeric_options(len(xs), 1, 3, 0), str(len(xs)), "The program declares x twice: once in the outer scope and once inside the braces."),
             ui.Item("Which cell is the variable y stored in?", tuple(c for _, c in p.symbol_cells) + ("F0.temp0",), dict(p.symbol_cells)[ynm], "Find the row for y in the map."),
             ui.Item("Do the two x variables share one cell?", (NO, YES), mk.yes_no(len({dict(p.symbol_cells)[s] for s in xs}) < len(xs)), "Two different variables have two different cells, even when they are spelled alike."),
             ui.Item("What are temporaries stored in?", ("F0.tempN cells, one per temporary", "F0.slotN cells shared with variables", "registers only", "the spill area"), "F0.tempN cells, one per temporary", "Variables live in F0.slotN; temporaries have their own F0.tempN region.")]
    solved = ui.choice_task(ctx.inst, "map_q", items)
    ctx.complete_if(solved, "Read a storage map, including two variables with one spelling.")


def build_a_target_storage_map(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Build a Target Storage Map", "Now build the map yourself for this program: assign each variable its F0.slot cell. The rule: variables are numbered in the order the source declares them.")
    p = mk.prog("a14_shadow_calc")
    ui.show_source(p.source)
    rows = [(sid, f"the variable {_label_of(p, sid)}") for sid, _ in p.symbol_cells]
    cells = tuple(c for _, c in p.symbol_cells) + ("F0.slot9",)
    truth = {(sid, "cell"): cell for sid, cell in p.symbol_cells}
    ok = ui.grid_task(ctx.inst, "cells", rows, [("cell", "Its cell", cells)], truth, principle="Number the variables 0, 1, 2 ... in declaration order; a variable declared inside a block still gets its own number.")
    if not ok:
        return
    items = [ui.Item("Is the cell chosen by the variable's SPELLING or by its DECLARATION?", ("by its declaration (its identity)", "by its spelling", "by its value", "by the order of use"), "by its declaration (its identity)", "Two variables spelled alike are two variables; each needs its own cell."),
             ui.Item("How many cells does your map use?", mk.numeric_options(len(p.symbol_cells), 1, 2, 5), str(len(p.symbol_cells)), "One per variable."),
             ui.Item("Would the map change if the inner x were renamed z? (hand-stated)", (NO, YES), NO, "Renaming does not change which variable is which, so the cells stay the same.")]
    solved = ui.choice_task(ctx.inst, "cells_q", items)
    ctx.complete_if(solved, "Built a storage map keyed by variable identity.")


def the_memory_only_backend(ctx: mk.Ctx) -> None:
    ctx.header("🐢", "The Memory-Only Backend", "The simplest correct backend keeps EVERY value in memory and uses registers only for the instant of an operation. Predict what that costs, then measure it.")
    a = mk.art("a14_calc", allocation=MEM, optimize=False)
    c = MC.cost_of(a.run)
    ui.show_source(a.baseline.source)
    ir_n = len(a.optimized.instructions)
    pitems = [ui.PItem("How many static instructions does the listing have?", mk.numeric_options(c.static, ir_n, c.static + 7, c.static - 5), str(c.static)), ui.PItem("How many LOADs does the run execute?", mk.numeric_options(c.loads, 4, 8, c.loads + 6), str(c.loads)),
              ui.PItem("How many STOREs does the run execute?", mk.numeric_options(c.stores, 4, 9, c.stores + 6), str(c.stores)), ui.PItem("How many registers does the listing name?", mk.numeric_options(len(mk.regs_used(a.gen)), 1, 4, 6), str(len(mk.regs_used(a.gen))))]
    ok = ui.prediction_task(ctx.inst, "cost", pitems, reveal=lambda: ui.show_asm(a.gen.items, "ForgeASM (memory-only)"))
    if not ok:
        return
    items = [ui.Item("Is the memory-only listing CORRECT?", (YES, NO), mk.yes_no(a.equivalence.equivalent), "It is checked against the IR: the observable behavior is the same."),
             ui.Item("Why is it slow? (hand-stated)", ("every value makes a round trip through memory", "it uses too many registers", "it is not correct", "the IR is too long"), "every value makes a round trip through memory", "Each operation loads its operands and stores its result."),
             ui.Item("Why is it still useful?", ("it is simple and obviously right, so it can check the register backend", "it is the fastest possible", "it needs no memory", "real compilers never use it"), "it is simple and obviously right, so it can check the register backend", "A trusted slow version is a baseline to compare faster ones with.")]
    solved = ui.choice_task(ctx.inst, "cost_q", items)
    ctx.complete_if(solved, "Measured the simplest correct backend and saw its role as a baseline.")


def follow_a_temporary(ctx: mk.Ctx) -> None:
    ctx.header("🧵", "Follow a Temporary", "Follow one value through its whole life in the register backend of a program with more live values than registers. Put the events of its life in order.")
    a = mk.art("a14_pressure7")
    g = a.gen
    sp = next(e for e in g.events if e.kind == "spill")
    v = sp.value
    life = [e for e in g.events if e.value == v and e.kind in ("assign", "spill", "reload", "release")]
    word = {"assign": "is computed into", "spill": "is parked in the spill slot", "reload": "is loaded back into", "release": "is no longer needed and its register is freed"}
    items_ = [(f"e{n}", f"{v} {word[e.kind]}" + (f" {e.reg}" if e.kind in ('assign', 'reload') else f" {e.where}" if e.kind == 'spill' else "") + f" (IR instruction {e.ir_index})") for n, e in enumerate(life)]
    ok = ui.arrange_task(ctx.inst, "life", items_, [f"e{n}" for n in range(len(life))], hint="A value must exist before it can be parked, and be parked before it can be loaded back; it is freed after its last use.")
    if not ok:
        return
    items = [ui.Item(f"How many times does {v} change place in its life (counting its first register)?", mk.numeric_options(len([e for e in life if e.kind in ('assign', 'spill', 'reload')]), 1, 2, 5), str(len([e for e in life if e.kind in ('assign', 'spill', 'reload')])), "Count the assign, spill and reload events."),
             ui.Item("When it is reloaded, is it guaranteed to get the same register it had before? (hand-stated)", (NO, YES), NO, "Any free register will do; it is the value that matters, not the register."),
             ui.Item(f"Where is {v} while it is spilled?", (sp.where, "R0", "F0.slot0", "nowhere"), sp.where, "In the spill slot the allocator chose.")]
    solved = ui.choice_task(ctx.inst, "life_q", items)
    ctx.complete_if(solved, "Followed one value through assignment, spill, reload and release.")


def what_can_stay_in_a_register(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "What Can Stay in a Register?", "Registers are valid only inside a basic block. A value needed after the block ends must be written to memory before it ends. Decide which values of this fragment must be.")
    p = from_lines(CROSS)
    ui.show_ir(p, "IR fragment (two blocks)")
    ivs = RA.live_intervals(p)
    temps = tuple(sorted({iv.value for iv in ivs}, key=RA.AM_key))
    out = frozenset(iv.value for iv in ivs if iv.live_out)
    ok = ui.fact_table_task(ctx.inst, "out", [("out", "Values that must be in memory before the first block ends")], temps, {"out": out}, principle="A value must be saved if some instruction AFTER the block ends - in another block - still uses it.")
    if not ok:
        return
    items = [ui.Item("How many values must be saved before the block ends?", mk.numeric_options(len(out), 0, 2, 3), str(len(out)), "Count the values you selected."),
             ui.Item("Why can't the value simply stay in its register across the jump? (hand-stated)", ("the allocator starts every block with all registers empty", "registers are erased by PRINT", "JMP clears memory", "values never survive"), "the allocator starts every block with all registers empty", "Register assignments are only authoritative inside one block."),
             ui.Item("Which values can safely die in their registers inside the first block? (select all)", tuple(temps), tuple(t for t in temps if t not in out), "A value whose last use is inside the block can die in its register.", multi=True)]
    solved = ui.choice_task(ctx.inst, "out_q", items)
    ctx.complete_if(solved, "Separated values that may die in a register from values that must reach memory.")


def storage_at_a_block_boundary(ctx: mk.Ctx) -> None:
    ctx.header("🚧", "Storage at a Block Boundary", "See the boundary in the real listing: what the first block does before it ends, and what the next block does when it begins. Predict, then read the generated code.")
    p = from_lines(CROSS)
    g = CG.generate(p, CG.DEFAULT_POLICY)
    mat = next(q for q in g.prov if q.rule == CG.R_MATERIALIZE)
    ld = next(q for q in g.prov if q.rule == CG.R_LIVEIN)
    pcs = {aid: pc for pc, aid in enumerate(g.instr_aids())}
    pitems = [ui.PItem("Does the first block STORE the value before it jumps?", ("yes", "no"), "yes"), ui.PItem("At the start of L1, is the value already in a register?", ("yes", "no"), "no"),
              ui.PItem("Where does the next block get the value from?", (g.items[ld.aid].loc, "R0", "F0.slot0", "a spill slot"), g.items[ld.aid].loc)]
    ok = ui.prediction_task(ctx.inst, "boundary", pitems, reveal=lambda: ui.show_asm(g.items, "ForgeASM (register backend)", marks={pcs[mat.aid]: "materialized before the block ends", pcs[ld.aid]: "loaded again at the start of the next block"}))
    if not ok:
        return
    items = [ui.Item("At which position does the STORE that protects the value appear, relative to the JMP?", ("just before the JMP", "just after the JMP", "at the end of the program", "it never appears"), "just before the JMP", "The store must happen before control leaves the block."),
             ui.Item("What would happen if that store were missing?", ("the next block would LOAD a location nothing wrote and the machine would fault", "the output would be doubled", "nothing - registers survive jumps", "the label would move"), "the next block would LOAD a location nothing wrote and the machine would fault", "The boundary is exactly where a missing store shows."),
             ui.Item("Are registers assumed to survive a branch or a join?", (NO, YES), NO, "Never: every block starts with all registers empty.")]
    solved = ui.choice_task(ctx.inst, "boundary_q", items)
    ctx.complete_if(solved, "Saw the store before a boundary and the load after it.")


def shadowing_changes_identity(ctx: mk.Ctx) -> None:
    ctx.header("🎭", "Shadowing Changes Identity, Not Physics", "Inside the braces, a new x hides the outer x. The name is the same; the variable is a different one, so it needs a different place. Decide which cell each read uses.")
    a = mk.art("a14_shadow", allocation=MEM, optimize=False)
    p, g = a.optimized, a.gen
    ui.show_source(p.source)
    reads = [(k, x) for k, x in enumerate(p.instructions) if x.kind == ir.READ]
    rows = [(str(k), f"instruction {k}: {x.text()}") for k, x in reads]
    truth = {(str(k), "cell"): next(g.items[q.aid].loc for q in g.prov if q.ir_index == k and q.rule == CG.R_READ) for k, x in reads}
    ok = ui.grid_task(ctx.inst, "reads", rows, [("cell", "The ForgeASM LOAD reads", tuple(c for _, c in p.symbol_cells) + ("F0.slot7",))], truth, principle="Each READ names a variable by identity (S_n); that variable has its own cell in the storage map.")
    if not ok:
        return
    out = a.run.final.output_text()
    items = [ui.Item("What does the program print?", mk.output_choices_(out, "5, 5", "9, 9", "5, 9"), ", ".join(out), "The inner print sees the inner x, the final print sees the outer x."),
             ui.Item("How many different cells do the two variables spelled x use?", mk.numeric_options(len({c for c in truth.values()}), 1, 3, 4), str(len({c for c in truth.values()})), "Two variables, two cells."),
             ui.Item("What does shadowing change? (hand-stated)", ("which variable a name refers to", "what the machine can store", "the number of registers", "the order of the cells"), "which variable a name refers to", "It is a rule about names, not about storage: the storage just follows the variable.")]
    solved = ui.choice_task(ctx.inst, "reads_q", items)
    ctx.complete_if(solved, "Mapped each read of a shadowed name to the right variable's cell.")


def same_value_different_home(ctx: mk.Ctx) -> None:
    ctx.header("🏘️", "Same Value, Different Home", "One value can be in several places over its life. Decide where it is at each moment of the spill example.")
    a = mk.art("a14_pressure7")
    g = a.gen
    sp = next(e for e in g.events if e.kind == "spill")
    rl = next(e for e in g.events if e.kind == "reload" and e.value == sp.value)
    home = {"a register": "a register", "spill": f"its spill slot {sp.where}"}
    rows = [("a", f"Just after {sp.value} is computed"), ("b", f"Just after the allocator parks {sp.value}"), ("c", f"Just after {sp.value} is reloaded for its use")]
    truth = {("a", "home"): "a register", ("b", "home"): f"its spill slot {sp.where}", ("c", "home"): "a register"}
    ok = ui.grid_task(ctx.inst, "homes", rows, [("home", "Where the value lives", ("a register", f"its spill slot {sp.where}", "the variable's cell F0.slot0"))], truth, principle="A value is computed into a register, parked in a spill slot while it is out of the way, and loaded back before its next use.")
    if not ok:
        return
    items = [ui.Item("Does parking a value change what the program means?", (NO, YES), NO, "A spill moves the value; it does not change it."),
             ui.Item(f"After the reload, is the spill slot {sp.where} still valid for {sp.value}?", (YES, NO), YES, "The copy in the spill slot is still an exact copy: a value is never changed once it is defined."),
             ui.Item("How many registers hold the value at any one moment?", ("at most one", "always two", "none", "all six"), "at most one", "A value lives in one register or in memory at a time (its canonical copy may also stay valid).")]
    solved = ui.choice_task(ctx.inst, "homes_q", items)
    ctx.complete_if(solved, "Followed one value through three different homes.")


def repair_the_broken_storage_map(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair the Broken Storage Map", "This build gave the two variables spelled x the same cell. Find which variables collide in the broken map, then see why a map keyed by spelling is wrong.")
    p = mk.prog("a14_shadow")
    bad = CG.BackendPolicy(defects=(CG.D_NAME_COLLAPSE,))
    cell_bad = {sid: CG.slot_for(p, sid, bad) for sid, _ in p.symbol_cells}
    ui.show_source(p.source)
    rows = [{"Variable": _label_of(p, sid), "Cell in the broken map": cell_bad[sid]} for sid, _ in p.symbol_cells]
    st.dataframe(rows, hide_index=True, width="stretch")
    share = frozenset(sid for sid, c in cell_bad.items() if sum(1 for c2 in cell_bad.values() if c2 == c) > 1)
    ok = ui.fact_table_task(ctx.inst, "share", [("share", "Variables that share a cell in the broken map")], tuple(sid for sid, _ in p.symbol_cells), {"share": share}, labels={sid: _label_of(p, sid) for sid, _ in p.symbol_cells},
                            principle="Two variables share a cell when their rows show the same cell.")
    if not ok:
        return
    ga = mk.art("a14_shadow", allocation=MEM, optimize=False)
    bg = CG.generate(ga.optimized, bad)
    be = EQ.compare(bg)
    items = [ui.Item("What does the broken build print?", mk.output_choices_(be.target.output, "5, 5", "9, 9"), ", ".join(be.target.output), "Both prints read the same cell, so both see the later value."),
             ui.Item("What does the IR print?", mk.output_choices_(be.source.output, "5, 5", "9, 9"), ", ".join(be.source.output), "The IR keeps the two variables apart."),
             ui.Item("What is the mistake? (hand-stated)", ("the map identifies variables by spelling instead of by declaration", "the machine has too few registers", "the parser accepted the program", "PRINT is wrong"), "the map identifies variables by spelling instead of by declaration", "Shadowing makes two different variables share a spelling."),
             ui.Item("What is the repair?", ("key the map on each variable's unique identity", "rename the variables in the source", "use more registers", "drop the inner block"), "key the map on each variable's unique identity", "The identity is what the earlier stages already compute.")]
    solved = ui.choice_task(ctx.inst, "share_q", items)
    ctx.complete_if(solved, "Found the collision and the cause of a broken storage map.")


def measure_the_baseline(ctx: mk.Ctx) -> None:
    ctx.header("📏", "Measure the Baseline", "Record what the memory-only backend costs for a longer chain of computations. Later missions measure the register backend against this baseline.")
    a = mk.art("a14_chain", allocation=MEM, optimize=False)
    c = MC.cost_of(a.run)
    ui.show_source(a.baseline.source)
    pitems = [ui.PItem("Static instructions in the listing", mk.numeric_options(c.static, 12, 30, 80), str(c.static)), ui.PItem("Machine steps executed", mk.numeric_options(c.dynamic, 12, 30, 80), str(c.dynamic)),
              ui.PItem("LOADs executed", mk.numeric_options(c.loads, 6, 20, 40), str(c.loads)), ui.PItem("STOREs executed", mk.numeric_options(c.stores, 6, 20, 40), str(c.stores))]
    ok = ui.prediction_task(ctx.inst, "base", pitems, reveal=lambda: st.dataframe([{"Static": c.static, "Steps": c.dynamic, "Loads": c.loads, "Stores": c.stores, "Spill stores": c.spill_stores, "Status": MC.STATUS_TEXT[c.status]}], hide_index=True, width="stretch"))
    if not ok:
        return
    items = [ui.Item("Does the memory-only listing ever spill?", (NO, YES), mk.yes_no(c.spill_stores > 0), "It never needs to: every value already has a memory home."),
             ui.Item("Does this baseline give the right output?", (YES, NO), mk.yes_no(a.equivalence.equivalent), "It is equivalent to the IR."),
             ui.Item("What will the register backend try to reduce?", ("loads and stores, without changing behavior", "the number of variables", "the observable output", "the IR"), "loads and stores, without changing behavior", "Memory traffic is the cost it attacks; behavior is the constraint.")]
    solved = ui.choice_task(ctx.inst, "base_q", items)
    ctx.complete_if(solved, "Recorded the cost of the memory-only baseline.")


def storage_mapping_review(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Storage Mapping Review", "Review the storage contract. Select every statement that is true of how this backend gives values homes.")
    stm = {"every variable has one cell, chosen by its declaration": True, "a variable's cell can be chosen by its spelling": False, "a temporary has its own F0.tempN cell": True, "a register is the permanent home of a value": False,
           "a value that outlives its block must reach memory before the block ends": True, "registers are assumed to survive a branch": False, "a spilled value keeps its meaning while parked": True,
           "two variables spelled alike share a cell": False, "the memory-only backend is a correct baseline": True}
    truth = frozenset(k for k, v in stm.items() if v)
    ok = ui.fact_table_task(ctx.inst, "review", [("true", "True statements about the storage contract")], tuple(stm), {"true": truth}, principle="Check each statement against what you read, built and measured in this mission.")
    if not ok:
        return
    items = [ui.Item("What is the canonical home of a program variable?", ("its F0.slotN cell", "a register", "its spelling", "the spill area"), "its F0.slotN cell", "The storage map assigns it once."),
             ui.Item("What keeps the storage map correct under shadowing?", ("keying every variable on its unique identity", "never reusing names", "using more registers", "avoiding blocks"), "keying every variable on its unique identity", "Identity, not spelling, picks the cell.")]
    items.append(ui.Item("Transfer: the language lets blocks nest much deeper and reuse names more often. What does the storage map need?", ("nothing new: it is keyed by each variable's identity, however often names repeat", "a cell per spelling, shared by every scope", "one cell for each block", "a register for each name"), "nothing new: it is keyed by each variable's identity, however often names repeat", "Identity, not spelling, picks the cell, so deeper nesting only means more variables."))
    solved = ui.choice_task(ctx.inst, "review_q", items)
    ctx.complete_if(solved, "Filed the target storage contract.")
    mk.save_to_forge(ctx, principles=(("STORAGE_BY_IDENTITY", "Every variable has one canonical cell chosen by its identity, every temporary has its own cell, and a value that outlives its block must reach memory before the block ends."),),
                     model=True, verified=("cc14_storage", mk.prog("a14_shadow_calc"), CG.MEMORY_POLICY))


MODES = {"value_is_not_a_register": value_is_not_a_register, "read_the_storage_map": read_the_storage_map, "build_a_target_storage_map": build_a_target_storage_map, "the_memory_only_backend": the_memory_only_backend,
         "follow_a_temporary": follow_a_temporary, "what_can_stay_in_a_register": what_can_stay_in_a_register, "storage_at_a_block_boundary": storage_at_a_block_boundary,
         "shadowing_changes_identity": shadowing_changes_identity, "same_value_different_home": same_value_different_home, "repair_the_broken_storage_map": repair_the_broken_storage_map,
         "measure_the_baseline": measure_the_baseline, "storage_mapping_review": storage_mapping_review}
render, is_complete = mk.component(NAMESPACE, MODES)
