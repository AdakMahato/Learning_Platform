"""Arc 8 repair and rule-building helpers (Parts 33, 89, 90, 115-119).

Arc 7 repaired the PROGRAM. Arc 8 repairs the INFORMATION-FLOW MACHINERY: the
rule set and the dependency graph. As in Arc 7, a repair is never "the learner
picked the expected string" - the edit is applied to a copy of the real rule
set / graph, the REAL engine re-runs, and success is decided from the result:

    rule repair   -> evaluation completes, acyclic, and the facts agree with
                     Arc 7 (the cross-check) on the program
    graph repair  -> the drafted graph evaluates completely and to the same
                     values as the rule-derived graph

Rule BUILDING (Mission 8.6): the learner assembles a rule from structured
choices (target, operation, inputs). It is accepted when it validates AND
behaves like the canonical rule on a set of probe programs (so COPY and
KEEP_ENV, which mean the same thing for an environment, are both fine) - not
when it is textually identical to one stored answer.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribution_class_model as ac
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as fx
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_semantic_crosscheck as xc
from components.compiler_construction.cc_arc8_attribute_model import CATALOG, SCHEMA, LIST_ROLES

MAX_EDIT_OPTIONS = 40

# ---------------------------------------------------------------------------
# rule repair: bounded, deterministic edit menu
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RuleEdit:
    edit_id: str
    rule_id: str
    arg_index: int
    new_ref: rm.Ref | None
    label: str
    const: str | None = None        # when set, the edit REPLACES the whole expression with CONST(const)


def _roles_for(kind: str, guard: str) -> list[str]:
    roles = ["self"] + list(SCHEMA.role_order(kind))
    if kind in SCHEMA.list_kinds:
        roles += [r for r in LIST_ROLES]
    return roles


def enumerate_rule_edits(ruleset: rm.RuleSet, focus_rule_ids: list[str] | tuple[str, ...]) -> tuple[RuleEdit, ...]:
    """Every single-input substitution, in the focus rules, that still VALIDATES.
    The menu never reveals which edit is right - only which are well-formed."""
    edits: list[RuleEdit] = []
    for rid in focus_rule_ids:
        rule = ruleset.by_id(rid)
        if rule is None:
            continue
        for i, arg in enumerate(rule.expr.args):
            if not isinstance(arg, rm.Ref):
                continue
            for role in _roles_for(rule.kind, rule.guard):
                for attr in CATALOG.names():
                    cand = rm.Ref(role, attr)
                    if cand == arg:
                        continue
                    args = list(rule.expr.args)
                    args[i] = cand
                    trial = rm.RuleDefinition(rule.rule_id, rule.kind, rule.target, rm.Expr(rule.expr.op, tuple(args)), rule.note, rule.guard, rule.root_only)
                    if rm.validate_rule(trial):
                        continue
                    edits.append(RuleEdit(f"RE{len(edits) + 1}", rid, i, cand,
                                          f"{rid}: take input {i + 1} from `{cand.text()}` (currently `{arg.text()}`)"))
                    if len(edits) >= MAX_EDIT_OPTIONS:
                        return tuple(edits)
    return tuple(_with_const_edits(ruleset, focus_rule_ids, edits)[:MAX_EDIT_OPTIONS + 8])


def _with_const_edits(ruleset: rm.RuleSet, focus_rule_ids, edits: list[RuleEdit]) -> list[RuleEdit]:
    """For constant-like rules (CONST / COPY) also offer 'define it as the constant K' edits whose
    constant fits the target's domain - the way a wrong context rule is replaced by a fixed value."""
    for rid in focus_rule_ids:
        rule = ruleset.by_id(rid)
        if rule is None or rule.expr.op not in ("CONST", "COPY"):
            continue
        tdef = CATALOG.get(rule.target.attr)
        for name, dom in rm.CONST_DOMAIN.items():
            if tdef is not None and dom == tdef.domain and not (rule.expr.op == "CONST" and rule.expr.args[0].value == name):
                edits.append(RuleEdit(f"RE{len(edits) + 1}", rid, 0, None, f"{rid}: define `{rule.target.attr}` as the constant {name}", const=name))
    return edits


def apply_rule_edit(ruleset: rm.RuleSet, edit: RuleEdit) -> rm.RuleSet:
    rule = ruleset.by_id(edit.rule_id)
    if edit.const is not None:
        return ruleset.replace(rm.RuleDefinition(rule.rule_id, rule.kind, rule.target, rm.Expr("CONST", (rm.Const(edit.const),)), rule.note, rule.guard, rule.root_only))
    args = list(rule.expr.args)
    args[edit.arg_index] = edit.new_ref
    return ruleset.replace(rm.RuleDefinition(rule.rule_id, rule.kind, rule.target, rm.Expr(rule.expr.op, tuple(args)), rule.note, rule.guard, rule.root_only))


@dataclass(frozen=True)
class RuleRepairOutcome:
    complete: bool
    cycles: int
    blocked: int
    crosscheck_passed: bool
    diffs: int
    verified: bool            # the repair is genuine: complete, acyclic, and agreeing with Arc 7


def verify_rule_repair(source: str, ruleset: rm.RuleSet) -> RuleRepairOutcome:
    flow = prof.analyze_flow(source, ruleset)
    if not flow.analyzed:
        return RuleRepairOutcome(False, 0, 0, False, 0, False)
    r = flow.result
    xcr = xc.cross_check(source, flow)
    ok = r.complete and not r.cycles and xcr.applicable and xcr.passed
    return RuleRepairOutcome(r.complete, len(r.cycles), len(r.by_status(ev.BLOCKED)), xcr.passed, len(xcr.diffs), ok)


# ---------------------------------------------------------------------------
# graph repair (draft edges)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EdgeEdit:
    edit_id: str
    op: str                 # "add" | "remove"
    source: str
    target: str
    label: str


def enumerate_edge_edits(draft: dg.DependencyGraph, true_graph: dg.DependencyGraph, focus: set[str] | None = None) -> tuple[EdgeEdit, ...]:
    """Candidate edits: add each genuine-but-absent edge, remove each drafted-but-unjustified edge,
    plus plausible WRONG edits (reversed edges, unrelated pairs) so the menu gives nothing away."""
    want, have = true_graph.edge_pairs(), draft.edge_pairs()

    def inside(p):
        return focus is None or (p[0] in focus and p[1] in focus)

    edits: list[tuple[str, str, str]] = []
    for p in sorted((x for x in want - have if inside(x)), key=lambda x: (true_graph.order_key(x[1]), x[0])):
        edits.append(("add", *p))
    for p in sorted((x for x in have - want if inside(x)), key=lambda x: (draft.order_key(x[1]), x[0])):
        edits.append(("remove", *p))
    decoys = []
    for s, t in sorted(want & have, key=lambda x: (true_graph.order_key(x[1]), x[0])):
        if inside((t, s)) and (t, s) not in have:
            decoys.append(("add", t, s))
    ordered = sorted(draft.instances, key=draft.order_key)
    for a, b in zip(ordered, ordered[2:]):
        if inside((a, b)) and (a, b) not in have and (a, b) not in want and draft.instances[a].node_id != draft.instances[b].node_id:
            decoys.append(("add", a, b))
    for p in sorted(want & have, key=lambda x: (true_graph.order_key(x[1]), x[0])):
        if inside(p):
            decoys.append(("remove", *p))
    seen = set(edits)
    for d in decoys:
        if d not in seen and len(edits) < 28:
            seen.add(d)
            edits.append(d)
    out = []
    for n, (op, s, t) in enumerate(edits[:MAX_EDIT_OPTIONS], 1):
        out.append(EdgeEdit(f"GE{n}", op, s, t, f"{'Add' if op == 'add' else 'Remove'} the dependency {s} -> {t}"))
    return tuple(out)


def apply_edge_edit(graph: dg.DependencyGraph, edit: EdgeEdit) -> tuple[dg.DependencyGraph, list[rm.Problem]]:
    return dg.with_edge_added(graph, edit.source, edit.target) if edit.op == "add" else dg.with_edge_removed(graph, edit.source, edit.target)


def draft_outcome(source: str, draft_ops: tuple) -> tuple[bool, prof.FlowProgram]:
    """Does the drafted graph evaluate COMPLETELY to the same values as the rule-derived graph?"""
    canon = prof.analyze_flow(source)
    flow = prof.analyze_flow(source, draft=tuple(draft_ops))
    same = flow.analyzed and canon.analyzed and flow.result.complete and {k: ev.value_text(v) for k, v in flow.result.values.items()} == {k: ev.value_text(v) for k, v in canon.result.values.items()}
    return bool(same), flow


# ---------------------------------------------------------------------------
# rule building (structured)
# ---------------------------------------------------------------------------

PROBES: tuple[str, ...] = tuple(fx.source_of(p) for p in ("capstone", "shadowing", "assign_bad", "assign_ok", "source_order", "bad_condition", "duplicate", "unary", "if_else", "mixed",
                                                          "probe_ops", "left_sibling", "transfer_scope", "transfer_nested", "dep_small", "unknown_id"))


def build_rule(base: rm.RuleDefinition, op: str, args: tuple) -> rm.RuleDefinition:
    """A learner's rule for the SAME node kind / target as `base`, with the operation and inputs they chose."""
    return rm.RuleDefinition(base.rule_id, base.kind, base.target, rm.Expr(op, tuple(args)), "learner-built", base.guard, base.root_only)


@dataclass(frozen=True)
class BuildVerdict:
    valid: bool
    problems: tuple[rm.Problem, ...]
    behaves_like_canonical: bool
    first_difference: str = ""
    l_violation: str = ""


def judge_built_rule(candidate: rm.RuleDefinition, canonical_id: str) -> BuildVerdict:
    canon = rm.FORGELANG_RULES.by_id(canonical_id)
    problems = tuple(rm.validate_rule(candidate))
    if problems:
        return BuildVerdict(False, problems, False)
    trial = rm.FORGELANG_RULES.replace(candidate)
    for src in PROBES:
        a, b = prof.analyze_flow(src), prof.analyze_flow(src, trial)
        if not (a.analyzed and b.analyzed):
            continue
        va = {k: ev.value_text(v) for k, v in a.result.values.items()}
        vb = {k: ev.value_text(v) for k, v in b.result.values.items()}
        if va != vb or b.result.cycles or not b.result.complete:
            diff = next((k for k in sorted(set(va) | set(vb)) if va.get(k) != vb.get(k)), "(evaluation incomplete)")
            return BuildVerdict(True, (), False, diff)
    # Right values are not enough: a learner-built inherited rule must also keep the attribution L-attributed.
    if ac.classify(rm.FORGELANG_RULES).l_attributed:
        cl = ac.classify(trial)
        if not cl.l_attributed:
            v = next((x for x in cl.violations if x.rule_id == canonical_id), cl.violations[0] if cl.violations else None)
            return BuildVerdict(True, (), False, "", f"{v.source} ({v.code})" if v else "L-attribution")
    return BuildVerdict(True, (), True)
