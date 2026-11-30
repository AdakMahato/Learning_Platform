"""The ForgeLang V1 attribution profile and Arc 8's single analysis entry point.

    source --(Arc 7 lexer/parser, frozen)--> V1 AST
           --(adapter)--> flow tree
           --(rules x tree)--> attribute instances + dependency graph
           --(evaluator)--> attribute values + trace + provenance

`analyze_flow` is the ONE function every mission, visual and Sandbox tool
calls. It consumes Arc 7's parser for syntax only; it never asks Arc 7's
semantic analyzer for a value (that is the job of
`cc_arc8_semantic_crosscheck`, which compares the two AFTERWARDS).

Results are pure and cached by (source, rule set, draft edits); a changed
source, rule or edge can therefore never return a stale result.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from components.compiler_construction import cc_arc7_language_v1 as lang
from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_invalidation_model as inv
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_scope_flow_model as sf

LANGUAGE_VERSION = lang.LANGUAGE_VERSION_V1
MAX_SOURCE_CHARS = 1500

ST_ANALYZED = "ANALYZED"
ST_NOT_ANALYZED = "NOT_ANALYZED"
ST_BOUNDS = "BOUNDS_EXCEEDED"
ST_RULES_INVALID = "RULESET_INVALID"

SEM_CLEAN = "ANALYSIS_COMPLETED_CLEAN"
SEM_ERRORS = "ANALYSIS_COMPLETED_WITH_ERRORS"
SEM_NOT = "NOT_ANALYZED"
SEM_INCOMPLETE = "EVALUATION_INCOMPLETE"


@dataclass
class FlowProgram:
    source: str
    status: str
    parser_status: str
    ruleset: rm.RuleSet
    key: tuple
    note: str = ""
    tree: am.FlowTree | None = None
    graph: dg.DependencyGraph | None = None
    result: ev.EvalResult | None = None
    problems: tuple = ()
    draft: tuple = ()
    parser: Any = None

    @property
    def analyzed(self) -> bool:
        return self.status == ST_ANALYZED and self.result is not None

    def value(self, iid: str) -> Any:
        return self.result.values.get(iid) if self.result else None

    def instance_ids(self) -> list[str]:
        return list(self.graph.instances) if self.graph else []


def draft_edges(ops: tuple) -> tuple:
    return tuple(ops)


@lru_cache(maxsize=256)
def _analyze(source: str, ruleset: rm.RuleSet, draft: tuple) -> FlowProgram:
    key = inv.analysis_key(source, LANGUAGE_VERSION, ruleset.fingerprint(am.CATALOG.version), am.CATALOG.version)
    if len(source) > MAX_SOURCE_CHARS:
        return FlowProgram(source, ST_BOUNDS, "NOT_PARSED", ruleset, key, f"source has {len(source)} characters; the bound is {MAX_SOURCE_CHARS}")
    parsed = lang.parse_v1(source)
    if not parsed.ok:
        return FlowProgram(source, ST_NOT_ANALYZED, parsed.parser_status, ruleset, key,
                           "the parser did not accept this source, so there is no syntax tree to attribute", parser=parsed)
    problems = tuple(rm.validate_ruleset(ruleset))
    if any(p.code in ("UNKNOWN_KIND", "UNKNOWN_OP", "BOUNDS", "TARGET_ATTR_UNKNOWN") for p in problems):
        return FlowProgram(source, ST_RULES_INVALID, parsed.parser_status, ruleset, key, "the rule set is structurally invalid", problems=problems, parser=parsed)
    tree = am.build_flow_tree(parsed.ast, source)
    try:
        graph = dg.instantiate(tree, ruleset)
        for op, a, b in draft:
            graph, errs = (dg.with_edge_added(graph, a, b) if op == "add" else dg.with_edge_removed(graph, a, b))
        result = ev.evaluate(graph)
    except dg.BoundsExceeded as e:
        return FlowProgram(source, ST_BOUNDS, parsed.parser_status, ruleset, key, str(e), tree=tree, problems=problems, parser=parsed)
    return FlowProgram(source, ST_ANALYZED, parsed.parser_status, ruleset, key, "", tree, graph, result, problems, draft, parsed)


def analyze_flow(source: str, ruleset: rm.RuleSet | None = None, draft: tuple = ()) -> FlowProgram:
    """The single Arc 8 entry point. `draft` is a tuple of ("add"|"remove", source, target) edge edits."""
    return _analyze(source, ruleset or rm.FORGELANG_RULES, tuple(draft))


# ---------------------------------------------------------------------------
# derived summaries (read from attribute VALUES only)
# ---------------------------------------------------------------------------


def declaration_symbols(flow: FlowProgram) -> list[sf.FlowSymbol]:
    out = []
    for iid, inst in flow.graph.instances.items():
        if inst.node_kind == "Declaration" and inst.attr == "symbol":
            v = flow.value(iid)
            if isinstance(v, sf.FlowSymbol):
                out.append(v)
    return out


def name_uses(flow: FlowProgram) -> list[tuple[str, str, Any]]:
    """(node id, name, resolved symbol-or-UnknownReference) for every Identifier/LHS occurrence, source order."""
    out = []
    for node in flow.tree.walk():
        if node.kind in ("Identifier", "LHS"):
            out.append((node.node_id, node.intrinsics["name"], flow.value(am.instance_id(node.node_id, "symbol"))))
    return out


def semantic_status(flow: FlowProgram) -> str:
    """Program-level verdict derived from attribute values: errors iff a duplicate declaration,
    an unresolved name, or an INVALID check exists. (A derived summary, not an attribute.)"""
    if not flow.analyzed:
        return SEM_NOT
    if not flow.result.complete:
        return SEM_INCOMPLETE
    dup = any(s.status == sf.DUPLICATE for s in declaration_symbols(flow))
    unresolved = any(isinstance(sym, sf.UnknownReference) for _, _, sym in name_uses(flow))
    bad = any(flow.value(i) == am.INVALID for i, inst in flow.graph.instances.items() if inst.attr == "check")
    return SEM_ERRORS if (dup or unresolved or bad) else SEM_CLEAN


def compact_summary(flow: FlowProgram) -> dict:
    """What persistence may store: counts and statuses, never the graph or trace."""
    if not flow.analyzed:
        return {"status": flow.status, "semantic_status": semantic_status(flow)}
    r = flow.result
    return {"status": flow.status, "semantic_status": semantic_status(flow), "instances": len(flow.graph.instances), "edges": len(flow.graph.edges),
            "rules": len(flow.ruleset.rules), "evaluated": len(r.by_status(ev.EVALUATED)), "blocked": len(r.by_status(ev.BLOCKED)),
            "cycles": len(r.cycles), "rule_fingerprint": flow.ruleset.fingerprint(am.CATALOG.version)}


# ---------------------------------------------------------------------------
# rule change -> staleness -> recomputation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChangeReport:
    impact: inv.ChangeImpact
    before: FlowProgram
    after: FlowProgram
    value_deltas: tuple[tuple[str, str, str], ...]        # (instance, old value text, new value text) where it changed


def recompute_after_rule_change(before: FlowProgram, new_ruleset: rm.RuleSet) -> ChangeReport:
    """Replace the rule set, mark everything downstream of the change STALE, then re-evaluate."""
    after = analyze_flow(before.source, new_ruleset)
    if not (before.analyzed and after.analyzed):
        impact = inv.ChangeImpact(inv.changed_rule_ids(before.ruleset, new_ruleset), (), ())
        return ChangeReport(impact, before, after, ())
    impact = inv.rule_change_impact(before.graph, after.graph, before.ruleset, new_ruleset)
    deltas = []
    def _k(i: str):
        g = after.graph if i in after.graph.instances else before.graph
        return g.order_key(i)

    for iid in sorted(set(before.result.values) | set(after.result.values), key=_k):
        a, b = before.result.values.get(iid), after.result.values.get(iid)
        if ev.value_text(a) != ev.value_text(b):
            deltas.append((iid, ev.value_text(a), ev.value_text(b)))
    return ChangeReport(impact, before, after, tuple(deltas))
