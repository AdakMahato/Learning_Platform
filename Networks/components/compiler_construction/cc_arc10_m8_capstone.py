"""Mission 10.8 "The Runtime Memory Review": the constructive capstone.

The learner BUILDS the storage map (symbol cells in 10.8.3, temporary cells in 10.8.4), the scope events (10.8.6) and the lifetime events (10.8.7). Everything
that follows is DERIVED from what the learner built: the frame blueprint, the shadowing evidence and the resolution of every Arc 9 access (10.8.5, 10.8.8, 10.8.9),
the seeded fault is injected into THE LEARNER'S map (10.8.10) and repaired by the learner (10.8.11), and the final review runs the real validator and storage replay
on the learner's own layout (10.8.12). `runtime_storage_ready` is recorded only after that review.

Stage modes (config["mode"]):

    read_handoff 10.8.1       inventory 10.8.2          symbol_locations 10.8.3    temp_locations 10.8.4
    frame_blueprint 10.8.5    scope_timeline 10.8.6     lifetime_timeline 10.8.7   verify_shadowed 10.8.8
    resolve_accesses 10.8.9   seeded_fault 10.8.10      repair_fault 10.8.11       final_review 10.8.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_lifetime as L
from components.compiler_construction import cc_arc10_mission_kit as mk
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_trace as T
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V
from components.compiler_construction import cc_forge_state as forge
from components.compiler_construction.cc_arc10_model import ACTIVATE, DEACTIVATE, ENTER_SCOPE, EXIT_SCOPE, INVARIANTS, SHADOWING_STORAGE_ERROR

NAMESPACE = "cc_arc10_m8"
FIXTURE = "rt_capstone"


def _rt(ctx: mk.Ctx) -> RP.RuntimeProgram:
    return ctx.rt(FIXTURE)


def _task(ctx: mk.Ctx, stage: int, name: str) -> dict:
    return ui.state(ctx.stage_inst(stage)).get(name, {})


def _learner_map(ctx: mk.Ctx):
    """The learner's own committed storage map (their solved symbol and temporary placements), or None."""
    return ui.placed_map(_rt(ctx), _task(ctx, 3, "sym"), _task(ctx, 4, "tmp"))


def _need(ctx: mk.Ctx, stages: tuple[int, ...]) -> bool:
    missing = [k for k in stages if not any(v.get("solved") for v in ui.state(ctx.stage_inst(k)).values() if isinstance(v, dict))]
    if missing:
        st.info(f"Complete stage(s) {', '.join(f'10.8.{k}' for k in missing)} first - this stage works on the storage you built there.")
        return False
    return True


def _vb(rt_l: RP.RuntimeProgram, owner: str, step: int):
    return T.values_before(rt_l.trace, step).get(rt_l.smap.by_owner(owner).location.text)


def read_handoff(ctx: mk.Ctx) -> None:
    ctx.header("📥", "Read the Semantic and IR Handoff", "Runtime storage is built from what Arcs 7-9 established. Read the handoff for an unfamiliar program.")
    rt = _rt(ctx)
    ui.show_source(rt.input.source)
    ui.show_ir(rt.input.unit)
    items = [ui.Item("What is the status of the handoff for this program?", ("READY", "LOWERING_NOT_READY"), rt.input.status, "The program is valid and Arc 9 produced valid IR."),
             ui.Item("How many semantic symbols does the handoff provide?", mk.numeric_options(len(rt.input.symbols)), str(len(rt.input.symbols)), "Each declaration is one symbol, even when spellings repeat."),
             ui.Item("How many lexical scopes does the program have?", mk.numeric_options(len(rt.input.scopes)), str(len(rt.input.scopes)), "The program plus every pair of braces (including the `if` body)."),
             ui.Item("How many Arc 9 temporaries need cells?", mk.numeric_options(len(rt.input.temps)), str(len(rt.input.temps)), "Count the distinct temporaries in the instructions."),
             ui.Item("Which question does Arc 10 NOT answer again?", ("which symbol each name means", "where the data lives", "which cell a symbol occupies"), "which symbol each name means", "Meaning was established by Arcs 7 and 8; Arc 10 consumes it.")]
    solved = ui.choice_task(ctx.inst, "hand", items)
    ctx.complete_if(solved, "Read the handoff.")


def inventory(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Inventory the Runtime Storage Objects", "Count what needs a home.")
    rt = _rt(ctx)
    ui.show_source(rt.input.source)
    names = [s.name for s in rt.input.symbols]
    empty = sum(1 for s in rt.input.scopes if not s.symbols)
    items = [ui.Item("How many source-variable slots will the frame need?", mk.numeric_options(len(rt.input.symbols)), str(len(rt.input.symbols)), "One per declared symbol."),
             ui.Item("How many temporary cells?", mk.numeric_options(len(rt.input.temps)), str(len(rt.input.temps)), "One per temporary."),
             ui.Item("How many storage objects in all?", mk.numeric_options(len(rt.canonical_map.objects)), str(len(rt.canonical_map.objects)), "Symbols plus temporaries."),
             ui.Item("How many different symbols are spelled `limit`?", mk.numeric_options(names.count("limit")), str(names.count("limit")), "Count the declarations spelled `limit`."),
             ui.Item("How many scopes declare no symbol directly?", mk.numeric_options(empty), str(empty), "Look for braces that contain no declaration of their own.")]
    solved = ui.choice_task(ctx.inst, "inv", items)
    ctx.complete_if(solved, "Inventoried the runtime storage objects.")


def symbol_locations(ctx: mk.Ctx) -> None:
    ctx.header("🏠", "Construct the Symbol Locations", "Place every semantic symbol - note the two `limit` variables - in a cell of frame F0. This map is YOURS: later stages use it.")
    rt = _rt(ctx)
    ui.show_source(rt.input.source)
    solved = ui.mapping_task(ctx.inst, "sym", rt, tuple(s.sid for s in rt.input.symbols), ui.VALID)
    ctx.complete_if(solved, "Constructed the symbol locations.")


def temp_locations(ctx: mk.Ctx) -> None:
    ctx.header("🧮", "Construct the Temporary Locations", "Place every Arc 9 temporary by the canonical temporary policy.")
    rt = _rt(ctx)
    ui.show_ir(rt.input.unit)
    solved = ui.mapping_task(ctx.inst, "tmp", rt, tuple(t.name for t in rt.input.temps), ui.CANONICAL)
    ctx.complete_if(solved, "Constructed the temporary locations.")


def frame_blueprint(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Build the Frame Blueprint", "Your symbol and temporary placements are now one frame. Read it and answer from YOUR map.")
    if not _need(ctx, (3, 4)):
        return
    rt = _rt(ctx)
    mine = _learner_map(ctx)
    rt_l = RP.build_runtime(rt.input.source, None, mine)
    V.frame_blueprint(ctx.inst, rt_l)
    outer, inner = rt_l.smap.by_owner("S_1"), rt_l.smap.by_owner("S_7")
    slots = mk.loc_options(rt, "slot", 2)
    items = [ui.Item("Which cell holds the OUTER `limit` (S_1) in your map?", slots, outer.location.text, "Read your own source-storage table."),
             ui.Item("Which cell holds the INNER `limit` (S_7) in your map?", slots, inner.location.text, "Read your own source-storage table."),
             ui.Item("Are the two `limit` variables in the same cell?", ("Yes", "No"), "Yes" if outer.location == inner.location else "No", "Compare the two cells."),
             ui.Item("How many frames does your map use?", mk.numeric_options(len(rt_l.smap.frames)), str(len(rt_l.smap.frames)), "Count the frames in the blueprint."),
             ui.Item("Does your map pass the storage validator?", ("Yes", "No"), "Yes" if rt_l.report.valid else "No", "Read the validator's verdict for your map.")]
    solved = ui.choice_task(ctx.inst, "bp", items)
    ctx.complete_if(solved, "Read the frame blueprint of your own map.")


def scope_timeline(ctx: mk.Ctx) -> None:
    ctx.header("📚", "Build the Scope-Stack Timeline", "EXECUTED SCOPE TRACE - which scope transitions actually occurred on this run? The static scope model lists every scope that exists; a scope on a branch this run never takes exists statically but is never entered, so it has no events here.")
    rt = _rt(ctx)
    ui.show_source(rt.input.source)
    expected = [(e.step, e.kind, e.scope) for e in L.scope_events(rt.events)]
    solved = ui.events_task(ctx.inst, "scope", (ENTER_SCOPE, EXIT_SCOPE), tuple(s.id for s in rt.input.scopes), expected)
    ctx.complete_if(solved, "Built the scope-stack timeline.")


def lifetime_timeline(ctx: mk.Ctx) -> None:
    ctx.header("⏳", "Build the Lifetime Timeline", "List when each symbol's storage becomes ACTIVE and when it is deactivated.")
    rt = _rt(ctx)
    ui.show_source(rt.input.source)
    expected = [(e.step, e.kind, e.owner) for e in L.lifetime_events(rt.events)]
    solved = ui.events_task(ctx.inst, "life", (ACTIVATE, DEACTIVATE), tuple(s.sid for s in rt.input.symbols), expected,
                            contract_text="Contract - CANONICAL EVENT ORDER: list activations and deactivations in the order execution produces them; deactivations at the same moment may be listed in either order.")
    ctx.complete_if(solved, "Built the lifetime timeline.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the Lifetime Timeline"):
            V.lifetime_timeline(ctx.inst, rt)


def verify_shadowed(ctx: mk.Ctx) -> None:
    ctx.header("🪞", "Verify the Shadowed `limit` Locations", "Using YOUR map, check that the two `limit` variables stay distinct through the run.")
    if not _need(ctx, (3, 4, 6, 7)):
        return
    rt = _rt(ctx)
    mine = _learner_map(ctx)
    rt_l = RP.build_runtime(rt.input.source, None, mine)
    final_pc = mk.pc_of(rt_l, "READ", "S_1", 0)
    final_step = mk.step_of_pc(rt_l, final_pc)
    opts = ("(no value yet)", "4", "5", "12")
    items = [ui.Item(f"The OUTER `limit` ({rt_l.smap.by_owner('S_1').location.text}) holds what just before the final print's READ (step {final_step})?", opts, mk.value_text(_vb(rt_l, "S_1", final_step)), "Trace the writes to that cell."),
             ui.Item(f"The INNER `limit` ({rt_l.smap.by_owner('S_7').location.text}) holds what at that moment (its object is inactive)?", opts, mk.value_text(_vb(rt_l, "S_7", final_step)), "The inner object kept its own cell and value."),
             ui.Item("While the inner scope is open, `limit` in `value < limit` resolves to:", tuple(s.sid for s in rt.input.symbols if s.name == "limit"), "S_7", "Lookup finds the innermost scope that declares `limit`."),
             ui.Item("Did the inner `limit = 4` change the outer variable?", ("Yes", "No"), "Yes" if _vb(rt_l, "S_1", final_step) != 12 else "No", "Compare the outer cell's value with its initial value."),
             ui.Item("Does the storage replay with YOUR map match the Arc 9 execution?", ("Yes", "No"), "Yes" if rt_l.reconciliation.match else "No", "Read the reconciliation of your layout.")]
    solved = ui.choice_task(ctx.inst, "shadow", items)
    ctx.complete_if(solved, "Verified the shadowed locations on your own map.")


def resolve_accesses(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Resolve Arc 9's READ/WRITE Instructions", "Resolve six of the program's symbol accesses to a location in YOUR map.")
    if not _need(ctx, (3, 4)):
        return
    rt = _rt(ctx)
    mine = _learner_map(ctx)
    rt_l = RP.build_runtime(rt.input.source, None, mine)
    ui.show_ir(rt.input.unit)
    syms = [a for a in rt_l.accesses if a.symbol]
    picks = [syms[k] for k in (0, 2, 3, 4, 7, 9)]
    cells = tuple(o.location.text for o in rt_l.smap.symbols()) + ("F0.slot9",)
    items = [ui.Item(f"`{rt.input.unit.instructions[a.index].text()}` (instruction {a.index}) {'stores into' if a.direction == 'store' else 'loads from'} which location?", cells, a.symbol_location, "Resolve the symbol it names to its storage object in your map.") for a in picks]
    solved = ui.choice_task(ctx.inst, "res", items)
    ctx.complete_if(solved, "Resolved Arc 9's accesses through your map.")


def _fault(ctx: mk.Ctx):
    rt = _rt(ctx)
    mine = _learner_map(ctx)
    return rt, mine, FL.inject_map(rt.input, mine, FL.MapFault(FL.SHARED_SHADOW, "S_7", "S_1"))


def seeded_fault(ctx: mk.Ctx) -> None:
    ctx.header("🧨", "A Seeded Storage Fault", "A colleague edited YOUR map. Read the validator's evidence and the replay, then diagnose.")
    if not _need(ctx, (3, 4)):
        return
    rt, mine, broken = _fault(ctx)
    res = RP.build_runtime(rt.input.source, None, broken)
    ui.show_map(broken, "Your map after the colleague's edit")
    ui._evidence(res.report)
    st.caption(f"Storage replay prints {list(res.trace.output)}; the Arc 9 interpreter prints {list(rt.trace.output)}.")
    items = [ui.Item("Which storage object was moved?", tuple(s.sid for s in rt.input.symbols), "S_7", "Find the object that now shares a cell with a symbol it must stay separate from."),
             ui.Item("Which invariant is violated?", ui.INVARIANT_CHOICES, INVARIANTS[SHADOWING_STORAGE_ERROR], "Same-spelled symbols are different entities and keep different storage objects."),
             ui.Item("What does the final print show with the edited map?", ("12 (correct)", "4 (the inner value leaked out)", "5", "nothing"), "4 (the inner value leaked out)" if res.trace.output and res.trace.output[-1] == "4" else "12 (correct)",
                     "The inner write overwrote the outer variable's cell.")]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Diagnosed the seeded fault in your own map.")


def repair_fault(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Diagnose and Repair the Fault", "Diagnose first, then repair the edited map. The engine re-runs after every edit.")
    if not _need(ctx, (3, 4, 10)):
        return
    rt, mine, broken = _fault(ctx)
    solved, _ = ui.map_repair_task(ctx.inst, "fix", rt, broken, "S_7", SHADOWING_STORAGE_ERROR, contract=ui.VALID)
    ctx.complete_if(solved, "Repaired the fault in your own map.")


def final_review(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "The Final Runtime Memory Review", "The real validator and storage replay run on YOUR layout. Review it, then file it.")
    missing = [k for k in range(1, 12) if not any(v.get("solved") for v in ui.state(ctx.stage_inst(k)).values() if isinstance(v, dict))]
    if missing:
        st.info(f"Complete stage(s) {', '.join(f'10.8.{k}' for k in missing)} first - this review is built from your own work in them.")
        return
    rt = _rt(ctx)
    mine = _learner_map(ctx)
    rt_l = RP.build_runtime(rt.input.source, None, mine)
    recorded = ui.state(ctx.inst).get("filed_fp")
    V.runtime_handoff_dossier(ctx.inst, rt_l, recorded_fp=recorded)
    items = [ui.Item("Status of the pipeline on your layout:", (RP.LADDER[-1], RP.LADDER[2], RP.STATUS_INVALID), rt_l.status, "Read the ladder: the status is the highest rung reached."),
             ui.Item("What does the storage replay of your layout print?", tuple(dict.fromkeys((" | ".join(rt_l.trace.output), "4", "5 | 12", "nothing"))), " | ".join(rt_l.trace.output), "Read the replayed output."),
             ui.Item("Does that agree with the Arc 9 interpreter?", ("Yes", "No"), "Yes" if rt_l.reconciliation.match else "No", "Read the reconciliation."),
             ui.Item("Does this review verify the layout for every ForgeLang program?", ("Yes", "No - it verifies this program's layout"), "No - it verifies this program's layout", "One program's verification is evidence about that program only.")]
    solved = ui.choice_task(ctx.inst, "final", items, check_label="Submit the review")
    if solved:
        fix = ui.state(ctx.stage_inst(11)).get("fix", {})
        repaired = bool(fix.get("solved"))
        if st.button("File the runtime memory review in the Compiler Forge", key=ctx.key("file")):
            forge.set_runtime_model("ForgeRuntime V1 (program frame F0, abstract cells)", ["STACK"])
            forge.set_runtime_policies(canonical_frame_policy="one program frame F0; source slots and temporary cells; one storage object per cell; no slot reuse",
                                       symbol_location_policy="one storage object per semantic symbol; slots in declaration order (valid layouts: cells renamed)",
                                       temporary_location_policy="temporary tN owns cell tempN; never a source slot",
                                       scope_lifetime_policy="scope entry allocates; the initializing store activates; scope exit deactivates (last declared first)",
                                       shadowing_policy="same-spelled symbols keep distinct semantic ids, storage objects and cells; lookup is innermost-scope-first")
            for pid, text in (("LOCATION_IS_NOT_VALUE", "A location answers where; a value answers what; a symbol answers which entity; a storage object records who owns which home."),
                              ("VERIFICATION_LADDER", "Runtime storage is verified in rungs - mapped, valid, lifetimes, accesses, replay, reconciliation - and each rung claims only what it checked.")):
                forge.add_runtime_principle(pid, text)
            forge.set_frame_model({"frame": "F0", "areas": ["source slots", "temporary cells"], "frames_in_v1": 1, "scopes_create_frames": False})
            forge.add_verified_storage_map("capstone_runtime_review", rt.input.source, RP.compact_summary(rt_l))
            forge.set_runtime_capstone_dossier({"case_id": FIXTURE, "status": rt_l.status, "fingerprint": rt_l.fingerprint, "symbols": len(rt_l.smap.symbols()), "temps": len(rt_l.smap.temps()),
                                                "scopes": len(rt_l.input.scopes), "frames": len(rt_l.smap.frames), "learner_built": True, "repair_verified": repaired})
            forge.record_incident_keyed(
                "cc10_capstone_review", "Runtime Memory Review",
                initial_assumption="If every variable has some cell, the storage model is right.",
                observed_evidence=f"Your layout of {len(rt_l.smap.objects)} storage objects reached {rt_l.status}; the replay printed {list(rt_l.trace.output)}. A seeded shadowing fault in your map was repaired in {len(fix.get('log', []))} edit(s) (verified: {repaired}).",
                diagnosis="Correct storage needs every symbol to own exactly one object in its own cell, lifetimes that follow the executed scopes, and accesses that resolve to the owner the semantic analysis bound.",
                learning_takeaway="Build the map from the policy, derive blueprints and lifetimes from it, verify every rung, and repair by editing one object and re-running everything.",
                details={"category": "CAPSTONE_RUNTIME_REVIEW", "case_id": FIXTURE, "status": rt_l.status, "repair_verified": repaired})
            forge.set_runtime_status("runtime_storage_ready")
            forge.set_arc_status("Arc 10 complete")
            ui.state(ctx.inst)["filed"] = True
            ui.state(ctx.inst)["filed_fp"] = rt_l.fingerprint
        if ui.state(ctx.inst).get("filed"):
            ui.forge_status_panel()
            ui.mark_done(ctx.inst, NAMESPACE)
            st.markdown("Arc 7 gave **meaning**, Arc 8 gave **information flow**, Arc 9 gave **explicit instructions**, Arc 10 gave **runtime storage**. "
                        "*How does the runtime machine actually carry out those instructions one step at a time?* - that is Arc 11.")
    ui.done_caption(ctx.inst, NAMESPACE, "Filed the runtime memory review: contract, verified storage map and a canonical incident are now in the Compiler Forge.")


MODES = {"read_handoff": read_handoff, "inventory": inventory, "symbol_locations": symbol_locations, "temp_locations": temp_locations, "frame_blueprint": frame_blueprint,
         "scope_timeline": scope_timeline, "lifetime_timeline": lifetime_timeline, "verify_shadowed": verify_shadowed, "resolve_accesses": resolve_accesses, "seeded_fault": seeded_fault,
         "repair_fault": repair_fault, "final_review": final_review}
render, is_complete = mk.component(NAMESPACE, MODES)
