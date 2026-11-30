"""Mission 8.1 "The Missing Context": why semantic facts need an information-flow mechanism.

Stage modes (config["mode"]):

    fact_is_missing   8.1.1     what_does_x_need    8.1.2     where_context_from  8.1.3
    one_fact_many     8.1.4     fact_or_structure   8.1.5     attach_a_type       8.1.6
    parent_learns     8.1.7     child_learns        8.1.8     two_directions      8.1.9
    same_tree_more    8.1.10    transfer_case       8.1.11    flow_checkpoint     8.1.12

Every answer key is derived from a real evaluated FlowProgram (graph, rules, values).
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction import cc_arc8_ui as ui

NAMESPACE = "cc_arc8_m1"


def _attr_label(flow, iid: str) -> str:
    return ui.label_of(flow, iid)


def fact_is_missing(ctx: mk.Ctx) -> None:
    ctx.header("🌳", "The Fact Is Missing",
               "The parser gave us a tree. Look at what the tree actually contains - then decide what it cannot tell us yet.")
    flow = ctx.flow("decl_print")
    ui.show_source(flow.source)
    st.code("\n".join(f"{'  ' * d}{flow.tree.label(n.node_id)}" for d, n in _walk(flow)), language=None)
    ident = mk.first_node(flow, "Identifier")
    lit = mk.first_node(flow, "IntegerLiteral")
    cands = [(ident.node_id, "name"), (ident.node_id, "symbol"), (ident.node_id, "type"), (lit.node_id, "value"), (lit.node_id, "type"), (ident.node_id, "env_in")]
    opts, correct = [], []
    for node_id, attr in cands:
        text = f"{node_id}.{attr}  ({_phrase(attr)})"
        opts.append(text)
        if am.CATALOG.direction(attr) != "intrinsic":
            correct.append(text)
    items = [ui.Item("Select every fact the bare tree does NOT yet hold:", tuple(opts), tuple(correct),
                     "The parser recorded what was WRITTEN (spellings, literal values, operators). Anything that depends on meaning - what a name refers to, what a type is, what is visible - still has to be computed.", multi=True)]
    solved = ui.choice_task(ctx.inst, "missing", items)
    ctx.complete_if(solved, "Separated what the tree records from what is still missing.")


def what_does_x_need(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "What Does x Need?", "An `Identifier(x)` sits inside `print(x);`. To resolve it the compiler needs some information and produces other information.")
    flow = ctx.flow("decl_print")
    ident = mk.first_node(flow, "Identifier")
    sym = mk.iid(ident.node_id, "symbol")
    rule = flow.ruleset.by_id(flow.graph.instances[sym].rule_id)
    needed_attrs = {a.attr for a in rule.expr.args if hasattr(a, "attr")}
    produced = {am.split_instance_id(i)[1] for i in (sym, mk.iid(ident.node_id, "type"))}
    facts = {"name": "the name being looked up", "env_in": "the visible environment at this point", "symbol": "the declaration it refers to", "type": "its type",
             "value": "a runtime value"}
    items = [
        ui.Item("Which are INPUTS needed to resolve `x`?", tuple(facts.values()), tuple(facts[a] for a in needed_attrs if a in facts),
                "To resolve a name you need the spelling and the context in which it appears. The declaration and type are what you get OUT.", multi=True),
        ui.Item("Which are RESULTS of resolving `x`?", tuple(facts.values()), tuple(facts[a] for a in produced if a in facts),
                "A result is something that did not exist before lookup: the binding and what follows from it. Runtime values do not exist at compile time.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "needs", items)
    ctx.complete_if(solved, "Separated what a name needs from what resolving it produces.")


def where_context_from(ctx: mk.Ctx) -> None:
    ctx.header("⬇️", "Where Does the Context Come From?", "A node cannot look around the whole tree. Trace where its context arrives from.")
    flow = ctx.flow("decl_print")
    ident = mk.first_node(flow, "Identifier")
    target = mk.iid(ident.node_id, "env_in")
    src = flow.graph.pred()[target][0]
    sn = am.split_instance_id(src)[0]
    universe = [i for i in flow.graph.instances if am.split_instance_id(i)[1] in ("env_in", "env_out", "symbol") and i != target]
    decoys = [i for i in universe if i != src][:4]
    opts = tuple(sorted({src, *decoys}))
    items = [
        ui.Item(f"`{target}` receives its value from:", tuple(_attr_label(flow, i) for i in opts), _attr_label(flow, src),
                "Context arrives from the node's surroundings through an explicit rule - here, from the immediate parent - not from wherever the information happens to live."),
        ui.Item("That source node is the identifier's:", ("parent", "left sibling", "child", "itself"), _relation_word(flow, src, target),
                "Compare the tree positions of the two nodes: one encloses the other."),
    ]
    solved = ui.choice_task(ctx.inst, "trace", items)
    ctx.complete_if(solved, "Traced a context value from parent to child.")


def one_fact_many(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "One Fact, Many Places", "Several nodes carry something called `type`. Is that one thing or many?")
    flow = ctx.flow("expr_small")
    types = mk.instance_items_by_attr(flow, "type")
    for i in types:
        st.caption(f"`{i}` = {ui.label_of(flow, i)} → {mk.val_type(flow, i)}")
    items = [
        ui.Item("How many attribute INSTANCES named `type` exist in this tree?", mk.numeric_options(len(types)), str(len(types)),
                "Count one per node that the rules give a `type`. `N.type` names a slot on ONE node."),
        ui.Item("How many attribute DEFINITIONS named `type` exist?", mk.numeric_options(1, 1, 2, 3), "1",
                "A definition is the general fact ('nodes of these kinds have a type'); instances are its copies, one per node."),
        ui.Item("`type` is a(n) ... while `N12.type` is a(n) ...", ("attribute definition; attribute instance", "attribute instance; attribute definition", "AST node; attribute"),
                "attribute definition; attribute instance", "The definition is general and lives in the catalog; the instance is tied to a specific node."),
    ]
    solved = ui.choice_task(ctx.inst, "many", items)
    ctx.complete_if(solved, "Separated an attribute definition from its instances.")


def fact_or_structure(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Fact or Structure?", "Decide, for each statement, whether it describes the tree's SHAPE or a semantic attribute attached to it.")
    flow = ctx.flow("assign_ok")
    asg = mk.first_node(flow, "Assignment")
    binary = mk.first_node(flow, "Binary")
    decl = mk.first_node(flow, "Declaration")
    st.caption("Source: " + flow.source.replace("\n", "  "))
    rows = [
        (f"`{asg.node_id}` has two children: the assignment target and the right-hand side", "AST structure"),
        (f"`{mk.iid(binary.node_id, 'type')}` is {mk.val_type(flow, mk.iid(binary.node_id, 'type'))}", "Semantic attribute"),
        (f"`{binary.node_id}` has a left operand and a right operand", "AST structure"),
        (f"`{mk.iid(decl.node_id, 'symbol')}` names the declared variable's symbol", "Semantic attribute"),
        ("The Program contains a statement list", "AST structure"),
        (f"`{mk.iid(asg.node_id, 'check')}` is {flow.value(mk.iid(asg.node_id, 'check'))}", "Semantic attribute"),
    ]
    items = [ui.Item(t, ("AST structure", "Semantic attribute"), c, "Structure is who-contains-whom and was fixed by parsing. An attribute is a derived fact that is computed and could be different under different rules.") for t, c in rows]
    solved = ui.choice_task(ctx.inst, "sort", items)
    ctx.complete_if(solved, "Distinguished tree structure from semantic attributes.")


def attach_a_type(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Attach a Type", "Give an integer literal its `type` by building the rule that defines it. The engine checks your rule, not your wording.")
    flow = ctx.flow("plus")
    lit = mk.first_node(flow, "IntegerLiteral")
    st.caption(f"Node `{lit.node_id}` is the literal `{lit.intrinsics.get('value')}`. Its rule takes no inputs from other nodes - the literal already knows what it is.")
    solved = ui.rule_builder_task(ctx.inst, "lit", "R_INT_TYPE")
    ctx.complete_if(solved, "Built the literal type rule and verified it against probe programs.")


def parent_learns(ctx: mk.Ctx) -> None:
    ctx.header("⬆️", "Make the Parent Learn", "`3 + 4` has a type, but the parent does not know it until its operands do. Draw who depends on whom.")
    flow = ctx.flow("plus")
    b = mk.first_node(flow, "Binary")
    l, r = [c for _, c in b.children]
    universe = [mk.iid(l.node_id, "type"), mk.iid(r.node_id, "type"), mk.iid(b.node_id, "type")]
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Connected operand types to the parent's type.")


def child_learns(ctx: mk.Ctx) -> None:
    ctx.header("⬇️", "Make the Child Learn", "Now the other direction: a child needs the context its parent already has. Connect `env_in` from parent to child.")
    flow = ctx.flow("decl_print")
    p = mk.first_node(flow, "Print")
    ident = mk.first_node(flow, "Identifier")
    universe = [mk.iid(p.node_id, "env_in"), mk.iid(ident.node_id, "env_in")]
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Connected parent context to child context.")


def two_directions(ctx: mk.Ctx) -> None:
    ctx.header("↕️", "Two Directions", "Information moves child→parent and parent→child. Classify real dependencies from the running program.")
    flow = ctx.flow("decl_print")
    picks = _sample_edges(flow, 6)
    items = [ui.Item(f"`{e.source}` → `{e.target}`", mk.FLOW_OPTIONS, mk.relation_label(flow, e.source, e.target),
                     "Look at where the two nodes sit: if the source encloses the target, information flows down; if the target encloses the source, up; same-level neighbours flow sideways.")
             for e in picks]
    solved = ui.choice_task(ctx.inst, "dir", items)
    ctx.complete_if(solved, "Classified dependency edges by direction.")


def same_tree_more(ctx: mk.Ctx) -> None:
    ctx.header("🌲", "Same Tree, More Information", "The same tree, progressively annotated. Predict the facts first; the engine then fills them in.")
    flow = ctx.flow("decl_print")
    ident = mk.first_node(flow, "Identifier")
    lit = mk.first_node(flow, "IntegerLiteral")
    ids = [mk.iid(lit.node_id, "type"), mk.iid(ident.node_id, "type")]
    items = mk.type_pitems(flow, ids)
    solved = ui.prediction_task(ctx.inst, "annot", items, reveal=lambda: st.code("\n".join(Q.tree_lines(flow)), language=None))
    ctx.complete_if(solved, "Predicted the annotations and reconciled them with the engine.")
    mk.explore(ctx, "the attribute-annotated tree", V.attribute_tree_explorer, flow)


def transfer_case(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Transfer Case", "A new nested program. Predict which attributes each node needs before looking at any rules.")
    flow = ctx.flow("transfer_nested")
    ui.show_source(flow.source)
    targets = [mk.first_node(flow, "Identifier"), mk.first_node(flow, "Declaration")]
    names = tuple(a.name for a in am.ATTRIBUTES if a.direction != "intrinsic")
    items = []
    for n in targets:
        have = tuple(sorted({flow.graph.instances[i].attr for i in Q.node_instances(flow, n.node_id)}))
        items.append(ui.Item(f"Which attributes does node `{n.node_id}` ({flow.tree.label(n.node_id)}) carry?", names, have,
                             "A node carries an attribute when the catalog lists its kind for that attribute AND some rule defines it - check what this kind of node must know, pass on, or conclude.", multi=True))
    solved = ui.choice_task(ctx.inst, "need", items)
    ctx.complete_if(solved, "Predicted the attributes of an unfamiliar program's nodes.")


def flow_checkpoint(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Information Flow Checkpoint", "Build the directional map for the unfamiliar program: which attributes flow which way, and where each dependency points.")
    flow = ctx.flow("transfer_nested")
    by_dir = {d: sorted({a.name for a in am.ATTRIBUTES if a.direction == d}) for d in ("inherited", "synthesized")}
    names = tuple(a.name for a in am.ATTRIBUTES if a.direction != "intrinsic")
    items = [
        ui.Item("Which attributes arrive FROM the surroundings (inherited)?", names, tuple(by_dir["inherited"]),
                "An inherited attribute is given to a node by its context - the parent or a left neighbour.", multi=True),
        ui.Item("Which attributes are computed FROM the node's own children (synthesized)?", names, tuple(by_dir["synthesized"]),
                "A synthesized attribute is concluded by a node from what is below or inside it.", multi=True),
    ]
    for e in _sample_edges(flow, 4):
        items.append(ui.Item(f"`{e.source}` → `{e.target}`", mk.FLOW_OPTIONS, mk.relation_label(flow, e.source, e.target),
                             "Decide from tree positions which way this fact travels."))
    solved = ui.choice_task(ctx.inst, "map", items)
    ctx.complete_if(solved, "Built a complete directional map for an unfamiliar program.")


# ---------------------------------------------------------------------------


def _walk(flow):
    def rec(n, d):
        yield d, n
        for _, c in n.children:
            yield from rec(c, d + 1)
    return list(rec(flow.tree.root, 0))


def _phrase(attr: str) -> str:
    return {"name": "the spelling", "symbol": "what it refers to", "type": "its type", "value": "the literal's value", "env_in": "what is visible here"}.get(attr, attr)


def _relation_word(flow, src: str, tgt: str) -> str:
    r = Q.relation(flow, src, tgt)
    return {"parent -> child (inherited)": "parent", "child -> parent (synthesized)": "child", "left sibling -> right sibling": "left sibling", "same node": "itself"}.get(r, "parent")


def _sample_edges(flow, n: int):
    by: dict[str, list] = {}
    for e in flow.graph.edges:
        by.setdefault(mk.relation_label(flow, e.source, e.target), []).append(e)
    out, pools = [], [by.get(k, []) for k in mk.FLOW_OPTIONS]
    i = 0
    while len(out) < n and any(pools):
        p = pools[i % len(pools)]
        if p:
            out.append(p.pop(0))
        i += 1
    return out


MODES = {
    "fact_is_missing": fact_is_missing, "what_does_x_need": what_does_x_need, "where_context_from": where_context_from,
    "one_fact_many": one_fact_many, "fact_or_structure": fact_or_structure, "attach_a_type": attach_a_type,
    "parent_learns": parent_learns, "child_learns": child_learns, "two_directions": two_directions,
    "same_tree_more": same_tree_more, "transfer_case": transfer_case, "flow_checkpoint": flow_checkpoint,
}
render, is_complete = mk.component(NAMESPACE, MODES)
