"""Arc 8 rule-representation tests: structure, validation evidence, safe
serialization, deterministic fingerprints, and the no-code-execution guarantee.

Run via:
    python -m components.compiler_construction.cc_arc8_rule_tests
"""

from __future__ import annotations

import re
from pathlib import Path

from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("rules")
R = rm.RuleDefinition
Ref, Const, Expr = rm.Ref, rm.Const, rm.Expr


def codes(rule):
    return [p.code for p in rm.validate_rule(rule)]


# ---- A. the canonical rule set ---------------------------------------------------------------------------------------------------------------------
rs = rm.FORGELANG_RULES
c.check("A1: the canonical ForgeLang rule set validates with ZERO problems", rm.validate_ruleset(rs) == [])
c.check("A2: it stays within the rule bound (<= 64) and has unique ids", len(rs.rules) <= 64 and len({r.rule_id for r in rs.rules}) == len(rs.rules))
c.check("A3: equations are human-readable and use the spec's notation",
        rs.by_id("R_BIN_TYPE").equation() == "Binary.type = TYPE_RULE(operator, left.type, right.type)"
        and rs.by_id("R_LIST_NEXT_ENV").equation() == "StmtList.cur.env_in = COPY(prev.env_out)"
        and rs.by_id("R_ID_SYMBOL").equation() == "Identifier.symbol = LOOKUP(self.env_in, name)"
        and rs.by_id("R_ASSIGN_RHS_EXPECTED").equation() == "Assignment.rhs.expected_type = COPY(lhs.type)"
        and rs.by_id("R_PROG_ENV_IN").equation() == "Program.env_in = CONST(EMPTY_ENV)")
c.check("A4: every canonical rule has an explanatory note (used as the dependency 'reason')", all(r.note for r in rs.rules))
c.check("A5: inherited attributes are defined only by parent rules (child targets) or by the root; synthesized only on `self`",
        all((r.target.role != "self") == (rm.CATALOG.get(r.target.attr).direction == "inherited") or r.root_only for r in rs.rules))
c.check("A6: `expected_type` is inherited context: the literal rules do NOT consume it (a context never changes an expression's own type)",
        not any(any(a.attr == "expected_type" for a in r.expr.refs()) for r in rs.rules if r.target.attr == "type"))

# ---- B. validation gives precise evidence -----------------------------------------------------------------------------------------------------
c.check("B1: defining an INTRINSIC attribute is rejected", "TARGET_INTRINSIC" in codes(R("X", "Binary", Ref("self", "operator"), Expr("COPY", (Ref("left", "type"),)))))
c.check("B2: a SYNTHESIZED attribute cannot be defined on a child role", "DIRECTION_MISMATCH" in codes(R("X", "Binary", Ref("left", "type"), Expr("COPY", (Ref("right", "type"),)))))
c.check("B3: an INHERITED attribute cannot be defined on `self` (except the root)",
        "DIRECTION_MISMATCH" in codes(R("X", "Binary", Ref("self", "expected_type"), Expr("COPY", (Ref("left", "type"),))))
        and "DIRECTION_MISMATCH" not in codes(R("X", "Program", Ref("self", "env_in"), Expr("CONST", (Const("EMPTY_ENV"),)), root_only=True)))
c.check("B4: an unknown attribute (target or source) is rejected", "TARGET_ATTR_UNKNOWN" in codes(R("X", "Binary", Ref("self", "colour"), Expr("COPY", (Ref("left", "type"),))))
        and "SOURCE_ATTR_UNKNOWN" in codes(R("X", "Binary", Ref("self", "type"), Expr("COPY", (Ref("left", "colour"),)))))
c.check("B5: an attribute that does not apply to the node kind is rejected (scope on Binary)", "TARGET_NOT_APPLICABLE" in codes(R("X", "Binary", Ref("self", "scope"), Expr("SCOPE_OF", (Ref("self", "env_in"),)))))
c.check("B6: an unknown child role is rejected", "TARGET_ROLE_INVALID" in codes(R("X", "Binary", Ref("middle", "env_in"), Expr("COPY", (Ref("self", "env_in"),)))))
c.check("B7: list roles are only legal inside a statement list", "ROLE_INVALID" in codes(R("X", "Binary", Ref("self", "type"), Expr("COPY", (Ref("prev", "type"),)))))
c.check("B8: a domain mismatch is rejected with evidence (an environment where a type is required)",
        any(p.code == "DOMAIN_MISMATCH" for p in rm.validate_rule(R("X", "Binary", Ref("self", "type"), Expr("TYPE_RULE", (Ref("self", "operator"), Ref("left", "env_in"), Ref("right", "type")))))))
c.check("B9: COPY cannot cross domains (a type copied into an environment)", "DOMAIN_MISMATCH" in codes(R("X", "Binary", Ref("left", "env_in"), Expr("COPY", (Ref("right", "type"),)))))
c.check("B10: wrong arity and unknown operations are rejected", "ARITY" in codes(R("X", "Binary", Ref("self", "type"), Expr("TYPE_RULE", (Ref("self", "operator"), Ref("left", "type")))))
        and "UNKNOWN_OP" in codes(R("X", "Binary", Ref("self", "type"), Expr("RUN_PYTHON", (Ref("left", "type"),)))))
c.check("B11: a rule that depends on its own target is rejected", "SELF_DEPENDENCY" in codes(R("X", "Binary", Ref("self", "type"), Expr("COPY", (Ref("self", "type"),)))))
c.check("B12: constants must be known and match the target's domain",
        "CONST_UNKNOWN" in codes(R("X", "IntegerLiteral", Ref("self", "type"), Expr("CONST", (Const("float"),))))
        and "DOMAIN_MISMATCH" in codes(R("X", "IntegerLiteral", Ref("self", "type"), Expr("CONST", (Const("EMPTY_ENV"),)))))
dup = rm.RuleSet((rs.by_id("R_BIN_TYPE"), R("R_BIN_TYPE_2", "Binary", Ref("self", "type"), Expr("TYPE_RULE", (Ref("self", "operator"), Ref("left", "type"), Ref("right", "type"))))))
c.check("B13: two rules defining the same target are reported (DUPLICATE_TARGET)", any(p.code == "DUPLICATE_TARGET" for p in rm.validate_ruleset(dup)))
c.check("B14: a duplicate rule id is reported", any(p.code == "DUPLICATE_ID" for p in rm.validate_ruleset(rm.RuleSet((rs.rules[0], rs.rules[0])))))
c.check("B15: exceeding the rule bound is reported", any(p.code == "BOUNDS" for p in rm.validate_ruleset(rm.RuleSet(tuple(R(f"R{i}", "IntegerLiteral", Ref("self", "type"), Expr("CONST", (Const("int"),)), guard="") for i in range(65))))))
c.check("B16: every problem carries a human message (never a bare 'invalid')", all(p.message and len(p.message) > 15 for p in rm.validate_rule(R("X", "Binary", Ref("left", "type"), Expr("COPY", (Ref("right", "colour"),))))))

# ---- C. safe serialization ------------------------------------------------------------------------------------------------------------------------
rt = rm.ruleset_from_dicts(rm.ruleset_to_dicts(rs))
c.check("C1: a rule set round-trips through plain dicts unchanged (serializable data, no code)", rt == rs and rt.fingerprint() == rs.fingerprint())
try:
    rm.rule_from_dict({"id": "X", "kind": "Binary", "target": ["self", "type"], "op": "__import__('os')", "args": []})
    rejected = False
except ValueError:
    rejected = True
c.check("C2: deserializing an operation outside the closed vocabulary is refused", rejected)
src_text = Path(rm.__file__).read_text(encoding="utf-8")
c.check("C3: the rule model contains no eval / exec / compile / dynamic import (rules are interpreted, never executed as code)",
        not re.search(r"\beval\(|\bexec\(|\bcompile\(|__import__|importlib", src_text.replace("eval_expr", "").replace("def eval_", "")))
try:
    rm.eval_expr(Expr("SHELL", ()), lambda r: None)
    closed = False
except (rm.EvalError, KeyError):
    closed = True
c.check("C4b: an operation outside the vocabulary cannot be interpreted", closed)
try:
    rm.eval_expr(Expr("LOOKUP", (Ref("self", "type"), Ref("self", "name"))), lambda r: "int")
    err = False
except rm.EvalError:
    err = True
c.check("C5: feeding the wrong kind of value to an operation is a modeled EvalError (an ERROR status later), not a crash", err)

# ---- D. fingerprints ----------------------------------------------------------------------------------------------------------------------------------
fp = rs.fingerprint("1.0")
c.check("D1: the fingerprint is deterministic", fp == rm.FORGELANG_RULES.fingerprint("1.0") == rt.fingerprint("1.0"))
c.check("D2: any change to any rule changes the fingerprint", F.broken_assign_check().fingerprint("1.0") != fp and F.broken_env_skips_left().fingerprint("1.0") != fp)
c.check("D3: the catalog version is part of the key", rs.fingerprint("1.0") != rs.fingerprint("2.0"))
c.check("D4: reordering rules changes the fingerprint (order is part of the specification)", rm.RuleSet(tuple(reversed(rs.rules))).fingerprint() != rs.fingerprint())
c.check("D5: the mutation helpers change exactly one rule", [r.rule_id for r in F.broken_env_skips_left().rules if r not in rs.rules] == ["R_LIST_NEXT_ENV"])
c.finish()
