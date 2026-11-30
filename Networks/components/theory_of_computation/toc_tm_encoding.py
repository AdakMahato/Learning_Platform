"""Theory of Computation - Arc 14 model layer, part 4 (machine encoding).

The conceptual bridge to universal computation (spec S16-S18/S48): a
machine description is JUST ANOTHER STRING once a canonical encoding is
agreed on. `encode`/`decode` are deterministic, parseable, round-trippable
inverses of each other - the exact requirement for a machine to become
"data" that a general interpreter (`toc_tm_universal.py`) can read.

FORMAT (deliberately simple - spec S17's own instruction: "the learner
needs to understand the concept of encoding, not memorize an arbitrary
Godel numbering scheme"):

    states#input_alphabet#tape_alphabet#blank#start#accept#reject#transitions

Each of `states`/`input_alphabet`/`tape_alphabet` is a comma-joined list;
`transitions` is a semicolon-joined list of `from:read:write:dir:to`
5-tuples. Four characters are therefore RESERVED and may never appear
inside a state name or symbol: '#' (section separator), ',' (list-item
separator), ';' (transition separator), ':' (transition-field separator).
`encode` REFUSES (raises `TMEncodingError`, never silently truncates or
corrupts) any machine whose states/alphabet contain a reserved character -
the same "refuse rather than silently mis-translate" discipline
`toc_cfg_to_pda.check_scope` already established for Arc 12's construction.
`decode` REFUSES any malformed encoding for the equivalent reason, never
guessing at a best-effort repair.
"""

from __future__ import annotations

from components.theory_of_computation import toc_tm_model as tm

SECTION_SEP = "#"
ITEM_SEP = ","
TRANSITION_SEP = ";"
FIELD_SEP = ":"
_RESERVED = (SECTION_SEP, ITEM_SEP, TRANSITION_SEP, FIELD_SEP)


class TMEncodingError(Exception):
    """Raised by `encode` when the machine contains a token that cannot be
    safely represented in this encoding - never silently mis-encoded."""


class TMDecodingError(Exception):
    """Raised by `decode` when the string is not a well-formed encoding -
    never silently repaired or partially accepted."""


def _check_reserved(token: str, what: str) -> None:
    for ch in _RESERVED:
        if ch in token:
            raise TMEncodingError(f"{what} {token!r} contains the reserved encoding character {ch!r}")


def encode(machine: tm.TM) -> str:
    """A deterministic, canonical string encoding of `machine`. Raises
    `TMEncodingError` rather than producing an ambiguous encoding if any
    state or symbol contains a reserved character."""
    for s in machine.states:
        _check_reserved(s, "state")
    for s in machine.input_alphabet:
        _check_reserved(s, "input symbol")
    for s in machine.tape_alphabet:
        _check_reserved(s, "tape symbol")
    _check_reserved(machine.blank, "blank symbol")
    if machine.start is None or machine.accept_state is None or machine.reject_state is None:
        raise TMEncodingError("cannot encode a machine with an unset start/accept/reject state")

    transitions_str = TRANSITION_SEP.join(
        FIELD_SEP.join([t.from_state, t.read_symbol, t.write_symbol, t.direction, t.to_state])
        for t in machine.transitions
    )
    return SECTION_SEP.join([
        ITEM_SEP.join(machine.states),
        ITEM_SEP.join(machine.input_alphabet),
        ITEM_SEP.join(machine.tape_alphabet),
        machine.blank,
        machine.start,
        machine.accept_state,
        machine.reject_state,
        transitions_str,
    ])


def decode(encoded: str) -> tm.TM:
    """The inverse of `encode`. Raises `TMDecodingError` with a specific,
    descriptive reason for any structurally malformed input - a malformed
    encoding must never silently become a partially-wrong machine."""
    sections = encoded.split(SECTION_SEP)
    if len(sections) != 8:
        raise TMDecodingError(f"expected 8 '#'-separated sections, found {len(sections)}")
    states_s, input_s, tape_s, blank, start, accept_state, reject_state, transitions_s = sections

    states = states_s.split(ITEM_SEP) if states_s else []
    input_alphabet = input_s.split(ITEM_SEP) if input_s else []
    tape_alphabet = tape_s.split(ITEM_SEP) if tape_s else []

    if not blank:
        raise TMDecodingError("blank symbol section is empty")
    if not start or not accept_state or not reject_state:
        raise TMDecodingError("start/accept/reject section is empty")

    transitions: list[tm.TMTransition] = []
    if transitions_s:
        for i, chunk in enumerate(transitions_s.split(TRANSITION_SEP)):
            fields = chunk.split(FIELD_SEP)
            if len(fields) != 5:
                raise TMDecodingError(f"transition #{i} has {len(fields)} fields, expected 5 (got {chunk!r})")
            from_state, read_symbol, write_symbol, direction, to_state = fields
            if direction not in tm.DIRECTIONS:
                raise TMDecodingError(f"transition #{i} has invalid direction {direction!r}")
            transitions.append(tm.TMTransition(from_state, read_symbol, write_symbol, direction, to_state))

    machine = tm.TM(
        states=states, input_alphabet=input_alphabet, tape_alphabet=tape_alphabet, blank=blank,
        start=start, accept_state=accept_state, reject_state=reject_state, transitions=transitions,
    )
    issues = tm.validate(machine)
    if issues:
        raise TMDecodingError("decoded machine failed structural validation: " + "; ".join(issues))
    return machine


def try_decode(encoded: str) -> tuple[tm.TM | None, str | None]:
    """A non-raising wrapper for UI call sites (spec S60's honest INVALID
    status): returns (machine, None) on success or (None, error_message)
    on any encoding problem - never partially-constructed output."""
    try:
        return decode(encoded), None
    except TMDecodingError as exc:
        return None, str(exc)
