"""Mission 8.2 "Put a Fact on the Tree": attribute definitions, instances, values, direction, provenance.

Stage modes (config["mode"]):

    what_is_attribute 8.2.1   definition_vs_instance 8.2.2   intrinsic_vs_derived 8.2.3
    build_catalog     8.2.4   direction_assignment   8.2.5   create_instance      8.2.6
    inspect_provenance 8.2.7  multiple_instances     8.2.8   attribute_status     8.2.9
    broken_attachment 8.2.10  unfamiliar_tree        8.2.11  blueprint_checkpoint 8.2.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction import cc_arc8_ui as ui

NAMESPACE = "cc_arc8_m2"

_DERIVED = tuple(a.name for a in am.ATTRIBUTES if a.direction != "intrinsic")
_NO_ID = tuple(a.name for a in am.ATTRIBUTES if a.name != "node_id")


def what_is_attribute(ctx: mk.Ctx) -> None:
    ctx.header("📎", "What Is an Attribute?", "An attribute is a named piece of semantic information attached to tree nodes. Which of these are attributes - and which are just structure or bookkeeping?")
    decoys = ("children", "parent", "source_line", "node_kind")
    items = [ui.Item("Select every DERIVED semantic attribute in the catalog:", tuple(sorted(_DERIVED + decoys)), tuple(sorted(_DERIVED)),
                     "An attribute is a semantic fact about a node that rules compute or carry (context, binding, type, check). Tree shape, position, and the node's own kind are structure, not attributes.", multi=True)]
    solved = ui.choice_task(ctx.inst, "what", items)
    ctx.complete_if(solved, "Separated semantic attributes from tree structure.")


def definition_vs_instance(ctx: mk.Ctx) -> None:
    ctx.header("🧬", "Definition vs Instance", "A definition says what KIND of fact exists; an instance is that fact at one specific node.")
    flow = ctx.flow("expr_small")
    sample = mk.instance_items_by_attr(flow, "type")[0]
    n_sym = len(mk.instance_items_by_attr(flow, "check"))
    items = [
        ui.Item("`type`", ("attribute definition", "attribute instance"), "attribute definition", "A bare attribute name describes a whole family of facts - a definition."),
        ui.Item(f"`{sample}`", ("attribute definition", "attribute instance"), "attribute instance", "Node-qualified names like `N5.type` are slots on one specific node - instances."),
        ui.Item(f"In this tree, `check` is ONE definition with how many instances?", mk.numeric_options(n_sym), str(n_sym),
                "Count the nodes that actually carry a `check` - each is a separate instance of the one definition."),
        ui.Item("Two nodes both have `type`. Are they the same attribute instance?", ("Yes - same name", "No - each node has its own instance"), "No - each node has its own instance",
                "An instance is identified by node AND attribute. Same attribute name on different nodes is two instances."),
    ]
    solved = ui.choice_task(ctx.inst, "di", items)
    ctx.complete_if(solved, "Separated attribute definitions from attribute instances.")


def intrinsic_vs_derived(ctx: mk.Ctx) -> None:
    ctx.header("🪨", "Intrinsic vs Derived", "Some facts come straight from the syntax; others must be computed by rules from other attributes.")
    names = ("name", "value", "operator", "declared_type", "type", "symbol", "env_in", "check")
    items = [ui.Item(f"`{n}`", ("intrinsic (from syntax)", "derived (computed by a rule)"),
                     "intrinsic (from syntax)" if am.CATALOG.direction(n) == "intrinsic" else "derived (computed by a rule)",
                     "An intrinsic attribute is read directly from what was written; a derived one has a rule with inputs, and does not exist until it is computed.") for n in names]
    solved = ui.choice_task(ctx.inst, "iv", items)
    ctx.complete_if(solved, "Separated intrinsic from derived attributes.")


def build_catalog(ctx: mk.Ctx) -> None:
    ctx.header("📚", "Build the Attribute Catalog", "For each node kind, select every attribute that can exist on it.")
    kinds = ("Identifier", "IntegerLiteral", "Binary", "Declaration", "StmtList", "Block")
    items = [ui.Item(f"Attributes of `{k}`:", _NO_ID, tuple(sorted(a.name for a in am.ATTRIBUTES if k in a.kinds and a.name != "node_id")),
                     "Ask what this kind of node must know (inherited), what it concludes (synthesized), and what it simply carries from the syntax (intrinsic).", multi=True) for k in kinds]
    solved = ui.choice_task(ctx.inst, "cat", items)
    ctx.complete_if(solved, "Built the attribute catalog for six node kinds.")


def direction_assignment(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Direction Assignment", "Classify each attribute by where its value comes from.")
    names = ("env_in", "env_out", "symbol", "type", "expected_type")
    items = [ui.Item(f"`{n}`", ("inherited", "synthesized"), am.CATALOG.direction(n),
                     "Inherited: supplied by the context (parent or left neighbour). Synthesized: concluded by the node from its own children or attributes.") for n in names]
    solved = ui.choice_task(ctx.inst, "dir", items)
    ctx.complete_if(solved, "Classified five attributes as inherited or synthesized.")


def create_instance(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Create an Attribute Instance", "Nodes have ids like `N12`; an instance combines a node id and an attribute. Pick every `type` instance that exists.")
    flow = ctx.flow("expr_small")
    st.code("\n".join(f"{'  ' * d}{flow.tree.label(n.node_id)}" for d, n in _walk(flow)), language=None)
    opts = tuple(mk.iid(n.node_id, "type") for n in flow.tree.walk() if n.kind != "StmtList")
    correct = tuple(i for i in opts if i in flow.graph.instances)
    items = [ui.Item("Select every node that carries a `type` instance:", opts, correct,
                     "A node gets a `type` instance only if its kind is one the catalog lists for `type`. Statements are checked, not typed.", multi=True)]
    solved = ui.choice_task(ctx.inst, "create", items)
    ctx.complete_if(solved, "Identified which nodes carry `type` instances.")


def inspect_provenance(ctx: mk.Ctx) -> None:
    ctx.header("🧾", "Inspect Provenance", "An evaluated value has a history: one rule, computed from specific other instances.")
    flow = ctx.flow("plus")
    b = mk.first_node(flow, "Binary")
    target = mk.iid(b.node_id, "type")
    prov = flow.graph.rule_instances[target]
    srcs = tuple(sorted(flow.graph.pred()[target]))
    decoys = [i for i in flow.graph.instances if i not in srcs and i != target][:3]
    rules = [r.rule_id for r in flow.ruleset.rules if r.kind in ("Binary", "IntegerLiteral", "Unary")]
    items = [
        ui.Item(f"`{target}` = {mk.val_type(flow, target)}. Which rule computed it?", tuple(rules), prov.rule_id,
                "Find the rule whose TARGET is this attribute on this kind of node."),
        ui.Item("Which instances were its inputs?", tuple(sorted(set(srcs) | set(decoys))), srcs,
                "Inputs are exactly the instances the rule's equation names - no others.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "prov", items)
    st.code("\n".join(Q.chain_lines(flow, target)), language=None) if solved else None
    ctx.complete_if(solved, "Traced a value back to its rule and inputs.")
    mk.explore(ctx, "the attribute inspector", V.attribute_inspector, flow, iid=target)


def multiple_instances(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Multiple Instances", "One definition, several nodes. Count how the instances spread.")
    flow = ctx.flow("expr_small")
    by_kind: dict[str, int] = {}
    for i in mk.instance_items_by_attr(flow, "type"):
        k = flow.graph.instances[i].node_kind
        by_kind[k] = by_kind.get(k, 0) + 1
    items = [ui.Item(f"`type` instances on `{k}` nodes:", mk.numeric_options(v), str(v), "Count nodes of that kind in the tree - each one carries its own instance.") for k, v in sorted(by_kind.items())]
    total = sum(by_kind.values())
    items.append(ui.Item("Total `type` instances:", mk.numeric_options(total), str(total), "Add the per-kind counts."))
    solved = ui.choice_task(ctx.inst, "multi", items)
    ctx.complete_if(solved, "Counted the instances of one definition.")


def attribute_status(ctx: mk.Ctx) -> None:
    ctx.header("🚦", "Attribute Status", "Every instance moves UNSET → READY → EVALUATED. An instance is READY when everything it depends on is done.")
    flow = ctx.flow("plus")
    g = flow.graph
    ready0 = tuple(sorted(ev.ready_now(g, frozenset())))
    first = flow.result.order[0]
    done1 = frozenset(flow.result.order[:1])
    ready1 = tuple(sorted(ev.ready_now(g, done1)))
    opts = tuple(sorted(g.instances))
    items = [
        ui.Item("Before anything is evaluated, which instances are READY?", opts, ready0,
                "Ready means all inputs are already available. At the start nothing is done, so only instances that depend on nothing qualify.", multi=True),
        ui.Item(f"After `{first}` is EVALUATED, which instances are READY?", opts, ready1,
                "Recompute readiness with that one instance now counted as done; instances still waiting on anything else are not ready.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "status", items)
    ctx.complete_if(solved, "Tracked attribute instances from UNSET to READY.")


def broken_attachment(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "Broken Attribute Attachment", "Someone attached attributes to nodes without checking the catalog. Find the bad ones, then repair one.")
    flow = ctx.flow("decl_print")
    pairs = [(mk.first_node(flow, "IntegerLiteral"), "symbol"), (mk.first_node(flow, "Identifier"), "type"), (mk.first_node(flow, "Declaration"), "expected_type"),
             (mk.first_node(flow, "Print"), "type"), (mk.first_node(flow, "Declaration"), "check"), (mk.first_node(flow, "Identifier"), "scope")]
    opts = tuple(f"{n.node_id}.{a}  ({n.kind})" for n, a in pairs)
    bad = tuple(f"{n.node_id}.{a}  ({n.kind})" for n, a in pairs if n.kind not in am.CATALOG.get(a).kinds)
    bad_node, _ = next((n, a) for n, a in pairs if n.kind not in am.CATALOG.get(a).kinds)
    good = tuple(sorted(a.name for a in am.ATTRIBUTES if bad_node.kind in a.kinds and a.direction != "intrinsic"))
    items = [
        ui.Item("Select every attachment the catalog does NOT allow:", opts, bad,
                "Each attribute lists the node kinds it applies to. An attachment is invalid when the node's kind is not in that list.", multi=True),
        ui.Item(f"Repair: which attributes CAN be attached to `{bad_node.node_id}` ({bad_node.kind})?", _DERIVED, good,
                "Check the catalog row of each attribute for this node kind.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "repair", items)
    ctx.complete_if(solved, "Found invalid attachments and repaired one from the catalog.")


def unfamiliar_tree(ctx: mk.Ctx) -> None:
    ctx.header("🌿", "Unfamiliar Tree", "A new tree. Construct its attribute instances.")
    flow = ctx.flow("bad_condition")
    ui.show_source(flow.source)
    kinds_chk = tuple(mk.iid(n.node_id, "check") for n in flow.tree.walk() if n.kind not in ("StmtList",))
    chk = tuple(i for i in kinds_chk if i in flow.graph.instances)
    kinds_typ = tuple(mk.iid(n.node_id, "type") for n in flow.tree.walk() if n.kind not in ("StmtList",))
    typ = tuple(i for i in kinds_typ if i in flow.graph.instances)
    items = [
        ui.Item("Every `check` instance:", kinds_chk, chk, "Checks belong to statements and operators that can be well- or ill-formed.", multi=True),
        ui.Item("Every `type` instance:", kinds_typ, typ, "Types belong to expressions.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "unf", items)
    ctx.complete_if(solved, "Constructed attribute instances for an unfamiliar tree.")


def blueprint_checkpoint(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Attribute Blueprint Checkpoint", "Produce the catalog entries and applicable instances for new node kinds and a new program.")
    flow = ctx.flow("unary")
    items = [ui.Item(f"Attributes of `{k}`:", _NO_ID, tuple(sorted(a.name for a in am.ATTRIBUTES if k in a.kinds and a.name != "node_id")),
                     "Combine what the node carries, receives and concludes.", multi=True) for k in ("Unary", "LHS", "If")]
    all_inst = tuple(i for n in flow.tree.walk() for i in (mk.iid(n.node_id, a) for a in ("type", "check", "env_in")))
    have = tuple(i for i in all_inst if i in flow.graph.instances)
    items.append(ui.Item("Every `type`, `check` and `env_in` instance of `print(!true);`:", all_inst, have,
                         "Apply each definition to exactly the nodes whose kind the catalog lists.", multi=True))
    solved = ui.choice_task(ctx.inst, "bp", items)
    ctx.complete_if(solved, "Produced a catalog and its applicable instances.")


def _walk(flow):
    def rec(n, d):
        yield d, n
        for _, c in n.children:
            yield from rec(c, d + 1)
    return list(rec(flow.tree.root, 0))


MODES = {
    "what_is_attribute": what_is_attribute, "definition_vs_instance": definition_vs_instance, "intrinsic_vs_derived": intrinsic_vs_derived,
    "build_catalog": build_catalog, "direction_assignment": direction_assignment, "create_instance": create_instance,
    "inspect_provenance": inspect_provenance, "multiple_instances": multiple_instances, "attribute_status": attribute_status,
    "broken_attachment": broken_attachment, "unfamiliar_tree": unfamiliar_tree, "blueprint_checkpoint": blueprint_checkpoint,
}
render, is_complete = mk.component(NAMESPACE, MODES)
