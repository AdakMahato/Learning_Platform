"""Compiler Construction Arc 1's domain models: pure data and pure
functions, no Streamlit - string/alphabet operations, a small parameterized
toy-language membership engine, ForgeLang V0's frozen lexical
classification rules, rule-conflict analysis, and a real language-contract
consistency validator/diff. Every rendering component in this arc reads
from here; tests in cc_arc1_model_tests.py check every one of these
independently.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# String model (Mission 1.2). Deliberately explicit, no Python string-
# method shortcuts hidden behind the API - each function is named after
# the formal concept it teaches.
# ---------------------------------------------------------------------------

EMPTY_STRING = ""


def string_length(s: str) -> int:
    return len(s)


def concatenate(*parts: str) -> str:
    return "".join(parts)


def is_prefix(candidate: str, s: str) -> bool:
    return s.startswith(candidate)


def is_suffix(candidate: str, s: str) -> bool:
    return s.endswith(candidate)


def is_substring(candidate: str, s: str) -> bool:
    return candidate in s


def all_prefixes(s: str) -> tuple[str, ...]:
    return tuple(s[:i] for i in range(len(s) + 1))


def all_suffixes(s: str) -> tuple[str, ...]:
    return tuple(s[i:] for i in range(len(s), -1, -1))


# ---------------------------------------------------------------------------
# Alphabet model (Mission 1.2, Stage 1.2.3). Bounded generation only -
# never unbounded, per the explicit performance-safety requirement.
# ---------------------------------------------------------------------------

MAX_ALPHABET_GENERATION_LENGTH = 4


def generate_strings(alphabet: tuple[str, ...], max_length: int) -> dict[int, list[str]]:
    """Return {length: [strings of that length]} for 0..max_length,
    including the empty string at length 0. Raises ValueError if
    max_length exceeds the safety cap or the alphabet is empty."""
    if not alphabet:
        raise ValueError("Alphabet must be non-empty.")
    if max_length < 0:
        raise ValueError("max_length must be non-negative.")
    if max_length > MAX_ALPHABET_GENERATION_LENGTH:
        raise ValueError(f"max_length exceeds the generation safety cap ({MAX_ALPHABET_GENERATION_LENGTH}).")
    result: dict[int, list[str]] = {0: [EMPTY_STRING]}
    current = [EMPTY_STRING]
    for length in range(1, max_length + 1):
        nxt = [s + sym for s in current for sym in alphabet]
        result[length] = nxt
        current = nxt
    return result


def count_strings_of_length(alphabet_size: int, length: int) -> int:
    return alphabet_size ** length


# ---------------------------------------------------------------------------
# Toy-language membership model (Mission 1.1). A small, swappable rule
# engine - "the underlying model must actually change" per the spec, so
# each rule is a real predicate over an arbitrary candidate string.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ToyRule:
    id: str
    label: str
    predicate_name: str  # dispatches into _TOY_PREDICATES below


def _ends_in_a(s: str) -> bool:
    return s.endswith("A")


def _begins_with_a(s: str) -> bool:
    return s.startswith("A")


def _contains_exactly_one_b(s: str) -> bool:
    return s.count("B") == 1


def _length_is_two(s: str) -> bool:
    return len(s) == 2


_TOY_PREDICATES = {
    "ends_in_a": _ends_in_a,
    "begins_with_a": _begins_with_a,
    "contains_exactly_one_b": _contains_exactly_one_b,
    "length_is_two": _length_is_two,
}

TOY_RULES: tuple[ToyRule, ...] = (
    ToyRule("ends_in_a", "Strings ending in A", "ends_in_a"),
    ToyRule("begins_with_a", "Strings beginning with A", "begins_with_a"),
    ToyRule("contains_exactly_one_b", "Strings containing exactly one B", "contains_exactly_one_b"),
    ToyRule("length_is_two", "Strings of length exactly two", "length_is_two"),
)
TOY_RULE_BY_ID: dict[str, ToyRule] = {r.id: r for r in TOY_RULES}

TOY_CANDIDATE_STRINGS: tuple[str, ...] = ("A", "BA", "BBA", "AB", "BBB", "AA", "B", "")


def toy_membership(rule_id: str, candidate: str) -> bool:
    rule = TOY_RULE_BY_ID.get(rule_id)
    if rule is None:
        raise ValueError(f"Unknown toy rule id: {rule_id}")
    return _TOY_PREDICATES[rule.predicate_name](candidate)


# Mission 1.1's Language Detective Case (Stage 1.1.8) - a second, distinct
# fictional rule so the "new tiny fictional language" is genuinely new,
# not a relabeled TOY_RULES entry.
DETECTIVE_RULE = ToyRule("starts_and_ends_same", "Strings whose first and last symbol are the same", "starts_ends_same")


def _starts_ends_same(s: str) -> bool:
    return len(s) > 0 and s[0] == s[-1]


_TOY_PREDICATES["starts_ends_same"] = _starts_ends_same
TOY_RULE_BY_ID[DETECTIVE_RULE.id] = DETECTIVE_RULE
DETECTIVE_CANDIDATES: tuple[str, ...] = ("ABA", "AB", "BAB", "A", "BB", "ABAB")


# ---------------------------------------------------------------------------
# ForgeLang V0 frozen lexical specification (Mission 1.4/1.6). This IS the
# language contract's authoritative content - components read it, they
# never hardcode a second copy of "what ForgeLang's rules are."
# ---------------------------------------------------------------------------

KEYWORDS: tuple[str, ...] = ("int", "print")
OPERATORS: tuple[str, ...] = ("+", "-", "*", "/", "=")
DELIMITERS: tuple[str, ...] = ("(", ")", ";")
COMMENT_START = "//"
CASE_SENSITIVE = True

TOKEN_CATEGORY_KEYWORD = "KEYWORD"
TOKEN_CATEGORY_IDENTIFIER = "IDENTIFIER"
TOKEN_CATEGORY_INTEGER_LITERAL = "INTEGER_LITERAL"
TOKEN_CATEGORY_OPERATOR = "OPERATOR"
TOKEN_CATEGORY_DELIMITER = "DELIMITER"
TOKEN_CATEGORY_COMMENT_START = "COMMENT_START"
TOKEN_CATEGORY_INVALID = "INVALID"

_IDENTIFIER_START = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
_IDENTIFIER_CONTINUE = _IDENTIFIER_START | set("0123456789")
_DIGITS = set("0123456789")


def is_valid_identifier(s: str) -> bool:
    """ForgeLang V0's frozen identifier convention: begins with a letter
    or underscore, continues with letters/digits/underscores. Expressed
    as plain character-membership checks - deliberately NOT regex, since
    Arc 1 must not teach formal pattern notation yet (that's Arc 2)."""
    if not s:
        return False
    if s[0] not in _IDENTIFIER_START:
        return False
    return all(ch in _IDENTIFIER_CONTINUE for ch in s[1:])


def is_integer_literal(s: str) -> bool:
    """Non-negative decimal integer literal - all characters must be
    digits, and the string must be non-empty. '25abc' is correctly
    rejected here (the DIGITS run doesn't cover the whole lexeme)."""
    return len(s) > 0 and all(ch in _DIGITS for ch in s)


def classify_lexeme(lexeme: str) -> str:
    """Classify one already-segmented lexeme under ForgeLang V0. This is
    a language-SPECIFICATION-level classifier (matches a complete lexeme
    against the frozen rules) - it is explicitly NOT a lexer/tokenizer
    (it does not scan raw unsegmented source), matching Arc 1's own
    "language specification test bench, not the real lexer" framing."""
    if lexeme in KEYWORDS:
        return TOKEN_CATEGORY_KEYWORD
    if lexeme in OPERATORS:
        return TOKEN_CATEGORY_OPERATOR
    if lexeme in DELIMITERS:
        return TOKEN_CATEGORY_DELIMITER
    if lexeme == COMMENT_START:
        return TOKEN_CATEGORY_COMMENT_START
    if is_integer_literal(lexeme):
        return TOKEN_CATEGORY_INTEGER_LITERAL
    if is_valid_identifier(lexeme):
        return TOKEN_CATEGORY_IDENTIFIER
    return TOKEN_CATEGORY_INVALID


# Fixed reference examples reused across missions for continuity (Part 6).
PRIMARY_EXAMPLE_1 = "int x = 4;\nprint(x);"
PRIMARY_EXAMPLE_2 = "int x = 4;\nint y = 7;\nprint(x + y);"
PRIMARY_EXAMPLE_3 = "int result = 3 + 4 * 2;\nprint(result);"
PRIMARY_EXAMPLE_4 = "// Calculate a total\nint total = 25;\nprint(total);"

# A pre-segmented lexeme sequence for "int total = price + 25;" (Mission
# 1.3's running example) - segmentation itself is given here (Arc 1 does
# not teach HOW segmentation happens, only what the resulting lexemes and
# categories are), each paired with its expected category via
# classify_lexeme so the two are always kept consistent.
MISSION_1_3_LEXEMES: tuple[str, ...] = ("int", "total", "=", "price", "+", "25", ";")


def mission_1_3_expected_categories() -> tuple[tuple[str, str], ...]:
    return tuple((lex, classify_lexeme(lex)) for lex in MISSION_1_3_LEXEMES)


# ---------------------------------------------------------------------------
# Rule-conflict analysis (Mission 1.5; Rule Conflict Analyzer visual system).
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ConflictAnalysis:
    fragment: str
    final_classification: str
    candidate_notes: tuple[str, ...]
    is_hypothetical_extension: bool


_HYPOTHETICAL_OPERATORS = ("==",)


def analyze_fragment(fragment: str) -> ConflictAnalysis:
    """Real rule-conflict analysis: explains WHY a fragment classifies
    the way it does, and flags fragments that only exist as a
    hypothetical future extension (never officially part of V0)."""
    notes: list[str] = []
    is_hypothetical = fragment in _HYPOTHETICAL_OPERATORS

    if is_hypothetical:
        notes.append(f"'{fragment}' is NOT currently part of ForgeLang V0 - it is a hypothetical future extension.")
        return ConflictAnalysis(fragment, TOKEN_CATEGORY_INVALID, tuple(notes), True)

    if fragment == "/":
        notes.append("'/' alone is the division OPERATOR under V0.")
        notes.append("A second '/' immediately after would instead start a comment ('//') - the two rules do not overlap for a single '/' by itself.")
        return ConflictAnalysis(fragment, classify_lexeme(fragment), tuple(notes), False)

    if fragment == COMMENT_START:
        notes.append("'//' is the frozen comment-start sequence, distinct from the '/' division operator.")
        return ConflictAnalysis(fragment, TOKEN_CATEGORY_COMMENT_START, tuple(notes), False)

    if fragment in KEYWORDS:
        notes.append(f"'{fragment}' exactly matches a reserved keyword - keyword identity requires an EXACT match, not just a shared prefix.")
        return ConflictAnalysis(fragment, TOKEN_CATEGORY_KEYWORD, tuple(notes), False)

    if is_valid_identifier(fragment):
        for kw in KEYWORDS:
            if fragment.startswith(kw) and fragment != kw:
                notes.append(f"'{fragment}' starts with the keyword '{kw}', but is a longer, distinct identifier - keyword status does not extend to longer strings that merely start with a keyword.")
        if not notes:
            notes.append(f"'{fragment}' satisfies the identifier convention (starts with letter/underscore, continues with letters/digits/underscores).")
        return ConflictAnalysis(fragment, TOKEN_CATEGORY_IDENTIFIER, tuple(notes), False)

    category = classify_lexeme(fragment)
    if category == TOKEN_CATEGORY_INVALID:
        if fragment and fragment[0] in _DIGITS and not is_integer_literal(fragment):
            notes.append(f"'{fragment}' cannot be an identifier (identifiers may not begin with a digit) and is not a valid integer literal either (it contains non-digit characters).")
        else:
            notes.append(f"'{fragment}' does not match any ForgeLang V0 category.")
    else:
        notes.append(f"'{fragment}' matches the {category} rule.")
    return ConflictAnalysis(fragment, category, tuple(notes), False)


# ---------------------------------------------------------------------------
# Language-contract consistency validator + diff (Mission 1.6).
# ---------------------------------------------------------------------------

REQUIRED_CONTRACT_FIELDS: tuple[str, ...] = (
    "keywords", "identifier_rule", "literal_rules", "operators",
    "delimiters", "comment_rule", "whitespace_rule",
)


def validate_contract(contract: dict[str, Any], case_sensitivity: bool | None) -> list[str]:
    """Real inspection of actual contract data - never a generic
    encouraging message. Returns a list of issue strings, empty if the
    contract is complete and internally consistent."""
    issues: list[str] = []
    if not contract.get("keywords"):
        issues.append("Missing keyword rule: no keywords are defined.")
    if not contract.get("identifier_rule"):
        issues.append("Missing identifier rule: no identifier convention is defined.")
    if not contract.get("literal_rules"):
        issues.append("Missing literal rule: no literal category is defined.")
    if not contract.get("operators"):
        issues.append("Missing operator rule: no operators are defined.")
    if not contract.get("delimiters"):
        issues.append("Missing delimiter rule: no delimiters are defined.")
    if not contract.get("comment_rule"):
        issues.append("Missing comment convention: no comment rule is defined.")
    if not contract.get("whitespace_rule"):
        issues.append("Missing whitespace convention: no whitespace rule is defined.")
    if case_sensitivity is None:
        issues.append("Missing case-sensitivity declaration.")

    keywords = contract.get("keywords") or []
    operators = contract.get("operators") or []
    delimiters = contract.get("delimiters") or []
    seen: dict[str, str] = {}
    for category_name, values in (("keyword", keywords), ("operator", operators), ("delimiter", delimiters)):
        for v in values:
            if v in seen and seen[v] != category_name:
                issues.append(f"Duplicate category: '{v}' appears in both {seen[v]} and {category_name}.")
            seen[v] = category_name

    return issues


def check_example_consistency(examples: dict[str, list[dict[str, str]]]) -> list[str]:
    """Cross-check each recorded example against ForgeLang V0's real
    classify_lexeme - flags an example the learner labeled 'valid' that
    the actual rules classify as invalid (or vice versa), a genuine
    consistency check against real model data, not a static message."""
    issues: list[str] = []
    for e in examples.get("valid", []):
        if classify_lexeme(e["text"]) == TOKEN_CATEGORY_INVALID:
            issues.append(f"Example inconsistent with stated rule: '{e['text']}' was marked valid but is not classifiable under ForgeLang V0.")
    for e in examples.get("invalid", []):
        if classify_lexeme(e["text"]) != TOKEN_CATEGORY_INVALID:
            issues.append(f"Example inconsistent with stated rule: '{e['text']}' was marked invalid but actually classifies as {classify_lexeme(e['text'])}.")
    return issues


def diff_contracts(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Real structured diff between two contract snapshots - which
    fields changed, and old/new values for each."""
    changed: dict[str, dict[str, Any]] = {}
    all_keys = set(before.keys()) | set(after.keys())
    for key in all_keys:
        if before.get(key) != after.get(key):
            changed[key] = {"before": before.get(key), "after": after.get(key)}
    return changed


def reclassify_examples_after_change(examples: list[str]) -> dict[str, str]:
    """Given a list of example fragments, return their CURRENT
    classification under the (possibly just-changed) frozen rules - used
    to show "classifications changed" in the Specification Diff view."""
    return {ex: classify_lexeme(ex) for ex in examples}
