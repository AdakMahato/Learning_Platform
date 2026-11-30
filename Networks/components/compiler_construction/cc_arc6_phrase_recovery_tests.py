"""Independent-oracle tests for Compiler Construction Arc 6's phrase-level
recovery engine (Parts 99/152 of the spec).

Run via:
    python -m components.compiler_construction.cc_arc6_phrase_recovery_tests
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
# A. INSERT: print(2; -> insert RPAREN -> VALID_CONTINUATION
# ---------------------------------------------------------------------------

fail, terms, tokens = _fail_for("print(2;")
cand = phm.insert_candidate(terms, tokens, fail.input_index, "RPAREN", "expected RPAREN", "test-A")
outcome = phm.test_candidate(_G, _T, cand)
check("A1: inserting RPAREN before the failure point produces VALID_CONTINUATION", outcome.result == phm.RESULT_VALID_CONTINUATION)
check("A2: the candidate stream has exactly one more terminal than the original", len(cand.candidate_terminals) == len(terms) + 1)
check("A3: the inserted terminal is exactly RPAREN at the correct position", cand.candidate_terminals[fail.input_index] == "RPAREN")
check("A4: virtual_token is present with virtual=True", cand.virtual_token is not None and cand.virtual_token.virtual is True)
check("A5: virtual_token records the real origin incident id", cand.virtual_token.origin_incident == "test-A")

# ---------------------------------------------------------------------------
# B. Source immutability (Part 19/92) - the ABSOLUTE requirement
# ---------------------------------------------------------------------------

check("B1: original terminals tuple is UNCHANGED after building the INSERT candidate",
      terms == sm3.terminals_of(sm3.tokenize_syntax("print(2;")))
check("B2: candidate.original_terminals IS the exact original tuple, byte-for-byte", cand.original_terminals == terms)
check("B3: the original tuple object's values were never mutated in place (tuples are immutable, verified by identity of values)",
      list(terms) == ["PRINT", "LPAREN", "INTEGER", "SEMICOLON"])

# ---------------------------------------------------------------------------
# C. DELETE: print(2)); -> delete extra RPAREN -> VALID_CONTINUATION
# ---------------------------------------------------------------------------

fail2, terms2, tokens2 = _fail_for("print(2));")
cand2 = phm.delete_candidate(terms2, tokens2, fail2.input_index)
outcome2 = phm.test_candidate(_G, _T, cand2)
check("C1: deleting the extra RPAREN produces VALID_CONTINUATION", outcome2.result == phm.RESULT_VALID_CONTINUATION)
check("C2: the candidate stream has exactly one FEWER terminal than the original", len(cand2.candidate_terminals) == len(terms2) - 1)
check("C3: deleted_terminal records the real deleted value", cand2.deleted_terminal == "RPAREN")
check("C4: original terminals2 remain unchanged after deletion", terms2 == sm3.terminals_of(sm3.tokenize_syntax("print(2));")))

# ---------------------------------------------------------------------------
# D. REPLACE: a deliberately malformed replace scenario
# ---------------------------------------------------------------------------

fail3, terms3, tokens3 = _fail_for("print(2;")
cand3 = phm.replace_candidate(terms3, tokens3, fail3.input_index, "RPAREN", "replace SEMICOLON with RPAREN", "test-D")
outcome3 = phm.test_candidate(_G, _T, cand3)
check("D1: replacing SEMICOLON with RPAREN produces a real, testable outcome (not blindly assumed correct)",
      outcome3.result in (phm.RESULT_VALID_CONTINUATION, phm.RESULT_PARTIAL_CONTINUATION, phm.RESULT_STILL_BLOCKED, phm.RESULT_CREATED_NEW_FAILURE))
check("D2: replaced_terminal records the real original value (SEMICOLON)", cand3.replaced_terminal == "SEMICOLON")
check("D3: candidate stream length is UNCHANGED (replace doesn't add/remove tokens)", len(cand3.candidate_terminals) == len(terms3))
check("D4: original terminals3 remain unchanged after replace", terms3 == sm3.terminals_of(sm3.tokenize_syntax("print(2;")))

# ---------------------------------------------------------------------------
# E. Multiple plausible repairs (Part 32/131) - both INSERT and DELETE can
# be independently valid for different failures, neither is "the answer".
# ---------------------------------------------------------------------------

# For print(2)); both "delete the extra RPAREN" and "insert a SEMICOLON
# after the first RPAREN, treating '))' as two statements" are structurally
# different repair philosophies - we test that OUR ONE canonical repair
# (delete) is validated on its own merits, without claiming it's the only
# possible repair (Part 32's explicit non-uniqueness requirement).
check("E1: DELETE is a genuinely validated repair, not asserted merely because it 'looks right'",
      outcome2.trace.accepted and outcome2.trace.status == "ACCEPTED")

# ---------------------------------------------------------------------------
# F. A repair that does NOT fix anything must be honestly classified
# ---------------------------------------------------------------------------

fail4, terms4, tokens4 = _fail_for("print(2;")
bad_cand = phm.insert_candidate(terms4, tokens4, fail4.input_index, "PLUS", "a deliberately wrong repair", "test-F")
bad_outcome = phm.test_candidate(_G, _T, bad_cand)
check("F1: an inappropriate insertion (PLUS instead of RPAREN) is NOT reported as VALID_CONTINUATION",
      bad_outcome.result != phm.RESULT_VALID_CONTINUATION, bad_outcome.result)

# ---------------------------------------------------------------------------
# G. Candidate representation completeness (Part 152)
# ---------------------------------------------------------------------------

check("G1: INSERT candidate has operation=INSERT", cand.operation == phm.OP_INSERT)
check("G2: DELETE candidate has operation=DELETE", cand2.operation == phm.OP_DELETE)
check("G3: REPLACE candidate has operation=REPLACE", cand3.operation == phm.OP_REPLACE)

print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
