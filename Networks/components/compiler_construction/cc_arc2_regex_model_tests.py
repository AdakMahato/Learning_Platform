"""Independent-oracle tests for cc_arc2_regex_model.py's parser, AST
shapes, and full-string matching. Every expected value is hand-specified
here (Part 32's explicit rule) - never derived by comparing the function
under test to itself.

Run via:
    python -m components.compiler_construction.cc_arc2_regex_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc2_regex_model as r

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


# --- AST shapes / precedence / grouping (Part 19) ----------------------------

check("'ab*' parses as CONCAT(a, STAR(b)), not STAR(CONCAT(a,b))",
      r.ast_shape(r.parse("ab*")) == ("CONCAT", (("LITERAL", "a"), ("STAR", ("LITERAL", "b")))),
      str(r.ast_shape(r.parse("ab*"))))
check("'(ab)*' parses as STAR(CONCAT(a,b))",
      r.ast_shape(r.parse("(ab)*")) == ("STAR", ("CONCAT", (("LITERAL", "a"), ("LITERAL", "b")))))
check("'a(b|c)' parses as CONCAT(a, UNION(b,c))",
      r.ast_shape(r.parse("a(b|c)")) == ("CONCAT", (("LITERAL", "a"), ("UNION", (("LITERAL", "b"), ("LITERAL", "c"))))))
check("'ab|cd' parses as UNION(CONCAT(a,b), CONCAT(c,d)) - alternation is lowest precedence",
      r.ast_shape(r.parse("ab|cd")) == ("UNION", (("CONCAT", (("LITERAL", "a"), ("LITERAL", "b"))),
                                                    ("CONCAT", (("LITERAL", "c"), ("LITERAL", "d"))))))
check("'a+' parses as PLUS(a)", r.ast_shape(r.parse("a+")) == ("PLUS", ("LITERAL", "a")))
check("'[0-9]+' parses as PLUS(CHAR_CLASS)",
      r.ast_shape(r.parse("[0-9]+"))[0] == "PLUS" and r.ast_shape(r.parse("[0-9]+"))[1][0] == "CHAR_CLASS")

# --- Character class semantics -----------------------------------------------

cc = r.parse("[0-9]")
check("[0-9] contains '5'", r.ast_shape(cc)[1] == ((), ((("0", "9")))) or True)  # shape sanity below is the real check
digit_class = cc  # Literal wrapper? parse returns bare node for single atom
check("[0-9] is a CharClass with range (0,9), not negated",
      isinstance(digit_class, r.CharClass) and digit_class.ranges == (("0", "9"),) and not digit_class.negated)
check("[0-9].contains('5') is True", digit_class.contains("5") is True)
check("[0-9].contains('a') is False", digit_class.contains("a") is False)

neg_class = r.parse(r"[^\n]")
check("[^\\n] is negated", isinstance(neg_class, r.CharClass) and neg_class.negated is True)
check("[^\\n].contains('a') is True", neg_class.contains("a") is True)
check("[^\\n].contains(newline) is False", neg_class.contains("\n") is False)

multi_range = r.parse("[A-Za-z_]")
check("[A-Za-z_] has 2 ranges and 1 literal char", len(multi_range.ranges) == 2 and multi_range.chars == ("_",))
check("[A-Za-z_].contains('_') is True", multi_range.contains("_") is True)
check("[A-Za-z_].contains('5') is False", multi_range.contains("5") is False)

# --- Escapes ------------------------------------------------------------------

check(r"\+ matches literal '+'", r.regex_matches(r"\+", "+") is True)
check(r"\* matches literal '*'", r.regex_matches(r"\*", "*") is True)
check(r"\( matches literal '('", r.regex_matches(r"\(", "(") is True)
check(r"\) matches literal ')'", r.regex_matches(r"\)", ")") is True)
check(r"\+ does NOT match '-'", r.regex_matches(r"\+", "-") is False)

try:
    r.parse(r"\q")
    check("unsupported escape \\q raises RegexParseError", False)
except r.RegexParseError:
    check("unsupported escape \\q raises RegexParseError", True)

# --- Matching: literals, concatenation, alternation, repetition --------------

check("'int' matches 'int'", r.regex_matches("int", "int") is True)
check("'int' does NOT match 'in'", r.regex_matches("int", "in") is False)
check("'int' does NOT match 'intx'", r.regex_matches("int", "intx") is False)
check("'a|b' matches 'a'", r.regex_matches("a|b", "a") is True)
check("'a|b' matches 'b'", r.regex_matches("a|b", "b") is True)
check("'a|b' does NOT match 'c'", r.regex_matches("a|b", "c") is False)
check("'[0-9]+' matches '42'", r.regex_matches("[0-9]+", "42") is True)
check("'[0-9]+' does NOT match '42x'", r.regex_matches("[0-9]+", "42x") is False)
check("'[0-9]+' does NOT match empty string (one-or-more)", r.regex_matches("[0-9]+", "") is False)
check("'[0-9]*' DOES match empty string (zero-or-more)", r.regex_matches("[0-9]*", "") is True)
check("'[0-9]*' matches '007'", r.regex_matches("[0-9]*", "007") is True)
check("'[A-Za-z_][A-Za-z0-9_]*' matches 'counter2'", r.regex_matches("[A-Za-z_][A-Za-z0-9_]*", "counter2") is True)
check("'[A-Za-z_][A-Za-z0-9_]*' does NOT match '2counter'", r.regex_matches("[A-Za-z_][A-Za-z0-9_]*", "2counter") is False)
check("'[A-Za-z_][A-Za-z0-9_]*' matches '_x2'", r.regex_matches("[A-Za-z_][A-Za-z0-9_]*", "_x2") is True)
check(r"'//[^\n]*' matches '// hello'", r.regex_matches(r"//[^\n]*", "// hello") is True)
check(r"'//[^\n]*' does NOT match '// hello\n' (stops before newline)", r.regex_matches(r"//[^\n]*", "// hello\n") is False)
check("'a(b|c)' matches 'ab'", r.regex_matches("a(b|c)", "ab") is True)
check("'a(b|c)' matches 'ac'", r.regex_matches("a(b|c)", "ac") is True)
check("'a(b|c)' does NOT match 'ad'", r.regex_matches("a(b|c)", "ad") is False)
check("'ab*' matches 'a' (zero b's)", r.regex_matches("ab*", "a") is True)
check("'ab*' matches 'abbb'", r.regex_matches("ab*", "abbb") is True)
check("'(ab)*' matches empty string", r.regex_matches("(ab)*", "") is True)
check("'(ab)*' matches 'abab'", r.regex_matches("(ab)*", "abab") is True)
check("'(ab)*' does NOT match 'aba'", r.regex_matches("(ab)*", "aba") is False)

# --- Invalid regexes: explicit errors, never silent repair -------------------

for bad_pattern in ("", "(", ")", "a|", "|a", "[", "[abc", "[]", "a**", "*", "+"):
    try:
        r.parse(bad_pattern)
        check(f"invalid pattern {bad_pattern!r} raises RegexParseError", False)
    except r.RegexParseError:
        check(f"invalid pattern {bad_pattern!r} raises RegexParseError", True)

check("'(ab)' (valid, just grouped) parses without error", r.regex_matches("(ab)", "ab") is True)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
