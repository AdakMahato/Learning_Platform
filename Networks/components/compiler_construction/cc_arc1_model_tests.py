"""Independent-oracle tests for Compiler Construction Arc 1's
cc_arc1_model.py. Every expected value is hand-specified here, never
derived from the function under test.

Run via:
    python -m components.compiler_construction.cc_arc1_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc1_model as m

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


# --- STRING MODEL -------------------------------------------------------------

check("empty string has length 0", m.string_length(m.EMPTY_STRING) == 0)
check("'a' has length 1", m.string_length("a") == 1)
check("'hello' has length 5", m.string_length("hello") == 5)
check("'compiler' has length 8", m.string_length("compiler") == 8)
check("concatenate('int',' ','x') == 'int x'", m.concatenate("int", " ", "x") == "int x")
check("concatenate('x','=','4') == 'x=4'", m.concatenate("x", "=", "4") == "x=4")
check("concatenate() with one arg returns that arg", m.concatenate("solo") == "solo")
check("concatenate() with no args returns empty string", m.concatenate() == "")
check("'count' is a prefix of 'counter'", m.is_prefix("count", "counter") == True)
check("'xyz' is NOT a prefix of 'counter'", m.is_prefix("xyz", "counter") == False)
check("'er' is a suffix of 'counter'", m.is_suffix("er", "counter") == True)
check("'un' is NOT a suffix of 'counter'", m.is_suffix("un", "counter") == False)
check("'unt' is a substring of 'counter'", m.is_substring("unt", "counter") == True)
check("'xyz' is NOT a substring of 'counter'", m.is_substring("xyz", "counter") == False)
check("empty string is a prefix of every string", m.is_prefix("", "counter") == True)
check("empty string is a substring of every string", m.is_substring("", "counter") == True)
check("all_prefixes('ab') == ('', 'a', 'ab')", m.all_prefixes("ab") == ("", "a", "ab"))
check("all_suffixes('ab') == ('', 'b', 'ab')", m.all_suffixes("ab") == ("", "b", "ab"))
check("all_prefixes('') == ('',)", m.all_prefixes("") == ("",))


# --- ALPHABET MODEL -------------------------------------------------------------

one_sym = m.generate_strings(("a",), 3)
check("one-symbol alphabet length 0 is just epsilon", one_sym[0] == [""])
check("one-symbol alphabet length 1 is ['a']", one_sym[1] == ["a"])
check("one-symbol alphabet length 2 is ['aa']", one_sym[2] == ["aa"])
check("one-symbol alphabet length 3 is ['aaa']", one_sym[3] == ["aaa"])

two_sym = m.generate_strings(("a", "b"), 2)
check("two-symbol alphabet length 0 is epsilon", two_sym[0] == [""])
check("two-symbol alphabet length 1 is ['a','b']", two_sym[1] == ["a", "b"])
check("two-symbol alphabet length 2 has all 4 combinations",
      set(two_sym[2]) == {"aa", "ab", "ba", "bb"}, str(two_sym[2]))
check("two-symbol alphabet length 2 has exactly 4 strings", len(two_sym[2]) == 4)

check("count_strings_of_length(2, 3) == 8", m.count_strings_of_length(2, 3) == 8)
check("count_strings_of_length(1, 5) == 1", m.count_strings_of_length(1, 5) == 1)

try:
    m.generate_strings((), 2)
    check("empty alphabet raises ValueError", False)
except ValueError:
    check("empty alphabet raises ValueError", True)

try:
    m.generate_strings(("a", "b"), m.MAX_ALPHABET_GENERATION_LENGTH + 1)
    check("exceeding the generation safety cap raises ValueError", False)
except ValueError:
    check("exceeding the generation safety cap raises ValueError", True)

try:
    m.generate_strings(("a",), -1)
    check("negative max_length raises ValueError", False)
except ValueError:
    check("negative max_length raises ValueError", True)


# --- LANGUAGE MEMBERSHIP (toy rules) --------------------------------------------

check("'A' ends in A", m.toy_membership("ends_in_a", "A") is True)
check("'BA' ends in A", m.toy_membership("ends_in_a", "BA") is True)
check("'AB' does NOT end in A", m.toy_membership("ends_in_a", "AB") is False)
check("'BBB' does NOT end in A", m.toy_membership("ends_in_a", "BBB") is False)
check("empty string does NOT end in A", m.toy_membership("ends_in_a", "") is False)

check("'A' begins with A", m.toy_membership("begins_with_a", "A") is True)
check("'BA' does NOT begin with A", m.toy_membership("begins_with_a", "BA") is False)

check("'AB' contains exactly one B", m.toy_membership("contains_exactly_one_b", "AB") is True)
check("'BBB' does NOT contain exactly one B (has 3)", m.toy_membership("contains_exactly_one_b", "BBB") is False)
check("'AA' does NOT contain exactly one B (has 0)", m.toy_membership("contains_exactly_one_b", "AA") is False)

check("'AA' has length exactly two", m.toy_membership("length_is_two", "AA") is True)
check("'A' does NOT have length exactly two", m.toy_membership("length_is_two", "A") is False)
check("'BBA' does NOT have length exactly two", m.toy_membership("length_is_two", "BBA") is False)

try:
    m.toy_membership("nonexistent_rule", "A")
    check("unknown toy rule id raises ValueError", False)
except ValueError:
    check("unknown toy rule id raises ValueError", True)

check("detective rule: 'ABA' starts and ends the same", m.toy_membership(m.DETECTIVE_RULE.id, "ABA") is True)
check("detective rule: 'AB' does NOT start and end the same", m.toy_membership(m.DETECTIVE_RULE.id, "AB") is False)
check("detective rule: single-char 'A' starts and ends the same (trivially)", m.toy_membership(m.DETECTIVE_RULE.id, "A") is True)
check("detective rule: empty string does not start/end the same (no symbols)", m.toy_membership(m.DETECTIVE_RULE.id, "") is False)


# --- FORGELANG CLASSIFICATION ---------------------------------------------------

check("'int' -> KEYWORD", m.classify_lexeme("int") == m.TOKEN_CATEGORY_KEYWORD)
check("'print' -> KEYWORD", m.classify_lexeme("print") == m.TOKEN_CATEGORY_KEYWORD)
check("'x' -> IDENTIFIER", m.classify_lexeme("x") == m.TOKEN_CATEGORY_IDENTIFIER)
check("'counter2' -> IDENTIFIER", m.classify_lexeme("counter2") == m.TOKEN_CATEGORY_IDENTIFIER)
check("'_temp' -> IDENTIFIER", m.classify_lexeme("_temp") == m.TOKEN_CATEGORY_IDENTIFIER)
check("'2x' -> INVALID (identifiers cannot start with a digit)", m.classify_lexeme("2x") == m.TOKEN_CATEGORY_INVALID)
check("'25' -> INTEGER_LITERAL", m.classify_lexeme("25") == m.TOKEN_CATEGORY_INTEGER_LITERAL)
check("'25abc' -> NOT a valid integer literal (INVALID)", m.classify_lexeme("25abc") == m.TOKEN_CATEGORY_INVALID)
check("'+' -> OPERATOR", m.classify_lexeme("+") == m.TOKEN_CATEGORY_OPERATOR)
check("'=' -> OPERATOR", m.classify_lexeme("=") == m.TOKEN_CATEGORY_OPERATOR)
check("';' -> DELIMITER", m.classify_lexeme(";") == m.TOKEN_CATEGORY_DELIMITER)
check("'(' -> DELIMITER", m.classify_lexeme("(") == m.TOKEN_CATEGORY_DELIMITER)
check("')' -> DELIMITER", m.classify_lexeme(")") == m.TOKEN_CATEGORY_DELIMITER)
check("'Print' -> IDENTIFIER, NOT the keyword 'print' (case-sensitive)",
      m.classify_lexeme("Print") == m.TOKEN_CATEGORY_IDENTIFIER)
check("'PRINT' -> IDENTIFIER, not keyword", m.classify_lexeme("PRINT") == m.TOKEN_CATEGORY_IDENTIFIER)
check("'printer' -> IDENTIFIER (longer than the keyword, not equal to it)",
      m.classify_lexeme("printer") == m.TOKEN_CATEGORY_IDENTIFIER)
check("'int2' -> IDENTIFIER", m.classify_lexeme("int2") == m.TOKEN_CATEGORY_IDENTIFIER)
check("'//' -> COMMENT_START", m.classify_lexeme("//") == m.TOKEN_CATEGORY_COMMENT_START)
check("is_valid_identifier('') is False", m.is_valid_identifier("") is False)
check("is_integer_literal('') is False", m.is_integer_literal("") is False)

mission13 = m.mission_1_3_expected_categories()
check("mission 1.3 lexeme sequence has 7 entries", len(mission13) == 7)
check("mission 1.3: 'int' classifies as KEYWORD", dict(mission13)["int"] == m.TOKEN_CATEGORY_KEYWORD)
check("mission 1.3: 'total' classifies as IDENTIFIER", dict(mission13)["total"] == m.TOKEN_CATEGORY_IDENTIFIER)
check("mission 1.3: '25' classifies as INTEGER_LITERAL", dict(mission13)["25"] == m.TOKEN_CATEGORY_INTEGER_LITERAL)


# --- RULE CONFLICT ANALYSIS -------------------------------------------------------

r_print = m.analyze_fragment("print")
check("'print' analysis classifies as KEYWORD", r_print.final_classification == m.TOKEN_CATEGORY_KEYWORD)
check("'print' analysis is not flagged hypothetical", r_print.is_hypothetical_extension is False)

r_print2 = m.analyze_fragment("print2")
check("'print2' analysis classifies as IDENTIFIER (the keyword trap)", r_print2.final_classification == m.TOKEN_CATEGORY_IDENTIFIER)
check("'print2' analysis notes mention the keyword prefix relationship",
      any("keyword" in n.lower() for n in r_print2.candidate_notes), str(r_print2.candidate_notes))

r_printer = m.analyze_fragment("printer")
check("'printer' analysis classifies as IDENTIFIER", r_printer.final_classification == m.TOKEN_CATEGORY_IDENTIFIER)

r_2print = m.analyze_fragment("2print")
check("'2print' analysis classifies as INVALID", r_2print.final_classification == m.TOKEN_CATEGORY_INVALID)

r_slash = m.analyze_fragment("/")
check("'/' analysis classifies as OPERATOR", r_slash.final_classification == m.TOKEN_CATEGORY_OPERATOR)
check("'/' analysis is not flagged hypothetical", r_slash.is_hypothetical_extension is False)

r_comment = m.analyze_fragment("//")
check("'//' analysis classifies as COMMENT_START", r_comment.final_classification == m.TOKEN_CATEGORY_COMMENT_START)

r_eq_eq = m.analyze_fragment("==")
check("'==' analysis is flagged as a hypothetical, non-V0 extension", r_eq_eq.is_hypothetical_extension is True)
check("'==' analysis notes explicitly say it's not part of V0",
      any("not currently part of forgelang v0" in n.lower() for n in r_eq_eq.candidate_notes), str(r_eq_eq.candidate_notes))

r_invalid_ident = m.analyze_fragment("2x")
check("'2x' analysis classifies as INVALID", r_invalid_ident.final_classification == m.TOKEN_CATEGORY_INVALID)


# --- SPECIFICATION VALIDATOR -----------------------------------------------------

_complete_contract = {
    "keywords": ["int", "print"], "identifier_rule": "letter/_ start, then letter/digit/_",
    "literal_rules": ["decimal digits"], "operators": ["+", "-", "*", "/", "="],
    "delimiters": ["(", ")", ";"], "comment_rule": "//", "whitespace_rule": "space/tab/newline",
}
check("a complete valid specification has zero issues", m.validate_contract(_complete_contract, True) == [])

_missing_identifier = dict(_complete_contract)
_missing_identifier["identifier_rule"] = None
issues = m.validate_contract(_missing_identifier, True)
check("missing identifier rule is flagged", any("identifier rule" in i.lower() for i in issues), str(issues))

_missing_keyword = dict(_complete_contract)
_missing_keyword["keywords"] = []
issues = m.validate_contract(_missing_keyword, True)
check("missing keyword rule is flagged", any("keyword rule" in i.lower() for i in issues), str(issues))

_missing_literal = dict(_complete_contract)
_missing_literal["literal_rules"] = []
issues = m.validate_contract(_missing_literal, True)
check("missing literal rule is flagged", any("literal rule" in i.lower() for i in issues), str(issues))

_missing_comment = dict(_complete_contract)
_missing_comment["comment_rule"] = None
issues = m.validate_contract(_missing_comment, True)
check("missing comment rule is flagged", any("comment convention" in i.lower() for i in issues), str(issues))

_missing_whitespace = dict(_complete_contract)
_missing_whitespace["whitespace_rule"] = None
issues = m.validate_contract(_missing_whitespace, True)
check("missing whitespace rule is flagged", any("whitespace convention" in i.lower() for i in issues), str(issues))

issues = m.validate_contract(_complete_contract, None)
check("missing case-sensitivity declaration is flagged", any("case-sensitivity" in i.lower() for i in issues), str(issues))

_duplicate_contract = dict(_complete_contract)
_duplicate_contract["operators"] = ["+", "-", "*", "/", "=", "int"]
issues = m.validate_contract(_duplicate_contract, True)
check("duplicate category ('int' as both keyword and operator) is flagged",
      any("duplicate category" in i.lower() for i in issues), str(issues))

_consistent_examples = {"valid": [{"text": "x", "note": ""}], "invalid": [{"text": "2x", "note": ""}], "boundary": []}
check("consistent examples produce zero issues", m.check_example_consistency(_consistent_examples) == [])

_inconsistent_examples = {"valid": [{"text": "2x", "note": ""}], "invalid": [], "boundary": []}
issues = m.check_example_consistency(_inconsistent_examples)
check("an example marked valid but actually invalid is flagged",
      any("2x" in i for i in issues), str(issues))

_inconsistent_invalid = {"valid": [], "invalid": [{"text": "x", "note": ""}], "boundary": []}
issues = m.check_example_consistency(_inconsistent_invalid)
check("an example marked invalid but actually valid (IDENTIFIER) is flagged",
      any("x" in i and "IDENTIFIER" in i for i in issues), str(issues))


# --- DIFF MODEL --------------------------------------------------------------------

check("diffing identical contracts produces no changes", m.diff_contracts(_complete_contract, _complete_contract) == {})

_after_one_change = dict(_complete_contract)
_after_one_change["identifier_rule"] = "letters and numbers only"
diff = m.diff_contracts(_complete_contract, _after_one_change)
check("a one-field change produces exactly one diff entry", list(diff.keys()) == ["identifier_rule"], str(diff))
check("the diff entry records the correct before/after values",
      diff["identifier_rule"]["before"] == "letter/_ start, then letter/digit/_"
      and diff["identifier_rule"]["after"] == "letters and numbers only")

_after_two_changes = dict(_complete_contract)
_after_two_changes["identifier_rule"] = "changed"
_after_two_changes["comment_rule"] = "changed too"
diff2 = m.diff_contracts(_complete_contract, _after_two_changes)
check("a two-field change produces exactly two diff entries", set(diff2.keys()) == {"identifier_rule", "comment_rule"})

reclassified = m.reclassify_examples_after_change(["x", "2x", "print"])
check("reclassify_examples_after_change reflects the real current classification",
      reclassified == {"x": m.TOKEN_CATEGORY_IDENTIFIER, "2x": m.TOKEN_CATEGORY_INVALID, "print": m.TOKEN_CATEGORY_KEYWORD})


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
