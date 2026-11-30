"""Theory of Computation - Arc 15 INDEPENDENT reference models.

Nothing here imports a production Arc 15 engine (`toc_decidability_model`, `toc_dovetailing`, `toc_diagonalization`,
`toc_reduction_model`, `toc_pcp_model`, `toc_rice_model`, `toc_computability_boundary`) or the machine library: machines are
plain tuples and a tiny interpreter is written out again here. The engine tests compare production answers with these.
"""

from __future__ import annotations

import itertools

BLANK = "_"

# a machine is (start, accept, reject, {(state, symbol): (write, move, next)}); move in {-1, 0, +1}
def machine_contains_one():
    return ("q0", "A", "R", {("q0", "0"): ("0", 1, "q0"), ("q0", "1"): ("1", 0, "A"), ("q0", BLANK): (BLANK, 0, "R")})


def machine_find_one_never_no():
    return ("q0", "A", "R", {("q0", "0"): ("0", 1, "q0"), ("q0", "1"): ("1", 0, "A"), ("q0", BLANK): (BLANK, 1, "q0")})


def machine_no_one_never_no():
    return ("q0", "A", "R", {("q0", "0"): ("0", 1, "q0"), ("q0", BLANK): (BLANK, 0, "A"), ("q0", "1"): ("1", 0, "q0")})


def run(machine, w: str, bound: int):
    """('A'|'R'|'?', steps): '?' means the bound ran out (a statement about the bound only)."""
    start, acc, rej, delta = machine
    tape = dict(enumerate(w))
    state, head = start, 0
    for steps in range(bound + 1):
        if state == acc:
            return "A", steps
        if state == rej:
            return "R", steps
        key = (state, tape.get(head, BLANK))
        if key not in delta:
            return "R", steps          # undefined transition = implicit reject
        if steps == bound:
            break
        write, move, state = delta[key]
        tape[head] = write
        head += move
    return "?", bound


def strings(n: int):
    out = [""]
    for k in range(1, n + 1):
        out += ["".join(p) for p in itertools.product("01", repeat=k)]
    return out


# ---- dovetailing: who accepts first, with an alternating schedule, recomputed from scratch
def race_winner(ma, mb, w: str, budget: int):
    """Strictly alternate A, B, A, B ... one step each. Returns ('A'|'B'|None, ticks)."""
    sa = sb = 0
    for tick in range(1, budget + 1):
        who = "A" if tick % 2 == 1 else "B"
        m = ma if who == "A" else mb
        steps = (tick + 1) // 2 if who == "A" else tick // 2
        verdict, _ = run(m, w, steps)
        if verdict == "A":
            return who, tick
    return None, budget


# ---- PCP: shortest solution by plain breadth-first enumeration of ALL index sequences (no pruning)
def pcp_shortest(dominoes, max_len: int):
    for length in range(1, max_len + 1):
        for seq in itertools.product(range(len(dominoes)), repeat=length):
            top = "".join(dominoes[i][0] for i in seq)
            bottom = "".join(dominoes[i][1] for i in seq)
            if top == bottom:
                return seq
    return None


# ---- the diagonal rule
def reverse(prediction: str) -> str:
    return "DOES NOT HALT" if prediction == "HALTS" else "HALTS"


# ---- the hand-derived containment matrix of the boundary map:  rows = tightest level, columns = REGULAR, CONTEXT_FREE, DECIDABLE, RECOGNIZABLE
HAND_MATRIX = {
    "REGULAR": (True, True, True, True),
    "CONTEXT_FREE": (False, True, True, True),
    "DECIDABLE": (False, False, True, True),
    "RECOGNIZABLE": (False, False, False, True),
    "NOT_RECOGNIZABLE": (False, False, False, False),
}


# ---- Chomsky hierarchy: an independent classifier of grammar FORMS and independent language predicates (no production module imported)
def chomsky_form(prods, start="S"):
    """3, 2, 1 or 0: the most restricted type whose rule shape every production satisfies."""
    if all(len(l) == 1 and "A" <= l <= "Z" for l, r in prods):
        def right_linear(r):
            body = r[:-1] if r and "A" <= r[-1] <= "Z" else r
            return not any("A" <= c <= "Z" for c in body)
        return 3 if all(right_linear(r) for l, r in prods) else 2
    start_used_on_right = any(start in r for l, r in prods)
    for l, r in prods:
        if len(r) < len(l) and not (l == start and r == "" and not start_used_on_right):
            return 0
    return 1


LANG = {
    "even_ones": lambda w: w.count("1") % 2 == 0,
    "palindromes": lambda w: w == w[::-1],
    "anbncn": lambda w: len(w) > 0 and len(w) % 3 == 0 and w == "0" * (len(w) // 3) + "1" * (len(w) // 3) + "2" * (len(w) // 3),
    "a_star_shrinking": lambda w: all(c == "a" for c in w),
}
ALPHABET = {"even_ones": "01", "palindromes": "01", "anbncn": "012", "a_star_shrinking": "a"}
FORM_HAND = {"even_ones": 3, "palindromes": 2, "anbncn": 1, "a_star_shrinking": 0}                  # derived by reading the rules
CLASS_HAND = {"even_ones": 3, "palindromes": 2, "anbncn": 1, "a_star": 3, "halt": 0}              # the language's own smallest class
