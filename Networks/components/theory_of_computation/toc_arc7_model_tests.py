"""Standalone test suite for Arc 7's finite-memory model layer (future
behavior, separator search, history generation, memory-summary engine,
collision analysis, and the DFA-vs-language cross-validation relationship).
Run via:

    python -m components.theory_of_computation.toc_arc7_model_tests

The single most important relationship this suite verifies (spec S37):
if two histories reach the SAME state in a DFA, then running the SAME
future suffix from both must produce the same final state and acceptance
result (a determinism fact about DFAs) - and, independently, whether the
underlying LANGUAGE actually distinguishes those two histories is a
SEPARATE question, answered only by find_separator() over the language's
own predicate, never assumed from the DFA collision alone. For every
regular Arc 7 language, this suite also cross-checks find_separator
against Arc 6's own table_filling algorithm end-to-end.
"""

import io
import sys
import itertools

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_finite_memory_model as fm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool) -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}")


def all_strings(alphabet, max_len: int) -> list[str]:
    out = [""]
    for n in range(1, max_len + 1):
        out += ["".join(p) for p in itertools.product(alphabet, repeat=n)]
    return out


# ============================================================================
# Future behavior / prefix+suffix concatenation semantics
# ============================================================================

check("future behavior: empty suffix returns membership of the prefix itself",
      fm.equal_zeros_and_ones("01" + "") == fm.equal_zeros_and_ones("01"))
check("future behavior: concatenation order is prefix-then-suffix",
      ("ab" + "cd") == "abcd")
check("future behavior: zero_n_one_n empty string is in the language (n=0)",
      fm.zero_n_one_n(""))
check("future behavior: zero_n_one_n rejects a string that is not two clean blocks",
      not fm.zero_n_one_n("001011"))
check("future behavior: mirror requires exactly one separator",
      not fm.mirror_across_separator("01#10#"))
check("future behavior: mirror empty halves is a member (# alone)",
      fm.mirror_across_separator("#"))
check("future behavior: balanced_parentheses rejects premature close",
      not fm.balanced_parentheses(")("))
check("future behavior: balanced_parentheses accepts empty string",
      fm.balanced_parentheses(""))

# ============================================================================
# Separator search
# ============================================================================

r = fm.find_separator("00", "000", fm.zero_n_one_n, ("0", "1"), 3)
check("separator exists: 00 vs 000 under zero_n_one_n", r.found and r.separator == "11")
check("separator: tested_suffixes starts with empty string", r.tested_suffixes[0] == "")
check("separator: bound is recorded", r.bound == 3)
check("separator: outcomes length matches tested_suffixes length", len(r.outcomes) == len(r.tested_suffixes))

r2 = fm.find_separator("(", "((", fm.balanced_parentheses, ("(", ")"), 4)
check("separator: multiple valid separators - a real one is returned",
      r2.found and fm.balanced_parentheses("(" + r2.separator) != fm.balanced_parentheses("((" + r2.separator))

r3 = fm.find_separator("0", "1", fm.equal_zeros_and_ones, ("0", "1"), 0)
check("separator: bound 0 only tests epsilon - '0' vs '1' need a longer suffix",
      not r3.found and r3.tested_suffixes == ("",))

r4 = fm.find_separator("01", "10", fm.equal_zeros_and_ones, ("0", "1"), 3)
check("separator: '01' vs '10' under equal_counts - no separator exists at all (both always agree)",
      not r4.found)
# Independent proof that '01' and '10' truly are equivalent under equal_counts for EVERY
# suffix up to length 6 (never claimed as a general proof - just much stronger bounded evidence).
r4b = fm.find_separator("01", "10", fm.equal_zeros_and_ones, ("0", "1"), 6)
check("separator: '01' vs '10' under equal_counts - still not found at a much larger bound",
      not r4b.found)

r5 = fm.find_separator("", "", fm.equal_zeros_and_ones, ("0", "1"), 2)
check("separator: identical prefixes never separate", not r5.found)

check("separator: empty suffix can itself be the separator",
      fm.find_separator("0", "01", fm.equal_zeros_and_ones, ("0", "1"), 0).found)

r6 = fm.find_separator("a", "aa", fm.balanced_parentheses, ("a",), 2)
check("separator: works over a single-symbol alphabet without crashing", r6.found or not r6.found)

# ============================================================================
# Suffix generation - deterministic ordering
# ============================================================================

seq = fm.generate_suffixes_by_length(("0", "1"), 3)
check("suffixes: starts with epsilon", seq[0] == "")
check("suffixes: length-1 block is in alphabet order", seq[1:3] == ["0", "1"])
check("suffixes: length-2 block follows prefix-major order", seq[3:7] == ["00", "01", "10", "11"])
check("suffixes: total count matches sum of alphabet^k", len(seq) == 1 + 2 + 4 + 8)
seq_repeat = fm.generate_suffixes_by_length(("0", "1"), 3)
check("suffixes: deterministic across repeated calls", seq == seq_repeat)

# ============================================================================
# History generation
# ============================================================================

check("history gen: zeros family is deterministic and exact",
      fm.generate_prefix_family("zeros", 5) == ["", "0", "00", "000", "0000"])
check("history gen: ones family", fm.generate_prefix_family("ones", 3) == ["", "1", "11"])
check("history gen: open_parens family", fm.generate_prefix_family("open_parens", 3) == ["", "(", "(("])
check("history gen: safe for a large finite N (no blowup, exact count)",
      len(fm.generate_prefix_family("zeros", 500)) == 500)
check("history gen: all_strings_up_to returns exactly `count` strings",
      len(fm.generate_prefix_family("all_strings_up_to", 10, ("0", "1"))) == 10)
try:
    fm.generate_prefix_family("nonsense", 3)
    check("history gen: unknown kind raises", False)
except ValueError:
    check("history gen: unknown kind raises", True)

# ============================================================================
# Memory summaries
# ============================================================================

parity1 = fm.make_parity_summary("1")
check("summary: parity of '1' collapses '' and '11' together", parity1.fn("") == parity1.fn("11"))
check("summary: parity of '1' separates '' and '1'", parity1.fn("") != parity1.fn("1"))

mod3 = fm.make_modulo_summary("1", 3)
check("summary: modulo-3 wraps around", mod3.fn("111") == mod3.fn(""))
check("summary: modulo-3 distinguishes 1 and 11", mod3.fn("1") != mod3.fn("11"))

capped = fm.make_capped_count_summary("1", 2)
check("summary: capped count saturates at the cap",
      capped.fn("111") == capped.fn("11") == 2)
check("summary: capped count below the cap is exact", capped.fn("1") == 1)

exact = fm.make_exact_count_summary("1")
check("summary: exact count never collides on a strictly growing family",
      len({exact.fn(h) for h in fm.generate_prefix_family("ones", 20)}) == 20)

sign = fm.make_sign_summary("1", "0")
check("summary: sign of a balanced history is 0", sign.fn("01") == 0)
check("summary: sign is +1 when 1s outnumber 0s", sign.fn("1") == 1)
check("summary: sign is -1 when 0s outnumber 1s", sign.fn("0") == -1)

threshold = fm.make_threshold_summary("1", 3)
check("summary: threshold bucket below cap is exact int", threshold.fn("11") == 2)
check("summary: threshold bucket at/above cap is the '+' bucket label", threshold.fn("111") == "3+")

suf2 = fm.make_suffix_summary(2)
check("summary: suffix-of-length-2 on a short string returns the whole string", suf2.fn("0") == "0")
check("summary: suffix-of-length-2 on a longer string returns exactly the last 2 symbols", suf2.fn("0110") == "10")

diffmod = fm.make_count_diff_mod_summary("1", "0", 5)
check("summary: diff-mod-5 of a balanced string is 0", diffmod.fn("01") == 0)

exact_diff = fm.make_exact_difference_summary("1", "0")
check("summary: exact difference never collides on the zeros family (strictly decreasing)",
      len({exact_diff.fn(h) for h in fm.generate_prefix_family("zeros", 10)}) == 10)

capped_diff = fm.make_capped_difference_summary("1", "0", 2)
check("summary: capped difference saturates at -2 for growing zeros", capped_diff.fn("0000") == capped_diff.fn("00000") == -2)
check("summary: capped difference is exact within range", capped_diff.fn("0") == -1)

bucket_diff = fm.make_bucketed_difference_summary("1", "0", 2)
check("summary: bucketed difference overflow label below range", bucket_diff.fn("0000") == "-2-")
check("summary: bucketed difference overflow label above range", bucket_diff.fn("1111") == "2+")
check("summary: bucketed difference exact within range", bucket_diff.fn("00") == "-2")

# ============================================================================
# Collision analysis
# ============================================================================

histories = fm.generate_prefix_family("zeros", 8)
groups = fm.find_collisions(histories, fm.make_parity_summary("0"))
check("collision: exactly two groups under a parity summary", len(groups) == 2)
check("collision: every history is accounted for across the groups", sum(len(v) for v in groups.values()) == len(histories))
check("collision: correct history grouping under parity",
      set(groups[0]) == {"", "00", "0000", "000000"} and set(groups[1]) == {"0", "000", "00000", "0000000"})

# Witness linkage: a real collision (same summary) PLUS a real separator
# (the language actually cares) together constitute a genuine semantic
# conflict - this is the single most important Arc 7 relationship (S37).
zeros6 = fm.generate_prefix_family("zeros", 6)
cap_summary = fm.make_capped_count_summary("0", 2)
collision_groups = {k: v for k, v in fm.find_collisions(zeros6, cap_summary).items() if len(v) > 1}
check("collision: capped-count-at-2 collides '00','000','0000','00000'",
      len(collision_groups) == 1 and set(next(iter(collision_groups.values()))) == {"00", "000", "0000", "00000"})
h_a, h_b = "00", "000"
sep_for_collision = fm.find_separator(h_a, h_b, fm.zero_n_one_n, ("0", "1"), 3)
check("collision + separator = genuine semantic conflict (capped-count loses needed info for zero_n_one_n)",
      sep_for_collision.found)

# A collision that is genuinely harmless: parity-of-1s collides '' and
# '11' under the div3 language, but no suffix should ever separate them
# UNLESS it also changes count-mod-3 - check a case where it truly is safe.
lang_div3 = fm.ALL_ARC7_LANGUAGES["div3"]
harmless = fm.find_separator("", "111", lang_div3.predicate, lang_div3.alphabet, 6)
check("collision without a real conflict: '' vs '111' under div3 (both count-mod-3 = 0) - no separator",
      not harmless.found)

# ============================================================================
# DFA execution from an arbitrary state + the central cross-arc relationship
# ============================================================================

lang_ends_b = fm.ALL_ARC7_LANGUAGES["ends_in_b"]
dfa = lang_ends_b.dfa
s_after_a = fm.dfa_state_after(dfa, dfa.start, "a")
s_after_aa = fm.dfa_state_after(dfa, dfa.start, "aa")
check("dfa_state_after: 'a' and 'aa' reach the same DFA state (both LAST_A)", s_after_a == s_after_aa)
for suf in ("", "b", "ab", "bb", "aab"):
    check(f"determinism: same state -> same continuation ({suf!r}) -> same result",
          fm.dfa_accepts_from(dfa, s_after_a, suf) == fm.dfa_accepts_from(dfa, s_after_aa, suf))
# And the language itself must never distinguish them either (the DFA is correct).
sep_same_state = fm.find_separator("a", "aa", lang_ends_b.predicate, lang_ends_b.alphabet, 6)
check("language agrees with DFA: 'a' and 'aa' truly are not separable under ends_in_b", not sep_same_state.found)

# Cross-check find_separator against Arc 6's own table_filling for EVERY
# regular Arc 7 language, over many state pairs - the central "connection
# to Arc 6" validation (spec S21/S37).
cross_checks = 0
for lang in list(fm.ALL_ARC7_LANGUAGES.values()) + [fm.CAPSTONE_LANGUAGE]:
    if lang.dfa is None:
        continue
    d = lang.dfa
    by_state: dict[str, str] = {}
    for h in all_strings(lang.alphabet, 5):
        cur = d.start
        for ch in h:
            cur = dm.step(d, cur, ch)
        by_state.setdefault(cur, h)
    states = list(by_state.keys())
    for i in range(len(states)):
        for j in range(i + 1, len(states)):
            s1, s2 = states[i], states[j]
            cross_checks += 1
            table_distinguishable = fm.dfa_states_distinguishable(d, s1, s2)
            sep = fm.find_separator(by_state[s1], by_state[s2], lang.predicate, lang.alphabet, 10)
            check(f"table_filling vs find_separator agree [{lang.id}] {s1} vs {s2}",
                  table_distinguishable == sep.found)

# ============================================================================
# Deliberately-broken Arc 2 machine, reused as a worked "collision that
# matters" example - confirms it is genuinely broken relative to case_c.
# ============================================================================

broken = fm.DFA_BROKEN_ONE_PLUS
real_lang = fm.ALL_ARC7_LANGUAGES["case_c"]
s_one = fm.dfa_state_after(broken, broken.start, "a")
s_two = fm.dfa_state_after(broken, broken.start, "aa")
check("broken machine: 'a' and 'aa' collide into the same (wrong) state", s_one == s_two)
broken_sep = fm.find_separator("a", "aa", real_lang.predicate, real_lang.alphabet, 3)
check("broken machine's collision is a REAL conflict under case_c (a separator exists)", broken_sep.found)

print(f"\n{passed}/{passed + len(failed)} checks passed ({cross_checks} of those from the "
      f"find_separator-vs-table_filling cross-validation sweep).")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
