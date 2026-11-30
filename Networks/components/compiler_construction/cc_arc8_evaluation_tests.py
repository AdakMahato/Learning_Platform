"""Arc 8 evaluator tests: readiness, deterministic scheduling, MANY valid
orders, blocked vs cyclic, errors, trace, provenance, bounds.
Expected values are hand-authored from the Arc 8 specification (Part 107 cases).

Run via:
    python -m components.compiler_construction.cc_arc8_evaluation_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_profile as P
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("evaluation")


def is_topological(order, edges) -> bool:
    """Independent definition: every edge u -> v has u strictly before v."""
    pos = {x: i for i, x in enumerate(order)}
    return all(u in pos and v in pos and pos[u] < pos[v] for u, v in edges)


# ---- A. the spec's independent cases ----------------------------------------------------------------------------------------------------------
fa = P.analyze_flow("print(3 + 4);")
c.check("A (Case A): 3.type = int, 4.type = int, plus.type = int, and the operator check is VALID",
        (fa.value("N3.type"), fa.value("N4.type"), fa.value("N2.type"), fa.value("N2.check"), fa.value("N1.check")) == ("int", "int", "int", "VALID", "VALID"))
fb = P.analyze_flow("int x = 3;\nprint(x);")
c.check("B (Case B): the declaration's env_out contains x:int; the print's identifier resolves x and has type int",
        sf.env_lines(fb.value("N1.env_out")) == ["FS:global {x:int}"] and fb.value("N4.symbol").name == "x" and fb.value("N4.type") == "int" and fb.value("N1.check") == "VALID")
fc = P.analyze_flow("print(x);\nint x = 3;")
c.check("C (Case C): the first lookup is unresolved, the later declaration enters the environment AFTERWARDS",
        isinstance(fc.value("N2.symbol"), sf.UnknownReference) and fc.value("N2.type") == "UNKNOWN" and sf.env_lines(fc.value("N0.env_out")) == ["FS:global {x:int}"]
        and sf.env_lines(fc.value("N3.env_in")) == ["FS:global {}"] and fc.value("N1.check") == "UNKNOWN")
fd = P.analyze_flow("int x = 1;\n{\n    int x = 2;\n    print(x);\n}\nprint(x);")
uses = [i for i in fd.instance_ids() if i.endswith(".symbol") and fd.tree.nodes[i.rsplit(".", 1)[0]].kind == "Identifier"]
c.check("D (Case D): the inner and outer uses resolve to DIFFERENT declaration nodes (N4 inner, N1 outer)", [fd.value(i).declaration_node_id for i in uses] == ["N4", "N1"])
fe = P.analyze_flow("int x = 3;\nx = 4;")
c.check("E (Case E): rhs.expected_type = int (taken from the LEFT sibling's type) and the assignment is VALID",
        fe.value("N4.expected_type") == "int" and fe.value("N3.lhs.type") == "int" and fe.value("N3.check") == "VALID")
ff = P.analyze_flow("bool x = true;\nx = 3;")
c.check("F (Case F): rhs.expected_type = bool, rhs.type = int, assignment.check = INVALID; expected_type did NOT change the literal's own type",
        (ff.value("N4.expected_type"), ff.value("N4.type"), ff.value("N3.check")) == ("bool", "int", "INVALID"))
fg = P.analyze_flow("if (3) {\n    print(1);\n}")
c.check("G (Case G): condition.expected_type = bool, condition.type = int, the if's check = INVALID",
        (fg.value("N2.expected_type"), fg.value("N2.type"), fg.value("N1.check")) == ("bool", "int", "INVALID"))
c.check("A-status: every one of these evaluations completed (no blocked or cyclic instance)", all(f.result.complete for f in (fa, fb, fc, fd, fe, ff, fg)))

# ---- B. readiness and scheduling ------------------------------------------------------------------------------------------------------------------
g = fa.graph
c.check("B1: initially READY are exactly the instances with no dependency (the root environment and the two literal types)",
        ev.ready_now(g, set()) == ["N0.env_in", "N3.type", "N4.type"])
c.check("B2: once N3.type and N4.type are done, N2.type and N2.check become READY (their only dependencies)", {"N2.type", "N2.check"} <= set(ev.ready_now(g, {"N3.type", "N4.type"})))
c.check("B3: the default schedule lists every instance once and respects every edge (independent topological check)",
        set(fa.result.order) == set(g.instances) and len(fa.result.order) == len(g.instances) and is_topological(fa.result.order, g.edge_pairs()))
c.check("B4: the default schedule is deterministic across runs", ev.evaluate(g).order == fa.result.order == P.analyze_flow("print(3 + 4);").result.order)
alt, left = ev.topological_order(g, key=lambda i: tuple(-ord(ch) for ch in i))
c.check("B5: a DIFFERENT tie-break gives a DIFFERENT order that is also a valid topological order (there is no single right answer)",
        alt != list(fa.result.order) and is_topological(alt, g.edge_pairs()) and left == [])
swapped = list(fa.result.order)
i3, i4 = swapped.index("N3.type"), swapped.index("N4.type")
swapped[i3], swapped[i4] = swapped[i4], swapped[i3]
c.check("B6: swapping two INDEPENDENT instances (N3.type / N4.type) still yields a valid order, accepted by validate_order", is_topological(swapped, g.edge_pairs()) and ev.validate_order(g, swapped).valid)
c.check("B7: validate_order accepts the default schedule and the alternative one", ev.validate_order(g, list(fa.result.order)).valid and ev.validate_order(g, alt).valid)

# ---- C. order validation gives structured problems ------------------------------------------------------------------------------------------------
base = list(fa.result.order)
bad = list(base)
bad.remove("N2.type")
bad.insert(bad.index("N3.type"), "N2.type")
rep = ev.validate_order(g, bad)
c.check("C1: scheduling a dependent BEFORE its dependency is rejected as a PRECEDENCE violation naming the edge", not rep.valid and rep.problems[0].kind == "PRECEDENCE" and ("N3.type", "N2.type") in rep.problems[0].detail)
rep = ev.validate_order(g, base[:-2])
c.check("C2: omitting required instances is rejected as MISSING (and lists what is missing)", not rep.valid and rep.problems[0].kind == "MISSING" and set(rep.problems[0].detail) == set(base[-2:]))
rep = ev.validate_order(g, base + [base[0]])
c.check("C3: listing an instance twice is rejected as DUPLICATE", not rep.valid and any(p.kind == "DUPLICATE" for p in rep.problems))
rep = ev.validate_order(g, base + ["N99.type"])
c.check("C4: an item that is not an attribute instance is rejected as UNKNOWN_INSTANCE", not rep.valid and any(p.kind == "UNKNOWN_INSTANCE" for p in rep.problems))
cyc = P.analyze_flow("int x = 3;\nprint(x);", F.broken_cycle())
c.check("C5: no order can be valid for a cyclic graph (CYCLE is reported)", any(p.kind == "CYCLE" for p in ev.validate_order(cyc.graph, list(cyc.graph.instances)).problems))
rev = list(reversed(base))
c.check("C6: the fully reversed order violates precedence", not ev.validate_order(g, rev).valid)
sub = {"N3.type", "N4.type", "N2.type"}
c.check("C7: a FOCUSED subgraph can be scheduled on its own: any order of {N3.type, N4.type} before N2.type is valid, N2.type first is not",
        ev.validate_order(g, ["N4.type", "N3.type", "N2.type"], sub).valid and ev.validate_order(g, ["N3.type", "N4.type", "N2.type"], sub).valid
        and not ev.validate_order(g, ["N2.type", "N3.type", "N4.type"], sub).valid)

# ---- D. BLOCKED (missing dependency) is not CYCLIC -------------------------------------------------------------------------------------------------
drafted = P.analyze_flow("print(3 + 4);", draft=(("remove", "N4.type", "N2.type"),))
r = drafted.result
c.check("D1: with the edge N4.type -> N2.type REMOVED from the graph, N2.type is scheduled too early and is BLOCKED; so is everything that needs it (N1.check)",
        set(r.by_status(ev.BLOCKED)) == {"N2.type", "N1.check"}, str(r.by_status(ev.BLOCKED)))
c.check("D2: the blocked instance says WHY (its input was unavailable because the ordering edge is missing) - and it is NOT a cycle", "missing" in r.detail["N2.type"] and r.cycles == ())
c.check("D3: attributes that did not need the missing edge are still evaluated", r.status["N2.check"] == ev.EVALUATED and r.status["N4.type"] == ev.EVALUATED and not r.complete)
c.check("D4: a blocked instance has NO value (nothing is fabricated)", "N2.type" not in r.values)
r2 = cyc.result
c.check("D5: the cyclic graph has a cycle report, its members are BLOCKED with the cycle reason, and dependents wait on it",
        len(r2.cycles) == 1 and all(r2.status[m] == ev.BLOCKED and "cycle" in r2.detail[m] for m in r2.cycles[0].members) and not r2.complete)
c.check("D6: instances that never touch the cycle still evaluate", r2.status["N0.env_in"] == ev.EVALUATED and r2.status["N4.symbol"] == ev.EVALUATED and r2.status["N1.check"] == ev.BLOCKED)
c.check("D7: a cycle produces a CYCLE_DETECTED trace event naming the path", any(e.kind == ev.EV_CYCLE and "->" in e.detail for e in r2.trace))
c.check("D8: BLOCKED (no cycle) and CYCLIC are distinguishable in the result: blocked has empty cycles, cyclic has cycle members",
        (not r.cycles and r.by_status(ev.BLOCKED)) and (r2.cycles and set(r2.cycles[0].members) <= set(r2.by_status(ev.BLOCKED))))

# ---- E. rule-execution errors are modeled -----------------------------------------------------------------------------------------------------------------
bad_rule = rm.RuleDefinition("R_DECL_ENV_OUT", "Declaration", rm.Ref("self", "env_out"), rm.Expr("DECLARE", (rm.Ref("initializer", "expected_type"), rm.Ref("self", "symbol"))), "broken")
fe2 = P.analyze_flow("int x = 3;\nprint(x);", rm.FORGELANG_RULES.replace(bad_rule))
c.check("E1: feeding a TYPE where an environment is required gives status ERROR for that instance (not an exception)", fe2.result.status["N1.env_out"] == ev.ERROR and "environment" in fe2.result.detail["N1.env_out"])
c.check("E2: what depends on an ERROR instance is BLOCKED, never given a guessed value", fe2.result.status["N3.env_in"] == ev.BLOCKED and "N3.env_in" not in fe2.result.values)
c.check("E3: the validator had already flagged that rule (DOMAIN_MISMATCH) - errors are caught before execution when they can be",
        any(p.code == "DOMAIN_MISMATCH" for p in rm.validate_rule(bad_rule)))

# ---- F. trace and provenance -----------------------------------------------------------------------------------------------------------------------------
tr = fa.result.trace
kinds = {e.kind for e in tr}
c.check("F1: the trace uses READY / EVALUATE_STARTED / VALUE_ASSIGNED events, each with an index, in order", {"READY", "EVALUATE_STARTED", "VALUE_ASSIGNED"} <= kinds and [e.index for e in tr] == list(range(len(tr))))
assigned = [e.instance for e in tr if e.kind == ev.EV_ASSIGN]
c.check("F2: VALUE_ASSIGNED events follow the evaluation order exactly and each names its rule", assigned == list(fa.result.order) and all(e.rule_id for e in tr if e.kind == ev.EV_ASSIGN))
c.check("F3: a dependency is always assigned before its dependent in the trace", all(assigned.index(u) < assigned.index(v) for u, v in g.edge_pairs()))
p = fa.result.provenance["N2.type"]
c.check("F4: provenance answers 'where did this value come from' - rule, equation, and the exact inputs",
        p.rule_id == "R_BIN_TYPE" and p.equation == "Binary.type = TYPE_RULE(operator, left.type, right.type)"
        and [(i[0], i[1], i[2]) for i in p.inputs] == [("operator", "intrinsic", "+"), ("left.type", "N3.type", "int"), ("right.type", "N4.type", "int")])
c.check("F5: the explanation text states the value, the rule and its inputs", "N2.type = int" in p.explain("int") and "R_BIN_TYPE" in p.explain("int") and "left.type" in p.explain("int"))
c.check("F6: traces are reproducible: identical inputs give an identical trace", ev.evaluate(g).trace == fa.result.trace)
small = ev.evaluate(g, max_events=5)
c.check("F7: the trace is bounded; overflow is reported rather than stored", len(small.trace) == 5 and small.trace_truncated and small.complete)

# ---- G. queue view -----------------------------------------------------------------------------------------------------------------------------------------------
q0 = ev.queue_state(g, fa.result, 0)
c.check("G1: at step 0 nothing is evaluated; the no-dependency instances are READY, all others WAITING", q0["EVALUATED"] == [] and q0["READY"] == ["N0.env_in", "N3.type", "N4.type"] and len(q0["WAITING"]) == len(g.instances) - 3)
qn = ev.queue_state(g, fa.result, len(fa.result.order))
c.check("G2: at the last step everything is EVALUATED", len(qn["EVALUATED"]) == len(g.instances) and not qn["READY"] and not qn["WAITING"] and not qn["BLOCKED"])
qs = ev.queue_state(g, fa.result, 3, stale={"N2.type"})
c.check("G3: stale instances are shown as STALE regardless of other state", qs["STALE"] == ["N2.type"] and "N2.type" not in qs["READY"])
qb = ev.queue_state(drafted.graph, drafted.result, len(drafted.result.order))
c.check("G4: a blocked instance appears in the BLOCKED bucket", "N2.type" in qb["BLOCKED"])
c.check("G5: every partition is disjoint and covers all instances at every step",
        all(sorted(sum(ev.queue_state(g, fa.result, k).values(), [])) == sorted(g.instances) for k in range(len(g.instances) + 1)))

# ---- TIE-BREAK INDEPENDENCE: the final classification belongs to the GRAPH, not to the tie-break strategy -------------------------------------------
import itertools as _it
from components.compiler_construction import cc_arc8_fixtures as _F
from components.compiler_construction import cc_arc8_profile as _P

_strategies = {
    "default": None,
    "reversed-position": lambda g: (lambda i: (-g.order_key(i)[0], g.order_key(i)[1], i)),
    "attribute-first": lambda g: (lambda i: (g.order_key(i)[1], g.order_key(i)[0], i)),
    "by-id": lambda g: (lambda i: (i,)),
}


def _classification(graph, key):
    r = ev.evaluate(graph, key=key)
    return (frozenset(r.by_status(ev.EVALUATED)), frozenset(r.by_status(ev.BLOCKED)), frozenset(m for cy in r.cycles for m in cy.members)), r


def _same_across_strategies(graph):
    outs = {n: _classification(graph, f(graph) if f else None) for n, f in _strategies.items()}
    base_cls, base_r = outs["default"]
    same_cls = all(o[0] == base_cls for o in outs.values())
    same_vals = all({k: ev.value_text(v) for k, v in o[1].values.items()} == {k: ev.value_text(v) for k, v in base_r.values.items()} for o in outs.values())
    return same_cls and same_vals


ok_all, bad_progs = True, []
for pr in _F.ALL_PROGRAMS:
    f = _P.analyze_flow(pr.source)
    if f.analyzed and not _same_across_strategies(f.graph):
        bad_progs.append(pr.program_id)
c.check("T1: every Arc 8 program: four different valid tie-break strategies give the SAME evaluated / blocked / cyclic sets and the same values", not bad_progs, str(bad_progs))
bad_b = []
for name, fn in _F.BROKEN_RULESETS.items():
    f = _P.analyze_flow(_F.CAPSTONE, fn())
    if f.analyzed and not _same_across_strategies(f.graph):
        bad_b.append(name)
c.check("T2: damaged rule sets (including the CYCLIC one): the classification is the same under every tie-break strategy", not bad_b, str(bad_b))
plus = _P.analyze_flow("print(3 + 4);")
drops = [(a, b) for a, b in sorted(plus.graph.edge_pairs())]
bad_d = []
for a, b in drops:
    g, _ = dg.with_edge_removed(plus.graph, a, b)
    if not _same_across_strategies(g):
        bad_d.append((a, b))
c.check("T3: EVERY single missing-edge variant of print(3 + 4) classifies identically under every strategy (a missing edge blocks its dependent regardless of schedule)", not bad_d, str(bad_d[:3]))
g_missing, _ = dg.with_edge_removed(plus.graph, "N4.type", "N2.type")
cls_missing, r_missing = _classification(g_missing, None)
c.check("T4: the missing-edge variant is BLOCKED, NOT cyclic, under the default and the reversed strategy", cls_missing[1] == frozenset({"N2.type", "N1.check"}) and cls_missing[2] == frozenset()
        and _classification(g_missing, _strategies["reversed-position"](g_missing))[0] == cls_missing)
c.check("T5: the blocked instance explains the MISSING EDGE (not an ordering accident)", "missing the dependency edge N4.type -> N2.type" in r_missing.detail["N2.type"])
g_cyc, _ = dg.with_edge_added(plus.graph, "N2.type", "N4.type")
c.check("T6: a cycle is classified as cyclic (members blocked) under every strategy, and is never reported as a missing edge", _same_across_strategies(g_cyc) and _classification(g_cyc, None)[0][2] >= {"N2.type", "N4.type"})
c.check("T7: the trace ORDER may differ between strategies (they are genuinely different schedules) while the classification does not",
        ev.evaluate(plus.graph).order != ev.evaluate(plus.graph, key=_strategies["reversed-position"](plus.graph)).order)

c.finish()
