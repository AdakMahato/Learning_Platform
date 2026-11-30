"""Mission 10.4 "Scope Opens, Storage Follows": lexical scopes, allocation on entry, activation, deactivation on exit, and the logical scope stack vs frames.

Stage modes (config["mode"]):

    find_scopes 10.4.1       enter_scope 10.4.2        activate_inner 10.4.3   active_locations 10.4.4
    outer_from_inner 10.4.5  exit_scope 10.4.6         location_state 10.4.7   build_scope_stack 10.4.8
    scope_vs_call 10.4.9     diagnose_inactive 10.4.10 repair_lifetime 10.4.11 generalize 10.4.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_lifetime as L
from components.compiler_construction import cc_arc10_mission_kit as mk
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V
from components.compiler_construction.cc_arc10_model import ACTIVE, ENTER_SCOPE, EXIT_SCOPE, INACTIVE_ACCESS, INVARIANTS, LIFETIME_ERROR, state_at

NAMESPACE = "cc_arc10_m4"
PID = "nested_scope"


def _enter_step(rt, scope):
    return next(e.step for e in rt.events if e.kind == ENTER_SCOPE and e.scope == scope)


def _exit_step(rt, scope):
    return next(e.step for e in rt.events if e.kind == EXIT_SCOPE and e.scope == scope)


def find_scopes(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "Find the Lexical Scopes", "STATIC SCOPE MODEL - what scopes exist in the program text? Braces open scopes; read the program and its scope tree. (Which scopes a run actually enters is a different question, answered by the executed scope trace in later stages.)")
    rt = ctx.rt(PID)
    ui.show_source(rt.input.source)
    st.code(chr(10).join(f"{'  ' * s.depth}{s.id}  declares: {', '.join(s.symbols) or 'nothing'}" for s in rt.input.scopes), language=None)
    b = next(s for s in rt.input.symbols if s.name == "b")
    root = rt.input.scopes[0]
    items = [ui.Item("How many lexical scopes does the program have (counting the whole program)?", mk.numeric_options(len(rt.input.scopes)), str(len(rt.input.scopes)), "The program itself is one scope; each pair of braces adds one."),
             ui.Item("Which scope declares `b`?", tuple(s.id for s in rt.input.scopes), b.scope_id, "Find the block whose braces contain `int b`."),
             ui.Item("Which symbols does the outermost scope declare directly? (select all)", tuple(s.sid for s in rt.input.symbols), tuple(root.symbols), "Only declarations written directly in that scope count, not those in nested blocks.", multi=True),
             ui.Item("Which scope is the parent of the block?", tuple(s.id for s in rt.input.scopes), rt.input.scopes[1].parent, "The parent is the scope the block is written inside.")]
    solved = ui.choice_task(ctx.inst, "scopes", items)
    ctx.complete_if(solved, "Found the lexical scopes of a program.")


def enter_scope(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Enter a Scope", "When execution first reaches code inside a block, the block's scope is entered and the symbols it declares get storage. Predict what happens.")
    rt = ctx.rt(PID)
    ui.show_ir(rt.input.unit)
    step = _enter_step(rt, "SC1")
    items = [ui.PItem(f"Which scope is entered when step {step} begins?", tuple(s.id for s in rt.input.scopes), "SC1"),
             ui.PItem("Which storage object is allocated on that entry?", tuple(s.sid for s in rt.input.symbols), "S_4"),
             ui.PItem(f"State of that object while step {step} executes:", mk.STATE_OPTIONS, mk.state_text(rt, "S_4", step))]
    solved = ui.prediction_task(ctx.inst, "enter", items, reveal=lambda: st.caption("Allocation happens on scope entry; the object is not yet initialized."))
    ctx.complete_if(solved, "Predicted scope entry and allocation.")


def activate_inner(ctx: mk.Ctx) -> None:
    ctx.header("⚡", "Activate the Inner Storage", "Allocated is not initialized. A declaration's initializing store makes the object ACTIVE.")
    rt = ctx.rt(PID)
    ui.show_ir(rt.input.unit)
    iv = rt.canonical_lifetimes.of("S_4")
    items = [ui.PItem("At which step does S_4 get its first value (become ACTIVE)?", mk.numeric_options(iv.activate, iv.enter, iv.exit), str(iv.activate)),
             ui.PItem(f"State of S_4 while step {iv.enter} executes:", mk.STATE_OPTIONS, mk.state_text(rt, "S_4", iv.enter)),
             ui.PItem("State of S_4 while the READ of it executes (step 5):", mk.STATE_OPTIONS, mk.state_text(rt, "S_4", 5))]
    solved = ui.prediction_task(ctx.inst, "act", items)
    ctx.complete_if(solved, "Predicted activation.")


def active_locations(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Which Locations Are Active?", "At a given moment only some source cells hold active objects. Select them.")
    rt = ctx.rt(PID)
    ui.show_ir(rt.input.unit)
    opts = tuple(o.location.text for o in rt.canonical_map.symbols())
    inner_read = mk.pc_of(rt, "READ", "S_4", 0)
    outer_read = mk.pc_of(rt, "READ", "S_1", 1)
    items = []
    for pc in (inner_read, outer_read):
        step = mk.step_of_pc(rt, pc)
        items.append(ui.Item(f"Step {step} executes `{rt.input.unit.instructions[pc].text()}`. Which source cells hold ACTIVE objects? (select all)", opts,
                             tuple(o.location.text for o in rt.canonical_map.symbols() if mk.state_text(rt, o.owner_id, step) == ACTIVE), "Check each source object's state at that step: allocated-only and inactive objects are not active.", multi=True))
    solved = ui.choice_task(ctx.inst, "active", items)
    ctx.complete_if(solved, "Found the active locations at two moments.")


def outer_from_inner(ctx: mk.Ctx) -> None:
    ctx.header("🪟", "Use an Outer Symbol from an Inner Scope", "Code inside a block can still use variables declared outside it. Resolve one such use.")
    rt = ctx.rt(PID)
    pc = mk.pc_of(rt, "READ", "S_1", 0)
    ui.show_ir(rt.input.unit, "ForgeIR", {pc: "this instruction is inside the block"})
    acc = rt.accesses[pc]
    items = [ui.Item(f"`{rt.input.unit.instructions[pc].text()}` reads which symbol?", tuple(s.sid for s in rt.input.symbols), acc.symbol, "Read the symbol operand."),
             ui.Item("At which location does that symbol's object live?", mk.loc_options(rt, "slot"), acc.symbol_location, "Resolve the symbol to its storage object."),
             ui.Item("Which scope does this instruction belong to?", tuple(s.id for s in rt.input.scopes), rt.input.scope_of_instr[pc], "The instruction was lowered from code written inside the braces."),
             ui.Item("Is the outer symbol's storage ACTIVE while this instruction executes?", ("Yes", "No"), "Yes" if mk.state_text(rt, "S_1", mk.step_of_pc(rt, pc)) == ACTIVE else "No", "The outer scope is still open, so its objects stay active.")]
    solved = ui.choice_task(ctx.inst, "outer", items)
    ctx.complete_if(solved, "Used an outer symbol from an inner scope.")


def exit_scope(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Exit the Scope", "When execution leaves the block, its scope exits and its symbols become inactive. Predict the moment and the states.")
    rt = ctx.rt(PID)
    ui.show_ir(rt.input.unit)
    step = _exit_step(rt, "SC1")
    items = [ui.PItem("At which step does execution leave the block (the exit happens before this step runs)?", mk.numeric_options(step, step - 1, step + 1), str(step)),
             ui.PItem(f"State of S_4 while step {step} executes:", mk.STATE_OPTIONS, mk.state_text(rt, "S_4", step)),
             ui.PItem(f"State of S_1 while step {step} executes:", mk.STATE_OPTIONS, mk.state_text(rt, "S_1", step))]
    solved = ui.prediction_task(ctx.inst, "exit", items)
    ctx.complete_if(solved, "Predicted scope exit and deactivation.")


def location_state(ctx: mk.Ctx) -> None:
    ctx.header("📦", "What Is Left Behind?", "After the block exits, look at what its cell is and is not.")
    rt = ctx.rt(PID)
    step = _exit_step(rt, "SC1")
    after = tuple(o.location.text for o in rt.canonical_map.symbols() if mk.state_text(rt, o.owner_id, step) == ACTIVE)
    items = [ui.Item("After the exit, the state of S_4's storage object is:", mk.STATE_OPTIONS, mk.state_text(rt, "S_4", step), "Exiting the scope ends the object's lifetime."),
             ui.Item("Would a READ of S_4's location at that step be a valid access?", ("Yes", "No - the object is no longer active"), "No - the object is no longer active", "A location is accessed only while its storage object is active."),
             ui.Item("Does Arc 10 claim the old value was erased?", ("Yes, the cell is cleared", "No - activity, not erasure, decides whether an access is valid"), "No - activity, not erasure, decides whether an access is valid",
                     "The model tracks which objects may be accessed. It says nothing about clearing cells."),
             ui.Item("Which source cells are ACTIVE after the exit? (select all)", tuple(o.location.text for o in rt.canonical_map.symbols()), after, "Only objects of scopes that are still open remain active.", multi=True)]
    solved = ui.choice_task(ctx.inst, "left", items)
    ctx.complete_if(solved, "Separated an inactive object from an erased value.")


def build_scope_stack(ctx: mk.Ctx) -> None:
    ctx.header("📚", "Build the Scope Events", "List the scope events execution produces: entering and leaving scopes, in order.")
    rt = ctx.rt(PID)
    ui.show_source(rt.input.source)
    expected = [(e.step, e.kind, e.scope) for e in L.scope_events(rt.events)]
    solved = ui.events_task(ctx.inst, "events", (ENTER_SCOPE, EXIT_SCOPE), tuple(s.id for s in rt.input.scopes), expected)
    ctx.complete_if(solved, "Built the scope events of an execution.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the Runtime Scope Stack"):
            V.runtime_scope_stack(ctx.inst, rt)


def scope_vs_call(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Scope Stack vs Call Stack", "Entering braces opens a scope. Does it open a frame? Count from the model.")
    rt = ctx.rt(PID)
    step = mk.step_of_pc(rt, mk.pc_of(rt, "READ", "S_4", 0))
    depth = len(L.scope_stack_at(rt.events, step))
    items = [ui.Item("How many NEW frames does entering the block create?", mk.numeric_options(0), "0", "A lexical block changes the logical scope stack; it does not create an activation record."),
             ui.Item(f"How many scopes are on the logical stack while step {step} executes?", mk.numeric_options(depth), str(depth), "Count the open scopes at that step."),
             ui.Item(f"How many frames exist while step {step} executes?", mk.numeric_options(1), "1", "All of ForgeLang V1's storage lives in the one program frame."),
             ui.Item("In ForgeLang V1, can a scope stack be taken for a stack of call frames?", ("Yes - every scope is a call", "No - ForgeLang V1 has no calls; all scopes share frame F0"), "No - ForgeLang V1 has no calls; all scopes share frame F0",
                     "A call would create a frame; V1 has no calls.")]
    solved = ui.choice_task(ctx.inst, "svc", items)
    ctx.complete_if(solved, "Separated scope stacks from frames.")


def _broken(ctx: mk.Ctx):
    rt = ctx.rt(PID)
    return rt, FL.inject_life(rt.canonical_lifetimes, FL.LifeFault(FL.SHORTEN, "S_4"))


def diagnose_inactive(ctx: mk.Ctx) -> None:
    ctx.header("🩺", "Diagnose an Inactive Access", "This lifetime model ends S_4's lifetime too early. Read what the validator reports.")
    rt, life = _broken(ctx)
    res = RP.build_runtime(rt.input.source, None, None, life)
    ui.show_source(rt.input.source)
    st.dataframe([{"Owner": i.owner, "Allocated at": i.enter, "Initialized at": i.activate, "Inactive from": i.exit} for i in life.intervals if i.owner.startswith("S_")], hide_index=True, width="stretch")
    ui._evidence(res.report, 4)
    codes = (INACTIVE_ACCESS, LIFETIME_ERROR, "SLOT_COLLISION", "UNINITIALIZED_ACCESS")
    items = [ui.Item("Which storage object's lifetime is wrong?", tuple(i.owner for i in life.intervals if i.owner.startswith("S_")), "S_4", "Find the object the reported accesses and the comparison both name."),
             ui.Item("Which code reports a READ that touches storage after its lifetime ended?", codes, INACTIVE_ACCESS, "This code is about an ACCESS at a moment."),
             ui.Item("Which code reports that the lifetime itself disagrees with the executed scopes?", codes, LIFETIME_ERROR, "This code is about the lifetime MODEL."),
             ui.Item("What should change to fix this?", ("the value in the cell", "the lifetime of the storage object", "the symbol's name"), "the lifetime of the storage object", "Do not change the value; inspect the scope/lifetime transition.")]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Diagnosed an inactive access.")


def repair_lifetime(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair the Lifetime Model", "Diagnose the faulty lifetime, then set the one lifetime event that restores the model the executed scopes derive.")
    rt, life = _broken(ctx)
    ui.show_source(rt.input.source)
    solved, _ = ui.life_repair_task(ctx.inst, "fix", rt, life, "S_4", LIFETIME_ERROR)
    ctx.complete_if(solved, "Repaired a lifetime model and verified it by re-running the engine.")
    mk.incident_from_log(ctx, "cc10_lifetime", "Lifetime Ended Too Early", "LIFETIME_ERROR", "fix", source=rt.input.source, construct="a block's variable used inside its block",
                         invariant=INVARIANTS[LIFETIME_ERROR], assumption="A variable's storage can be released as soon as it looks finished.",
                         takeaway="A storage object stays active until its scope exits; deactivating earlier makes still-valid reads touch inactive storage.", owner="S_4", location="F0.slot1")


def generalize(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Generalize Scope Activation", "State the scope/lifetime rules in general.")
    items = [ui.Item("When is a scope's storage allocated?", ("when the program is written", "when execution enters the scope", "when the scope exits"), "when execution enters the scope", "Entry allocates."),
             ui.Item("When does a symbol become ACTIVE?", ("at allocation", "when its declaration initializes it", "at scope exit"), "when its declaration initializes it", "Active means allocated and initialized."),
             ui.Item("When does its storage become inactive?", ("when its scope exits", "when it is last read", "never"), "when its scope exits", "Exit deactivates."),
             ui.Item("Are scope and lifetime the same idea?", ("Yes, always", "No - scope is where a name can be used; lifetime is when its storage is active (in V1 blocks they coincide)"), "No - scope is where a name can be used; lifetime is when its storage is active (in V1 blocks they coincide)",
                     "They are different questions that happen to line up for simple nested blocks."),
             ui.Item("Does entering a block create a frame?", ("Yes", "No"), "No", "Frames belong to execution contexts such as calls, not to braces.")]
    solved = ui.choice_task(ctx.inst, "gen", items)
    ctx.complete_if(solved, "Generalized scope activation.")
    mk.save_to_forge(ctx, policies={"scope_lifetime_policy": "scope entry allocates; the initializing store activates; scope exit deactivates (last declared first)"},
                     principles=(("SCOPE_IS_NOT_LIFETIME", "Scope is where a name may be used; lifetime is when its storage is active. In V1 blocks they coincide, but they are different ideas."),))


MODES = {"find_scopes": find_scopes, "enter_scope": enter_scope, "activate_inner": activate_inner, "active_locations": active_locations, "outer_from_inner": outer_from_inner,
         "exit_scope": exit_scope, "location_state": location_state, "build_scope_stack": build_scope_stack, "scope_vs_call": scope_vs_call, "diagnose_inactive": diagnose_inactive,
         "repair_lifetime": repair_lifetime, "generalize": generalize}
render, is_complete = mk.component(NAMESPACE, MODES)
