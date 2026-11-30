"""Mission 10.5 "Shadowing and Lifetime": two variables spelled `x`, two symbols, two homes - identity survives the spelling.

Stage modes (config["mode"]):

    two_symbols 10.5.1       distinct_homes 10.5.2     enter_inner 10.5.3       resolve_x 10.5.4
    read_inner 10.5.5        exit_scope 10.5.6         resolve_again 10.5.7     outer_unchanged 10.5.8
    diagnose_shared 10.5.9   repair_collision 10.5.10  compare_layers 10.5.11   generalize 10.5.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_mission_kit as mk
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V
from components.compiler_construction.cc_arc10_model import ENTER_SCOPE, EXIT_SCOPE, INVARIANTS, SHADOWING_STORAGE_ERROR

NAMESPACE = "cc_arc10_m5"
PID = "shadow"


def _step(rt, kind, scope):
    return next(e.step for e in rt.events if e.kind == kind and e.scope == scope)


def two_symbols(ctx: mk.Ctx) -> None:
    ctx.header("👯", "Two Variables, One Spelling", "Both variables are written `x`. The semantic analysis (Arc 7/8) already told them apart.")
    rt = ctx.rt(PID)
    ui.show_source(rt.input.source)
    xs = [s for s in rt.input.symbols if s.name == "x"]
    inner = max(xs, key=lambda s: s.scope_id)
    outer = min(xs, key=lambda s: s.scope_id)
    items = [ui.Item("How many different semantic symbols are spelled `x`?", mk.numeric_options(len(xs)), str(len(xs)), "Count the declarations: each one is a different entity."),
             ui.Item("Which symbol is the OUTER `x`?", tuple(s.sid for s in xs), outer.sid, "It is declared in the outer scope."),
             ui.Item("Which symbol is the INNER `x`?", tuple(s.sid for s in xs), inner.sid, "It is declared inside the braces."),
             ui.Item("Are the two `x` the same entity?", ("Yes - same spelling means same variable", "No - different symbols that happen to share a spelling"), "No - different symbols that happen to share a spelling", "Identity comes from the declaration, not the spelling.")]
    solved = ui.choice_task(ctx.inst, "two", items)
    ctx.complete_if(solved, "Told apart two symbols with one spelling.")


def distinct_homes(ctx: mk.Ctx) -> None:
    ctx.header("🏘️", "Give Them Distinct Homes", "Place both `x` symbols in the frame. They must keep different homes.")
    rt = ctx.rt(PID)
    ui.show_source(rt.input.source)
    solved = ui.mapping_task(ctx.inst, "homes", rt, tuple(s.sid for s in rt.input.symbols), ui.VALID)
    ctx.complete_if(solved, "Gave two same-spelled symbols distinct homes.")


def enter_inner(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Enter the Inner Scope", "Execution reaches the block. What happens to storage?")
    rt = ctx.rt(PID)
    ui.show_ir(rt.input.unit)
    step = _step(rt, ENTER_SCOPE, "SC1")
    items = [ui.PItem(f"Which scope is entered at step {step}?", tuple(s.id for s in rt.input.scopes), "SC1"),
             ui.PItem("Which object is allocated by the entry?", tuple(s.sid for s in rt.input.symbols), "S_4"),
             ui.PItem(f"Is the OUTER symbol's storage still ACTIVE while step {step} executes?", ("Yes", "No"), "Yes" if mk.state_text(rt, "S_1", step) == "ACTIVE" else "No")]
    solved = ui.prediction_task(ctx.inst, "enter", items)
    ctx.complete_if(solved, "Predicted entry into a shadowing scope.")


def resolve_x(ctx: mk.Ctx) -> None:
    ctx.header("🔦", "Resolve `x` Inside the Block", "Inside the block, `print(x)` mentions `x`. Resolve it all the way to a location.")
    rt = ctx.rt(PID)
    pc = mk.pc_of(rt, "READ", "S_4", 0)
    ui.show_ir(rt.input.unit, "ForgeIR", {pc: "the print(x) inside the block"})
    acc = rt.accesses[pc]
    items = [ui.Item("Which symbol does this `x` mean?", tuple(s.sid for s in rt.input.symbols), acc.symbol, "Lookup picks the innermost scope that declares the name."),
             ui.Item("Which location does that symbol's object occupy?", mk.loc_options(rt, "slot"), acc.symbol_location, "Resolve the symbol to its storage object."),
             ui.Item("Which scope supplies the binding?", tuple(s.id for s in rt.input.scopes), rt.input.symbol(acc.symbol).scope_id, "The scope that declares the symbol found.")]
    solved = ui.choice_task(ctx.inst, "inner", items)
    ctx.complete_if(solved, "Resolved `x` inside the block.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the Shadowing Chamber"):
            V.shadowing_chamber(ctx.inst, rt)


def read_inner(ctx: mk.Ctx) -> None:
    ctx.header("📖", "Read the Inner `x`", "Predict what the read inside the block delivers.")
    rt = ctx.rt(PID)
    pc = mk.pc_of(rt, "READ", "S_4", 0)
    rec = rt.trace.records[mk.step_of_pc(rt, pc)]
    ui.show_ir(rt.input.unit)
    items = [ui.PItem(f"Which symbol does `{rec.text}` read?", tuple(s.sid for s in rt.input.symbols), rec.access.symbol),
             ui.PItem("Value loaded:", ("(no value yet)", "10", "20", "30"), mk.value_text(rec.loaded)),
             ui.PItem("Cell that receives it:", mk.loc_options(rt, "temp"), rec.access.temp_location)]
    solved = ui.prediction_task(ctx.inst, "read", items)
    ctx.complete_if(solved, "Predicted the inner read.")


def exit_scope(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Leave the Block", "Execution leaves the braces. What happens to the two homes?")
    rt = ctx.rt(PID)
    ui.show_ir(rt.input.unit)
    step = _step(rt, EXIT_SCOPE, "SC1")
    items = [ui.PItem("At which step does the block exit (before that step runs)?", mk.numeric_options(step, step - 1, step + 1), str(step)),
             ui.PItem(f"State of the INNER symbol's object while step {step} executes:", mk.STATE_OPTIONS, mk.state_text(rt, "S_4", step)),
             ui.PItem(f"State of the OUTER symbol's object while step {step} executes:", mk.STATE_OPTIONS, mk.state_text(rt, "S_1", step))]
    solved = ui.prediction_task(ctx.inst, "exit", items)
    ctx.complete_if(solved, "Predicted the exit from a shadowing scope.")


def resolve_again(ctx: mk.Ctx) -> None:
    ctx.header("🔦", "Resolve `x` Again", "After the block, the final `print(x)` mentions `x` again. Which `x` is it now?")
    rt = ctx.rt(PID)
    pc = mk.pc_of(rt, "READ", "S_1", 0)
    ui.show_ir(rt.input.unit, "ForgeIR", {pc: "the print(x) after the block"})
    acc = rt.accesses[pc]
    items = [ui.Item("Which symbol does this `x` mean?", tuple(s.sid for s in rt.input.symbols), acc.symbol, "The inner scope is gone, so the innermost scope that declares `x` is the outer one."),
             ui.Item("Which location does it resolve to?", mk.loc_options(rt, "slot"), acc.symbol_location, "Resolve the symbol to its object's location."),
             ui.Item("Which scope supplies the binding now?", tuple(s.id for s in rt.input.scopes), "SC0", "Only the outermost scope is open.")]
    solved = ui.choice_task(ctx.inst, "outer", items)
    ctx.complete_if(solved, "Resolved `x` after the block.")


def outer_unchanged(ctx: mk.Ctx) -> None:
    ctx.header("🛡️", "Verify the Outer Value Is Unchanged", "The inner variable was written. Did that touch the outer one? Predict the values just before the final read.")
    rt = ctx.rt(PID)
    pc = mk.pc_of(rt, "READ", "S_1", 0)
    step = mk.step_of_pc(rt, pc)
    ui.show_ir(rt.input.unit)
    opts = ("(no value yet)", "10", "20", "30")
    items = [ui.PItem(f"Value in the OUTER symbol's cell ({mk.where(rt, 'S_1')}) just before step {step}:", opts, mk.value_text(mk.value_before(rt, "S_1", step))),
             ui.PItem(f"Value still stored in the INNER symbol's cell ({mk.where(rt, 'S_4')}), now inactive:", opts, mk.value_text(mk.value_before(rt, "S_4", step))),
             ui.PItem("Value printed by the final print:", opts, rt.trace.output[-1])]
    solved = ui.prediction_task(ctx.inst, "same", items, reveal=lambda: st.caption("The two homes are different cells, so the inner write never reached the outer variable."))
    ctx.complete_if(solved, "Verified the outer value is unchanged.")


def _broken(ctx: mk.Ctx):
    rt = ctx.rt(PID)
    return rt, FL.inject_map(rt.input, rt.canonical_map, FL.MapFault(FL.SHARED_SHADOW, "S_4", "S_1"))


def diagnose_shared(ctx: mk.Ctx) -> None:
    ctx.header("🩺", "Diagnose the Shared-Slot Bug", "A submitted map puts both `x` symbols in one cell. Read the evidence and the replay.")
    rt, broken = _broken(ctx)
    res = RP.build_runtime(rt.input.source, None, broken)
    ui.show_source(rt.input.source)
    ui.show_map(broken, "The submitted storage map")
    ui._evidence(res.report)
    st.caption(f"Storage replay prints {list(res.trace.output)}; the Arc 9 interpreter prints {list(rt.trace.output)}.")
    items = [ui.Item("Which storage object breaks the allocation policy?", tuple(s.sid for s in rt.input.symbols), "S_4", "The policy gives the second-declared symbol the second slot."),
             ui.Item("Which invariant is violated?", ui.INVARIANT_CHOICES, INVARIANTS[SHADOWING_STORAGE_ERROR], "Same-spelled symbols are different entities and keep different storage objects."),
             ui.Item("What does the FINAL print show with this map?", ("10 (correct)", "20 (the inner value leaked out)", "30", "nothing"), "20 (the inner value leaked out)" if res.trace.output[-1] == "20" else "10 (correct)",
                     "Both symbols use one cell, so the inner write overwrote the outer value."),
             ui.Item("Did the inner write change the outer variable?", ("No - they are different variables", "Yes - they share one cell"), "Yes - they share one cell", "In this map the two symbols are one home.")]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Diagnosed a shared-slot shadowing bug.")


def repair_collision(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair the Shadowing Collision", "Separate the two homes without changing which symbol owns which object.")
    rt, broken = _broken(ctx)
    ui.show_source(rt.input.source)
    solved, _ = ui.map_repair_task(ctx.inst, "fix", rt, broken, "S_4", SHADOWING_STORAGE_ERROR, contract=ui.VALID)
    ctx.complete_if(solved, "Repaired a shadowing collision and verified the layout.")
    mk.incident_from_log(ctx, "cc10_shadow_collision", "Shadowed Variables Shared One Cell", "SHADOWING_STORAGE_ERROR", "fix", source=rt.input.source, construct="int x = 10; { int x = 20; ... } print(x);",
                         invariant=INVARIANTS[SHADOWING_STORAGE_ERROR], assumption="Variables with the same spelling can share storage because only one is visible at a time.",
                         takeaway="Visibility is not storage identity: the hidden outer variable still owns its cell and its value.", owner="S_4", location="F0.slot0")


def compare_layers(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Compare Names, Symbols, Locations and Values", "Four layers, one program. Say what each layer identifies.")
    rt = ctx.rt(PID)
    ui.show_source(rt.input.source)
    inner_loc = mk.where(rt, "S_4")
    opts = ("one declaration - one semantic entity", "one cell owned by exactly one storage object", "what a cell holds at a moment", "nothing by itself: it is only spelling")
    items = [ui.Item("The spelling `x` identifies:", opts, opts[3], "Two different symbols can be spelled the same."),
             ui.Item("The symbol S_4 identifies:", opts, opts[0], "A symbol is one entity from one declaration."),
             ui.Item(f"The location {inner_loc} identifies:", opts, opts[1], "A location is a cell owned by one object."),
             ui.Item("The value 20 identifies:", opts, opts[2], "A value is the content of a cell at a moment.")]
    solved = ui.choice_task(ctx.inst, "layers", items)
    ctx.complete_if(solved, "Compared the four layers.")


def generalize(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Generalize Shadowing and Identity", "State the shadowing rules in general.")
    items = [ui.Item("When a name is shadowed, the outer variable...", ("is destroyed", "keeps its own storage object, location and value", "shares the inner variable's cell"), "keeps its own storage object, location and value", "Hiding is about lookup, not storage."),
             ui.Item("Lookup of a name picks...", ("the first declaration in the file", "the innermost open scope that declares it", "the last declaration written"), "the innermost open scope that declares it", "Scopes are searched from the inside out."),
             ui.Item("What separates two same-spelled variables at run time?", ("their spelling", "their semantic symbols, storage objects and locations", "the order they print"), "their semantic symbols, storage objects and locations", "Identity, ownership and place all differ."),
             ui.Item("If two symbols with the same name share a cell, the validator reports:", ("SHADOWING_STORAGE_ERROR", "REGION_ERROR", "TYPE_STORAGE_ERROR"), "SHADOWING_STORAGE_ERROR", "It is the shadowing-specific form of a collision.")]
    solved = ui.choice_task(ctx.inst, "gen", items)
    ctx.complete_if(solved, "Generalized shadowing and identity.")
    mk.save_to_forge(ctx, policies={"shadowing_policy": "same-spelled symbols keep distinct semantic ids, storage objects and cells; lookup is innermost-scope-first"}, example=("shadow_map", rt_src(ctx)),
                     principles=(("SHADOWING_KEEPS_IDENTITY", "Shadowing changes which symbol a name finds; it never merges storage objects."),))


def rt_src(ctx: mk.Ctx) -> str:
    return ctx.rt(PID).input.source


MODES = {"two_symbols": two_symbols, "distinct_homes": distinct_homes, "enter_inner": enter_inner, "resolve_x": resolve_x, "read_inner": read_inner, "exit_scope": exit_scope,
         "resolve_again": resolve_again, "outer_unchanged": outer_unchanged, "diagnose_shared": diagnose_shared, "repair_collision": repair_collision, "compare_layers": compare_layers,
         "generalize": generalize}
render, is_complete = mk.component(NAMESPACE, MODES)
