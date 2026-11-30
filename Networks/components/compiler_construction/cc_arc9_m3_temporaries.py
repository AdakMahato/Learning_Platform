"""Mission 9.3 "The Temporary Ledger": making intermediate values concrete.

Stage modes (config["mode"]):

    why_names          9.3.1    def_use_matching   9.3.2    next_temporary     9.3.3
    build_ledger       9.3.4    nested_expression  9.3.5    which_consumed     9.3.6
    detect_reuse       9.3.7    repair_reuse       9.3.8    trace_value        9.3.9
    temp_vs_variable   9.3.10   undefined_temp     9.3.11   every_result       9.3.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_mission_kit as mk
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction import cc_arc9_validator as va

NAMESPACE = "cc_arc9_m3"


def why_names(ctx: mk.Ctx) -> None:
    ctx.header("💭", "Why Do Intermediate Values Need Names?", "After parsing `2 + 3`, the compiler needs a place to put each value before something else can use it. That place needs an explicit identity: a temporary.")
    p = ctx.prog("sum")
    ui.show_source(p.source)
    ui.show_ir(p.unit, "ForgeIR")
    items = [ui.Item("While `3` is being produced, the value `2` is held in:", ("t0", "the AST node", "nowhere - it was already used", "the symbol S_1"), "t0",
                     "A value that has been computed but not yet consumed has to live somewhere the next instruction can reach it: a named temporary."),
             ui.Item("If both literals were put into the SAME temporary, what would go wrong?", ("the first value would be overwritten before the addition uses it", "the addition would run twice", "the AST would change", "nothing - temporaries are free"),
                     "the first value would be overwritten before the addition uses it", "Two values that are both needed at once cannot share one name: each computed result needs its own destination."),
             ui.Item("How many named intermediate values does `2 + 3` create (before the print)?", mk.numeric_options(3), "3", "Count the values: each literal, and the sum.")]
    solved = ui.choice_task(ctx.inst, "why", items)
    ctx.complete_if(solved, "Saw why intermediate values need explicit names.")


def def_use_matching(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Match Definitions to Uses", "Each temporary is DEFINED by one instruction and CONSUMED by others. Read the IR of `2 + 3 * 4` and match them.")
    p = ctx.prog("prec")
    ui.show_ir(p.unit, "ForgeIR")
    u = p.unit
    opts = mk.instr_options(u)
    items = [ui.Item("Which instruction DEFINES t3?", opts, mk.instr_label(u, u.definitions()["t3"]), "Find the instruction whose destination is t3: it is the only one that produces that value."),
             ui.Item("Which instructions CONSUME t3?", opts, tuple(sorted(mk.instr_label(u, k) for k in u.consumers()["t3"])), "A consumer names t3 as an operand, never as its destination.", multi=True),
             ui.Item("Which instruction DEFINES t0?", opts, mk.instr_label(u, u.definitions()["t0"]), "The destination of the first CONST."),
             ui.Item("Which instructions CONSUME t0?", opts, tuple(sorted(mk.instr_label(u, k) for k in u.consumers()["t0"])), "Look for t0 among the operands of later instructions.", multi=True)]
    solved = ui.choice_task(ctx.inst, "du", items)
    ctx.complete_if(solved, "Matched definitions to uses.")


def next_temporary(ctx: mk.Ctx) -> None:
    ctx.header("🆕", "Generate the Next Temporary", "Temporaries are allocated fresh, in emission order: t0, t1, t2, … Apply the policy to `2 + 3 * 4`.")
    p = ctx.prog("prec")
    ui.show_source(p.source)
    u = p.unit
    third_bin = [i for i in u.instructions if i.kind == ir.BIN]
    names = tuple(f"t{k}" for k in range(7))
    items = [ui.Item("After t0, t1 and t2 exist, the NEXT fresh temporary is:", names, "t3", "Fresh means never used before: the allocator hands out the next unused number in emission order."),
             ui.Item("The `*` instruction defines:", names, third_bin[0].dest.name, "It is the fourth value produced, so it takes the fourth name."),
             ui.Item("The `+` instruction defines:", names, third_bin[1].dest.name, "It is the fifth value produced."),
             ui.Item("How many temporaries does `print(2 + 3 * 4);` create in total?", mk.numeric_options(len(u.definitions())), str(len(u.definitions())), "Every CONST, READ, BIN and UN defines exactly one.")]
    solved = ui.choice_task(ctx.inst, "next", items)
    ctx.complete_if(solved, "Applied the fresh-temporary policy.")


def build_ledger(ctx: mk.Ctx) -> None:
    ctx.header("📒", "Build a Temporary Ledger", "For every temporary of `print(2 + 3);`, record where it is defined and where it is consumed.")
    p = ctx.prog("sum")
    ui.show_ir(p.unit, "ForgeIR")
    u = p.unit
    opts = mk.instr_options(u)
    items = []
    for t in sorted(u.definitions(), key=lambda n: u.definitions()[n]):
        items.append(ui.Item(f"{t} is defined by:", opts, mk.instr_label(u, u.definitions()[t]), "Find the instruction that names this temporary as its destination."))
        cons = u.consumers().get(t, ())
        if len(cons) == 1:
            items.append(ui.Item(f"{t} is consumed by:", opts, mk.instr_label(u, cons[0]), "Find the instruction that reads this temporary as an operand."))
        else:
            items.append(ui.Item(f"{t} is consumed by:", opts, tuple(sorted(mk.instr_label(u, k) for k in cons)), "Find every instruction that reads this temporary as an operand.", multi=True))
    solved = ui.choice_task(ctx.inst, "ledger", items)
    ctx.complete_if(solved, "Built a definition/use ledger.")
    mk.explore(ctx, "the temporary ledger", V.temporary_ledger, p)


def nested_expression(ctx: mk.Ctx) -> None:
    ctx.header("🪆", "Lower a Nested Expression", "`(1 + 2) * (3 + 4)`: two sub-results are needed before the product. Keep the fresh temporaries in order.")
    ui.show_source(F.source_of("nested"))
    solved = mk.sequence(ctx, "seq", "nested")
    ctx.complete_if(solved, "Lowered nested sub-expressions with fresh temporaries.")


def which_consumed(ctx: mk.Ctx) -> None:
    ctx.header("👀", "Which Temporary Does It Consume?", "Predict the operands of the operations in `(1 + 2) * (3 + 4)` before the engine shows them.")
    p = ctx.prog("nested")
    ui.show_source(p.source)
    bins = [(n, i) for n, i in enumerate(p.unit.instructions) if i.kind == ir.BIN]
    names = tuple(f"t{k}" for k in range(8))
    n, last = bins[-1]
    printer = next(i for i in p.unit.instructions if i.kind == ir.PRINT)
    items = [ui.PItem("The `*` instruction consumes as its LEFT operand:", names, last.a.name), ui.PItem("The `*` instruction consumes as its RIGHT operand:", names, last.b.name),
             ui.PItem("The `print` consumes:", names, printer.a.name)]
    solved = ui.prediction_task(ctx.inst, "cons", items, reveal=lambda: ui.show_ir(p.unit, "ForgeIR from the real lowering engine"))
    ctx.complete_if(solved, "Predicted which temporaries each instruction consumes.")


def _reuse_unit() -> ir.IRUnit:
    p = P.build_program(F.source_of("prec"))
    return faults.apply_edit(p.unit, faults.Edit(faults.REPLACE, 2, ir.const("t1", 4)))


def detect_reuse(ctx: mk.Ctx) -> None:
    ctx.header("♻️", "Detect Temporary Reuse", "This lowering of `2 + 3 * 4` reuses a name. Read the evidence.")
    broken = _reuse_unit()
    ui.show_ir(broken, "The damaged ForgeIR")
    rep = va.validate(broken)
    for i in rep.issues[:3]:
        st.caption(f"[evidence] {i.message}")
    dup = next(i for i in rep.issues if i.code == "DUPLICATE_TEMP_DEF")
    items = [ui.Item("Which instruction defines a temporary that was already defined?", mk.instr_options(broken), mk.instr_label(broken, dup.index), "Compare the destinations of all instructions: one repeats a name."),
             ui.Item("Which temporary is defined twice?", ("t0", "t1", "t2", "t3"), broken.instructions[dup.index].dest.name, "Read the destination of the instruction you found."),
             ui.Item("Why does ForgeIR give every computed value a FRESH temporary?", ("because we have not yet learned how to prove reuse is safe, so distinct values keep distinct names", "because temporaries are unlimited and free", "because reuse is forbidden by the source language"),
                     "because we have not yet learned how to prove reuse is safe, so distinct values keep distinct names", "Reusing a name is only safe when the old value is provably dead - a question for a later stage. Until then, every value gets its own name.")]
    solved = ui.choice_task(ctx.inst, "reuse", items)
    ctx.complete_if(solved, "Detected temporary reuse and stated why fresh names are used now.")


def repair_reuse(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair Temporary Reuse", "Diagnose the reused temporary, then repair the instruction.")
    solved = mk.repair(ctx, "fix", "prec", _reuse_unit(), 2, va.INVARIANTS["DUPLICATE_TEMP_DEF"])
    ctx.complete_if(solved, "Repaired temporary reuse and verified it by re-running the engine.")
    mk.incident_from_repair(ctx, "cc9_temp_reuse", "Temporary Reuse", "TEMPORARY_ERROR", "fix", source=F.source_of("prec"), construct="2 + 3 * 4",
                            invariant=va.INVARIANTS["DUPLICATE_TEMP_DEF"], assumption="A name that is no longer obviously needed can be reused for the next value.",
                            takeaway="Each computed value gets a fresh temporary; reusing a name silently overwrites a value another instruction still needs.")


def trace_value(ctx: mk.Ctx) -> None:
    ctx.header("🧵", "Trace Source Expression → Temporary → Consumer", "Follow the value of `3 * 4` from the source to the instruction that finally uses it.")
    p = ctx.prog("prec")
    ui.show_source(p.source)
    u = p.unit
    mul = next(n for n, i in enumerate(u.instructions) if i.kind == ir.BIN and i.op == "*")
    t = u.instructions[mul].dest.name
    opts = tuple(f"t{k}" for k in range(6))
    items = [ui.Item("The value of `3 * 4` is held in:", opts, t, "The instruction produced by the `*` node defines the temporary that holds its value."),
             ui.Item("That temporary is consumed by instruction:", mk.instr_options(u), mk.instr_label(u, u.consumers()[t][0]), "Find the instruction that lists it as an operand."),
             ui.Item("The value of the literal `2` is held in:", opts, u.instructions[0].dest.name, "The CONST for the literal `2` is emitted first."),
             ui.Item("The literal `2` is finally consumed by instruction:", mk.instr_options(u), mk.instr_label(u, u.consumers()[u.instructions[0].dest.name][0]), "Find where t0 appears as an operand.")]
    solved = ui.choice_task(ctx.inst, "trace", items)
    ctx.complete_if(solved, "Traced source values through temporaries to their consumers.")
    mk.explore(ctx, "the value provenance map", V.value_provenance_map, p)


def temp_vs_variable(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "A Temporary Is Not a Source Variable", "Sort each thing into what it really is. Do not confuse `t3` with a variable the programmer declared.")
    p = ctx.prog("two_vars")
    ui.show_source(p.source)
    ui.show_ir(p.unit, "ForgeIR")
    cats = ("temporary (a name the compiler created)", "semantic symbol (a declared variable's identity)", "source spelling", "literal value")
    items = [ui.Item("`t3` is a:", cats, cats[0], "Names starting with `t` are created by the compiler for intermediate values; the programmer never wrote them."),
             ui.Item("`S_1` is a:", cats, cats[1], "S_ names identify declared variables: identities carried from the semantic handoff."),
             ui.Item("`x` (in the source) is a:", cats, cats[2], "It is only how the programmer spelled the name; the identity is the symbol."),
             ui.Item("`3` in `CONST t0, 3` is a:", cats, cats[3], "It is the value being put into a temporary."),
             ui.Item("Could the programmer have declared `t3` in the source?", ("Yes", "No - it exists only in the IR"), "No - it exists only in the IR", "Temporaries are an artifact of lowering, not part of the program's own names.")]
    solved = ui.choice_task(ctx.inst, "tv", items)
    ctx.complete_if(solved, "Separated temporaries, symbols, spellings and literals.")


def undefined_temp(ctx: mk.Ctx) -> None:
    ctx.header("❓", "Diagnose an Undefined Temporary", "This lowering of `x + y` consumes a temporary in its final instruction that nothing defines. Diagnose, then repair.")
    broken = mk.seeded("two_vars", faults.Fault(faults.UNDEFINED_TEMP, 7, "a:t99"))
    solved = mk.repair(ctx, "fix", "two_vars", broken, 7, va.INVARIANTS["UNDEFINED_TEMP"])
    ctx.complete_if(solved, "Repaired an undefined-temporary fault.")
    mk.incident_from_repair(ctx, "cc9_undefined_print", "Undefined Temporary at PRINT", "TEMPORARY_ERROR", "fix", source=F.source_of("two_vars"), construct="print(x + y)",
                            invariant=va.INVARIANTS["UNDEFINED_TEMP"], assumption="An effect instruction can name any temporary that looks right.",
                            takeaway="A consumer must name a temporary that an earlier instruction defines - the value of the last computation.")


def every_result(ctx: mk.Ctx) -> None:
    ctx.header("📌", "Every Computed Result Has an Explicit Destination", "Generalize: which instruction kinds define a temporary, and which do not?")
    definers = (ir.CONST, ir.READ, ir.BIN, ir.UN)
    others = tuple(k for k in ir.KINDS if k not in definers)
    items = [ui.Item("Kinds that DEFINE a temporary:", ir.KINDS, tuple(sorted(definers)), "Ask of each kind: does it produce a new value that something later can consume?", multi=True),
             ui.Item("Kinds that do NOT define a temporary:", ir.KINDS, tuple(sorted(others)), "These store, print, mark a position or transfer control - they produce no new value.", multi=True),
             ui.Item("How many times may a temporary be defined?", ("exactly once", "as often as needed", "never"), "exactly once", "Fresh temporaries: one definition each, so every value keeps its own identity.")]
    solved = ui.choice_task(ctx.inst, "every", items)
    ctx.complete_if(solved, "Generalized the temporary policy.")
    mk.save_to_forge(ctx, policies={"temporary_policy": "fresh temporaries t0, t1, ... allocated in emission order; each is defined exactly once; reuse waits until it can be proved safe"},
                     principles=(("TEMP_FRESH", "Every computed result has an explicit destination: a fresh temporary, defined once."),))


MODES = {
    "why_names": why_names, "def_use_matching": def_use_matching, "next_temporary": next_temporary, "build_ledger": build_ledger, "nested_expression": nested_expression,
    "which_consumed": which_consumed, "detect_reuse": detect_reuse, "repair_reuse": repair_reuse, "trace_value": trace_value, "temp_vs_variable": temp_vs_variable,
    "undefined_temp": undefined_temp, "every_result": every_result,
}
render, is_complete = mk.component(NAMESPACE, MODES)
