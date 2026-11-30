"""Mission 10.2 "Values and Locations": l-values and r-values, READ and WRITE as location resolution, and the one storage rule an access must obey.

Stage modes (config["mode"]):

    loc_or_value 10.2.1       left_side   10.2.2      right_side    10.2.3      read_resolution  10.2.4
    write_resolution 10.2.5   trace_write 10.2.6      trace_read    10.2.7      same_symbol_roles 10.2.8
    diagnose_confusion 10.2.9 uninitialized 10.2.10   repair_access 10.2.11     generalize       10.2.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc10_mission_kit as mk
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V
from components.compiler_construction.cc_arc10_model import INVARIANTS, UNINITIALIZED_ACCESS

NAMESPACE = "cc_arc10_m2"
LVAL = "l-value: it identifies the HOME that receives a value"
RVAL = "r-value: it asks for the CURRENT VALUE held in a home"


def loc_or_value(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Location or Value?", "Five things from one program. Decide for each whether it is a location (a home), a value (what a home holds), a symbol, or a temporary.")
    rt = ctx.rt("assign")
    ui.show_source(rt.input.source)
    sid = rt.input.symbols[0].sid
    final = mk.value_text(mk.value_before(rt, sid, rt.input.n_steps))
    last_t = rt.canonical_map.temps()[3]
    opts = ("a location (a home)", "a value (what a home holds)", "a symbol (an entity's identity)", "a temporary (the name of one intermediate value)")
    items = [ui.Item(f"`{mk.where(rt, sid)}` is:", opts, opts[0], "It names a cell of the frame: where something is kept."),
             ui.Item(f"`{final}` (what the variable holds when the program ends) is:", opts, opts[1], "It is the data held, not the place that holds it."),
             ui.Item(f"`{sid}` is:", opts, opts[2], "It is the identity the semantic analysis gave the variable."),
             ui.Item(f"`{last_t.owner_id}` is:", opts, opts[3], "It names one intermediate value of Arc 9's lowering."),
             ui.Item(f"`{last_t.location.text}` is:", opts, opts[0], "Even a temporary's cell is a location: a home for one intermediate value.")]
    solved = ui.choice_task(ctx.inst, "lv", items)
    ctx.complete_if(solved, "Told locations from values.")


def left_side(ctx: mk.Ctx) -> None:
    ctx.header("↔️", "The Left Side Names a Home", "The same name plays two roles. For every occurrence of `x`, decide whether it identifies a home (an l-value) or asks for the current value (an r-value).")
    rt = ctx.rt("assign")
    ui.show_source(rt.input.source)
    view = rt.input.prog.view
    lines = rt.input.source.split(chr(10))
    items = []
    for n, vn in view.nodes:
        if vn.kind not in ("Identifier", "LHS"):
            continue
        line_no = rt.input.source[:vn.span[0]].count(chr(10)) + 1 if vn.span else 1
        items.append(ui.Item(f"`{vn.name}` on line {line_no}: `{lines[line_no - 1].strip()}`", (LVAL, RVAL), LVAL if vn.kind == "LHS" else RVAL,
                             "Ask what the program needs from the name here: somewhere to put a value, or the value that is already there."))
    solved = ui.choice_task(ctx.inst, "lr", items)
    ctx.complete_if(solved, "Separated l-value and r-value roles.")


def right_side(ctx: mk.Ctx) -> None:
    ctx.header("➡️", "The Right Side Reads the Current Value", "Every READ delivers whatever its variable holds at that moment. Predict what each READ delivers.")
    rt = ctx.rt("assign")
    ui.show_ir(rt.input.unit)
    reads = [a for a in rt.accesses if a.kind == "READ"]
    items = [ui.PItem(f"Value delivered by `{rt.input.unit.instructions[a.index].text()}` (step {mk.step_of_pc(rt, a.index)}):", ("(no value yet)", "3", "4", "7"),
                      mk.value_text(rt.trace.records[mk.step_of_pc(rt, a.index)].loaded)) for a in reads]
    solved = ui.prediction_task(ctx.inst, "reads", items)
    ctx.complete_if(solved, "Predicted the current values READs deliver.")


def read_resolution(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "How a READ Is Resolved", "Put the steps in the order a runtime follows to carry out `READ t, S` (resolving a name to a value).")
    items = [("c", "Find the location of that storage object"), ("d", "Copy the current value from that location into the destination temporary's cell"),
             ("a", "Find the symbol the instruction names"), ("b", "Find the storage object that symbol owns")]
    solved = ui.arrange_task(ctx.inst, "order", items, ["a", "b", "c", "d"], hint="A name leads to a symbol, a symbol to its storage object, an object to its location - and only then is there somewhere to copy a value from.")
    ctx.complete_if(solved, "Ordered READ resolution.")


def write_resolution(ctx: mk.Ctx) -> None:
    ctx.header("📝", "How a WRITE Is Resolved", "Put the steps in the order a runtime follows to carry out `WRITE S, t`.")
    items = [("d", "Store the value into that location"), ("b", "Find the symbol the instruction names"), ("a", "Read the value held in the source temporary's cell"),
             ("c", "Find the location of that symbol's storage object")]
    solved = ui.arrange_task(ctx.inst, "order", items, ["a", "b", "c", "d"], hint="First get the value to store, then find where it goes, then store it.")
    ctx.complete_if(solved, "Ordered WRITE resolution.")


def trace_write(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Trace a Write", "Predict what a WRITE does to its location.")
    rt = ctx.rt("assign")
    ui.show_ir(rt.input.unit)
    pc = mk.pc_of(rt, "WRITE", rt.input.symbols[0].sid, 1)
    step = mk.step_of_pc(rt, pc)
    rec = rt.trace.records[step]
    items = [ui.PItem(f"`{rec.text}` writes which location?", mk.loc_options(rt, "slot"), rec.effect[0]),
             ui.PItem("Value held there just BEFORE the step:", ("(no value yet)", "3", "4", "7"), mk.value_text(rec.effect[1])),
             ui.PItem("Value held there just AFTER the step:", ("(no value yet)", "3", "4", "7"), mk.value_text(rec.effect[2]))]
    solved = ui.prediction_task(ctx.inst, "write", items)
    ctx.complete_if(solved, "Traced a write.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the Storage Effect Trace"):
            V.storage_effect_trace(ctx.inst, rt)


def trace_read(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Trace a Read", "Predict what a READ takes from storage and where it puts it.")
    rt = ctx.rt("assign")
    ui.show_ir(rt.input.unit)
    pc = mk.pc_of(rt, "READ", rt.input.symbols[0].sid, 1)
    rec = rt.trace.records[mk.step_of_pc(rt, pc)]
    items = [ui.PItem(f"`{rec.text}` reads which location?", mk.loc_options(rt, "slot"), rec.access.symbol_location),
             ui.PItem("Value loaded:", ("(no value yet)", "3", "4", "7"), mk.value_text(rec.loaded)),
             ui.PItem("Cell that receives the value:", mk.loc_options(rt, "temp"), rec.access.temp_location)]
    solved = ui.prediction_task(ctx.inst, "read", items)
    ctx.complete_if(solved, "Traced a read.")


def same_symbol_roles(ctx: mk.Ctx) -> None:
    ctx.header("🎭", "Same Symbol, Different Role", "Every instruction below touches the same symbol. Decide whether the symbol's home is the destination or the source.")
    rt = ctx.rt("assign")
    ui.show_ir(rt.input.unit)
    store, load = "store: the symbol's home is the DESTINATION", "load: the symbol's home is the SOURCE"
    items = [ui.Item(f"`{rt.input.unit.instructions[a.index].text()}`", (store, load), store if a.direction == "store" else load, "WRITE puts a value into the home; READ takes the current value out of it.")
             for a in rt.accesses if a.symbol]
    solved = ui.choice_task(ctx.inst, "roles", items)
    ctx.complete_if(solved, "Told stores from loads.")


def diagnose_confusion(ctx: mk.Ctx) -> None:
    ctx.header("🧪", "Diagnose Location/Value Confusion", "Select every statement that treats a location as if it were a value (or the reverse).")
    stmts = [("`F0.slot0` is 3.", True), ("`F0.slot0` currently holds 3.", False), ("After `x = 4`, the location of `x` is 4.", True),
             ("After `x = 4`, the value held at the location of `x` is 4.", False), ("`S_1` is the same thing as its current value.", True), ("`S_1` owns the cell `F0.slot0`, and the cell holds a value.", False)]
    items = [ui.Item("Which statements confuse a location with a value?", tuple(t for t, _ in stmts), tuple(t for t, c in stmts if c),
                     "A cell and its contents are different: the cell is where, the contents are what. Writing changes the contents; it never changes which cell it is.", multi=True)]
    solved = ui.choice_task(ctx.inst, "conf", items)
    ctx.complete_if(solved, "Diagnosed location/value confusion.")


def _broken(ctx: mk.Ctx):
    rt = ctx.rt("basic")
    unit = af.inject(rt.input.unit, af.Fault(af.MISSING_INSTRUCTION, 1))
    return rt, unit, RP.build_runtime(rt.input.source, unit)


def uninitialized(ctx: mk.Ctx) -> None:
    ctx.header("🕳️", "Allocated but Uninitialized", "This IR lost the instruction that initializes `total`. Its storage exists, but nothing was ever stored there. Read the evidence.")
    rt, unit, bad = _broken(ctx)
    ui.show_source(rt.input.source)
    ui.show_ir(unit, "ForgeIR (damaged: one instruction is missing)")
    ui._evidence(bad.report)
    read_pc = next(a.index for a in bad.accesses if a.kind == "READ")
    step = mk.step_of_pc(bad, read_pc)
    st_now = mk.state_at(bad.lifetimes.of("S_1"), step)
    items = [ui.Item("Which storage state is S_1 in while the READ executes?", mk.STATE_OPTIONS, st_now, "Allocation and initialization are different events: a home can exist before it holds anything."),
             ui.Item("Which issue code does the validator report for the READ?", ("UNINITIALIZED_ACCESS", "INACTIVE_ACCESS", "SLOT_COLLISION", "TYPE_STORAGE_ERROR"), bad.report.codes()[0], "The storage exists and is active in its scope, but it was never initialized."),
             ui.Item("What value does the destination temporary receive?", ("0", "(no value yet)", "the symbol's name", "false"), mk.value_text(bad.trace.records[step].loaded), "Nothing was ever stored, so there is nothing to load.")]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Found allocated-but-uninitialized storage.")


def repair_access(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair the Storage Access", "Diagnose which storage object is read before it is initialized, then repair the instructions so the access is valid again.")
    rt, unit, bad = _broken(ctx)
    ui.show_source(rt.input.source)
    solved, _ = ui.ir_repair_task(ctx.inst, "fix", rt.input.source, unit, "S_1", UNINITIALIZED_ACCESS)
    ctx.complete_if(solved, "Repaired an access to uninitialized storage.")
    mk.incident_from_log(ctx, "cc10_uninitialized", "Read of Uninitialized Storage", "UNINITIALIZED_ACCESS", "fix", source=rt.input.source, construct="int total = 10; ... total + bonus after a lost initialization",
                         invariant=INVARIANTS[UNINITIALIZED_ACCESS], assumption="If a variable's storage exists, reading it is always safe.",
                         takeaway="Allocation gives a variable a home; only a store gives that home a value. A read before the first store has nothing to deliver.", owner="S_1", location="F0.slot0")


def generalize(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Where Answers 'Where'; Value Answers 'What'", "Pull the access rules together.")
    items = [ui.Item("A location answers which question?", ("What does it hold?", "Where is it kept?", "Which entity is it?"), "Where is it kept?", "Locations are homes."),
             ui.Item("A value answers which question?", ("What does it hold?", "Where is it kept?", "Which entity is it?"), "What does it hold?", "Values are contents."),
             ui.Item("A READ of a symbol...", ("replaces the value in its location", "copies the value in its location into a temporary", "creates a new location"), "copies the value in its location into a temporary", "A READ loads; it does not change the location's contents."),
             ui.Item("A WRITE to a symbol...", ("replaces the value held in its location", "moves the location", "copies the symbol into a temporary"), "replaces the value held in its location", "A WRITE stores; the location stays where it is."),
             ui.Item("A read is valid only when the storage object is...", ("allocated", "allocated, active and initialized", "named"), "allocated, active and initialized", "Allocation alone is not enough: the object must be active and hold a value.")]
    solved = ui.choice_task(ctx.inst, "gen", items)
    ctx.complete_if(solved, "Generalized values, locations and accesses.")
    mk.save_to_forge(ctx, principles=(("READ_LOADS_WRITE_STORES", "A READ loads the current value from a symbol's location into a temporary; a WRITE stores a temporary's value into the symbol's location; a read needs an active, initialized object."),))


MODES = {"loc_or_value": loc_or_value, "left_side": left_side, "right_side": right_side, "read_resolution": read_resolution, "write_resolution": write_resolution, "trace_write": trace_write,
         "trace_read": trace_read, "same_symbol_roles": same_symbol_roles, "diagnose_confusion": diagnose_confusion, "uninitialized": uninitialized, "repair_access": repair_access, "generalize": generalize}
render, is_complete = mk.component(NAMESPACE, MODES)
