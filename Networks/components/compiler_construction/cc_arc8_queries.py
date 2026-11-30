"""Arc 8's pure query layer over a `FlowProgram` (no Streamlit).

Every visual reads the engine THROUGH this module, and `focus()` is the single
cross-view synchronization function (Part 69): give it a selection - an AST
node, an attribute instance, a rule, a dependency edge or a cycle - and it
returns every related entity from the SAME evaluated program, so two panes
showing the same thing cannot disagree.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_rule_model as rm

SEL_NODE, SEL_INSTANCE, SEL_RULE, SEL_EDGE, SEL_CYCLE = "node", "instance", "rule", "edge", "cycle"


@dataclass(frozen=True)
class Focus:
    kind: str
    ident: str
    node_ids: tuple[str, ...] = ()
    instances: tuple[str, ...] = ()
    rule_ids: tuple[str, ...] = ()
    edges: tuple[str, ...] = ()
    upstream: tuple[str, ...] = ()
    downstream: tuple[str, ...] = ()
    span: tuple[int, int] | None = None
    summary: str = ""


def node_instances(flow: prof.FlowProgram, node_id: str) -> list[str]:
    return [i for i, inst in flow.graph.instances.items() if inst.node_id == node_id]


def status_of(flow: prof.FlowProgram, iid: str) -> str:
    return flow.result.status.get(iid, ev.UNSET)


def value_of(flow: prof.FlowProgram, iid: str) -> str:
    return ev.value_text(flow.result.values.get(iid)) if iid in flow.result.values else "(no value)"


def relation(flow: prof.FlowProgram, source: str, target: str) -> str:
    """Why does `source` flow into `target`: the direction vocabulary of the arc."""
    a, b = flow.graph.instances[source], flow.graph.instances[target]
    if a.node_id == b.node_id:
        return "same node"
    sn, tn = flow.tree.nodes[a.node_id], flow.tree.nodes[b.node_id]
    if tn.parent_id == sn.node_id:
        return "parent -> child (inherited)"
    if sn.parent_id == tn.node_id:
        return "child -> parent (synthesized)"
    if sn.parent_id is not None and sn.parent_id == tn.parent_id:
        return "left sibling -> right sibling"
    return "distant"


def focus(flow: prof.FlowProgram, kind: str, ident: str) -> Focus:
    g = flow.graph
    if kind == SEL_NODE:
        n = flow.tree.nodes.get(ident)
        if n is None:
            return Focus(kind, ident)
        insts = node_instances(flow, ident)
        rules = tuple(dict.fromkeys(g.instances[i].rule_id for i in insts))
        edges = tuple(e.edge_id for e in g.edges if e.source_node == ident or e.target_node == ident)
        return Focus(kind, ident, (ident,), tuple(insts), rules, edges, (), (), n.span, flow.tree.label(ident))
    if kind == SEL_INSTANCE:
        if ident not in g.instances:
            return Focus(kind, ident)
        inst = g.instances[ident]
        ri = g.rule_instances.get(ident)
        ups, downs = g.ancestors(ident), g.descendants(ident)
        edges = tuple(e.edge_id for e in g.edges if e.source == ident or e.target == ident)
        node = flow.tree.nodes[inst.node_id]
        return Focus(kind, ident, (inst.node_id,), (ident,), (ri.rule_id,) if ri else (), edges, tuple(ups), tuple(downs), node.span, f"{ident} = {value_of(flow, ident)}")
    if kind == SEL_RULE:
        insts = tuple(i for i, inst in g.instances.items() if inst.rule_id == ident)
        nodes = tuple(dict.fromkeys(g.instances[i].node_id for i in insts))
        edges = tuple(e.edge_id for e in g.edges if e.rule_id == ident)
        srcs = tuple(dict.fromkeys(e.source for e in g.edges if e.rule_id == ident))
        return Focus(kind, ident, nodes, insts, (ident,), edges, srcs, (), None, f"{ident}: {len(insts)} instance(s), {len(edges)} edge(s)")
    if kind == SEL_EDGE:
        e = next((x for x in g.edges if x.edge_id == ident), None)
        if e is None:
            return Focus(kind, ident)
        return Focus(kind, ident, (e.source_node, e.target_node), (e.source, e.target), (e.rule_id,), (e.edge_id,), (e.source,), (e.target,), None, f"{e.source} -> {e.target}")
    if kind == SEL_CYCLE:
        reps = flow.result.cycles
        idx = int(ident) if str(ident).isdigit() else -1
        if not (0 <= idx < len(reps)):
            return Focus(kind, ident)
        c = reps[idx]
        return Focus(kind, ident, tuple(dict.fromkeys(g.instances[m].node_id for m in c.members)), c.members, c.rule_ids, c.edge_ids, (), (), None, c.text())
    return Focus(kind, ident)


def chain_lines(flow: prof.FlowProgram, iid: str, limit: int = 12) -> list[str]:
    """Upstream provenance for one instance as text, nearest sources first."""
    if iid not in flow.graph.instances:
        return []
    out = [f"{iid} = {value_of(flow, iid)}"]
    ri = flow.graph.rule_instances.get(iid)
    if ri is not None:
        out.append(f"  via {ri.rule_id}: {ri.equation}")
    for s in flow.graph.pred()[iid][:limit]:
        out.append(f"  <- {s} = {value_of(flow, s)}   [{relation(flow, s, iid)}]")
    return out


def tree_lines(flow: prof.FlowProgram) -> list[str]:
    """Indented AST with each node's derived attribute values attached (attribute-attached AST)."""
    lines: list[str] = []

    def walk(n: am.FlowNode, depth: int) -> None:
        lines.append(f"{'  ' * depth}{flow.tree.label(n.node_id)}")
        for iid in node_instances(flow, n.node_id):
            attr = flow.graph.instances[iid].attr
            if attr in ("env_in", "env_out", "inner_env"):
                continue
            lines.append(f"{'  ' * (depth + 1)}. {attr} = {value_of(flow, iid)}")
        for _, c in n.children:
            walk(c, depth + 1)

    walk(flow.tree.root, 0)
    return lines


def attribute_rows(flow: prof.FlowProgram, node_id: str | None = None) -> list[dict]:
    rows = []
    for iid, inst in flow.graph.instances.items():
        if node_id is not None and inst.node_id != node_id:
            continue
        rows.append({"Instance": iid, "Attribute": inst.attr, "Direction": inst.direction, "Status": status_of(flow, iid), "Value": value_of(flow, iid), "Rule": inst.rule_id})
    return rows


def edge_rows(flow: prof.FlowProgram) -> list[dict]:
    return [{"Source": e.source, "Target": e.target, "Rule": e.rule_id, "Flow": relation(flow, e.source, e.target), "Reason": e.reason} for e in flow.graph.edges]


def rule_rows(flow: prof.FlowProgram) -> list[dict]:
    g = flow.graph
    counts: dict[str, int] = {}
    for inst in g.instances.values():
        counts[inst.rule_id] = counts.get(inst.rule_id, 0) + 1
    out = []
    for r in flow.ruleset.rules:
        d = am.CATALOG.get(r.target.attr)
        out.append({"Rule": r.rule_id, "Equation": r.equation(), "Direction": d.direction if d else "?", "Instances": counts.get(r.rule_id, 0)})
    return out


def use_instances(flow: prof.FlowProgram, attr: str) -> list[str]:
    return [i for i, inst in flow.graph.instances.items() if inst.attr == attr]
