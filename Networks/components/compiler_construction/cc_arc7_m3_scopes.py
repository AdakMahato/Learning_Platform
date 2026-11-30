"""Mission 7.3 "Scope Has Walls": lexical-scope reasoning. Stage modes:

    nested_blocks 7.3.1        create_global_scope 7.3.2   enter_block_a 7.3.3
    enter_block_b 7.3.4        lookup_from_b 7.3.5         lookup_from_a 7.3.6
    shadow_outer 7.3.7         tree_and_stack 7.3.8        leave_inner_scope 7.3.9
    post_exit_visibility 7.3.10  scope_leak_challenge 7.3.11
    scope_reconstruction 7.3.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc7_mission_kit as mk
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

NAMESPACE = "cc_arc7_m3"

_PRINCIPLE_CHAIN = "A lookup starts in the CURRENT scope and walks outward through each parent, stopping at the first visible declaration."


def _names_owned(sp: sm.SemanticProgram, sc: sm.Scope) -> tuple[str, ...]:
    return tuple(s.name for s in sp.symbols if s.scope_id == sc.scope_id and s.status == sm.SYMBOL_CANONICAL)


def _scope_items(sp: sm.SemanticProgram, sc: sm.Scope, *, with_owned: bool = True) -> list[ui.Item]:
    parent_opts = ("(none - this is the root)",) + tuple(mk.scope_label(sp, s) for s in sp.scopes if s is not sc)
    parent_actual = "(none - this is the root)" if sc.parent_scope_id is None else mk.scope_label(sp, Q.scope(sp, sc.parent_scope_id))
    items = [
        ui.Item(f"Parent of {sc.scope_id}:", parent_opts, parent_actual, "A block's parent is the scope that directly contains it; the global scope has none."),
        ui.Item(f"Depth of {sc.scope_id}:", mk.numeric_options(0, 4), str(sc.depth), "Depth counts how many scopes enclose this one (global = 0)."),
    ]
    if with_owned:
        names = tuple(sorted({s.name for s in sp.symbols}))
        items.append(ui.Item(f"Names {sc.scope_id} OWNS:", names, _names_owned(sp, sc),
                             "A scope owns only the symbols DECLARED directly inside it - not those it can merely see.", multi=True))
    return items


def nested_blocks(ctx: mk.Ctx) -> None:
    ctx.header("🪆", "Nested Blocks", "Two blocks, one inside the other. Predict the scope structure before the analyzer builds it.")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    depth = max(s.depth for s in sp.scopes)
    items = [ui.PItem("How many scopes exist (including the global one)?", mk.numeric_options(1, 6), str(len(sp.scopes))),
             ui.PItem("How deep is the deepest scope?", mk.numeric_options(0, 5), str(depth))]
    solved = ui.prediction_task(ctx.inst, "predict", items, reveal=lambda: V.scope_tree(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted the scope tree's size and depth and checked it.")


def create_global_scope(ctx: mk.Ctx) -> None:
    ctx.header("🌐", "Create the Global Scope", "The analyzer starts with one scope that exists before any block. Describe it.")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "global", _scope_items(sp, sp.scopes[0]), check_label="Check the global scope")
    ctx.complete_if(solved, "Described the root scope correctly.")


def enter_block_a(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Enter Block A", "The analyzer meets the first `{`. Describe the scope it opens, and what is visible inside.")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    sc = sp.scopes[1]
    vis = sm.visible_symbols(sp.scopes, sp.symbols, sc.scope_id, sp.source.index("print(a)"))
    items = _scope_items(sp, sc) + [
        ui.Item("Names VISIBLE from inside Block A at `print(a);`:", tuple(sorted({s.name for s in sp.symbols})), tuple(s.name for s in vis),
                "Visible = owned by this scope OR by an enclosing scope, and already declared at that point.", multi=True)]
    solved = ui.choice_task(ctx.inst, "blockA", items, check_label="Check Block A")
    ctx.complete_if(solved, "Described Block A's structure and visibility.")


def enter_block_b(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Enter Block B", "Now the inner block. What changes?")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    sc = sp.scopes[2]
    vis = sm.visible_symbols(sp.scopes, sp.symbols, sc.scope_id, sp.source.index("print(g + a + b)"))
    items = _scope_items(sp, sc) + [
        ui.Item("Names VISIBLE from inside Block B at `print(g + a + b);`:", tuple(sorted({s.name for s in sp.symbols})), tuple(s.name for s in vis),
                "Nested scopes can read every enclosing scope's declarations.", multi=True)]
    solved = ui.choice_task(ctx.inst, "blockB", items, check_label="Check Block B")
    ctx.complete_if(solved, "Described Block B's structure and visibility.")


def lookup_from_b(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "Lookup From B", "From inside Block B, look up three names. Which scopes does the analyzer search, in order?")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    routes = ("SC2 only", "SC2 then SC1", "SC2 then SC1 then SC0")
    items = []
    for name in ("b", "a", "g"):
        bd = next(b for b in sp.bindings if b.name == name and b.lookup.from_scope_id == "SC2")
        items.append(ui.Item(f"Scopes searched for `{name}` from Block B:", routes, mk.route_text(bd.lookup.searched_scopes), _PRINCIPLE_CHAIN))
    solved = ui.choice_task(ctx.inst, "routes", items, check_label="Check the routes")
    if solved:
        V.scope_stack(ctx.inst, sp, "reveal")
    ctx.complete_if(solved, "Traced three lookups through the real scope chain.")


def lookup_from_a(ctx: mk.Ctx) -> None:
    ctx.header("↩️", "Lookup From A", "After Block B has closed, the analyzer is back in Block A. Try to look up names from there.")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    labels = mk.symbol_labels(sp)
    opts = tuple(labels[s.symbol_id] for s in sp.symbols) + (mk.NO_DECLARATION,)
    items = []
    at = sp.source.index("print(a);")
    for name in ("g", "a", "b"):
        ev = sm.lookup_name(sp.scopes, sp.symbols, name, "SC1", at)
        items.append(ui.Item(f"Look up `{name}` from Block A at `print(a);`:", opts, labels[ev.matched_symbol_id] if ev.matched_symbol_id else mk.NO_DECLARATION,
                             "Once an inner scope ends, its declarations are no longer in the lookup chain."))
    solved = ui.choice_task(ctx.inst, "afterB", items, check_label="Check the lookups")
    ctx.complete_if(solved, "Found that Block B's declaration is gone once B has closed.")


def shadow_outer(ctx: mk.Ctx) -> None:
    ctx.header("🌗", "Shadow the Outer Declaration", "A block can redeclare an outer name. Watch source order: the outer name stays in charge until the inner declaration completes.")
    sp = ctx.sp("scope_source_order")
    ui.show_source(sp)
    solved = ui.prediction_task(ctx.inst, "shadow", mk.bind_pitems(sp), reveal=lambda: V.shadowing_chamber(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted three bindings around a shadowing declaration and reconciled with the model.")


def tree_and_stack(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Compare the Scope Tree and the Scope Stack", "The TREE is the program's whole scope structure. The STACK is the chain from one point outward. They are not the same thing.")
    sp = ctx.sp("sibling_blocks")
    ui.show_source(sp)
    V.scope_tree(ctx.inst, sp, "tree")
    b = next(b for b in sp.bindings if b.name == "x")
    chain = sm.scope_chain(sp.scopes, b.lookup.from_scope_id)
    off_stack = [s.scope_id for s in sp.scopes if s.scope_id not in chain]
    items = [
        ui.Item("At `print(x + y);` (second block) how many scopes are on the lookup STACK?", mk.numeric_options(1, 4), str(len(chain)),
                "The stack is the chain from the current scope up to the global scope."),
        ui.Item("Which scope is in the TREE but NOT on that stack?", tuple(s.scope_id for s in sp.scopes), off_stack[0],
                "A sibling block is part of the tree but is not an ancestor of the current scope."),
        ui.Item("Can the analyzer see the FIRST block's `y` from the second block?", ("Yes - it is in the tree", "No - it is not on the stack"),
                "No - it is not on the stack", "Only scopes on the current stack are searched."),
    ]
    solved = ui.choice_task(ctx.inst, "compare", items)
    ctx.complete_if(solved, "Distinguished the static scope tree from the current lookup stack.")


def leave_inner_scope(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Leave the Inner Scope", "When the analyzer reaches a closing `}`, it exits that scope. Predict the consequences.")
    sp = ctx.sp("nested_ab")
    ui.show_source(sp)
    exits = [e for e in sp.trace if e.kind == "EXIT_SCOPE"]
    first_exit = exits[0]
    chain_after = sm.scope_chain(sp.scopes, sp.scopes[2].parent_scope_id)
    items = [
        ui.PItem("Which scope does the analyzer leave FIRST?", tuple(s.scope_id for s in sp.scopes), first_exit.scope_id),
        ui.PItem("After leaving it, the current scope is:", tuple(s.scope_id for s in sp.scopes), sp.scopes[2].parent_scope_id),
        ui.PItem("Are the leaving scope's symbols still in the lookup chain?", ("Yes", "No"), "No"),
        ui.PItem("How many scopes are on the stack now?", mk.numeric_options(1, 4), str(len(chain_after))),
    ]

    def reveal() -> None:
        st.markdown("**Real analyzer trace (scope events)**")
        for e in sp.trace:
            if e.phase == "SCOPES":
                st.caption(f"{e.index}. {e.kind}: {e.detail}")

    solved = ui.prediction_task(ctx.inst, "leave", items, reveal=reveal)
    ctx.complete_if(solved, "Predicted scope exit behavior and checked it against the real trace.")


def post_exit_visibility(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Test Post-Exit Visibility", "A name declared in a block does not survive the block. Predict all three uses.")
    sp = ctx.sp("post_exit")
    ui.show_source(sp)
    solved = ui.prediction_task(ctx.inst, "post", mk.bind_pitems(sp), reveal=lambda: V.diagnostic_radar(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted which uses survive the block's end and which do not.")


def scope_leak_challenge(ctx: mk.Ctx) -> None:
    ctx.header("💧", "Scope Leak Challenge", "This program uses a name after its block has ended. Repair it with a controlled edit and re-run the whole pipeline.")
    sp = ctx.sp("scope_leak")
    solved, _ = ui.repair_task(ctx.inst, "leak", sp, min_improving=1)
    ctx.complete_if(solved, "Repaired the scope leak; the real pipeline re-run confirms it.")


def scope_reconstruction(ctx: mk.Ctx) -> None:
    ctx.header("🏗️", "Scope Reconstruction", "An unseen program with an `if`/`else` and a nested block. Rebuild its entire scope map.")
    sp = ctx.sp("scope_recon")
    ui.show_source(sp)
    items = []
    for sc in sp.scopes[1:]:
        items.extend(_scope_items(sp, sc))
    items.append(ui.Item("Are the `if` block and the `else` block nested inside one another?", ("Yes", "No - they are siblings"), "No - they are siblings",
                         "The then-block and else-block are two separate blocks under the same parent."))
    solved = ui.choice_task(ctx.inst, "recon", items, check_label="Check the scope map")
    ctx.complete_if(solved, "Reconstructed the full scope map of an unfamiliar program.")


render, is_complete = mk.component(NAMESPACE, {
    "nested_blocks": nested_blocks, "create_global_scope": create_global_scope, "enter_block_a": enter_block_a,
    "enter_block_b": enter_block_b, "lookup_from_b": lookup_from_b, "lookup_from_a": lookup_from_a, "shadow_outer": shadow_outer,
    "tree_and_stack": tree_and_stack, "leave_inner_scope": leave_inner_scope, "post_exit_visibility": post_exit_visibility,
    "scope_leak_challenge": scope_leak_challenge, "scope_reconstruction": scope_reconstruction,
})
