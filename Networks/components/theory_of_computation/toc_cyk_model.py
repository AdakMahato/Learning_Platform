"""Arc 11's CYK (Cocke-Younger-Kasami) engine ("The Grammar Computation
Engine" / "Fill the Table, Find the Structure"), operating over Arc 10's
`toc_cfg_model.Grammar` and reusing Arc 10's `toc_cfg_engine.ParseNode`/
`ParseTree` for parse reconstruction - the SAME parse-tree object Arc 10
introduced, never a second representation.

Central formal statement (spec section 19, one of the most important
sentences in this arc - never let a learner leave believing a cell
merely "contains a substring"):

    A CYK cell for span [start, end) represents the SET OF NONTERMINALS
    that can derive EXACTLY the substring input[start:end].

Indexing convention (spec section 22, chosen once, used consistently):
    Half-open intervals [start, end), 0-indexed, matching Python's own
    slicing convention exactly - `input_symbols[start:end]` always spells
    out the cell's substring. This sidesteps off-by-one ambiguity by
    construction rather than by discipline.

CYK requires the grammar already be in this arc's CNF convention (see
`toc_cfg_transform.is_cnf`) - `run_cyk` validates this explicitly and
refuses to silently normalize an unsupported grammar (spec section 49):
the whole educational point is that CYK's supported structural
assumptions matter.

Empty-string handling (spec section 50): CYK's table has NO cell for the
empty string (there is no span [0,0) worth filling). Empty-string
membership is decided separately, directly, by checking whether the
start symbol has its own explicit epsilon production - the same CNF
convention that permits only the start symbol to carry one.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation.toc_cfg_engine import ParseNode, ParseTree
from components.theory_of_computation.toc_cfg_model import Grammar, GrammarSymbol, GrammarValidationError, Production
from components.theory_of_computation.toc_cfg_transform import is_cnf


@dataclass(frozen=True)
class Witness:
    """Why a nonterminal belongs in a cell. A terminal witness (from
    A -> a) has `split_position is None`; a binary witness (from
    A -> BC) records the split point and the two child cells' spans."""
    resulting_nonterminal: GrammarSymbol
    production: Production
    split_position: int | None
    left_child: tuple[int, int] | None
    right_child: tuple[int, int] | None


@dataclass(frozen=True)
class CYKCell:
    start: int  # inclusive
    end: int    # exclusive - substring is input_symbols[start:end]
    nonterminals: frozenset[GrammarSymbol]
    witnesses: dict[GrammarSymbol, tuple[Witness, ...]]  # every witness justifying each nonterminal - never just one, so multiple parses stay reconstructible


@dataclass(frozen=True)
class CYKTable:
    grammar: Grammar
    input_symbols: tuple[GrammarSymbol, ...]
    cells: dict[tuple[int, int], CYKCell]

    def cell(self, start: int, end: int) -> CYKCell | None:
        return self.cells.get((start, end))

    def accepts(self) -> bool:
        n = len(self.input_symbols)
        if n == 0:
            return False  # empty-string membership is decided separately - see `accepts_empty_string`
        full = self.cell(0, n)
        return full is not None and self.grammar.start in full.nonterminals


def accepts_empty_string(grammar: Grammar) -> bool:
    """Whether epsilon is in the language, per this arc's CNF convention:
    the start symbol has a direct epsilon production. Never confuse the
    empty string "" with the display sentinel "ε" (spec section 50)."""
    return any(p.lhs == grammar.start and p.is_epsilon() for p in grammar.productions)


def run_cyk(grammar: Grammar, input_symbols: tuple[GrammarSymbol, ...]) -> tuple[CYKTable | None, list[str]]:
    """The classical CYK algorithm, operating on ANY grammar that
    satisfies this course's CNF convention - never a hardcoded lookup
    table for course examples. Returns (table_or_None, error_messages);
    a non-empty error list means the grammar or input was rejected
    BEFORE any cell was computed (spec section 49's clean-rejection
    requirement), not that the string is not in the language."""
    cnf_ok, violations = is_cnf(grammar)
    if not cnf_ok:
        return None, [f"Grammar is not in the CNF form CYK requires: {v}" for v in violations]

    unknown = sorted({s for s in input_symbols if not grammar.is_terminal(s)})
    if unknown:
        return None, [f"Input symbol '{s}' is not a declared terminal of this grammar." for s in unknown]

    n = len(input_symbols)
    cells: dict[tuple[int, int], CYKCell] = {}
    if n == 0:
        return CYKTable(grammar=grammar, input_symbols=input_symbols, cells={}), []

    for i in range(n):
        a = input_symbols[i]
        witnesses: dict[GrammarSymbol, list[Witness]] = {}
        for p in grammar.productions:
            if len(p.rhs) == 1 and p.rhs[0] == a:
                witnesses.setdefault(p.lhs, []).append(
                    Witness(resulting_nonterminal=p.lhs, production=p, split_position=None, left_child=None, right_child=None)
                )
        cells[(i, i + 1)] = CYKCell(
            start=i, end=i + 1, nonterminals=frozenset(witnesses.keys()),
            witnesses={k: tuple(v) for k, v in witnesses.items()},
        )

    for length in range(2, n + 1):
        for start in range(0, n - length + 1):
            end = start + length
            witnesses: dict[GrammarSymbol, list[Witness]] = {}
            for split in range(start + 1, end):
                left = cells[(start, split)]
                right = cells[(split, end)]
                if not left.nonterminals or not right.nonterminals:
                    continue
                for p in grammar.productions:
                    if len(p.rhs) != 2:
                        continue
                    b, c = p.rhs
                    if b in left.nonterminals and c in right.nonterminals:
                        witnesses.setdefault(p.lhs, []).append(
                            Witness(resulting_nonterminal=p.lhs, production=p, split_position=split,
                                     left_child=(start, split), right_child=(split, end))
                        )
            cells[(start, end)] = CYKCell(
                start=start, end=end, nonterminals=frozenset(witnesses.keys()),
                witnesses={k: tuple(v) for k, v in witnesses.items()},
            )

    return CYKTable(grammar=grammar, input_symbols=input_symbols, cells=cells), []


# ============================================================
# Parse-tree reconstruction (spec section 27) - reuses Arc 10's
# ParseNode/ParseTree, never a second tree representation.
# ============================================================


def _reconstruct_node(table: CYKTable, start: int, end: int, nonterminal: GrammarSymbol, node_id: str, witness_index: int = 0) -> ParseNode:
    cell = table.cell(start, end)
    if cell is None:
        raise GrammarValidationError(f"No cell for span ({start}, {end}) - cannot reconstruct.")
    witnesses = cell.witnesses.get(nonterminal, ())
    if not witnesses:
        raise GrammarValidationError(f"No witness for '{nonterminal}' in cell ({start}, {end}) - cannot reconstruct.")
    w = witnesses[witness_index if witness_index < len(witnesses) else 0]

    if w.split_position is None:
        terminal_symbol = w.production.rhs[0]
        leaf = ParseNode(node_id=f"{node_id}.0", symbol=terminal_symbol, is_terminal=True, is_epsilon_leaf=False, production_used=None, children=())
        return ParseNode(node_id=node_id, symbol=nonterminal, is_terminal=False, is_epsilon_leaf=False, production_used=w.production, children=(leaf,))

    b, c = w.production.rhs
    left_start, left_end = w.left_child
    right_start, right_end = w.right_child
    left_node = _reconstruct_node(table, left_start, left_end, b, f"{node_id}.0")
    right_node = _reconstruct_node(table, right_start, right_end, c, f"{node_id}.1")
    return ParseNode(node_id=node_id, symbol=nonterminal, is_terminal=False, is_epsilon_leaf=False, production_used=w.production, children=(left_node, right_node))


def reconstruct_parse_tree(table: CYKTable) -> ParseTree:
    """Reconstruct a parse tree using the table's own witnesses/
    backpointers - never an independently-drawn diagram. The result's
    yield is GUARANTEED to equal the original input string by
    construction (every terminal witness places exactly the symbol that
    was already at that position when the length-1 cell was built)."""
    n = len(table.input_symbols)
    if n == 0:
        raise GrammarValidationError(
            "Cannot reconstruct a parse tree for the empty string via CYK cells - "
            "empty-string membership is decided separately via accepts_empty_string()."
        )
    if not table.accepts():
        raise GrammarValidationError("Cannot reconstruct - the start symbol is not in the full-span cell (the input is rejected).")
    root = _reconstruct_node(table, 0, n, table.grammar.start, "0")
    return ParseTree(root=root)


def count_distinct_witnesses(table: CYKTable, start: int, end: int, nonterminal: GrammarSymbol) -> int:
    """How many witnesses justify `nonterminal` in this cell - the
    architectural hook for exposing multiple parses (spec section 28)
    without ever assuming a cell has exactly one explanation."""
    cell = table.cell(start, end)
    if cell is None:
        return 0
    return len(cell.witnesses.get(nonterminal, ()))
