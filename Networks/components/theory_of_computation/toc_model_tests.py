"""Standalone, dependency-free correctness tests for toc_model.py.

Run: python -m components.theory_of_computation.toc_model_tests

No Streamlit import anywhere in this file (matches toc_model.py itself) -
these are pure-Python fixtures with independently-computed expected
values, not calls back into the same function whose output they check
(spec S91 "independent expected results").
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is not None and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_model as m

_failures: list[str] = []
_total = 0


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if condition:
        print(f"PASS  {name}")
    else:
        print(f"FAIL  {name}  {detail}")
        _failures.append(name)


def run() -> None:
    # --- Alphabet -----------------------------------------------------
    m.validate_alphabet(["0", "1"])  # must not raise
    _check("alphabet: valid alphabet accepted", True)

    for bad in ([], ["0", "0"], ["ab"], [1]):
        try:
            m.validate_alphabet(bad)  # type: ignore[arg-type]
            _check(f"alphabet: rejects {bad!r}", False, "did not raise")
        except ValueError:
            _check(f"alphabet: rejects {bad!r}", True)

    # --- Strings --------------------------------------------------------
    _check("string: epsilon valid over any alphabet", m.is_valid_string("", ["a", "b"]))
    _check("string: valid string accepted", m.is_valid_string("aab", ["a", "b"]))
    _check("string: invalid symbol rejected", not m.is_valid_string("abc", ["a", "b"]))
    _check("length: |epsilon| == 0", m.string_length(m.EPSILON) == 0)
    _check("length: |10110| == 5", m.string_length("10110") == 5)
    _check("tokenize: epsilon -> []", m.tokenize(m.EPSILON) == [])
    _check("tokenize: '101' -> ['1','0','1']", m.tokenize("101") == ["1", "0", "1"])

    # --- Epsilon / empty-set / singleton test matrix (spec S64) --------
    _check("|ε| == 0", len(m.EPSILON) == 0)
    _check("ε is a string (type str)", isinstance(m.EPSILON, str))
    levels = m.sigma_star_by_length(["0", "1"], 2)
    _check("ε belongs to Sigma*", m.EPSILON in levels[0])
    rule_evenlen = m.Rule(m.RULE_EVEN_LENGTH)
    _check("ε may belong to a language (even length)", m.evaluate_rule(m.EPSILON, rule_evenlen))
    rule_oddlen = m.Rule(m.RULE_ODD_LENGTH)
    _check("ε may NOT belong to a language (odd length)", not m.evaluate_rule(m.EPSILON, rule_oddlen))
    _check("∅ has zero elements", len(m.EMPTY_SET) == 0)
    _check("{ε} has exactly one element", len(m.SINGLETON_EPSILON) == 1)
    _check("{ε} != ∅", m.SINGLETON_EPSILON != m.EMPTY_SET)
    _check("ε != ∅ (different types entirely)", m.EPSILON != m.EMPTY_SET)

    # --- Sigma-star test matrix (spec S65) ------------------------------
    for k, alphabet in [(1, ["a"]), (2, ["a", "b"]), (3, ["a", "b", "c"])]:
        levels = m.sigma_star_by_length(alphabet, 3)
        for n in range(4):
            expected_count = k ** n
            _check(f"Sigma*: |Sigma|={k}, length {n} has {expected_count} strings",
                   len(levels[n]) == expected_count, f"got {len(levels[n])}")
            _check(f"Sigma*: length {n} strings use only alphabet symbols (k={k})",
                   all(m.is_valid_string(w, alphabet) for w in levels[n]))
            _check(f"Sigma*: length {n} strings are unique (k={k})",
                   len(set(levels[n])) == len(levels[n]))
    levels_det_a = m.sigma_star_by_length(["0", "1"], 3)
    levels_det_b = m.sigma_star_by_length(["0", "1"], 3)
    _check("Sigma*: generation is deterministic", levels_det_a == levels_det_b)
    _check("Sigma*: level 0 is exactly [epsilon]", m.sigma_star_by_length(["a", "b"], 0)[0] == [m.EPSILON])
    _check("count_strings_of_length matches |Sigma|^n", m.count_strings_of_length(2, 5) == 32)

    # --- Membership / independent fixtures (spec S91) -------------------
    # "1011" -> four 1s -> even -> belongs to Case A's language (independently verified: 1,0,1,1 has three 1s... recompute carefully below.)
    even_ones = m.Rule(m.RULE_EVEN_COUNT, {"symbol": "1"})
    _check("independent fixture: '1011' has three 1s -> odd -> NOT in even-1s language",
           m.evaluate_rule("1011", even_ones) is False, "1011 has three 1s (odd)")
    _check("independent fixture: '110101' has four 1s -> even -> IN even-1s language",
           m.evaluate_rule("110101", even_ones) is True)
    _check("independent fixture: '0' has zero 1s -> even -> IN even-1s language",
           m.evaluate_rule("0", even_ones) is True)

    # --- Concatenation ----------------------------------------------------
    _check("concatenate('ab','101') == 'ab101'", m.concatenate("ab", "101") == "ab101")
    _check("concatenate is order-sensitive", m.concatenate("a", "b") != m.concatenate("b", "a"))
    w, v = "ab", "101"
    _check("|wv| == |w| + |v|", len(m.concatenate(w, v)) == len(w) + len(v))

    # --- Rule evaluator edge cases (spec S66) ---------------------------
    even_1 = m.Rule(m.RULE_EVEN_COUNT, {"symbol": "1"})
    # Independently counted: "" -> 0 ones (even); "0" -> 0 (even); "1" -> 1 (odd);
    # "11" -> 2 (even); "101" -> 2 (even, positions 0 and 2).
    for w, expected in [("", True), ("0", True), ("1", False), ("11", True), ("101", True)]:
        _check(f"EVEN_COUNT('{w}') == {expected}", m.evaluate_rule(w, even_1) == expected)

    starts_a = m.Rule(m.RULE_STARTS_WITH, {"prefix": "a"})
    for w, expected in [("", False), ("a", True), ("b", False), ("aa", True), ("ba", False)]:
        _check(f"STARTS_WITH('{w}', 'a') == {expected}", m.evaluate_rule(w, starts_a) == expected)

    ends_a = m.Rule(m.RULE_ENDS_WITH, {"suffix": "a"})
    for w, expected in [("", False), ("a", True), ("b", False), ("ab", False), ("ba", True)]:
        _check(f"ENDS_WITH('{w}', 'a') == {expected}", m.evaluate_rule(w, ends_a) == expected)

    exact_2a = m.Rule(m.RULE_EXACT_COUNT, {"symbol": "a", "n": 2})
    for w, expected in [("bb", False), ("ab", False), ("aab", True), ("aaab", False)]:
        _check(f"EXACT_COUNT('{w}', a, 2) == {expected}", m.evaluate_rule(w, exact_2a) == expected)

    contains_ab = m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "ab"})
    for w, expected in [("", False), ("ab", True), ("aab", True), ("aba", True),
                        ("baab", True), ("ba", False)]:
        _check(f"CONTAINS_PATTERN('{w}', 'ab') == {expected}", m.evaluate_rule(w, contains_ab) == expected)

    even_len = m.Rule(m.RULE_EVEN_LENGTH)
    for w, expected in [("", True), ("a", False), ("aa", True), ("aaa", False), ("aaaa", True)]:
        _check(f"EVEN_LENGTH('{w}') == {expected}", m.evaluate_rule(w, even_len) == expected)

    starts_and_ends = m.Rule(m.RULE_STARTS_AND_ENDS_WITH, {"prefix": "a", "suffix": "b"})
    for w, expected in [("ab", True), ("a", False), ("b", False), ("aab", True), ("ba", False)]:
        _check(f"STARTS_AND_ENDS_WITH('{w}') == {expected}", m.evaluate_rule(w, starts_and_ends) == expected)

    # --- describe_rule / explain_membership never raise, always non-empty
    for rule in [even_1, starts_a, ends_a, exact_2a, contains_ab, even_len, starts_and_ends]:
        desc = m.describe_rule(rule)
        _check(f"describe_rule non-empty for {rule.rule_type}", bool(desc.strip()))
        reasoning = m.explain_membership("ab", rule)
        _check(f"explain_membership non-empty for {rule.rule_type}", bool(reasoning.strip()))

    # --- Counterexample search --------------------------------------------
    hyp_wrong = m.Rule(m.RULE_ODD_COUNT, {"symbol": "1"})  # deliberately wrong vs even_1
    ce = m.find_counterexample(hyp_wrong, even_1, ["0", "1"], max_length=4)
    _check("find_counterexample finds a real disagreement", ce is not None and m.evaluate_rule(ce, hyp_wrong) != m.evaluate_rule(ce, even_1))
    ce_none = m.find_counterexample(even_1, even_1, ["0", "1"], max_length=4)
    _check("find_counterexample returns None for identical rules", ce_none is None)

    # --- Attack-candidate generation: deterministic, never empty --------
    for rule in [even_1, starts_a, ends_a, exact_2a, contains_ab, even_len, starts_and_ends]:
        alphabet = ["a", "b"] if rule.rule_type != m.RULE_EVEN_COUNT else ["0", "1"]
        cands_a = m.generate_attack_candidates(rule, alphabet)
        cands_b = m.generate_attack_candidates(rule, alphabet)
        _check(f"generate_attack_candidates deterministic for {rule.rule_type}", cands_a == cands_b)
        _check(f"generate_attack_candidates non-empty for {rule.rule_type}", len(cands_a) > 0)
        _check(f"generate_attack_candidates strings valid over alphabet for {rule.rule_type}",
               all(m.is_valid_string(w, alphabet) for w in cands_a))

    # --- Language cases: internally consistent ---------------------------
    for case in m.ALL_CASES.values():
        m.validate_alphabet(case.alphabet)
        _check(f"{case.id}: specimens all valid over its own alphabet",
               all(m.is_valid_string(w, case.alphabet) for w in case.specimens))
        _check(f"{case.id}: specimens are non-empty (no epsilon before it's taught)",
               all(w != m.EPSILON for w in case.specimens))
        _check(f"{case.id}: mission examples are not a single-class trap (both verdicts occur)",
               len({m.evaluate_rule(w, case.hidden_rule) for w in case.specimens}) == 2)

    # --- Dimension menu / rule builder round-trip ------------------------
    rule_from_ui = m.build_rule_from_selection("symbol_count", comparator="even", symbol="1", n=None)
    _check("build_rule_from_selection(symbol_count, even) matches RULE_EVEN_COUNT", rule_from_ui == even_1)
    rule_from_ui2 = m.build_rule_from_selection("starts_with", prefix="a")
    _check("build_rule_from_selection(starts_with) matches RULE_STARTS_WITH", rule_from_ui2 == starts_a)

    print()
    print(f"{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"FAILURES: {_failures}")
        sys.exit(1)


if __name__ == "__main__":
    run()
