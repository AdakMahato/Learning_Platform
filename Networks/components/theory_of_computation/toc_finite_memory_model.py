"""Theory of Computation - Arc 7 model layer ("When Memory Runs Out": the
finite-state wall).

Pure Python. Deliberately builds NO second DFA model, NO second notion of
language membership, and NO second distinguishability engine:

    - Machines are real `toc_dfa_model.DFA` objects (Arc 3) - including
      Arc 2's own hand-designed MemoryMachine reference models, which are
      wrapped (never re-derived) into real DFA objects via
      `memory_machine_as_dfa`, since a MemoryMachine already has the exact
      same (states, transitions, start, accept) shape.
    - DFA-state distinguishability reuses Arc 6's own `table_filling`
      (toc_dfa_minimization.py) - never a second table-filling algorithm.
    - Language membership for CANDIDATE-HARD languages (which have no DFA
      at all) is a small set of independent Python predicates, exactly the
      established style of toc_language_predicates.py (Arc 5) and
      toc_dfa_model.INDEPENDENT_PREDICATES (Arc 3) - never eval()/exec().

Core new machinery, all reused across every Arc 7 mission/component:

    find_separator()          - the Future-Behavior Engine (spec S17)
    generate_suffixes_by_length() / generate_prefix_family()
                               - deterministic, bounded history/suffix
                                 generation (spec S18)
    Summary / make_*_summary  - the finite-memory-summary engine (spec S19)
    find_collisions()         - groups histories by a proposed summary
    dfa_state_after()/accepts_from()
                               - execute a DFA from an ARBITRARY state (not
                                 just dfa.start), needed to test whether a
                                 collision at some intermediate DFA state
                                 is real

WORDING DISCIPLINE (spec S39, non-negotiable): `find_separator` returning
`found=False` means only "no separator found up to this bound" - it is
NEVER converted to "equivalent" anywhere in this module or in any Arc 7
UI component that calls it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_memory_model as mm
from components.theory_of_computation import toc_model as m
from components.theory_of_computation.toc_dfa_minimization import (
    build_reachable_dfa, table_filling,
)

Predicate = Callable[[str], bool]


# ============================================================================
# Candidate-hard language predicates (no DFA exists for these - independent,
# obviously-correct Python, never derived from any automaton).
# ============================================================================


def equal_zeros_and_ones(w: str) -> bool:
    return w.count("0") == w.count("1")


def zero_n_one_n(w: str) -> bool:
    """L = { 0^n 1^n : n >= 0 } (n=0 is the empty string)."""
    n = len(w)
    if n % 2 != 0:
        return False
    half = n // 2
    return w[:half] == "0" * half and w[half:] == "1" * half


def mirror_across_separator(w: str, sep: str = "#") -> bool:
    """L = { u # reverse(u) : u in {0,1}* } - exactly one separator."""
    if w.count(sep) != 1:
        return False
    idx = w.index(sep)
    first, second = w[:idx], w[idx + 1:]
    return first == second[::-1]


def balanced_parentheses(w: str) -> bool:
    depth = 0
    for ch in w:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                return False
        else:
            return False
    return depth == 0


# ============================================================================
# "Confusing but regular" predicates + their small reference DFAs.
#
# Kept HERE (Arc 7's own model file), never appended into the frozen
# toc_dfa_model.py registry - the established cross-arc convention is that
# each arc's reference machines live in the file that introduced them
# (Arc 3's in toc_dfa_model.py, Arc 4's in toc_nfa_model.py, ...); a later
# arc only ever READS an earlier arc's registry, never writes into it.
# ============================================================================


def odd_number_of_1s(w: str) -> bool:
    return w.count("1") % 2 == 1


DFA_ODD_1S = dm.DFA(
    states=["EVEN", "ODD"], alphabet=["0", "1"],
    transitions={("EVEN", "0"): "EVEN", ("EVEN", "1"): "ODD",
                 ("ODD", "0"): "ODD", ("ODD", "1"): "EVEN"},
    start="EVEN", accept={"ODD"},
    meanings={"EVEN": "An even number of 1s have been seen so far.",
              "ODD": "An odd number of 1s have been seen so far."},
)


def zeros_at_most_seven(w: str) -> bool:
    return w.count("0") <= 7


def _build_at_most_dfa(symbol: str, cap: int, other_symbols: Sequence[str]) -> dm.DFA:
    """A saturating counter DFA: states '0','1',...,str(cap),'cap+' - the
    exact same "saturate past the point it stops mattering" shape as
    Arc 3's own DFA_EXACTLY_TWO_A/DFA_AT_MOST_TWO_A. Accepts iff the count
    of `symbol` seen is <= cap, i.e. every state EXCEPT the saturated top
    state accepts."""
    top = f"{cap}+"
    states = [str(i) for i in range(cap + 1)] + [top]
    transitions: dict[tuple[str, str], str] = {}
    for i in range(cap + 1):
        s = str(i)
        nxt = str(i + 1) if i + 1 <= cap else top
        transitions[(s, symbol)] = nxt
        for other in other_symbols:
            transitions[(s, other)] = s
    transitions[(top, symbol)] = top
    for other in other_symbols:
        transitions[(top, other)] = top
    accept = set(states) - {top}
    meanings = {str(i): f"Exactly {i} '{symbol}'(s) seen so far." for i in range(cap + 1)}
    meanings[top] = f"More than {cap} '{symbol}'(s) seen so far - the exact count no longer matters."
    return dm.DFA(states=states, alphabet=[symbol, *other_symbols], transitions=transitions,
                  start="0", accept=accept, meanings=meanings)


DFA_ZEROS_AT_MOST_SEVEN = _build_at_most_dfa("0", 7, ["1"])


def count_diff_mod_5_is_0(w: str) -> bool:
    return (w.count("1") - w.count("0")) % 5 == 0


def _build_mod_k_diff_dfa(k: int) -> dm.DFA:
    """States are (count('1') - count('0')) mod k - a real finite counter
    that never saturates, because the DIFFERENCE modulo k is itself
    already finite, unlike the raw difference. This is the arc's central
    "modulo compression is real, exact-count compression is not" contrast,
    built as a genuine machine rather than asserted in prose."""
    states = [str(i) for i in range(k)]
    transitions: dict[tuple[str, str], str] = {}
    for i in range(k):
        s = str(i)
        transitions[(s, "1")] = str((i + 1) % k)
        transitions[(s, "0")] = str((i - 1) % k)
    meanings = {str(i): f"(count of 1s) - (count of 0s), taken modulo {k}, is currently {i}." for i in range(k)}
    return dm.DFA(states=states, alphabet=["0", "1"], transitions=transitions,
                  start="0", accept={"0"}, meanings=meanings)


DFA_COUNT_DIFF_MOD_5 = _build_mod_k_diff_dfa(5)


def at_least_three_1s(w: str) -> bool:
    return w.count("1") >= 3


def _build_at_least_dfa(symbol: str, threshold: int, other_symbols: Sequence[str]) -> dm.DFA:
    """States '0','1',...,str(threshold-1),'threshold+' - the saturated top
    state (reached once `symbol` has appeared `threshold` times) is the
    ONLY accepting state, and once reached it can never be left."""
    states = [str(i) for i in range(threshold)] + [f"{threshold}+"]
    top = f"{threshold}+"
    transitions: dict[tuple[str, str], str] = {}
    for i in range(threshold):
        s = str(i)
        nxt = str(i + 1) if i + 1 < threshold else top
        transitions[(s, symbol)] = nxt
        for other in other_symbols:
            transitions[(s, other)] = s
    transitions[(top, symbol)] = top
    for other in other_symbols:
        transitions[(top, other)] = top
    meanings = {str(i): f"Exactly {i} '{symbol}'(s) seen so far." for i in range(threshold)}
    meanings[top] = f"At least {threshold} '{symbol}'(s) seen so far."
    return dm.DFA(states=states, alphabet=[symbol, *other_symbols], transitions=transitions,
                  start="0", accept={top}, meanings=meanings)


DFA_AT_LEAST_THREE_1S = _build_at_least_dfa("1", 3, ["0"])


# ============================================================================
# Wrapping Arc 2's own reference MemoryMachines as real DFA objects - the
# concrete, executable form of "Arc 2 revisited at a deeper level" (spec
# S22): a MemoryMachine was ALWAYS a DFA in every way that matters, Arc 7
# just makes that explicit rather than re-deriving anything.
# ============================================================================


def memory_machine_as_dfa(machine: mm.MemoryMachine) -> dm.DFA:
    alphabet = sorted({sym for (_state, sym) in machine.transition.keys()})
    return dm.DFA(
        states=machine.state_names(), alphabet=alphabet,
        transitions=dict(machine.transition), start=machine.start,
        accept=set(machine.accept), meanings={s.name: s.meaning for s in machine.states},
    )


DFA_DIV3 = memory_machine_as_dfa(mm.MACHINE_DIV3)
# The deliberately-broken "one-or-more a's" machine from Arc 2 (conflates
# ONE and TWO a's) - reused here as Arc 7's own ready-made worked example
# of "a collision that DOES matter" (Compression Attack Lab), rather than
# inventing a second broken machine from scratch.
DFA_BROKEN_ONE_PLUS = memory_machine_as_dfa(mm.BROKEN_MACHINE_ONE_PLUS)


# ============================================================================
# The Language registry - every Arc 7 mission draws its examples from here.
# ============================================================================

CATEGORY_FINITE_MEMORY_FRIENDLY = "finite_memory_friendly"
CATEGORY_CONFUSING_BUT_REGULAR = "confusing_but_regular"
CATEGORY_CANDIDATE_HARD = "candidate_hard"


@dataclass(frozen=True)
class Arc7Language:
    id: str
    description: str
    alphabet: tuple[str, ...]
    predicate: Predicate
    category: str
    dfa: dm.DFA | None = None  # None for candidate-hard languages - no DFA exists


ALL_ARC7_LANGUAGES: dict[str, Arc7Language] = {
    "ends_in_b": Arc7Language(
        "ends_in_b", dm.LANGUAGE_DESCRIPTIONS["ends_in_b"], ("a", "b"),
        dm.INDEPENDENT_PREDICATES["ends_in_b"], CATEGORY_FINITE_MEMORY_FRIENDLY, dm.ALL_REFERENCE_DFAS["ends_in_b"],
    ),
    "case_c": Arc7Language(
        "case_c", dm.LANGUAGE_DESCRIPTIONS["case_c"], ("a", "b"),
        dm.INDEPENDENT_PREDICATES["case_c"], CATEGORY_FINITE_MEMORY_FRIENDLY, dm.ALL_REFERENCE_DFAS["case_c"],
    ),
    "div3": Arc7Language(
        "div3", "binary strings where the number of 1s is divisible by 3", ("0", "1"),
        lambda w: w.count("1") % 3 == 0, CATEGORY_FINITE_MEMORY_FRIENDLY, DFA_DIV3,
    ),
    "odd_1s": Arc7Language(
        "odd_1s", "binary strings containing an odd number of 1s", ("0", "1"),
        odd_number_of_1s, CATEGORY_CONFUSING_BUT_REGULAR, DFA_ODD_1S,
    ),
    "zeros_at_most_seven": Arc7Language(
        "zeros_at_most_seven", "binary strings containing at most seven 0s", ("0", "1"),
        zeros_at_most_seven, CATEGORY_CONFUSING_BUT_REGULAR, DFA_ZEROS_AT_MOST_SEVEN,
    ),
    "count_diff_mod_5": Arc7Language(
        "count_diff_mod_5", "binary strings where (count of 1s) - (count of 0s) is a multiple of 5", ("0", "1"),
        count_diff_mod_5_is_0, CATEGORY_CONFUSING_BUT_REGULAR, DFA_COUNT_DIFF_MOD_5,
    ),
    "at_least_three_1s": Arc7Language(
        "at_least_three_1s", "binary strings containing at least three 1s", ("0", "1"),
        at_least_three_1s, CATEGORY_CONFUSING_BUT_REGULAR, DFA_AT_LEAST_THREE_1S,
    ),
    "equal_counts": Arc7Language(
        "equal_counts", "binary strings with an equal number of 0s and 1s", ("0", "1"),
        equal_zeros_and_ones, CATEGORY_CANDIDATE_HARD, None,
    ),
    "zero_n_one_n": Arc7Language(
        "zero_n_one_n", "strings of the form 0^n 1^n (n zeros followed by exactly n ones)", ("0", "1"),
        zero_n_one_n, CATEGORY_CANDIDATE_HARD, None,
    ),
    "mirror": Arc7Language(
        "mirror", "strings of the form u # reverse(u) for some u in {0,1}*", ("0", "1", "#"),
        mirror_across_separator, CATEGORY_CANDIDATE_HARD, None,
    ),
    "balanced_parens": Arc7Language(
        "balanced_parens", "balanced-parenthesis strings over {(, )}", ("(", ")"),
        balanced_parentheses, CATEGORY_CANDIDATE_HARD, None,
    ),
}

# The capstone's unfamiliar language (spec S15/S6.6): not reused from any
# earlier stage of Arc 7 itself. A "confusing but regular" example
# disguised as a candidate-hard one: length is a multiple of 3 AND the
# number of 'b's is even - both facts individually finite, so their
# conjunction is finite too (product of two small saturating counters),
# even though "multiple of 3" sounds like it could grow without bound.
def _capstone_predicate(w: str) -> bool:
    return len(w) % 3 == 0 and w.count("b") % 2 == 0


def _build_capstone_dfa() -> dm.DFA:
    states = [f"L{i}_B{j}" for i in range(3) for j in range(2)]
    transitions: dict[tuple[str, str], str] = {}
    for i in range(3):
        for j in range(2):
            s = f"L{i}_B{j}"
            transitions[(s, "a")] = f"L{(i + 1) % 3}_B{j}"
            transitions[(s, "b")] = f"L{(i + 1) % 3}_B{(j + 1) % 2}"
    meanings = {f"L{i}_B{j}": f"length mod 3 = {i}, (count of b) mod 2 = {j}." for i in range(3) for j in range(2)}
    return dm.DFA(states=states, alphabet=["a", "b"], transitions=transitions,
                  start="L0_B0", accept={"L0_B0"}, meanings=meanings)


CAPSTONE_LANGUAGE = Arc7Language(
    "capstone", "strings over {a,b} whose length is a multiple of 3 AND contain an even number of b's",
    ("a", "b"), _capstone_predicate, CATEGORY_CONFUSING_BUT_REGULAR, _build_capstone_dfa(),
)


# ============================================================================
# The Future-Behavior Engine (spec S17) - the one function every "is this
# collision real" question in Arc 7 ultimately calls.
# ============================================================================


@dataclass(frozen=True)
class SeparatorResult:
    found: bool
    separator: str | None
    tested_suffixes: tuple[str, ...]
    bound: int
    outcomes: tuple[tuple[str, bool, bool], ...]  # (suffix, result_for_a, result_for_b)


def generate_suffixes_by_length(alphabet: Sequence[str], max_length: int) -> list[str]:
    """ε, then every length-1 string, then every length-2 string, ... up to
    max_length - a stable, deterministic order driven only by `alphabet`'s
    own declared order (never set/dict iteration order)."""
    out = [""]
    frontier = [""]
    for _ in range(max_length):
        frontier = [p + a for p in frontier for a in alphabet]
        out.extend(frontier)
    return out


def find_separator(
    prefix_a: str, prefix_b: str, predicate: Predicate, alphabet: Sequence[str], max_suffix_length: int,
) -> SeparatorResult:
    """Search suffixes by increasing length for one that makes `predicate`
    disagree on (prefix_a + suffix) vs (prefix_b + suffix).

    found=True carries a REAL witness. found=False means only "no
    separator found up to max_suffix_length" - callers must never say
    "equivalent" from this alone (spec S7/S39)."""
    tested = generate_suffixes_by_length(alphabet, max_suffix_length)
    outcomes: list[tuple[str, bool, bool]] = []
    separator: str | None = None
    for suffix in tested:
        ra = predicate(prefix_a + suffix)
        rb = predicate(prefix_b + suffix)
        outcomes.append((suffix, ra, rb))
        if separator is None and ra != rb:
            separator = suffix
    return SeparatorResult(separator is not None, separator, tuple(tested), max_suffix_length, tuple(outcomes))


# ============================================================================
# History generation (spec S18) - deterministic, bounded, safe for large N.
# ============================================================================


def generate_prefix_family(kind: str, count: int, alphabet: Sequence[str] = ("0", "1")) -> list[str]:
    """A small set of named, CONSTRUCTIVE history families. `growth_symbol`
    families (zeros/ones/growth) are the direct pigeonhole witnesses for
    every Arc 7 candidate-hard language above: 0^k requires exactly k more
    1s to complete zero_n_one_n, exactly k more (1s-0s) to balance
    equal_counts, exactly "#0^k" to complete mirror, and "(" * k requires
    exactly k more ")" to balance balanced_parens - one family, four
    genuine stress cases, no per-language special-casing needed."""
    if kind == "zeros":
        return ["0" * i for i in range(count)]
    if kind == "ones":
        return ["1" * i for i in range(count)]
    if kind == "open_parens":
        return ["(" * i for i in range(count)]
    if kind == "alternating":
        return [("01" * i) for i in range(count)]
    if kind == "all_strings_up_to":
        out: list[str] = []
        frontier = [""]
        while len(out) < count and frontier:
            out.extend(frontier)
            frontier = [p + a for p in frontier for a in alphabet]
        return out[:count]
    raise ValueError(f"Unknown history family kind: {kind!r}")


# ============================================================================
# The finite-memory-summary engine (spec S19).
# ============================================================================


@dataclass(frozen=True)
class Summary:
    id: str
    label: str
    fn: Callable[[str], Any]  # history -> hashable category


def make_parity_summary(symbol: str) -> Summary:
    return Summary(f"parity_{symbol}", f"parity of the count of '{symbol}'", lambda w: w.count(symbol) % 2)


def make_modulo_summary(symbol: str, k: int) -> Summary:
    return Summary(f"mod{k}_{symbol}", f"count of '{symbol}' mod {k}", lambda w: w.count(symbol) % k)


def make_capped_count_summary(symbol: str, cap: int) -> Summary:
    return Summary(f"capped{cap}_{symbol}", f"count of '{symbol}', capped at {cap}",
                    lambda w: min(w.count(symbol), cap))


def make_exact_count_summary(symbol: str) -> Summary:
    """The "no compression" baseline - deliberately unbounded, used to let
    the learner SEE that this summary never collides on the tested family
    (spec S8/S9's exact-count contrast)."""
    return Summary(f"exact_{symbol}", f"exact count of '{symbol}'", lambda w: w.count(symbol))


def make_sign_summary(pos_symbol: str, neg_symbol: str) -> Summary:
    def _sign(w: str) -> int:
        d = w.count(pos_symbol) - w.count(neg_symbol)
        return (d > 0) - (d < 0)
    return Summary(f"sign_{pos_symbol}_{neg_symbol}", f"sign of (count '{pos_symbol}' - count '{neg_symbol}')", _sign)


def make_threshold_summary(symbol: str, threshold: int) -> Summary:
    return Summary(f"threshold{threshold}_{symbol}", f"count of '{symbol}', bucketed at threshold {threshold}",
                    lambda w: w.count(symbol) if w.count(symbol) < threshold else f"{threshold}+")


def make_suffix_summary(k: int) -> Summary:
    return Summary(f"suffix{k}", f"last {k} symbol(s) read", lambda w: w[-k:] if k > 0 else "")


def make_count_diff_mod_summary(pos_symbol: str, neg_symbol: str, k: int) -> Summary:
    return Summary(f"diffmod{k}_{pos_symbol}_{neg_symbol}",
                    f"(count '{pos_symbol}' - count '{neg_symbol}') mod {k}",
                    lambda w: (w.count(pos_symbol) - w.count(neg_symbol)) % k)


def make_exact_difference_summary(pos_symbol: str, neg_symbol: str) -> Summary:
    """The "no compression" baseline for the running difference (Mission
    7.1's central quantity) - deliberately unbounded, so the learner can
    SEE it never collides on a strictly growing family."""
    return Summary(f"exact_diff_{pos_symbol}_{neg_symbol}",
                    f"exact value of (count '{pos_symbol}' - count '{neg_symbol}')",
                    lambda w: w.count(pos_symbol) - w.count(neg_symbol))


def make_capped_difference_summary(pos_symbol: str, neg_symbol: str, cap: int) -> Summary:
    """The difference, saturated at +-cap - Mission 7.1's "small deliberate
    budget" that the learner is meant to watch fail."""
    def _capped(w: str) -> int:
        d = w.count(pos_symbol) - w.count(neg_symbol)
        return max(-cap, min(cap, d))
    return Summary(f"capped_diff_{cap}_{pos_symbol}_{neg_symbol}",
                    f"(count '{pos_symbol}' - count '{neg_symbol}'), capped at +-{cap}", _capped)


def make_bucketed_difference_summary(pos_symbol: str, neg_symbol: str, bucket_radius: int) -> Summary:
    """Mission 7.1's {-2,-1,0,+1,+2,2+} style saturating bucket: exact
    values inside [-bucket_radius, bucket_radius], a single overflow
    bucket beyond it in each direction."""
    def _bucket(w: str) -> str:
        d = w.count(pos_symbol) - w.count(neg_symbol)
        if d > bucket_radius:
            return f"{bucket_radius}+"
        if d < -bucket_radius:
            return f"-{bucket_radius}-"
        return str(d)
    return Summary(f"bucket{bucket_radius}_diff_{pos_symbol}_{neg_symbol}",
                    f"(count '{pos_symbol}' - count '{neg_symbol}'), bucketed at +-{bucket_radius}", _bucket)


BUILTIN_SUMMARIES: dict[str, Summary] = {
    s.id: s for s in (
        make_parity_summary("1"), make_parity_summary("0"),
        make_modulo_summary("1", 3), make_modulo_summary("1", 5),
        make_capped_count_summary("1", 2), make_capped_count_summary("0", 7),
        make_exact_count_summary("1"), make_exact_count_summary("0"),
        make_sign_summary("1", "0"),
        make_threshold_summary("1", 3), make_threshold_summary("0", 8),
        make_suffix_summary(1), make_suffix_summary(2),
        make_count_diff_mod_summary("1", "0", 5),
        make_exact_difference_summary("1", "0"),
        make_capped_difference_summary("1", "0", 2),
        make_bucketed_difference_summary("1", "0", 2),
    )
}


def find_collisions(histories: Sequence[str], summary: Summary) -> dict[Any, list[str]]:
    """Group `histories` by `summary.fn` - the FULL grouping (including
    singleton groups), so callers can both display "these summarize to the
    same category" and separately identify which groups are actual
    collisions (len > 1)."""
    groups: dict[Any, list[str]] = {}
    for h in histories:
        key = summary.fn(h)
        groups.setdefault(key, []).append(h)
    return groups


# ============================================================================
# Executing a DFA from an ARBITRARY state (not just dfa.start) - needed to
# check whether two histories that reach the same DFA state truly must
# behave identically forever (they must - this is a determinism fact about
# DFAs, verified explicitly in tests, never merely asserted).
# ============================================================================


def dfa_state_after(dfa: dm.DFA, start_state: str, w: str) -> str | None:
    s: str | None = start_state
    for ch in w:
        if s is None:
            return None
        s = dm.step(dfa, s, ch)
    return s


def dfa_accepts_from(dfa: dm.DFA, start_state: str, w: str) -> bool | None:
    end = dfa_state_after(dfa, start_state, w)
    if end is None:
        return None
    return end in dfa.accept


def dfa_states_distinguishable(dfa: dm.DFA, state_a: str, state_b: str) -> bool:
    """Whether Arc 6's own table-filling algorithm marks (state_a,
    state_b) as distinguishable in the REACHABLE restriction of `dfa` -
    the single point of truth this module cross-checks find_separator
    against for every genuinely regular Arc 7 language (see
    toc_arc7_model_tests.py)."""
    reachable = build_reachable_dfa(dfa)
    if state_a not in reachable.states or state_b not in reachable.states:
        raise ValueError("Both states must be reachable to compare distinguishability.")
    result = table_filling(reachable)
    order_index = {s: i for i, s in enumerate(reachable.states)}
    pair = (state_a, state_b) if order_index[state_a] <= order_index[state_b] else (state_b, state_a)
    if pair not in result.marked:
        return False  # same state - never distinguishable from itself
    return result.marked[pair]


# ============================================================================
# Case File integration - LanguageCase objects for every NEW Arc 7 language.
# Candidate-hard languages have no matching Rule type, so - exactly the
# established, documented placeholder pattern from nfa_capstone.py and
# arc6_capstone.py - `hidden_rule` is a PLACEHOLDER never evaluated for
# membership; every real membership check in this arc goes through this
# module's own predicates, never through m.evaluate_rule.
# ============================================================================

CASE_EQUAL_COUNTS = m.LanguageCase(
    id="case_equal01", case_number="#010", title="Equal Zeros and Ones",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "equal-count-of-0s-and-1s (placeholder, see module docstring)"}),
    specimens=["", "01", "10", "0011", "0101", "000111", "0", "1", "001", "011"],
)

CASE_ZERO_N_ONE_N = m.LanguageCase(
    id="case_0n1n", case_number="#011", title="Blocks That Must Match",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "0^n-1^n-blocks (placeholder, see module docstring)"}),
    specimens=["", "01", "0011", "000111", "0111", "001", "010101", "00011"],
)

CASE_MIRROR = m.LanguageCase(
    id="case_mirror", case_number="#012", title="The Mirror Record",
    alphabet=["0", "1", "#"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "u-hash-reverse(u) (placeholder, see module docstring)"}),
    specimens=["#", "0#0", "01#10", "011#110", "01#01", "0#1", "10#010"],
)

CASE_BALANCED_PARENS = m.LanguageCase(
    id="case_parens", case_number="#013", title="The Balanced Ledger",
    alphabet=["(", ")"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "balanced-parentheses (placeholder, see module docstring)"}),
    specimens=["", "()", "(())", "()()", "(()", ")(", "((()))"],
)

CASE_CAPSTONE = m.LanguageCase(
    id="case_arc7_capstone", case_number="#014", title="Length and the b-Count",
    alphabet=["a", "b"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "length-mult-3-and-even-b (placeholder, see module docstring)"}),
    specimens=["", "abb", "aaa", "bba", "aaabbb", "ab", "aab", "abbabb"],
)

ALL_ARC7_CASES: dict[str, m.LanguageCase] = {
    "case_equal01": CASE_EQUAL_COUNTS, "case_0n1n": CASE_ZERO_N_ONE_N,
    "case_mirror": CASE_MIRROR, "case_parens": CASE_BALANCED_PARENS,
    "case_arc7_capstone": CASE_CAPSTONE,
}
