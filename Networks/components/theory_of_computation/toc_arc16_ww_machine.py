"""Theory of Computation - Arc 16 model layer, part 1: a real decider for
L = { w#w : w in {0,1}* } (Mission 16.4/16.5's non-CFL-but-decidable case).

This is the classic "copy language" construction: CFL pumping (Mission
16.4) proves no PDA can recognize it (arbitrary information on the left
half must reappear, in the SAME order, on the right half - a single LIFO
stack reverses whatever it stored), while a Turing machine's freely
revisitable tape (Mission 16.5) can mark-and-compare corresponding
positions across the `#` an unbounded number of times.

ALGORITHM (mark-and-compare, real LEFT/RIGHT/STAY moves):
  0. Validate exactly one '#' exists (reject otherwise - implicit, via
     undefined transitions, this course's own halting convention).
  1. Find the LEFTMOST unmarked symbol before '#'; mark it (0->X, 1->Y).
  2. Scan right, past '#', to the LEFTMOST unmarked symbol after '#'.
     If it doesn't match the remembered symbol (or the right side is
     already exhausted), reject.
  3. Mark that corresponding symbol too, then return the head to
     position 0 and repeat from step 1.
  4. Once every left-side symbol is marked, confirm no unmarked symbol
     remains on the right side either, then accept.

Because both halves are always marked strictly left-to-right in lockstep,
the k-th marking pass on the left always corresponds to the k-th marking
pass on the right - so this never needs to actually count positions.
"""

from __future__ import annotations

from components.theory_of_computation import toc_tm_model as tm

L, R, S = tm.LEFT, tm.RIGHT, tm.STAY
BLANK = tm.DEFAULT_BLANK


def build_ww_decider() -> tm.TM:
    q_check1, q_check2 = "q_check1", "q_check2"
    q_return0 = "q_return0"
    q_find = "q_find"
    q_seek0a, q_seek0b = "q_seek0a", "q_seek0b"
    q_seek1a, q_seek1b = "q_seek1a", "q_seek1b"
    q_return = "q_return"
    q_verify = "q_verify"
    qa, qr = "qa", "qr"

    T = []

    # Phase 0: validate exactly one '#'.
    T += [
        tm.TMTransition(q_check1, "0", "0", R, q_check1),
        tm.TMTransition(q_check1, "1", "1", R, q_check1),
        tm.TMTransition(q_check1, "#", "#", R, q_check2),
        tm.TMTransition(q_check2, "0", "0", R, q_check2),
        tm.TMTransition(q_check2, "1", "1", R, q_check2),
        tm.TMTransition(q_check2, BLANK, BLANK, L, q_return0),
    ]
    # Return to position 0.
    for sym in ["0", "1", "#", "X", "Y"]:
        T.append(tm.TMTransition(q_return0, sym, sym, L, q_return0))
    T.append(tm.TMTransition(q_return0, BLANK, BLANK, R, q_find))

    # Phase 1: find leftmost unmarked symbol before '#'.
    T += [
        tm.TMTransition(q_find, "X", "X", R, q_find),
        tm.TMTransition(q_find, "Y", "Y", R, q_find),
        tm.TMTransition(q_find, "0", "X", R, q_seek0a),
        tm.TMTransition(q_find, "1", "Y", R, q_seek1a),
        tm.TMTransition(q_find, "#", "#", R, q_verify),
    ]

    # Phase 2 (symbol was '0'): scan through rest of left half, cross '#',
    # then find the leftmost unmarked symbol on the right.
    T += [
        tm.TMTransition(q_seek0a, "0", "0", R, q_seek0a),
        tm.TMTransition(q_seek0a, "1", "1", R, q_seek0a),
        tm.TMTransition(q_seek0a, "X", "X", R, q_seek0a),
        tm.TMTransition(q_seek0a, "Y", "Y", R, q_seek0a),
        tm.TMTransition(q_seek0a, "#", "#", R, q_seek0b),
        tm.TMTransition(q_seek0b, "X", "X", R, q_seek0b),
        tm.TMTransition(q_seek0b, "Y", "Y", R, q_seek0b),
        tm.TMTransition(q_seek0b, "0", "X", L, q_return),  # match - mark and return
        # (no rule for '1' or blank here - mismatch/exhausted -> implicit reject)
    ]
    # Phase 2 (symbol was '1'): mirror.
    T += [
        tm.TMTransition(q_seek1a, "0", "0", R, q_seek1a),
        tm.TMTransition(q_seek1a, "1", "1", R, q_seek1a),
        tm.TMTransition(q_seek1a, "X", "X", R, q_seek1a),
        tm.TMTransition(q_seek1a, "Y", "Y", R, q_seek1a),
        tm.TMTransition(q_seek1a, "#", "#", R, q_seek1b),
        tm.TMTransition(q_seek1b, "X", "X", R, q_seek1b),
        tm.TMTransition(q_seek1b, "Y", "Y", R, q_seek1b),
        tm.TMTransition(q_seek1b, "1", "Y", L, q_return),
    ]

    # Phase 3: return to position 0, resume the main loop.
    for sym in ["0", "1", "#", "X", "Y"]:
        T.append(tm.TMTransition(q_return, sym, sym, L, q_return))
    T.append(tm.TMTransition(q_return, BLANK, BLANK, R, q_find))

    # Phase 4: every left symbol marked - confirm no unmarked symbol
    # remains on the right side either.
    T += [
        tm.TMTransition(q_verify, "X", "X", R, q_verify),
        tm.TMTransition(q_verify, "Y", "Y", R, q_verify),
        tm.TMTransition(q_verify, BLANK, BLANK, S, qa),
        # (no rule for '0'/'1' here - a genuine leftover on the right -> implicit reject)
    ]

    states = [q_check1, q_check2, q_return0, q_find, q_seek0a, q_seek0b,
              q_seek1a, q_seek1b, q_return, q_verify, qa, qr]
    return tm.TM(
        states=states, input_alphabet=["0", "1", "#"], tape_alphabet=["0", "1", "#", "X", "Y", BLANK],
        blank=BLANK, start=q_check1, accept_state=qa, reject_state=qr, transitions=T,
        meanings={
            q_check1: "validating: scanning for the single '#' separator",
            q_check2: "validating: confirming no second '#' follows",
            q_find: "seeking the leftmost unmarked symbol on the left half",
            q_seek0a: "carrying a remembered '0', scanning past the rest of the left half",
            q_seek0b: "carrying a remembered '0', seeking its match on the right half",
            q_seek1a: "carrying a remembered '1', scanning past the rest of the left half",
            q_seek1b: "carrying a remembered '1', seeking its match on the right half",
            q_return: "returning to position 0 to resume the main loop",
            q_verify: "every left symbol matched - confirming no leftover on the right",
        },
    )


def is_ww(s: str) -> bool:
    """Independent reference predicate - never used by the TM construction
    itself, only to check it."""
    if s.count("#") != 1:
        return False
    left, right = s.split("#")
    return left == right


ALL_ARC16_REFERENCE_MACHINES = {"ww_decider": build_ww_decider()}
