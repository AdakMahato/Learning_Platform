"""Mission 9.4 "Names Become Operands": carrying semantic identity from the Arc 7/8 handoff into the IR.

Stage modes (config["mode"]):

    map_symbols        9.4.1    lower_declaration  9.4.2    lower_read         9.4.3
    lower_assignment   9.4.4    print_identifier   9.4.5    trace_initializer  9.4.6
    shadowing          9.4.7    nested_scope_ir    9.4.8    wrong_symbol_fault 9.4.9
    abstract_storage   9.4.10   reject_invalid     9.4.11   generalize_identity 9.4.12

"The spelling may disappear. The identity must survive."
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_handoff as hand
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_mission_kit as mk
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_queries as Q
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction import cc_arc9_validator as va

NAMESPACE = "cc_arc9_m4"


def _sym_options(p: P.IRProgram) -> tuple[str, ...]:
    out = []
    for s in p.view.symbols:
        line = Q.line_col(p.source, p.view.node(s.decl_node).span[0])[0]
        out.append(f"{s.sid}  ({s.name} : {s.type}, declared on line {line})")
    return tuple(out)


def _sym_label(p: P.IRProgram, sid: str) -> str:
    return next(o for o in _sym_options(p) if o.startswith(sid + "  "))


def map_symbols(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Map Source Names to Semantic Symbols", "Arc 7/8 already bound every name occurrence to a symbol. Read the bindings off the program.")
    p = ctx.prog("two_vars")
    ui.show_source(p.source)
    opts = _sym_options(p)
    uses = [(n, vn) for n, vn in p.view.nodes if vn.kind == "Identifier"]
    decls = [(n, vn) for n, vn in p.view.nodes if vn.kind == "Declaration"]
    items = []
    for n, vn in decls:
        line, col = Q.line_col(p.source, vn.span[0])
        items.append(ui.Item(f"Which symbol does the declaration of `{vn.name}` on line {line} create?", opts, _sym_label(p, p.view.symbol_of(n).sid), "A declaration creates a new symbol: look for the symbol whose declaring node is this declaration."))
    for n, vn in uses:
        line, col = Q.line_col(p.source, vn.span[0])
        items.append(ui.Item(f"Which symbol does the `{vn.name}` at line {line}, column {col} refer to?", opts, _sym_label(p, p.view.symbol_of(n).sid), "A use refers to the symbol created by the declaration that binds it - not to one that merely shares the spelling."))
    solved = ui.choice_task(ctx.inst, "map", items)
    ctx.complete_if(solved, "Mapped names to semantic symbols.")
    mk.explore(ctx, "the symbol operand lens", V.symbol_operand_lens, p)


def lower_declaration(ctx: mk.Ctx) -> None:
    ctx.header("📥", "Lower a Declaration", "`int x = 3;` first produces the value, then WRITEs it to the symbol `x` names. The first instruction is already emitted; build the WRITE.")
    p = ctx.prog("read_print")
    ui.show_source(p.source)
    ui.show_ir(ir.IRUnit(p.unit.instructions[:1], p.unit.symbols), "Already emitted")
    solved = mk.builder(ctx, "decl", "read_print", 1)
    ctx.complete_if(solved, "Lowered a declaration to a WRITE of its symbol.")


def lower_read(ctx: mk.Ctx) -> None:
    ctx.header("📤", "Lower a READ", "In `x + y` the second operand is `y`. Build the READ for `y`: choose the symbol `y` names, not merely a symbol.")
    p = ctx.prog("two_vars")
    ui.show_source(p.source)
    ui.show_ir(ir.IRUnit(p.unit.instructions[:5], p.unit.symbols), "Already emitted (through the READ of `x`)")
    solved = mk.builder(ctx, "read", "two_vars", 5)
    ctx.complete_if(solved, "Built a READ of the correct symbol.")


def lower_assignment(ctx: mk.Ctx) -> None:
    ctx.header("✏️", "Lower an Assignment", "`x = x + 1;` reads `x`, computes, and WRITEs the result back to the SAME symbol. The earlier statement already used t0; continue with fresh temporaries.")
    p = ctx.prog("assign")
    ui.show_source(p.source)
    solved = mk.sequence(ctx, "seq", "assign", 2, 6, title="Your lowering of x = x + 1;")
    ctx.complete_if(solved, "Lowered an assignment: read, compute, write back.")


def print_identifier(ctx: mk.Ctx) -> None:
    ctx.header("🖨️", "Lower print(identifier)", "Printing a variable needs its current value in a temporary first. Lower `print(x);` (t0 is already taken).")
    p = ctx.prog("read_print")
    ui.show_source(p.source)
    solved = mk.sequence(ctx, "seq", "read_print", 2, 4, title="Your lowering of print(x);")
    ctx.complete_if(solved, "Lowered print of an identifier: READ then PRINT.")


def trace_initializer(ctx: mk.Ctx) -> None:
    ctx.header("🧵", "Trace a Declaration's Initializer", "Follow `int y = 4;` through the IR of the two-variable program.")
    p = ctx.prog("two_vars")
    ui.show_source(p.source)
    ui.show_ir(p.unit, "ForgeIR")
    u = p.unit
    y = next(s for s in p.view.symbols if s.name == "y")
    w = next(n for n, i in enumerate(u.instructions) if i.kind == ir.WRITE and i.a.sid == y.sid)
    src_def = u.definitions()[u.instructions[w].b.name]
    items = [ui.Item("Which instruction stores y's initial value?", mk.instr_options(u), mk.instr_label(u, w), "Initialization is a WRITE to the symbol that the declaration of `y` created."),
             ui.Item("Which instruction produced that value?", mk.instr_options(u), mk.instr_label(u, src_def), "The WRITE consumes a temporary: find the instruction that defines it."),
             ui.Item("Which symbol does that WRITE name?", tuple(s.sid for s in p.view.symbols), y.sid, "The declaration of `y` created this symbol - compare it with the other declaration.")]
    solved = ui.choice_task(ctx.inst, "init", items)
    ctx.complete_if(solved, "Traced an initializer from source to WRITE.")


def shadowing(ctx: mk.Ctx) -> None:
    ctx.header("👥", "Shadowing: Two x's, Two Symbols", "Two declarations spelled `x` create two different symbols. Predict which symbol each `print(x)` reads.")
    p = ctx.prog("shadow")
    ui.show_source(p.source)
    reads = [i for i in p.unit.instructions if i.kind == ir.READ]
    syms = tuple(s.sid for s in p.view.symbols)
    items = [ui.PItem("How many different symbols are spelled `x` in this program?", mk.numeric_options(len(p.view.symbols)), str(len(p.view.symbols))),
             ui.PItem("The `print(x)` INSIDE the block reads symbol:", syms, reads[0].a.sid), ui.PItem("The final `print(x)` reads symbol:", syms, reads[1].a.sid),
             ui.PItem("Do the two READ instructions use the same operand?", ("Yes", "No"), "Yes" if reads[0].a.sid == reads[1].a.sid else "No")]
    solved = ui.prediction_task(ctx.inst, "shadow", items, reveal=lambda: ui.show_ir(p.unit, "ForgeIR from the real lowering engine"))
    ctx.complete_if(solved, "Saw that shadowed names keep distinct symbol identities in the IR.")


def nested_scope_ir(ctx: mk.Ctx) -> None:
    ctx.header("🪆", "Build Nested-Scope IR", "Lower the whole shadowing program. The braces will not appear in the IR - the symbol identities do the work.")
    ui.show_source(F.source_of("shadow"))
    solved = mk.sequence(ctx, "seq", "shadow")
    ctx.complete_if(solved, "Lowered nested scopes: no braces, distinct symbols.")


def wrong_symbol_fault(ctx: mk.Ctx) -> None:
    ctx.header("🎭", "Repair a Wrong Symbol Operand", "The `print(x)` inside the block reads the wrong `x`. Diagnose which instruction and which invariant, then repair.")
    broken = mk.seeded("shadow", faults.Fault(faults.WRONG_SYMBOL, 4, "S_1"))
    solved = mk.repair(ctx, "fix", "shadow", broken, 4, va.INVARIANTS["PROVENANCE_MISMATCH"])
    ctx.complete_if(solved, "Repaired a wrong-symbol fault and verified it by re-running the engine.")
    mk.incident_from_repair(ctx, "cc9_wrong_symbol", "Wrong Symbol Operand", "OPERAND_ERROR", "fix", source=F.source_of("shadow"), construct="print(x) inside the block",
                            invariant=va.INVARIANTS["PROVENANCE_MISMATCH"], assumption="Two names with the same spelling can be used interchangeably.",
                            takeaway="The spelling may disappear; the identity must survive. The READ must name the symbol the semantic handoff bound to this occurrence.")


def abstract_storage(ctx: mk.Ctx) -> None:
    ctx.header("🗄️", "Abstract Symbol Storage vs Physical Memory", "`WRITE S_1, t0` records a value for a symbol. Decide what it does - and does not - say.")
    items = [ui.Item("Does `S_1` name a memory address?", ("Yes", "No - it names a semantic symbol"), "No - it names a semantic symbol", "S_1 is an identity carried from the semantic handoff. Nothing in ForgeIR says where any value is stored."),
             ui.Item("What does `WRITE S_1, t0` say?", ("the current value of symbol S_1 becomes the value of t0", "t0 is stored at address 0x1000", "S_1 and t0 are the same thing from now on"), "the current value of symbol S_1 becomes the value of t0",
                     "At this stage a symbol has an abstract current value; how and where it is stored is left open."),
             ui.Item("Who decides where symbols and temporaries live at run time?", ("ForgeIR already does", "a later stage of the compiler", "the source program"), "a later stage of the compiler", "That is a runtime-layout question. ForgeIR deliberately leaves it open so it can be answered separately."),
             ui.Item("Is a symbol the same as its source spelling?", ("Yes", "No"), "No", "Different symbols can share a spelling (shadowing); the identity is what ForgeIR carries.")]
    solved = ui.choice_task(ctx.inst, "abs", items)
    ctx.complete_if(solved, "Separated abstract symbol storage from physical memory.")


def reject_invalid(ctx: mk.Ctx) -> None:
    ctx.header("⛔", "Reject Lowering of an Invalid Semantic State", "Predict, for each source, whether the engine lowers it - and if not, why.")
    sources = [("a valid program", F.source_of("two_vars")), ("a use before its declaration", F.INVALID_SOURCES["use_before_decl"]), ("a duplicate declaration", F.INVALID_SOURCES["duplicate"]), ("unparseable text", F.INVALID_SOURCES["syntax"])]
    for t, s in sources:
        ui.show_source(s, t.upper())
    why = {hand.READY: "it is lowered", hand.BLOCKED_SYNTAX: "the parser did not accept it", hand.BLOCKED_SEMANTICS: "its meaning was not established"}
    opts = tuple(sorted(why.values()))
    items = [ui.PItem(f"{t.capitalize()}: what happens?", opts, why[P.build_program(s).view.status]) for t, s in sources]
    solved = ui.prediction_task(ctx.inst, "rej", items, reveal=lambda: [st.caption(f"{t}: {P.build_program(s).view.status}") for t, s in sources])
    ctx.complete_if(solved, "Saw lowering refuse programs whose meaning was not established.")


def generalize_identity(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Generalize: Name → Entity → Operand", "Put the stages in the order the IDENTITY travels from the source to an instruction operand.")
    items = [("spelling", "the name as the programmer spelled it (`x`)"), ("symbol", "the semantic symbol the binding establishes (`S_4`)"), ("operand", "the symbol operand in READ / WRITE (`READ t2, S_4`)")]
    solved = ui.arrange_task(ctx.inst, "arr", items, ["spelling", "symbol", "operand"])
    ctx.complete_if(solved, "Stated how identity travels from source name to IR operand.")
    mk.save_to_forge(ctx, policies={"symbol_operand_policy": "symbol operands are semantic identities S_<declaring node> carried from the Arc 7/8 handoff; spelling never identifies a symbol; storage is abstract"},
                     principles=(("IDENTITY_SURVIVES", "The spelling may disappear. The identity must survive."),))


MODES = {
    "map_symbols": map_symbols, "lower_declaration": lower_declaration, "lower_read": lower_read, "lower_assignment": lower_assignment, "print_identifier": print_identifier,
    "trace_initializer": trace_initializer, "shadowing": shadowing, "nested_scope_ir": nested_scope_ir, "wrong_symbol_fault": wrong_symbol_fault, "abstract_storage": abstract_storage,
    "reject_invalid": reject_invalid, "generalize_identity": generalize_identity,
}
render, is_complete = mk.component(NAMESPACE, MODES)
