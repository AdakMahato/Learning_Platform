"""Mission 10.6 "Inside the Stack Frame": the program frame F0, frames vs lexical scopes, and (as a clearly labelled TRANSFER example) activation records.

Stage modes (config["mode"]):

    why_frames 10.6.1         build_f0 10.6.2           place_locals 10.6.3      place_temps 10.6.4
    inspect_blueprint 10.6.5  frame_vs_scope 10.6.6     activation_record 10.6.7 frame_components 10.6.8
    nested_calls 10.6.9       why_no_call_frames 10.6.10 repair_frame 10.6.11    generalize 10.6.12

Activation records, calls and return information are GENERAL RUNTIME CONCEPTS - NOT FORGELANG V1 FEATURES (ForgeLang V1 has no functions).
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_mission_kit as mk
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V
from components.compiler_construction.cc_arc10_model import FRAME_OWNERSHIP_ERROR, INVARIANTS

NAMESPACE = "cc_arc10_m6"
PART_EXAMPLES = (("the value `a` that the caller passed in", "parameters"), ("a variable declared inside the called routine", "locals"), ("the result of `a * 2` while the routine runs", "temporaries"),
                 ("the point where execution continues when the call finishes", "return information"), ("which frame made this call", "caller relationship"))


def why_frames(ctx: mk.Ctx) -> None:
    ctx.header("🧰", "Why Execution Contexts Need Frames", "Storage has to be grouped by whoever owns it. That group is a frame.")
    rt = ctx.rt("alloc")
    items = [ui.Item("A frame groups together:", ("the storage that belongs to one execution context", "all the source code of the program", "every value the program ever computes", "the names visible in a scope"),
                     "the storage that belongs to one execution context", "A frame is a unit of storage ownership, not of code or naming."),
             ui.Item("How many execution contexts does a ForgeLang V1 program have?", mk.numeric_options(len(rt.smap.frames)), str(len(rt.smap.frames)), "V1 has no calls: the program runs as one context."),
             ui.Item("Which frame holds the variables and temporaries of a V1 program?", ("F0", "F1", "one frame per block"), rt.smap.frames[0], "The root program frame F0 holds everything in V1.")]
    solved = ui.choice_task(ctx.inst, "why", items)
    ctx.complete_if(solved, "Saw why storage is grouped into frames.")


def build_f0(ctx: mk.Ctx) -> None:
    ctx.header("🏗️", "Build the Program Frame F0", "Place every variable and temporary of this program in frame F0.")
    rt = ctx.rt("alloc")
    ui.show_source(rt.input.source)
    solved = ui.mapping_task(ctx.inst, "f0", rt, tuple(o.owner_id for o in rt.canonical_map.objects), ui.VALID)
    ctx.complete_if(solved, "Built the program frame F0.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the Frame Blueprint"):
            V.frame_blueprint(ctx.inst, rt)


def place_locals(ctx: mk.Ctx) -> None:
    ctx.header("📌", "Place the Locals", "Locals of nested blocks still live in the program frame. Predict where.")
    rt = ctx.rt("nested_scope")
    ui.show_source(rt.input.source)
    items = [ui.PItem(f"Frame and cell of {o.owner_id} (`{mk.sym_name(rt, o.owner_id)}`, declared in {o.scope_id}):", mk.loc_options(rt, "slot", 2), o.location.text) for o in rt.canonical_map.symbols()]
    items.append(ui.PItem("Number of frames the program needs after entering the block:", mk.numeric_options(1), "1"))
    solved = ui.prediction_task(ctx.inst, "locals", items)
    ctx.complete_if(solved, "Placed the locals of nested blocks in one frame.")


def place_temps(ctx: mk.Ctx) -> None:
    ctx.header("🧮", "Place the Temporaries", "Arc 9's temporaries live in the frame's temporary area.")
    rt = ctx.rt("temps3")
    ui.show_source(rt.input.source)
    ui.show_ir(rt.input.unit)
    mul = next(i for i in rt.input.unit.instructions if i.kind == ir.BIN and i.op == "*")
    items = [ui.Item("How many temporary cells does this program's frame need?", mk.numeric_options(len(rt.canonical_map.temps())), str(len(rt.canonical_map.temps())), "One per temporary."),
             ui.Item(f"Which cell holds the product (`{mul.text()}`)?", mk.loc_options(rt, "temp", 2), where_temp(rt, mul.dest.name), "The destination temporary of the multiplication."),
             ui.Item("In which frame do all the temporaries live?", ("F0", "F1", "a frame per temporary"), "F0", "There is one program frame."),
             ui.Item("Which area of the frame holds a temporary?", ("source storage (slots)", "temporary storage (cells)"), "temporary storage (cells)", "Temporaries never occupy a source-variable slot.")]
    solved = ui.choice_task(ctx.inst, "temps", items)
    ctx.complete_if(solved, "Placed the temporaries in the frame's temporary area.")


def where_temp(rt, name: str) -> str:
    return rt.canonical_map.by_owner(name).location.text


def inspect_blueprint(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Inspect the Blueprint", "A program with a nested block. Read its frame.")
    rt = ctx.rt("nested_scope")
    V.frame_blueprint(ctx.inst, rt)
    o = next(o for o in rt.canonical_map.symbols() if o.location.index == 1)
    items = [ui.Item("Which scope declared the object in `F0.slot1`?", tuple(s.id for s in rt.input.scopes), o.scope_id, "Read the scope column for that cell."),
             ui.Item("Does that scope have a frame of its own?", ("Yes", "No - it uses the program frame F0"), "No - it uses the program frame F0", "A block adds a scope, not a frame."),
             ui.Item("Which frame holds the OUTER variable?", ("F0", "F1"), "F0", "Both variables are in F0."),
             ui.Item("Which area of the frame holds the temporary t2?", ("source storage (slots)", "temporary storage (cells)"), "temporary storage (cells)", "Temporaries use the temporary area.")]
    solved = ui.choice_task(ctx.inst, "bp", items)
    ctx.complete_if(solved, "Read a frame blueprint with a nested scope.")


def frame_vs_scope(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Frame vs Lexical Scope", "Count what the model says about one program.")
    rt = ctx.rt("deep_shadow")
    ui.show_source(rt.input.source)
    items = [ui.Item("How many lexical scopes does this program have?", mk.numeric_options(len(rt.input.scopes)), str(len(rt.input.scopes)), "Count the program and each pair of braces."),
             ui.Item("How many frames does it have?", mk.numeric_options(len(rt.smap.frames)), str(len(rt.smap.frames)), "Frames belong to execution contexts, not to braces."),
             ui.Item("Which statement is true?", ("every lexical block creates an activation record", "a lexical block changes the logical scope stack but not the frame in ForgeLang V1", "frames and scopes are two names for the same thing"),
                     "a lexical block changes the logical scope stack but not the frame in ForgeLang V1", "A function call may create a frame; a lexical block does not automatically create one.")]
    solved = ui.choice_task(ctx.inst, "fvs", items)
    ctx.complete_if(solved, "Separated frames from lexical scopes.")


def activation_record(ctx: mk.Ctx) -> None:
    ctx.header("📦", "Meet an Activation Record", F.TRANSFER_NOTE)
    st.error(F.TRANSFER_NOTE)
    V.activation_record_explorer(ctx.inst)
    descr = dict(F.ACTIVATION_PARTS)
    parts = tuple(p for p, _ in F.ACTIVATION_PARTS)
    items = [ui.Item("Which part records where execution continues when the call finishes?", parts, "return information", "Think about what a returning call needs."),
             ui.Item("Which part holds the values the caller handed to the call?", parts, "parameters", "They are the inputs of the call."),
             ui.Item("Which part says which frame made the call?", parts, "caller relationship", "A returning call must find its caller.")]
    solved = ui.choice_task(ctx.inst, "ar", items)
    ctx.complete_if(solved, "Met an activation record (a general runtime concept, not a ForgeLang V1 feature).")


def frame_components(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Identify Frame Components", F.TRANSFER_NOTE)
    st.error(F.TRANSFER_NOTE)
    parts = tuple(p for p, _ in F.ACTIVATION_PARTS)
    items = [ui.Item(text, parts, part, "Decide whether it comes in with the call, belongs to the routine, is an intermediate value, or tells the runtime how to go back.") for text, part in PART_EXAMPLES]
    solved = ui.choice_task(ctx.inst, "parts", items)
    ctx.complete_if(solved, "Identified the components of an activation record.")


def nested_calls(ctx: mk.Ctx) -> None:
    ctx.header("🪆", "Nested Call Frames", F.TRANSFER_NOTE)
    st.error(F.TRANSFER_NOTE)
    keys = [chr(ord("a") + k) for k in range(len(F.CALL_SEQUENCE))]
    scrambled = [(keys[2], F.CALL_SEQUENCE[2]), (keys[0], F.CALL_SEQUENCE[0]), (keys[3], F.CALL_SEQUENCE[3]), (keys[1], F.CALL_SEQUENCE[1])]
    solved = ui.arrange_task(ctx.inst, "calls", scrambled, keys, hint="A frame is pushed when its call starts and popped when it returns; the most recent call returns first.")
    ctx.complete_if(solved, "Ordered the frames of nested calls (last in, first out).")


def why_no_call_frames(ctx: mk.Ctx) -> None:
    ctx.header("🚫", "Why ForgeLang V1 Has No Call Frames", "Check what V1 actually contains.")
    most = max(len(RP.build_runtime(p.source).smap.frames) for p in F.ALL_PROGRAMS if RP.build_runtime(p.source).input.ready)
    items = [ui.Item("Does ForgeLang V1 have function calls?", ("Yes", "No"), "No", "V1 has declarations, assignments, print, if and blocks - no functions."),
             ui.Item("What is the most frames any ForgeLang V1 program in this course needs?", mk.numeric_options(most), str(most), "Every program in the course uses the single program frame F0."),
             ui.Item("In a language WITH calls, what would normally create a new frame?", ("a lexical block", "a call", "a variable declaration"), "a call", "A call starts a new execution context."),
             ui.Item("So the nested blocks of a V1 program...", ("each get an activation record", "share the one program frame", "each get a heap region"), "share the one program frame", "Scopes nest; the frame does not.")]
    solved = ui.choice_task(ctx.inst, "nocalls", items)
    ctx.complete_if(solved, "Explained why ForgeLang V1 has no call frames.")


def repair_frame(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair a Frame Association", "One object claims a frame that does not exist. Diagnose it, then repair the layout.")
    rt = ctx.rt("alloc")
    broken = FL.inject_map(rt.input, rt.canonical_map, FL.MapFault(FL.WRONG_FRAME, "S_3"))
    ui.show_source(rt.input.source)
    solved, _ = ui.map_repair_task(ctx.inst, "fix", rt, broken, "S_3", FRAME_OWNERSHIP_ERROR, contract=ui.VALID)
    ctx.complete_if(solved, "Repaired a malformed frame association.")
    mk.incident_from_log(ctx, "cc10_frame_layout", "An Object in a Frame That Does Not Exist", "FRAME_LAYOUT_ERROR", "fix", source=rt.input.source, construct="int bonus",
                         invariant=INVARIANTS[FRAME_OWNERSHIP_ERROR], assumption="Putting a variable in a new frame is harmless as long as the program still has a place for it.",
                         takeaway="In ForgeLang V1 every storage object belongs to the program frame F0; a frame is created by an execution context, not by a variable.", owner="S_3", location="F1.slot1")


def generalize(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Generalize What a Frame Means", "State the frame rules in general.")
    items = [ui.Item("A frame is:", ("a block of code", "the storage belonging to one execution context", "a scope"), "the storage belonging to one execution context", "It groups storage by owner of execution."),
             ui.Item("ForgeLang V1's single frame is called:", ("F0", "main()", "the heap"), "F0", "The root program frame."),
             ui.Item("What does a frame typically hold in general?", ("parameters, locals, temporaries and return information", "only global constants", "only temporaries"), "parameters, locals, temporaries and return information", "Those are the parts of an activation record."),
             ui.Item("Frames and lexical scopes:", ("always correspond one to one", "are different ideas: calls create frames, braces create scopes"), "are different ideas: calls create frames, braces create scopes", "Do not confuse the physical frame with the logical scope stack.")]
    solved = ui.choice_task(ctx.inst, "gen", items)
    ctx.complete_if(solved, "Generalized what a frame means.")
    mk.save_to_forge(ctx, frame_model={"frame": "F0", "areas": ["source slots", "temporary cells"], "frames_in_v1": 1, "scopes_create_frames": False},
                     principles=(("FRAMES_ARE_NOT_SCOPES", "A frame is the storage of one execution context; a lexical block opens a scope, not a frame. ForgeLang V1 has one frame, F0."),))


MODES = {"why_frames": why_frames, "build_f0": build_f0, "place_locals": place_locals, "place_temps": place_temps, "inspect_blueprint": inspect_blueprint, "frame_vs_scope": frame_vs_scope,
         "activation_record": activation_record, "frame_components": frame_components, "nested_calls": nested_calls, "why_no_call_frames": why_no_call_frames, "repair_frame": repair_frame,
         "generalize": generalize}
render, is_complete = mk.component(NAMESPACE, MODES)
