"""Mission 10.1 "The Missing Home": runtime storage - why the IR's symbols and temporaries need homes, and what a home is.

Stage modes (config["mode"]):

    find_missing_piece 10.1.1   four_things     10.1.2   why_persistent  10.1.3   meet_location  10.1.4
    map_symbols        10.1.5   map_temps       10.1.6   resolve_read    10.1.7   resolve_write  10.1.8
    labels_not_storage 10.1.9   tiny_map        10.1.10  diagnose_mapping 10.1.11  core_principle 10.1.12

Arc 9 asked "what work must happen?"; Arc 10 asks "where does the data that work uses live?"; Arc 11 will ask "how does execution carry the steps out?"
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_mission_kit as mk
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V
from components.compiler_construction.cc_arc10_model import INVARIANTS

NAMESPACE = "cc_arc10_m1"
Q_WORK, Q_WHERE, Q_RUN = "What work must happen, and in what order?", "Where does the data that work uses live?", "How does execution carry the steps out, one at a time?"


def find_missing_piece(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Find the Missing Runtime Piece", "Arc 9 turned the program into explicit instructions. Read them and decide what they still do not tell us.")
    rt = ctx.rt("basic")
    ui.show_source(rt.input.source)
    ui.show_ir(rt.input.unit)
    read = next(i for i in rt.input.unit.instructions if i.kind == ir.READ)
    items = [ui.Item(f"The instruction `{read.text()}` does NOT say:", ("which symbol is read", "which temporary receives the value", f"where the runtime keeps {read.a.sid} while the program runs", "that something is being read"),
                     f"where the runtime keeps {read.a.sid} while the program runs", "The instruction names a symbol and a temporary. A home for each of them is not part of the instruction."),
             ui.Item("Arc 9 answered which question?", (Q_WORK, Q_WHERE, Q_RUN), Q_WORK, "Arc 9 made the work explicit: instructions, temporaries, labels, blocks."),
             ui.Item("Arc 10 is about which question?", (Q_WORK, Q_WHERE, Q_RUN), Q_WHERE, "The instructions already say what to do; the new question is about the data those instructions touch."),
             ui.Item("Arc 11 will answer which question?", (Q_WORK, Q_WHERE, Q_RUN), Q_RUN, "Stepping through instructions against storage is what execution does."),
             ui.Item("Which of these need a runtime home? (select all)", ("semantic symbols", "temporaries", "labels", "the digits `10` written in the source text"), ("semantic symbols", "temporaries"),
                     "A value that must be held between instructions needs a home. A label names a position in the code, and a literal is delivered into a temporary by a CONST.", multi=True)]
    solved = ui.choice_task(ctx.inst, "miss", items)
    ctx.complete_if(solved, "Found the question Arc 10 answers.")


def four_things(ctx: mk.Ctx) -> None:
    ctx.header("🔠", "Four Different Things", "A variable is easy to say and easy to blur. Sort five things into their layer: they are NOT the same.")
    rt = ctx.rt("basic")
    sid = rt.input.symbols[0].sid
    name = rt.input.symbols[0].name
    obj = rt.canonical_map.by_owner(sid)
    value = mk.value_before(rt, sid, rt.input.n_steps)
    layers = ("source name", "semantic symbol", "storage object", "location", "value")
    items = [ui.Item(f"`{name}` as written in the program text is a:", layers, "source name", "It is spelling: two different variables can share it."),
             ui.Item(f"`{sid}` is a:", layers, "semantic symbol", "The semantic analysis gives each declared entity an identity, whatever it is called."),
             ui.Item(f"`{obj.object_id}` is a:", layers, "storage object", "This one records WHO owns a home: it connects a symbol to a location, and the `OBJ_` prefix marks it as the ownership record."),
             ui.Item(f"`{obj.location.text}` is a:", layers, "location", "A location is a logical cell in the frame - where something is kept."),
             ui.Item(f"`{mk.value_text(value)}` (what the program ends up holding in it) is a:", layers, "value", "A value is the data held right now; it can change while the location stays.")]
    solved = ui.choice_task(ctx.inst, "four", items)
    ctx.complete_if(solved, "Separated name, symbol, storage object, location and value.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the Value vs Location Lens"):
            V.value_location_lens(ctx.inst, rt)


def why_persistent(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Why a Variable Needs a Persistent Home", "A variable can hold different values at different times. Predict what its home holds as the program runs.")
    rt = ctx.rt("assign")
    ui.show_source(rt.input.source)
    ui.show_ir(rt.input.unit)
    sid = rt.input.symbols[0].sid
    steps = [2, 6, rt.input.n_steps]
    items = [ui.PItem(f"Value held in {mk.where(rt, sid)} just BEFORE step {k}{' (the end of the run)' if k == rt.input.n_steps else ''}:",
                      tuple(dict.fromkeys(("(no value yet)", "3", "4", "7"))), mk.value_text(mk.value_before(rt, sid, k))) for k in steps]
    solved = ui.prediction_task(ctx.inst, "values", items, reveal=lambda: st.caption(f"The location {mk.where(rt, sid)} never changed; only the value it holds did."))
    ctx.complete_if(solved, "Saw one location hold different values over time.")


def meet_location(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Meet a Runtime Location", "A location is a logical cell of the program frame F0, like `F0.slot0`. It is not a physical address.")
    rt = ctx.rt("basic")
    ui.show_map(rt.canonical_map, "The canonical storage map of this program")
    first = rt.canonical_map.symbols()[0]
    last_t = rt.canonical_map.temps()[-1]
    items = [ui.Item(f"Which location does {first.owner_id} (`{mk.sym_name(rt, first.owner_id)}`) own?", mk.loc_options(rt, "slot"), first.location.text, "Find the storage object whose owner is this symbol; its location is the answer."),
             ui.Item(f"Which cell does the temporary {last_t.owner_id} own?", mk.loc_options(rt, "temp"), last_t.location.text, "Temporaries have their own cells, numbered like the temporary."),
             ui.Item("How many source-variable slots does the frame F0 have?", mk.numeric_options(len(rt.canonical_map.symbols())), str(len(rt.canonical_map.symbols())), "Count the symbols that own a slot."),
             ui.Item("Is `F0.slot0` a physical memory address?", ("Yes - it is the address of the variable", "No - it is a logical cell of the program frame"), "No - it is a logical cell of the program frame",
                     "Arc 10 names cells abstractly. Exact addresses and byte offsets belong to later machine-level work.")]
    solved = ui.choice_task(ctx.inst, "meet", items)
    ctx.complete_if(solved, "Met logical runtime locations.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the Frame Blueprint"):
            V.frame_blueprint(ctx.inst, rt)


def map_symbols(ctx: mk.Ctx) -> None:
    ctx.header("🏠", "Give Each Symbol a Home", "Place every semantic symbol of this program in a cell of the program frame F0. Keep different symbols in different cells.")
    rt = ctx.rt("basic")
    ui.show_source(rt.input.source)
    solved = ui.mapping_task(ctx.inst, "sym", rt, tuple(s.sid for s in rt.input.symbols), ui.VALID)
    ctx.complete_if(solved, "Mapped every symbol to its own home.")


def map_temps(ctx: mk.Ctx) -> None:
    ctx.header("🧮", "Give Each Temporary a Cell", "Arc 9 made one fresh temporary per computed value. Place each temporary according to the canonical temporary policy.")
    rt = ctx.rt("basic")
    ui.show_ir(rt.input.unit)
    solved = ui.mapping_task(ctx.inst, "tmp", rt, tuple(t.name for t in rt.input.temps), ui.CANONICAL)
    ctx.complete_if(solved, "Gave every temporary its own cell by the canonical policy.")


def resolve_read(ctx: mk.Ctx) -> None:
    ctx.header("📖", "Resolve a READ", "A READ names a symbol and a temporary. Resolve both to their homes and say which way the data moves.")
    rt = ctx.rt("basic")
    acc = next(a for a in rt.accesses if a.kind == "READ")
    ui.show_ir(rt.input.unit, "ForgeIR", {acc.index: "resolve this one"})
    items = [ui.Item(f"`{rt.input.unit.instructions[acc.index].text()}` names which symbol?", tuple(s.sid for s in rt.input.symbols), acc.symbol, "Read the operand that is a symbol (S_...), not the temporary."),
             ui.Item("That symbol's storage object lives at:", mk.loc_options(rt, "slot"), acc.symbol_location, "Look up the storage object owned by that symbol."),
             ui.Item(f"The destination temporary {acc.temp} lives in:", mk.loc_options(rt, "temp"), acc.temp_location, "A temporary has its own cell, never a source-variable slot."),
             ui.Item("Which way does the data move?", ("from the temporary's cell into the symbol's location", "from the symbol's location into the temporary's cell"), "from the symbol's location into the temporary's cell",
                     "A READ takes the current value OUT of the variable's home.")]
    solved = ui.choice_task(ctx.inst, "read", items)
    ctx.complete_if(solved, "Resolved a READ to its locations.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the IR Storage Binding Map"):
            V.ir_storage_binding_map(ctx.inst, rt)


def resolve_write(ctx: mk.Ctx) -> None:
    ctx.header("✍️", "Resolve a WRITE", "A WRITE stores the value of a temporary into a variable's home. Resolve both sides.")
    rt = ctx.rt("basic")
    acc = next(a for a in rt.accesses if a.kind == "WRITE")
    ui.show_ir(rt.input.unit, "ForgeIR", {acc.index: "resolve this one"})
    items = [ui.Item(f"`{rt.input.unit.instructions[acc.index].text()}` stores a value into which symbol?", tuple(s.sid for s in rt.input.symbols), acc.symbol, "The symbol operand of a WRITE is the destination."),
             ui.Item("The value is read from which cell?", mk.loc_options(rt, "temp"), acc.temp_location, f"The source is the temporary {acc.temp}; use its own cell."),
             ui.Item("The value is stored into which location?", mk.loc_options(rt, "slot"), acc.symbol_location, "Resolve the symbol to its storage object, then to its location."),
             ui.Item("Which way does the data move?", ("from the temporary's cell into the symbol's location", "from the symbol's location into the temporary's cell"), "from the temporary's cell into the symbol's location",
                     "A WRITE puts a value INTO the variable's home.")]
    solved = ui.choice_task(ctx.inst, "write", items)
    ctx.complete_if(solved, "Resolved a WRITE to its locations.")


def labels_not_storage(ctx: mk.Ctx) -> None:
    ctx.header("🚧", "Labels Are Not Storage", "Arc 9 also has labels and literals. Decide which operands need a runtime home and which do not.")
    rt = ctx.rt("if_else")
    ui.show_ir(rt.input.unit)
    unit = rt.input.unit
    sym = next(i.a.sid for i in unit.instructions if i.kind == ir.READ)
    temp = next(i.dest.name for i in unit.instructions if i.kind == ir.READ)
    label = next(i.a.name for i in unit.instructions if i.kind == ir.LABEL)
    lit = next(i.a.text() for i in unit.instructions if i.kind == ir.CONST)
    opts = ("storage: a source-variable slot", "storage: a temporary cell", "not storage: a position in the code", "not storage: a constant that a CONST delivers into a temporary")
    items = [ui.Item(f"`{sym}` is:", opts, opts[0], "A semantic symbol owns a slot."), ui.Item(f"`{temp}` is:", opts, opts[1], "A temporary owns a temporary cell."),
             ui.Item(f"`{label}` is:", opts, opts[2], "A label marks a place in the instruction stream; jumping to it is not reading storage."),
             ui.Item(f"`{lit}` in `CONST`:", opts, opts[3], "The literal itself is part of the instruction; the value then lives in the temporary that CONST defines.")]
    solved = ui.choice_task(ctx.inst, "ops", items)
    ctx.complete_if(solved, "Separated storage from code positions and constants.")


def tiny_map(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Build a Tiny Storage Map", "A small program, every owner: its one symbol and its temporaries. Place them all in frame F0.")
    rt = ctx.rt("tiny")
    ui.show_source(rt.input.source)
    ui.show_ir(rt.input.unit)
    solved = ui.mapping_task(ctx.inst, "all", rt, tuple(o.owner_id for o in rt.canonical_map.objects), ui.VALID)
    ctx.complete_if(solved, "Built a complete tiny storage map.")


def diagnose_mapping(ctx: mk.Ctx) -> None:
    ctx.header("🩺", "Diagnose a Broken Mapping", "Someone mapped two symbols onto one location. Read the evidence and the replay, then diagnose.")
    rt = ctx.rt("basic")
    broken = FL.inject_map(rt.input, rt.canonical_map, FL.MapFault(FL.DUPLICATE_SLOT, "S_3", "S_1"))
    res = RP.build_runtime(rt.input.source, None, broken)
    ui.show_source(rt.input.source)
    ui.show_map(broken, "The submitted storage map")
    st.caption(f"Validator: **{res.report.status}** · the storage replay prints {list(res.trace.output)}; the Arc 9 interpreter prints {list(rt.trace.output)}")
    ui._evidence(res.report)
    replayed = res.trace.output[-1]
    items = [ui.Item("Which storage object breaks the allocation policy?", tuple(o.owner_id for o in rt.canonical_map.symbols()), "S_3", "The policy puts the first-declared symbol in slot0 and the next in slot1; find the object that is not where the policy puts it."),
             ui.Item("Which invariant is violated?", ui.INVARIANT_CHOICES, INVARIANTS["SLOT_COLLISION"], "State the rule that two homes in one cell break."),
             ui.Item("What does the storage replay print for this map?", mk.numeric_options(int(replayed), int(rt.trace.output[0])), replayed,
                     "Both symbols write into one cell, so the second write overwrites the first.")]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Diagnosed a collision from the evidence and its consequence.")


def core_principle(ctx: mk.Ctx) -> None:
    ctx.header("📐", "State the Core Storage Principle", "Put the chain together in your own words by choosing the statements that hold.")
    items = [ui.Item("Which statement is the core storage principle?", ("Every symbol that needs storage has exactly one storage object, which owns one location; the instruction names the symbol and the runtime finds the location",
                                                                          "Every variable name is the address of its value", "A temporary and a variable are the same thing with different names", "Locations are decided while the program runs, one at a time"),
                     "Every symbol that needs storage has exactly one storage object, which owns one location; the instruction names the symbol and the runtime finds the location",
                     "Identity (symbol), ownership (storage object) and place (location) are separate steps; the value is a fourth thing."),
             ui.Item("A location is...", ("what a variable currently holds", "where a value is kept", "the spelling of a name"), "where a value is kept", "Location answers 'where'; value answers 'what'."),
             ui.Item("A value is...", ("where a variable is kept", "what a location currently holds", "the identity of a symbol"), "what a location currently holds", "The value is the data; it changes while the location stays."),
             ui.Item("Does Arc 10 decide how instructions are carried out?", ("Yes - it executes them", "No - it only decides where their data lives; Arc 11 executes"), "No - it only decides where their data lives; Arc 11 executes",
                     "Arc 10 builds the homes; Arc 11 will use them to execute.")]
    solved = ui.choice_task(ctx.inst, "core", items)
    ctx.complete_if(solved, "Stated the core storage principle.")
    mk.save_to_forge(ctx, model=True, principles=(("SYMBOL_OBJECT_LOCATION", "A semantic symbol owns one storage object; the object owns one location; the location holds the current value."),),
                     policies={"symbol_location_policy": "one storage object per symbol; source slots in declaration order", "temporary_location_policy": "temporary tN owns cell tempN; never a source slot"})


MODES = {"find_missing_piece": find_missing_piece, "four_things": four_things, "why_persistent": why_persistent, "meet_location": meet_location, "map_symbols": map_symbols,
         "map_temps": map_temps, "resolve_read": resolve_read, "resolve_write": resolve_write, "labels_not_storage": labels_not_storage, "tiny_map": tiny_map,
         "diagnose_mapping": diagnose_mapping, "core_principle": core_principle}
render, is_complete = mk.component(NAMESPACE, MODES)
