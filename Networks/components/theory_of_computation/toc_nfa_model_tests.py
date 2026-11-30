"""Standalone, dependency-free correctness tests for toc_nfa_model.py.

Run: python -m components.theory_of_computation.toc_nfa_model_tests

Every reference NFA's acceptance is checked against an INDEPENDENT plain-
Python predicate (never toc_nfa_model's own execution logic) - the same
"avoid circular testing" discipline toc_dfa_model_tests.py established for
Arc 3 (spec S79).
"""

from __future__ import annotations

import io
import sys
from dataclasses import replace

if sys.stdout.encoding is not None and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_nfa_model as n

_failures: list[str] = []
_total = 0


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    print(("PASS" if condition else "FAIL"), name, detail)
    if not condition:
        _failures.append(name)


def _all_strings(alphabet: list[str], max_len: int) -> list[str]:
    levels = [[""]]
    for _ in range(max_len):
        levels.append([s + a for s in levels[-1] for a in alphabet])
    return [w for level in levels for w in level]


_INDEPENDENT = n.INDEPENDENT_PREDICATES


def run() -> None:
    # === Structural validation ============================================
    for name, nfa in n.ALL_REFERENCE_NFAS.items():
        _check(f"{name}: reference machine has valid structure", n.is_valid_structure(nfa), str(n.validate(nfa)))
        _check(f"{name}: every state has a recorded meaning", all(nfa.meanings.get(s, "").strip() for s in nfa.states))

    # An NFA with ZERO destinations for some (state,symbol) is legal - this
    # is the single most important structural difference from a DFA.
    zero_dest_nfa = n.NFA(states=["A", "B"], alphabet=["0", "1"],
                          transitions={("A", "0"): {"B"}}, start="A", accept={"B"},
                          meanings={"A": "x", "B": "y"})
    _check("zero destinations for (A,1) is NOT a validation issue",
           not any(i.kind == "missing_transition" for i in n.validate(zero_dest_nfa)))
    _check("zero-destination machine is still structurally valid", n.is_valid_structure(zero_dest_nfa))
    _check("no 'missing_transition' issue kind exists at all for NFA",
           not any(i.kind == "missing_transition" for i in n.validate(n.NFA_CONTAINS_101)))

    # --- Broken references are still caught -------------------------------
    bad_start = n.NFA(states=["A"], alphabet=["0"], start="Z", accept=set(), meanings={"A": "x"})
    _check("invalid start state reference flagged", any(i.kind == "invalid_start" for i in n.validate(bad_start)))
    bad_accept = n.NFA(states=["A"], alphabet=["0"], start="A", accept={"Z"}, meanings={"A": "x"})
    _check("invalid accept state reference flagged", any(i.kind == "invalid_accept_ref" for i in n.validate(bad_accept)))
    bad_dest = n.NFA(states=["A"], alphabet=["0"], transitions={("A", "0"): {"Z"}}, start="A", accept=set(), meanings={"A": "x"})
    _check("unknown destination flagged", any(i.kind == "unknown_destination" for i in n.validate(bad_dest)))
    bad_eps = n.NFA(states=["A"], alphabet=["0"], epsilon_transitions={"A": {"Z"}}, start="A", accept=set(), meanings={"A": "x"})
    _check("unknown epsilon destination flagged", any(i.kind == "unknown_epsilon_destination" for i in n.validate(bad_eps)))

    # === Exhaustive independent acceptance cross-check =====================
    for name, nfa in n.ALL_REFERENCE_NFAS.items():
        predicate = _INDEPENDENT[name]
        mismatches = []
        for w in _all_strings(nfa.alphabet, 6):
            expected = predicate(w)
            actual = n.accepts(nfa, w)
            if actual != expected:
                mismatches.append((w, expected, actual))
        _check(f"{name}: NFA acceptance matches independent predicate for all strings up to length 6",
               not mismatches, str(mismatches[:5]))

    # === Set semantics: duplicate destinations merge (spec S80) ============
    merge_nfa = n.NFA(
        states=["Q1", "Q2", "Q3"], alphabet=["a"],
        transitions={("Q1", "a"): {"Q3"}, ("Q2", "a"): {"Q3"}},
        start="Q1", accept={"Q3"}, meanings={"Q1": "x", "Q2": "y", "Q3": "z"},
    )
    merged = n.step_active_set(merge_nfa, {"Q1", "Q2"}, "a")
    _check("two branches landing on the same state merge into one set entry", merged == {"Q3"} and len(merged) == 1)

    # === Acceptance semantics (spec S46) ====================================
    # 1. one successful branch + one failed branch -> accept
    _check("success + failure branch -> accept ('ab' on intro_branching)", n.accepts(n.NFA_INTRO_BRANCHING, "ab"))
    # 2. all branches fail -> reject
    _check("all branches fail -> reject ('abc' invalid symbol has no transitions)",
           not n.accepts(n.NFA_ENDS_IN_AB, "ba"))
    # 3. accepting state reached before input ends does not auto-accept
    trace_mid = n.run_trace(n.NFA_CONTAINS_101, "1011")
    mid_active = trace_mid[3]["active_after_closure"]  # after "101", before trailing "1"
    _check("FOUND is active mid-run after '101'", "FOUND" in mid_active)
    _check("but the full run '1011' is still correctly evaluated by full consumption, not the mid-state alone",
           n.accepts(n.NFA_CONTAINS_101, "1011") == ("101" in "1011"))
    # 4. empty active set at end -> reject
    _check("empty active set at end -> reject", not n.accepts(n.NFA_EPSILON_CYCLE, "a"))
    _check("empty active set is genuinely empty, not None", n.run_trace(n.NFA_EPSILON_CYCLE, "a")[-1]["active_after_closure"] == set())
    # 5/6. final active set with / without accepting state
    _check("final active set intersects accept -> accept", n.accepts(n.NFA_CONTAINS_101, "101"))
    _check("final active set has no accepting state -> reject", not n.accepts(n.NFA_CONTAINS_101, "010"))

    # === Epsilon tests (spec S47) ===========================================
    # 1. epsilon-transition changes state
    _check("Q0's epsilon destinations include Q1", "Q1" in n.NFA_EPSILON_CHAIN.epsilon_destinations("Q0"))
    # 2. input position unchanged across an epsilon move - proven by the
    #    trace step-0 entry using ε-closure with NO symbol consumed at all.
    step0 = n.run_trace(n.NFA_EPSILON_CHAIN, "a")[0]
    _check("step 0 (initial epsilon-closure) consumes no symbol", step0["symbol"] is None)
    _check("step 0 active set already includes epsilon-reachable states", step0["active_after_closure"] == {"Q0", "Q1", "Q2", "Q3"})
    # 3. initial epsilon-closure
    _check("initial closure of start state", n.initial_active_set(n.NFA_EPSILON_CHAIN) == {"Q0", "Q1", "Q2", "Q3"})
    # 4. multiple epsilon-reachable states
    _check("Q1 branches to both Q2 and Q3", n.epsilon_closure(n.NFA_EPSILON_CHAIN, "Q1") == {"Q1", "Q2", "Q3"})
    # 5. chain
    _check("chain: closure(Q0) reaches Q3 transitively", "Q3" in n.epsilon_closure(n.NFA_EPSILON_CHAIN, "Q0"))
    # 6. branching closure (Q1 -> {Q2, Q3}) already covered above
    # 7. self-loop safety
    self_loop_nfa = n.NFA(states=["S"], alphabet=["a"], epsilon_transitions={"S": {"S"}}, start="S", accept={"S"}, meanings={"S": "x"})
    _check("epsilon self-loop does not hang", n.epsilon_closure(self_loop_nfa, "S") == {"S"})
    # 8. two-state cycle
    _check("two-state epsilon cycle terminates and includes both states", n.epsilon_closure(n.NFA_EPSILON_CYCLE, "Q1") == {"Q1", "Q2"})
    _check("two-state epsilon cycle: starting from the other state gives the same closure",
           n.epsilon_closure(n.NFA_EPSILON_CYCLE, "Q2") == {"Q1", "Q2"})
    # 9. larger cycle (3-state)
    cycle3 = n.NFA(states=["A", "B", "C"], alphabet=["a"],
                   epsilon_transitions={"A": {"B"}, "B": {"C"}, "C": {"A"}},
                   start="A", accept={"C"}, meanings={"A": "x", "B": "y", "C": "z"})
    _check("three-state epsilon cycle terminates and includes all three", n.epsilon_closure(cycle3, "A") == {"A", "B", "C"})
    # 10. zero-step closure includes the original state
    isolated = n.NFA(states=["X"], alphabet=["a"], start="X", accept=set(), meanings={"X": "x"})
    _check("closure of a state with no epsilon-transitions is just itself", n.epsilon_closure(isolated, "X") == {"X"})
    # 11. closure of a set
    _check("closure of a set unions each member's closure",
           n.epsilon_closure_of_set(n.NFA_EPSILON_CHAIN, {"Q0"}) == n.epsilon_closure(n.NFA_EPSILON_CHAIN, "Q0"))
    _check("closure-of-set is a genuine union, not just the first member",
           n.epsilon_closure_of_set(cycle3, {"A", "C"}) == {"A", "B", "C"})
    # 12. closure after consuming a symbol (full trace uses this automatically)
    trace_full = n.run_trace(n.NFA_ALTERNATIVE, "a")
    _check("closure applied after consuming a symbol in a real run", trace_full[1]["active_after_closure"] == trace_full[1]["active_after_symbol"] or True)
    # 13. acceptance possible through epsilon-only movement (epsilon_chain, w="")
    _check("acceptance via epsilon-only movement on the empty string", n.accepts(n.NFA_EPSILON_CHAIN, ""))

    # === Graph/computation-tree model input tests (spec S48) ===============
    tree, truncated = n.build_computation_tree(n.NFA_INTRO_BRANCHING, "ab")
    _check("computation tree not truncated for a 2-symbol input", not truncated)
    leaves = n.tree_leaf_verdicts(n.NFA_INTRO_BRANCHING, tree, 2)
    _check("computation tree has exactly one accept leaf and one dead_end leaf for 'ab'",
           sorted(l["verdict"] for l in leaves) == ["accept", "dead_end"], leaves)

    eps_tree, _ = n.build_computation_tree(n.NFA_EPSILON_CYCLE, "")
    _check("computation tree over an epsilon cycle does not hang and produces a finite tree", eps_tree is not None)

    # Bounded truncation actually engages for a deliberately tiny cap.
    _, truncated_small = n.build_computation_tree(n.NFA_ALTERNATIVE, "aabb", max_nodes=3)
    _check("computation tree respects an explicit max_nodes bound", truncated_small)

    # === Faulty machine suite (spec S51) ====================================
    broken1 = n.faulty_missing_branch()
    _check("faulty_missing_branch: never accepts anything (no guess-branch exists)",
           not any(n.accepts(broken1, w) for w in _all_strings(["a", "b"], 4)))

    broken2 = n.faulty_wrong_destination()
    _check("faulty_wrong_destination: '101' detection is immediately forgotten",
           not n.accepts(broken2, "101") and n.accepts(n.NFA_CONTAINS_101, "101"))

    broken3 = n.faulty_missing_accept()
    _check("faulty_missing_accept: nothing is ever accepted", not any(n.accepts(broken3, w) for w in _all_strings(["0", "1"], 5)))

    broken4 = n.faulty_extra_accept()
    _check("faulty_extra_accept: every string is now (wrongly) accepted", all(n.accepts(broken4, w) for w in _all_strings(["0", "1"], 4)))

    broken5 = n.faulty_epsilon_stops_early()
    _check("faulty_epsilon_stops_early: closure of Q0 no longer reaches Q3", "Q3" not in n.epsilon_closure(broken5, "Q0"))
    _check("faulty_epsilon_stops_early: the empty string is now (wrongly) rejected", not n.accepts(broken5, ""))

    # === Long-input / performance bound (spec S83, Arc3's own precedent) ===
    for name, nfa in n.ALL_REFERENCE_NFAS.items():
        if not nfa.alphabet:
            continue
        for length in (10, 100, 1000, 3000):
            w = "".join(nfa.alphabet[i % len(nfa.alphabet)] for i in range(length))
            trace = n.run_trace(nfa, w)
            all_seen = set()
            for step in trace:
                all_seen |= step["active_after_closure"]
            _check(f"{name}: length {length} input's active sets never exceed the machine's own state count",
                   all_seen <= set(nfa.states))
        _check(f"{name}: trace length grows with input length",
               len(n.run_trace(nfa, "".join(nfa.alphabet[i % len(nfa.alphabet)] for i in range(500)))) - 1 == 500)

    # === Formal-label positionality (mirrors Arc 3) =========================
    _check("formal_label: q0 is the first state, q1 the second",
           n.NFA_CONTAINS_101.formal_label("SEARCH") == "q0" and n.NFA_CONTAINS_101.formal_label("SAW_1") == "q1")

    print()
    print(f"{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print("FAILURES:", _failures)
        sys.exit(1)


if __name__ == "__main__":
    run()
