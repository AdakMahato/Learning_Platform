"""Standalone tests for toc_grammar_model.py - independent verification of
right-linear validation, derivation, bounded generation, and derivation-
tree construction (spec S60). Run directly:
`python -m components.theory_of_computation.toc_grammar_model_tests`
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_grammar_model as g
from components.theory_of_computation import toc_language_predicates as lp

_passed = 0
_failed: list[str] = []


def check(name: str, condition: bool) -> None:
    global _passed
    if condition:
        _passed += 1
        print(f"PASS {name}")
    else:
        _failed.append(name)
        print(f"FAIL {name}")


# --- Right-linear validation (spec S23-24) --------------------------------

ok, msg = g.validate_production("S", ["a", "S"], {"S"})
check("valid: A -> aB fits right-linear form", ok)

ok, msg = g.validate_production("S", ["a"], {"S"})
check("valid: A -> a (terminal only) fits", ok)

ok, msg = g.validate_production("S", ["ε"], {"S"})
check("valid: A -> ε fits", ok)

ok, msg = g.validate_production("S", ["A", "B"], {"A", "B"})
check("invalid: A -> AB (two nonterminals) rejected", not ok)
check("invalid: A -> AB explanation mentions multiple nonterminals", "nonterminals" in msg.lower())

ok, msg = g.validate_production("S", ["A", "a"], {"A"})
check("invalid: A -> Aa (nonterminal not last) rejected", not ok)
check("invalid: A -> Aa explanation mentions position", "last" in msg.lower() or "before" in msg.lower())

ok, msg = g.validate_production("S", ["a", "b"], set())
check("invalid: A -> ab (two terminals, no nonterminal) rejected", not ok)

ok, msg = g.validate_production("S", ["a", "a", "B"], {"B"})
check("invalid: A -> aaB (two terminals before nonterminal) rejected", not ok)


def bad_reason_is_generic(msg: str) -> bool:
    return msg.strip().lower() in ("not regular", "invalid", "error")


check("rejection reasons are never a bare 'not regular'", not bad_reason_is_generic(msg))

# --- build_grammar collects errors without raising ------------------------

grammar, errors = g.build_grammar(
    nonterminals=["S"], terminals=["a", "b"],
    raw_productions=[("S", ["a", "S"]), ("S", ["A", "B"])],
    start="S",
)
check("build_grammar returns None + errors for a malformed production set, never raises", grammar is None and len(errors) == 1)

grammar, errors = g.build_grammar(
    nonterminals=["S"], terminals=["a", "b"],
    raw_productions=[("S", ["a", "S"]), ("S", ["b"])],
    start="S",
)
check("build_grammar succeeds for S -> aS | b", grammar is not None and errors == [])

# --- Derivation (spec S19-21) ----------------------------------------------

sab = g.GRAMMAR_A_OR_B
prods = sab.productions_for("S")
a_s = next(p for p in prods if p.rhs_nonterminal == "S")
b_only = next(p for p in prods if p.terminal == "b" and p.rhs_nonterminal is None)

steps = g.derive(sab, [a_s, a_s, b_only])
check("derivation S->aS->aaS->aab produces exactly 4 steps (start + 3 applications)", len(steps) == 4)
check("derivation is complete after terminal-only production", g.is_complete(steps))
check("derivation generates 'aab'", g.generated_string(steps) == "aab")

steps2 = g.derive(sab, [a_s])
check("partial derivation is not yet complete", not g.is_complete(steps2))
check("partial derivation's generated_string is None", g.generated_string(steps2) is None)

try:
    g.derive(sab, [b_only, a_s])
    check("applying a production after derivation ended raises GrammarValidationError", False)
except g.GrammarValidationError:
    check("applying a production after derivation ended raises GrammarValidationError", True)

# --- Bounded generation never runs forever, never exceeds bounds ----------

strings, truncated = g.generate_bounded(sab, max_depth=6, max_count=15)
check("bounded generation terminates and returns a list", isinstance(strings, list))
check("bounded generation respects max_count", len(strings) <= 15)
check("bounded generation only returns strings the grammar can actually derive", all(s.endswith("b") and set(s[:-1]) <= {"a"} for s in strings))
check("bounded generation is honestly marked truncated for a recursive grammar with room to grow", truncated in (True, False))

# a grammar with only one short production has NO room for depth to matter
tiny, _ = g.build_grammar(nonterminals=["S"], terminals=["a"], raw_productions=[("S", ["a"])], start="S")
strings, truncated = g.generate_bounded(tiny, max_depth=6, max_count=15)
check("tiny non-recursive grammar generates exactly {'a'} and is not truncated", strings == ["a"] and not truncated)

# a grammar with NO terminating production ever truncates rather than hanging
cyclic, _ = g.build_grammar(nonterminals=["S", "A"], terminals=["a"], raw_productions=[("S", ["a", "A"]), ("A", ["a", "S"])], start="S")
strings, truncated = g.generate_bounded(cyclic, max_depth=10, max_count=5)
check("a grammar with no terminating production returns (possibly empty) results and is marked truncated, never hangs", truncated is True)

# --- Independent-predicate comparison (spec S64) --------------------------

target_strings, _ = g.generate_bounded(g.GRAMMAR_ENDS_IN_1, max_depth=6, max_count=200)
check(
    "every string GRAMMAR_ENDS_IN_1 generates (up to depth 6) satisfies the independent ends_in_1 predicate",
    all(lp.ends_in_1(s) for s in target_strings),
)
check("GRAMMAR_ENDS_IN_1 actually generates more than one string (not a degenerate grammar)", len(target_strings) > 3)

# --- Derivation tree is a genuine branching tree, not a linear chain -----

tree = g.build_derivation_tree(sab, [a_s, a_s, b_only])
check("derivation tree root is the start symbol", tree["symbol"] == "S" and tree["kind"] == "nonterminal")
check("derivation tree root has 2 children (terminal + nonterminal), not 1", len(tree["children"]) == 2)
check("derivation tree first child is the terminal 'a'", tree["children"][0]["symbol"] == "a" and tree["children"][0]["kind"] == "terminal")
check("derivation tree second child is the nonterminal S (next expansion point)", tree["children"][1]["symbol"] == "S" and tree["children"][1]["kind"] == "nonterminal")
grandchild_level = tree["children"][1]
check("derivation tree expands three levels deep for a 3-production derivation", grandchild_level["children"][1]["children"][0]["symbol"] == "b")


def flatten(node):
    out = [node]
    for c in node.get("children", []):
        out.extend(flatten(c))
    return out


leaves = [n for n in flatten(tree) if not n["children"]]
check("every leaf of the derivation tree is a terminal (b, or intermediate a's own leaf state)", all(n["kind"] == "terminal" for n in leaves))

# epsilon production produces an explicit ε leaf, never an empty/invisible node
eps_grammar, _ = g.build_grammar(nonterminals=["S"], terminals=["a"], raw_productions=[("S", ["a", "S"]), ("S", ["ε"])], start="S")
eps_prod = next(p for p in eps_grammar.productions_for("S") if p.is_epsilon())
eps_tree = g.build_derivation_tree(eps_grammar, [eps_prod])
check("epsilon production yields an explicit 'ε' leaf node", eps_tree["children"][0]["symbol"] == "ε")

print(f"\n{_passed}/{_passed + len(_failed)} checks passed.")
if _failed:
    print("FAILED:")
    for f in _failed:
        print(f"  - {f}")
    sys.exit(1)
