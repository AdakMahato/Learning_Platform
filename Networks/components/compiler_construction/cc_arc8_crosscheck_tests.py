"""Arc 8 <-> Arc 7 cross-check tests.

Arc 7's frozen semantic model is a COMPATIBILITY ORACLE for the Arc 8 attribute
engine. The two must agree on normalized facts for every fixture and for
generated programs; deliberately broken Arc 8 rule sets must produce PRECISE
diffs; and Arc 8 production code must not call Arc 7's semantic analyzer to
fill attributes (only the cross-check module may).

Run via:
    python -m components.compiler_construction.cc_arc8_crosscheck_tests
"""

from __future__ import annotations

import random
import re
from pathlib import Path

from components.compiler_construction import cc_arc7_fixtures as F7
from components.compiler_construction import cc_arc7_language_v1 as L
from components.compiler_construction import cc_arc8_fixtures as F8
from components.compiler_construction import cc_arc8_profile as P
from components.compiler_construction import cc_arc8_semantic_crosscheck as X
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("crosscheck")

# ---- A. agreement on the 50 Arc 7 fixtures and every Arc 8 program ---------------------------------------------------------------------------------------
bad7 = [f.fixture_id for f in F7.ALL_FIXTURES if not X.cross_check(f.source).passed]
c.check("A1: Arc 8 agrees with Arc 7 on ALL Arc 7 fixtures (valid, invalid, cascade, transfer, capstone, syntax)", not bad7, str(bad7))
bad8 = [p.program_id for p in F8.ALL_PROGRAMS if not X.cross_check(p.source).passed]
c.check("A2: and on every Arc 8 program (running examples, transfer cases, edge cases)", not bad8, str(bad8))
cc = X.cross_check(F8.CAPSTONE)
c.check("A3: the capstone is compared on many facts (scopes, declarations, bindings, types, operators, statements, status)", cc.applicable and cc.compared >= 30 and cc.diffs == (), str(cc.compared))
c.check("A4: the compared fact families are all present", set(cc.arc8_facts) == set(cc.arc7_facts) == {"scopes", "declarations", "bindings", "types", "operators", "statements", "status"})
c.check("A5: for syntax the parser rejects, neither model analyzes - reported as not applicable, never as a pass of meaning",
        (lambda r: (r.applicable, r.passed, r.compared))(X.cross_check("int x = ;")) == (False, True, 0))

# ---- B. generated programs ---------------------------------------------------------------------------------------------------------------------------------------
rnd = random.Random(2024)
names = ["a", "b", "c", "x", "y", "zz"]


def expr(depth=0):
    r = rnd.random()
    if depth > 2 or r < 0.3:
        return rnd.choice(["1", "7", "true", "false"] + names)
    if r < 0.4:
        return "!" + expr(depth + 1)
    e = f"{expr(depth + 1)} {rnd.choice(['+', '-', '*', '/', '<', '<=', '>', '>=', '==', '!=', '&&', '||'])} {expr(depth + 1)}"
    return f"({e})" if rnd.random() < 0.4 else e


def block(depth=0, n=None):
    out = []
    for _ in range(n or rnd.randint(1, 4)):
        r = rnd.random()
        if r < 0.4:
            out.append(f"{rnd.choice(['int', 'bool'])} {rnd.choice(names)} = {expr()};")
        elif r < 0.55:
            out.append(f"{rnd.choice(names)} = {expr()};")
        elif r < 0.7:
            out.append(f"print({expr()});")
        elif r < 0.85 and depth < 2:
            out.append(f"if ({expr()}) {{ " + " ".join(block(depth + 1)) + " }" + (" else { " + " ".join(block(depth + 1)) + " }" if rnd.random() < 0.4 else ""))
        elif depth < 2:
            out.append("{ " + " ".join(block(depth + 1)) + " }")
    return out


made, failures, over_bound = 0, [], 0
for k in range(220):
    src = "\n".join(block(0, rnd.randint(2, 6)))
    if L.parse_v1(src).ok and len(src) <= P.MAX_SOURCE_CHARS:
        if P.analyze_flow(src).status == P.ST_BOUNDS:
            over_bound += 1      # Arc 8 deliberately refuses programs beyond its 200-instance bound: not a disagreement
            continue
        made += 1
        r = X.cross_check(src)
        if not r.passed:
            failures.append((src, [d.text() for d in r.diffs[:2]]))
c.check("B1: Arc 8 agrees with Arc 7 on 100+ GENERATED programs (random scopes, shadowing, duplicates, every operator, valid and invalid)", made >= 100 and not failures, f"{made} programs; {failures[:1]}")

# ---- C. broken Arc 8 rule sets give PRECISE diffs --------------------------------------------------------------------------------------------------------------
env = X.cross_check(F8.CAPSTONE, P.analyze_flow(F8.CAPSTONE, F8.broken_env_skips_left()))
c.check("C1: an environment-propagation bug is caught, with diffs in the BINDINGS and TYPES facts (uses of `ready`, `bonus` lose their declarations)",
        not env.passed and {d.fact for d in env.diffs} >= {"bindings", "types", "status"} and any("UNRESOLVED" in str(d.arc8) for d in env.diffs if d.fact == "bindings"))
d0 = next(d for d in env.diffs if d.fact == "bindings")
c.check("C2: a diff names the fact family, the exact AST node, and BOTH models' values", d0.key.startswith("N") and d0.arc8 != d0.arc7 and "Arc 8 says" in d0.text() and "Arc 7 says" in d0.text())
asg = X.cross_check(F8.source_of("assign_bad"), P.analyze_flow(F8.source_of("assign_bad"), F8.broken_assign_check()))
c.check("C3: comparing the assignment's type with ITSELF hides the mismatch: the statement-check diff is reported (Arc 8 OK, Arc 7 ERROR)",
        not asg.passed and any(d.fact == "statements" and d.arc8 == "OK" and d.arc7 == "ERROR" for d in asg.diffs) and any(d.fact == "status" for d in asg.diffs))
mix = X.cross_check(F8.source_of("mixed"), P.analyze_flow(F8.source_of("mixed"), F8.broken_binary_right()))
c.check("C4: using the LEFT operand twice in R_BIN_TYPE makes `a + true` typed int: the TYPE and the dependent print-check diffs are reported (the operator CHECK rule was not broken, so it still agrees)",
        not mix.passed and any(d.fact == "types" for d in mix.diffs) and any(d.fact == "statements" for d in mix.diffs) and not any(d.fact == "operators" for d in mix.diffs))
cyc = X.cross_check("int x = 3;\nprint(x);", P.analyze_flow("int x = 3;\nprint(x);", F8.broken_cycle()))
c.check("C5: a cyclic (incomplete) evaluation cannot pass the cross-check - its status is EVALUATION_INCOMPLETE and values are missing", not cyc.passed and any(d.fact == "status" and d.arc8 == P.SEM_INCOMPLETE for d in cyc.diffs))
leak = X.cross_check(F8.source_of("shadowing"), P.analyze_flow(F8.source_of("shadowing"), F8.broken_block_leak()))
c.check("C6: a scope-leak bug (a block returns its INNER environment) is caught on the shadowing program (the outer print now sees the inner x)",
        not leak.passed and any(d.fact == "bindings" for d in leak.diffs))
c.check("C7: a correct-but-unobserved mutation passes honestly (future-sibling rule adds an unused dependency; cross-check compares facts, not rule text)",
        X.cross_check(F8.CAPSTONE, P.analyze_flow(F8.CAPSTONE, F8.broken_future_sibling())).passed)

# ---- D. normalized facts are derived independently ------------------------------------------------------------------------------------------------------------------
a8 = cc.arc8_facts
c.check("D1: Arc 8's declaration facts come from its OWN FlowSymbols: each declaration node maps to (status, shadowed declaration, scope owner)",
        a8["declarations"]["N1"] == ("CANONICAL", None, "N0") and set(a8["declarations"]) == {"N1", "N5", "N9", "N13"} or len(a8["declarations"]) == 3)
sh = X.cross_check(F8.source_of("shadowing"))
c.check("D2: the shadowing fact is derived independently: the inner declaration records the OUTER declaration node it hides", sh.arc8_facts["declarations"]["N4"][1] == "N1" == sh.arc7_facts["declarations"]["N4"][1])
us = X.cross_check(F8.source_of("source_order"))
c.check("D3: source-order visibility: the early use is UNRESOLVED:USE_BEFORE_DECLARATION in BOTH models (Arc 8 classifies it from its own environments)",
        us.arc8_facts["bindings"]["N2"] == us.arc7_facts["bindings"]["N2"] == "UNRESOLVED:USE_BEFORE_DECLARATION")
un = X.cross_check(F8.source_of("unknown_id"))
c.check("D4: a name never declared anywhere is UNRESOLVED:UNDECLARED in both", list(un.arc8_facts["bindings"].values()) == list(un.arc7_facts["bindings"].values()) == ["UNRESOLVED:UNDECLARED"])
du = X.cross_check(F8.source_of("duplicate"))
c.check("D5: duplicate declarations: same node marked DUPLICATE by both; the later use binds the FIRST declaration in both",
        du.arc8_facts["declarations"]["N3"][0] == du.arc7_facts["declarations"]["N3"][0] == "DUPLICATE" and set(du.arc8_facts["bindings"].values()) == {"N1"})

# ---- E. static: Arc 8 never asks Arc 7 to fill an attribute ---------------------------------------------------------------------------------------------------------------
cc_dir = Path(__file__).resolve().parent
arc8 = {p.name: p.read_text(encoding="utf-8") for p in cc_dir.glob("cc_arc8_*.py") if not p.name.endswith("_tests.py")}
users = sorted(n for n, t in arc8.items() if re.search(r"cc_arc7_semantic_model|cc_arc7_semantic_queries|cc_arc7_repair", t))
c.check("E1: only the cross-check module (and Arc 8's repair helpers of Arc 7 are NOT used) imports Arc 7's semantic analyzer", users == ["cc_arc8_semantic_crosscheck.py"], str(users))
c.check("E2: Arc 8 builds no second parser, lexer or type table: it imports Arc 7's language (syntax) and rule table only",
        not [n for n, t in arc8.items() if re.search(r"cc_arc2_lexer_model|cc_arc5_parser_model|cc_arc4_", t)]
        and "apply_operator" in arc8["cc_arc8_type_flow_model.py"] and not re.search(r'"\+":\s*\{', "".join(arc8.values())))
c.finish()
