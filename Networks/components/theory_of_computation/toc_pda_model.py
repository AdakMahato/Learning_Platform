"""Theory of Computation - Arc 9 model layer, part 2 ("Give It a Stack":
the Pushdown Automaton itself).

A genuine, independent machine model - never a DFA/NFA with a stack
bolted on, never reusing toc_nfa_model.NFA's transition shape (a PDA
transition additionally depends on, and mutates, a stack top - a
fundamentally different signature). Every reference PDA below is
cross-checked against a plain-Python predicate that never calls this
module's own execution engine (see toc_arc9_model_tests.py) - the same
"never validate an algorithm against itself" discipline every earlier
Arc's model layer uses.

CENTRAL SAFETY DISCIPLINE (spec S51/S21, the most dangerous class of bug
named in the spec): nondeterministic branch configurations must never
share mutable state. Because `Configuration` is a frozen dataclass over
an immutable `toc_stack_model.Stack`, two sibling branches literally
cannot alias the same mutable object - there is nothing to alias. This
is verified directly in the test suite, not merely assumed from the type
signatures.

BOUNDED SEARCH HONESTY (spec S24/S55/S77): nondeterministic acceptance
search is always bounded (`max_nodes`, `max_depth`). A search that hits
its bound and finds no accepting leaf is reported as TRUNCATED, never as
a proof of rejection - `AcceptanceSearchResult.truncated` must always be
checked by any caller before treating `found_accepting_path=False` as a
final answer.

SINGLE-CHARACTER INPUT-SYMBOL CONVENTION (course-wide - read this before
building anything new against a PDA's input side, in this arc or any
future one): `applicable_transitions` below matches a transition's
`input_symbol` against the input by exact equality with
`remaining_input[0]` - i.e. against exactly the NEXT ONE CHARACTER of
whatever string was passed in, never against a multi-character lookahead
or a regex-style token. This is a deliberate, load-bearing modeling
convention, not an oversight and not a mathematical limitation of
pushdown automata in general:

    - Every `input_symbol` this model ever compares against must be a
      single character (or EPSILON/None). A terminal alphabet of, say,
      {"a", "b"} works correctly; a terminal alphabet containing a
      multi-character token like "ab" or "<=" would silently never match,
      because `remaining_input[0]` is always exactly one character.

    - This is why `components.theory_of_computation.toc_cfg_to_pda`'s
      CFG->NPDA construction explicitly REFUSES (via its own
      `check_scope`, returning a real error rather than silently
      mis-translating) any grammar whose terminal alphabet contains a
      terminal longer than one character. That refusal is this
      convention's direct, honest consequence - not a separate design
      choice, and not evidence that CFG->PDA constructions in general are
      restricted to single-character terminals (they are not, in the
      formal theory; this specific engine's alphabet representation is).

    - The underlying mathematics of pushdown automata places no such
      restriction on the input alphabet - a PDA's input symbols can, in
      general, be drawn from any finite alphabet of atomic tokens,
      multi-character or not. The one-character-at-a-time behavior here
      is specifically this REPOSITORY'S representation choice (strings as
      Python `str`, symbols as their individual characters), made once in
      Arc 9 and inherited by every construction built on top of this
      module since. Do not present it to a learner as "PDAs can only read
      one character at a time" - present it, if it ever needs to be
      surfaced at all, as a property of how this course's machines
      represent an input string.

    - Any future arc, construction, or Sandbox tool that builds new PDA
      transitions programmatically (not just hand-authors them) MUST
      either restrict itself to single-character terminals/input symbols,
      or perform its own explicit scope check and refuse honestly
      (following `toc_cfg_to_pda.check_scope`'s pattern) rather than
      construct a transition whose `input_symbol` can never actually
      match. Silently truncating a multi-character token to its first
      character, or silently accepting it and letting it never fire, are
      both explicitly disallowed - either would be a silent correctness
      bug, not a documented convention.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.theory_of_computation import toc_stack_model as sm

ACCEPT_FINAL_STATE = "FINAL_STATE"
ACCEPT_EMPTY_STACK = "EMPTY_STACK"
ACCEPTANCE_MODES = (ACCEPT_FINAL_STATE, ACCEPT_EMPTY_STACK)

EPSILON = None  # a transition's input_symbol is EPSILON (None) or a real symbol string


@dataclass(frozen=True)
class PDATransition:
    """One structured PDA transition - never a free-form string a learner
    must type. `input_symbol` is EPSILON (None) for a transition that
    consumes no input. `replacement` follows toc_stack_model's documented
    orientation: replacement[-1] becomes the new top; () is a pure pop."""
    from_state: str
    input_symbol: str | None
    required_top: str
    to_state: str
    replacement: tuple[str, ...]

    def label(self) -> str:
        sym = "ε" if self.input_symbol is None else self.input_symbol
        repl = "ε" if not self.replacement else "".join(self.replacement)
        return f"{sym}, {self.required_top} → {repl}"


@dataclass
class PDA:
    states: list[str] = field(default_factory=list)
    input_alphabet: list[str] = field(default_factory=list)
    stack_alphabet: list[str] = field(default_factory=list)
    bottom_marker: str = "Z0"
    start: str | None = None
    accept: set[str] = field(default_factory=set)
    transitions: list[PDATransition] = field(default_factory=list)
    meanings: dict[str, str] = field(default_factory=dict)

    def formal_label(self, state: str) -> str:
        return f"q{self.states.index(state)}"


@dataclass(frozen=True)
class Configuration:
    """(state, remaining input, stack) - the central object of Arc 9
    (spec S6): every PDA execution is a sequence of these, connected by
    transitions."""
    state: str
    remaining_input: str
    stack: sm.Stack

    def cycle_key(self) -> tuple[str, int, tuple[str, ...]]:
        """Identity used to detect a repeated configuration along ONE
        computation path (an epsilon cycle) - includes the full stack,
        since two configurations with the same state and remaining-input
        length but different stacks are genuinely different (spec S55's
        warning that PDA config space is infinite, unlike an NFA's)."""
        return (self.state, len(self.remaining_input), self.stack.symbols)


def start_configuration(pda: PDA, w: str) -> Configuration:
    if pda.start is None:
        raise ValueError("PDA has no start state")
    return Configuration(pda.start, w, sm.new_stack(pda.bottom_marker))


def applicable_transitions(pda: PDA, config: Configuration) -> list[PDATransition]:
    """Every transition whose (from_state, required_top) matches, AND
    whose input_symbol is either EPSILON or exactly the next unconsumed
    input symbol - in the PDA's own declared transition order (never set
    iteration order)."""
    top = config.stack.top()
    out = []
    for t in pda.transitions:
        if t.from_state != config.state or t.required_top != top:
            continue
        if t.input_symbol is None or (config.remaining_input and config.remaining_input[0] == t.input_symbol):
            out.append(t)
    return out


def apply_transition(config: Configuration, transition: PDATransition) -> Configuration:
    """Consumes one input symbol iff the transition is not an epsilon
    move (spec S7's central distinction: epsilon input is NEVER the same
    thing as an empty stack, and push/pop are never conflated with input
    consumption)."""
    remaining = config.remaining_input[1:] if transition.input_symbol is not None else config.remaining_input
    new_stack = config.stack.replace_top(transition.replacement)
    return Configuration(transition.to_state, remaining, new_stack)


def is_accepting_configuration(pda: PDA, config: Configuration, mode: str) -> bool:
    """The THREE conditions (input exhausted / stack empty / accepting
    state) are never conflated (spec S27/S77): each acceptance mode
    checks input exhaustion PLUS exactly one of the other two, never
    both, never neither."""
    if config.remaining_input != "":
        return False
    if mode == ACCEPT_FINAL_STATE:
        return config.state in pda.accept
    if mode == ACCEPT_EMPTY_STACK:
        return config.stack.is_empty_of_working_symbols(pda.bottom_marker)
    raise ValueError(f"unknown acceptance mode: {mode!r}")


# ============================================================================
# Determinism structural check (spec S6.9's "never claim all PDAs are
# deterministic" - this function actually PROVES the point per-machine).
# ============================================================================


def find_nondeterminism(pda: PDA) -> list[str]:
    """Structured diagnostics (never a bare bool - same discipline as
    toc_dfa_model.validate): for every (state, stack-top) pair actually
    reachable in the machine's own transition table, flags whenever more
    than one transition could fire from it (an epsilon transition
    competing with anything, or two real-symbol transitions on the same
    symbol)."""
    issues: list[str] = []
    by_key: dict[tuple[str, str], list[PDATransition]] = {}
    for t in pda.transitions:
        by_key.setdefault((t.from_state, t.required_top), []).append(t)
    for (state, top), group in by_key.items():
        epsilons = [t for t in group if t.input_symbol is None]
        if epsilons and len(group) > 1:
            issues.append(f"At state {state!r} with top {top!r}: an epsilon transition competes with "
                           f"{len(group) - len(epsilons)} other transition(s) - nondeterministic.")
        symbols_seen: dict[str, int] = {}
        for t in group:
            if t.input_symbol is not None:
                symbols_seen[t.input_symbol] = symbols_seen.get(t.input_symbol, 0) + 1
        for sym, count in symbols_seen.items():
            if count > 1:
                issues.append(f"At state {state!r} with top {top!r}: {count} transitions defined for input {sym!r}.")
    return issues


def is_deterministic(pda: PDA) -> bool:
    return len(find_nondeterminism(pda)) == 0


# ============================================================================
# Deterministic execution (one path, precomputed in full - spec S9.3's
# "one step, one configuration" and the "never per-step recomputation"
# convention every earlier arc's synchronized view already established).
# ============================================================================


@dataclass(frozen=True)
class DeterministicStepResult:
    status: str  # "stepped" | "stuck" | "ambiguous"
    configuration: Configuration | None
    transition: PDATransition | None
    ambiguous_transitions: tuple[PDATransition, ...] = ()


def step_once(pda: PDA, config: Configuration) -> DeterministicStepResult:
    options = applicable_transitions(pda, config)
    if not options:
        return DeterministicStepResult("stuck", None, None)
    if len(options) > 1:
        return DeterministicStepResult("ambiguous", None, None, tuple(options))
    t = options[0]
    return DeterministicStepResult("stepped", apply_transition(config, t), t)


@dataclass(frozen=True)
class DeterministicRunResult:
    configurations: tuple[Configuration, ...]
    transitions_used: tuple[PDATransition | None, ...]  # one fewer than configurations; None never appears mid-list
    status: str  # "accepted" | "rejected" | "stuck" | "ambiguous" | "exceeded_max_steps"


def run_deterministic(pda: PDA, w: str, mode: str, max_steps: int = 500) -> DeterministicRunResult:
    config = start_configuration(pda, w)
    configs = [config]
    transitions: list[PDATransition] = []
    for _ in range(max_steps):
        if is_accepting_configuration(pda, config, mode):
            return DeterministicRunResult(tuple(configs), tuple(transitions), "accepted")
        result = step_once(pda, config)
        if result.status == "stuck":
            status = "accepted" if is_accepting_configuration(pda, config, mode) else "rejected"
            return DeterministicRunResult(tuple(configs), tuple(transitions), status)
        if result.status == "ambiguous":
            return DeterministicRunResult(tuple(configs), tuple(transitions), "ambiguous")
        config = result.configuration
        transitions.append(result.transition)
        configs.append(config)
    final_status = "accepted" if is_accepting_configuration(pda, config, mode) else "exceeded_max_steps"
    return DeterministicRunResult(tuple(configs), tuple(transitions), final_status)


# ============================================================================
# Nondeterministic branching (spec S11/S25/S55): a bounded computation
# tree, mirroring toc_nfa_model.build_computation_tree's own shape and
# cycle-guard technique, extended with the stack in the cycle key.
# ============================================================================


@dataclass(frozen=True)
class TreeNode:
    node_id: int
    configuration: Configuration
    via: PDATransition | None  # None only for the root
    children: tuple["TreeNode", ...]
    truncated_here: bool  # True iff expansion stopped at this node purely due to a bound, not because it's a real dead end


@dataclass(frozen=True)
class ComputationTreeResult:
    root: TreeNode
    truncated: bool
    nodes_explored: int


def build_computation_tree(pda: PDA, w: str, mode: str, max_nodes: int = 250, max_depth: int = 60) -> ComputationTreeResult:
    counter = [0]
    truncated_flag = [False]

    def expand(config: Configuration, via: PDATransition | None, depth: int,
               visited_on_path: frozenset[tuple[str, int, tuple[str, ...]]]) -> TreeNode:
        node_id = counter[0]
        counter[0] += 1
        if counter[0] > max_nodes or depth > max_depth:
            truncated_flag[0] = True
            return TreeNode(node_id, config, via, (), True)
        key = config.cycle_key()
        if key in visited_on_path:
            # A genuine epsilon cycle along this path - stop here without
            # counting it as a real dead end or an accept/reject leaf; the
            # tree-leaf-verdict pass reports this the same as "truncated"
            # so a UI never claims a cycle proves anything.
            return TreeNode(node_id, config, via, (), True)
        next_visited = visited_on_path | {key}
        options = applicable_transitions(pda, config)
        children = []
        for t in options:
            if counter[0] > max_nodes:
                truncated_flag[0] = True
                break
            child_config = apply_transition(config, t)
            children.append(expand(child_config, t, depth + 1, next_visited))
        return TreeNode(node_id, config, via, tuple(children), False)

    root_config = start_configuration(pda, w)
    root = expand(root_config, None, 0, frozenset())
    return ComputationTreeResult(root, truncated_flag[0], counter[0])


@dataclass(frozen=True)
class LeafVerdict:
    node_id: int
    configuration: Configuration
    verdict: str  # "accept" | "reject" | "dead_end" | "truncated"


def tree_leaf_verdicts(pda: PDA, tree: TreeNode, mode: str) -> list[LeafVerdict]:
    results: list[LeafVerdict] = []

    def walk(node: TreeNode) -> None:
        if node.children:
            for c in node.children:
                walk(c)
            return
        if node.truncated_here:
            results.append(LeafVerdict(node.node_id, node.configuration, "truncated"))
        elif is_accepting_configuration(pda, node.configuration, mode):
            results.append(LeafVerdict(node.node_id, node.configuration, "accept"))
        elif node.configuration.remaining_input == "":
            results.append(LeafVerdict(node.node_id, node.configuration, "reject"))
        else:
            results.append(LeafVerdict(node.node_id, node.configuration, "dead_end"))

    walk(tree)
    return results


def path_to_node(tree: TreeNode, node_id: int) -> list[TreeNode] | None:
    """The full root-to-node path (for displaying one branch's complete
    history) - depth-first search over the small bounded tree."""
    if tree.node_id == node_id:
        return [tree]
    for c in tree.children:
        sub = path_to_node(c, node_id)
        if sub is not None:
            return [tree] + sub
    return None


@dataclass(frozen=True)
class AcceptanceSearchResult:
    found_accepting_path: bool
    witness_path: tuple[Configuration, ...] | None
    witness_transitions: tuple[PDATransition, ...] | None
    truncated: bool
    nodes_explored: int


def check_acceptance_bounded(pda: PDA, w: str, mode: str, max_nodes: int = 300, max_depth: int = 80) -> AcceptanceSearchResult:
    """Never claims a proof of rejection - if `truncated` is True and no
    accepting path was found, the honest statement is "no accepting path
    found within the explored bound," not "this string is rejected."""
    tree_result = build_computation_tree(pda, w, mode, max_nodes=max_nodes, max_depth=max_depth)
    verdicts = tree_leaf_verdicts(pda, tree_result.root, mode)
    for v in verdicts:
        if v.verdict == "accept":
            path_nodes = path_to_node(tree_result.root, v.node_id)
            configs = tuple(n.configuration for n in path_nodes)
            transitions = tuple(n.via for n in path_nodes[1:])
            return AcceptanceSearchResult(True, configs, transitions, tree_result.truncated, tree_result.nodes_explored)
    return AcceptanceSearchResult(False, None, None, tree_result.truncated, tree_result.nodes_explored)


# ============================================================================
# Independent predicates (never call this module's own PDA engine).
# ============================================================================


def is_even_length_palindrome(w: str) -> bool:
    """L = { u u^R : u in {0,1}* } - the classic 'guess the midpoint'
    language (spec Mission 9.5): unlike a separator-marked mirror
    language, nothing in the string itself signals where the first half
    ends, so a PDA needs a genuine nondeterministic guess."""
    n = len(w)
    if n % 2 != 0:
        return False
    return w == w[::-1]


def is_a_n_b_m_c_n(w: str) -> bool:
    """L = { a^n b^m c^n : n, m >= 0 } - the Arc 9 capstone language:
    fresh (not used earlier in the arc), three-phase finite control, a
    clean stack invariant, and genuinely no nondeterminism required (the
    'b' block, when present, unambiguously signals the phase change; when
    m=0, seeing the first 'c' directly signals it instead)."""
    i = 0
    n = 0
    while i < len(w) and w[i] == "a":
        n += 1
        i += 1
    m = 0
    while i < len(w) and w[i] == "b":
        m += 1
        i += 1
    k = 0
    while i < len(w) and w[i] == "c":
        k += 1
        i += 1
    if i != len(w):
        return False
    return n == k


# ============================================================================
# Reference PDAs
# ============================================================================


def _push_transitions_over_tops(from_state: str, symbol: str, tops: list[str], push_symbol: str, to_state: str | None = None) -> list[PDATransition]:
    to_state = to_state or from_state
    return [PDATransition(from_state, symbol, top, to_state, (top, push_symbol)) for top in tops]


def build_zero_n_one_n_empty_stack() -> PDA:
    """The PRIMARY Arc 9 teaching machine (Mission 9.3/9.4): two states,
    fully deterministic, EMPTY_STACK acceptance - n=0 is accepted for
    free (the start configuration already has only Z0 on the stack), no
    epsilon-acceptance trick needed."""
    q_push, q_pop = "q_push", "q_pop"
    transitions = [
        PDATransition(q_push, "0", "Z0", q_push, ("Z0", "A")),
        PDATransition(q_push, "0", "A", q_push, ("A", "A")),
        PDATransition(q_push, "1", "A", q_pop, ()),
        PDATransition(q_pop, "1", "A", q_pop, ()),
    ]
    return PDA(
        states=[q_push, q_pop], input_alphabet=["0", "1"], stack_alphabet=["A", "Z0"],
        bottom_marker="Z0", start=q_push, accept=set(), transitions=transitions,
        meanings={q_push: "reading 0s, one A pushed per 0", q_pop: "reading 1s, one A popped per 1"},
    )


def build_zero_n_one_n_final_state() -> PDA:
    """A SECOND, deliberately different construction of the SAME language
    under FINAL_STATE acceptance (Mission 9.6's acceptance-mode contrast):
    needs an explicit epsilon transition to a dedicated accept state,
    which also makes this construction genuinely nondeterministic
    (the epsilon-to-accept move competes with continuing to push/pop) -
    an honest, instructive difference from the empty-stack version above."""
    q_push, q_pop, q_accept = "q_push", "q_pop", "q_accept"
    transitions = [
        PDATransition(q_push, "0", "Z0", q_push, ("Z0", "A")),
        PDATransition(q_push, "0", "A", q_push, ("A", "A")),
        PDATransition(q_push, "1", "A", q_pop, ()),
        PDATransition(q_pop, "1", "A", q_pop, ()),
        PDATransition(q_push, None, "Z0", q_accept, ("Z0",)),
        PDATransition(q_pop, None, "Z0", q_accept, ("Z0",)),
    ]
    return PDA(
        states=[q_push, q_pop, q_accept], input_alphabet=["0", "1"], stack_alphabet=["A", "Z0"],
        bottom_marker="Z0", start=q_push, accept={q_accept}, transitions=transitions,
        meanings={q_push: "reading 0s", q_pop: "reading 1s", q_accept: "finished, stack back to just Z0"},
    )


def build_palindrome_npda() -> PDA:
    """L = { u u^R }, the Mission 9.5 signature NPDA: push while reading,
    epsilon-guess the midpoint, then pop-and-match. Genuinely
    nondeterministic - the guess transition is available at every
    configuration during the push phase."""
    q_push, q_pop = "q_push", "q_pop"
    tops = ["Z0", "0", "1"]
    transitions: list[PDATransition] = []
    transitions += _push_transitions_over_tops(q_push, "0", tops, "0")
    transitions += _push_transitions_over_tops(q_push, "1", tops, "1")
    for top in tops:
        transitions.append(PDATransition(q_push, None, top, q_pop, (top,)))  # guess the midpoint
    transitions.append(PDATransition(q_pop, "0", "0", q_pop, ()))
    transitions.append(PDATransition(q_pop, "1", "1", q_pop, ()))
    return PDA(
        states=[q_push, q_pop], input_alphabet=["0", "1"], stack_alphabet=["0", "1", "Z0"],
        bottom_marker="Z0", start=q_push, accept=set(), transitions=transitions,
        meanings={q_push: "storing the (guessed) first half", q_pop: "matching the (guessed) second half"},
    )


def build_abc_capstone_pda() -> PDA:
    """L = { a^n b^m c^n : n, m >= 0 } - the Arc 9 capstone machine:
    three-phase finite control (a-phase, b-phase, c-phase), one clean
    stack invariant ('each A on the stack is one unmatched a still
    awaiting its c'), deterministic (no guessing needed: 'b' signals the
    phase change when m>=1; the first 'c' signals it directly when m=0)."""
    q_a, q_b, q_c = "q_a", "q_b", "q_c"
    tops = ["Z0", "A"]
    transitions: list[PDATransition] = []
    transitions += _push_transitions_over_tops(q_a, "a", tops, "A")
    transitions += [PDATransition(q_a, "b", top, q_b, (top,)) for top in tops]
    transitions += [PDATransition(q_b, "b", top, q_b, (top,)) for top in tops]
    transitions.append(PDATransition(q_a, "c", "A", q_c, ()))  # m=0 case: jump straight to c-phase
    transitions.append(PDATransition(q_b, "c", "A", q_c, ()))
    transitions.append(PDATransition(q_c, "c", "A", q_c, ()))
    return PDA(
        states=[q_a, q_b, q_c], input_alphabet=["a", "b", "c"], stack_alphabet=["A", "Z0"],
        bottom_marker="Z0", start=q_a, accept=set(), transitions=transitions,
        meanings={q_a: "reading a's, one A pushed per a", q_b: "reading b's, stack untouched", q_c: "reading c's, one A popped per c"},
    )


ALL_REFERENCE_PDAS: dict[str, PDA] = {
    "zero_n_one_n_empty_stack": build_zero_n_one_n_empty_stack(),
    "zero_n_one_n_final_state": build_zero_n_one_n_final_state(),
    "palindrome_wwr": build_palindrome_npda(),
    "abc_capstone": build_abc_capstone_pda(),
}

INDEPENDENT_PREDICATES: dict[str, Any] = {
    "zero_n_one_n_empty_stack": None,  # set below, imported lazily to avoid a hard Arc7 import cycle at module load
    "zero_n_one_n_final_state": None,
    "palindrome_wwr": is_even_length_palindrome,
    "abc_capstone": is_a_n_b_m_c_n,
}


def _zero_n_one_n_predicate(w: str) -> bool:
    from components.theory_of_computation.toc_finite_memory_model import zero_n_one_n
    return zero_n_one_n(w)


INDEPENDENT_PREDICATES["zero_n_one_n_empty_stack"] = _zero_n_one_n_predicate
INDEPENDENT_PREDICATES["zero_n_one_n_final_state"] = _zero_n_one_n_predicate

ACCEPTANCE_MODE_OF_REFERENCE: dict[str, str] = {
    "zero_n_one_n_empty_stack": ACCEPT_EMPTY_STACK,
    "zero_n_one_n_final_state": ACCEPT_FINAL_STATE,
    "palindrome_wwr": ACCEPT_EMPTY_STACK,
    "abc_capstone": ACCEPT_EMPTY_STACK,
}


# ============================================================================
# Deliberately broken variants, for the Debugger (Mission 9.3.11) and the
# capstone's "attack the machine" stage - each documents its injected
# defect, mirroring toc_nfa_model.py's own faulty_* precedent.
# ============================================================================


def faulty_pop_instead_of_push() -> PDA:
    """Injected defect: the '0' transition pops instead of pushing."""
    pda = build_zero_n_one_n_empty_stack()
    broken = [
        PDATransition("q_push", "0", "Z0", "q_push", ()) if t.from_state == "q_push" and t.input_symbol == "0" and t.required_top == "Z0"
        else t
        for t in pda.transitions
    ]
    return PDA(pda.states, pda.input_alphabet, pda.stack_alphabet, pda.bottom_marker, pda.start, pda.accept, broken, pda.meanings)


def faulty_wrong_stack_symbol() -> PDA:
    """Injected defect: pushes 'B' instead of 'A' on the first 0, so
    later '1' transitions (which require top 'A') can never fire."""
    pda = build_zero_n_one_n_empty_stack()
    broken = [
        PDATransition("q_push", "0", "Z0", "q_push", ("Z0", "B")) if t.from_state == "q_push" and t.input_symbol == "0" and t.required_top == "Z0"
        else t
        for t in pda.transitions
    ]
    return PDA(pda.states, pda.input_alphabet, pda.stack_alphabet, pda.bottom_marker, pda.start, pda.accept, broken, pda.meanings)


def faulty_no_phase_switch() -> PDA:
    """Injected defect: reading '1' does not switch phase, so '0's
    could still be accepted afterward - allows the malformed order
    "0101" to slip through under a naive count check."""
    pda = build_zero_n_one_n_empty_stack()
    broken = [
        PDATransition("q_push", "1", "A", "q_push", ()) if t.from_state == "q_push" and t.input_symbol == "1"
        else t
        for t in pda.transitions
    ]
    return PDA(pda.states, pda.input_alphabet, pda.stack_alphabet, pda.bottom_marker, pda.start, pda.accept, broken, pda.meanings)
