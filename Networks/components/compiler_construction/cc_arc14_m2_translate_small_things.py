"""Mission 14.2 "Translate the Small Things": instruction selection, one IR instruction at a time.

Stage modes (config["mode"]):

    one_ir_instruction 14.2.1     constants_need_destination 14.2.2   names_need_storage 14.2.3     arithmetic_lowering 14.2.4
    unary_boolean_values 14.2.5   comparison_lowering 14.2.6          io_lowering 14.2.7            template_or_mistake 14.2.8
    trace_the_provenance 14.2.9   build_the_tiny_emitter 14.2.10      run_the_lowered_fragment 14.2.11  lowering_review 14.2.12

The learner translates the small things (a constant, a variable, an operator, a comparison, a print) with the MEMORY-ONLY backend - the simplest correct translation, in which every value lives in memory - and
learns that each translation is a rule with a reason, that a plausible-looking listing can be wrong, and that every target instruction can be traced back to the IR instruction that produced it.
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

NAMESPACE = "cc_arc14_m2"
YES, NO = mk.YES, mk.NO
MEM = CG.MEMORY


def _lowered(lines: list[str]):
    """The memory-only generation of a hand-written IR fragment (a real build, never typed-in text)."""
    return CG.generate(from_lines(lines), CG.MEMORY_POLICY)


def one_ir_instruction(ctx: mk.Ctx) -> None:
    ctx.header("1️⃣", "One IR Instruction", "Translation starts small: one IR instruction becomes one or more target instructions. Here is the IR for a tiny program and the ForgeASM the memory-only backend makes from it.")
    a = mk.art("a14_sum", allocation=MEM, optimize=False)
    g = a.gen
    ui.show_source(a.baseline.source)
    V.translation_ladder(ctx.inst, g, name="ladder")
    k = next(i for i, x in enumerate(a.optimized.instructions) if x.kind == ir.CONST)
    rows = [p for p in g.prov if p.ir_index == k]
    items = [ui.Item(f"How many ForgeASM instructions does `{a.optimized.instructions[k].text()}` become?", mk.numeric_options(len(rows), 1, 3, 4), str(len(rows)), "Count the ladder rows for this IR instruction."),
             ui.Item(f"Which opcode puts the constant into a register for `{a.optimized.instructions[k].text()}`?", ("LI", "LOAD", "MOV", "ADD"), g.items[rows[0].aid].op, "A constant is an immediate: it is loaded with LI, not read from memory."),
             ui.Item("What does the SECOND instruction of that pair do?", ("stores the register to the temporary's memory location", "prints the value", "jumps to the next instruction", "adds the value to R0"), "stores the register to the temporary's memory location", "The memory-only backend keeps every temporary in its own memory location."),
             ui.Item("Is the ForgeIR instruction itself something ForgeCPU can execute?", (NO, YES), NO, "No instruction named CONST exists in the instruction table.")]
    solved = ui.choice_task(ctx.inst, "one", items)
    ctx.complete_if(solved, "Translated one IR instruction and saw what it became.")


def constants_need_destination(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Constants Need a Destination", "A constant has a value but no place. The translation chooses a register to put it in and a location to keep it. Decide the immediate the backend uses for each constant.")
    cases = ["7", "0", "-3", "true", "false"]
    truth, rows = {}, []
    for k, c in enumerate(cases):
        g = _lowered([f"CONST t0, {c}", "PRINT t0"])
        li = next(i for i in g.items if isinstance(i, ISA.Instr) and i.op == "LI")
        truth[(str(k), "imm")] = str(li.imm)
        rows.append((str(k), f"CONST t0, {c}"))
    ok = ui.grid_task(ctx.inst, "imm", rows, [("imm", "The backend writes LI R0, ...", ("7", "0", "-3", "1", "-1", "3"))], truth, principle="Integers keep their value; a boolean is 0 for false and 1 for true.")
    if not ok:
        return
    g = _lowered(["CONST t0, 7", "PRINT t0"])
    items = [ui.Item("Where does the memory-only backend keep the value of t0 after `LI R0, 7`?", ("in F0.temp0, the location reserved for t0", "only in R0", "in F0.slot0", "nowhere"), "in F0.temp0, the location reserved for t0", "STORE F0.temp0, R0 follows the LI."),
             ui.Item("How many registers does translating `CONST t0, 7` use?", mk.numeric_options(len(mk.regs_used(_lowered(["CONST t0, 7"]))), 1, 2, 3), str(len(mk.regs_used(_lowered(["CONST t0, 7"])))), "Only R0 is named by the pair LI / STORE."),
             ui.Item("Is `true` stored as the word true? (hand-stated)", (NO, YES), NO, "Registers and memory hold bare integers; the type tag on PRINT is how the machine knows to show a boolean.")]
    solved = ui.choice_task(ctx.inst, "imm_q", items)
    ctx.complete_if(solved, "Chose the immediate and the home for each constant.")


def names_need_storage(ctx: mk.Ctx) -> None:
    ctx.header("🏠", "Names Need Storage", "A program variable is a name in the source, but the machine needs a location. The storage map assigns every variable an F0.slot cell; READ and WRITE become LOAD and STORE of that cell.")
    a = mk.art("a14_sum", allocation=MEM, optimize=False)
    g, p = a.gen, a.optimized
    names = CG.names_of(p)
    ui.show_source(p.source)
    ui.show_ir(p, "ForgeIR")
    rows = [(sid, f"the variable {names.get(sid, sid)} ({sid})") for sid, _ in p.symbol_cells]
    truth = {(sid, "loc"): cell for sid, cell in p.symbol_cells}
    cells = tuple(cell for _, cell in p.symbol_cells) + ("F0.slot7", "F0.temp0")
    ok = ui.grid_task(ctx.inst, "cells", rows, [("loc", "Its storage location", cells)], truth, principle="Read the storage map: the variables are numbered in the order the source declares them.")
    if not ok:
        return
    k = next(i for i, x in enumerate(p.instructions) if x.kind == ir.WRITE)
    w = [q for q in g.prov if q.ir_index == k and g.items[q.aid].op == "STORE"][0]
    items = [ui.Item(f"The IR instruction `{p.instructions[k].text()}` (a WRITE) becomes which kind of instruction on the variable's cell?", ("STORE", "LOAD", "MOV", "PRINT"), g.items[w.aid].op, "A WRITE puts a value INTO the variable's cell; STORE writes memory."),
             ui.Item("A READ of a variable becomes which instruction?", ("LOAD", "STORE", "LI", "ADD"), "LOAD", "A READ copies the variable's cell into a register."),
             ui.Item("Are variable cells and temporary cells the same locations?", (NO, YES), NO, "Variables live at F0.slotN, temporaries at F0.tempN: different regions of memory."),
             ui.Item("How many variable cells does this program need?", mk.numeric_options(len(p.symbol_cells), 1, 3, 4), str(len(p.symbol_cells)), "One per variable.")]
    solved = ui.choice_task(ctx.inst, "cells_q", items)
    ctx.complete_if(solved, "Mapped variables to storage and READ / WRITE to LOAD / STORE.")


def arithmetic_lowering(ctx: mk.Ctx) -> None:
    ctx.header("➕", "Arithmetic Lowering", "Each arithmetic operator in the IR has one opcode on the target. Match them, then check the part that is easy to get wrong: the ORDER of the operands.")
    ops = ("+", "-", "*", "/")
    rows = [(o, f"BIN t2, t0, {o}, t1") for o in ops]
    truth = {(o, "op"): ISA.BIN_OPCODE[o] for o in ops}
    ok = ui.grid_task(ctx.inst, "ops", rows, [("op", "The target opcode", ("ADD", "SUB", "MUL", "DIV", "NEG", "AND"))], truth, principle="Each IR operator has one target opcode of the same meaning.")
    if not ok:
        return
    g = mk.gen("a14_order", allocation=MEM, optimize=False)
    p = mk.art("a14_order", allocation=MEM, optimize=False).optimized
    k = next(i for i, x in enumerate(p.instructions) if x.kind == "BIN" and x.op == "-")
    ui.show_ir(p, "ForgeIR", marks={k: "the subtraction"})
    ui.show_asm(g.items, "ForgeASM (memory-only)")
    sub = next(g.items[q.aid] for q in g.prov if q.ir_index == k and q.rule == CG.R_ARITH)
    lhs = next(g.items[q.aid] for q in g.prov if q.ir_index == k and q.rule == CG.R_TEMP_LOAD)
    items = [ui.Item(f"For `{p.instructions[k].text()}`, which register holds the LEFT operand when the SUB executes (first source)?", (sub.ra, sub.rb, "R2", "R5"), sub.ra, "SUB computes its first source minus its second, and the first source must be the left operand."),
             ui.Item("If the two source registers were swapped, what would 9 - 4 compute?", ("4 - 9 = -5", "9 - 4 = 5", "13", "36"), "4 - 9 = -5", "The machine subtracts in the order the instruction names."),
             ui.Item("Which operators are COMMUTATIVE (the swap would not matter)?", ("+ and *", "- and /", "all four", "none"), "+ and *", "Order matters for subtraction and division only."),
             ui.Item("Where is the result of the SUB written?", (sub.rd, "R0", "F0.slot0", "R5"), sub.rd, "The destination is the first register named.")]
    solved = ui.choice_task(ctx.inst, "order", items)
    ctx.complete_if(solved, "Matched operators to opcodes and kept the operand order.")


def unary_boolean_values(ctx: mk.Ctx) -> None:
    ctx.header("🔘", "Unary and Boolean Values", "Booleans are 0 and 1 in a register. Predict what each boolean operation produces, then run the real lowered program.")
    a = mk.art("a14_bool", allocation=MEM, optimize=False)
    ui.show_source(a.baseline.source)
    out = a.run.final.output_text()
    pitems = [ui.PItem("`print(p && q)` prints", ("true", "false"), out[0]), ui.PItem("`print(p || q)` prints", ("true", "false"), out[1]), ui.PItem("`print(!q)` prints", ("true", "false"), out[2])]
    ok = ui.prediction_task(ctx.inst, "bool", pitems, reveal=lambda: ui.show_asm(a.gen.items, "ForgeASM (memory-only)"))
    if not ok:
        return
    ins = mk.instrs(a.gen)
    items = [ui.Item("Which target opcode lowers `&&`?", ("AND", "OR", "ADD", "MUL"), "AND", "The eager boolean conjunction maps to AND on 0/1 values."),
             ui.Item("Which opcode lowers `!`?", ("NOT", "NEG", "SUB", "CMPEQ"), "NOT", "NOT maps 0 to 1 and everything else to 0."),
             ui.Item("How many of the PRINT instructions carry the bool tag?", mk.numeric_options(sum(1 for i in ins if i.op == "PRINT" and i.ty == "bool"), 0, 1, 3), str(sum(1 for i in ins if i.op == "PRINT" and i.ty == "bool")), "Every printed boolean carries it: the register itself only holds 0 or 1."),
             ui.Item("Does `&&` short-circuit (skip the right operand) in this lowering? (hand-stated)", (NO, YES), NO, "Both operands are computed first; the lowering is the eager AND.")]
    solved = ui.choice_task(ctx.inst, "bool_q", items)
    ctx.complete_if(solved, "Lowered the boolean operations and read the tags.")


def comparison_lowering(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Comparison Lowering", "A comparison produces a 0 or a 1. Match each comparison to its opcode, then predict the results when the two values are EQUAL - the case where the strict and non-strict forms differ.")
    ops = ("<", "<=", ">", ">=", "==", "!=")
    truth = {(o, "op"): ISA.BIN_OPCODE[o] for o in ops}
    ok = ui.grid_task(ctx.inst, "cmp", [(o, f"BIN t2, t0, {o}, t1") for o in ops], [("op", "The target opcode", tuple(ISA.COMPARE))], truth, principle="The six comparisons have six opcodes: LT, LE, GT, GE, EQ, NE.")
    if not ok:
        return
    a = mk.art("a14_equal_compare", allocation=MEM, optimize=False)
    ui.show_source(a.baseline.source)
    out = a.run.final.output_text()
    pitems = [ui.PItem(f"With a = b = 4, `{s}` prints", ("true", "false"), out[k]) for k, s in enumerate(("a < b", "a <= b", "a > b", "a >= b"))]
    ok2 = ui.prediction_task(ctx.inst, "equal", pitems, reveal=lambda: ui.show_asm(a.gen.items, "ForgeASM"))
    if not ok2:
        return
    items = [ui.Item("What does CMPLT put in the destination when its two sources are equal?", ("0", "1", "the difference", "nothing"), "0", "Strictly less is false for equal values."),
             ui.Item("If the backend used CMPLE where the IR says <, which input would expose the mistake?", ("equal values", "a large first value", "a negative second value", "none"), "equal values", "CMPLE and CMPLT agree except when the operands are equal.")]
    solved = ui.choice_task(ctx.inst, "equal_q", items)
    ctx.complete_if(solved, "Lowered comparisons and found the boundary case that tells strict from non-strict.")


def io_lowering(ctx: mk.Ctx) -> None:
    ctx.header("🖨️", "I/O Lowering", "Output is observable behavior, so it must come out the same. PRINT needs to know how to SHOW the value; and a source language with no input never needs the target's READ.")
    a_int, a_bool = mk.art("a14_sum", allocation=MEM, optimize=False), mk.art("a14_compare", allocation=MEM, optimize=False)
    ui.show_asm(a_int.gen.items, "Listing 1: a program that prints a sum")
    ui.show_asm(a_bool.gen.items, "Listing 2: a program that prints comparisons")
    pi = next(i for i in mk.instrs(a_int.gen) if i.op == "PRINT")
    pb = next(i for i in mk.instrs(a_bool.gen) if i.op == "PRINT")
    items = [ui.Item("How is an integer printed in the target listing?", (pi.text(), pi.text().replace("int", "bool"), "PRINT with no register", "WRITE R0"), pi.text(), "The tag after the register says how to show the value."),
             ui.Item("How is a comparison result printed?", (pb.text(), pb.text().replace("bool", "int"), "PRINT with no register", "WRITE R0"), pb.text(), "A comparison is a boolean: PRINT carries the bool tag."),
             ui.Item("Register R0 holds 1. What does `PRINT R0 ;bool` show?", ("true", "1", "false", "R0"), "true", "The tag turns the 1 into true when it is shown."),
             ui.Item("Does any listing here contain a READ instruction?", (NO, YES), mk.yes_no(any(i.op == "READ" for g_ in (a_int.gen, a_bool.gen) for i in mk.instrs(g_))), "ForgeLang has no input, so the backend never emits the target's READ (the IR's READ copies a variable, which is a LOAD)."),
             ui.Item("Why must the type tag exist? (hand-stated)", ("registers hold bare integers: the value alone does not say int or bool", "the machine is slow without it", "tags make the listing shorter", "the tag chooses the register"), "registers hold bare integers: the value alone does not say int or bool", "The backend recovers the static type and records it on the PRINT.")]
    solved = ui.choice_task(ctx.inst, "io", items)
    ctx.complete_if(solved, "Lowered output and saw why it carries a type tag.")


def template_or_mistake(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "Template or Mistake?", "Three listings were produced for the same IR. Some follow the contract and some do not. Judge each by running it against the IR - not by how it looks.")
    pid = "a14_order"
    v = mk.variants(pid, CG.D_SWAP_NONCOMMUTATIVE, CG.D_WRONG_SLOT, allocation=MEM, optimize=False)
    items_ = [("faithful", v["faithful"]), ("swap", v.get(CG.D_SWAP_NONCOMMUTATIVE)), ("slot", v.get(CG.D_WRONG_SLOT))]
    items_ = [(k, g) for k, g in items_ if g is not None]
    ui.show_source(mk.art(pid, allocation=MEM, optimize=False).baseline.source)
    rows, truth = [], {}
    labels = ("Listing A", "Listing B", "Listing C")
    for (k, g), lab in zip(items_, labels):
        rows.append((k, lab + ":  " + "  ;  ".join(i.text() for i in mk.instrs(g)[:9]) + "  ..."))
        truth[(k, "v")] = "keeps the observable behavior" if EQ.compare(g).equivalent else "changes the observable behavior"
    ok = ui.grid_task(ctx.inst, "judge", rows, [("v", "Judged by running it", ("keeps the observable behavior", "changes the observable behavior"))], truth, principle="Run each listing and compare its output and final values with the IR's; a listing that looks fine can still be wrong.")
    if not ok:
        return
    bad = [g for k, g in items_ if not EQ.compare(g).equivalent]
    items = [ui.Item("How many of the three listings are correct translations?", mk.numeric_options(len(items_) - len(bad), 0, 1, 3), str(len(items_) - len(bad)), "Count the rows judged 'keeps the observable behavior'."),
             ui.Item("Is a listing correct because it uses only valid instructions? (hand-stated)", (NO, YES), NO, "A wrong listing is still a valid program; it is judged by what it does."),
             ui.Item("What decides whether a translation is a mistake?", ("the observable behavior differs from the IR's", "it has more instructions", "it uses another register", "it is not the one the generator usually makes"), "the observable behavior differs from the IR's", "Only a behavior difference is a mistake.")]
    solved = ui.choice_task(ctx.inst, "judge_q", items)
    ctx.complete_if(solved, "Judged listings by their behavior, not their look.")


def trace_the_provenance(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Trace the Provenance", "Every instruction in a generated listing was made FROM an IR instruction by a rule. That link is its provenance. Use it to say where four listing lines came from.")
    a = mk.art("a14_calc", allocation=MEM, optimize=False)
    g = a.gen
    V.assembly_listing_annotator(ctx.inst, g, name="annot", selectable=True)
    p = a.optimized
    pcs = {aid: pc for pc, aid in enumerate(g.instr_aids())}
    picks = [q for q in g.prov if g.items[q.aid].op in ("SUB", "DIV", "MUL")][:2] + [q for q in g.prov if g.items[q.aid].op == "PRINT"][:1] + [q for q in g.prov if g.items[q.aid].op == "LI"][:1]
    rows = [(str(q.aid), f"PC {pcs[q.aid]}: {g.items[q.aid].text()}") for q in picks]
    truth = {(str(q.aid), "ir"): str(q.ir_index) for q in picks}
    opts = tuple(str(i) for i in sorted({q.ir_index for q in picks} | {1, 3, 5, 7}))
    ok = ui.grid_task(ctx.inst, "prov", rows, [("ir", "Made from IR instruction number", opts)], truth, principle="Find the IR instruction with the same operator or the same operand; the annotator shows each line's origin.")
    if not ok:
        return
    q0 = picks[0]
    items = [ui.Item(f"The line `{g.items[q0.aid].text()}` was chosen by which rule?", tuple(dict.fromkeys([q0.rule, CG.R_TEMP_LOAD, CG.R_CONST, CG.R_PRINT])), q0.rule, "The annotator shows the rule id; the rule table explains it."),
             ui.Item("Can one IR instruction produce several target instructions?", (YES, NO), YES, "Yes: loads, the operation and a store may all come from one IR instruction."),
             ui.Item("What is provenance FOR? (hand-stated)", ("tracing a wrong target instruction back to the IR instruction and rule that made it", "making the listing shorter", "choosing registers", "printing output"), "tracing a wrong target instruction back to the IR instruction and rule that made it", "It is the thread a debugger pulls to find the cause.")]
    solved = ui.choice_task(ctx.inst, "prov_q", items)
    ctx.complete_if(solved, "Traced target instructions back to the IR instructions that produced them.")


def build_the_tiny_emitter(ctx: mk.Ctx) -> None:
    ctx.header("🏗️", "Build the Tiny Emitter", "Translate this IR fragment yourself, following the memory-only rules: every value goes through memory. Your listing is correct when it prints what the IR prints.")
    lines = ["CONST t0, 6", "CONST t1, 7", "BIN t2, t0, *, t1", "PRINT t2"]
    p = from_lines(lines)
    ui.show_ir(p, "IR fragment")
    expected = EQ.source_observable(p).output
    ok, cur = ui.assemble_task(ctx.inst, "emit", lambda items: mk.prints(items, *expected), goal_text=f"a listing that prints {', '.join(expected)} and HALTs", ops=("LI", "LOAD", "STORE", "MUL", "ADD", "MOV", "PRINT", "HALT"),
                               locations=("F0.temp0", "F0.temp1", "F0.temp2"), principle="Put each constant in a register (LI), keep it in its temporary's location (STORE), bring both operands back (LOAD), multiply, store the result, load it and PRINT it; end with HALT.", reference=tuple(_lowered(lines).items))
    if not ok:
        return
    ref = [i.text() for i in mk.instrs(_lowered(lines))]
    mine = [i.text() for i in cur if isinstance(i, ISA.Instr)]
    items = [ui.Item("How many instructions does the generator's own memory-only listing have for this fragment?", mk.numeric_options(len(ref), 5, 8, 12), str(len(ref)), "Two LI/STORE pairs, two LOADs, the MUL, its STORE, a LOAD and a PRINT, then HALT."),
             ui.Item("Is your listing required to be identical to the generator's?", (NO, YES), NO, "It must be observably equivalent; the same registers or the same length are not required."),
             ui.Item("Which part of your listing does the equivalence check look at?", ("the output, the final status and the final values", "the register names", "the number of lines", "the order of the opcodes"), "the output, the final status and the final values", "Equivalence is about behavior.")]
    solved = ui.choice_task(ctx.inst, "emit_q", items)
    ctx.complete_if(solved, "Built a correct translation of an IR fragment by hand.")


def run_the_lowered_fragment(ctx: mk.Ctx) -> None:
    ctx.header("▶️", "Run the Lowered Fragment", "A translation is a claim about behavior. Run the lowered program on ForgeCPU and compare it with the IR run, side by side.")
    a = mk.art("a14_calc", allocation=MEM, optimize=False)
    ok, sess = ui.machine_task(ctx.inst, "run", a.gen.items, lambda s: s.state.status == MC.HALTED, goal_text="run the lowered program until it HALTs")
    if not ok:
        return
    eq = a.equivalence
    items = [ui.Item("What did the IR print?", mk.output_choices_(eq.source.output, "0", "15"), ", ".join(eq.source.output), "Run the IR on the ForgeIR machine: the value of c * 3 - d."),
             ui.Item("What did ForgeCPU print?", mk.output_choices_(eq.target.output, "0", "15"), ", ".join(eq.target.output), "Read the output of the run above."),
             ui.Item("Verdict of the equivalence check?", ("EQUIVALENT", "DIFFERENT", "UNDETERMINED"), eq.status, "The two observable behaviors are compared field by field."),
             ui.Item("How many machine steps did the lowered run take?", mk.numeric_options(a.run.final.steps, 5, 10, 40), str(a.run.final.steps), "Read the step count of the finished run.")]
    solved = ui.choice_task(ctx.inst, "run_q", items)
    ctx.complete_if(solved, "Ran a lowered program and compared it with the IR.")


def lowering_review(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Lowering Review", "Review the table of selection rules. Select every statement that is true of instruction selection in this backend.")
    stm = {"each IR operator maps to exactly one target opcode": len(ISA.BIN_OPCODE) == 12, "a constant is loaded with LI": True, "a variable's READ becomes a LOAD of its F0.slot cell": True,
           "the order of a SUB's source registers does not matter": False, "a boolean register holds the word true or false": False, "a comparison result is 0 or 1": True,
           "a correct listing must have the same instructions as the IR": False, "every target instruction has a provenance record": all(p.rule in CG.SELECTION_RULES for p in mk.gen("a14_calc", allocation=MEM, optimize=False).prov),
           "an unusual-looking listing is a mistake": False}
    truth = frozenset(k for k, v in stm.items() if v)
    gm = mk.gen("a14_calc", allocation=MEM, optimize=False)
    V.translation_ladder(ctx.inst, gm, name="ladder")
    used = sorted({q.rule for q in gm.prov if q.rule != CG.R_LABEL})
    ok = ui.fact_table_task(ctx.inst, "review", [("true", "True statements about instruction selection")], tuple(stm), {"true": truth}, principle="Check each statement against what you built and ran in this mission.")
    if not ok:
        return
    items = [ui.Item("How many DIFFERENT selection rules did the memory-only backend use to translate this program?", mk.numeric_options(len(used), 3, 6, 12), str(len(used)), "Count the rows of the rule table under the ladder."),
             ui.Item("What stays the same however instructions are selected?", ("the observable behavior", "the registers used", "the listing length", "the instruction names"), "the observable behavior", "That is the contract.")]
    items.append(ui.Item("Transfer: the IR gains a remainder operator. What must the backend define for it?", ("its target instruction or sequence, the operand order, and what happens when the divisor is zero", "nothing: every operator is lowered the same way", "only the name of the opcode", "only the type tag of the result"), "its target instruction or sequence, the operand order, and what happens when the divisor is zero", "A new operator is a new rule: opcode, operand order and fault behavior all belong to it."))
    solved = ui.choice_task(ctx.inst, "review_q", items)
    ctx.complete_if(solved, "Reviewed instruction selection and filed the rules.")
    mk.save_to_forge(ctx, principles=(("SELECTION_IS_RULES", "Instruction selection is a table of rules, one per IR kind; each emitted instruction records the rule and the IR instruction that made it; operand order is part of the rule."),),
                     model=True, policy=CG.MEMORY_POLICY, verified=("cc14_selection", mk.prog("a14_calc"), CG.MEMORY_POLICY))


MODES = {"one_ir_instruction": one_ir_instruction, "constants_need_destination": constants_need_destination, "names_need_storage": names_need_storage, "arithmetic_lowering": arithmetic_lowering,
         "unary_boolean_values": unary_boolean_values, "comparison_lowering": comparison_lowering, "io_lowering": io_lowering, "template_or_mistake": template_or_mistake,
         "trace_the_provenance": trace_the_provenance, "build_the_tiny_emitter": build_the_tiny_emitter, "run_the_lowered_fragment": run_the_lowered_fragment, "lowering_review": lowering_review}
render, is_complete = mk.component(NAMESPACE, MODES)
