"""Standalone test suite for Arc 6's four conversion algorithms (Thompson
construction, subset construction, DFA minimization, GNFA/state
elimination) plus the full pipeline. Run via:

    python -m components.theory_of_computation.toc_arc6_model_tests

Every algorithm is tested against an INDEPENDENT oracle (never both sides
of an assertion built from the same function - see each section's own
comment), across MANY controlled regexes/automata, not just the lesson's
own worked examples (spec's Oracle Strategy / Generated Test Cases
requirements).
"""

import io
import sys
import itertools
from dataclasses import replace

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_regex_model as rx
from components.theory_of_computation import toc_nfa_model as nm
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation.toc_thompson_model import (
    thompson, break_missing_epsilon, break_star_cannot_repeat, break_star_cannot_skip,
)
from components.theory_of_computation.toc_subset_construction import (
    build_subset_construction, subset_label, EMPTY_SUBSET_LABEL,
)
from components.theory_of_computation.toc_dfa_minimization import (
    reachable_states, unreachable_states, build_reachable_dfa, table_filling,
    build_minimized_dfa, partition_refinement, minimize,
)
from components.theory_of_computation.toc_gnfa_model import (
    GNFA, GNFA_START, GNFA_FINAL, dfa_to_gnfa, eliminate_state, eliminate_all, simplify,
)

passed = 0
failed: list[str] = []


def check(name: str, cond: bool) -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}")


def literal_alphabet(node) -> set[str]:
    if isinstance(node, rx.Literal):
        return {node.symbol}
    if isinstance(node, (rx.Epsilon, rx.EmptyLanguage)):
        return set()
    if isinstance(node, (rx.Union, rx.Concat)):
        return literal_alphabet(node.left) | literal_alphabet(node.right)
    if isinstance(node, rx.Star):
        return literal_alphabet(node.inner)
    return set()


def bounded_strings(alphabet: list[str], max_len: int) -> list[str]:
    out = [""]
    for n in range(1, max_len + 1):
        out += ["".join(p) for p in itertools.product(alphabet, repeat=n)]
    return out


# --- THOMPSON: constructor tests + edge cases -------------------------------

check("literal fragment has exactly 2 states, 1 edge",
      (lambda r: (len(r.nfa.states) == 2 and sum(len(v) for v in r.nfa.transitions.values()) == 1))(thompson(rx.Literal("a"))))
check("epsilon fragment has exactly 2 states, 1 epsilon edge, 0 symbol edges",
      (lambda r: (len(r.nfa.states) == 2 and not r.nfa.transitions and sum(len(v) for v in r.nfa.epsilon_transitions.values()) == 1))(thompson(rx.Epsilon())))
check("empty-language fragment has 2 states and ZERO edges of any kind",
      (lambda r: (len(r.nfa.states) == 2 and not r.nfa.transitions and not r.nfa.epsilon_transitions))(thompson(rx.EmptyLanguage())))
check("epsilon fragment accepts empty string, empty-language fragment does not",
      nm.accepts(thompson(rx.Epsilon()).nfa, "") and not nm.accepts(thompson(rx.EmptyLanguage()).nfa, ""))
check("star of empty-language accepts only empty string (∅* = {ε})",
      nm.accepts(thompson(rx.Star(rx.EmptyLanguage())).nfa, "") and not nm.accepts(thompson(rx.Star(rx.EmptyLanguage())).nfa, "a"))
check("union containing epsilon accepts empty string",
      nm.accepts(thompson(rx.Union(rx.Literal("a"), rx.Epsilon())).nfa, ""))
check("concat with empty-language accepts nothing",
      not any(nm.accepts(thompson(rx.Concat(rx.Literal("a"), rx.EmptyLanguage())).nfa, w) for w in ["", "a", "aa"]))
check("Thompson construction steps are in post-order (children strictly before parent)",
      (lambda steps: all(steps.index(s) > max([steps.index(c) for c in steps if c.path[:len(s.path)] == s.path and c.path != s.path], default=-1) for s in steps))(thompson(rx.parse("(a|b)c")).steps))
check("fresh state IDs never collide across a construction",
      (lambda r: len(r.nfa.states) == len(set(r.nfa.states)))(thompson(rx.parse("((a|b)*c)|(d(e|f)*)"))))
check("Thompson debugger: missing-epsilon break actually changes acceptance on some string",
      (lambda r, broken: any(nm.accepts(r.nfa, w) != nm.accepts(broken, w) for w in ["", "a", "aa", "aaa"]))(
          (r := thompson(rx.parse("a*"))), break_missing_epsilon(r)))
_star_result = thompson(rx.parse("a*"))
_star_step = next(s for s in _star_result.steps if s.node_kind == "star")
check("Thompson debugger: star-cannot-repeat break rejects two repetitions but accepts one",
      (lambda broken: not nm.accepts(broken, "aa") and nm.accepts(broken, "a"))(
          break_star_cannot_repeat(_star_result, _star_step.new_edges[2][0], _star_step.new_edges[0][2])))
check("Thompson debugger: star-cannot-skip break rejects the empty string",
      not nm.accepts(break_star_cannot_skip(thompson(rx.parse("a*")), thompson(rx.parse("a*")).fragment.start,
                                             thompson(rx.parse("a*")).fragment.accept), ""))

# --- SUBSET: constructor tests + edge cases ---------------------------------

check("epsilon closure of a state with no epsilon edges is just itself",
      nm.epsilon_closure(nm.NFA(states=["A"], alphabet=[], transitions={}, epsilon_transitions={}, start="A", accept=set()), "A") == {"A"})
check("epsilon closure follows an epsilon CYCLE without infinite looping",
      nm.epsilon_closure(nm.NFA_EPSILON_CYCLE, "Q1") == {"Q1", "Q2"})
check("subset construction on an NFA with an epsilon cycle terminates and is correct",
      all(nm.accepts(nm.NFA_EPSILON_CYCLE, w) == dm.accepts(build_subset_construction(nm.NFA_EPSILON_CYCLE).dfa, w)
          for w in ["", "a", "aa"]))
check("duplicate subset discovery: two different paths reaching the same subset share one DFA state",
      (lambda res: len(res.dfa.states) == len({subset_label(s, nm.NFA_ALTERNATIVE.states) for s in res.subset_of_state.values()}))(
          build_subset_construction(nm.NFA_ALTERNATIVE)))
_dead_branch_nfa = nm.NFA(states=["S", "F"], alphabet=["a", "b"], transitions={("S", "a"): {"F"}},
                          epsilon_transitions={}, start="S", accept={"F"})
check("empty subset is reachable and correctly labeled for a machine with a genuine dead branch",
      (lambda res: EMPTY_SUBSET_LABEL in res.dfa.states and
                   res.subset_of_state[EMPTY_SUBSET_LABEL] == frozenset() and
                   dm.accepts(res.dfa, "b") is False)(build_subset_construction(_dead_branch_nfa)))
check("a subset is accepting iff it contains AT LEAST ONE (not all) NFA accepting states",
      (lambda res: all((lbl in res.dfa.accept) == bool(res.subset_of_state[lbl] & nm.NFA_ALTERNATIVE.accept) for lbl in res.dfa.states))(
          build_subset_construction(nm.NFA_ALTERNATIVE)))
check("only reachable subsets become DFA states (never the full 2^n powerset)",
      len(build_subset_construction(nm.NFA_CAPSTONE).dfa.states) < 2 ** len(nm.NFA_CAPSTONE.states))
check("unreachable NFA states never appear in any discovered subset",
      (lambda res: "Q2" not in {s for subset in res.subset_of_state.values() for s in subset})(
          build_subset_construction(replace(nm.NFA_EPSILON_CHAIN, epsilon_transitions={"Q0": {"Q1"}}))))
check("multi-symbol alphabet subset construction agrees with NFA on all bounded strings",
      all(nm.accepts(nm.NFA_CAPSTONE, w) == dm.accepts(build_subset_construction(nm.NFA_CAPSTONE).dfa, w)
          for w in bounded_strings(["0", "1"], 5)))

# --- MINIMIZATION: constructor tests + edge cases ---------------------------

_dfa_with_unreachable = dm.DFA(
    states=["A", "B", "UNREACH"], alphabet=["0"],
    transitions={("A", "0"): "B", ("B", "0"): "B", ("UNREACH", "0"): "UNREACH"},
    start="A", accept={"B"}, meanings={"A": "", "B": "", "UNREACH": ""},
)
check("unreachable state is correctly identified and removed",
      unreachable_states(_dfa_with_unreachable) == ["UNREACH"] and
      "UNREACH" not in build_reachable_dfa(_dfa_with_unreachable).states)

_all_accepting = dm.DFA(states=["A", "B"], alphabet=["0"], transitions={("A", "0"): "B", ("B", "0"): "A"},
                        start="A", accept={"A", "B"}, meanings={"A": "", "B": ""})
check("all-accepting DFA: A and B are equivalent (both always accept), minimizes to 1 state",
      len(minimize(_all_accepting)[3].states) == 1)

_no_accepting = dm.DFA(states=["A", "B"], alphabet=["0"], transitions={("A", "0"): "B", ("B", "0"): "A"},
                       start="A", accept=set(), meanings={"A": "", "B": ""})
check("no-accepting DFA: A and B are equivalent (both always reject), minimizes to 1 state",
      len(minimize(_no_accepting)[3].states) == 1)

check("already-minimal DFA (case_a) minimizes to the same number of states",
      len(minimize(dm.DFA_EVEN_ONES)[3].states) == len(dm.DFA_EVEN_ONES.states))

check("recursive distinguishability: a pair only distinguishable via a chain of propagation rounds is found",
      (lambda res: any(ev.reason == "propagation" for ev in res.events))(table_filling(build_reachable_dfa(dm.DFA_CAPSTONE))))

check("multiple equivalence classes: minimizing DFA_COMBINED_EVEN0_END1 preserves its language with fewer/equal states",
      all(dm.accepts(dm.DFA_COMBINED_EVEN0_END1, w) == dm.accepts(minimize(dm.DFA_COMBINED_EVEN0_END1)[3], w)
          for w in bounded_strings(["0", "1"], 6)) and
      len(minimize(dm.DFA_COMBINED_EVEN0_END1)[3].states) <= len(dm.DFA_COMBINED_EVEN0_END1.states))

check("table_filling and partition_refinement agree on every reference DFA",
      all(sorted([frozenset(g) for g in table_filling(build_reachable_dfa(d)).equivalence_classes], key=lambda s: sorted(s)) ==
          sorted([frozenset(g) for g in partition_refinement(build_reachable_dfa(d))], key=lambda s: sorted(s))
          for d in dm.ALL_REFERENCE_DFAS.values()))

check("transitions into a merged group correctly repoint to the group's representative",
      (lambda mn: all(mn.transitions.get((s, a)) in mn.states for (s, a) in mn.transitions))(minimize(_all_accepting)[3]))

# --- STATE ELIMINATION: constructor tests + edge cases ----------------------

_g_direct_only = GNFA(states=[GNFA_START, "X", GNFA_FINAL], start=GNFA_START, final=GNFA_FINAL,
                       labels={(GNFA_START, "X"): rx.Epsilon(), ("X", GNFA_FINAL): rx.Literal("a")})
check("direct-edge-only elimination: eliminating X yields exactly 'a'",
      rx.to_text(eliminate_all(_g_direct_only, ["X"]).final_regex) == "a")

_g_loop_only = GNFA(states=[GNFA_START, "K", GNFA_FINAL], start=GNFA_START, final=GNFA_FINAL,
                     labels={(GNFA_START, "K"): rx.Epsilon(), ("K", "K"): rx.Literal("a"), ("K", GNFA_FINAL): rx.Epsilon()})
check("loop-only elimination: eliminating K yields a*",
      rx.matches(eliminate_all(_g_loop_only, ["K"]).final_regex, "aaa") and
      rx.matches(eliminate_all(_g_loop_only, ["K"]).final_regex, ""))

_g_epsilon_edge = GNFA(states=[GNFA_START, GNFA_FINAL], start=GNFA_START, final=GNFA_FINAL,
                       labels={(GNFA_START, GNFA_FINAL): rx.Epsilon()})
check("a GNFA with only an epsilon edge (no states to eliminate) accepts only the empty string",
      rx.matches(eliminate_all(_g_epsilon_edge, []).final_regex, "") and
      not rx.matches(eliminate_all(_g_epsilon_edge, []).final_regex, "a"))

_g_empty_edge = GNFA(states=[GNFA_START, GNFA_FINAL], start=GNFA_START, final=GNFA_FINAL, labels={})
check("a GNFA with ∅ between start and final (no path at all) accepts nothing",
      not rx.matches(eliminate_all(_g_empty_edge, []).final_regex, "") and
      not rx.matches(eliminate_all(_g_empty_edge, []).final_regex, "a"))

check("multiple elimination steps on a 3-intermediate-state GNFA agree with the source DFA",
      (lambda d: all(dm.accepts(d, w) == rx.matches(eliminate_all(dfa_to_gnfa(d), list(d.states)).final_regex, w)
                     for w in bounded_strings(d.alphabet, 6)))(dm.DFA_COMBINED_EVEN0_END1))

check("different elimination orders on the same GNFA produce the same LANGUAGE",
      (lambda d: (lambda e1, e2: all(rx.matches(e1.final_regex, w) == rx.matches(e2.final_regex, w)
                                     for w in bounded_strings(d.alphabet, 6)))(
          eliminate_all(dfa_to_gnfa(d), list(d.states)), eliminate_all(dfa_to_gnfa(d), list(reversed(d.states)))))(
          dm.DFA_EXACTLY_TWO_A))

check("safe simplification: ∅|R=R, R|∅=R", simplify(rx.Union(rx.EmptyLanguage(), rx.Literal("a"))) == rx.Literal("a") and
      simplify(rx.Union(rx.Literal("a"), rx.EmptyLanguage())) == rx.Literal("a"))
check("safe simplification: εR=R, Rε=R", simplify(rx.Concat(rx.Epsilon(), rx.Literal("a"))) == rx.Literal("a") and
      simplify(rx.Concat(rx.Literal("a"), rx.Epsilon())) == rx.Literal("a"))
check("safe simplification: ∅R=∅, R∅=∅", isinstance(simplify(rx.Concat(rx.EmptyLanguage(), rx.Literal("a"))), rx.EmptyLanguage) and
      isinstance(simplify(rx.Concat(rx.Literal("a"), rx.EmptyLanguage())), rx.EmptyLanguage))
check("safe simplification: ∅*=ε", isinstance(simplify(rx.Star(rx.EmptyLanguage())), rx.Epsilon))

# --- PIPELINE: regex -> Thompson -> subset -> minimization -> GNFA -> elimination -> regex ---

_PIPELINE_REGEXES = ["a", "a|b", "ab", "a*", "(a|b)*", "ab*", "a*b", "(ab)*", "(a|b)c", "a(b|c)",
                     "(a*)*", "a*|b*", "(a|ε)b", "0(0|1)*1", "(0|1)*", "∅*", "a∅", "∅a", "∅", "ε"]

pipeline_checks = 0
for text in _PIPELINE_REGEXES:
    node = rx.parse(text)
    alphabet = sorted(literal_alphabet(node))
    strings = bounded_strings(alphabet, 4)

    result = thompson(node)
    subset_result = build_subset_construction(result.nfa)
    reachable_dfa, unreachable, tf_result, minimized = minimize(subset_result.dfa)
    pr = partition_refinement(reachable_dfa)

    if minimized.start is not None:
        g = dfa_to_gnfa(minimized)
        elim1 = eliminate_all(g, list(minimized.states))
        elim2 = eliminate_all(g, list(reversed(minimized.states)))

    for w in strings:
        pipeline_checks += 1
        check(f"pipeline[thompson][{text!r}] on {w!r}", rx.matches(node, w) == nm.accepts(result.nfa, w))
        pipeline_checks += 1
        check(f"pipeline[subset][{text!r}] on {w!r}", nm.accepts(result.nfa, w) == dm.accepts(subset_result.dfa, w))
        pipeline_checks += 1
        check(f"pipeline[minimize][{text!r}] on {w!r}", dm.accepts(reachable_dfa, w) == dm.accepts(minimized, w))
        if minimized.start is not None:
            pipeline_checks += 1
            check(f"pipeline[elimination-fwd][{text!r}] on {w!r}", dm.accepts(minimized, w) == rx.matches(elim1.final_regex, w))
            pipeline_checks += 1
            check(f"pipeline[elimination-rev][{text!r}] on {w!r}", dm.accepts(minimized, w) == rx.matches(elim2.final_regex, w))

    check(f"pipeline[cross-validate minimization][{text!r}]",
          sorted([frozenset(gr) for gr in pr], key=lambda s: sorted(s)) ==
          sorted([frozenset(gr) for gr in tf_result.equivalence_classes], key=lambda s: sorted(s)))

print(f"\n{passed}/{passed + len(failed)} checks passed ({pipeline_checks} of those from the full-pipeline sweep "
      f"across {len(_PIPELINE_REGEXES)} controlled regexes).")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
