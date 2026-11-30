"""Arc 8 staleness / invalidation tests (Parts 30, 31, 112, 120, 144).

Run via:
    python -m components.compiler_construction.cc_arc8_invalidation_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_invalidation_model as inv
from components.compiler_construction import cc_arc8_profile as P
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("invalidation")

# ---- A. the A -> B -> C chain (toy): change A's rule, B and C go stale --------------------------------------------------------------------------------
old = F.TOY_RULESETS["s_attributed"]
new = old.replace(rm.RuleDefinition("X_S", "X", rm.Ref("self", "s"), rm.Expr("CONST", (rm.Const("bool"),))))
og = dg.instantiate(F.toy_tree(), old, F.TOY_CATALOG, F.TOY_SCHEMA)
ng = dg.instantiate(F.toy_tree(), new, F.TOY_CATALOG, F.TOY_SCHEMA)
imp = inv.rule_change_impact(og, ng, old, new)
c.check("A1: the changed rule is identified", imp.changed_rules == ("X_S",))
c.check("A2: the instances that rule DEFINES are directly changed (A)", set(imp.directly_changed) == {"T1.s", "T2.s", "T3.s"})
c.check("A3: everything downstream is STALE - the parent's s depends on T1.s (B), so it is stale too; the unrelated `t` chain is NOT", set(imp.stale) == {"T1.s", "T2.s", "T3.s", "T0.s"} and "T0.t" not in imp.stale)
c.check("A4: each stale instance names the changed instance that caused it", imp.causes["T0.s"] == "T1.s" and imp.causes["T1.s"] == "T1.s")
chain = inv.stale_closure(og, {"T1.s"})
c.check("A5a: a change to T1.s stales its dependent T0.s", set(chain) == {"T1.s", "T0.s"})
fg = P.analyze_flow("int x = 3;\nprint(x);").graph
deep = set(inv.stale_closure(fg, {"N1.env_out"}))
c.check("A5b: a change to A (N1.env_out) invalidates B (N3.env_in), C (N4.env_in) and what follows (N4.symbol, N4.type, N3.check) - TRANSITIVELY, not just the direct target",
        {"N3.env_in", "N4.env_in", "N4.symbol", "N4.type", "N3.check"} <= deep and "N1.env_in" not in deep)
c.check("A6: changing ONE rule does not affect only its direct target: a rule with many dependents stales all of them (misconception: 'only the direct target')",
        len(inv.stale_closure(og, {"T3.t"})) == 2 and len(inv.stale_closure(og, {"T1.s"})) == 2)
c.check("A7: nothing changes when the rule sets are identical", inv.rule_change_impact(og, og, old, old).stale == ())
c.check("A8: an ADDED rule counts as a change (its target instances become directly changed)", inv.changed_rule_ids(old, old.with_rule(rm.RuleDefinition("NEW", "P", rm.Ref("self", "t"), rm.Expr("CONST", (rm.Const("int"),))))) == ("NEW",))
c.check("A9: a REMOVED rule counts as a change too", inv.changed_rule_ids(old, old.without("P_T")) == ("P_T",))

# ---- B. on a real ForgeLang program: stale set, recomputation, values change, reverting restores ------------------------------------------------------
before = P.analyze_flow("print(3 + 4);")
bad_lit = rm.FORGELANG_RULES.replace(rm.RuleDefinition("R_INT_TYPE", "IntegerLiteral", rm.Ref("self", "type"), rm.Expr("CONST", (rm.Const("bool"),)), "broken: integers typed as bool"))
rep = P.recompute_after_rule_change(before, bad_lit)
HAND_STALE = {"N3.type", "N4.type", "N2.type", "N2.check", "N1.check"}
c.check("B1: changing the literal rule makes the two literal types AND everything that depends on them stale (hand-derived set of 5)", set(rep.impact.stale) == HAND_STALE, str(rep.impact.stale))
c.check("B2: instances that do not depend on the changed rule (environments) are NOT stale", not ({"N0.env_in", "N1.env_in", "N0.env_out", "N2.env_in"} & set(rep.impact.stale)))
c.check("B3: after recomputation the values really changed: 3.type is now bool, and `bool + bool` makes N2.type UNKNOWN and its check INVALID",
        (rep.after.value("N3.type"), rep.after.value("N2.type"), rep.after.value("N2.check")) == ("bool", "UNKNOWN", "INVALID"))
c.check("B4: the report lists each changed value as (instance, old, new)", ("N3.type", "int", "bool") in rep.value_deltas and ("N2.check", "VALID", "INVALID") in rep.value_deltas)
c.check("B5: the stale instances are exactly the ones whose values could differ - every changed value is inside the stale set", {d[0] for d in rep.value_deltas} <= set(rep.impact.stale))
back = P.recompute_after_rule_change(rep.after, rm.FORGELANG_RULES)
c.check("B6: repairing the rule restores the original values exactly (re-evaluation, not patching)", {k: ev.value_text(v) for k, v in back.after.result.values.items()} == {k: ev.value_text(v) for k, v in before.result.values.items()})
c.check("B7: the old evaluation is not mutated - the 'before' program still holds its original values", before.value("N3.type") == "int")
q = ev.queue_state(before.graph, before.result, len(before.result.order), stale=set(rep.impact.stale))
c.check("B8: the queue shows exactly the stale set in the STALE bucket and the rest EVALUATED", set(q["STALE"]) == HAND_STALE and len(q["EVALUATED"]) == len(before.graph.instances) - 5)
env_change = P.recompute_after_rule_change(P.analyze_flow("int x = 3;\nprint(x);"), F.broken_env_skips_left())
c.check("B9: breaking the statement-chaining rule stales the later statements' environments and the uses that depend on them",
        {"N3.env_in", "N4.env_in", "N4.symbol", "N4.type"} <= set(env_change.impact.stale) and "N1.env_in" not in env_change.impact.stale)

# ---- C. the derived-result key (Part 31/77) --------------------------------------------------------------------------------------------------------------------
fp = rm.FORGELANG_RULES.fingerprint(am.CATALOG.version)
k = inv.analysis_key("int x = 1;", "FL-1", fp, "1.0")
c.check("C1: the key has four parts (source fingerprint, language version, rule fingerprint, catalog version)", len(k) == 4 and k[1] == "FL-1" and k[3] == "1.0")
c.check("C2: an identical situation is current", inv.is_current(k, "int x = 1;", "FL-1", fp, "1.0"))
c.check("C3: a changed SOURCE makes the stored result stale", not inv.is_current(k, "int x = 2;", "FL-1", fp, "1.0"))
c.check("C4: a changed LANGUAGE VERSION makes it stale", not inv.is_current(k, "int x = 1;", "FL-2", fp, "1.0"))
c.check("C5: a changed RULE SET makes it stale", not inv.is_current(k, "int x = 1;", "FL-1", F.broken_assign_check().fingerprint("1.0"), "1.0"))
c.check("C6: a changed ATTRIBUTE CATALOG version makes it stale", not inv.is_current(k, "int x = 1;", "FL-1", fp, "2.0"))
f1 = P.analyze_flow("int x = 1;")
c.check("C7: analyze_flow stamps every result with its key, and the key matches the situation that produced it",
        f1.key == inv.analysis_key("int x = 1;", P.LANGUAGE_VERSION, fp, am.CATALOG.version))
c.check("C8: a different rule set yields a different key and a different result object (no stale cache reuse)",
        P.analyze_flow("int x = 1;", F.broken_assign_check()).key != f1.key and P.analyze_flow("int x = 1;", F.broken_assign_check()) is not f1)
c.check("C9: the SAME inputs are served from cache (immutable computation), not recomputed", P.analyze_flow("int x = 1;") is f1)
c.check("C10: an oversized source gives a controlled BOUNDS status, not a crash", P.analyze_flow("x" * 2000).status == P.ST_BOUNDS)
c.finish()
