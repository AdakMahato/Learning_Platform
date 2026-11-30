"""Mission 7.1 "The Same Name Means Something Different": binding and
symbol identity. Stage modes (config["mode"]):

    suspicious_program  7.1.1     see_the_ast          7.1.4
    find_every_name     7.1.2     declaration_or_use   7.1.5
    who_owns_this_x     7.1.3     make_first_symbol    7.1.6
    bind_a_use          7.1.7     enter_new_scope      7.1.8
    shadowing_experiment 7.1.9    nearest_visible      7.1.10
    three_level_challenge 7.1.11  binding_checkpoint   7.1.12

Every answer key is computed by the real V1 semantic analyzer.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_mission_kit as mk
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

NAMESPACE = "cc_arc7_m1"


def suspicious_program(ctx: mk.Ctx) -> None:
    ctx.header("🕵️", "The Suspicious Program",
               "The parser accepted this program without complaint. Read it slowly - then say what you expect before anything runs.")
    sp = ctx.sp("shadow_basic")
    ui.show_source(sp)
    xs = [s for s in sp.symbols if s.name == "x"]
    uses = list(Q.use_occurrences(sp))
    same = len({Q.binding_of_occurrence(sp, o.occurrence_id).symbol_id for o in uses}) == 1
    items = [
        ui.PItem("How many separate things named `x` does this program create?", mk.numeric_options(1, 3), str(len(xs))),
        ui.PItem("Do the two `print(x);` lines refer to the same thing?", ("Yes - same spelling, same thing", "No - they refer to different things"),
                 "Yes - same spelling, same thing" if same else "No - they refer to different things"),
    ]
    solved = ui.prediction_task(ctx.inst, "predict", items, reveal=lambda: V.cross_reference_graph(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted, ran the analyzer, and reconciled your expectation with the evidence.")


def find_every_name(ctx: mk.Ctx) -> None:
    ctx.header("🔤", "Find Every Name", "Names appear in more than one role. First, collect every occurrence of the spelling `x`.")
    sp = ctx.sp("shadow_basic")
    ui.show_source(sp)
    xs = [o for o in sp.occurrences if o.name == "x"]
    items = [
        ui.Item("Select EVERY occurrence of the spelling `x`:", tuple(mk.occ_text(sp, o) for o in sp.occurrences),
                tuple(mk.occ_text(sp, o) for o in xs), "Scan the whole source, including declarations - a name occurrence is any place the spelling appears as a name.", multi=True),
        ui.Item("Does the same spelling guarantee the same thing?",
                ("Yes - a name always means one thing", "No - the spelling alone does not decide what a name refers to"),
                "No - the spelling alone does not decide what a name refers to",
                "Spelling is only the label. What it REFERS to is decided by scopes and declarations."),
    ]
    solved = ui.choice_task(ctx.inst, "find", items)
    ctx.complete_if(solved, "Collected every occurrence and separated spelling from identity.")


def who_owns_this_x(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Who Owns This x?", "Before the analyzer runs, decide which declaration each use reaches.")
    sp = ctx.sp("shadow_basic")
    ui.show_source(sp)
    solved = ui.prediction_task(ctx.inst, "owners", mk.bind_pitems(sp), reveal=lambda: V.binding_lens(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted each owner, compared with the real bindings, and reconciled.")


def see_the_ast(ctx: mk.Ctx) -> None:
    ctx.header("🌳", "See the AST", "This is the tree the parser handed over. Which nodes introduce a name, and which refer to one?")
    sp = ctx.sp("shadow_basic")
    ui.show_source(sp)
    st.code("\n".join(f"{n.node_id}: {Q.node_label(n)}" for n in ast1.walk(sp.ast)), language=None)
    decl_nodes = [n for n in ast1.walk(sp.ast) if isinstance(n, ast1.VarDeclaration)]
    use_nodes = [n for n in ast1.walk(sp.ast) if n.kind == "Identifier"]
    opts = tuple(f"{n.node_id}: {Q.node_label(n)}" for n in ast1.walk(sp.ast) if isinstance(n, (ast1.VarDeclaration, ast1.Print)) or n.kind == "Identifier")
    items = [
        ui.Item("Select every node that DECLARES a name:", opts, tuple(f"{n.node_id}: {Q.node_label(n)}" for n in decl_nodes),
                "A declaration node is the statement that starts with a type and creates the name.", multi=True),
        ui.Item("Select every node that USES a name:", opts, tuple(f"{n.node_id}: {Q.node_label(n)}" for n in use_nodes),
                "A use is an Identifier node inside an expression - it refers to a name declared elsewhere.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "ast", items)
    ctx.complete_if(solved, "Separated declaration nodes from use nodes in the real AST.")


def declaration_or_use(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Declaration or Use?", "Classify every name occurrence in this program.")
    sp = ctx.sp("binding_checkpoint")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "roles", mk.role_items(sp))
    ctx.complete_if(solved, "Classified every occurrence correctly.")


def make_first_symbol(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Make the First Symbol", "A declaration creates a symbol. Fill in the first one, field by field.")
    sp = ctx.sp("shadow_basic")
    ui.show_source(sp)
    s = sp.symbols[0]
    names = tuple(sorted({o.name for o in sp.occurrences} | {"print", "y"}))
    items = [
        ui.Item("Symbol name:", names, s.name, "The symbol's name is the spelling in its declaration."),
        ui.Item("Declared type:", ("int", "bool"), s.declared_type, "Read the type keyword in the declaration."),
        ui.Item("Owning scope:", mk.scope_options(sp), mk.scope_label(sp, Q.scope(sp, s.scope_id)),
                "A symbol belongs to the scope that contains its declaration statement."),
    ]
    solved = ui.choice_task(ctx.inst, "symbol", items, check_label="Check the symbol")
    ctx.complete_if(solved, "Built the first symbol with the correct name, type and scope.")


def bind_a_use(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Bind a Use", "Link the use inside the block to what it refers to. The engine checks your link against the real scope rules.")
    sp = ctx.sp("nested_read")
    ui.show_source(sp)
    b = sp.bindings[0]
    sym = Q.symbol(sp, b.symbol_id)
    decl_nodes = [n for n in ast1.walk(sp.ast) if isinstance(n, ast1.VarDeclaration)]
    items = [
        ui.Item("This use binds to which symbol?", tuple(f"{s.symbol_id}: {s.name} : {s.declared_type}" for s in sp.symbols) + ("(unresolved)",),
                f"{sym.symbol_id}: {sym.name} : {sym.declared_type}", "A use binds to the nearest visible declaration of that name."),
        ui.Item("Which AST node is the declaration it links to?", tuple(f"{n.node_id}: {Q.node_label(n)}" for n in decl_nodes) + ("(none)",),
                f"{sym.declaration_node_id}: {Q.node_label(sp.node_index[sym.declaration_node_id])}", "The binding records the declaration node of the symbol it resolved to."),
        ui.Item("Which scope does the USE sit in?", mk.scope_options(sp), mk.scope_label(sp, Q.scope(sp, sp.node_scope[b.use_node_id])),
                "The use's scope is the block that contains it - not the scope of the declaration."),
        ui.Item("Is the declaration in the same scope as the use?", ("Yes", "No - it is in an enclosing scope"),
                "Yes" if sym.scope_id == sp.node_scope[b.use_node_id] else "No - it is in an enclosing scope",
                "Compare the two scopes: nested scopes can read declarations from their ancestors."),
    ]
    solved = ui.choice_task(ctx.inst, "bind", items, check_label="Check the binding")
    if solved:
        V.binding_lens(ctx.inst, sp, "reveal")
    ctx.complete_if(solved, "Linked a use to its symbol and declaration; the analyzer agrees.")


def enter_new_scope(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Enter a New Scope", "Every `{ ... }` block opens a scope. Predict what the analyzer's lookup chain looks like once it is inside the block.")
    sp = ctx.sp("shadow_basic")
    ui.show_source(sp)
    inner = sp.scopes[1]
    chain = sm.scope_chain(sp.scopes, inner.scope_id)
    chain_text = " → ".join(chain)
    options = ("SC0", "SC1 → SC0", "SC1")
    items = [
        ui.PItem("Inside the block, the lookup chain from the current scope outward is:", options, chain_text),
        ui.PItem("How many scopes exist while the analyzer is inside the block?", mk.numeric_options(1, 4), str(len(chain))),
    ]
    solved = ui.prediction_task(ctx.inst, "enter", items, reveal=lambda: V.scope_tree(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted the scope chain and checked it against the real scope tree.")


def shadowing_experiment(ctx: mk.Ctx) -> None:
    ctx.header("🧪", "Shadowing Experiment", "Compare the block WITHOUT an inner declaration and the block WITH one. Predict which declaration controls the inner `print(x)` in each.")
    without, with_ = ctx.sp("shadow_no_inner"), ctx.sp("shadow_basic")
    c1, c2 = st.columns(2)
    with c1:
        ui.show_source(without, title="WITHOUT an inner declaration")
    with c2:
        ui.show_source(with_, title="WITH an inner declaration")

    def controlling(sp):
        b = next(b for b in sp.bindings if Q.occurrence(sp, b.occurrence_id).span[0] < sp.source.index("}"))
        return mk.symbol_labels(sp)[b.symbol_id]

    opts_a = mk.bind_options(without)[:1] + (mk.UNRESOLVED_UNDECLARED,)
    opts_b = mk.bind_options(with_)[:2] + (mk.UNRESOLVED_UNDECLARED,)
    items = [
        ui.PItem("WITHOUT the inner declaration - the inner `print(x)` reaches:", opts_a, controlling(without)),
        ui.PItem("WITH the inner declaration - the inner `print(x)` reaches:", opts_b, controlling(with_)),
    ]
    solved = ui.prediction_task(ctx.inst, "experiment", items, reveal=lambda: V.shadowing_chamber(ctx.inst, with_, "reveal"))
    if solved:
        pair = Q.shadow_pairs(with_)[0]
        mk.file_incident(
            "cc7_shadowing", "Same Name, Different Meaning", "SHADOWING", "shadow_basic", with_,
            "Two uses of the spelling x must refer to the same variable.",
            f"{mk.symbol_labels(with_)[pair[0].symbol_id]} hides {mk.symbol_labels(with_)[pair[1].symbol_id]} inside the block; the outer symbol is unchanged.",
            f"{len(with_.symbols)} distinct symbols share the spelling x; each use binds by scope and source order.",
            "A name's spelling is only a label - scopes and declarations decide which symbol it reaches.")
    ctx.complete_if(solved, "Saw that adding a nested declaration changes the binding without changing the outer symbol.")


def nearest_visible(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Nearest Visible Declaration", "Now formalize it: lexical lookup searches scopes from the current one outward and stops at the first visible match.")
    sp = ctx.sp("sibling_blocks")
    ui.show_source(sp)
    x_use = next(b for b in sp.bindings if b.name == "x")
    route = mk.route_text(x_use.lookup.searched_scopes)
    opts = ("SC2 only", "SC2 then SC0", "SC2 then SC1 then SC0", "SC0 only")
    items = [ui.PItem("Looking up `x` in `print(x + y);` (second block), the analyzer searches:", opts, route),
             ui.PItem("The search stops at:", ("SC2", "SC1", "SC0"), x_use.lookup.steps[-1].scope_id)]
    solved = ui.prediction_task(ctx.inst, "route", items, reveal=lambda: V.scope_stack(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Traced the lookup route and confirmed it in the scope stack.")


def three_level_challenge(ctx: mk.Ctx) -> None:
    ctx.header("🏗️", "Three-Level Challenge", "One name, three nested declarations, five uses. Build the whole binding map.")
    sp = ctx.sp("three_level")
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "map", mk.bind_items(sp), check_label="Check the binding map")
    ctx.complete_if(solved, "Built a fully correct binding map across three nesting levels.")


def binding_checkpoint(ctx: mk.Ctx) -> None:
    ctx.header("🏁", "Binding Checkpoint", "One program, three kinds of evidence: what each occurrence is, what each symbol is, and where each use goes.")
    sp = ctx.sp("binding_checkpoint")
    ui.show_source(sp)
    items = mk.role_items(sp) + mk.symbol_field_items(sp, [s for s in sp.symbols if s.name == "n"], with_type=True, with_scope=True) + mk.bind_items(sp)
    solved = ui.choice_task(ctx.inst, "checkpoint", items, check_label="Submit the checkpoint")
    ctx.complete_if(solved, "Classification, symbol identities and binding map all match the analyzer.")


render, is_complete = mk.component(NAMESPACE, {
    "suspicious_program": suspicious_program, "find_every_name": find_every_name, "who_owns_this_x": who_owns_this_x,
    "see_the_ast": see_the_ast, "declaration_or_use": declaration_or_use, "make_first_symbol": make_first_symbol,
    "bind_a_use": bind_a_use, "enter_new_scope": enter_new_scope, "shadowing_experiment": shadowing_experiment,
    "nearest_visible": nearest_visible, "three_level_challenge": three_level_challenge, "binding_checkpoint": binding_checkpoint,
})
