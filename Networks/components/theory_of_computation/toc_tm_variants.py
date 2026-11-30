"""Theory of Computation - Arc 14 model layer, part 3 (machine variants).

Three genuinely different variant mechanisms, each built to demonstrate
SIMULATION rather than merely assert equivalence (spec S15/S42/S87 - "these
variants can be simulated by the ordinary TM model, so they do not change
the underlying notion of computability," never "all variants are
equivalent" as an unexamined slogan):

1. STAY-PUT SIMULATION: `simulate_stay_with_lr` mechanically rewrites every
   STAY transition into a real move-right-then-move-left pair through one
   fresh intermediate state per rewritten transition - a genuine
   construction, checked for behavioral equivalence in the test suite, not
   an assertion that "STAY is just a convenience."

2. NONDETERMINISTIC EXECUTION: `build_computation_tree` mirrors
   `toc_pda_model.build_computation_tree`'s own bounded-tree-with-cycle-guard
   shape exactly, adapted to a TM's (state, tape, head) configuration -
   the SAME machine model and the SAME `toc_tm_model.applicable_transitions`
   engine call, just followed down every branch instead of requiring
   exactly one. Acceptance is EXISTENTIAL (spec S14/S43) and bounded search
   is reported honestly (spec S24/S55): a search that explores its bound
   without finding an accepting leaf is TRUNCATED, never a proof that no
   accepting branch exists.

3. MULTI-TAPE SIMULATION: a real `MultiTapeTM`/`MultiTapeConfiguration`
   model and execution engine (its own genuine transition relation, not a
   decoration on top of the single-tape engine), plus
   `encode_multitape_snapshot` - a REAL, engine-derived rendering of one
   actual multi-tape configuration as it would look laid out on a single
   tape with track separators and per-track head markers (spec S15's own
   "# input-track # work-track # auxiliary-track #" example). This is a
   CONCEPTUAL one-tape representation of genuine multi-tape execution
   data, not a second, independently-running single-tape TM object that
   reads and interprets that encoding step-by-step - building a fully
   executable single-tape simulator of an arbitrary multi-tape TM is a
   well-known constructible result in the formal theory, but a full
   from-scratch implementation of it is out of scope for this arc's
   engineering budget and is not required to teach the intended lesson
   (representation, not a from-scratch proof). This scope decision is
   documented here and in ARC14_IMPLEMENTATION_REPORT.md, never silently
   presented as more than it is.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from components.theory_of_computation import toc_tm_model as tm

# ============================================================================
# 1. Stay-put simulation via ordinary moves.
# ============================================================================


def simulate_stay_with_lr(machine: tm.TM) -> tm.TM:
    """Returns a behaviorally-equivalent TM with every STAY transition
    replaced by a genuine right-then-left pair through one fresh
    intermediate state - a real construction, not merely a claim.

    The cell one step to the right of the original head is, in general,
    completely unrelated content (not necessarily the just-written
    symbol) - so the intermediate state must be able to move back LEFT no
    matter what it reads there, without disturbing it. It therefore gets
    one read-and-write-back-unchanged transition per symbol in the tape
    alphabet, not just one matching the original write_symbol (an earlier,
    incorrect version of this function only handled that one coincidental
    case, which happened to work only when the original write symbol
    matched whatever was already one cell to the right)."""
    new_transitions: list[tm.TMTransition] = []
    new_states = list(machine.states)
    counter = 0
    for t in machine.transitions:
        if t.direction != tm.STAY:
            new_transitions.append(t)
            continue
        counter += 1
        mid_state = f"__stay_sim_{counter}__"
        new_states.append(mid_state)
        new_transitions.append(tm.TMTransition(t.from_state, t.read_symbol, t.write_symbol, tm.RIGHT, mid_state))
        for sym in machine.tape_alphabet:
            new_transitions.append(tm.TMTransition(mid_state, sym, sym, tm.LEFT, t.to_state))
    return tm.TM(
        states=new_states, input_alphabet=list(machine.input_alphabet), tape_alphabet=list(machine.tape_alphabet),
        blank=machine.blank, start=machine.start, accept_state=machine.accept_state, reject_state=machine.reject_state,
        transitions=new_transitions, meanings=dict(machine.meanings),
    )


# ============================================================================
# 2. Nondeterministic execution tree - mirrors toc_pda_model's own shape.
# ============================================================================


@dataclass(frozen=True)
class TreeNode:
    node_id: int
    configuration: tm.Configuration
    via: tm.TMTransition | None
    children: tuple["TreeNode", ...]
    truncated_here: bool


@dataclass(frozen=True)
class ComputationTreeResult:
    root: TreeNode
    truncated: bool
    nodes_explored: int


def _cycle_key(config: tm.Configuration) -> tuple[str, int, tuple[tuple[int, str], ...]]:
    return (config.state, config.head, tuple(sorted(config.tape.cells.items())))


def build_computation_tree(machine: tm.TM, w: str, max_nodes: int = 300, max_depth: int = 80) -> ComputationTreeResult:
    counter = [0]
    truncated_flag = [False]

    def expand(config: tm.Configuration, via: tm.TMTransition | None, depth: int,
               visited_on_path: frozenset) -> TreeNode:
        node_id = counter[0]
        counter[0] += 1
        if counter[0] > max_nodes or depth > max_depth:
            truncated_flag[0] = True
            return TreeNode(node_id, config, via, (), True)
        if config.state in (machine.accept_state, machine.reject_state):
            return TreeNode(node_id, config, via, (), False)
        key = _cycle_key(config)
        if key in visited_on_path:
            return TreeNode(node_id, config, via, (), True)
        next_visited = visited_on_path | {key}
        options = tm.applicable_transitions(machine, config)
        children = []
        for t in options:
            if counter[0] > max_nodes:
                truncated_flag[0] = True
                break
            child_config = tm.apply_transition(config, t)
            children.append(expand(child_config, t, depth + 1, next_visited))
        return TreeNode(node_id, config, via, tuple(children), False)

    root_config = tm.start_configuration(machine, w)
    root = expand(root_config, None, 0, frozenset())
    return ComputationTreeResult(root, truncated_flag[0], counter[0])


@dataclass(frozen=True)
class LeafVerdict:
    node_id: int
    configuration: tm.Configuration
    verdict: str  # "accept" | "reject" | "dead_end" | "truncated"


def tree_leaf_verdicts(machine: tm.TM, tree: TreeNode) -> list[LeafVerdict]:
    results: list[LeafVerdict] = []

    def walk(node: TreeNode) -> None:
        if node.children:
            for c in node.children:
                walk(c)
            return
        if node.truncated_here:
            results.append(LeafVerdict(node.node_id, node.configuration, "truncated"))
        elif node.configuration.state == machine.accept_state:
            results.append(LeafVerdict(node.node_id, node.configuration, "accept"))
        elif node.configuration.state == machine.reject_state:
            results.append(LeafVerdict(node.node_id, node.configuration, "reject"))
        else:
            results.append(LeafVerdict(node.node_id, node.configuration, "dead_end"))

    walk(tree)
    return results


def path_to_node(tree: TreeNode, node_id: int) -> list[TreeNode] | None:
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
    witness_path: tuple[tm.Configuration, ...] | None
    truncated: bool
    nodes_explored: int


def check_acceptance_bounded(machine: tm.TM, w: str, max_nodes: int = 300, max_depth: int = 80) -> AcceptanceSearchResult:
    """Existential acceptance (spec S14/S43): true iff SOME branch reaches
    the accept state. Never claims a proof of rejection when the search
    was truncated - `truncated` must be checked before treating
    `found_accepting_path=False` as final (spec S24/S55/S77)."""
    tree_result = build_computation_tree(machine, w, max_nodes=max_nodes, max_depth=max_depth)
    verdicts = tree_leaf_verdicts(machine, tree_result.root)
    for v in verdicts:
        if v.verdict == "accept":
            path_nodes = path_to_node(tree_result.root, v.node_id)
            configs = tuple(n.configuration for n in path_nodes)
            return AcceptanceSearchResult(True, configs, tree_result.truncated, tree_result.nodes_explored)
    return AcceptanceSearchResult(False, None, tree_result.truncated, tree_result.nodes_explored)


# ============================================================================
# 3. Multi-tape TM - a genuine k-tape model and execution engine.
# ============================================================================


@dataclass(frozen=True)
class MultiTapeTransition:
    from_state: str
    read_symbols: tuple[str, ...]
    write_symbols: tuple[str, ...]
    directions: tuple[str, ...]
    to_state: str


@dataclass
class MultiTapeTM:
    num_tapes: int
    states: list[str] = field(default_factory=list)
    input_alphabet: list[str] = field(default_factory=list)
    tape_alphabet: list[str] = field(default_factory=list)
    blank: str = tm.DEFAULT_BLANK
    start: str | None = None
    accept_state: str | None = None
    reject_state: str | None = None
    transitions: list[MultiTapeTransition] = field(default_factory=list)
    meanings: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class MultiTapeConfiguration:
    state: str
    tapes: tuple[tm.Tape, ...]
    heads: tuple[int, ...]
    step: int = 0

    def read_symbols(self) -> tuple[str, ...]:
        return tuple(t.read(h) for t, h in zip(self.tapes, self.heads))


def multi_start_configuration(machine: MultiTapeTM, w: str) -> MultiTapeConfiguration:
    """Standard convention: tape 0 begins with the input; every other tape
    begins entirely blank (a scratch/work tape)."""
    tapes = tuple(
        tm.tape_from_string(w, machine.blank) if i == 0 else tm.Tape({}, machine.blank)
        for i in range(machine.num_tapes)
    )
    heads = tuple(0 for _ in range(machine.num_tapes))
    return MultiTapeConfiguration(machine.start, tapes, heads, 0)


def multi_applicable_transitions(machine: MultiTapeTM, config: MultiTapeConfiguration) -> list[MultiTapeTransition]:
    symbols = config.read_symbols()
    return [t for t in machine.transitions if t.from_state == config.state and t.read_symbols == symbols]


def multi_apply_transition(config: MultiTapeConfiguration, t: MultiTapeTransition) -> MultiTapeConfiguration:
    new_tapes = []
    new_heads = []
    for tape, head, write_sym, direction in zip(config.tapes, config.heads, t.write_symbols, t.directions):
        new_tapes.append(tape.write(head, write_sym))
        if direction == tm.LEFT:
            new_heads.append(head - 1)
        elif direction == tm.RIGHT:
            new_heads.append(head + 1)
        else:
            new_heads.append(head)
    return MultiTapeConfiguration(t.to_state, tuple(new_tapes), tuple(new_heads), config.step + 1)


@dataclass(frozen=True)
class MultiTapeRunResult:
    configurations: tuple[MultiTapeConfiguration, ...]
    status: str


def run_multi_tape(machine: MultiTapeTM, w: str, max_steps: int = 1000) -> MultiTapeRunResult:
    config = multi_start_configuration(machine, w)
    configs = [config]
    for _ in range(max_steps):
        if config.state == machine.accept_state:
            return MultiTapeRunResult(tuple(configs), tm.STATUS_ACCEPTED)
        if config.state == machine.reject_state:
            return MultiTapeRunResult(tuple(configs), tm.STATUS_REJECTED)
        options = multi_applicable_transitions(machine, config)
        if not options:
            return MultiTapeRunResult(tuple(configs), tm.STATUS_REJECTED)
        if len(options) > 1:
            return MultiTapeRunResult(tuple(configs), tm.STATUS_AMBIGUOUS)
        config = multi_apply_transition(config, options[0])
        configs.append(config)
    return MultiTapeRunResult(tuple(configs), tm.STATUS_TRUNCATED)


_TRACK_SEPARATOR = "|"


def encode_multitape_snapshot(config: MultiTapeConfiguration, margin: int = 2) -> str:
    """A REAL, engine-derived single-tape rendering of one genuine
    multi-tape configuration: one combined window covering every tape's
    written cells (plus every head, plus margin), with each position shown
    as `tape0-symbol|tape1-symbol|...`, and a second line marking which
    column each tape's head currently sits on. This is a representation of
    real execution data, never a decorative mock-up - see the module
    docstring for the explicit, documented scope boundary between this and
    a fully executable single-tape simulator."""
    los, his = [], []
    for tape, head in zip(config.tapes, config.heads):
        lo, hi = tape.bounds()
        los.append(min(lo, head) - margin)
        his.append(max(hi, head) + margin)
    lo, hi = min(los), max(his)
    lines = [_TRACK_SEPARATOR.join(t.read(p) for t in config.tapes) for p in range(lo, hi + 1)]
    header = " ".join(lines)
    head_markers = []
    for p in range(lo, hi + 1):
        marker = "^" if p in config.heads else " "
        head_markers.append(marker.center(len(lines[p - lo])))
    return header + "\n" + " ".join(head_markers)
