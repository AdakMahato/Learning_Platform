"""Mission 7.6 "Resolve Every Reference": whole-program name resolution.
Stage modes:

    open_graph 7.6.1        reconstruct_edges 7.6.2     resolve_simple 7.6.3
    resolve_nested 7.6.4    resolve_shadowed 7.6.5      source_order 7.6.6
    unresolved_names 7.6.7  duplicate_names 7.6.8       follow_symbol 7.6.9
    trace_to_declaration 7.6.10  whole_program 7.6.11   verified_binding_map 7.6.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_mission_kit as mk
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

NAMESPACE = "cc_arc7_m6"


def open_graph(ctx: mk.Ctx) -> None:
    ctx.header("🕸️", "Open the Cross-Reference Graph", "Every declaration is linked to the uses that actually reach it. Predict the edge counts before you open it.")
    sp = ctx.sp("shadow_basic")
    ui.show_source(sp)
    groups, unresolved = Q.cross_reference(sp)
    outer, inner = groups[0], groups[1]
    items = [
        ui.PItem("How many uses reach the OUTER `x`?", mk.numeric_options(0, 4), str(len(outer[1]))),
        ui.PItem("How many uses reach the INNER `x`?", mk.numeric_options(0, 4), str(len(inner[1]))),
        ui.PItem("How many uses are unresolved?", mk.numeric_options(0, 4), str(len(unresolved))),
    ]
    solved = ui.prediction_task(ctx.inst, "graph", items, reveal=lambda: V.cross_reference_graph(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted the graph's edge counts and read the real cross-reference graph.")


def reconstruct_edges(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Reconstruct Declaration/Use Edges", "Draw each edge yourself: for every use, choose the declaration it reaches.")
    sp = ctx.sp("visibility_demo")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "edges", mk.bind_items(sp), check_label="Check the edges")
    ctx.complete_if(solved, "Reconstructed every declaration→use edge.")


def resolve_simple(ctx: mk.Ctx) -> None:
    ctx.header("1️⃣", "Resolve Simple References", "No blocks yet - just declarations and uses in order.")
    sp = ctx.sp("ledger_multi")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "simple", mk.bind_items(sp), check_label="Check the bindings")
    ctx.complete_if(solved, "Resolved the simple references.")


def resolve_nested(ctx: mk.Ctx) -> None:
    ctx.header("🪆", "Resolve Nested References", "Uses inside blocks reach outward. Resolve them all.")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "nested", mk.bind_items(sp), check_label="Check the bindings")
    ctx.complete_if(solved, "Resolved references across nested scopes.")


def resolve_shadowed(ctx: mk.Ctx) -> None:
    ctx.header("🌗", "Resolve Shadowed References", "Same spelling, three declarations. Resolve each use.")
    sp = ctx.sp("three_level")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "shadowed", mk.bind_items(sp), check_label="Check the bindings")
    ctx.complete_if(solved, "Resolved references through nested shadowing.")


def source_order(ctx: mk.Ctx) -> None:
    ctx.header("⏳", "Source-Order Challenge", "A declaration only counts once its statement has finished. Predict every binding.")
    sp = ctx.sp("order_challenge")
    ui.show_source(sp)
    solved = ui.prediction_task(ctx.inst, "order", mk.bind_pitems(sp), reveal=lambda: V.scope_stack(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted bindings that depend on declaration order and reconciled them.")


def unresolved_names(ctx: mk.Ctx) -> None:
    ctx.header("❓", "Unresolved Names", "Two names fail for DIFFERENT reasons. Say which is which.")
    sp = ctx.sp("unresolved_names")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "unres", mk.bind_items(sp), check_label="Check the bindings")
    if solved:
        reasons = sorted({b.failure_reason for b in sp.bindings if b.symbol_id is None})
        mk.file_incident(
            "cc7_unresolved_name", "The Name That Was Never There", "UNRESOLVED_NAME", "unresolved_names", sp,
            "Every unresolved name means the same thing: it was never declared.",
            f"{len(reasons)} different failure reasons occurred in one program: {', '.join(reasons)}.",
            "One name had no declaration anywhere; another was declared only AFTER its use, so it was not yet visible.",
            "Lookup evidence distinguishes 'never declared' from 'declared but not yet visible'; both stay unresolved, never guessed.")
    ctx.complete_if(solved, "Distinguished 'never declared' from 'declared but not yet visible'.")


def duplicate_names(ctx: mk.Ctx) -> None:
    ctx.header("👥", "Duplicate Names", "Duplicates never steal uses from the first declaration.")
    sp = ctx.sp("dup_names")
    ui.show_source(sp)
    rejected = [s for s in sp.symbols if s.status == sm.SYMBOL_DUPLICATE_REJECTED]
    items = mk.bind_items(sp) + [ui.Item("How many rejected duplicate symbols exist?", mk.numeric_options(0, 4), str(len(rejected)), "Count declarations that repeat a name in the SAME scope.")]
    solved = ui.choice_task(ctx.inst, "dups", items, check_label="Check")
    ctx.complete_if(solved, "Resolved uses around duplicates and counted the rejected symbols.")


def follow_symbol(ctx: mk.Ctx) -> None:
    ctx.header("🧵", "Follow a Symbol ID", "Pick one symbol and follow it to every use.")
    sp = ctx.sp("three_level")
    ui.show_source(sp)
    target = sp.symbols[1]
    refs = Q.uses_of(sp, target.symbol_id)
    lines = tuple(f"line {i}" for i in range(1, len(sp.source.split("\n")) + 1))
    st.markdown(f"**Symbol under investigation:** `{target.symbol_id}` - {mk.symbol_labels(sp)[target.symbol_id]}")
    items = [
        ui.Item(f"How many uses are bound to {target.symbol_id}?", mk.numeric_options(0, 6), str(len(refs)), "Count bindings whose symbol is exactly this one."),
        ui.Item(f"Select every line where {target.symbol_id} is used:", lines, tuple(f"line {mk.line_of(sp, Q.occurrence(sp, b.occurrence_id).span[0])}" for b in refs),
                "Only uses inside this symbol's visibility window bind to it.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "follow", items)
    if solved:
        V.meaning_map(ctx.inst, sp, "reveal")
    ctx.complete_if(solved, "Followed one symbol id to all of its real references.")


def trace_to_declaration(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Trace a Use to Its Declaration", "Reconstruct the whole chain for one use: scope, route, symbol, declaration, type.")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    b = next(b for b in sp.bindings if b.name == "g" and b.lookup.from_scope_id == "SC2")
    f = Q.focus(sp, Q.SEL_OCCURRENCE, b.occurrence_id)
    sym = Q.symbol(sp, b.symbol_id)
    st.markdown("Tracing the use of `g` inside the innermost block (in `print(g + a + b);`).")
    items = [
        ui.Item("Scope the use sits in:", mk.scope_options(sp), mk.scope_label(sp, Q.scope(sp, f.scope_id)), "The scope of a use is the block that contains it."),
        ui.Item("Scopes searched, in order:", ("SC2 only", "SC2 then SC1", "SC2 then SC1 then SC0"), mk.route_text(b.lookup.searched_scopes), "Search outward until a visible declaration is found."),
        ui.Item("Symbol reached:", tuple(mk.symbol_labels(sp).values()), mk.symbol_labels(sp)[b.symbol_id], "The declaration found at the end of the route."),
        ui.Item("Scope owning that symbol:", mk.scope_options(sp), mk.scope_label(sp, Q.scope(sp, sym.scope_id)), "The route ended in the symbol's owning scope."),
        ui.Item("Type of the use:", ("int", "bool"), f.type_text, "A use has its symbol's declared type."),
    ]
    solved = ui.choice_task(ctx.inst, "trace", items, check_label="Check the trace")
    ctx.complete_if(solved, "Traced a use from source to declaration and type.")


def whole_program(ctx: mk.Ctx) -> None:
    ctx.header("🌍", "Unfamiliar Whole-Program Resolution", "A program you have not seen. Resolve every reference.")
    sp = ctx.sp("transfer_a")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "whole", mk.bind_items(sp), check_label="Check the resolution")
    ctx.complete_if(solved, "Resolved every reference in an unfamiliar program.")


def verified_binding_map(ctx: mk.Ctx) -> None:
    from components.compiler_construction import cc_forge_state as forge
    ctx.header("✅", "Verified Binding Map", "The final map: every use in the code-review program, including the one that cannot resolve.")
    sp = ctx.sp("capstone_review")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "final", mk.bind_items(sp), check_label="Verify the binding map")
    if solved:
        forge.add_semantic_verified_example("binding_map_capstone", sp.source, sp.semantic_status, len(sp.diagnostics))
    ctx.complete_if(solved, "Produced a fully verified binding map; saved as a verified example.")


render, is_complete = mk.component(NAMESPACE, {
    "open_graph": open_graph, "reconstruct_edges": reconstruct_edges, "resolve_simple": resolve_simple, "resolve_nested": resolve_nested,
    "resolve_shadowed": resolve_shadowed, "source_order": source_order, "unresolved_names": unresolved_names, "duplicate_names": duplicate_names,
    "follow_symbol": follow_symbol, "trace_to_declaration": trace_to_declaration, "whole_program": whole_program,
    "verified_binding_map": verified_binding_map,
})
