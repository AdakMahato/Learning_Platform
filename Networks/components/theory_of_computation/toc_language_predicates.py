"""Independent, plain-Python ground-truth predicates for Arc 5's shared
example languages - used to check the regex evaluator, the grammar
generator, and Moore/Mealy-adjacent DFA views against a definition that
does NOT come from any of those representations themselves (spec S64-65:
"compare regex evaluator vs independent language predicate", "compare
grammar-generated strings vs independent language predicate").

Every predicate here is a small, obviously-correct function over Python
strings - never derived from the regex AST, the grammar productions, or
any automaton, so a bug shared between two representations cannot hide
from a bounded-exhaustive comparison against these.
"""

from __future__ import annotations


def ends_in_1(w: str) -> bool:
    return len(w) > 0 and w[-1] == "1"


def a_star_b(w: str) -> bool:
    return len(w) > 0 and w[-1] == "b" and all(c == "a" for c in w[:-1])


def even_number_of_1s(w: str) -> bool:
    return w.count("1") % 2 == 0


def even_1s_and_ends_in_1(w: str) -> bool:
    """The Arc 5 capstone language: binary strings with an even number of
    1s that also end in 1."""
    return even_number_of_1s(w) and ends_in_1(w)


LANGUAGE_PREDICATES: dict[str, "callable[[str], bool]"] = {
    "ends_in_1": ends_in_1,
    "a_star_b": a_star_b,
    "even_number_of_1s": even_number_of_1s,
    "even_1s_and_ends_in_1": even_1s_and_ends_in_1,
}

LANGUAGE_ALPHABETS: dict[str, list[str]] = {
    "ends_in_1": ["0", "1"],
    "a_star_b": ["a", "b"],
    "even_number_of_1s": ["0", "1"],
    "even_1s_and_ends_in_1": ["0", "1"],
}

LANGUAGE_DESCRIPTIONS: dict[str, str] = {
    "ends_in_1": "binary strings that end in 1",
    "a_star_b": "strings over {a,b} that are zero or more a's followed by exactly one b",
    "even_number_of_1s": "binary strings containing an even number of 1s",
    "even_1s_and_ends_in_1": "binary strings that contain an even number of 1s AND end in 1",
}
