"""Mission 10.7 "Stack, Heap, and Runtime Regions": storage regions as lifetime disciplines. ForgeLang V1 uses only stack-like program-frame storage;
heap and static storage are GENERAL RUNTIME CONCEPTS (transfer examples), never V1 features.

Stage modes (config["mode"]):

    why_regions 10.7.1       stack_like 10.7.2        heap_concept 10.7.3       static_concept 10.7.4
    compare_lifetimes 10.7.5 v1_belongs 10.7.6        transfer_only 10.7.7      diagnose_region 10.7.8
    speed_myth 10.7.9        build_region_map 10.7.10 repair_region 10.7.11     generalize 10.7.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_mission_kit as mk
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction import cc_arc10_visuals as V

NAMESPACE = "cc_arc10_m7"
REGIONS = ("STACK", "HEAP", "STATIC")
SC = {s.sid: s for s in F.SCENARIOS}
WRONG = {"handed_buffer": "STACK", "fixed_table": "HEAP"}        # the two misplaced scenarios of the diagnosis / repair stages


def _note() -> None:
    st.warning(F.TRANSFER_NOTE)


def why_regions(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Why a Runtime Uses Several Regions", "Not every piece of data lives for the same time or is created at the same moment.")
    items = [ui.Item("A runtime separates storage into regions mainly because...", ("it is prettier", "different data has different lifetime disciplines", "programs have exactly three variables"), "different data has different lifetime disciplines", "Regions are about WHEN storage is created and released."),
             ui.Item("Which region does ForgeLang V1 use?", REGIONS, "STACK", "V1's storage is the program frame: stack-like."),
             ui.Item("Is that a statement about speed?", ("Yes - the stack is simply faster", "No - it is a statement about lifetime discipline"), "No - it is a statement about lifetime discipline", "Do not turn a lifetime discipline into a speed slogan.")]
    solved = ui.choice_task(ctx.inst, "why", items)
    ctx.complete_if(solved, "Saw why runtimes use several regions.")
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander("🔭 Explore: the Memory Region Explorer"):
            V.memory_region_explorer(ctx.inst)


def stack_like(ctx: mk.Ctx) -> None:
    ctx.header("🥞", "Stack-Like Storage", "Stack-like storage is tied to structured execution contexts: created when a context starts and released, last in first out, when it ends.")
    opts = ("Yes - created and released with a nested context", "No - not tied to nested structure")
    items = [ui.Item(f"{SC[k].text}: is its lifetime tied to a nested execution context or scope?", opts, opts[0] if SC[k].region == "STACK" else opts[1], "Ask whether it appears and disappears with the context that owns it.") for k in ("block_local", "return_info", "grown_list", "program_counter_total")]
    solved = ui.choice_task(ctx.inst, "stack", items)
    ctx.complete_if(solved, "Recognized stack-like lifetimes.")


def heap_concept(ctx: mk.Ctx) -> None:
    ctx.header("🌱", "The Heap Concept", F.TRANSFER_NOTE)
    _note()
    keys = ("block_local", "call_local", "grown_list", "handed_buffer", "fixed_table")
    items = [ui.Item("Which scenarios need storage whose lifetime is NOT tied to nested call or block structure and is decided while running? (select all)", tuple(SC[k].text for k in keys),
                     tuple(SC[k].text for k in keys if SC[k].region == "HEAP"), "Heap storage is for data that must outlive, or be released independently of, the structure that created it.", multi=True)]
    solved = ui.choice_task(ctx.inst, "heap", items)
    ctx.complete_if(solved, "Recognized heap-style lifetimes (a transfer concept, not a V1 feature).")


def static_concept(ctx: mk.Ctx) -> None:
    ctx.header("🪨", "Static Storage Concept", F.TRANSFER_NOTE)
    _note()
    keys = ("temp_value", "fixed_table", "program_counter_total", "grown_list", "return_info")
    items = [ui.Item("Which scenarios need storage that lasts for the whole run of the program? (select all)", tuple(SC[k].text for k in keys), tuple(SC[k].text for k in keys if SC[k].region == "STATIC"),
                     "Static storage lasts from program start to program end.", multi=True)]
    solved = ui.choice_task(ctx.inst, "static", items)
    ctx.complete_if(solved, "Recognized static lifetimes (a transfer concept, not a V1 feature).")


def compare_lifetimes(ctx: mk.Ctx) -> None:
    ctx.header("📏", "Compare the Lifetime Disciplines", "Match each region to its lifetime discipline.")
    discs = tuple(F.REGION_FACTS[r]["lifetime"] for r in REGIONS)
    items = [ui.Item(f"{r}: storage is...", discs, F.REGION_FACTS[r]["lifetime"], "Match the discipline: nested and last-in-first-out, chosen by the program, or whole-run.") for r in REGIONS]
    solved = ui.choice_task(ctx.inst, "cmp", items)
    ctx.complete_if(solved, "Matched regions to lifetime disciplines.")


def v1_belongs(ctx: mk.Ctx) -> None:
    ctx.header("✅", "What Belongs to ForgeLang V1?", "Select every scenario that is part of ForgeLang V1's runtime model.")
    items = [ui.Item("Which scenarios belong to ForgeLang V1? (select all)", tuple(s.text for s in F.SCENARIOS), tuple(s.text for s in F.SCENARIOS if s.v1),
                     "V1 has blocks and temporaries in one program frame - nothing with calls, dynamic allocation or static data.", multi=True)]
    solved = ui.choice_task(ctx.inst, "v1", items)
    ctx.complete_if(solved, "Separated V1's runtime model from the rest.")


def transfer_only(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "What Is Only a Transfer Example?", "Select every scenario that is a general runtime transfer example and NOT a ForgeLang V1 feature.")
    items = [ui.Item("Which scenarios are transfer examples only? (select all)", tuple(s.text for s in F.SCENARIOS), tuple(s.text for s in F.SCENARIOS if not s.v1),
                     "If V1 has no functions, no heap allocation and no static data, scenarios needing them are transfer examples.", multi=True)]
    solved = ui.choice_task(ctx.inst, "transfer", items)
    ctx.complete_if(solved, "Marked the transfer examples.")


def diagnose_region(ctx: mk.Ctx) -> None:
    ctx.header("🩺", "Diagnose a Lifetime/Region Mismatch", "A region table was filled in with two mistakes. Find them.")
    placed = {s.sid: WRONG.get(s.sid, s.region) for s in F.SCENARIOS}
    st.dataframe([{"Scenario": s.text, "Placed in": placed[s.sid], "Lifetime discipline": s.discipline} for s in F.SCENARIOS], hide_index=True, width="stretch")
    bad = tuple(s.text for s in F.SCENARIOS if placed[s.sid] != s.region)
    items = [ui.Item("Which scenarios are placed in the wrong region? (select all)", tuple(s.text for s in F.SCENARIOS), bad, "Compare each placement with the lifetime discipline in the last column.", multi=True),
             ui.Item("What decides a scenario's region?", ("its lifetime discipline", "how many bytes it uses", "the order it is written in the source"), "its lifetime discipline", "Regions follow lifetime disciplines.")]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Diagnosed a region mismatch.")


def speed_myth(ctx: mk.Ctx) -> None:
    ctx.header("💭", "Correct the 'Stack = Fast, Heap = Slow' Misconception", "A slogan is not a definition. Choose what is accurate.")
    items = [ui.Item("Which statement is accurate?", ("A stack is by definition fast and a heap by definition slow", "Stack-like and heap storage differ in lifetime discipline; speed depends on the implementation, not on the region's name",
                                                       "The heap is used when variables are big"),
                     "Stack-like and heap storage differ in lifetime discipline; speed depends on the implementation, not on the region's name", "Describe a region by when its storage is created and released."),
             ui.Item("Heap storage is conceptually used when...", ("a lifetime is not governed by nested call or block structure", "a variable is an integer", "the program is long"), "a lifetime is not governed by nested call or block structure", "That is the heap's defining role."),
             ui.Item("Stack-like storage is associated with...", ("structured execution contexts and their nested lifetimes", "dynamic sizes only", "constants only"), "structured execution contexts and their nested lifetimes", "Its lifetime follows the context that owns it.")]
    solved = ui.choice_task(ctx.inst, "myth", items)
    ctx.complete_if(solved, "Replaced a speed slogan with a lifetime definition.")


def build_region_map(ctx: mk.Ctx) -> None:
    ctx.header("🗂️", "Build the Region Map", "Assign every scenario to the region whose lifetime discipline governs it.")
    solved = ui.classify_task(ctx.inst, "map", [(s.sid, s.text + ("" if s.v1 else "  [transfer example]")) for s in F.SCENARIOS], REGIONS, {s.sid: s.region for s in F.SCENARIOS},
                              principle="Match each scenario to the lifetime discipline that governs it.")
    ctx.complete_if(solved, "Built a region map.")


def repair_region(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Repair the Region Classification", "Diagnose the two misplaced scenarios, then repair the classification.")
    bad = tuple(s.text for s in F.SCENARIOS if WRONG.get(s.sid, s.region) != s.region)
    diag = ui.choice_task(ctx.inst, "fix_diag", [ui.Item("Which scenarios are misclassified? (select all)", tuple(s.text for s in F.SCENARIOS), bad, "Compare each placement with its lifetime discipline.", multi=True)], check_label="Check my diagnosis")
    if not diag:
        st.caption("The classification controls unlock once the diagnosis is correct.")
        return
    solved = ui.classify_task(ctx.inst, "fix", [(s.sid, s.text) for s in F.SCENARIOS], REGIONS, {s.sid: s.region for s in F.SCENARIOS}, initial={s.sid: WRONG.get(s.sid, s.region) for s in F.SCENARIOS},
                              check_label="Re-check the classification")
    ctx.complete_if(solved, "Repaired a region classification.")
    if solved:
        from components.compiler_construction import cc_forge_state as forge
        if st.button(mk.INCIDENT_LABEL, key=ctx.key("incident")):
            forge.record_incident_keyed("cc10_region", "A Buffer Treated as Stack Storage", initial_assumption="Any dynamic data can live in stack-like storage because stack-like storage is simple.",
                                        observed_evidence=f"Stage {ctx.mission}; the classification put {', '.join(bad)} in regions that contradict their lifetime discipline.",
                                        diagnosis="A region is chosen by the lifetime discipline of what it stores: nested and context-bound (stack-like), chosen by the program (heap), or whole-run (static).",
                                        learning_takeaway="Classify by lifetime discipline, not by size, speed or habit.",
                                        details={"category": "REGION_CLASSIFICATION_ERROR", "stage": ctx.mission, "misclassified": list(bad), "before": {"placed": {k: WRONG[k] for k in WRONG}}, "after": {"placed": {k: SC[k].region for k in WRONG}}, "verified": True})
            ui.state(ctx.inst)["incident_filed"] = True
        if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key("cc10_region") is not None:
            st.caption("✓ Incident filed (REGION_CLASSIFICATION_ERROR) - it is in the canonical Incident Log.")


def generalize(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Generalize Regions and Lifetimes", "Tie regions to lifetime disciplines, and V1 to the transfer examples.")
    items = [ui.Item("A storage region is best described by...", ("how fast it is", "the lifetime discipline of the data it holds", "the size of its cells"), "the lifetime discipline of the data it holds", "Lifetime is the organizing idea."),
             ui.Item("ForgeLang V1 runtime storage is:", ("stack-like program-frame storage plus abstract temporaries", "heap storage", "static storage"), "stack-like program-frame storage plus abstract temporaries", "That is the whole V1 model."),
             ui.Item("Heap and static storage here are:", ("ForgeLang V1 features", "general runtime concepts shown as transfer examples"), "general runtime concepts shown as transfer examples", "V1 has no heap allocation and no static data."),
             ui.Item("Does Arc 10 teach garbage collection or allocators?", ("Yes", "No - they are outside this arc"), "No - they are outside this arc", "Arc 10 teaches the storage model, not memory-management machinery.")]
    solved = ui.choice_task(ctx.inst, "gen", items)
    ctx.complete_if(solved, "Generalized regions and lifetimes.")
    mk.save_to_forge(ctx, regions=["STACK"], principles=(("REGIONS_ARE_LIFETIME_DISCIPLINES", "Stack, heap and static storage are lifetime disciplines. ForgeLang V1 uses stack-like program-frame storage plus abstract temporaries; heap and static are transfer concepts."),))


MODES = {"why_regions": why_regions, "stack_like": stack_like, "heap_concept": heap_concept, "static_concept": static_concept, "compare_lifetimes": compare_lifetimes, "v1_belongs": v1_belongs,
         "transfer_only": transfer_only, "diagnose_region": diagnose_region, "speed_myth": speed_myth, "build_region_map": build_region_map, "repair_region": repair_region, "generalize": generalize}
render, is_complete = mk.component(NAMESPACE, MODES)
