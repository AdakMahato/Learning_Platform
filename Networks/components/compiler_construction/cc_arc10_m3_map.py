"""Mission 10.3 "Build the Storage Map": storage objects, the canonical allocation policy, collisions, canonical vs valid layouts, and why reuse is deferred.

Stage modes (config["mode"]):

    identify_objects 10.3.1   symbols_vs_temps 10.3.2   canonical_order 10.3.3    allocate_symbols 10.3.4
    allocate_temps   10.3.5   inspect_blueprint 10.3.6  diagnose_collision 10.3.7  repair_collision 10.3.8
    predict_location 10.3.9   canonical_vs_valid 10.3.10 verify_map 10.3.11        why_no_reuse 10.3.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc10_equivalence as EQ
from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_mission_kit as mk
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V
from components.compiler_construction.cc_arc10_model import INVARIANTS, SLOT_COLLISION, SLOT, TEMP, StorageObject

NAMESPACE = "cc_arc10_m3"


def identify_objects(ctx: mk.Ctx) -> None:
    ctx.header("📦", "Identify the Storage Objects", "Before allocating anything, count what needs a home. Read the program and its Arc 9 instructions.")
    rt = ctx.rt("alloc")
    ui.show_source(rt.input.source)
    ui.show_ir(rt.input.unit)
    n_s, n_t = len(rt.input.symbols), len(rt.input.temps)
    from components.compiler_construction import cc_arc9_ir_model as ir
    n_lab = sum(1 for i in rt.input.unit.instructions if i.kind == ir.LABEL)
    items = [ui.Item("How many semantic symbols does the program declare?", mk.numeric_options(n_s), str(n_s), "Count declarations: each introduces one symbol."),
             ui.Item("How many temporaries does Arc 9's lowering use?", mk.numeric_options(n_t), str(n_t), "Count the distinct temporaries in the instructions (t0, t1, ...)."),
             ui.Item("How many storage objects does the program need in all?", mk.numeric_options(n_s + n_t), str(n_s + n_t), "Every symbol and every temporary owns one storage object."),
             ui.Item("How many labels in this program need storage?", mk.numeric_options(0, n_lab), "0", "A label names a code position; it never owns storage.")]
    solved = ui.choice_task(ctx.inst, "count", items)
    ctx.complete_if(solved, "Identified the storage objects of a program.")


def symbols_vs_temps(ctx: mk.Ctx) -> None:
    ctx.header("🧬", "Symbols and Temporaries Are Different Owners", "Some storage objects belong to the programmer's variables, others to the compiler's intermediate values. Sort six of them.")
    rt = ctx.rt("alloc")
    opts = ("a source variable (owns a slot)", "a compiler temporary (owns a temporary cell)")
    pick = [o for o in rt.canonical_map.symbols()][:3] + [o for o in rt.canonical_map.temps()][::3][:3]
    items = [ui.Item(f"{o.owner_id} (type {o.type}) is:", opts, opts[0] if o.owner_kind == "SYMBOL" else opts[1], "Symbols are named S_<number>; temporaries are named t<number>.") for o in pick]
    solved = ui.choice_task(ctx.inst, "kinds", items)
    ctx.complete_if(solved, "Sorted storage objects by owner.")


def canonical_order(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Discover the Canonical Order", "The allocator is deterministic. From what you saw, predict where it puts things.")
    rt = ctx.rt("alloc")
    ui.show_source(rt.input.source)
    ui.show_map(rt.canonical_map, "Map of the FIRST variable only is shown as a hint") if False else None
    syms = rt.canonical_map.symbols()
    items = [ui.PItem(f"Location of {o.owner_id} (`{mk.sym_name(rt, o.owner_id)}`):", mk.loc_options(rt, "slot", 2), o.location.text) for o in syms]
    t = rt.canonical_map.temps()[4]
    items.append(ui.PItem(f"Cell of the temporary {t.owner_id}:", mk.loc_options(rt, "temp", 2), t.location.text))
    solved = ui.prediction_task(ctx.inst, "order", items, reveal=lambda: st.caption("Policy: source variables take slots in the order the program declares them; a temporary tN takes cell N."))
    ctx.complete_if(solved, "Predicted the canonical allocation order.")


def allocate_symbols(ctx: mk.Ctx) -> None:
    ctx.header("🏗️", "Allocate the Source Slots", "Apply the canonical allocation policy to the program's variables.")
    rt = ctx.rt("alloc")
    ui.show_source(rt.input.source)
    solved = ui.mapping_task(ctx.inst, "sym", rt, tuple(s.sid for s in rt.input.symbols), ui.CANONICAL)
    ctx.complete_if(solved, "Allocated the source slots by the canonical policy.")


def allocate_temps(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Allocate the Temporary Cells", "Apply the canonical temporary policy to every temporary Arc 9 created.")
    rt = ctx.rt("alloc")
    ui.show_ir(rt.input.unit)
    solved = ui.mapping_task(ctx.inst, "tmp", rt, tuple(t.name for t in rt.input.temps), ui.CANONICAL)
    ctx.complete_if(solved, "Allocated the temporary cells by the canonical policy.")


def inspect_blueprint(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Read the Frame Blueprint", "The blueprint is the frame as the model sees it. Answer from it.")
    rt = ctx.rt("alloc")
    V.frame_blueprint(ctx.inst, rt)
    s2 = next(o for o in rt.canonical_map.symbols() if o.location.index == 2)
    items = [ui.Item("Which owner holds `F0.slot2`?", tuple(o.owner_id for o in rt.canonical_map.symbols()), s2.owner_id, "Read the source-storage table."),
             ui.Item("What type does that slot's object have?", ("int", "bool"), s2.type, "A storage object has the type of its owner."),
             ui.Item("How many frames does this program have?", mk.numeric_options(1), "1", "Blocks and statements do not create frames; there is one program frame."),
             ui.Item("How many temporary cells does the frame hold?", mk.numeric_options(len(rt.canonical_map.temps())), str(len(rt.canonical_map.temps())), "One per temporary.")]
    solved = ui.choice_task(ctx.inst, "bp", items)
    ctx.complete_if(solved, "Read the frame blueprint.")


def diagnose_collision(ctx: mk.Ctx) -> None:
    ctx.header("🩺", "Diagnose a Slot Collision", "A boolean variable and an integer variable were put in one cell. Read the evidence and what the replay does.")
    rt = ctx.rt("alloc")
    broken = FL.inject_map(rt.input, rt.canonical_map, FL.MapFault(FL.DUPLICATE_SLOT, "S_5", "S_3"))
    res = RP.build_runtime(rt.input.source, None, broken)
    ui.show_source(rt.input.source)
    ui.show_map(broken, "The submitted storage map")
    ui._evidence(res.report)
    outcomes = ("it prints 12 as usual", "it faults: an operation receives a value of the wrong type", "it prints 4", "it stops before the first store")
    got = outcomes[1] if res.trace.fault == "TYPE_FAULT" else outcomes[0] if list(res.trace.output) == ["12"] else outcomes[2]
    items = [ui.Item("Which storage object breaks the allocation policy?", tuple(o.owner_id for o in rt.canonical_map.symbols()), "S_5", "The policy gives the third-declared variable the third slot."),
             ui.Item("Which invariant is violated?", ui.INVARIANT_CHOICES, INVARIANTS[SLOT_COLLISION], "State the rule that two homes in one cell break."),
             ui.Item("What does the storage replay do with this map?", outcomes, got, "Follow the writes: the later write replaces the value the other variable expects, and a boolean can reach an addition.")]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Diagnosed a collision and its consequence.")


def repair_collision(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair the Collision", "Two symbols share a cell. Diagnose it, then repair the layout without changing which symbol owns which object.")
    rt = ctx.rt("alloc")
    broken = FL.inject_map(rt.input, rt.canonical_map, FL.MapFault(FL.DUPLICATE_SLOT, "S_3", "S_1"))
    ui.show_source(rt.input.source)
    solved, _ = ui.map_repair_task(ctx.inst, "fix", rt, broken, "S_3", SLOT_COLLISION, contract=ui.VALID)
    ctx.complete_if(solved, "Repaired a slot collision and verified the layout.")
    mk.incident_from_log(ctx, "cc10_slot_collision", "Two Symbols in One Slot", "SLOT_COLLISION", "fix", source=rt.input.source, construct="int total / int bonus",
                         invariant=INVARIANTS[SLOT_COLLISION], assumption="Two variables can share a cell as long as the program still seems to run.",
                         takeaway="One storage object per cell: sharing a cell lets one variable's write overwrite another's value.", owner="S_3", location="F0.slot0")


def predict_location(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Predict Locations from the Policy", "A new program. Use only the policy (declaration order, tN → cell N) to predict.")
    rt = ctx.rt("sibling_blocks")
    ui.show_source(rt.input.source)
    items = [ui.PItem(f"Location of {o.owner_id} (`{mk.sym_name(rt, o.owner_id)}`, declared in {o.scope_id}):", mk.loc_options(rt, "slot", 2), o.location.text) for o in rt.canonical_map.symbols()]
    t = rt.canonical_map.temps()[5]
    items.append(ui.PItem(f"Cell of the temporary {t.owner_id}:", mk.loc_options(rt, "temp", 2), t.location.text))
    solved = ui.prediction_task(ctx.inst, "loc", items, reveal=lambda: st.caption("Sibling blocks still take their slots in declaration order: the policy never reuses a slot."))
    ctx.complete_if(solved, "Predicted locations from the policy.")


def canonical_vs_valid(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Canonical, Valid Equivalent, or Invalid?", "Four layouts of the same storage objects. Classify each one. (Temporaries are canonical in all four.)")
    rt = ctx.rt("alloc")
    syms = rt.canonical_map.symbols()

    def make(moves: dict[str, tuple[str, int]]):
        m = rt.canonical_map
        for o in syms:
            if o.owner_id in moves:
                kind, idx = moves[o.owner_id]
                m = m.with_object(o.moved(type(o.location)(o.location.region, "F0", kind, idx)))
        return m
    layouts = [("A", make({})), ("B", make({"S_1": (SLOT, 2), "S_3": (SLOT, 0), "S_5": (SLOT, 1)})), ("C", make({"S_5": (SLOT, 0)})), ("D", make({"S_5": (TEMP, 20)}))]
    names = ("canonical layout", "valid equivalent layout (cells renamed)", "invalid layout")
    items = []
    for tag, m in layouts:
        text = ", ".join(f"{o.owner_id}→{o.location.text}" for o in m.symbols())
        truth = names[0] if EQ.identical_layout(m, rt.canonical_map) else names[1] if EQ.valid_equivalent_layout(rt.input, m, rt.canonical_map) else names[2]
        items.append(ui.Item(f"Layout {tag}: {text}", names, truth, "Canonical = exactly the policy's cells. Valid equivalent = same owners in different, non-colliding cells of the right kind. Invalid = a collision, a wrong kind or a wrong frame."))
    solved = ui.choice_task(ctx.inst, "cls", items)
    ctx.complete_if(solved, "Classified layouts as canonical, valid equivalent or invalid.")


def verify_map(ctx: mk.Ctx) -> None:
    ctx.header("✅", "Verify a Complete Storage Map", "Place every owner - variables and temporaries - then let the engine verify your map end to end.")
    rt = ctx.rt("alloc")
    ui.show_source(rt.input.source)
    solved = ui.mapping_task(ctx.inst, "all", rt, tuple(o.owner_id for o in rt.canonical_map.objects), ui.VALID)
    ctx.complete_if(solved, "Verified a complete storage map.")
    if solved:
        mine = ui.placed_map(rt, ui.state(ctx.inst)["all"])
        res = RP.build_runtime(rt.input.source, None, mine)
        st.markdown(f"**Your map through the whole ladder:** {res.status}")
        st.dataframe([{"Rung": n, "Reached": "yes" if ok else "NO"} for n, ok in res.ladder], hide_index=True, width="stretch")


def why_no_reuse(ctx: mk.Ctx) -> None:
    ctx.header("🚫", "Why Arc 10 Does Not Reuse Cells", "Every owner got its own cell, even when its value is no longer needed. Explain why.")
    rt = ctx.rt("alloc")
    n = len(rt.canonical_map.objects)
    items = [ui.Item("Why does Arc 10 give every storage object its own cell?", ("Knowing a value is no longer needed requires liveness analysis, a later topic; Arc 10 stays conservative",
                                                                              "Cells are expensive, so sharing is forbidden forever", "Temporaries are always needed until the program ends", "The frame cannot hold more than one object"),
                     "Knowing a value is no longer needed requires liveness analysis, a later topic; Arc 10 stays conservative", "Safe sharing of a cell depends on proving the old value is dead; that proof is not part of this arc."),
             ui.Item(f"How many cells does the conservative policy use for this program's {n} storage objects?", mk.numeric_options(n), str(n), "One cell per object."),
             ui.Item("Under Arc 10's rule, two objects whose lifetimes never overlap and share a cell are:", ("a collision", "an optimization the validator accepts"), "a collision", "This model keeps ONE object per cell; sharing is deferred to a later arc."),
             ui.Item("Does the conservative policy change what the program means?", ("Yes", "No - it only decides where values live"), "No - it only decides where values live", "Layout never changes meaning; a valid layout reproduces the program's behavior.")]
    solved = ui.choice_task(ctx.inst, "reuse", items)
    ctx.complete_if(solved, "Explained why slot reuse is deferred.")
    if ui.is_done(ctx.inst, ctx.namespace):
        V.slot_allocation_inspector(ctx.inst, rt)
    mk.save_to_forge(ctx, policies={"canonical_frame_policy": "one program frame F0; one storage object per cell; no slot reuse"},
                     principles=(("ONE_OBJECT_PER_CELL", "Every storage object owns a distinct cell; sharing cells between non-overlapping lifetimes is deferred until liveness is available."),), example=("alloc_map", rt.input.source))


MODES = {"identify_objects": identify_objects, "symbols_vs_temps": symbols_vs_temps, "canonical_order": canonical_order, "allocate_symbols": allocate_symbols, "allocate_temps": allocate_temps,
         "inspect_blueprint": inspect_blueprint, "diagnose_collision": diagnose_collision, "repair_collision": repair_collision, "predict_location": predict_location,
         "canonical_vs_valid": canonical_vs_valid, "verify_map": verify_map, "why_no_reuse": why_no_reuse}
render, is_complete = mk.component(NAMESPACE, MODES)
