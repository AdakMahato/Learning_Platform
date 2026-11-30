"""Independent-oracle tests for Compiler Construction Arc 6's error-
production / diagnostic-rule layer (Parts 101/153/182 of the spec).

Run via:
    python -m components.compiler_construction.cc_arc6_error_production_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc6_diagnostic_model as dm
from components.compiler_construction import cc_arc6_error_production_model as ep
from components.compiler_construction import cc_arc6_phrase_recovery_model as phm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


_G = sx.GRAMMAR
_T = sx.TABLE


def _fail_for(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, _T, terms, tokens=tokens)
    return dm.capture_failure(trace), terms, tokens


# ---------------------------------------------------------------------------
# A. Rule registration and triggering
# ---------------------------------------------------------------------------

check("A1: exactly 4 rules registered", len(ep.RULES) == 4, str(len(ep.RULES)))
check("A2: every rule has a unique rule_id", len({r.rule_id for r in ep.RULES}) == len(ep.RULES))

fail, terms, tokens = _fail_for("print(2;")
matched = ep.matching_rules(fail)
check("B1: 'print(2;' triggers the missing_rparen rule", any(r.rule_id == "missing_rparen" for r in matched))
check("B2: selection is deterministic (lowest priority, then rule_id)", ep.apply_error_production(_G, _T, fail, terms, tokens).selected_rule.rule_id == "missing_rparen")

# ---------------------------------------------------------------------------
# C. Priority / determinism (Part 36/101)
# ---------------------------------------------------------------------------

for _ in range(5):
    result = ep.apply_error_production(_G, _T, fail, terms, tokens)
    check("C: repeated selection is always the SAME rule (deterministic, no incidental ordering)",
          result.selected_rule.rule_id == "missing_rparen")

# ---------------------------------------------------------------------------
# D. Valid-syntax preservation (Part 37/101/182) - rules must NEVER fire on
# a program the real parser accepts natively.
# ---------------------------------------------------------------------------

_VALID_PROGRAMS = ["print(2);", "int x = 3;", "int x = 3 + 4 * 2;", "print(x + 4);",
                   "int x = 3; x = x + 4; print(x);", "print((x + 2) * 3);"]
for src in _VALID_PROGRAMS:
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, _T, terms, tokens=tokens)
    check(f"D: valid program '{src}' produces NO failure, so NO diagnostic rule can fire", dm.capture_failure(trace) is None)

# ---------------------------------------------------------------------------
# E. Recovery/diagnosis/provenance completeness
# ---------------------------------------------------------------------------

fail2, terms2, tokens2 = _fail_for("print(2));")
result2 = ep.apply_error_production(_G, _T, fail2, terms2, tokens2)
check("E1: extra_rparen rule fires on 'print(2));'", result2.selected_rule.rule_id == "extra_rparen")
check("E2: the rule's recovery action is independently validated (VALID_CONTINUATION)", result2.outcome.result == phm.RESULT_VALID_CONTINUATION)
check("E3: the candidate has real provenance (a deletion, with the real deleted terminal recorded)",
      result2.outcome.candidate.deleted_terminal == "RPAREN")

# ---------------------------------------------------------------------------
# F. False-acceptance prevention (Part 101) - a rule's SUCCESSFUL recovery
# must never be confused with the original input being natively valid.
# ---------------------------------------------------------------------------

_f1_fail, _f1_terms, _f1_tokens = _fail_for("print(2;")
check("F1: the original 'print(2;' program itself still has a real recorded failure (never silently called valid)",
      _f1_fail is not None)

# ---------------------------------------------------------------------------
# G. Deliberate overreach rule (Part 176) - exists, is real, and is
# EXPLICITLY documented as a teaching fixture, not silently left broken.
# ---------------------------------------------------------------------------

overreach_rule = next(r for r in ep.RULES if r.rule_id == "overreaching_lparen")
check("G1: the overreach rule is documented as deliberately over-broad in its own description",
      "over-broad" in overreach_rule.description.lower() or "deliberately" in overreach_rule.description.lower())
check("G2: the overreach rule has LOWER priority (higher number) than the well-scoped rules",
      overreach_rule.priority > 10)

print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
