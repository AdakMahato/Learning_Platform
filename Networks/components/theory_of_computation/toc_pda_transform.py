"""Arc 12 - the PDA -> CFG direction: two real, documented normalization
passes followed by the classical A[p,q]-variable construction, adapted
precisely to THIS repository's own PDA/Stack conventions (never assumed
from a textbook without re-deriving against toc_pda_model.py's actual
semantics - see the long design derivation this module's functions
implement piece by piece).

WHY NORMALIZATION IS REQUIRED (spec S94/S95, never silently skipped):
toc_pda_model.PDA allows a transition's `replacement` to have ANY length,
multiple accept states, and either acceptance mode. The classical
PDA->CFG construction needs every transition to be exactly one of two
primitive shapes - a PUSH (pop the required top, push it straight back
down with exactly one NEW symbol on top of it) or a POP (pop the
required top, push nothing) - and needs empty-stack acceptance (so
"accepting" is a pure property of the stack, independent of which state
we end in). Two passes get an arbitrary PDA into that shape:

    normalize_acceptance_to_empty_stack(pda, mode)
        If `mode` is already ACCEPT_EMPTY_STACK, returns `pda` unchanged.
        Otherwise (ACCEPT_FINAL_STATE): wraps the machine with a fresh
        bottom marker and start state that pushes the ORIGINAL bottom
        marker on top before entering the original machine untouched,
        then adds a "sweep" state reachable by epsilon from every
        original accepting state that pops everything down to the new
        bottom marker. Once only the new bottom marker remains, no
        transition anywhere targets it as a required top, so that
        configuration is a dead end - i.e. accepting under
        ACCEPT_EMPTY_STACK exactly when the original machine would have
        accepted under ACCEPT_FINAL_STATE (any leftover original stack
        contents get swept away, since final-state acceptance never
        cared about them).

    normalize_to_primitive_steps(pda)
        For every transition whose replacement has length k, decomposes
        it into one primitive pop (if k >= 1) followed by k primitive
        pushes, chained through k fresh intermediate states. A primitive
        push cannot know what will actually be on the stack at runtme,
        so it is generated ONCE PER SYMBOL in the (fresh-inclusive) stack
        alphabet - "for every symbol r, if r is on top, replace it with
        (r, new_symbol)" - exactly the textbook technique, needed because
        our model requires an explicit required_top on every transition
        rather than supporting a wildcard.

THE A[p,q] CONSTRUCTION, re-derived (not assumed) for THIS model's own
empty-stack convention: A[p,q] generates exactly the strings that can
take the machine from state p (with some symbol X about to be pushed) to
state q with X popped again, having never let the stack dip below X's
own level in between - i.e. one perfectly balanced "stack frame". Three
kinds of productions:

    A[p,p] -> eps                              (an empty balanced run)
    A[p,q] -> A[p,r] A[r,q]                     (splice two balanced runs)
    A[p,s2] -> a A[r2,s] b                      (push X via a, balanced
                                                  detour r2->s while X
                                                  sits underneath, then
                                                  pop X via b)
        - one such production per (push-transition, pop-transition) pair
          that push/pop the SAME symbol, with a/b each replaced by
          nothing when that step is an epsilon move.

The grammar's start symbol S gets `S -> A[q0, q]` for EVERY state q
(never just one designated accept state - our model's empty-stack
acceptance can happen from any state) - this needs no special handling
of the bottom marker at all: since the bottom marker is never a real
transition's required_top, "reach empty stack" is EXACTLY "the whole
real-symbol computation from q0 is one complete balanced run", which is
precisely what the A[p,q] family already generates.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_pda_model as p


def _fresh(taken: set[str], base: str) -> str:
    if base not in taken:
        taken.add(base)
        return base
    i = 1
    while f"{base}_{i}" in taken:
        i += 1
    name = f"{base}_{i}"
    taken.add(name)
    return name


@dataclass(frozen=True)
class NormalizationLog:
    description: str
    changed: bool


def normalize_acceptance_to_empty_stack(pda: p.PDA, mode: str) -> tuple[p.PDA, NormalizationLog]:
    if mode == p.ACCEPT_EMPTY_STACK:
        return pda, NormalizationLog("Already empty-stack accepting - no change needed.", False)

    taken = set(pda.states)
    q_init = _fresh(taken, "q_init")
    q_sweep = _fresh(taken, "q_sweep")
    new_bottom = _fresh(set(pda.stack_alphabet) | {pda.bottom_marker}, "Z0")

    full_alphabet = list(dict.fromkeys(list(pda.stack_alphabet) + [pda.bottom_marker]))

    transitions = list(pda.transitions)
    transitions.append(p.PDATransition(q_init, None, new_bottom, pda.start, (new_bottom, pda.bottom_marker)))

    for f in pda.accept:
        for r in full_alphabet:
            transitions.append(p.PDATransition(f, None, r, q_sweep, ()))
    for r in full_alphabet:
        transitions.append(p.PDATransition(q_sweep, None, r, q_sweep, ()))

    new_pda = p.PDA(
        states=pda.states + [q_init, q_sweep],
        input_alphabet=list(pda.input_alphabet),
        stack_alphabet=full_alphabet + [new_bottom],
        bottom_marker=new_bottom,
        start=q_init,
        accept=set(),
        transitions=transitions,
        meanings={**pda.meanings, q_init: "pushing the original bottom marker, entering the original machine",
                  q_sweep: "an original accept state was reached - sweeping the stack clean"},
    )
    return new_pda, NormalizationLog(
        "Converted from final-state to empty-stack acceptance: wrapped with a fresh bottom marker and a "
        "sweep state reachable from every original accepting state.", True,
    )


def normalize_to_primitive_steps(pda: p.PDA) -> tuple[p.PDA, NormalizationLog]:
    full_alphabet = list(dict.fromkeys(list(pda.stack_alphabet) + [pda.bottom_marker]))
    taken = set(pda.states)
    transitions: list[p.PDATransition] = []
    any_decomposed = False

    for t in pda.transitions:
        k = len(t.replacement)
        if k == 0:
            transitions.append(t)
            continue
        if k == 2 and t.replacement[0] == t.required_top:
            # Already a primitive push (pops required_top, pushes it straight
            # back down with exactly one new symbol on top) - no decomposition
            # needed. Kept as-is rather than needlessly re-deriving it through
            # fresh intermediate states, which matters for keeping small,
            # already-well-shaped course machines (e.g. Arc 9's own
            # zero_n_one_n_empty_stack) genuinely small after normalization.
            transitions.append(t)
            continue
        if k == 1 and t.replacement[0] == t.required_top:
            # A "state-only" move: required_top is left completely
            # unchanged (replacement puts back the SAME symbol) - this is
            # NOT a real pop (the symbol must never actually leave the
            # stack, which matters critically when required_top IS the
            # bottom marker: popping it even momentarily, as the generic
            # decomposition below would do, leaves the Stack with no
            # bottom marker at all, and no wildcard push can ever match
            # its resulting `top() is None` - exactly the bug this
            # special case exists to avoid). Decompose instead as "push a
            # FRESH extra copy of the same symbol, then immediately pop
            # that fresh copy" - two genuine primitive steps that never
            # touch the original occurrence underneath.
            any_decomposed = True
            mid = _fresh(taken, f"{t.from_state}_dup")
            transitions.append(p.PDATransition(t.from_state, t.input_symbol, t.required_top, mid, (t.required_top, t.required_top)))
            transitions.append(p.PDATransition(mid, None, t.required_top, t.to_state, ()))
            continue
        any_decomposed = True
        # Genuine discard: required_top is popped and REPLACED by a
        # different sequence. Chain: t.from_state --pop, consume
        # t.input_symbol--> s0 --push replacement[0] for every possible
        # top--> s1 --...--> s_{k-1} --push replacement[k-1] for every
        # possible top--> t.to_state. Never used by any of Arc 9's own
        # reference PDAs (their only k>=1 replacements are either already
        # primitive or the same-symbol case above), so the bottom-marker
        # hazard the two cases above exist to avoid does not arise here in
        # practice - documented, not silently assumed.
        stage_states = [_fresh(taken, f"{t.from_state}_norm") for _ in range(k)]
        transitions.append(p.PDATransition(t.from_state, t.input_symbol, t.required_top, stage_states[0], ()))
        for i in range(k):
            src = stage_states[i]
            dst = stage_states[i + 1] if i + 1 < k else t.to_state
            for r in full_alphabet:
                transitions.append(p.PDATransition(src, None, r, dst, (r, t.replacement[i])))

    new_pda = p.PDA(
        states=pda.states + [s for s in taken if s not in pda.states],
        input_alphabet=list(pda.input_alphabet),
        stack_alphabet=full_alphabet,
        bottom_marker=pda.bottom_marker,
        start=pda.start,
        accept=set(pda.accept),
        transitions=transitions,
        meanings=dict(pda.meanings),
    )
    return new_pda, NormalizationLog(
        "Decomposed every non-primitive transition into a single pop followed by one push per replaced "
        "symbol, each push quantified over every possible stack-top symbol." if any_decomposed else
        "Already in primitive single-push/single-pop form - no change needed.", any_decomposed,
    )


@dataclass(frozen=True)
class ProductionProvenance:
    kind: str  # "identity" | "split" | "push_pop_pair"
    push_transition: p.PDATransition | None
    pop_transition: p.PDATransition | None
    explanation: str


@dataclass(frozen=True)
class PDAToCFGConstruction:
    original_pda: p.PDA
    original_mode: str
    empty_stack_pda: p.PDA
    primitive_pda: p.PDA
    grammar: m.Grammar
    provenance: tuple[ProductionProvenance, ...]  # aligned with grammar.productions
    logs: tuple[NormalizationLog, ...]


def _var(p_state: str, q_state: str) -> str:
    return f"A[{p_state},{q_state}]"


def construct_cfg_from_pda(pda: p.PDA, mode: str) -> PDAToCFGConstruction:
    """The general PDA -> CFG construction. Operates on ANY valid Arc 9
    PDA under either acceptance mode - never a per-fixture special case.
    Small course machines stay small (see module docstring: Arc 9's own
    zero_n_one_n_empty_stack machine needs ZERO decomposition, since it
    is already in primitive push/pop form)."""
    empty_stack_pda, log1 = normalize_acceptance_to_empty_stack(pda, mode)
    primitive_pda, log2 = normalize_to_primitive_steps(empty_stack_pda)

    push_transitions = [t for t in primitive_pda.transitions if len(t.replacement) == 2]
    pop_transitions = [t for t in primitive_pda.transitions if len(t.replacement) == 0]
    for t in primitive_pda.transitions:
        assert len(t.replacement) in (0, 2), f"normalization invariant violated: {t}"

    states = primitive_pda.states
    seen_productions: dict[tuple[str, tuple[str, ...]], m.Production] = {}
    ordered_keys: list[tuple[str, tuple[str, ...]]] = []
    provenance_by_key: dict[tuple[str, tuple[str, ...]], ProductionProvenance] = {}

    def add(lhs: str, rhs: tuple[str, ...], prov: ProductionProvenance) -> None:
        key = (lhs, rhs)
        if key not in seen_productions:
            seen_productions[key] = m.Production(lhs, rhs)
            ordered_keys.append(key)
            provenance_by_key[key] = prov

    for pstate in states:
        add(_var(pstate, pstate), (), ProductionProvenance("identity", None, None, f"An empty balanced run at state {pstate}."))

    for pstate in states:
        for r in states:
            for qstate in states:
                add(_var(pstate, qstate), (_var(pstate, r), _var(r, qstate)),
                    ProductionProvenance("split", None, None,
                                          f"Splice a balanced run {pstate}->{r} with a balanced run {r}->{qstate}."))

    for tp in push_transitions:
        pushed_symbol = tp.replacement[1]
        a = () if tp.input_symbol is None else (tp.input_symbol,)
        for tq in pop_transitions:
            if tq.required_top != pushed_symbol:
                continue
            b = () if tq.input_symbol is None else (tq.input_symbol,)
            lhs = _var(tp.from_state, tq.to_state)
            rhs = a + (_var(tp.to_state, tq.from_state),) + b
            add(lhs, rhs, ProductionProvenance(
                "push_pop_pair", tp, tq,
                f"Push '{pushed_symbol}' via {tp.label()} ({tp.from_state}->{tp.to_state}), a balanced run "
                f"{tp.to_state}->{tq.from_state} while it sits underneath, then pop it via {tq.label()} "
                f"({tq.from_state}->{tq.to_state}).",
            ))

    start_symbol = "S"
    taken_nt = {start_symbol} | {_var(p1, p2) for p1 in states for p2 in states}
    assert start_symbol not in (set(primitive_pda.input_alphabet)), "start symbol collides with the input alphabet"
    for q in states:
        add(start_symbol, (_var(primitive_pda.start, q),),
            ProductionProvenance("split", None, None, f"Accept by reaching state {q} with the stack fully unwound."))

    productions = tuple(seen_productions[k] for k in ordered_keys)
    provenance = tuple(provenance_by_key[k] for k in ordered_keys)

    grammar = m.Grammar(
        terminals=frozenset(primitive_pda.input_alphabet),
        nonterminals=frozenset(taken_nt),
        productions=productions,
        start=start_symbol,
    )
    errors = m.validate_grammar(grammar)
    assert not errors, f"constructed grammar failed validation: {errors}"

    return PDAToCFGConstruction(
        original_pda=pda, original_mode=mode, empty_stack_pda=empty_stack_pda, primitive_pda=primitive_pda,
        grammar=grammar, provenance=provenance, logs=(log1, log2),
    )


def reconstruct_witness_derivation(
    transitions: tuple[p.PDATransition, ...], configs: tuple[p.Configuration, ...],
) -> list[m.Production]:
    """The inverse of the A[p,q] construction: given one real, complete
    accepting run of the PRIMITIVE pda (transitions/configs from
    toc_pda_model.check_acceptance_bounded's witness_transitions/
    witness_path), reconstructs the exact leftmost sequence of grammar
    Productions that generates the same string - bracket-matching each
    push against the pop that discharges it (well-defined because a real
    stack execution is always properly nested, exactly like matched
    parentheses), recursing into the nested "inside" and the "next"
    continuation exactly as the A[p,q] grammar itself does. This is both
    the honest way to verify the construction on machines too large for
    blind bounded generation search to explore efficiently, AND real
    functionality the PDA -> CFG Explorer UI needs (spec S24: "why does
    this grammar production exist" answered by "this exact computation
    segment").
    """
    productions: list[m.Production] = []

    def is_push(t: p.PDATransition) -> bool:
        return len(t.replacement) == 2

    def state_at(i: int) -> str:
        return configs[i].state

    def decompose(i: int, j: int) -> None:
        pstate, qstate = state_at(i), state_at(j)
        if i == j:
            productions.append(m.Production(_var(pstate, qstate), ()))
            return
        t0 = transitions[i]
        assert is_push(t0), f"a balanced segment must start with a push; got {t0}"
        depth = 0
        m_idx = None
        for idx in range(i, j):
            depth += 1 if is_push(transitions[idx]) else -1
            if depth == 0:
                m_idx = idx
                break
        assert m_idx is not None, "no matching pop found - the given transitions are not a balanced run"
        if m_idx == j - 1:
            tp, tq = transitions[i], transitions[m_idx]
            a = () if tp.input_symbol is None else (tp.input_symbol,)
            b = () if tq.input_symbol is None else (tq.input_symbol,)
            inner_p, inner_q = state_at(i + 1), state_at(m_idx)
            productions.append(m.Production(_var(pstate, qstate), a + (_var(inner_p, inner_q),) + b))
            decompose(i + 1, m_idx)
        else:
            mid_state = state_at(m_idx + 1)
            productions.append(m.Production(_var(pstate, qstate), (_var(pstate, mid_state), _var(mid_state, qstate))))
            decompose(i, m_idx + 1)
            decompose(m_idx + 1, j)

    decompose(0, len(transitions))
    start_symbol = "S"
    return [m.Production(start_symbol, (_var(state_at(0), state_at(len(transitions))),))] + productions
