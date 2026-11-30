"""Arc 8 S-/L-attribution classification tests.

The classification is a property of the RULE SET (its definition); acyclicity is a
property of an INSTANTIATED GRAPH. These tests keep the two dimensions apart and
include the pairs the spec singles out:

    S-attributed             + acyclic         (s_attributed)
    L-attributed, not S      + acyclic         (l_attributed; ForgeLang itself)
    not L-attributed         + ACYCLIC         (acyclic_not_l)   <- acyclic != L-attributed
    not L-attributed         + acyclic         (not_l_parent_synth)
    L-attributed             + CYCLIC          (l_but_cyclic)    <- class != evaluability
    S-attributed             + CYCLIC          (s_but_cyclic)

Run via:
    python -m components.compiler_construction.cc_arc8_attribution_class_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc8_attribution_class_model as ac
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("attribution classes")


def classify_toy(name):
    return ac.classify(F.TOY_RULESETS[name], F.TOY_CATALOG, F.TOY_SCHEMA)


def cyclic_toy(name) -> bool:
    return bool(dg.strongly_connected(dg.instantiate(F.toy_tree(), F.TOY_RULESETS[name], F.TOY_CATALOG, F.TOY_SCHEMA)))


# HAND-AUTHORED expectations: (S-attributed?, L-attributed?, instance graph cyclic?)
EXPECT = {
    "s_attributed": (True, True, False),
    "l_attributed": (False, True, False),
    "acyclic_not_l": (False, False, False),
    "not_l_parent_synth": (False, False, False),
    "l_but_cyclic": (False, True, True),
    "s_but_cyclic": (True, True, True),
}
for name, (s, l, cyc) in EXPECT.items():
    cl = classify_toy(name)
    c.check(f"A[{name}]: S={s}, L={l} from the rule set's definition; instance graph cyclic={cyc} - three independent facts",
            (cl.s_attributed, cl.l_attributed, cyclic_toy(name)) == (s, l, cyc), f"{(cl.s_attributed, cl.l_attributed, cyclic_toy(name))}")

c.check("B1: every S-attributed definition is also L-attributed (S is a subset of L) - checked over all toy sets and the ForgeLang set",
        all((not cl.s_attributed) or cl.l_attributed for cl in [classify_toy(n) for n in F.TOY_RULESETS] + [ac.classify(rm.FORGELANG_RULES)]))
c.check("B2: an ACYCLIC graph is not automatically L-attributed (acyclic_not_l)", not cyclic_toy("acyclic_not_l") and not classify_toy("acyclic_not_l").l_attributed)
c.check("B3: an L-attributed definition can still instantiate a CYCLIC graph (l_but_cyclic) - class is not evaluability", classify_toy("l_but_cyclic").l_attributed and cyclic_toy("l_but_cyclic"))
c.check("B4: an S-attributed definition can be cyclic too (s_but_cyclic)", classify_toy("s_but_cyclic").s_attributed and cyclic_toy("s_but_cyclic"))

# ---- evidence ------------------------------------------------------------------------------------------------------------------------------------------
fut = classify_toy("acyclic_not_l")
v = fut.violations[0]
c.check("C1: the future-sibling violation names the rule, target, source and code", (v.rule_id, v.code) == ("P_X1_H", "FUTURE_SIBLING") and "x1.h" in v.target and "x3.s" in v.source)
c.check("C2: its message explains WHY (the source occurs to the right of the target)", "right" in v.message.lower() and "x3" in v.message)
par = classify_toy("not_l_parent_synth").violations[0]
c.check("C3: depending on the parent's SYNTHESIZED attribute is a different violation (PARENT_SYNTHESIZED)", par.code == "PARENT_SYNTHESIZED" and "parent" in par.message.lower())
ok = classify_toy("l_attributed")
origins = {e.origin for e in ok.evidence}
c.check("C4: legal dependencies are labelled with where they come from: parent inherited, left sibling, intrinsic/root", {"parent inherited", "left sibling"} <= origins, str(origins))
c.check("C5: in the L-attributed example x2.h depends on the LEFT sibling x1.s and x3.h on x2.s (both judged OK)",
        {(e.rule_id, e.origin) for e in ok.evidence} >= {("P_X2_H", "left sibling"), ("P_X3_H", "left sibling"), ("P_X1_H", "parent inherited")})
c.check("C6: S-attributed evidence is structural: NO inherited attribute is defined, and the set of synthesized ones is listed",
        classify_toy("s_attributed").inherited_defined == () and set(classify_toy("s_attributed").synthesized_defined) == {"s", "t"})
c.check("C7: a rule set is NOT S-attributed as soon as it defines one inherited attribute (even a single one)", not classify_toy("l_attributed").s_attributed and classify_toy("l_attributed").inherited_defined == ("h",))
c.check("C8: labels are precise sentences", classify_toy("s_attributed").label.startswith("S-attributed") and "not S-attributed" in classify_toy("l_attributed").label and classify_toy("acyclic_not_l").label == "not L-attributed")

# ---- ForgeLang itself ---------------------------------------------------------------------------------------------------------------------------------------
fl = ac.classify(rm.FORGELANG_RULES)
c.check("D1: the canonical ForgeLang attribution is L-attributed and NOT S-attributed (it defines env_in and expected_type)",
        fl.l_attributed and not fl.s_attributed and fl.inherited_defined == ("env_in", "expected_type") and fl.violations == ())
c.check("D2: its left-to-right flows are recognized: statement chaining (prev.env_out) and assignment context (lhs.type) are LEFT-SIBLING dependencies",
        {(e.rule_id, e.origin) for e in fl.evidence} >= {("R_LIST_NEXT_ENV", "left sibling"), ("R_ASSIGN_RHS_EXPECTED", "left sibling")})
c.check("D3: parent-to-child environment copies are recognized as parent inherited", {"R_PROG_BODY_ENV", "R_BIN_LEFT_ENV", "R_IF_COND_ENV", "R_DECL_INIT_ENV"} <= {e.rule_id for e in fl.evidence if e.origin == "parent inherited"})
fut_fl = ac.classify(F.broken_future_sibling())
c.check("D4: adding `left.expected_type = COPY(right.type)` to ForgeLang breaks L-attribution with a FUTURE_SIBLING violation naming that rule",
        not fut_fl.l_attributed and [(v.rule_id, v.code) for v in fut_fl.violations] == [("R_BIN_LEFT_EXPECTED", "FUTURE_SIBLING")])
cyc_fl = ac.classify(F.broken_cycle())
c.check("D5: the broken-cycle rule set is not L-attributed either (an inherited attribute reading its own synthesized sibling)", not cyc_fl.l_attributed and cyc_fl.violations[0].code == "OWN_SYNTHESIZED")
c.check("D6: the mutations that only change a SOURCE (env_skips_left, assign_check) stay L-attributed", ac.classify(F.broken_env_skips_left()).l_attributed and ac.classify(F.broken_assign_check()).l_attributed)
c.check("D7: moving a dependency from the LEFT sibling's output to the RIGHT is caught: replacing prev.env_out by an impossible future role is impossible to express (no `next` source role exists) - only the roles that exist can be referenced",
        "next" not in __import__("components.compiler_construction.cc_arc8_attribute_model", fromlist=["x"]).LIST_ROLES)
c.check("D8: the classification is derived from the rules - editing a rule changes it (not a label keyed to an example id)",
        ac.classify(rm.FORGELANG_RULES).l_attributed and not ac.classify(F.broken_future_sibling()).l_attributed and ac.classify(rm.FORGELANG_RULES).label != ac.classify(F.broken_future_sibling()).label)

# ---- the root exemption ----------------------------------------------------------------------------------------------------------------------------------------
c.check("E1: root-defined inherited attributes are exempt from the left-to-right restriction (they belong to no production) and are reported as such",
        any(e.origin == "root (exempt)" for e in classify_toy("l_but_cyclic").evidence) and classify_toy("l_but_cyclic").l_attributed)

# ---- BLOCK ENTRY: the body's env_in must be computed from the block's INHERITED env_in (formal, structural, graph and value agreement) -------
from components.compiler_construction import cc_arc8_profile as _P
from components.compiler_construction import cc_arc8_scope_flow_model as _sf

_bb = rm.FORGELANG_RULES.by_id("R_BLOCK_BODY_ENV")
c.check("BLK1: structure: Block.body.env_in = ENTER_SCOPE(self.env_in, node_id)", (_bb.kind, _bb.target.role, _bb.target.attr, _bb.expr.op, tuple(a.text() for a in _bb.expr.args)) == ("Block", "body", "env_in", "ENTER_SCOPE", ("self.env_in", "node_id")))
c.check("BLK2: the learner-facing equation is the same relationship", _bb.equation() == "Block.body.env_in = ENTER_SCOPE(self.env_in, node_id)")
c.check("BLK3: inner_env is derived from env_in by the same ENTER_SCOPE and is NOT an input to the body", (lambda r: (r.expr.op, tuple(a.text() for a in r.expr.args)))(rm.FORGELANG_RULES.by_id("R_BLOCK_INNER_ENV")) == ("ENTER_SCOPE", ("self.env_in", "node_id"))
        and not [r for r in rm.FORGELANG_RULES.rules if r.target.role == "body" and any(getattr(a, "attr", None) == "inner_env" for a in r.expr.args)])
c.check("BLK4: the rules document WHY (no parent-synthesized flow down)", "synthesized" in _bb.note and "inner_env" in _bb.note and "synthesized" in rm.FORGELANG_RULES.by_id("R_BLOCK_INNER_ENV").note)
_cl = ac.classify(rm.FORGELANG_RULES)
c.check("BLK5: the reference attribution is L-attributed and the body rule is judged OK (origin: own/parent inherited), with no violation", _cl.l_attributed and not _cl.violations
        and any(e.rule_id == "R_BLOCK_BODY_ENV" and e.verdict == "OK" for e in _cl.evidence))
_spec = rm.FORGELANG_RULES.replace(rm.RuleDefinition("R_BLOCK_BODY_ENV", "Block", rm.Ref("body", "env_in"), rm.Expr("COPY", (rm.Ref("self", "inner_env"),)), "original specification form"))
_cs = ac.classify(_spec)
c.check("BLK6: the ORIGINAL specification form (body.env_in = COPY(Block.inner_env)) is rejected as NOT L-attributed: PARENT_SYNTHESIZED on that rule", not _cs.l_attributed and [(v.rule_id, v.code, v.source) for v in _cs.violations] == [("R_BLOCK_BODY_ENV", "PARENT_SYNTHESIZED", "Block.inner_env")])
_g = _P.analyze_flow(F.source_of("shadowing"))
_blk = next(n for n in _g.tree.walk() if n.kind == "Block")
_edges = {(e.source, e.target, e.rule_id) for e in _g.graph.edges}
c.check("BLK7: the graph has env_in -> body.env_in (R_BLOCK_BODY_ENV) and NO edge from inner_env to the body", (f"{_blk.node_id}.env_in", f"{_blk.node_id}.body.env_in", "R_BLOCK_BODY_ENV") in _edges
        and not any(s == f"{_blk.node_id}.inner_env" and t.endswith("body.env_in") for s, t, _ in _edges))
_v = lambda f_, n_, a_: [x for x in _sf.env_lines(f_.value(f"{n_}.{a_}"))]
c.check("BLK8: the environment VALUE is unchanged: the body's env_in equals the block's inner_env and opens a fresh frame over the outer one", _v(_g, _blk.node_id, "inner_env") == _v(_g, _blk.node_id + ".body", "env_in") and len(_v(_g, _blk.node_id + ".body", "env_in")) == len(_v(_g, _blk.node_id, "env_in")) + 1)
_f2 = _P.analyze_flow(F.source_of("shadowing"), _spec)
c.check("BLK9: the original-spec variant evaluates to the SAME values (same environment result) - it differs only in attribution class, which is exactly why the classifier, not the evaluator, must catch it",
        _f2.analyzed and _f2.result.complete and {k: str(v) for k, v in _f2.result.values.items()} == {k: str(v) for k, v in _g.result.values.items()})
_bad = [p.program_id for p in F.ALL_PROGRAMS if any(n.kind == "Block" for n in _P.analyze_flow(p.source).tree.walk() if _P.analyze_flow(p.source).analyzed)
        and (lambda f_: [n.node_id for n in f_.tree.walk() if n.kind == "Block" and _v(f_, n.node_id, "inner_env") != _v(f_, n.node_id + ".body", "env_in")])(_P.analyze_flow(p.source))]
c.check("BLK10: for EVERY block in EVERY Arc 8 program inner_env equals the body's env_in (the two definitions never disagree)", not _bad, str(_bad))

c.finish()
