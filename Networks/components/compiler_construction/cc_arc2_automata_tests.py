"""Independent-oracle tests for cc_arc2_regex_model.py's NFA/DFA layer:
Thompson construction, epsilon closure, move, NFA execution, and subset
construction. Expected results are hand-specified from the automaton's
real graph structure, not derived from the algorithm under test.

Run via:
    python -m components.compiler_construction.cc_arc2_automata_tests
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


# --- Thompson construction: literal fragment ---------------------------------

lit_frag = r.build_nfa(r.parse("a"))
check("literal 'a' fragment has exactly one edge", len(lit_frag.edges) == 1)
check("literal 'a' fragment's single edge is labeled 'a'", lit_frag.edges[0][1] == "a")
check("literal 'a' fragment start != accept", lit_frag.start != lit_frag.accept)

# --- Concatenation: edges include an epsilon bridge --------------------------

concat_frag = r.build_nfa(r.parse("ab"))
epsilon_edges = [e for e in concat_frag.edges if e[1] is r.EPSILON]
check("'ab' fragment has at least one epsilon edge bridging the two literals", len(epsilon_edges) >= 1)
non_eps_labels = sorted(e[1] for e in concat_frag.edges if e[1] is not r.EPSILON)
check("'ab' fragment has exactly the literal edges 'a' and 'b'", non_eps_labels == ["a", "b"])

# --- Union: epsilon-split construction (Part 3.5) ----------------------------

union_frag = r.build_nfa(r.parse("a|b"))
union_eps = [e for e in union_frag.edges if e[1] is r.EPSILON]
check("'a|b' fragment has exactly 4 epsilon edges (split in, merge out, x2 branches)", len(union_eps) == 4)
check("run_nfa('a|b', 'a') is True", r.run_nfa(union_frag, "a") is True)
check("run_nfa('a|b', 'b') is True", r.run_nfa(union_frag, "b") is True)
check("run_nfa('a|b', 'c') is False", r.run_nfa(union_frag, "c") is False)
check("run_nfa('a|b', '') is False", r.run_nfa(union_frag, "") is False)

# --- Star fragment: accepts empty string, has a self-loop epsilon -----------

star_frag = r.build_nfa(r.parse("a*"))
check("run_nfa('a*', '') is True", r.run_nfa(star_frag, "") is True)
check("run_nfa('a*', 'a') is True", r.run_nfa(star_frag, "a") is True)
check("run_nfa('a*', 'aaa') is True", r.run_nfa(star_frag, "aaa") is True)
check("run_nfa('a*', 'b') is False", r.run_nfa(star_frag, "b") is False)
star_eps = [e for e in star_frag.edges if e[1] is r.EPSILON]
check("'a*' fragment has a loop-back epsilon edge (accept -> inner start)",
      any(e[0] != star_frag.start and e[2] != star_frag.accept for e in star_eps))

# --- Plus fragment: does NOT accept empty string -----------------------------

plus_frag = r.build_nfa(r.parse("a+"))
check("run_nfa('a+', '') is False (one-or-more requires at least one)", r.run_nfa(plus_frag, "") is False)
check("run_nfa('a+', 'a') is True", r.run_nfa(plus_frag, "a") is True)
check("run_nfa('a+', 'aaaa') is True", r.run_nfa(plus_frag, "aaaa") is True)

# --- Epsilon closure: hand-specified small example ---------------------------
# q0 --eps--> q1 --eps--> q2 --a--> q3(accept)
edges = ((0, r.EPSILON, 1), (1, r.EPSILON, 2), (2, "a", 3))
closure_from_0 = r.epsilon_closure(edges, frozenset({0}))
check("epsilon_closure({0}) reaches {0,1,2} via chained epsilon edges", closure_from_0 == frozenset({0, 1, 2}))
closure_from_3 = r.epsilon_closure(edges, frozenset({3}))
check("epsilon_closure({3}) is just {3} (no outgoing epsilon edges)", closure_from_3 == frozenset({3}))

moved = r.move(edges, closure_from_0, "a")
check("move({0,1,2}, 'a') reaches {3} via the labeled edge", moved == frozenset({3}))
moved_wrong = r.move(edges, closure_from_0, "b")
check("move({0,1,2}, 'b') reaches nothing (no matching edge)", moved_wrong == frozenset())

# --- NFA execution trace shape (Part 7) --------------------------------------

trace = r.run_nfa_trace(r.build_nfa(r.parse("ab")), "ab")
check("run_nfa_trace('ab' pattern, 'ab' input) has 3 steps (initial + 2 chars)", len(trace) == 3)
check("first trace step consumed is None (initial closure)", trace[0]["consumed"] is None)
check("second trace step consumed 'a'", trace[1]["consumed"] == "a")
check("last trace step is accepting", trace[-1]["accepting"] is True)

fail_trace = r.run_nfa_trace(r.build_nfa(r.parse("ab")), "ac")
check("run_nfa_trace on a non-matching input ends non-accepting", fail_trace[-1]["accepting"] is False)


# --- Subset construction: (a|b)c, hand-worked -------------------------------

frag = r.build_nfa(r.parse("(a|b)c"))
dfa = r.subset_construction(frag, ("a", "b", "c"))
check("subset construction of (a|b)c creates a trap state", dfa.trap is not None)
check("dfa_run((a|b)c, 'ac') is True", r.dfa_run(dfa, "ac") is True)
check("dfa_run((a|b)c, 'bc') is True", r.dfa_run(dfa, "bc") is True)
check("dfa_run((a|b)c, 'cc') is False", r.dfa_run(dfa, "cc") is False)
check("dfa_run((a|b)c, 'a') is False (incomplete)", r.dfa_run(dfa, "a") is False)
check("dfa_run((a|b)c, '') is False", r.dfa_run(dfa, "") is False)
check("subset construction produces exactly one start state (id 0)", dfa.start == 0)
check("subset equality is set-based: DFA state count is small and bounded (<=6 for this tiny example)",
      len(dfa.states) <= 6, str(len(dfa.states)))

# Trap-state totality: every (state, symbol) pair must have a transition
check("every DFA state has a transition for every alphabet symbol (total function)",
      all((s, ch) in dfa.transitions for s in range(len(dfa.states)) for ch in ("a", "b", "c")))

# --- Subset construction: a* over alphabet {a} - accepting includes start ---

star_dfa = r.subset_construction(r.build_nfa(r.parse("a*")), ("a",))
check("a* DFA start state IS accepting (matches empty string)", star_dfa.start in star_dfa.accept)
check("a* DFA accepts 'aaa'", r.dfa_run(star_dfa, "aaa") is True)
check("a* DFA accepts ''", r.dfa_run(star_dfa, "") is True)

dfa_trace = r.dfa_run_trace(star_dfa, "aa")
check("dfa_run_trace has 3 steps for 2-char input (initial + 2)", len(dfa_trace) == 3)
check("dfa_run_trace's initial step is accepting for a*", dfa_trace[0]["accepting"] is True)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
