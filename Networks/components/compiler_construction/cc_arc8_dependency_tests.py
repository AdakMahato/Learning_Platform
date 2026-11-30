"""Arc 8 dependency-graph tests. Expected instances/edges are HAND-AUTHORED from
the rules in the specification (Part 14), for a small program whose AST numbering
is known: `print(3 + 4);` = N0 Program, N0.body StmtList, N1 Print, N2 Binary(+),
N3 Integer 3, N4 Integer 4.

Run via:
    python -m components.compiler_construction.cc_arc8_dependency_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc7_language_v1 as L
from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("dependency graph")


def _bounds() -> bool:
    big = " ".join(f"int v{i} = {i};" for i in range(60))
    try:
        graph_of(big)
        return False
    except dg.BoundsExceeded as e:
        return e.what == "attribute instances" and e.limit == 200


def graph_of(src, rs=rm.FORGELANG_RULES):
    p = L.parse_v1(src)
    return dg.instantiate(am.build_flow_tree(p.ast, src), rs)


g = graph_of("print(3 + 4);")
HAND_INSTANCES = {"N0.env_in", "N0.scope", "N0.env_out", "N0.body.env_in", "N0.body.env_out", "N1.env_in", "N1.check", "N1.env_out",
                  "N2.env_in", "N2.type", "N2.check", "N3.env_in", "N3.type", "N4.env_in", "N4.type"}
HAND_EDGES = {("N0.env_in", "N0.scope"), ("N0.env_in", "N0.body.env_in"), ("N0.body.env_out", "N0.env_out"), ("N0.body.env_in", "N1.env_in"),
              ("N1.env_out", "N0.body.env_out"), ("N1.env_in", "N1.env_out"), ("N1.env_in", "N2.env_in"), ("N2.env_in", "N3.env_in"), ("N2.env_in", "N4.env_in"),
              ("N3.type", "N2.type"), ("N4.type", "N2.type"), ("N3.type", "N2.check"), ("N4.type", "N2.check"), ("N2.type", "N1.check")}
c.check("A1: the attribute INSTANCES are exactly the 15 hand-derived ones (a node has an instance only where a rule defines it)", set(g.instances) == HAND_INSTANCES, str(set(g.instances) ^ HAND_INSTANCES))
c.check("A2: the dependency EDGES are exactly the 14 hand-derived ones, each pointing source -> dependent", g.edge_pairs() == HAND_EDGES, str(g.edge_pairs() ^ HAND_EDGES))
c.check("A3: no missing dependencies, conflicts or duplicate edges in the canonical instantiation", g.missing == () and g.conflicts == () and len(g.edges) == len(g.edge_pairs()))
c.check("A4: every edge records source, target, rule id, reason, and both AST nodes",
        all(e.source and e.target and e.rule_id and e.reason and e.source_node and e.target_node for e in g.edges))
e = next(e for e in g.edges if (e.source, e.target) == ("N3.type", "N2.type"))
c.check("A5: an edge names the rule that created it and the AST nodes of both ends", e.rule_id == "R_BIN_TYPE" and (e.source_node, e.target_node) == ("N3", "N2") and "operand" in e.reason.lower())
c.check("A6: edge ids are stable strings `source->target#rule`", e.edge_id == "N3.type->N2.type#R_BIN_TYPE")
c.check("A7: graph NODES are attribute instances - one AST node (N2) carries several instances", len([i for i in g.instances if i.startswith("N2.")]) == 3)
c.check("A8: the AST is a TREE but the attribute graph is not: N2.env_in has one parent yet N2.type has two incoming edges and N2.env_in feeds distant nodes",
        len(g.pred()["N2.type"]) == 2 and sorted(g.succ()["N2.env_in"]) == ["N3.env_in", "N4.env_in"])
c.check("A9: the graph is acyclic for the canonical rules", dg.strongly_connected(g) == [])

# ---- B. determinism ---------------------------------------------------------------------------------------------------------------------------------------
g2 = graph_of("print(3 + 4);")
c.check("B1: two independent instantiations give identical instance order and edge ids", list(g.instances) == list(g2.instances) and [e.edge_id for e in g.edges] == [e.edge_id for e in g2.edges])
c.check("B2: ids never come from counters - instantiating something else in between changes nothing", (graph_of("int q = 1;"), list(graph_of("print(3 + 4);").instances))[1] == list(g.instances))

# ---- C. transitive structure -----------------------------------------------------------------------------------------------------------------------------------
c.check("C1: ancestors of N1.check are everything it transitively depends on",
        set(g.ancestors("N1.check")) == {"N2.type", "N3.type", "N4.type"})
c.check("C2: descendants of N0.env_in reach every environment and the operand types are NOT among them (types don't depend on env for literals)",
        {"N0.scope", "N0.body.env_in", "N1.env_in", "N1.env_out", "N0.body.env_out", "N0.env_out", "N2.env_in", "N3.env_in", "N4.env_in"} == set(g.descendants("N0.env_in")))
c.check("C3: a dependency path exists N3.type -> N2.type -> N1.check (transitive), but not the reverse", "N1.check" in g.descendants("N3.type") and "N3.type" not in g.descendants("N1.check"))

# ---- D. lookup dependencies (identifier symbol depends on env_in; type on symbol) ------------------------------------------------------------------
g3 = graph_of("int x = 3;\nprint(x);")
c.check("D1: an identifier's symbol depends on its env_in and its type on its symbol",
        ("N4.env_in", "N4.symbol") in g3.edge_pairs() and ("N4.symbol", "N4.type") in g3.edge_pairs())
c.check("D2: the statement list chains environments left to right: N1.env_out -> N3.env_in (the print sees the declaration's output)", ("N1.env_out", "N3.env_in") in g3.edge_pairs())
c.check("D3: the declaration's OWN initializer does not depend on the declaration's env_out (source order)", ("N1.env_out", "N2.env_in") not in g3.edge_pairs() and ("N1.env_in", "N2.env_in") in g3.edge_pairs())
g4 = graph_of("int x = 3;\nx = 4;")
c.check("D4: left-sibling flow - the right-hand side's expected_type depends on the LEFT sibling's type (N3.lhs.type -> N4.expected_type)", ("N3.lhs.type", "N4.expected_type") in g4.edge_pairs())
c.check("D5: the assignment check depends on both siblings' types, not on expected_type", {("N3.lhs.type", "N3.check"), ("N4.type", "N3.check")} <= g4.edge_pairs() and ("N4.expected_type", "N3.check") not in g4.edge_pairs())

# ---- E. cycles -------------------------------------------------------------------------------------------------------------------------------------------------------
cyc = graph_of("int x = 3;\nprint(x);", F.broken_cycle())
reports = dg.cycle_reports(cyc)
c.check("E1: the broken literal/context rules create a cycle, found as a strongly connected component", len(reports) == 1 and len(reports[0].members) == 2)
r = reports[0]
c.check("E2: the report gives a representative path that starts and ends at the same attribute instance", r.path[0] == r.path[-1] and len(r.path) == 3, str(r.path))
c.check("E3: the cycle lists its edges and the rules responsible for them", len(r.edge_ids) == 2 and set(r.rule_ids) == {"R_INT_TYPE", "R_DECL_INIT_EXPECTED"})
c.check("E4: the two-node cycle is N2.expected_type <-> N2.type", set(r.members) == {"N2.expected_type", "N2.type"} and r.text().count("->") == 2)
toy_cyc = dg.instantiate(F.toy_tree(), F.TOY_RULESETS["s_but_cyclic"], F.TOY_CATALOG, F.TOY_SCHEMA)
comps = dg.strongly_connected(toy_cyc)
c.check("E5: several separate cycles are all reported (one per leaf X, three of them)", len(comps) == 3 and all(len(x) == 2 for x in comps))
selfloop = rm.RuleSet((rm.RuleDefinition("SL", "X", rm.Ref("self", "s"), rm.Expr("COPY", (rm.Ref("self", "s"),))),))
sg = dg.instantiate(F.toy_tree(), selfloop, F.TOY_CATALOG, F.TOY_SCHEMA)
c.check("E6: a SELF-dependency is a cycle of length one and is found", [len(x) for x in dg.strongly_connected(sg)] == [1, 1, 1] and dg.cycle_reports(sg)[0].path[0] == dg.cycle_reports(sg)[0].path[-1])
c.check("E7: the validator ALSO rejects the self-dependency rule before it is ever instantiated", any(p.code == "SELF_DEPENDENCY" for p in rm.validate_rule(selfloop.rules[0], F.TOY_CATALOG, F.TOY_SCHEMA)))

# ---- F. missing sources, conflicts, drafting ---------------------------------------------------------------------------------------------------------------
noleaf = rm.RuleSet((rm.RuleDefinition("ONLY_P", "P", rm.Ref("self", "s"), rm.Expr("COPY", (rm.Ref("x1", "s"),))),))
mg = dg.instantiate(F.toy_tree(), noleaf, F.TOY_CATALOG, F.TOY_SCHEMA)
c.check("F1: a rule that reads an instance NO rule defines is reported as a missing dependency (and creates no edge)",
        [(m.target, m.wanted) for m in mg.missing] == [("T0.s", "T1.s")] and mg.edges == ())
twice = F.TOY_RULESETS["s_attributed"].with_rule(rm.RuleDefinition("P_S2", "P", rm.Ref("self", "s"), rm.Expr("COPY", (rm.Ref("x2", "s"),))))
tg = dg.instantiate(F.toy_tree(), twice, F.TOY_CATALOG, F.TOY_SCHEMA)
c.check("F2: two rules defining one instance are a CONFLICT: the first wins, the second is reported and ignored", tg.conflicts == (("T0.s", "P_S", "P_S2"),))
g5, probs = dg.with_edge_added(g, "N3.type", "N4.type")
c.check("F3: drafting adds an edge to a COPY (the original graph is unchanged) and marks the graph as a draft", ("N3.type", "N4.type") in g5.edge_pairs() and ("N3.type", "N4.type") not in g.edge_pairs() and g5.drafted and not probs)
_, dupe = dg.with_edge_added(g, "N3.type", "N2.type")
c.check("F4: adding an edge that already exists is rejected (no duplicate edges)", [p.code for p in dupe] == ["EDGE_DUPLICATE"])
_, m1 = dg.with_edge_added(g, "N99.type", "N2.type")
_, m2 = dg.with_edge_added(g, "N3.type", "N99.type")
c.check("F5: a missing source or target is rejected with the offending id", [p.code for p in m1] == ["EDGE_SOURCE_MISSING"] and [p.code for p in m2] == ["EDGE_TARGET_MISSING"])
g6, none = dg.with_edge_removed(g, "N3.type", "N2.type")
_, absent = dg.with_edge_removed(g, "N4.type", "N1.check")
c.check("F6: removing an edge works on a copy; removing an absent edge is rejected", ("N3.type", "N2.type") not in g6.edge_pairs() and ("N3.type", "N2.type") in g.edge_pairs() and [p.code for p in absent] == ["EDGE_ABSENT"])
c.check("F7: a reversed edge is a DIFFERENT edge (direction matters)", ("N2.type", "N3.type") not in g.edge_pairs() and dg.with_edge_added(g, "N2.type", "N3.type")[1] == [])
c.check("F8: an empty program yields a valid tiny graph", len(graph_of("").instances) == 5 and dg.strongly_connected(graph_of("")) == [])
c.check("F9: the instance bound produces a controlled BoundsExceeded, not a crash",
        _bounds())
c.finish()
