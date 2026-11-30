"""Arc 8 staleness and dependency-aware invalidation (Parts 30/31/112).

A derived value is only as good as what it was derived from. If an upstream
RULE, the SOURCE, the LANGUAGE VERSION or the ATTRIBUTE CATALOG changes, every
value that (transitively) depends on it is STALE - not merely its direct
target. Stale values are never presented as current: they are marked, their
cause is recorded, and they are re-evaluated.

Derived results are keyed by
    (source fingerprint, language version, rule fingerprint, catalog version).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_rule_model as rm


def source_fingerprint(source: str) -> str:
    return hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]


def analysis_key(source: str, language_version: str, rules_fingerprint: str, catalog_version: str) -> tuple[str, str, str, str]:
    return (source_fingerprint(source), language_version, rules_fingerprint, catalog_version)


def is_current(stored_key: tuple, source: str, language_version: str, rules_fingerprint: str, catalog_version: str) -> bool:
    return tuple(stored_key) == analysis_key(source, language_version, rules_fingerprint, catalog_version)


def stale_closure(graph: dg.DependencyGraph, changed: set[str] | frozenset[str]) -> list[str]:
    """`changed` plus every transitive dependent, in deterministic order."""
    out: set[str] = set(i for i in changed if i in graph.instances)
    for c in list(out):
        out.update(graph.descendants(c))
    return sorted(out, key=graph.order_key)


@dataclass(frozen=True)
class ChangeImpact:
    changed_rules: tuple[str, ...]                 # rule ids added / removed / altered
    directly_changed: tuple[str, ...]              # instances defined by a changed rule
    stale: tuple[str, ...]                         # directly_changed + all transitive dependents
    causes: dict = field(default_factory=dict)     # stale instance -> nearest directly-changed instance it depends on


def changed_rule_ids(old: rm.RuleSet, new: rm.RuleSet) -> tuple[str, ...]:
    old_d = {r.rule_id: rm.rule_to_dict(r) for r in old.rules}
    new_d = {r.rule_id: rm.rule_to_dict(r) for r in new.rules}
    return tuple(sorted({i for i in set(old_d) | set(new_d) if old_d.get(i) != new_d.get(i)}))


def rule_change_impact(old_graph: dg.DependencyGraph, new_graph: dg.DependencyGraph, old: rm.RuleSet, new: rm.RuleSet) -> ChangeImpact:
    """Which instances become stale when `old` is replaced by `new`.
    Staleness follows edges of BOTH graphs: a dependent under the old rules is
    stale, and so is a dependent under the new rules."""
    changed = changed_rule_ids(old, new)
    direct = {i for g in (old_graph, new_graph) for i, inst in g.instances.items() if inst.rule_id in changed}
    merged = dg.DependencyGraph(new_graph.tree, {**old_graph.instances, **new_graph.instances}, {}, old_graph.edges + new_graph.edges)
    stale = stale_closure(merged, direct)
    direct_sorted = tuple(sorted(direct, key=merged.order_key))
    causes: dict[str, str] = {}
    for d in direct_sorted:
        for x in [d] + merged.descendants(d):
            causes.setdefault(x, d)
    return ChangeImpact(changed, direct_sorted, tuple(stale), causes)
