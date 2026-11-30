"""Arc 10's derivation/generation/parse-tree engine, operating over
`toc_cfg_model.Grammar`. Pure model layer - no Streamlit here, mirroring
`toc_pda_model.py`'s discipline.

Central correctness guardrail (spec, non-negotiable): two different
rule-choice sequences, a leftmost-vs-rightmost derivation, or any other
difference in DERIVATION ORDER producing the SAME parse tree are NEVER
evidence of ambiguity. Ambiguity requires the SAME STRING with TWO
STRUCTURALLY DISTINCT parse trees. `canonical_tree_key` intentionally
ignores derivation order/production-object-identity/node ids entirely -
it only reflects tree SHAPE - so `find_ambiguity` cannot mistake order
for structure.

Bounded-search honesty guardrail (spec, non-negotiable): every bounded
search returns one of exactly three `SearchStatus` values. A
NOT_FOUND_WITHIN_BOUND result is never reported as proof of
non-membership, and a TRUNCATED result is never reported as if the
search had been exhaustive.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum

from components.theory_of_computation.toc_cfg_model import (
    Grammar,
    GrammarSymbol,
    GrammarValidationError,
    Production,
    SententialForm,
)


class SearchStatus(Enum):
    FOUND = "FOUND"
    NOT_FOUND_WITHIN_BOUND = "NOT_FOUND_WITHIN_BOUND"
    TRUNCATED = "TRUNCATED"


# --- One-step rewrite (spec: (form, chosen occurrence, chosen production) -> new form) ---


@dataclass(frozen=True)
class DerivationStep:
    previous_form: SententialForm
    expanded_index: int
    production: Production
    new_form: SententialForm


@dataclass(frozen=True)
class DerivationTrace:
    start_form: SententialForm
    steps: tuple[DerivationStep, ...]

    def final_form(self) -> SententialForm:
        return self.steps[-1].new_form if self.steps else self.start_form


def enumerate_applicable(grammar: Grammar, form: SententialForm) -> tuple[tuple[int, Production], ...]:
    """Every (position, production) pair applicable to `form`, in
    canonical order: ascending position, then declared production order
    at that position's nonterminal."""
    result: list[tuple[int, Production]] = []
    for i, sym in enumerate(form):
        if grammar.is_nonterminal(sym):
            for prod in grammar.productions_for(sym):
                result.append((i, prod))
    return tuple(result)


def apply_step(grammar: Grammar, form: SententialForm, index: int, production: Production) -> DerivationStep:
    if not (0 <= index < len(form)):
        raise GrammarValidationError(f"Position {index} is out of range for a form of length {len(form)}.")
    symbol = form[index]
    if not grammar.is_nonterminal(symbol):
        raise GrammarValidationError(
            f"Symbol '{symbol}' at position {index} is not a nonterminal - only a nonterminal occurrence can be expanded."
        )
    if production.lhs != symbol:
        raise GrammarValidationError(f"Production '{production.text()}' does not apply to '{symbol}' at position {index}.")
    if production not in grammar.productions:
        raise GrammarValidationError(f"Production '{production.text()}' is not part of this grammar.")
    new_form = form[:index] + production.rhs + form[index + 1 :]
    return DerivationStep(previous_form=form, expanded_index=index, production=production, new_form=new_form)


def leftmost_index(grammar: Grammar, form: SententialForm) -> int | None:
    for i, sym in enumerate(form):
        if grammar.is_nonterminal(sym):
            return i
    return None


def rightmost_index(grammar: Grammar, form: SententialForm) -> int | None:
    for i in range(len(form) - 1, -1, -1):
        if grammar.is_nonterminal(form[i]):
            return i
    return None


def derive_leftmost(grammar: Grammar, production_choices: list[Production]) -> DerivationTrace:
    """Replay `production_choices`, always expanding the LEFTMOST
    nonterminal occurrence."""
    return _derive_by_strategy(grammar, production_choices, leftmost_index)


def derive_rightmost(grammar: Grammar, production_choices: list[Production]) -> DerivationTrace:
    """Replay `production_choices`, always expanding the RIGHTMOST
    nonterminal occurrence."""
    return _derive_by_strategy(grammar, production_choices, rightmost_index)


def _derive_by_strategy(grammar, production_choices, index_fn) -> DerivationTrace:
    start_form = (grammar.start,)
    form = start_form
    steps: list[DerivationStep] = []
    for prod in production_choices:
        idx = index_fn(grammar, form)
        if idx is None:
            raise GrammarValidationError("The derivation is already complete - no nonterminal remains to expand.")
        step = apply_step(grammar, form, idx, prod)
        steps.append(step)
        form = step.new_form
    return DerivationTrace(start_form=start_form, steps=tuple(steps))


def derive_at_positions(grammar: Grammar, choices: list[tuple[int, Production]]) -> DerivationTrace:
    """General-order derivation: `choices` is an explicit (position,
    production) sequence, letting a caller expand nonterminals in ANY
    order - used to demonstrate that different orders on the same
    underlying structural choices build the identical parse tree."""
    start_form = (grammar.start,)
    form = start_form
    steps: list[DerivationStep] = []
    for idx, prod in choices:
        step = apply_step(grammar, form, idx, prod)
        steps.append(step)
        form = step.new_form
    return DerivationTrace(start_form=start_form, steps=tuple(steps))


def is_complete(grammar: Grammar, form: SententialForm) -> bool:
    return grammar.is_completed_form(form)


# --- Parse trees (spec: ParseNode(symbol, production_used, children)) ------


@dataclass(frozen=True)
class ParseNode:
    node_id: str
    symbol: GrammarSymbol
    is_terminal: bool
    is_epsilon_leaf: bool
    production_used: Production | None
    children: tuple["ParseNode", ...]


@dataclass(frozen=True)
class ParseTree:
    root: ParseNode


def _leaves(node: ParseNode) -> list[ParseNode]:
    if not node.children:
        return [node]
    out: list[ParseNode] = []
    for c in node.children:
        out.extend(_leaves(c))
    return out


def parse_tree_yield(tree: ParseTree) -> str:
    """Left-to-right traversal of terminal leaves, joined - epsilon leaves
    contribute nothing (they are real tree nodes, but produce no symbol)."""
    return "".join(leaf.symbol for leaf in _leaves(tree.root) if not leaf.is_epsilon_leaf)


def count_nodes(tree: ParseTree) -> int:
    def rec(node: ParseNode) -> int:
        return 1 + sum(rec(c) for c in node.children)
    return rec(tree.root)


def tree_depth(tree: ParseTree) -> int:
    def rec(node: ParseNode) -> int:
        return 1 + max((rec(c) for c in node.children), default=0)
    return rec(tree.root)


def build_parse_tree(grammar: Grammar, trace: DerivationTrace) -> ParseTree:
    """Build the parse tree that `trace` produces. Works for ANY
    derivation order (leftmost, rightmost, or arbitrary positions) - the
    resulting tree depends only on WHICH productions were applied at
    WHICH structural positions, never on the order they were applied in.
    Raises if the trace is incomplete (a real nonterminal leaf remains) or
    a step's recorded position/production is inconsistent."""
    root = {
        "node_id": "0", "symbol": grammar.start, "is_terminal": grammar.is_terminal(grammar.start),
        "is_epsilon_leaf": False, "production_used": None, "children": [],
    }
    frontier = [root]
    for step in trace.steps:
        if not (0 <= step.expanded_index < len(frontier)):
            raise GrammarValidationError(f"Derivation step position {step.expanded_index} is out of range.")
        node = frontier[step.expanded_index]
        if node["is_terminal"] or node["symbol"] != step.production.lhs:
            raise GrammarValidationError(
                f"Production '{step.production.text()}' does not apply at position {step.expanded_index} "
                f"(found '{node['symbol']}')."
            )
        if step.production.is_epsilon():
            # An epsilon production contributes ZERO symbols to the real
            # sentential form (rhs == ()), so the FRONTIER must shrink by
            # one slot here too - exactly like the form itself does - or
            # `expanded_index` values computed against the true sentential
            # form (by leftmost_index/rightmost_index/apply_step) would
            # silently misalign against this frontier after any epsilon
            # step earlier in the trace. The epsilon leaf is still added
            # as a genuine DISPLAY child (spec: an explicit 'ε' leaf, never
            # an invisible node) - it is simply not reinserted into the
            # frontier used for future index lookups.
            epsilon_leaf = {
                "node_id": f"{node['node_id']}.0", "symbol": "ε", "is_terminal": True,
                "is_epsilon_leaf": True, "production_used": None, "children": [],
            }
            node["children"] = [epsilon_leaf]
            frontier_insert: list[dict] = []
        else:
            new_nodes = [
                {
                    "node_id": f"{node['node_id']}.{i}", "symbol": sym, "is_terminal": grammar.is_terminal(sym),
                    "is_epsilon_leaf": False, "production_used": None, "children": [],
                }
                for i, sym in enumerate(step.production.rhs)
            ]
            node["children"] = new_nodes
            frontier_insert = new_nodes
        node["production_used"] = step.production
        frontier = frontier[: step.expanded_index] + frontier_insert + frontier[step.expanded_index + 1 :]

    def freeze(n: dict) -> ParseNode:
        return ParseNode(
            node_id=n["node_id"], symbol=n["symbol"], is_terminal=n["is_terminal"],
            is_epsilon_leaf=n["is_epsilon_leaf"], production_used=n["production_used"],
            children=tuple(freeze(c) for c in n["children"]),
        )

    tree = ParseTree(root=freeze(root))
    incomplete_leaves = [leaf for leaf in _leaves(tree.root) if not leaf.is_terminal]
    if incomplete_leaves:
        raise GrammarValidationError(
            f"Cannot build a completed parse tree - {len(incomplete_leaves)} nonterminal leaf/leaves "
            "remain unexpanded (the derivation is not yet complete)."
        )
    return tree


def canonical_tree_key(node: ParseNode) -> tuple:
    """A tree's SHAPE, and nothing else - no node ids, no production
    identity beyond what its (lhs, children symbols) already implies, no
    derivation order. Two trees compare equal under this key iff they are
    the same tree structurally."""
    if not node.children:
        return ("ε",) if node.is_epsilon_leaf else (node.symbol,)
    return (node.symbol, tuple(canonical_tree_key(c) for c in node.children))


def trees_structurally_equal(a: ParseTree, b: ParseTree) -> bool:
    return canonical_tree_key(a.root) == canonical_tree_key(b.root)


# --- Bounded generation (never recurses forever; honest truncation) --------


@dataclass(frozen=True)
class GenerationResult:
    strings: tuple[str, ...]
    truncated: bool
    explored_count: int


def generate_bounded(grammar: Grammar, max_depth: int = 8, max_states: int = 4000, max_results: int = 30) -> GenerationResult:
    """Every string derivable within `max_depth` leftmost-derivation
    steps, capped at `max_results` distinct strings and `max_states`
    explored frontier states - protects against both epsilon-recursive
    self-loops (S -> S | ε) and branching-factor explosions (S -> SS | ε)
    hanging the app. Restricting exploration to the LEFTMOST nonterminal
    is sound and complete for reachability: every derivable string has at
    least one leftmost derivation, so no derivable string is missed by
    this restriction - only the (irrelevant, for generation) derivation
    ORDER is fixed, not which strings are reachable."""
    results: list[str] = []
    seen_strings: set[str] = set()
    seen_forms: set[SententialForm] = set()
    truncated = False
    explored = 0

    queue: deque[tuple[SententialForm, int]] = deque([((grammar.start,), 0)])
    seen_forms.add((grammar.start,))

    while queue:
        if len(results) >= max_results:
            truncated = True
            break
        if explored >= max_states:
            truncated = True
            break
        form, depth = queue.popleft()
        explored += 1

        idx = leftmost_index(grammar, form)
        if idx is None:
            s = "".join(form)
            if s not in seen_strings:
                seen_strings.add(s)
                results.append(s)
            continue

        if depth >= max_depth:
            truncated = True
            continue

        for prod in grammar.productions_for(form[idx]):
            new_form = form[:idx] + prod.rhs + form[idx + 1 :]
            if new_form in seen_forms:
                continue  # dedup guards epsilon self-loops (S -> S) from looping forever
            seen_forms.add(new_form)
            queue.append((new_form, depth + 1))

    return GenerationResult(strings=tuple(results), truncated=truncated, explored_count=explored)


# --- Bounded derive-to-target search (FOUND / NOT_FOUND_WITHIN_BOUND / TRUNCATED) ---


@dataclass(frozen=True)
class DerivationSearchResult:
    status: SearchStatus
    trace: DerivationTrace | None
    explored_count: int


def derive_to_target_bounded(
    grammar: Grammar, target: SententialForm, max_depth: int = 14, max_states: int = 6000
) -> DerivationSearchResult:
    """Bounded leftmost-derivation search for a single derivation whose
    final form equals `target`. NEVER interpret NOT_FOUND_WITHIN_BOUND as
    proof `target` is not in the language - it only means no derivation
    reaching it was found within this bound."""
    target_str = "".join(target)
    start_form: SententialForm = (grammar.start,)
    # queue element: (form, depth, steps-so-far)
    queue: deque[tuple[SententialForm, int, tuple[DerivationStep, ...]]] = deque([(start_form, 0, ())])
    seen: set[SententialForm] = {start_form}
    explored = 0
    truncated = False

    while queue:
        if explored >= max_states:
            truncated = True
            break
        form, depth, steps = queue.popleft()
        explored += 1

        idx = leftmost_index(grammar, form)
        if idx is None:
            if "".join(form) == target_str:
                return DerivationSearchResult(
                    status=SearchStatus.FOUND,
                    trace=DerivationTrace(start_form=start_form, steps=steps),
                    explored_count=explored,
                )
            continue

        # prune: the fixed terminal prefix (symbols before the leftmost nonterminal)
        # must still be consistent with target's corresponding prefix
        fixed_prefix = "".join(form[:idx])
        if not target_str.startswith(fixed_prefix):
            continue

        # prune: only an epsilon production can ever shrink the form (by exactly
        # 1 symbol per step); with (max_depth - depth) steps left, the shortest
        # length still reachable is len(form) - (max_depth - depth). If even that
        # best case can't shrink down to len(target), no path from here can ever
        # reach it - this is what actually stops an unboundedly right-recursive
        # sibling nonterminal (e.g. S -> AB with B -> bB | b) from being explored
        # all the way out to max_depth before being ruled out.
        if len(form) - (max_depth - depth) > len(target):
            continue

        if depth >= max_depth:
            truncated = True
            continue

        for prod in grammar.productions_for(form[idx]):
            new_form = form[:idx] + prod.rhs + form[idx + 1 :]
            if new_form in seen:
                continue
            seen.add(new_form)
            step = DerivationStep(previous_form=form, expanded_index=idx, production=prod, new_form=new_form)
            queue.append((new_form, depth + 1, steps + (step,)))

    status = SearchStatus.TRUNCATED if truncated else SearchStatus.NOT_FOUND_WITHIN_BOUND
    return DerivationSearchResult(status=status, trace=None, explored_count=explored)


def derive_to_target_bounded_rightmost(
    grammar: Grammar, target: SententialForm, max_depth: int = 14, max_states: int = 6000
) -> DerivationSearchResult:
    """The RIGHTMOST-derivation mirror of `derive_to_target_bounded` - used
    to engine-generate a genuine rightmost derivation for a target string
    (mission 10.5's comparator needs a real, non-hardcoded rightmost
    sequence, not just a leftmost one). Pruning here checks the fixed
    terminal SUFFIX (symbols after the rightmost nonterminal), the mirror
    image of the leftmost version's fixed-prefix check."""
    target_str = "".join(target)
    start_form: SententialForm = (grammar.start,)
    queue: deque[tuple[SententialForm, int, tuple[DerivationStep, ...]]] = deque([(start_form, 0, ())])
    seen: set[SententialForm] = {start_form}
    explored = 0
    truncated = False

    while queue:
        if explored >= max_states:
            truncated = True
            break
        form, depth, steps = queue.popleft()
        explored += 1

        idx = rightmost_index(grammar, form)
        if idx is None:
            if "".join(form) == target_str:
                return DerivationSearchResult(
                    status=SearchStatus.FOUND,
                    trace=DerivationTrace(start_form=start_form, steps=steps),
                    explored_count=explored,
                )
            continue

        fixed_suffix = "".join(form[idx + 1 :])
        if not target_str.endswith(fixed_suffix):
            continue

        # see derive_to_target_bounded's identical prune for the full explanation:
        # only epsilon can shrink the form, by at most 1 symbol per remaining step.
        if len(form) - (max_depth - depth) > len(target):
            continue

        if depth >= max_depth:
            truncated = True
            continue

        for prod in grammar.productions_for(form[idx]):
            new_form = form[:idx] + prod.rhs + form[idx + 1 :]
            if new_form in seen:
                continue
            seen.add(new_form)
            step = DerivationStep(previous_form=form, expanded_index=idx, production=prod, new_form=new_form)
            queue.append((new_form, depth + 1, steps + (step,)))

    status = SearchStatus.TRUNCATED if truncated else SearchStatus.NOT_FOUND_WITHIN_BOUND
    return DerivationSearchResult(status=status, trace=None, explored_count=explored)


def enumerate_derivations_to_target(
    grammar: Grammar, target: SententialForm, max_depth: int = 14, max_states: int = 6000, max_results: int = 25
) -> tuple[SearchStatus, tuple[DerivationTrace, ...], int]:
    """Bounded search for MULTIPLE distinct leftmost derivations reaching
    `target` (not just the first). For a fixed grammar, distinct leftmost
    derivations of a string are in 1-1 correspondence with its distinct
    parse trees, so this is what genuine ambiguity detection is built on
    top of. Returns (status, traces_found, explored_count)."""
    target_str = "".join(target)
    start_form: SententialForm = (grammar.start,)
    queue: deque[tuple[SententialForm, int, tuple[DerivationStep, ...]]] = deque([(start_form, 0, ())])
    explored = 0
    truncated = False
    found: list[DerivationTrace] = []

    while queue:
        if len(found) >= max_results:
            truncated = True
            break
        if explored >= max_states:
            truncated = True
            break
        form, depth, steps = queue.popleft()
        explored += 1

        idx = leftmost_index(grammar, form)
        if idx is None:
            if "".join(form) == target_str:
                found.append(DerivationTrace(start_form=start_form, steps=steps))
            continue

        fixed_prefix = "".join(form[:idx])
        if not target_str.startswith(fixed_prefix):
            continue

        if len(form) - (max_depth - depth) > len(target):
            continue

        if depth >= max_depth:
            truncated = True
            continue

        for prod in grammar.productions_for(form[idx]):
            new_form = form[:idx] + prod.rhs + form[idx + 1 :]
            # NOTE: unlike generate_bounded/derive_to_target_bounded, do NOT dedup
            # visited forms here - two different derivations may legitimately pass
            # through the same intermediate sentential form on their way to
            # structurally different trees (e.g. E+E*E via different expansion
            # choices), and collapsing them would silently hide real ambiguity.
            step = DerivationStep(previous_form=form, expanded_index=idx, production=prod, new_form=new_form)
            queue.append((new_form, depth + 1, steps + (step,)))

    status = SearchStatus.FOUND if found else (SearchStatus.TRUNCATED if truncated else SearchStatus.NOT_FOUND_WITHIN_BOUND)
    return status, tuple(found), explored


# --- Ambiguity: distinct CANONICAL TREE STRUCTURES only, never derivation traces ---


@dataclass(frozen=True)
class AmbiguityResult:
    target: str
    search_status: SearchStatus
    explored_count: int
    distinct_trees: tuple[ParseTree, ...]  # one representative tree per distinct canonical structure
    total_derivations_examined: int

    @property
    def is_ambiguous(self) -> bool:
        return len(self.distinct_trees) >= 2


def find_ambiguity(
    grammar: Grammar, target: SententialForm, max_depth: int = 14, max_states: int = 6000, max_results: int = 25
) -> AmbiguityResult:
    """Procedure (spec, non-negotiable order): derive candidates -> build
    actual parse trees -> canonicalize -> deduplicate identical structures
    -> compare distinct structures -> report ambiguity ONLY when >=2
    distinct structures exist. A positive result (>=2 distinct trees) is
    a genuine structural proof of ambiguity regardless of truncation - the
    trees demonstrably exist. A search that is TRUNCATED or
    NOT_FOUND_WITHIN_BOUND with fewer than 2 distinct trees found is
    evidence only, never proof of unambiguity."""
    status, traces, explored = enumerate_derivations_to_target(grammar, target, max_depth, max_states, max_results)
    trees = [build_parse_tree(grammar, t) for t in traces]
    distinct: list[ParseTree] = []
    seen_keys: set[tuple] = set()
    for tree in trees:
        key = canonical_tree_key(tree.root)
        if key not in seen_keys:
            seen_keys.add(key)
            distinct.append(tree)
    return AmbiguityResult(
        target="".join(target), search_status=status, explored_count=explored,
        distinct_trees=tuple(distinct), total_derivations_examined=len(traces),
    )


# --- Overgeneration / undergeneration evidence (never proof of equivalence) ---


def generates_string(grammar: Grammar, target: SententialForm, max_depth: int = 14, max_states: int = 6000) -> DerivationSearchResult:
    return derive_to_target_bounded(grammar, target, max_depth, max_states)


@dataclass(frozen=True)
class ConstructionEvidence:
    undergeneration: tuple[str, ...]  # positive examples NOT found within bound (grammar may be missing rules)
    overgeneration: tuple[str, ...]   # negative examples FOUND within bound (grammar accepts strings it should not)
    inconclusive_positive: tuple[str, ...]  # positive examples whose search was TRUNCATED (neither confirmed nor refuted)
    inconclusive_negative: tuple[str, ...]  # negative examples whose search was TRUNCATED


def evaluate_examples(
    grammar: Grammar,
    positive_examples: list[SententialForm],
    negative_examples: list[SententialForm],
    max_depth: int = 14,
    max_states: int = 6000,
) -> ConstructionEvidence:
    """Evidence, not proof (spec: passing a finite test set never proves
    language equality). Each example's search status is kept honest -
    TRUNCATED examples are reported separately, never silently folded
    into either the pass or fail bucket."""
    undergeneration: list[str] = []
    inconclusive_positive: list[str] = []
    for ex in positive_examples:
        result = generates_string(grammar, ex, max_depth, max_states)
        if result.status == SearchStatus.NOT_FOUND_WITHIN_BOUND:
            undergeneration.append("".join(ex))
        elif result.status == SearchStatus.TRUNCATED:
            inconclusive_positive.append("".join(ex))

    overgeneration: list[str] = []
    inconclusive_negative: list[str] = []
    for ex in negative_examples:
        result = generates_string(grammar, ex, max_depth, max_states)
        if result.status == SearchStatus.FOUND:
            overgeneration.append("".join(ex))
        elif result.status == SearchStatus.TRUNCATED:
            inconclusive_negative.append("".join(ex))

    return ConstructionEvidence(
        undergeneration=tuple(undergeneration), overgeneration=tuple(overgeneration),
        inconclusive_positive=tuple(inconclusive_positive), inconclusive_negative=tuple(inconclusive_negative),
    )
