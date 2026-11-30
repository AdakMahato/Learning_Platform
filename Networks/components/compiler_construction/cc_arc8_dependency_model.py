"""Arc 8 attribute-instance dependency graph (Part 23).

Nodes are ATTRIBUTE INSTANCES (`N12.type`), not AST nodes. An edge points
from the DEPENDENCY SOURCE to the DEPENDENT TARGET: `N10.type -> N12.type`
means N12.type cannot be evaluated before N10.type.

The graph is DERIVED by instantiating a `RuleSet` over a `FlowTree`:

    rules x tree  ->  attribute instances + rule instances  ->  edges

Everything is deterministic and id-stable: instance ids are `<node id>.<attr>`,
edge ids are `<source>-><target>#<rule id>`, ordering keys use source position,
then a fixed attribute priority, then the id. There are no counters.

A graph can also be DRAFTED (learner adds/removes edges). Drafting never
touches the rule set: an edge removed from the draft is exactly the "missing
dependency" the evaluator then reports as BLOCKED.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction.cc_arc8_attribute_model import (
    CATALOG, SCHEMA, ATTRIBUTE_PRIORITY, LIST_ROLES, Catalog, Schema, FlowNode, FlowTree, INTRINSIC, instance_id, split_instance_id,
)

MAX_INSTANCES = 200
MAX_EDGES = 400


class BoundsExceeded(Exception):
    def __init__(self, what: str, got: int, limit: int):
        super().__init__(f"{what}: {got} exceeds the bound of {limit}")
        self.what, self.got, self.limit = what, got, limit


@dataclass(frozen=True)
class AttrInstance:
    instance_id: str
    node_id: str
    attr: str
    node_kind: str
    direction: str
    rule_id: str                      # the rule that DEFINES this instance


@dataclass(frozen=True)
class InputBinding:
    ref: rm.Ref
    kind: str                         # "instance" | "intrinsic"
    instance_id: str | None = None
    value: object = None


@dataclass(frozen=True)
class RuleInstance:
    rule_id: str
    node_id: str
    target: str
    inputs: tuple[InputBinding, ...]
    expr: rm.Expr
    equation: str

    @property
    def sources(self) -> tuple[str, ...]:
        seen: list[str] = []
        for b in self.inputs:
            if b.kind == "instance" and b.instance_id not in seen:
                seen.append(b.instance_id)
        return tuple(seen)


@dataclass(frozen=True)
class DepEdge:
    edge_id: str
    source: str
    target: str
    rule_id: str
    reason: str
    source_node: str
    target_node: str


@dataclass(frozen=True)
class MissingDependency:
    target: str
    wanted: str                        # e.g. "N7.type"
    rule_id: str


@dataclass(frozen=True)
class CycleReport:
    members: tuple[str, ...]          # the strongly connected component, sorted
    path: tuple[str, ...]             # one representative cycle, first == last
    edge_ids: tuple[str, ...]
    rule_ids: tuple[str, ...]

    def text(self) -> str:
        return " -> ".join(self.path)


@dataclass
class DependencyGraph:
    tree: FlowTree
    instances: dict = field(default_factory=dict)          # id -> AttrInstance, in deterministic order
    rule_instances: dict = field(default_factory=dict)     # target id -> RuleInstance
    edges: tuple = ()
    missing: tuple = ()
    conflicts: tuple = ()                                   # (target, kept rule, ignored rule)
    duplicates_ignored: int = 0
    drafted: bool = False

    def succ(self) -> dict[str, list[str]]:
        out = {i: [] for i in self.instances}
        for e in self.edges:
            if e.source in out and e.target in out:
                out[e.source].append(e.target)
        return out

    def pred(self) -> dict[str, list[str]]:
        out = {i: [] for i in self.instances}
        for e in self.edges:
            if e.source in out and e.target in out:
                out[e.target].append(e.source)
        return out

    def edge_pairs(self) -> frozenset[tuple[str, str]]:
        return frozenset((e.source, e.target) for e in self.edges)

    def ancestors(self, iid: str) -> list[str]:
        pred, seen, stack = self.pred(), set(), [iid]
        while stack:
            for p in pred.get(stack.pop(), []):
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        return sorted(seen, key=self.order_key)

    def descendants(self, iid: str) -> list[str]:
        succ, seen, stack = self.succ(), set(), [iid]
        while stack:
            for s in succ.get(stack.pop(), []):
                if s not in seen:
                    seen.add(s)
                    stack.append(s)
        return sorted(seen, key=self.order_key)

    def order_key(self, iid: str):
        """Deterministic tie-break (an IMPLEMENTATION choice, not a semantic requirement):
        source position, then node pre-order, then attribute priority, then id."""
        inst = self.instances.get(iid)
        if inst is None:
            return (10**9, 10**9, 10**9, iid)
        node = self.tree.nodes[inst.node_id]
        start = node.span[0] if node.span else 0
        nodes = list(self.tree.nodes)
        pos = nodes.index(inst.node_id)
        pri = ATTRIBUTE_PRIORITY.index(inst.attr) if inst.attr in ATTRIBUTE_PRIORITY else len(ATTRIBUTE_PRIORITY)
        return (pos, pri, start, iid)


# ---------------------------------------------------------------------------
# instantiation
# ---------------------------------------------------------------------------


def _resolve_role(node: FlowNode, role: str, bindings: dict) -> FlowNode | None:
    if role == "self":
        return node
    if role in LIST_ROLES:
        return bindings.get(role)
    return node.child(role)


def _list_bindings(node: FlowNode, guard: str):
    """Yield the role bindings of each instantiation of a list-shaped rule."""
    kids = [c for _, c in node.children]
    n = len(kids)
    if guard == "first":
        if n:
            yield {"first": kids[0]}
    elif guard == "next":
        for i in range(1, n):
            yield {"cur": kids[i], "prev": kids[i - 1]}
    elif guard == "last":
        if n:
            yield {"last": kids[-1]}
    elif guard == "empty":
        if n == 0:
            yield {}


def instantiate(tree: FlowTree, ruleset: rm.RuleSet, catalog: Catalog = CATALOG, schema: Schema = SCHEMA) -> DependencyGraph:
    """Rules x tree -> attribute instances, rule instances and dependency edges."""
    defs: dict[str, AttrInstance] = {}
    rinst: dict[str, RuleInstance] = {}
    conflicts: list[tuple[str, str, str]] = []
    pending: list[tuple[rm.RuleDefinition, FlowNode, dict]] = []

    for node in tree.walk():
        for rule in ruleset.for_kind(node.kind):
            if rule.guard == "has_else" and node.child("else") is None:
                continue
            if rule.guard in ("first", "next", "last", "empty"):
                combos = list(_list_bindings(node, rule.guard))
            else:
                combos = [{}]
            for b in combos:
                pending.append((rule, node, b))

    # pass 1: register every target instance (so pass 2 can see which sources exist)
    resolved: list[tuple[rm.RuleDefinition, FlowNode, dict, FlowNode]] = []
    for rule, node, b in pending:
        tnode = _resolve_role(node, rule.target.role, b)
        if tnode is None:
            continue
        adef = catalog.get(rule.target.attr)
        if adef is None:
            continue
        iid = instance_id(tnode.node_id, rule.target.attr)
        if iid in defs:
            conflicts.append((iid, defs[iid].rule_id, rule.rule_id))
            continue
        defs[iid] = AttrInstance(iid, tnode.node_id, rule.target.attr, tnode.kind, adef.direction, rule.rule_id)
        resolved.append((rule, node, b, tnode))

    missing: list[MissingDependency] = []
    for rule, node, b, tnode in resolved:
        iid = instance_id(tnode.node_id, rule.target.attr)
        inputs: list[rm.InputBinding] = []
        ok = True
        for a in rule.expr.args:
            if isinstance(a, rm.Const):
                continue
            snode = _resolve_role(node, a.role, b)
            if snode is None:
                ok = False
                break
            adef = catalog.get(a.attr)
            if adef is not None and adef.direction == INTRINSIC:
                inputs.append(InputBinding(a, "intrinsic", None, snode.intrinsics.get(a.attr)))
            else:
                sid = instance_id(snode.node_id, a.attr)
                inputs.append(InputBinding(a, "instance", sid, None))
                if sid not in defs:
                    missing.append(MissingDependency(iid, sid, rule.rule_id))
        if not ok:
            defs.pop(iid, None)
            continue
        rinst[iid] = RuleInstance(rule.rule_id, tnode.node_id, iid, tuple(inputs), rule.expr, rule.equation(catalog))

    if len(defs) > MAX_INSTANCES:
        raise BoundsExceeded("attribute instances", len(defs), MAX_INSTANCES)

    # deterministic ordering of instances
    nodes_order = {nid: i for i, nid in enumerate(tree.nodes)}

    def key(iid: str):
        inst = defs[iid]
        pri = ATTRIBUTE_PRIORITY.index(inst.attr) if inst.attr in ATTRIBUTE_PRIORITY else len(ATTRIBUTE_PRIORITY)
        return (nodes_order[inst.node_id], pri, iid)

    ordered = {iid: defs[iid] for iid in sorted(defs, key=key)}

    edges: list[DepEdge] = []
    seen: set[str] = set()
    dup = 0
    for iid in ordered:
        ri = rinst.get(iid)
        if ri is None:
            continue
        rule = ruleset.by_id(ri.rule_id)
        for sid in ri.sources:
            if sid not in ordered:
                continue
            eid = f"{sid}->{iid}#{ri.rule_id}"
            if eid in seen:
                dup += 1
                continue
            seen.add(eid)
            edges.append(DepEdge(eid, sid, iid, ri.rule_id, rule.note if rule and rule.note else f"{ri.rule_id} computes {iid} from {sid}.",
                                 ordered[sid].node_id, ordered[iid].node_id))
    if len(edges) > MAX_EDGES:
        raise BoundsExceeded("dependency edges", len(edges), MAX_EDGES)
    return DependencyGraph(tree, ordered, rinst, tuple(edges), tuple(missing), tuple(conflicts), dup)


# ---------------------------------------------------------------------------
# cycles (Tarjan SCC - deterministic)
# ---------------------------------------------------------------------------


def strongly_connected(graph: DependencyGraph) -> list[tuple[str, ...]]:
    """Every SCC that can block scheduling: size > 1, or a single node with a self-edge."""
    succ = graph.succ()
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on: set[str] = set()
    stack: list[str] = []
    out: list[tuple[str, ...]] = []
    counter = [0]

    def strong(v: str) -> None:
        # iterative Tarjan to stay safe on deep graphs
        work = [(v, iter(sorted(succ[v])))]
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        while work:
            node, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(succ[w]))))
                    advanced = True
                    break
                if w in on:
                    low[node] = min(low[node], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1 or node in succ[node]:
                    out.append(tuple(sorted(comp, key=graph.order_key)))

    for v in sorted(graph.instances, key=graph.order_key):
        if v not in index:
            strong(v)
    return sorted(out, key=lambda c: graph.order_key(c[0]))


def cycle_reports(graph: DependencyGraph) -> tuple[CycleReport, ...]:
    reports: list[CycleReport] = []
    edge_by_pair = {(e.source, e.target): e for e in graph.edges}
    succ = graph.succ()
    for comp in strongly_connected(graph):
        members = set(comp)
        start = comp[0]
        # shortest path start -> ... -> start inside the component (BFS, deterministic)
        parent: dict[str, str | None] = {start: None}
        queue = [start]
        end = None
        while queue and end is None:
            u = queue.pop(0)
            for w in sorted(succ[u], key=graph.order_key):
                if w not in members:
                    continue
                if w == start:
                    end = u
                    break
                if w not in parent:
                    parent[w] = u
                    queue.append(w)
        nodes = [end if end is not None else start]
        while nodes[-1] != start:
            nodes.append(parent[nodes[-1]])
        path = list(reversed(nodes)) + [start]
        pairs = list(zip(path, path[1:]))
        eids = tuple(edge_by_pair[p].edge_id for p in pairs if p in edge_by_pair)
        rids = tuple(dict.fromkeys(edge_by_pair[p].rule_id for p in pairs if p in edge_by_pair))
        reports.append(CycleReport(tuple(comp), tuple(path), eids, rids))
    return tuple(reports)


# ---------------------------------------------------------------------------
# drafting (learner / Sandbox): edges are edited on a COPY
# ---------------------------------------------------------------------------


def with_edge_added(graph: DependencyGraph, source: str, target: str, rule_id: str = "DRAFT") -> tuple[DependencyGraph, list[rm.Problem]]:
    probs: list[rm.Problem] = []
    if source not in graph.instances:
        probs.append(rm.Problem("EDGE_SOURCE_MISSING", f"`{source}` is not an attribute instance in this graph.", source))
    if target not in graph.instances:
        probs.append(rm.Problem("EDGE_TARGET_MISSING", f"`{target}` is not an attribute instance in this graph.", target))
    if probs:
        return graph, probs
    if (source, target) in graph.edge_pairs():
        return graph, [rm.Problem("EDGE_DUPLICATE", f"{source} -> {target} is already in the graph.", f"{source}->{target}")]
    if len(graph.edges) + 1 > MAX_EDGES:
        return graph, [rm.Problem("BOUNDS", f"adding an edge would exceed the bound of {MAX_EDGES}.")]
    e = DepEdge(f"{source}->{target}#{rule_id}", source, target, rule_id, "drafted by the learner", graph.instances[source].node_id, graph.instances[target].node_id)
    return DependencyGraph(graph.tree, graph.instances, graph.rule_instances, graph.edges + (e,), graph.missing, graph.conflicts, graph.duplicates_ignored, True), []


def with_edge_removed(graph: DependencyGraph, source: str, target: str) -> tuple[DependencyGraph, list[rm.Problem]]:
    keep = tuple(e for e in graph.edges if (e.source, e.target) != (source, target))
    if len(keep) == len(graph.edges):
        return graph, [rm.Problem("EDGE_ABSENT", f"{source} -> {target} is not an edge of this graph.", f"{source}->{target}")]
    return DependencyGraph(graph.tree, graph.instances, graph.rule_instances, keep, graph.missing, graph.conflicts, graph.duplicates_ignored, True), []


def edges_between(graph: DependencyGraph, subset: Iterable[str]) -> frozenset[tuple[str, str]]:
    s = set(subset)
    return frozenset(p for p in graph.edge_pairs() if p[0] in s and p[1] in s)
