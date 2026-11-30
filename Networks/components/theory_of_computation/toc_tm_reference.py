"""Theory of Computation - Arc 14 model layer, part 2 (reference machines).

Every machine here is REAL: built from `toc_tm_model.TM`/`TMTransition`,
executed by the real `toc_tm_model` engine, and independently cross-checked
in `toc_arc14_tm_reference_tests.py` against a plain-Python predicate that
never calls this module's own machines - the same "never validate an
algorithm against itself" discipline every earlier arc's model layer uses.

THE FLAGSHIP MACHINE (`build_zero_n_one_n_two_n`) recognizes
L = {0^n 1^n 2^n : n >= 0} - the SAME language Arc 8 first raised, Arc 9's
strongest PDA attempts could not solve, and Arc 13 formally proved
non-context-free. It reuses `toc_pumping_model.zero_n_one_n_two_n` as its
independent oracle, continuing that one multi-arc investigation rather
than inventing a fresh predicate.

MARK-SWEEP-RETURN ALGORITHM (the flagship's actual invariant, spec S10):
each full left-to-right-and-back cycle marks exactly one unmarked '0' as
'X', the next unmarked '1' as 'Y', and the next unmarked '2' as 'Z', then
returns the head to position 0 and repeats. The invariant maintained at
the start of every cycle is: the number of X's, Y's, and Z's already
written are all equal. The computation halts ACCEPT exactly when a cycle
begins and finds nothing left to mark (a scan from position 0 encounters
only X/Y/Z before either a blank - success - or a genuine leftover
unmarked 1 or 2 - a real excess, rejected).
"""

from __future__ import annotations

from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_decidability_model as dm

# ============================================================================
# Reference 1: simple acceptor - a TM behaving exactly like a DFA, no
# writing beyond passthrough (the deliberate baseline before Mission 14.1
# ever asks the learner to write anything).
# ============================================================================


def build_odd_number_of_ones() -> tm.TM:
    """L = { w in {0,1}* : w has an odd number of 1s }."""
    q_even, q_odd, qa, qr = "q_even", "q_odd", "qa", "qr"
    transitions = [
        tm.TMTransition(q_even, "0", "0", tm.RIGHT, q_even),
        tm.TMTransition(q_even, "1", "1", tm.RIGHT, q_odd),
        tm.TMTransition(q_odd, "0", "0", tm.RIGHT, q_odd),
        tm.TMTransition(q_odd, "1", "1", tm.RIGHT, q_even),
        tm.TMTransition(q_even, "_", "_", tm.STAY, qr),
        tm.TMTransition(q_odd, "_", "_", tm.STAY, qa),
    ]
    return tm.TM(
        states=[q_even, q_odd, qa, qr], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_",
        start=q_even, accept_state=qa, reject_state=qr, transitions=transitions,
        meanings={q_even: "seen an even number of 1s so far", q_odd: "seen an odd number of 1s so far"},
    )


def is_odd_number_of_ones(w: str) -> bool:
    return w.count("1") % 2 == 1


# ============================================================================
# Reference 2: unary increment - a TRANSFORMER, not a recognizer (spec
# S11's core recognition-vs-transformation distinction).
# ============================================================================


def build_unary_increment() -> tm.TM:
    """1^n -> 1^(n+1): scan right past every 1, then write one more 1 onto
    the first blank cell reached. Halts in the accept state - a transformer
    is judged by its FINAL TAPE, not by accept/reject alone. `qr` is a real,
    distinct, structurally-required halting state that a well-formed input
    (over the declared input alphabet {"1"}) can never actually reach."""
    q_scan, qa, qr = "q_scan", "qa", "qr"
    transitions = [
        tm.TMTransition(q_scan, "1", "1", tm.RIGHT, q_scan),
        tm.TMTransition(q_scan, "_", "1", tm.STAY, qa),
    ]
    return tm.TM(
        states=[q_scan, qa, qr], input_alphabet=["1"], tape_alphabet=["1", "_"], blank="_",
        start=q_scan, accept_state=qa, reject_state=qr,
        transitions=transitions, meanings={q_scan: "scanning right past existing 1s"},
    )


def expected_unary_increment(w: str) -> str:
    return w + "1"


# ============================================================================
# Reference 3: marker/scanner machine - the two-block 0^n1^n matcher,
# the simplest real instance of the mark/search/return pattern Mission 14.3
# teaches before the three-block flagship.
# ============================================================================


def build_zero_n_one_n() -> tm.TM:
    """Two phases: (1) `q_check0`/`q_check1` verify the raw input actually
    matches the ORDERED pattern 0*1* - without this, a pure count-matching
    mark/sweep/return pass would wrongly accept interleaved strings like
    "0101" (equal counts, wrong order) - a real bug this course's own
    test-first discipline caught (see toc_arc14_tm_reference_tests.py's
    exhaustive sweep). (2) `q_find0`/`q_find1`/`q_return` then run the
    actual mark-sweep-return count check on order-verified input."""
    q_check0, q_check1, q_checkreturn = "q_check0", "q_check1", "q_checkreturn"
    q_find0, q_find1, q_return, qa, qr = "q_find0", "q_find1", "q_return", "qa", "qr"
    transitions = [
        # Phase 1: order check 0*1*
        tm.TMTransition(q_check0, "0", "0", tm.RIGHT, q_check0),
        tm.TMTransition(q_check0, "1", "1", tm.RIGHT, q_check1),
        tm.TMTransition(q_check0, "_", "_", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_check1, "1", "1", tm.RIGHT, q_check1),
        tm.TMTransition(q_check1, "0", "0", tm.STAY, qr),
        tm.TMTransition(q_check1, "_", "_", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_checkreturn, "0", "0", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_checkreturn, "1", "1", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_checkreturn, "_", "_", tm.RIGHT, q_find0),

        # Phase 2: mark-sweep-return count check (order already verified)
        tm.TMTransition(q_find0, "0", "X", tm.RIGHT, q_find1),
        tm.TMTransition(q_find0, "X", "X", tm.RIGHT, q_find0),
        tm.TMTransition(q_find0, "Y", "Y", tm.RIGHT, q_find0),
        tm.TMTransition(q_find0, "1", "1", tm.STAY, qr),
        tm.TMTransition(q_find0, "_", "_", tm.STAY, qa),

        tm.TMTransition(q_find1, "0", "0", tm.RIGHT, q_find1),
        tm.TMTransition(q_find1, "X", "X", tm.RIGHT, q_find1),
        tm.TMTransition(q_find1, "1", "Y", tm.STAY, q_return),
        tm.TMTransition(q_find1, "Y", "Y", tm.RIGHT, q_find1),
        tm.TMTransition(q_find1, "_", "_", tm.STAY, qr),

        tm.TMTransition(q_return, "0", "0", tm.LEFT, q_return),
        tm.TMTransition(q_return, "1", "1", tm.LEFT, q_return),
        tm.TMTransition(q_return, "X", "X", tm.LEFT, q_return),
        tm.TMTransition(q_return, "Y", "Y", tm.LEFT, q_return),
        tm.TMTransition(q_return, "_", "_", tm.RIGHT, q_find0),
    ]
    return tm.TM(
        states=[q_check0, q_check1, q_checkreturn, q_find0, q_find1, q_return, qa, qr], input_alphabet=["0", "1"],
        tape_alphabet=["0", "1", "X", "Y", "_"], blank="_", start=q_check0, accept_state=qa, reject_state=qr,
        transitions=transitions,
        meanings={
            q_check0: "verifying order: still in the 0-region",
            q_check1: "verifying order: now in the 1-region, no more 0s allowed",
            q_checkreturn: "order verified, returning to the left end",
            q_find0: "find the next unmarked 0", q_find1: "find the matching unmarked 1", q_return: "return to the left end",
        },
    )


def is_zero_n_one_n(w: str) -> bool:
    n = len(w)
    if n % 2 != 0:
        return False
    half = n // 2
    return w == "0" * half + "1" * half


def build_leaky_recognizer_zero_n_one_n() -> tm.TM:
    """Arc 15's genuine (recognizer, not decider) example (spec S12,
    Mission 15.2's "complement trap"): identical to `build_zero_n_one_n`
    except every transition that used to move into `qr` (explicit reject)
    instead moves into `q_loop`, a real state with a self-transition on
    every tape-alphabet symbol - so on a non-member this machine does not
    reject, it genuinely runs forever. Members are still accepted exactly
    as before. This is a real recognizer that is provably NOT a decider by
    construction, not by assertion."""
    base = build_zero_n_one_n()
    q_loop = "q_loop"
    new_transitions = []
    for t in base.transitions:
        if t.to_state == base.reject_state:
            new_transitions.append(tm.TMTransition(t.from_state, t.read_symbol, t.write_symbol, t.direction, q_loop))
        else:
            new_transitions.append(t)
    for sym in base.tape_alphabet:
        new_transitions.append(tm.TMTransition(q_loop, sym, sym, tm.RIGHT, q_loop))
    return tm.TM(
        states=list(base.states) + [q_loop], input_alphabet=list(base.input_alphabet),
        tape_alphabet=list(base.tape_alphabet), blank=base.blank, start=base.start,
        accept_state=base.accept_state, reject_state=base.reject_state, transitions=new_transitions,
        meanings={**base.meanings, q_loop: "a non-member was detected, but this recognizer loops forever instead of rejecting"},
    )


def build_complement_zero_n_one_n() -> tm.TM:
    """A genuine DECIDER for the complement of {0^n1^n} (spec S15.3's
    dovetailing demonstration needs a real second machine, not merely the
    idea of one): accepts exactly the strings that do NOT match 0^n1^n,
    by running the same order+count check as `build_zero_n_one_n` and
    swapping its own final accept/reject - this machine always halts
    (every branch of the order/count check already halts in the original),
    so it is a real, independently-constructed decider for the complement,
    not a naive relabeling of a recognizer that can loop."""
    base = build_zero_n_one_n()
    return dm.naive_complement_swap(base)


# ============================================================================
# Reference 4: the flagship three-block matcher, L = {0^n1^n2^n}.
# ============================================================================


def build_zero_n_one_n_two_n() -> tm.TM:
    """As with `build_zero_n_one_n`, an order-check pre-pass (0*1*2*) runs
    BEFORE the mark-sweep-return count check - a pure count-matching pass
    alone would wrongly accept interleaved strings like "012012" (equal
    counts, wrong order), a real bug caught by this arc's own exhaustive
    test sweep before this machine was ever used in a mission."""
    q_check0, q_check1, q_check2, q_checkreturn = "q_check0", "q_check1", "q_check2", "q_checkreturn"
    q_find0, q_find1, q_find2, q_return, qa, qr = "q_find0", "q_find1", "q_find2", "q_return", "qa", "qr"
    transitions = [
        # Phase 1: order check 0*1*2*
        tm.TMTransition(q_check0, "0", "0", tm.RIGHT, q_check0),
        tm.TMTransition(q_check0, "1", "1", tm.RIGHT, q_check1),
        tm.TMTransition(q_check0, "2", "2", tm.RIGHT, q_check2),
        tm.TMTransition(q_check0, "_", "_", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_check1, "1", "1", tm.RIGHT, q_check1),
        tm.TMTransition(q_check1, "2", "2", tm.RIGHT, q_check2),
        tm.TMTransition(q_check1, "0", "0", tm.STAY, qr),
        tm.TMTransition(q_check1, "_", "_", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_check2, "2", "2", tm.RIGHT, q_check2),
        tm.TMTransition(q_check2, "0", "0", tm.STAY, qr),
        tm.TMTransition(q_check2, "1", "1", tm.STAY, qr),
        tm.TMTransition(q_check2, "_", "_", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_checkreturn, "0", "0", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_checkreturn, "1", "1", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_checkreturn, "2", "2", tm.LEFT, q_checkreturn),
        tm.TMTransition(q_checkreturn, "_", "_", tm.RIGHT, q_find0),

        # Phase 2: mark-sweep-return count check (order already verified)
        # q_find0: skip already-marked symbols; mark the next unmarked 0;
        # a leftover unmarked 1 or 2 here means a genuine excess -> reject;
        # a blank here (nothing left unmarked at all) -> accept.
        tm.TMTransition(q_find0, "0", "X", tm.RIGHT, q_find1),
        tm.TMTransition(q_find0, "X", "X", tm.RIGHT, q_find0),
        tm.TMTransition(q_find0, "Y", "Y", tm.RIGHT, q_find0),
        tm.TMTransition(q_find0, "Z", "Z", tm.RIGHT, q_find0),
        tm.TMTransition(q_find0, "1", "1", tm.STAY, qr),
        tm.TMTransition(q_find0, "2", "2", tm.STAY, qr),
        tm.TMTransition(q_find0, "_", "_", tm.STAY, qa),

        # q_find1: skip remaining unmarked 0s, already-marked X's, and
        # already-marked Y's from earlier cycles; mark the next unmarked 1;
        # reaching a 2, Z, or blank first means the matching 1 is missing.
        tm.TMTransition(q_find1, "0", "0", tm.RIGHT, q_find1),
        tm.TMTransition(q_find1, "X", "X", tm.RIGHT, q_find1),
        tm.TMTransition(q_find1, "Y", "Y", tm.RIGHT, q_find1),
        tm.TMTransition(q_find1, "1", "Y", tm.RIGHT, q_find2),
        tm.TMTransition(q_find1, "2", "2", tm.STAY, qr),
        tm.TMTransition(q_find1, "Z", "Z", tm.STAY, qr),
        tm.TMTransition(q_find1, "_", "_", tm.STAY, qr),

        # q_find2: skip remaining unmarked 1s and already-marked Y's/Z's;
        # mark the next unmarked 2; reaching a 0, X, or blank means the
        # matching 2 is missing (order violated or excess elsewhere).
        tm.TMTransition(q_find2, "1", "1", tm.RIGHT, q_find2),
        tm.TMTransition(q_find2, "Y", "Y", tm.RIGHT, q_find2),
        tm.TMTransition(q_find2, "Z", "Z", tm.RIGHT, q_find2),
        tm.TMTransition(q_find2, "2", "Z", tm.STAY, q_return),
        tm.TMTransition(q_find2, "0", "0", tm.STAY, qr),
        tm.TMTransition(q_find2, "X", "X", tm.STAY, qr),
        tm.TMTransition(q_find2, "_", "_", tm.STAY, qr),

        # q_return: walk left off the edge, then step back onto position 0.
        tm.TMTransition(q_return, "0", "0", tm.LEFT, q_return),
        tm.TMTransition(q_return, "1", "1", tm.LEFT, q_return),
        tm.TMTransition(q_return, "2", "2", tm.LEFT, q_return),
        tm.TMTransition(q_return, "X", "X", tm.LEFT, q_return),
        tm.TMTransition(q_return, "Y", "Y", tm.LEFT, q_return),
        tm.TMTransition(q_return, "Z", "Z", tm.LEFT, q_return),
        tm.TMTransition(q_return, "_", "_", tm.RIGHT, q_find0),
    ]
    return tm.TM(
        states=[q_check0, q_check1, q_check2, q_checkreturn, q_find0, q_find1, q_find2, q_return, qa, qr],
        input_alphabet=["0", "1", "2"], tape_alphabet=["0", "1", "2", "X", "Y", "Z", "_"], blank="_",
        start=q_check0, accept_state=qa, reject_state=qr, transitions=transitions,
        meanings={
            q_check0: "verifying order: still in the 0-region",
            q_check1: "verifying order: now in the 1-region, no more 0s allowed",
            q_check2: "verifying order: now in the 2-region, no more 0s or 1s allowed",
            q_checkreturn: "order verified, returning to the left end",
            q_find0: "find the next unmarked 0 (or confirm nothing unmarked remains)",
            q_find1: "find the matching unmarked 1",
            q_find2: "find the matching unmarked 2",
            q_return: "return to the left end to start the next cycle",
        },
    )


def is_zero_n_one_n_two_n(w: str) -> bool:
    return tpm.zero_n_one_n_two_n(w)


# ============================================================================
# Reference 5: deliberately non-halting - moves right forever regardless
# of input (spec S33/S75's required looping machine).
# ============================================================================


def build_looping_machine() -> tm.TM:
    q_loop, qa, qr = "q_loop", "qa", "qr"
    transitions = [
        tm.TMTransition(q_loop, "0", "0", tm.RIGHT, q_loop),
        tm.TMTransition(q_loop, "1", "1", tm.RIGHT, q_loop),
        tm.TMTransition(q_loop, "_", "_", tm.RIGHT, q_loop),
    ]
    return tm.TM(
        states=[q_loop, qa, qr], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_",
        start=q_loop, accept_state=qa, reject_state=qr, transitions=transitions,
        meanings={q_loop: "moves right forever - never reaches accept or reject"},
    )


# ============================================================================
# Reference 6: a small machine for the Universal Machine demo (Mission
# 14.7/14.8) - deliberately tiny so its encoding, decoding, and simulated
# trace all fit on screen together.
# ============================================================================


def build_flip_first_bit() -> tm.TM:
    """Reads the single symbol at the starting position and writes its
    opposite, then accepts. Two states plus halting states - small enough
    to encode, decode, and simulate step-by-step in one view."""
    q0, qa, qr = "q0", "qa", "qr"
    transitions = [
        tm.TMTransition(q0, "0", "1", tm.RIGHT, qa),
        tm.TMTransition(q0, "1", "0", tm.RIGHT, qa),
        tm.TMTransition(q0, "_", "_", tm.STAY, qr),
    ]
    return tm.TM(
        states=[q0, qa, qr], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_",
        start=q0, accept_state=qa, reject_state=qr, transitions=transitions,
        meanings={q0: "about to flip the symbol under the head"},
    )


def build_reject_everything() -> tm.TM:
    """L(M) = empty set - a genuine one-state machine that rejects on its
    very first step regardless of input (Arc 15's canonical example of a
    semantic property's negative/positive pole for Rice's Theorem)."""
    q0, qa, qr = "q0", "qa", "qr"
    transitions = [tm.TMTransition(q0, s, s, tm.STAY, qr) for s in ["0", "1", "_"]]
    return tm.TM(
        states=[q0, qa, qr], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_",
        start=q0, accept_state=qa, reject_state=qr, transitions=transitions,
        meanings={q0: "rejects immediately, regardless of input - L(M) = empty set"},
    )


def build_accept_everything() -> tm.TM:
    """L(M) = Sigma* - accepts on its very first step regardless of input."""
    q0, qa, qr = "q0", "qa", "qr"
    transitions = [tm.TMTransition(q0, s, s, tm.STAY, qa) for s in ["0", "1", "_"]]
    return tm.TM(
        states=[q0, qa, qr], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_",
        start=q0, accept_state=qa, reject_state=qr, transitions=transitions,
        meanings={q0: "accepts immediately, regardless of input - L(M) = Sigma*"},
    )


ALL_REFERENCE_MACHINES: dict[str, tm.TM] = {
    "odd_number_of_ones": build_odd_number_of_ones(),
    "unary_increment": build_unary_increment(),
    "zero_n_one_n": build_zero_n_one_n(),
    "zero_n_one_n_two_n": build_zero_n_one_n_two_n(),
    "looping_machine": build_looping_machine(),
    "flip_first_bit": build_flip_first_bit(),
    "leaky_recognizer_zero_n_one_n": build_leaky_recognizer_zero_n_one_n(),
    "complement_zero_n_one_n": build_complement_zero_n_one_n(),
    "reject_everything": build_reject_everything(),
    "accept_everything": build_accept_everything(),
}


# ============================================================================
# Deliberately broken variants of the flagship machine, for the Debugger
# (spec S41) - each documents its injected defect, mirroring
# toc_pda_model.py's own faulty_* precedent. The learner must diagnose
# these from the configuration trace, never from a revealed answer.
# ============================================================================


def _replace_transition(base: tm.TM, old: tm.TMTransition, new: tm.TMTransition) -> tm.TM:
    new_transitions = [new if t == old else t for t in base.transitions]
    return tm.TM(base.states, base.input_alphabet, base.tape_alphabet, base.blank, base.start,
                 base.accept_state, base.reject_state, new_transitions, base.meanings)


def _find(base: tm.TM, from_state: str, read_symbol: str) -> tm.TMTransition:
    return next(t for t in base.transitions if t.from_state == from_state and t.read_symbol == read_symbol)


def faulty_never_returns() -> tm.TM:
    """BUG 1: q_return moves RIGHT instead of LEFT, so the head never
    makes it back to the left end to start the next cycle."""
    base = build_zero_n_one_n_two_n()
    fixed = base
    for sym in ("0", "1", "2", "X", "Y", "Z"):
        old_t = _find(fixed, "q_return", sym)
        fixed = _replace_transition(fixed, old_t, tm.TMTransition("q_return", sym, sym, tm.RIGHT, "q_return"))
    return fixed


def faulty_reprocesses_marked_symbol() -> tm.TM:
    """BUG 2: q_find0 no longer recognizes 'X' as already-marked, so it
    tries to treat a marked 0 as if it were still unmarked - since 'X' is
    not a valid read_symbol for the mark transition, this leaves the
    machine stuck (implicit reject) as soon as a second cycle begins."""
    base = build_zero_n_one_n_two_n()
    old = _find(base, "q_find0", "X")
    kept = [t for t in base.transitions if t is not old]
    return tm.TM(base.states, base.input_alphabet, base.tape_alphabet, base.blank, base.start,
                 base.accept_state, base.reject_state, kept, base.meanings)


def faulty_wrong_region_after_match() -> tm.TM:
    """BUG 3: after marking a 1, the machine stays in q_find1 instead of
    advancing to q_find2 - it keeps marking 1s as Y forever and never
    looks for a 2 at all."""
    base = build_zero_n_one_n_two_n()
    old = _find(base, "q_find1", "1")
    new = tm.TMTransition("q_find1", "1", "Y", tm.RIGHT, "q_find1")
    return _replace_transition(base, old, new)


def faulty_accepts_with_leftovers() -> tm.TM:
    """BUG 4: q_find0 accepts on a leftover unmarked '1' instead of
    rejecting - the machine declares victory without checking that every
    symbol was actually matched."""
    base = build_zero_n_one_n_two_n()
    old = _find(base, "q_find0", "1")
    new = tm.TMTransition("q_find0", "1", "1", tm.STAY, "qa")
    return _replace_transition(base, old, new)


def faulty_loses_place_after_marking() -> tm.TM:
    """BUG 5: after marking a 0 as X, the machine moves LEFT instead of
    RIGHT, immediately walking back over ground it just covered instead of
    advancing to look for the matching 1."""
    base = build_zero_n_one_n_two_n()
    old = _find(base, "q_find0", "0")
    new = tm.TMTransition("q_find0", "0", "X", tm.LEFT, "q_find1")
    return _replace_transition(base, old, new)


ALL_FAULTY_VARIANTS: dict[str, tm.TM] = {
    "never_returns": faulty_never_returns(),
    "reprocesses_marked_symbol": faulty_reprocesses_marked_symbol(),
    "wrong_region_after_match": faulty_wrong_region_after_match(),
    "accepts_with_leftovers": faulty_accepts_with_leftovers(),
    "loses_place_after_marking": faulty_loses_place_after_marking(),
}
