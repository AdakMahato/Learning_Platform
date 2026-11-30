"""Mission 8.4 "Facts Flow Down": inherited attributes and contextual flow.

Stage modes (config["mode"]):

    child_needs_context 8.4.1   pass_env_in       8.4.2   enter_a_block      8.4.3
    build_inner_env     8.4.4   lookup_uses_env   8.4.5   source_order       8.4.6
    env_changes         8.4.7   block_exit        8.4.8   shadowing_flow     8.4.9
    expected_type       8.4.10  inherited_challenge 8.4.11 env_checkpoint    8.4.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction import cc_arc8_ui as ui

NAMESPACE = "cc_arc8_m4"


def _sym(flow, iid: str) -> str:
    v = flow.value(iid)
    return v.label() if hasattr(v, "label") else str(v)


def _decl_labels(flow) -> tuple[str, ...]:
    return tuple(sorted({s.label() for s in prof.declaration_symbols(flow)})) + ("UNRESOLVED",)


def _bind_text(flow, iid: str) -> str:
    v = flow.value(iid)
    return "UNRESOLVED" if isinstance(v, sf.UnknownReference) else v.label()


def child_needs_context(ctx: mk.Ctx) -> None:
    ctx.header("🪟", "The Child Needs Context", "A node deep in the tree cannot see the program. What must be handed to it?")
    flow = ctx.flow("decl_print")
    ident = mk.first_node(flow, "Identifier")
    lit = mk.first_node(flow, "IntegerLiteral")
    names = tuple(a.name for a in am.ATTRIBUTES if a.direction != "intrinsic")
    items = []
    for n in (ident, lit):
        have = tuple(sorted(flow.graph.instances[i].attr for i in Q.node_instances(flow, n.node_id) if flow.graph.instances[i].direction == "inherited"))
        items.append(ui.Item(f"Which attributes must be GIVEN to `{n.node_id}` ({n.kind}) by its context?", names, have,
                             "Inherited means supplied from outside the node. Ask what this node needs that it cannot work out from its own children.", multi=True))
    solved = ui.choice_task(ctx.inst, "need", items)
    ctx.complete_if(solved, "Identified the inherited attributes of two nodes.")


def pass_env_in(ctx: mk.Ctx) -> None:
    ctx.header("📨", "Pass `env_in`", "Draw how `env_in` is handed DOWN from the program root to every expression. Only `env_in` instances are on this board.")
    flow = ctx.flow("decl_print")
    universe = sorted(mk.instance_items_by_attr(flow, "env_in"))
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Drew the downward `env_in` chain.")


def enter_a_block(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Enter a Block", "Entering `{ ... }` opens a new scope frame. Predict how many frames are visible at each point.")
    flow = ctx.flow("shadowing")
    idents = [n for n in flow.tree.walk() if n.kind == "Identifier"]
    blk = mk.first_node(flow, "Block")
    targets = [mk.iid(blk.node_id, "env_in"), mk.iid(blk.node_id + ".body", "env_in"), mk.iid(idents[0].node_id, "env_in"), mk.iid(idents[1].node_id, "env_in")]
    items = [ui.PItem(f"Scope frames visible in `{t}`:", ("1", "2", "3", "4"), str(flow.value(t).depth + 1)) for t in targets]
    solved = ui.prediction_task(ctx.inst, "frames", items, reveal=lambda: [st.caption(f"`{t}`: {mk.env_text(flow, t)}") for t in targets])
    ctx.complete_if(solved, "Predicted how entering a block changes the environment.")


def build_inner_env(ctx: mk.Ctx) -> None:
    ctx.header("🏗️", "Build the Inner Environment", "The body of a Block receives its parent's environment extended by a new scope. Build that rule.")
    st.caption("Constraint: an inherited attribute may depend only on the parent's INHERITED attributes, left siblings and the node's own intrinsic facts - never on a synthesized attribute of the parent (a block's own synthesized attributes are not available to its body).")
    solved = ui.rule_builder_task(ctx.inst, "inner", "R_BLOCK_BODY_ENV")
    ctx.complete_if(solved, "Built the block-entry rule.")


def lookup_uses_env(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "Lookup Uses `env_in`", "Name resolution reads the inherited environment - not the program text. Predict what each use binds to.")
    flow = ctx.flow("shadowing")
    opts = _decl_labels(flow)
    uses = [n for n in flow.tree.walk() if n.kind == "Identifier"]
    items = [ui.PItem(f"`{mk.iid(n.node_id, 'symbol')}` binds to:", opts, _bind_text(flow, mk.iid(n.node_id, "symbol"))) for n in uses]
    solved = ui.prediction_task(ctx.inst, "look", items, reveal=lambda: st.code("\n".join("\n".join(Q.chain_lines(flow, mk.iid(n.node_id, "symbol"))) for n in uses), language=None))
    ctx.complete_if(solved, "Predicted lookups from the environment.")


def source_order(ctx: mk.Ctx) -> None:
    ctx.header("📜", "Source Order", "Declarations flow through a statement list from each statement to the next - so order matters.")
    flow = ctx.flow("source_order")
    ui.show_source(flow.source)
    swapped = prof.analyze_flow("int x = 3;\nprint(x);")
    use = mk.first_node(flow, "Identifier")
    sw = mk.first_node(swapped, "Identifier")
    r = lambda f, n: "Resolves to a declaration" if not isinstance(f.value(mk.iid(n.node_id, "symbol")), sf.UnknownReference) else "Does not resolve"
    items = [
        ui.PItem("In the program as written, the use of `x`:", ("Resolves to a declaration", "Does not resolve"), r(flow, use)),
        ui.PItem("If the two lines were swapped, the use of `x` would:", ("Resolves to a declaration", "Does not resolve"), r(swapped, sw)),
    ]
    solved = ui.prediction_task(ctx.inst, "order", items, reveal=lambda: st.code("\n".join(Q.chain_lines(flow, mk.iid(use.node_id, "symbol"))), language=None))
    ctx.complete_if(solved, "Saw that environments flow forward through a statement list.")


def env_changes(ctx: mk.Ctx) -> None:
    ctx.header("🔄", "Environment Changes", "After `int x = 3;` the NEXT statement receives an updated environment. Check what each point holds.")
    flow = ctx.flow("decl_print")
    d = mk.first_node(flow, "Declaration")
    p = mk.first_node(flow, "Print")
    pts = [mk.iid(d.node_id, "env_in"), mk.iid(d.node_id, "env_out"), mk.iid(p.node_id, "env_in")]
    opts = mk.env_options(flow, pts)
    items = [ui.Item(f"`{t}` is:", opts, mk.env_text(flow, t), "A declaration ADDS its symbol to the environment it passes on (`env_out`); what it received (`env_in`) is unchanged, and the next statement receives the previous statement's `env_out`.") for t in pts]
    solved = ui.choice_task(ctx.inst, "chg", items)
    ctx.complete_if(solved, "Traced how a declaration changes the environment passed on.")


def block_exit(ctx: mk.Ctx) -> None:
    ctx.header("🚪", "Block Exit", "Inner declarations must NOT escape their block. Prove it with the actual environments.")
    flow = ctx.flow("transfer_nested")
    blk = mk.first_node(flow, "Block")
    body = blk.node_id + ".body"
    pts = [mk.iid(body, "env_out"), mk.iid(blk.node_id, "env_out")]
    opts = mk.env_options(flow, pts)
    items = [
        ui.Item(f"At the END of the block's body (`{pts[0]}`), the environment is:", opts, mk.env_text(flow, pts[0]), "The body ends with everything declared inside it still visible."),
        ui.Item(f"What the block passes on to the next statement (`{pts[1]}`) is:", opts, mk.env_text(flow, pts[1]), "A block's `env_out` is its own incoming environment: its inner frame is discarded on exit."),
        ui.Item("Do the block's inner declarations escape?", ("Yes - they remain visible after the block", "No - they do not escape"), "No - they do not escape", "Compare what the body holds with what the block passes on."),
    ]
    solved = ui.choice_task(ctx.inst, "exit", items)
    ctx.complete_if(solved, "Proved inner declarations do not escape.")
    mk.explore(ctx, "the environment conveyor", V.environment_conveyor, flow)


def shadowing_flow(ctx: mk.Ctx) -> None:
    ctx.header("👥", "Shadowing Flow", "Two `x` declarations, two frames. Predict which one each `print(x)` uses.")
    flow = ctx.flow("shadowing")
    uses = [n for n in flow.tree.walk() if n.kind == "Identifier"]
    opts = _decl_labels(flow)
    items = [ui.PItem(f"`print(x)` number {k} binds to:", opts, _bind_text(flow, mk.iid(n.node_id, "symbol"))) for k, n in enumerate(uses, 1)]
    solved = ui.prediction_task(ctx.inst, "shadow", items, reveal=lambda: [st.caption(f"`{mk.iid(n.node_id, 'env_in')}`: {mk.env_text(flow, mk.iid(n.node_id, 'env_in'))}") for n in uses])
    ctx.complete_if(solved, "Predicted shadowed bindings from the flowing environment.")


def expected_type(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Expected-Type Context", "An assignment passes the target's type DOWN to the right-hand side as context. Context is not the actual type.")
    flow = ctx.flow("assign_ok")
    asg = mk.first_node(flow, "Assignment")
    rhs = next(c for r, c in asg.children if r == "rhs")
    universe = [mk.iid(asg.node_id + ".lhs", "type"), mk.iid(rhs.node_id, "expected_type")]
    a = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    bad = ctx.flow("assign_bad")
    basg = mk.first_node(bad, "Assignment")
    brhs = next(c for r, c in basg.children if r == "rhs")
    e, t, c = mk.iid(brhs.node_id, "expected_type"), mk.iid(brhs.node_id, "type"), mk.iid(basg.node_id, "check")
    ui.show_source(bad.source, "SECOND PROGRAM")
    items = mk.type_pitems(bad, [e, t]) + [ui.PItem(f"`{c}` will be:", mk.CHECK_OPTIONS, ev.value_text(bad.value(c)))]
    b = ui.prediction_task(ctx.inst, "ctx", items, reveal=lambda: st.code("\n".join(Q.chain_lines(bad, c)), language=None))
    ctx.complete_if(a and b, "Separated expected (context) from actual type.")
    mk.explore(ctx, "the context flow", V.context_flow_view, ctx.flow("assign_ok"))


def _inherited_items(flow, n: int) -> list[ui.Item]:
    pred = flow.graph.pred()
    cands = [i for i, a in flow.graph.instances.items() if a.attr in ("env_in", "expected_type") and len(pred[i]) == 1]
    seen, picks = set(), []
    for i in cands:
        key = (flow.graph.instances[i].node_kind, flow.graph.instances[i].attr, Q.relation(flow, pred[i][0], i))
        if key not in seen:
            seen.add(key)
            picks.append(i)
    items = []
    for t in picks[:n]:
        src = pred[t][0]
        decoys = [i for i in flow.graph.instances if i not in (src, t) and flow.graph.instances[i].attr in ("env_in", "env_out", "type")][:3]
        opts = tuple(sorted({src, *decoys}))
        items.append(ui.Item(f"`{t}` ({flow.graph.instances[t].node_kind}) gets its value from:", tuple(ui.label_of(flow, i) for i in opts), ui.label_of(flow, src),
                             "Inherited information comes from the parent, or from the previous statement's output - find where this node sits and which rule defines it."))
    return items


def inherited_challenge(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Inherited-Attribute Challenge", "For several inherited attributes, choose the correct source.")
    flow = ctx.flow("transfer_nested")
    solved = ui.choice_task(ctx.inst, "inh", _inherited_items(flow, 5))
    ctx.complete_if(solved, "Chose the source of each inherited attribute.")


def env_checkpoint(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Environment Flow Checkpoint", "An unfamiliar nested program with if/else. Reconstruct the flow: sources of inherited attributes, then the resulting bindings.")
    flow = ctx.flow("if_else")
    ui.show_source(flow.source)
    items = _inherited_items(flow, 5)
    opts = _decl_labels(flow)
    for n in [n for n in flow.tree.walk() if n.kind == "Identifier"]:
        s = mk.iid(n.node_id, "symbol")
        items.append(ui.Item(f"`{s}` binds to:", opts, _bind_text(flow, s), "Read the environment the identifier received, then look up the name in it - innermost frame first."))
    solved = ui.choice_task(ctx.inst, "chk", items)
    ctx.complete_if(solved, "Reconstructed the environment flow of an unfamiliar nested program.")


MODES = {
    "child_needs_context": child_needs_context, "pass_env_in": pass_env_in, "enter_a_block": enter_a_block, "build_inner_env": build_inner_env,
    "lookup_uses_env": lookup_uses_env, "source_order": source_order, "env_changes": env_changes, "block_exit": block_exit,
    "shadowing_flow": shadowing_flow, "expected_type": expected_type, "inherited_challenge": inherited_challenge, "env_checkpoint": env_checkpoint,
}
render, is_complete = mk.component(NAMESPACE, MODES)
