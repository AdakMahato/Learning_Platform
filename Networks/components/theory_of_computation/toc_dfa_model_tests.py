"""Standalone, dependency-free correctness tests for toc_dfa_model.py.

Run: python -m components.theory_of_computation.toc_dfa_model_tests

Every reference DFA's acceptance is checked against an INDEPENDENT plain-
Python predicate below (never the DFA model itself, never toc_model's
own Rule evaluator for the two languages that happen to overlap with
Arc 1/2) - spec S52's explicit "avoid circular testing" requirement.
"""

from __future__ import annotations

import io
import sys
from dataclasses import replace

if sys.stdout.encoding is not None and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_dfa_model as d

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
    for n in range(1, max_len + 1):
        levels.append([s + a for s in levels[-1] for a in alphabet])
    return [w for level in levels for w in level]


# Reuse the same ground-truth predicates the production construction
# workbench validates against (toc_dfa_model.INDEPENDENT_PREDICATES) -
# these are plain closed-form Python, never calling accepts()/run_trace(),
# so reusing them here is still a genuine independent check of the DFA
# model's own execution logic, not circular.
_INDEPENDENT = d.INDEPENDENT_PREDICATES


def run() -> None:
    # --- Structural determinism: a dict key can only ever hold one value,
    # so "two destinations for one (state,symbol)" cannot exist as data -
    # verify this is genuinely true of the representation, not assumed.
    dfa = replace(d.DFA_EVEN_ONES, transitions=dict(d.DFA_EVEN_ONES.transitions))
    dfa.transitions[("EVEN", "1")] = "ODD"
    dfa.transitions[("EVEN", "1")] = "EVEN"  # second write overwrites, not both
    _check("transitions dict structurally forbids >1 destination per (state,symbol)",
           dfa.transitions[("EVEN", "1")] == "EVEN" and len(dfa.transitions) == len(d.DFA_EVEN_ONES.transitions))

    # --- Completeness / determinism validation for every reference DFA --
    for name, machine in d.ALL_REFERENCE_DFAS.items():
        issues = d.validate(machine)
        _check(f"{name}: reference machine is complete and deterministic", d.is_complete_and_deterministic(machine), str(issues))
        _check(f"{name}: every state has a recorded meaning", all(machine.meanings.get(s, "").strip() for s in machine.states))

    # --- Incomplete machine is correctly flagged, not silently accepted -
    broken = d.DFA(
        states=["A", "B"], alphabet=["0", "1"],
        transitions={("A", "0"): "A", ("A", "1"): "B"},  # missing B+0, B+1
        start="A", accept={"B"}, meanings={"A": "seen nothing relevant", "B": "seen something relevant"},
    )
    issues = d.validate(broken)
    kinds = {i.kind for i in issues}
    _check("incomplete machine: missing_transition detected", "missing_transition" in kinds)
    _check("incomplete machine: is_complete_and_deterministic is False", not d.is_complete_and_deterministic(broken))
    missing_cells = {(i.detail["state"], i.detail["symbol"]) for i in issues if i.kind == "missing_transition"}
    _check("incomplete machine: exact missing cells identified", missing_cells == {("B", "0"), ("B", "1")})

    # --- missing_meaning validation ---------------------------------------
    no_meaning = d.DFA(states=["A"], alphabet=["0"], transitions={("A", "0"): "A"}, start="A", accept=set(), meanings={})
    _check("missing_meaning flagged for a state with no recorded meaning",
           any(i.kind == "missing_meaning" for i in d.validate(no_meaning)))

    # --- invalid start / accept references --------------------------------
    bad_start = d.DFA(states=["A"], alphabet=["0"], transitions={("A", "0"): "A"}, start="Z", accept=set(), meanings={"A": "x"})
    _check("invalid start state reference flagged", any(i.kind == "invalid_start" for i in d.validate(bad_start)))
    bad_accept = d.DFA(states=["A"], alphabet=["0"], transitions={("A", "0"): "A"}, start="A", accept={"Z"}, meanings={"A": "x"})
    _check("invalid accept state reference flagged", any(i.kind == "invalid_accept_ref" for i in d.validate(bad_accept)))
    bad_dest = d.DFA(states=["A"], alphabet=["0"], transitions={("A", "0"): "Z"}, start="A", accept=set(), meanings={"A": "x"})
    _check("unknown destination flagged", any(i.kind == "unknown_destination" for i in d.validate(bad_dest)))

    # --- step() on an undefined transition: explicit None, never a crash -
    _check("step() on undefined transition returns None, does not raise", d.step(broken, "B", "0") is None)

    # --- exhaustive independent acceptance cross-check --------------------
    for name, machine in d.ALL_REFERENCE_DFAS.items():
        predicate = _INDEPENDENT[name]
        mismatches = []
        for w in _all_strings(machine.alphabet, 6):
            expected = predicate(w)
            actual = d.accepts(machine, w)
            if actual != expected:
                mismatches.append((w, expected, actual))
        _check(f"{name}: DFA acceptance matches independent predicate for all strings up to length 6",
               not mismatches, str(mismatches[:5]))

    # --- epsilon handling ---------------------------------------------------
    for name, machine in d.ALL_REFERENCE_DFAS.items():
        _check(f"{name}: epsilon leaves the machine at the start state",
               d.run_trace(machine, "")[-1]["next_state"] == machine.start)
        expected_eps = _INDEPENDENT[name]("")
        _check(f"{name}: epsilon acceptance matches independent predicate", d.accepts(machine, "") == expected_eps)

    # --- dead state: MORE_THAN_TWO is a genuine trap ------------------------
    _check("MORE_THAN_TWO is not reachable back to TWO",
           all(d.step(d.DFA_EXACTLY_TWO_A, "MORE_THAN_TWO", a) == "MORE_THAN_TWO" for a in ["a", "b"]))
    _check("LAST_A (ends-in-b) is currently-rejecting but recoverable",
           d.step(d.DFA_ENDS_IN_B, "LAST_A", "b") == "LAST_B" and "LAST_A" not in d.DFA_ENDS_IN_B.accept)

    # --- trace structure -----------------------------------------------------
    trace = d.run_trace(d.DFA_EVEN_ONES, "101")
    _check("run_trace: len(w)+1 entries for a fully-defined run", len(trace) == 4)
    _check("run_trace: step 0 has no symbol", trace[0]["symbol"] is None and trace[0]["defined"])
    _check("run_trace: final state matches accepts()' internal logic",
           trace[-1]["next_state"] in d.DFA_EVEN_ONES.accept if d.accepts(d.DFA_EVEN_ONES, "101") else trace[-1]["next_state"] not in d.DFA_EVEN_ONES.accept)

    # "010" against `broken` (only A+0->A, A+1->B defined): step1 A+0->A,
    # step2 A+1->B, step3 B+0 undefined -> 4 entries total (step 0 + 3).
    trace2 = d.run_trace(broken, "010")
    _check("run_trace stops exactly at the first undefined step", trace2[-1]["defined"] is False and len(trace2) == 4)
    _check("accepts() returns None (not False) when the machine has no defined path", d.accepts(broken, "010") is None)

    # --- state-count invariance on long inputs (spec S93-equivalent) ------
    for name, machine in d.ALL_REFERENCE_DFAS.items():
        alphabet = machine.alphabet
        for n in (10, 100, 1000, 5000):
            w = "".join(alphabet[i % len(alphabet)] for i in range(n))
            trace = d.run_trace(machine, w)
            visited = {s["next_state"] for s in trace if s["defined"]}
            _check(f"{name}: length {n} input visits no more than {len(machine.states)} states", len(visited) <= len(machine.states))
        _check(f"{name}: trace length grows with input length", len(d.run_trace(machine, "".join(alphabet[i % len(alphabet)] for i in range(1000))))  - 1 == 1000)

    # --- coverage matrix shape -----------------------------------------------
    cm = d.DFA_EVEN_ONES.coverage_matrix()
    _check("coverage_matrix: one row per state, one column per symbol, all True for a complete machine",
           all(cm[s][a] for s in d.DFA_EVEN_ONES.states for a in d.DFA_EVEN_ONES.alphabet))
    cm_broken = broken.coverage_matrix()
    _check("coverage_matrix: correctly reports False for missing cells",
           cm_broken["B"]["0"] is False and cm_broken["B"]["1"] is False and cm_broken["A"]["0"] is True)

    # --- formal labels are purely positional, never meaning-bearing --------
    _check("formal_label: q0 is the first state, q1 the second",
           d.DFA_EVEN_ONES.formal_label("EVEN") == "q0" and d.DFA_EVEN_ONES.formal_label("ODD") == "q1")

    print()
    print(f"{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print("FAILURES:", _failures)
        sys.exit(1)


if __name__ == "__main__":
    run()
