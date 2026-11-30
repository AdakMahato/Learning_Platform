"""Standalone tests for toc_regex_model.py - independent verification of
parsing, precedence, Brzozowski-derivative semantics, and bounded
sampling (spec S59/S65). Run directly:
`python -m components.theory_of_computation.toc_regex_model_tests`
"""

from __future__ import annotations

import io
import sys
from itertools import product

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_regex_model as r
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


def independent_matches(alphabet: list[str], w: str, predicate) -> bool:
    return predicate(w)


def exhaustive_agree(expr: str, predicate, alphabet: list[str], max_len: int = 8) -> bool:
    node = r.parse(expr)
    for length in range(0, max_len + 1):
        for tup in product(alphabet, repeat=length):
            w = "".join(tup)
            if r.matches(node, w) != predicate(w):
                print(f"  disagreement at w={w!r}: regex={r.matches(node, w)} predicate={predicate(w)}")
                return False
    return True


# --- Literals ----------------------------------------------------------

n = r.parse("a")
check("literal: matches exactly 'a'", r.matches(n, "a") is True)
check("literal: rejects empty string", r.matches(n, "") is False)
check("literal: rejects 'aa'", r.matches(n, "aa") is False)
check("literal: rejects 'b'", r.matches(n, "b") is False)

# --- Union / alternation -------------------------------------------------

n = r.parse("a|b")
check("union: matches 'a'", r.matches(n, "a"))
check("union: matches 'b'", r.matches(n, "b"))
check("union: rejects 'ab'", not r.matches(n, "ab"))
check("union: rejects ''", not r.matches(n, ""))

# --- Concatenation -------------------------------------------------------

n = r.parse("ab")
check("concat: matches 'ab'", r.matches(n, "ab"))
check("concat: rejects 'a'", not r.matches(n, "a"))
check("concat: rejects 'ba'", not r.matches(n, "ba"))

# --- Star: zero-or-more, includes epsilon (spec S6/S8) -------------------

n = r.parse("a*")
check("star: matches '' (zero repetitions)", r.matches(n, ""))
check("star: matches 'a'", r.matches(n, "a"))
check("star: matches 'aaaa'", r.matches(n, "aaaa"))
check("star: rejects 'b'", not r.matches(n, "b"))
check("star includes ε in bounded samples", "" in r.bounded_samples(n, ["a"], max_length=3))

# --- Epsilon / empty language --------------------------------------------

n = r.parse(r.EPSILON)
check("epsilon literal: matches only ''", r.matches(n, "") and not r.matches(n, "a"))

n = r.parse(r.EMPTY_SET)
check("empty language: matches nothing, not even ''", not r.matches(n, "") and not r.matches(n, "a"))

n = r.parse(f"{r.EMPTY_SET}*")
check("∅* = {ε} identity", r.matches(n, "") and not r.matches(n, "a"))

# --- Precedence (spec S9 - THE major knowledge-gap prevention requirement) -

n = r.parse("ab|c")
check("precedence: 'ab|c' means (ab)|c - matches 'ab'", r.matches(n, "ab"))
check("precedence: 'ab|c' means (ab)|c - matches 'c'", r.matches(n, "c"))
check("precedence: 'ab|c' rejects 'ac' (would only match if union bound tighter)", not r.matches(n, "ac"))
check("precedence: 'ab|c' rejects 'bc'", not r.matches(n, "bc"))

n = r.parse("a(b|c)")
check("grouping: 'a(b|c)' matches 'ab'", r.matches(n, "ab"))
check("grouping: 'a(b|c)' matches 'ac'", r.matches(n, "ac"))
check("grouping: 'a(b|c)' rejects 'a'", not r.matches(n, "a"))

n = r.parse("ab*")
check("precedence: 'ab*' means a(b*) - matches 'a'", r.matches(n, "a"))
check("precedence: 'ab*' means a(b*) - matches 'abbb'", r.matches(n, "abbb"))
check("precedence: 'ab*' rejects 'aabb' (would match if (ab)* bound instead)", not r.matches(n, "aabb"))

n = r.parse("(ab)*")
check("grouping: '(ab)*' matches '' ", r.matches(n, ""))
check("grouping: '(ab)*' matches 'abab'", r.matches(n, "abab"))
check("grouping: '(ab)*' rejects 'a'", not r.matches(n, "a"))
check("grouping: '(ab)*' rejects 'abb'", not r.matches(n, "abb"))

n = r.parse("(a|b)*")
check("star of union: matches ''", r.matches(n, ""))
check("star of union: matches 'aabba'", r.matches(n, "aabba"))
check("star of union: rejects 'aabc'", not r.matches(n, "aabc"))

n = r.parse("a*b")
check("a*b: matches 'b'", r.matches(n, "b"))
check("a*b: matches 'aaab'", r.matches(n, "aaab"))
check("a*b: rejects 'aaa'", not r.matches(n, "aaa"))
check("a*b: rejects 'ba'", not r.matches(n, "ba"))

# --- to_text round-trips minimal parens correctly -------------------------

check("to_text('ab|c') stays 'ab|c'", r.to_text(r.parse("ab|c")) == "ab|c")
check("to_text('a(b|c)') round-trips with parens", r.matches(r.parse(r.to_text(r.parse("a(b|c)"))), "ab"))
check("to_text('(ab)*') round-trips with parens", r.matches(r.parse(r.to_text(r.parse("(ab)*"))), "abab"))

# --- Malformed input diagnostics (spec S15/S79 - never a bare crash) -------

_, err = r.try_parse("(a")
check("malformed: unmatched '(' reported", err is not None and "never closed" in err.message)

_, err = r.try_parse("a)")
check("malformed: unmatched ')' reported", err is not None and "no matching" in err.message)

_, err = r.try_parse("a|")
check("malformed: dangling '|' reported", err is not None)

_, err = r.try_parse("|a")
check("malformed: leading '|' reported", err is not None)

_, err = r.try_parse("*a")
check("malformed: leading '*' reported", err is not None)

_, err = r.try_parse("()")
check("malformed: empty group reported", err is not None and "Empty parentheses" in err.message)

_, err = r.try_parse("")
check("malformed: empty expression reported", err is not None and "empty" in err.message.lower())

_, err = r.try_parse("a+")
check("malformed: unsupported '+' reported, not silently accepted", err is not None)

_, err = r.try_parse("a?")
check("malformed: unsupported '?' reported", err is not None)

_, err = r.try_parse("a.")
check("malformed: unsupported '.' reported", err is not None)

node, err = r.try_parse("a|b")
check("well-formed expression parses with no error", err is None and node is not None)

# --- Independent-predicate comparison, bounded exhaustive (spec S64-65) ---

check(
    "regex '(0|1)*1' matches independent ends_in_1 predicate for all len<=8 strings",
    exhaustive_agree(r.REGEX_ENDS_IN_1, lp.ends_in_1, ["0", "1"], max_len=8),
)
check(
    "regex 'a*b' matches independent a_star_b predicate for all len<=8 strings",
    exhaustive_agree(r.REGEX_A_STAR_B, lp.a_star_b, ["a", "b"], max_len=8),
)

# --- Bounded sampling never claims completeness / never infinite loops ----

n = r.parse("(a|b)*")
samples = r.bounded_samples(n, ["a", "b"], max_length=4, max_count=10)
check("bounded_samples respects max_count", len(samples) <= 10)
check("bounded_samples only returns strings actually in the language", all(r.matches(n, s) for s in samples))

rejections = r.bounded_rejections(r.parse("a*b"), ["a", "b"], max_length=4, max_count=10)
check("bounded_rejections only returns strings NOT in the language", all(not r.matches(r.parse("a*b"), s) for s in rejections))

# --- explain_mismatch is structural, not generic --------------------------

msg = r.explain_mismatch(r.parse("(a|b)c"), "abb")
check("explain_mismatch names the point of failure, not a generic message", "no way to continue" in msg or "not satisfied" in msg)
check("explain_mismatch is not the bare word 'Regex mismatch.'", msg.strip() != "Regex mismatch.")

# --- describe() produces non-empty plain language for every node kind -----

for expr in ["a", "a|b", "ab", "a*", r.EPSILON, r.EMPTY_SET]:
    d = r.describe(r.parse(expr))
    check(f"describe('{expr}') returns non-empty plain-language text", isinstance(d, str) and len(d) > 0)

print(f"\n{_passed}/{_passed + len(_failed)} checks passed.")
if _failed:
    print("FAILED:")
    for f in _failed:
        print(f"  - {f}")
    sys.exit(1)
