"""Theory of Computation - Arc 1 model layer.

Pure Python: alphabet/string/language mechanics, structured rule evaluation,
and deterministic candidate/counterexample generation for Arc 1 ("Can This
String Pass?"). No Streamlit imports anywhere in this module - every
function here is independently testable and is the single source of truth
for every number, verdict, or generated string Arc 1's components display.
No component may recompute this logic itself or silently duplicate it.

SAFETY (spec Arc 1 S61): learner-facing "rules" are never evaluated via
eval()/exec() or any learner-supplied code. Every rule is one of a small,
closed set of structured evaluators (RULE_* constants below), each taking
explicit, validated parameters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

EPSILON = ""  # canonical internal representation of the empty string
EMPTY_SET: frozenset[str] = frozenset()
SINGLETON_EPSILON: frozenset[str] = frozenset({EPSILON})


# --- Alphabet -----------------------------------------------------------


def validate_alphabet(symbols: list[str]) -> None:
    """Raise ValueError with a learner-legible reason if `symbols` is not a
    valid alphabet: finite (trivially true for a Python list), non-empty,
    no duplicates, and every symbol exactly one character."""
    if not symbols:
        raise ValueError("An alphabet must contain at least one symbol.")
    if len(set(symbols)) != len(symbols):
        raise ValueError("An alphabet cannot list the same symbol twice.")
    for s in symbols:
        if not isinstance(s, str) or len(s) != 1:
            raise ValueError(f"'{s}' is not a valid single-character symbol.")


# --- Strings --------------------------------------------------------------


def is_valid_string(w: str, alphabet: list[str]) -> bool:
    """Whether every symbol of `w` comes from `alphabet`. The empty string
    is valid over any alphabet (a sequence of zero symbols trivially uses
    only allowed symbols)."""
    allowed = set(alphabet)
    return all(ch in allowed for ch in w)

def string_length(w: str) -> int:
    return len(w)

def concatenate(w: str, v: str) -> str:
    return w + v

def tokenize(w: str) -> list[str]:
    """Split a string into its individual symbol tokens, in order.
    Returns [] for the empty string - callers render that as an explicitly
    empty token row, never as a missing/blank one."""
    return list(w)


# --- Sigma-star (bounded) --------------------------------------------------


def sigma_star_by_length(alphabet: list[str], max_length: int) -> dict[int, list[str]]:
    """Deterministic strings of Sigma* grouped by length, for 0..max_length.

    Ordering within a length is lexicographic by the given alphabet order
    (e.g. alphabet=["0","1"] -> length 2 gives ["00","01","10","11"]).
    Callers (UI) are responsible for keeping max_length/len(alphabet) small
    - this function makes no attempt to cap runaway growth itself, since
    k^n growth is exactly the fact Arc 1 wants the learner to notice, not
    something to hide.
    """
    if max_length < 0:
        raise ValueError("max_length must be >= 0")
    validate_alphabet(alphabet)
    levels: dict[int, list[str]] = {0: [EPSILON]}
    current = [EPSILON]
    for n in range(1, max_length + 1):
        nxt = [s + a for s in current for a in alphabet]
        levels[n] = nxt
        current = nxt
    return levels


def count_strings_of_length(alphabet_size: int, n: int) -> int:
    return alphabet_size ** n


# --- Rules: a closed, structured set of language definitions --------------

RULE_EVEN_COUNT = "EVEN_COUNT"
RULE_ODD_COUNT = "ODD_COUNT"
RULE_EXACT_COUNT = "EXACT_COUNT"
RULE_AT_LEAST_COUNT = "AT_LEAST_COUNT"
RULE_AT_MOST_COUNT = "AT_MOST_COUNT"
RULE_STARTS_WITH = "STARTS_WITH"
RULE_ENDS_WITH = "ENDS_WITH"
RULE_STARTS_AND_ENDS_WITH = "STARTS_AND_ENDS_WITH"
RULE_CONTAINS_PATTERN = "CONTAINS_PATTERN"
RULE_EVEN_LENGTH = "EVEN_LENGTH"
RULE_ODD_LENGTH = "ODD_LENGTH"
RULE_COUNT_DIVISIBLE_BY = "COUNT_DIVISIBLE_BY"

ALL_RULE_TYPES = (
    RULE_EVEN_COUNT, RULE_ODD_COUNT, RULE_EXACT_COUNT, RULE_AT_LEAST_COUNT,
    RULE_AT_MOST_COUNT, RULE_STARTS_WITH, RULE_ENDS_WITH,
    RULE_STARTS_AND_ENDS_WITH, RULE_CONTAINS_PATTERN, RULE_EVEN_LENGTH,
    RULE_ODD_LENGTH, RULE_COUNT_DIVISIBLE_BY,
)


@dataclass(frozen=True)
class Rule:
    """A structured, closed-vocabulary language rule. `params` holds only
    plain data (strings/ints) - never code, never anything passed to
    eval/exec."""
    rule_type: str
    params: dict[str, Any] = field(default_factory=dict)


def _count_symbol(w: str, symbol: str) -> int:
    return w.count(symbol)


def evaluate_rule(w: str, rule: Rule) -> bool:
    """The one place every learner-facing membership verdict comes from.
    Raises ValueError for an unknown rule_type or missing/invalid params -
    this is a programming error (a malformed Rule was constructed
    somewhere), never something a learner's own input can trigger, since
    learners only ever pick from validated, structured UI controls."""
    t, p = rule.rule_type, rule.params
    if t == RULE_EVEN_COUNT:
        return _count_symbol(w, p["symbol"]) % 2 == 0
    if t == RULE_ODD_COUNT:
        return _count_symbol(w, p["symbol"]) % 2 == 1
    if t == RULE_EXACT_COUNT:
        return _count_symbol(w, p["symbol"]) == p["n"]
    if t == RULE_AT_LEAST_COUNT:
        return _count_symbol(w, p["symbol"]) >= p["n"]
    if t == RULE_AT_MOST_COUNT:
        return _count_symbol(w, p["symbol"]) <= p["n"]
    if t == RULE_STARTS_WITH:
        return w.startswith(p["prefix"])
    if t == RULE_ENDS_WITH:
        return w.endswith(p["suffix"])
    if t == RULE_STARTS_AND_ENDS_WITH:
        return w.startswith(p["prefix"]) and w.endswith(p["suffix"])
    if t == RULE_CONTAINS_PATTERN:
        return p["pattern"] in w
    if t == RULE_EVEN_LENGTH:
        return len(w) % 2 == 0
    if t == RULE_ODD_LENGTH:
        return len(w) % 2 == 1
    if t == RULE_COUNT_DIVISIBLE_BY:
        return _count_symbol(w, p["symbol"]) % p["n"] == 0
    raise ValueError(f"Unknown rule type: {t!r}")


def describe_rule(rule: Rule) -> str:
    """A human-readable, complete-sentence description of a rule, used for
    the hypothesis summary ("Your hypothesis: the language contains...")
    and for the case's revealed description. Never abbreviated to bare
    notation."""
    t, p = rule.rule_type, rule.params
    if t == RULE_EVEN_COUNT:
        return f"strings with an even number of '{p['symbol']}'s"
    if t == RULE_ODD_COUNT:
        return f"strings with an odd number of '{p['symbol']}'s"
    if t == RULE_EXACT_COUNT:
        return f"strings with exactly {p['n']} '{p['symbol']}'{'s' if p['n'] != 1 else ''}"
    if t == RULE_AT_LEAST_COUNT:
        return f"strings with at least {p['n']} '{p['symbol']}'{'s' if p['n'] != 1 else ''}"
    if t == RULE_AT_MOST_COUNT:
        return f"strings with at most {p['n']} '{p['symbol']}'{'s' if p['n'] != 1 else ''}"
    if t == RULE_STARTS_WITH:
        return f"strings that start with '{p['prefix']}'"
    if t == RULE_ENDS_WITH:
        return f"strings that end with '{p['suffix']}'"
    if t == RULE_STARTS_AND_ENDS_WITH:
        return f"strings that start with '{p['prefix']}' and end with '{p['suffix']}'"
    if t == RULE_CONTAINS_PATTERN:
        return f"strings that contain '{p['pattern']}' somewhere inside them"
    if t == RULE_EVEN_LENGTH:
        return "strings with an even length"
    if t == RULE_ODD_LENGTH:
        return "strings with an odd length"
    if t == RULE_COUNT_DIVISIBLE_BY:
        return f"strings where the number of '{p['symbol']}'s is divisible by {p['n']}"
    raise ValueError(f"Unknown rule type: {t!r}")


def explain_membership(w: str, rule: Rule) -> str:
    """A worked, learner-facing reasoning trace for why `w` does or does
    not satisfy `rule` - used by the Membership Inspector and the final
    membership check. Always names the concrete counted/checked quantity,
    never just "true"/"false"."""
    t, p = rule.rule_type, rule.params
    display_w = w if w else "ε (the empty string)"
    if t in (RULE_EVEN_COUNT, RULE_ODD_COUNT, RULE_EXACT_COUNT, RULE_AT_LEAST_COUNT,
             RULE_AT_MOST_COUNT, RULE_COUNT_DIVISIBLE_BY):
        symbol = p["symbol"]
        n = _count_symbol(w, symbol)
        plural = "s" if n != 1 else ""
        base = f"{display_w} contains {n} occurrence{plural} of '{symbol}'."
        if t == RULE_EVEN_COUNT:
            return base + f" {n} is {'even' if n % 2 == 0 else 'odd'}."
        if t == RULE_ODD_COUNT:
            return base + f" {n} is {'odd' if n % 2 == 1 else 'even'}."
        if t == RULE_EXACT_COUNT:
            return base + f" The rule requires exactly {p['n']}."
        if t == RULE_AT_LEAST_COUNT:
            return base + f" The rule requires at least {p['n']}."
        if t == RULE_AT_MOST_COUNT:
            return base + f" The rule requires at most {p['n']}."
        if t == RULE_COUNT_DIVISIBLE_BY:
            remainder = n % p["n"]
            return base + f" {n} divided by {p['n']} leaves a remainder of {remainder}."
    if t == RULE_STARTS_WITH:
        return f"{display_w} {'starts' if w.startswith(p['prefix']) else 'does not start'} with '{p['prefix']}'."
    if t == RULE_ENDS_WITH:
        return f"{display_w} {'ends' if w.endswith(p['suffix']) else 'does not end'} with '{p['suffix']}'."
    if t == RULE_STARTS_AND_ENDS_WITH:
        starts = w.startswith(p["prefix"])
        ends = w.endswith(p["suffix"])
        return (f"{display_w} {'starts' if starts else 'does not start'} with '{p['prefix']}' "
                f"and {'ends' if ends else 'does not end'} with '{p['suffix']}'.")
    if t == RULE_CONTAINS_PATTERN:
        found = p["pattern"] in w
        return f"{display_w} {'contains' if found else 'does not contain'} '{p['pattern']}'."
    if t in (RULE_EVEN_LENGTH, RULE_ODD_LENGTH):
        n = len(w)
        return f"{display_w} has length {n}, which is {'even' if n % 2 == 0 else 'odd'}."
    raise ValueError(f"Unknown rule type: {t!r}")


def membership_verdict(w: str, rule: Rule) -> str:
    return "IN LANGUAGE" if evaluate_rule(w, rule) else "NOT IN LANGUAGE"


# --- Deterministic candidate / counterexample generation -------------------


def find_counterexample(hypothesis: Rule, true_rule: Rule, alphabet: list[str], max_length: int = 6) -> str | None:
    """Search Sigma* up to max_length, in deterministic length-then-
    lexicographic order, for the first string where `hypothesis` and
    `true_rule` disagree. Returns None if none is found within that bound
    (i.e. "no contradiction found in these tests" - never claimed as a
    proof that none exists beyond the searched bound)."""
    levels = sigma_star_by_length(alphabet, max_length)
    for n in sorted(levels):
        for w in levels[n]:
            if evaluate_rule(w, hypothesis) != evaluate_rule(w, true_rule):
                return w
    return None


def generate_attack_candidates(rule: Rule, alphabet: list[str]) -> list[str]:
    """A small, deliberately curated (never random) set of strings for
    "Attack Your Rule": an obvious member, an obvious non-member, a
    boundary/near-miss case, and a slightly longer case - tuned per
    rule_type so the set is actually useful for that rule, not generic
    noise. Always includes epsilon exactly once elsewhere in the case flow,
    not duplicated here."""
    a = alphabet[0]
    b = alphabet[1] if len(alphabet) > 1 else alphabet[0]
    t, p = rule.rule_type, rule.params

    if t in (RULE_EVEN_COUNT, RULE_ODD_COUNT, RULE_EXACT_COUNT, RULE_AT_LEAST_COUNT, RULE_AT_MOST_COUNT):
        symbol = p["symbol"]
        other = next((s for s in alphabet if s != symbol), symbol)
        target = p["n"] if "n" in p else 2
        return [
            other * 3,                                   # zero occurrences
            symbol,                                       # exactly one
            symbol * max(target, 1),                      # exactly the target count
            symbol * (max(target, 1) + 1),                # one more than target
            (other + symbol) * max(target, 2),             # interleaved, longer
        ]
    if t == RULE_STARTS_WITH:
        prefix = p["prefix"]
        return [prefix, prefix + b, b + prefix, b * len(prefix), prefix + b * 2]
    if t == RULE_ENDS_WITH:
        suffix = p["suffix"]
        return [suffix, a + suffix, suffix + a, a * len(suffix), a * 2 + suffix]
    if t == RULE_STARTS_AND_ENDS_WITH:
        prefix, suffix = p["prefix"], p["suffix"]
        return [prefix + suffix, prefix, suffix, prefix + b + suffix, suffix + prefix]
    if t == RULE_CONTAINS_PATTERN:
        pattern = p["pattern"]
        return [pattern, a + pattern, pattern + a, a + pattern + a, b * len(pattern)]
    if t in (RULE_EVEN_LENGTH, RULE_ODD_LENGTH):
        return [a, a * 2, a * 3, a * 4, a * 5]
    raise ValueError(f"Unknown rule type: {t!r}")


# --- Hypothesis-lens dimension menu (structured, alphabet-driven) ---------


def dimension_menu(alphabet: list[str]) -> list[dict[str, Any]]:
    """The fixed, closed menu of hypothesis "dimensions" the Rule Lens
    offers, parameterized by the case's own alphabet. Each entry describes
    what the UI should ask for; building the actual Rule from a learner's
    selections is done by `build_rule_from_selection`, not here."""
    return [
        {"key": "symbol_count", "label": "Number of a chosen symbol",
         "needs_symbol": True, "needs_comparator": True, "needs_n": True},
        {"key": "length_parity", "label": "Length of the string",
         "needs_parity": True},
        {"key": "starts_with", "label": "First symbol(s) of the string",
         "needs_prefix": True},
        {"key": "ends_with", "label": "Last symbol(s) of the string",
         "needs_suffix": True},
        {"key": "contains_pattern", "label": "Contains a specific pattern",
         "needs_pattern": True},
    ]


def build_rule_from_selection(dimension_key: str, **kwargs: Any) -> Rule:
    """Translate a learner's Rule Lens selection into a structured Rule.
    kwargs are whatever the chosen dimension needs (see dimension_menu) -
    always plain strings/ints from validated dropdowns/number inputs,
    never free text evaluated as code."""
    if dimension_key == "symbol_count":
        comparator = kwargs["comparator"]  # "even" | "odd" | "exact" | "at_least" | "at_most"
        symbol = kwargs["symbol"]
        n = kwargs.get("n")
        mapping = {
            "even": Rule(RULE_EVEN_COUNT, {"symbol": symbol}),
            "odd": Rule(RULE_ODD_COUNT, {"symbol": symbol}),
            "exact": Rule(RULE_EXACT_COUNT, {"symbol": symbol, "n": n}),
            "at_least": Rule(RULE_AT_LEAST_COUNT, {"symbol": symbol, "n": n}),
            "at_most": Rule(RULE_AT_MOST_COUNT, {"symbol": symbol, "n": n}),
        }
        return mapping[comparator]
    if dimension_key == "length_parity":
        parity = kwargs["parity"]  # "even" | "odd"
        return Rule(RULE_EVEN_LENGTH if parity == "even" else RULE_ODD_LENGTH)
    if dimension_key == "starts_with":
        return Rule(RULE_STARTS_WITH, {"prefix": kwargs["prefix"]})
    if dimension_key == "ends_with":
        return Rule(RULE_ENDS_WITH, {"suffix": kwargs["suffix"]})
    if dimension_key == "contains_pattern":
        return Rule(RULE_CONTAINS_PATTERN, {"pattern": kwargs["pattern"]})
    raise ValueError(f"Unknown dimension key: {dimension_key!r}")


# --- Language cases ---------------------------------------------------------


@dataclass(frozen=True)
class LanguageCase:
    id: str
    case_number: str
    title: str
    alphabet: list[str]
    hidden_rule: Rule
    specimens: list[str]  # deterministic order; no ellipsis before empty string is taught


CASE_A = LanguageCase(
    id="case_a",
    case_number="#001",
    title="The Binary Specimens",
    alphabet=["0", "1"],
    hidden_rule=Rule(RULE_EVEN_COUNT, {"symbol": "1"}),
    specimens=["0", "1", "00", "01", "10", "11", "101", "110", "1001", "111", "1011", "1111"],
)

CASE_B = LanguageCase(
    id="case_b",
    case_number="#002",
    title="Starts and Ends",
    alphabet=["a", "b"],
    hidden_rule=Rule(RULE_STARTS_AND_ENDS_WITH, {"prefix": "a", "suffix": "b"}),
    specimens=["ab", "aab", "abb", "abab", "a", "b", "ba", "aa", "bb"],
)

CASE_C = LanguageCase(
    id="case_c",
    case_number="#003",
    title="Exactly Two",
    alphabet=["a", "b"],
    hidden_rule=Rule(RULE_EXACT_COUNT, {"symbol": "a", "n": 2}),
    specimens=["aa", "aba", "aab", "baa", "aaba", "abaa"],
)

CASE_D_FINAL = LanguageCase(
    id="case_d_final",
    case_number="#004",
    title="The Unfamiliar Case",
    alphabet=["0", "1"],
    hidden_rule=Rule(RULE_STARTS_AND_ENDS_WITH, {"prefix": "1", "suffix": "0"}),
    specimens=["10", "110", "100", "10110", "1", "0", "01", "1010"],
)

ALL_CASES: dict[str, LanguageCase] = {c.id: c for c in (CASE_A, CASE_B, CASE_C, CASE_D_FINAL)}


# --- Fixed, openly-taught example (never a mystery) ------------------------
#
# Used to teach language/membership/subset/finite-infinite/concatenation
# vocabulary with a fully transparent rule, so those lessons never state an
# English description that happens to match an ongoing investigation case's
# still-hidden rule (which would leak that case's answer well before its
# own Attack-Your-Rule resolution - see the Arc 1 answer-leakage rule).
TEACHING_ALPHABET: list[str] = ["0", "1"]
TEACHING_RULE = Rule(RULE_STARTS_WITH, {"prefix": "1"})
