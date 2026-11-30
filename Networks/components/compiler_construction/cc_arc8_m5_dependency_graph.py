"""Mission 8.5 "Draw the Dependency Graph": from directional intuition to attribute-instance dependencies.

Stage modes (config["mode"]):

    ast_or_dependency 8.5.1    attribute_nodes    8.5.2    one_edge           8.5.3
    expression_graph  8.5.4    lookup_graph       8.5.5    context_graph      8.5.6
    left_sibling      8.5.7    find_missing_edge  8.5.8    add_missing_edge   8.5.9
    dependency_vs_ast 8.5.10   unfamiliar_graph   8.5.11   graph_checkpoint   8.5.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction import cc_arc8_ui as ui

NAMESPACE = "cc_arc8_m5"


def _missing_edge(flow):
    """The dependency we deliberately delete: the right operand's type -> the binary node's type.
    A rule may read only inputs the graph declares, so with this edge gone the dependent is BLOCKED whatever order is chosen."""
    b = mk.first_node(flow, "Binary")
    left = b.children[-1][1]
    return mk.iid(left.node_id, "type"), mk.iid(b.node_id, "type"), b


def ast_or_dependency(ctx: mk.Ctx) -> None:
    ctx.header("🌳↔️🕸️", "AST or Dependency Graph?", "Two graphs describe `print(3 + 4);`. One records how the program is BUILT, the other what must be computed BEFORE what.")
    flow = ctx.flow("plus")
    n_ast = sum(1 for n in flow.tree.walk() if n.parent_id is not None)
    n_dep = len(flow.graph.edges)
    items = [
        ui.Item("How many parent–child links does the AST have?", mk.numeric_options(n_ast), str(n_ast), "Every node except the root has exactly one parent link."),
        ui.Item("How many dependency edges does the attribute graph have?", mk.numeric_options(n_dep), str(n_dep), "Count the edges the rules create between attribute instances - they are not the same set as tree links."),
        ui.Item("`N3.type` (the type of the literal `3`) is a node of:", ("the AST", "the dependency graph", "both"), "the dependency graph",
                "AST nodes are syntax constructs. An attribute instance such as `N3.type` is a different kind of thing: a fact about a node, not a node of the parse."),
        ui.Item("Dependency edges always run in the same direction as AST links:", ("True", "False"), "False", "Some dependencies run up, some down, some sideways."),
    ]
    solved = ui.choice_task(ctx.inst, "cmp", items)
    ctx.complete_if(solved, "Separated the AST from the attribute-dependency graph.")


def attribute_nodes(ctx: mk.Ctx) -> None:
    ctx.header("🔵", "Attribute Nodes", "The dependency graph's nodes are attribute instances. Select every one that exists for `print(3 + 4);` among these candidates.")
    flow = ctx.flow("plus")
    attrs = ("type", "env_in", "check", "symbol")
    opts = tuple(mk.iid(n.node_id, a) for n in flow.tree.walk() if n.kind not in ("StmtList",) for a in attrs)
    have = tuple(i for i in opts if i in flow.graph.instances)
    items = [ui.Item("Existing attribute instances:", opts, have, "An instance exists only where a rule defines that attribute on that node kind.", multi=True)]
    solved = ui.choice_task(ctx.inst, "nodes", items)
    ctx.complete_if(solved, "Created the attribute nodes of a dependency graph.")


def one_edge(ctx: mk.Ctx) -> None:
    ctx.header("➡️", "One Dependency Edge", "Draw the single dependency that connects the two instances below. The edge points from the value that is NEEDED to the value that USES it.")
    flow = ctx.flow("plus")
    b = mk.first_node(flow, "Binary")
    l = b.children[0][1]
    universe = [mk.iid(l.node_id, "type"), mk.iid(b.node_id, "type")]
    solved = ui.edge_builder_task(ctx.inst, "edge", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Drew one dependency edge in the right direction.")


def expression_graph(ctx: mk.Ctx) -> None:
    ctx.header("🧮", "Expression Dependency Graph", "Draw all `type` dependencies of `1 < 2 && !false`.")
    flow = ctx.flow("expr_bool")
    universe = sorted(mk.instance_items_by_attr(flow, "type"))
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Drew the expression's dependency graph.")


def lookup_graph(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "Lookup Dependency Graph", "Resolving `x` in `print(x)`: draw what the binding depends on, and what depends on the binding.")
    flow = ctx.flow("decl_print")
    ident = mk.first_node(flow, "Identifier")
    universe = [mk.iid(ident.node_id, a) for a in ("env_in", "symbol", "type")]
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Drew the lookup dependency chain.")


def context_graph(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Context Dependency Graph", "Follow the environment into a block, through a declaration, and on to the next statement.")
    flow = ctx.flow("shadowing")
    blk = mk.first_node(flow, "Block")
    decl = next(n for n in flow.tree.walk() if n.kind == "Declaration" and n.node_id > blk.node_id)
    prt = next(n for n in flow.tree.walk() if n.kind == "Print" and n.node_id > decl.node_id)
    universe = [mk.iid(blk.node_id, "env_in"), mk.iid(blk.node_id + ".body", "env_in"), mk.iid(decl.node_id, "env_in"),
                mk.iid(decl.node_id, "symbol"), mk.iid(decl.node_id, "env_out"), mk.iid(prt.node_id, "env_in")]
    universe = [u for u in universe if u in flow.graph.instances]
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Drew the context dependencies through a block.")


def left_sibling(ctx: mk.Ctx) -> None:
    ctx.header("👈", "Left-Sibling Dependency", "In `x = 2 + 3;` the right-hand side's context comes from the LEFT sibling. Draw the dependencies around the assignment check.")
    flow = ctx.flow("assign_ok")
    asg = mk.first_node(flow, "Assignment")
    rhs = next(c for r, c in asg.children if r == "rhs")
    universe = [mk.iid(asg.node_id + ".lhs", "type"), mk.iid(rhs.node_id, "expected_type"), mk.iid(rhs.node_id, "type"), mk.iid(asg.node_id, "check")]
    a = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    items = [ui.Item(f"`{universe[0]}` → `{universe[1]}` runs:", mk.FLOW_OPTIONS, mk.relation_label(flow, universe[0], universe[1]),
                     "Compare where the two nodes sit under the assignment: siblings, in source order.")]
    b = ui.choice_task(ctx.inst, "rel", items)
    ctx.complete_if(a and b, "Drew and classified a left-sibling dependency.")


def find_missing_edge(ctx: mk.Ctx) -> None:
    ctx.header("🚫", "Find a Missing Edge", "This draft graph is missing one dependency. The engine ran it - see what got stuck, then diagnose.")
    flow0 = ctx.flow("plus")
    s, t, _ = _missing_edge(flow0)
    flow = ctx.flow("plus", draft=(("remove", s, t),))
    blocked = tuple(sorted(flow.result.by_status(ev.BLOCKED)))
    st.markdown(f"Engine: evaluation complete = `{flow.result.complete}`; blocked instances = `{len(blocked)}`.")
    decoys = [i for i in flow0.graph.instances if i not in (s, t)]
    cand_edges = tuple(sorted({f"{s} → {t}", f"{t} → {s}", f"{decoys[0]} → {t}", f"{s} → {decoys[-1]}"}))
    items = [
        ui.Item("Which instances are BLOCKED?", tuple(sorted(flow0.graph.instances)), blocked,
                "An instance is blocked when an input it needs is unavailable - and so is everything that depends on it.", multi=True),
        ui.Item("Which dependency is missing from the draft?", cand_edges, f"{s} → {t}",
                "Find the first blocked instance and ask what its rule reads that the graph does not connect to it."),
    ]
    solved = ui.choice_task(ctx.inst, "diag", items)
    ctx.complete_if(solved, "Diagnosed a blocked evaluation as a missing dependency.")


def add_missing_edge(ctx: mk.Ctx) -> None:
    ctx.header("🩹", "Add the Missing Dependency", "Repair the draft graph. Each edit re-runs the real engine; the repair counts only when evaluation completes with the same values as the rule-derived graph.")
    flow0 = ctx.flow("plus")
    s, t, b = _missing_edge(flow0)
    focus = set(mk.cone(flow0, t)) | {mk.iid(b.node_id, "check")} | {i for i, a in flow0.graph.instances.items() if a.attr == "check"}
    solved, _ = ui.graph_repair_task(ctx.inst, "fix", flow0.source, (("remove", s, t),), focus)
    ctx.complete_if(solved, "Repaired the dependency graph and verified it by re-evaluation.")
    mk.explore(ctx, "the dependency graph", V.dependency_graph_view, flow0)


def dependency_vs_ast(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Dependency vs AST Edge", "A common mistake is to treat dependency edges as tree edges. Decide for real edges of the program.")
    flow = ctx.flow("assign_ok")
    seen, picks = set(), []
    for e in flow.graph.edges:
        rel = Q.relation(flow, e.source, e.target)
        if rel not in seen:
            seen.add(rel)
            picks.append(e)
    opts = ("Follows an AST parent–child link", "Does not follow any AST link")
    items = []
    for e in picks[:5]:
        rel = Q.relation(flow, e.source, e.target)
        direct = rel in ("parent -> child (inherited)", "child -> parent (synthesized)")
        items.append(ui.Item(f"`{e.source}` → `{e.target}`", opts, opts[0] if direct else opts[1],
                             "Only edges between a node and its direct parent or child follow the tree. Edges between siblings or distant nodes exist purely because a rule says so."))
    items.append(ui.Item("Can two attribute instances of the SAME node depend on each other?", ("Yes", "No"), "Yes", "Dependencies are between attribute instances; a node's own attributes routinely feed each other (for example `env_in` → `symbol`)."))
    solved = ui.choice_task(ctx.inst, "vs", items)
    ctx.complete_if(solved, "Separated dependency edges from AST edges.")


def unfamiliar_graph(ctx: mk.Ctx) -> None:
    ctx.header("🌿", "Unfamiliar Dependency Graph", "A new program. Draw the dependencies among its binding, type, expected-type and check instances (environment plumbing is on the next stage).")
    flow = ctx.flow("dep_small")
    ui.show_source(flow.source)
    universe = sorted(i for i, a in flow.graph.instances.items() if a.attr not in ("env_in", "env_out"))
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Constructed the semantic dependency graph of an unfamiliar program.")


def graph_checkpoint(ctx: mk.Ctx) -> None:
    ctx.header("🏁", "Dependency Graph Checkpoint", "Finish the picture: draw the environment plumbing of the same program. A structurally valid graph has every required edge and no invented ones.")
    flow = ctx.flow("dep_small")
    ui.show_source(flow.source)
    universe = sorted(i for i, a in flow.graph.instances.items() if a.attr in ("env_in", "env_out"))
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Submitted a structurally valid dependency graph.")


MODES = {
    "ast_or_dependency": ast_or_dependency, "attribute_nodes": attribute_nodes, "one_edge": one_edge, "expression_graph": expression_graph,
    "lookup_graph": lookup_graph, "context_graph": context_graph, "left_sibling": left_sibling, "find_missing_edge": find_missing_edge,
    "add_missing_edge": add_missing_edge, "dependency_vs_ast": dependency_vs_ast, "unfamiliar_graph": unfamiliar_graph, "graph_checkpoint": graph_checkpoint,
}
render, is_complete = mk.component(NAMESPACE, MODES)
