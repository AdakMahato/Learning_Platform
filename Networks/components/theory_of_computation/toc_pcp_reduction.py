"""Theory of Computation - Arc 15 model layer, part 6 (the real
computation-history reduction establishing MPCP - and, via the standard
further reduction, PCP - is undecidable - Mission 15.6's "computation as
matching" stages).

THE THEOREM THIS MODULE ACTUALLY ESTABLISHES:

    A_TM <=m MPCP

MPCP (Modified PCP) is PCP with one extra rule: a solution must BEGIN with
one specific, designated domino. This module targets MPCP rather than
unrestricted PCP for a concrete, tested reason, not a stylistic
preference: a genuine defect was found and is recorded here rather than
hidden. A first version of this module built what it called a "PCP
instance" from a copy-tile family (`[a/a]` for every tape symbol a) plus
the history-encoding tiles, and unrestricted PCP's own bounded search
(`toc_pcp_model.bounded_search`, with no constraint on which domino
starts the sequence) immediately found a one-domino "solution" for it -
literally any single copy tile `[a/a]`, since top and bottom are equal
after using it alone. That "solution" corresponds to no computation
whatsoever: it is a spurious match the copy-tile family's own symmetry
creates, not evidence about whether M accepts w. Requiring the sequence
to begin with the real per-input START domino (a real, well-known,
textbook fix - MPCP is exactly PCP augmented with this one restriction)
eliminates it; `toc_pcp_model.mpcp_bounded_search` and this module's own
`decode_and_validate` both enforce it. MPCP <=m PCP is itself a standard,
separate reduction (encode each domino's role via begin/end markers on
every symbol) that this module does not reimplement - MPCP's
undecidability is exactly as strong a course result, honestly scoped
rather than silently misnamed as unrestricted PCP.

Source problem: A_TM = {<M,w> : M accepts w} (Arc 15's own Theorem 6,
already established recognizable-but-undecidable). Since HALT <=m A_TM was
already built in `toc_reduction_model` (Mission 15.5), this gives the full
chain HALT <=m A_TM <=m MPCP (<=m PCP), exactly the chain the course's own
design notes suggest, with the final MPCP-to-PCP link cited rather than
reimplemented.

THE REDUCTION FUNCTION build_instance_for_input(M, w) IS GENUINELY
COMPUTABLE WITHOUT EVER RUNNING M (spec: "the mapping into the PCP
instance is computable" - a function that had to decide whether M halts
first would not be a valid reduction, since that is exactly the
undecidable question being reduced). It only needs:

  - M's transition table, to build a REUSABLE domino family (COPY /
    RIGHT-move / STAY-move / LEFT-move / SEPARATOR / closing family) -
    independent of any specific input or execution;
  - w itself, to build the one per-input START domino (the INITIAL
    configuration, computable trivially without simulating a single step).

No part of instance construction depends on M ever halting. The CLOSING
family (`eatL`/`eatR`/`finish`, spec: real Sipser-style dominoes, verified
below) is likewise a fixed, machine-reusable, symbol-indexed family - NOT
a per-instance tile built from an already-known final configuration (an
earlier version of this module did that, which was flagged and fixed:
constructing a domino from the observed accepting configuration is not a
valid reduction step, since it requires already knowing M accepts w).

GENERAL MACHINES: LEFT-move dominoes are now included (spec: "do not
claim RIGHT/STAY-only itself is undecidable without a real reduction").
Every deterministic single-tape TM this course's `toc_tm_model` can
express is supported.

THE ENCODING: a configuration (state, tape, head) is rendered as a token
sequence with the state name inserted immediately to the LEFT of the
token currently under the head, over a window padded by one guard blank
on each side of its own written content. `derive_accepting_solution`
tracks this window INCREMENTALLY across a real run (growing it by exactly
one cell, only when the head actually reaches an edge) rather than a
global window computed from the whole pre-run trace - independently
recomputing each configuration's "natural" window was tried and found (by
test) to produce two inconsistent renderings of the same configuration,
since one configuration's own fresh padding does not automatically agree
with what the previous step's copy tiles already committed it to.

DOMINO FAMILIES (all reusable/machine-only except START):
  START:      top='#'              bottom='#'+C0+'#'
  COPY:       top=a                bottom=a                      (per symbol a)
  MOVE-RIGHT: top=state+read       bottom=write+new_state
  MOVE-STAY:  top=state+read       bottom=new_state+write
  MOVE-LEFT:  top=c+state+read     bottom=new_state+c+write       (per left-neighbor c)
  SEPARATOR:  top='#'              bottom='#'
  CLOSE-L:    top=a+accept         bottom=accept                  (per symbol a)
  CLOSE-R:    top=accept+a         bottom=accept                  (per symbol a)
  FINISH:     top=accept+'#'       bottom='#'

FORWARD DIRECTION (accepting computation => PCP solution):
`derive_accepting_solution` runs the real machine (independently of the
reduction itself - this is evidence-gathering/demonstration, not part of
the reduction's own definition) and mechanically derives the matching
domino index sequence, verified in the test suite by literal top==bottom
string equality.

REVERSE DIRECTION (PCP solution => valid accepting computation):
`decode_and_validate` takes ANY domino index sequence over a machine's
instance and mechanically decodes it back into a claimed configuration
sequence, checking: it starts with the START domino; every configuration
transition corresponds to a REAL transition of the machine (or a
legitimate copy/separator/closing step); the final configuration contains
the accept state; and rejects (with a specific reason) any malformed,
spurious, or out-of-order sequence - this is what closes the logical loop
(spec S5/S8D) rather than treating "a match was found" itself as proof.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_pcp_model as pcp

SEP = "#"


def _config_window(config: tm.Configuration) -> tuple[int, int]:
    """This ONE configuration's own written cells and head, padded by
    exactly one guard blank on EACH side, UNCONDITIONALLY - no knowledge
    of any other configuration, no knowledge of the run's future or past.
    The padding is applied uniformly to every configuration (never
    reactively, only on whichever side a specific upcoming move happens
    to need) so that two configurations related by one real transition
    always render consistently: the region outside the single
    head-adjacent change is byte-identical between them, which is exactly
    what lets a plain COPY tile bridge it."""
    lo, hi = config.tape.bounds()
    lo, hi = min(lo, config.head), max(hi, config.head)
    return lo - 1, hi + 1


def _config_token_string(config: tm.Configuration, lo: int, hi: int) -> str:
    tokens = []
    for p in range(lo, hi + 1):
        if p == config.head:
            tokens.append(config.state)
        tokens.append(config.tape.read(p))
    return "".join(tokens)


@dataclass(frozen=True)
class HistoryReduction:
    instance: pcp.PCPInstance
    start_index: int
    copy_indices: dict[str, int]
    move_right_indices: dict[tuple[str, str], int]
    move_stay_indices: dict[tuple[str, str], int]
    move_left_indices: dict[tuple[str, str, str], int]  # (state, read, left_neighbor)
    sep_index: int
    close_left_indices: dict[str, int]
    close_right_indices: dict[str, int]
    finish_index: int


def build_history_reduction(machine: tm.TM) -> HistoryReduction:
    """The REUSABLE domino family for `machine` - independent of any
    input, independent of ever running the machine. Supports RIGHT, STAY,
    and LEFT moves (general single-tape deterministic machines)."""
    dominoes: list[pcp.Domino] = []

    copy_indices: dict[str, int] = {}
    for a in machine.tape_alphabet:
        copy_indices[a] = len(dominoes)
        dominoes.append(pcp.Domino(a, a))

    move_right_indices: dict[tuple[str, str], int] = {}
    move_stay_indices: dict[tuple[str, str], int] = {}
    move_left_indices: dict[tuple[str, str, str], int] = {}
    for t in machine.transitions:
        if t.direction == tm.RIGHT:
            move_right_indices[(t.from_state, t.read_symbol)] = len(dominoes)
            dominoes.append(pcp.Domino(t.from_state + t.read_symbol, t.write_symbol + t.to_state))
        elif t.direction == tm.STAY:
            move_stay_indices[(t.from_state, t.read_symbol)] = len(dominoes)
            dominoes.append(pcp.Domino(t.from_state + t.read_symbol, t.to_state + t.write_symbol))
        else:  # LEFT - needs one domino per possible left-neighbor symbol c
            for c in machine.tape_alphabet:
                move_left_indices[(t.from_state, t.read_symbol, c)] = len(dominoes)
                dominoes.append(pcp.Domino(c + t.from_state + t.read_symbol, t.to_state + c + t.write_symbol))

    sep_index = len(dominoes)
    dominoes.append(pcp.Domino(SEP, SEP))

    close_left_indices: dict[str, int] = {}
    close_right_indices: dict[str, int] = {}
    for a in list(machine.tape_alphabet) + [SEP]:
        close_left_indices[a] = len(dominoes)
        dominoes.append(pcp.Domino(a + machine.accept_state, machine.accept_state))
        close_right_indices[a] = len(dominoes)
        dominoes.append(pcp.Domino(machine.accept_state + a, machine.accept_state))

    finish_index = len(dominoes)
    dominoes.append(pcp.Domino(machine.accept_state + SEP, SEP))

    return HistoryReduction(pcp.PCPInstance(tuple(dominoes)), -1, copy_indices, move_right_indices,
                             move_stay_indices, move_left_indices, sep_index, close_left_indices,
                             close_right_indices, finish_index)


def build_instance_for_input(machine: tm.TM, w: str) -> HistoryReduction:
    """THE REDUCTION ITSELF: computable directly from `machine` and `w`,
    without ever running `machine` - the initial configuration is known
    trivially (start state, head at 0, tape = w), so the per-input START
    domino requires no simulation at all."""
    family = build_history_reduction(machine)
    c0 = tm.start_configuration(machine, w)
    lo, hi = _config_window(c0)
    c0_string = _config_token_string(c0, lo, hi)
    start_index = len(family.instance.dominoes)
    instance = pcp.PCPInstance(family.instance.dominoes + (pcp.Domino(SEP, SEP + c0_string + SEP),))
    return HistoryReduction(instance, start_index, family.copy_indices, family.move_right_indices,
                             family.move_stay_indices, family.move_left_indices, family.sep_index,
                             family.close_left_indices, family.close_right_indices, family.finish_index)


# ============================================================================
# FORWARD DIRECTION: a real accepting computation -> a real PCP witness.
# ============================================================================


def derive_accepting_solution(machine: tm.TM, w: str, max_steps: int = 500) -> tuple[HistoryReduction, list[int]] | None:
    """Runs the REAL machine (independently of the reduction's own
    definition above) and, only if it accepts, mechanically derives the
    domino index sequence the construction predicts will match.

    ONE window is tracked INCREMENTALLY across the whole derivation
    (starting from c0's own padded window, then growing by exactly one
    cell whenever - and only when - the head actually reaches its current
    edge) rather than recomputed independently from each configuration's
    own bounds. This is essential for correctness, not merely tidiness: a
    configuration's rendering must be assembled the SAME way whether it
    is being used as the target of the PREVIOUS step's bottom or the
    source of THIS step's top, and independently recomputing a 'natural'
    window per configuration does not guarantee that (a real inconsistency
    this exact approach was found, by test, to produce - see the module's
    test suite for the caught case)."""
    run = tm.run_deterministic(machine, w, max_steps)
    if run.status != tm.STATUS_ACCEPTED:
        return None
    reduction = build_instance_for_input(machine, w)
    indices = [reduction.start_index]

    lo, hi = _config_window(run.configurations[0])

    for i in range(len(run.configurations) - 1):
        config = run.configurations[i]
        transition = run.transitions_used[i]
        head = config.head

        if transition.direction == tm.LEFT:
            if head - 1 < lo:
                lo -= 1
            left_neighbor = config.tape.read(head - 1)
            before_tokens = [config.tape.read(p) for p in range(lo, head - 1)]
            after_tokens = [config.tape.read(p) for p in range(head + 1, hi + 1)]
            for tok in before_tokens:
                indices.append(reduction.copy_indices[tok])
            indices.append(reduction.move_left_indices[(transition.from_state, transition.read_symbol, left_neighbor)])
            for tok in after_tokens:
                indices.append(reduction.copy_indices[tok])
        else:
            if transition.direction == tm.RIGHT and head + 1 > hi:
                hi += 1
            move_key_table = reduction.move_right_indices if transition.direction == tm.RIGHT else reduction.move_stay_indices
            before_tokens = [config.tape.read(p) for p in range(lo, head)]
            after_tokens = [config.tape.read(p) for p in range(head + 1, hi + 1)]
            for tok in before_tokens:
                indices.append(reduction.copy_indices[tok])
            indices.append(move_key_table[(transition.from_state, transition.read_symbol)])
            for tok in after_tokens:
                indices.append(reduction.copy_indices[tok])
        indices.append(reduction.sep_index)

    # Closing: real, machine-reusable eatL/eatR/finish family, over the
    # SAME tracked window. The correct interleaving of eat/copy tiles that
    # closes the gap is NOT a simple "eat every neighbor once" formula
    # (verified by direct search - a naive one-pass formula was tried and
    # found to under/over-count); instead it is SOLVED with a small
    # bounded search restricted to exactly the tiles that could plausibly
    # matter here (copy/eatL/eatR/finish), which both discovers a correct
    # sequence and, by succeeding at all, is itself independent evidence
    # that these dominoes are capable of closing this specific gap.
    final_config = run.configurations[-1]
    pending_target = _config_token_string(final_config, lo, hi) + SEP
    closing_indices = _solve_closing_gap(reduction, pending_target, max_depth=max(40, 8 * len(pending_target)))
    if closing_indices is None:
        return None
    indices.extend(closing_indices)
    return reduction, indices


def _solve_closing_gap(reduction: HistoryReduction, pending_target: str, max_depth: int = 40) -> list[int] | None:
    """Bounded DFS (prefix-pruned, exactly like `toc_pcp_model.bounded_search`)
    restricted to the copy/eatL/eatR/finish tiles, searching for a sequence
    whose TOP concatenation equals `pending_target` + its own BOTTOM
    concatenation - i.e. a sequence that closes the exact gap left by the
    regular per-step reconstruction."""
    relevant_tape_symbols = {ch for ch in pending_target if ch != SEP}
    relevant_with_sep = relevant_tape_symbols | {SEP}
    candidate_indices = (
        [reduction.sep_index]
        + [reduction.copy_indices[s] for s in relevant_tape_symbols if s in reduction.copy_indices]
        + [reduction.close_left_indices[s] for s in relevant_with_sep if s in reduction.close_left_indices]
        + [reduction.close_right_indices[s] for s in relevant_with_sep if s in reduction.close_right_indices]
        + [reduction.finish_index]
    )
    dominoes = reduction.instance.dominoes
    memo: set[tuple[str, str]] = set()

    def dfs(top: str, bottom: str, depth: int) -> list[int] | None:
        if top == bottom:
            return []
        if depth <= 0:
            return None
        key = (top, bottom)
        if key in memo:
            return None
        memo.add(key)
        if not (top.startswith(bottom) or bottom.startswith(top)):
            return None
        for idx in candidate_indices:
            d = dominoes[idx]
            result = dfs(top + d.top, bottom + d.bottom, depth - 1)
            if result is not None:
                return [idx] + result
        return None

    return dfs("", pending_target, max_depth)


# ============================================================================
# REVERSE DIRECTION: a PCP witness -> a validated real computation, or a
# specific reason it is NOT one (spec S5/S8D - closes the logical loop).
# ============================================================================


@dataclass(frozen=True)
class ReverseValidationResult:
    valid: bool
    reason: str
    decoded_configurations: tuple[str, ...] = field(default_factory=tuple)


def _tokenize(s: str, states: list[str]) -> list[tuple[str, str]]:
    """Splits a flat matched string back into (kind, value) tokens, kind
    in {"SEP", "STATE", "SYMBOL"} - genuinely re-parses the string itself
    (never consults the index sequence that produced it), preferring the
    LONGEST matching state name at each position to avoid any ambiguity
    between a multi-character state name and a run of single-character
    tape symbols."""
    states_by_length = sorted(states, key=len, reverse=True)
    tokens: list[tuple[str, str]] = []
    i = 0
    while i < len(s):
        if s[i] == SEP:
            tokens.append(("SEP", SEP))
            i += 1
            continue
        matched = next((name for name in states_by_length if s.startswith(name, i)), None)
        if matched:
            tokens.append(("STATE", matched))
            i += len(matched)
        else:
            tokens.append(("SYMBOL", s[i]))
            i += 1
    return tokens


def _split_into_configuration_chunks(tokens: list[tuple[str, str]]) -> list[list[tuple[str, str]]]:
    chunks: list[list[tuple[str, str]]] = [[]]
    for kind, val in tokens:
        if kind == "SEP":
            chunks.append([])
        else:
            chunks[-1].append((kind, val))
    return chunks


@dataclass(frozen=True)
class _DecodedConfig:
    state: str
    symbols: tuple[str, ...]
    head_index: int  # index into `symbols` the head points to


def _parse_configuration_chunk(chunk: list[tuple[str, str]]) -> _DecodedConfig | None:
    state_positions = [i for i, (k, _) in enumerate(chunk) if k == "STATE"]
    if len(state_positions) != 1:
        return None  # malformed: a real configuration has EXACTLY one state marker
    idx = state_positions[0]
    state = chunk[idx][1]
    symbols = tuple(v for k, v in chunk if k == "SYMBOL")
    return _DecodedConfig(state, symbols, idx)


def decode_and_validate(machine: tm.TM, w: str, reduction: HistoryReduction, indices: list[int]) -> ReverseValidationResult:
    """Genuinely DECODES an arbitrary candidate index sequence - re-parses
    the matched string itself into a claimed chain of configurations
    (spec S5/S8D: never treats 'the strings matched' alone as sufficient,
    and never simply re-derives the expected sequence and diffs against
    it, which would only validate sequences this module itself already
    produced). For every claimed step it checks a REAL transition of
    `machine` explains the change; malformed encodings (wrong number of
    state markers, no matching transition, wrong start, non-accepting
    end) are rejected with a specific reason."""
    if not indices:
        return ReverseValidationResult(False, "empty index sequence")
    if indices[0] != reduction.start_index:
        return ReverseValidationResult(False, "sequence does not begin with the START domino")
    for i in indices:
        if i < 0 or i >= len(reduction.instance.dominoes):
            return ReverseValidationResult(False, f"domino index {i} does not exist in this instance")

    top, bottom = pcp.build_sequence_strings(reduction.instance, indices)
    if top != bottom:
        return ReverseValidationResult(False, "top and bottom strings do not literally match - not a real PCP solution")

    tokens = _tokenize(top, machine.states)
    chunks = _split_into_configuration_chunks(tokens)
    # chunks[0] is whatever precedes the first '#' - for a sequence starting
    # with the START domino (top='#'), this is always empty; a nonempty
    # chunks[0] means the sequence did not really start at a clean boundary.
    if chunks[0]:
        return ReverseValidationResult(False, "malformed encoding: content appears before the first separator")

    configs: list[_DecodedConfig] = []
    for chunk in chunks[1:]:
        if not chunk:
            continue  # an empty chunk can occur inside the closing tail; skip it
        parsed = _parse_configuration_chunk(chunk)
        if parsed is None:
            return ReverseValidationResult(False, f"malformed configuration block (not exactly one state marker): {chunk}")
        configs.append(parsed)
        if parsed.state == machine.accept_state:
            break  # the core computation history ends at the first accepting configuration

    if not configs:
        return ReverseValidationResult(False, "no configuration could be decoded from the matched string")

    c0 = configs[0]
    if c0.state != machine.start:
        return ReverseValidationResult(False, f"initial configuration has state {c0.state!r}, expected the real start state {machine.start!r}")
    # Compare against the REAL start configuration, rendered the same way
    # the reduction itself renders it - never a hand-derived formula that
    # could silently drift out of sync with `_config_window`'s own rules.
    real_c0 = tm.start_configuration(machine, w)
    real_lo, real_hi = _config_window(real_c0)
    expected = _parse_configuration_chunk(_tokenize(_config_token_string(real_c0, real_lo, real_hi), machine.states))
    if c0.head_index != expected.head_index or c0.symbols != expected.symbols:
        return ReverseValidationResult(False, f"initial configuration does not match the real start configuration for "
                                              f"input {w!r}: got symbols={c0.symbols!r} head_index={c0.head_index}, "
                                              f"expected symbols={expected.symbols!r} head_index={expected.head_index}")

    if configs[-1].state != machine.accept_state:
        return ReverseValidationResult(False, f"decoded history never reaches the accept state {machine.accept_state!r} "
                                              f"(last decoded state: {configs[-1].state!r})")

    for i in range(len(configs) - 1):
        c, nxt = configs[i], configs[i + 1]
        if c.head_index >= len(c.symbols):
            return ReverseValidationResult(False, f"configuration {i}: head index out of range")
        read_symbol = c.symbols[c.head_index]
        matching = [t for t in machine.transitions if t.from_state == c.state and t.read_symbol == read_symbol]
        if not matching:
            return ReverseValidationResult(False, f"configuration {i}: no real transition exists for (state={c.state!r}, "
                                                  f"read={read_symbol!r}) - this step does not correspond to any legal move")
        t = matching[0]
        if nxt.state != t.to_state:
            return ReverseValidationResult(False, f"configuration {i}->{i + 1}: claims state {nxt.state!r}, but the real "
                                                  f"transition for (state={c.state!r}, read={read_symbol!r}) goes to {t.to_state!r}")
        # Verify the write/move effect where the window overlap is
        # unambiguous (same length, or grown by exactly one guard cell in
        # the transition's own direction) - this catches wrong tape
        # contents and wrong head placement without requiring full
        # absolute-position bookkeeping purely from the flat string.
        len_delta = len(nxt.symbols) - len(c.symbols)
        if t.direction == tm.RIGHT:
            if nxt.head_index != c.head_index + 1:
                return ReverseValidationResult(False, f"configuration {i}->{i + 1}: RIGHT move must advance the head by 1")
            if len_delta not in (0, 1):
                return ReverseValidationResult(False, f"configuration {i}->{i + 1}: implausible length change {len_delta} for a RIGHT move")
            expected = list(c.symbols)
            expected[c.head_index] = t.write_symbol
            if len_delta == 1:
                expected.append(machine.blank)
            if tuple(expected) != nxt.symbols:
                return ReverseValidationResult(False, f"configuration {i}->{i + 1}: tape contents do not match the real write effect")
        elif t.direction == tm.STAY:
            if nxt.head_index != c.head_index:
                return ReverseValidationResult(False, f"configuration {i}->{i + 1}: STAY move must not change head position")
            if len_delta != 0:
                return ReverseValidationResult(False, f"configuration {i}->{i + 1}: implausible length change {len_delta} for a STAY move")
            expected = list(c.symbols)
            expected[c.head_index] = t.write_symbol
            if tuple(expected) != nxt.symbols:
                return ReverseValidationResult(False, f"configuration {i}->{i + 1}: tape contents do not match the real write effect")
        else:  # LEFT
            if len_delta not in (0, 1):
                return ReverseValidationResult(False, f"configuration {i}->{i + 1}: implausible length change {len_delta} for a LEFT move")
            if len_delta == 1:
                if c.head_index != 0 or nxt.head_index != 0:
                    return ReverseValidationResult(False, f"configuration {i}->{i + 1}: LEFT move grew the window without the head at the new edge")
                expected = [machine.blank] + list(c.symbols)
                expected[1] = t.write_symbol
            else:
                if nxt.head_index != c.head_index - 1:
                    return ReverseValidationResult(False, f"configuration {i}->{i + 1}: LEFT move must retreat the head by 1")
                expected = list(c.symbols)
                expected[c.head_index] = t.write_symbol
            if tuple(expected) != nxt.symbols:
                return ReverseValidationResult(False, f"configuration {i}->{i + 1}: tape contents do not match the real write effect")

    decoded_strings = tuple("".join(c.symbols[:c.head_index]) + f"[{c.state}]" + "".join(c.symbols[c.head_index:]) for c in configs)
    return ReverseValidationResult(True, f"sequence decodes to a genuine legal computation of {len(configs)} configurations, "
                                         f"starting at the real initial configuration and ending in the accept state", decoded_strings)
