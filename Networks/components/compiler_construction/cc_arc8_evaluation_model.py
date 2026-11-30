"""Arc 8's ONE authoritative attribute evaluator (Parts 25-29, 109-111).

    graph (rules x tree)  ->  readiness  ->  deterministic topological schedule
        ->  evaluation of each attribute instance by its rule  ->  trace + provenance

Design points the learner is meant to discover:

  * A semantic RULE says WHAT depends on WHAT; the schedule decides WHEN.
    Many topological orders are valid. The engine uses ONE deterministic
    tie-break for its own default order (source position, attribute priority,
    id - an implementation choice), but `validate_order` accepts ANY order
    that respects every edge.
  * BLOCKED (a required input is unavailable - e.g. a dependency edge is
    missing from the graph so the instance ran too early) is not the same as
    CYCLIC (no topological order exists for a component).
  * Nothing here executes learner code: rules are interpreted by
    `cc_arc8_rule_model.eval_expr`.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Any

from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_scope_flow_model as sf

UNSET, READY, EVALUATING, EVALUATED, BLOCKED, STALE, ERROR = "UNSET", "READY", "EVALUATING", "EVALUATED", "BLOCKED", "STALE", "ERROR"
STATUSES = (UNSET, READY, EVALUATING, EVALUATED, BLOCKED, STALE, ERROR)

MAX_EVENTS = 1000

# trace event kinds
EV_READY, EV_START, EV_ASSIGN, EV_BLOCKED, EV_CYCLE = "READY", "EVALUATE_STARTED", "VALUE_ASSIGNED", "BLOCKED", "CYCLE_DETECTED"
EV_STALE, EV_INVALIDATED, EV_RECOMPUTED, EV_REPAIRED = "STALE", "INVALIDATED", "RECOMPUTED", "RULE_REPAIRED"
EV_XSTART, EV_XPASS, EV_XFAIL = "CROSSCHECK_STARTED", "CROSSCHECK_PASSED", "CROSSCHECK_FAILED"

_MISSING = object()


def value_text(v: Any) -> str:
    if v is None:
        return "(unset)"
    if isinstance(v, sf.Env):
        return sf.env_summary(v)
    if isinstance(v, (sf.FlowSymbol, sf.UnknownReference)):
        return v.label()
    return str(v)


@dataclass(frozen=True)
class TraceEvent:
    index: int
    kind: str
    instance: str | None
    detail: str
    rule_id: str | None = None


@dataclass(frozen=True)
class Provenance:
    instance: str
    rule_id: str
    equation: str
    inputs: tuple[tuple[str, str, str], ...]      # (ref text, source instance or "intrinsic", value text)

    def explain(self, value: Any) -> str:
        lines = [f"{self.instance} = {value_text(value)}", f"via {self.rule_id}: {self.equation}", "because:"]
        lines += [f"  {ref} ({src}) = {val}" for ref, src, val in self.inputs]
        return "\n".join(lines)


@dataclass
class EvalResult:
    graph: dg.DependencyGraph
    order: tuple[str, ...] = ()
    values: dict = field(default_factory=dict)
    status: dict = field(default_factory=dict)
    detail: dict = field(default_factory=dict)            # instance -> reason text for BLOCKED / ERROR
    trace: tuple[TraceEvent, ...] = ()
    trace_truncated: bool = False
    cycles: tuple[dg.CycleReport, ...] = ()
    provenance: dict = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        return all(s == EVALUATED for s in self.status.values())

    def by_status(self, status: str) -> list[str]:
        return [i for i, s in self.status.items() if s == status]

    def get(self, iid: str) -> Any:
        return self.values.get(iid)


class _Trace:
    def __init__(self, limit: int = MAX_EVENTS):
        self.events: list[TraceEvent] = []
        self.limit = limit
        self.truncated = False

    def add(self, kind: str, instance: str | None, detail: str, rule_id: str | None = None) -> None:
        if len(self.events) >= self.limit:
            self.truncated = True
            return
        self.events.append(TraceEvent(len(self.events), kind, instance, detail, rule_id))


# ---------------------------------------------------------------------------
# scheduling
# ---------------------------------------------------------------------------


def topological_order(graph: dg.DependencyGraph, key=None, universe=None) -> tuple[list[str], list[str]]:
    """Kahn's algorithm with a deterministic tie-break. Returns (order, unscheduled).
    `unscheduled` is non-empty exactly when a cycle (or something waiting on one) exists."""
    key = key or graph.order_key
    nodes = [i for i in graph.instances if universe is None or i in universe]
    nset = set(nodes)
    indeg = {i: 0 for i in nodes}
    succ: dict[str, list[str]] = {i: [] for i in nodes}
    for e in graph.edges:
        if e.source in nset and e.target in nset:
            indeg[e.target] += 1
            succ[e.source].append(e.target)
    heap = [(key(i), i) for i in nodes if indeg[i] == 0]
    heapq.heapify(heap)
    order: list[str] = []
    while heap:
        _, u = heapq.heappop(heap)
        order.append(u)
        for w in succ[u]:
            indeg[w] -= 1
            if indeg[w] == 0:
                heapq.heappush(heap, (key(w), w))
    return order, [i for i in nodes if i not in set(order)]


def ready_now(graph: dg.DependencyGraph, done: set[str] | frozenset[str]) -> list[str]:
    """Instances not yet done whose every dependency is done (source order)."""
    pred = graph.pred()
    return sorted((i for i in graph.instances if i not in done and all(p in done for p in pred[i])), key=graph.order_key)


@dataclass(frozen=True)
class OrderProblem:
    kind: str            # UNKNOWN_INSTANCE | DUPLICATE | MISSING | PRECEDENCE | CYCLE
    message: str
    detail: tuple = ()


@dataclass(frozen=True)
class OrderReport:
    valid: bool
    problems: tuple[OrderProblem, ...]


def validate_order(graph: dg.DependencyGraph, order: list[str], universe=None) -> OrderReport:
    """A valid schedule lists every schedulable instance exactly once and, for
    every edge u -> v, lists u BEFORE v. ANY such order is valid - there is
    no single 'right' answer."""
    probs: list[OrderProblem] = []
    uni = set(universe) if universe is not None else set(graph.instances)
    unknown = [i for i in order if i not in graph.instances]
    if unknown:
        probs.append(OrderProblem("UNKNOWN_INSTANCE", f"{len(unknown)} listed item(s) are not attribute instances of this graph.", tuple(unknown)))
    seen, dup = set(), []
    for i in order:
        if i in seen:
            dup.append(i)
        seen.add(i)
    if dup:
        probs.append(OrderProblem("DUPLICATE", f"{len(set(dup))} instance(s) are scheduled more than once.", tuple(sorted(set(dup)))))
    sub = dg.DependencyGraph(graph.tree, {i: a for i, a in graph.instances.items() if i in uni}, graph.rule_instances,
                             tuple(e for e in graph.edges if e.source in uni and e.target in uni))
    cyc = dg.strongly_connected(sub)
    if cyc:
        probs.append(OrderProblem("CYCLE", "A component of this graph is cyclic, so no complete topological schedule exists.", tuple(i for c in cyc for i in c)))
    missing = sorted((i for i in uni if i not in seen), key=graph.order_key)
    if missing:
        probs.append(OrderProblem("MISSING", f"{len(missing)} required instance(s) are not scheduled.", tuple(missing)))
    pos = {}
    for n, i in enumerate(order):
        pos.setdefault(i, n)
    bad = [(e.source, e.target) for e in sub.edges if e.source in pos and e.target in pos and pos[e.source] > pos[e.target]]
    if bad:
        probs.append(OrderProblem("PRECEDENCE", f"{len(bad)} dependency edge(s) are violated: a dependent is scheduled before something it depends on.", tuple(bad)))
    return OrderReport(not probs, tuple(probs))


# ---------------------------------------------------------------------------
# evaluation
# ---------------------------------------------------------------------------


def evaluate(graph: dg.DependencyGraph, max_events: int = MAX_EVENTS, key=None) -> EvalResult:
    """Evaluate every instance. A rule may read ONLY inputs that are declared as dependency edges of the graph:
    an input with no edge is UNAVAILABLE no matter where the scheduler happens to place it, so the final
    evaluated / blocked / cyclic classification is a property of the GRAPH, not of the tie-break `key`
    (the tie-break only chooses among valid orders and therefore only affects the trace's ordering)."""
    tr = _Trace(max_events)
    order, leftover = topological_order(graph, key)
    cycles = dg.cycle_reports(graph)
    values: dict[str, Any] = {}
    status: dict[str, str] = {i: UNSET for i in graph.instances}
    detail: dict[str, str] = {}
    prov: dict[str, Provenance] = {}
    pred = graph.pred()
    declared = {i: set(ps) for i, ps in pred.items()}

    done: set[str] = set()
    announced: set[str] = set()

    def announce_ready() -> None:
        for i in ready_now(graph, done):
            if i not in announced:
                announced.add(i)
                tr.add(EV_READY, i, "all dependencies are available", graph.rule_instances[i].rule_id if i in graph.rule_instances else None)

    announce_ready()
    for iid in order:
        ri = graph.rule_instances.get(iid)
        if iid not in announced:
            announced.add(iid)
            tr.add(EV_READY, iid, "all scheduled dependencies precede it")
        if ri is None:
            status[iid] = BLOCKED
            detail[iid] = "no rule defines this instance"
            tr.add(EV_BLOCKED, iid, detail[iid])
            done.add(iid)
            announce_ready()
            continue
        status[iid] = EVALUATING
        tr.add(EV_START, iid, ri.equation, ri.rule_id)
        binding: dict[rm.Ref, Any] = {}
        unavailable = None
        undeclared = False
        inputs_txt: list[tuple[str, str, str]] = []
        for b in ri.inputs:
            if b.kind == "intrinsic":
                binding[b.ref] = b.value
                inputs_txt.append((b.ref.text(), "intrinsic", value_text(b.value)))
            else:
                if b.instance_id in graph.instances and b.instance_id not in declared.get(iid, ()):
                    unavailable = b.instance_id
                    undeclared = True
                    break
                v = values.get(b.instance_id, _MISSING)
                if v is _MISSING:
                    unavailable = b.instance_id
                    break
                binding[b.ref] = v
                inputs_txt.append((b.ref.text(), b.instance_id, value_text(v)))
        if unavailable is not None:
            status[iid] = BLOCKED
            why = (f"the graph is missing the dependency edge {unavailable} -> {iid}, so nothing guarantees it is evaluated first"
                   if undeclared else detail_of_unavailable(unavailable, graph, status, detail))
            detail[iid] = f"input {unavailable} is unavailable ({why})"
            tr.add(EV_BLOCKED, iid, detail[iid], ri.rule_id)
        else:
            try:
                val = rm.eval_expr(ri.expr, lambda ref: binding[ref])
                values[iid] = val
                status[iid] = EVALUATED
                prov[iid] = Provenance(iid, ri.rule_id, ri.equation, tuple(inputs_txt))
                tr.add(EV_ASSIGN, iid, f"{iid} := {value_text(val)}", ri.rule_id)
            except rm.EvalError as e:
                status[iid] = ERROR
                detail[iid] = str(e)
                tr.add(EV_BLOCKED, iid, f"rule execution failed: {e}", ri.rule_id)
        done.add(iid)
        announce_ready()

    cyc_members = {m for c in cycles for m in c.members}
    for c in cycles:
        tr.add(EV_CYCLE, c.path[0], f"cycle: {c.text()}", c.rule_ids[0] if c.rule_ids else None)
    for iid in leftover:
        status[iid] = BLOCKED
        detail[iid] = "member of a dependency cycle" if iid in cyc_members else "waits on an instance that can never be evaluated"
    return EvalResult(graph, tuple(order), values, status, detail, tuple(tr.events), tr.truncated, cycles, prov)


def detail_of_unavailable(iid: str, graph: dg.DependencyGraph, status: dict, detail: dict) -> str:
    if iid not in graph.instances:
        return "no rule defines it"
    s = status.get(iid, UNSET)
    if s in (BLOCKED, ERROR):
        return f"it is itself {s}"
    return "it could not be evaluated"


# ---------------------------------------------------------------------------
# queue view (for the Evaluation Queue visual and stepping)
# ---------------------------------------------------------------------------


def queue_state(graph: dg.DependencyGraph, result: EvalResult, step: int, stale: set[str] | frozenset[str] = frozenset()) -> dict[str, list[str]]:
    """Partition all instances after the first `step` evaluations of `result.order`.
    READY: every dependency done. WAITING: some dependency not done yet.
    BLOCKED: attempted but an input was unavailable / in a cycle / can never run. STALE: given."""
    done = set(result.order[:step])
    unscheduled = {i for i in graph.instances if i not in set(result.order)}
    pred = graph.pred()
    out: dict[str, list[str]] = {"EVALUATED": [], "READY": [], "WAITING": [], "BLOCKED": [], "STALE": []}
    for i in sorted(graph.instances, key=graph.order_key):
        if i in stale:
            out["STALE"].append(i)
        elif i in done:
            out["EVALUATED" if result.status.get(i) == EVALUATED else "BLOCKED"].append(i)
        elif i in unscheduled:
            out["BLOCKED"].append(i)
        elif all(p in done for p in pred[i]):
            out["READY"].append(i)
        else:
            out["WAITING"].append(i)
    return out
