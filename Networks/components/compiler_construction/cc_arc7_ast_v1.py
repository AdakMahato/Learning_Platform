"""Compiler Construction Arc 7's ForgeLang V1 AST layer.

Extends (never replaces) Arc 3's AST model: `Program`, `Assignment`,
`Print`, `BinaryExpression`, `Identifier` and `IntegerLiteral` are the very
same classes Arc 3 defines. V1 adds only the node kinds V0 could not
express - typed declarations, Boolean literals, unary `!`, blocks and
`if`/`else` - as small subclasses/siblings of Arc 3's `ASTNode`.

Deterministic identity (Arc 7 Part 14/47): every node is stamped with a
`node_id` (`N0`, `N1`, ...) by a PRE-ORDER walk after construction. The id
depends only on tree shape, never on a process-global counter, so the same
source always produces the same ids across reruns (the Arc 3 node-id
regeneration defect cannot recur here).

Spans follow Arc 2/3's convention exactly: `(start_index, end_index)` in
source character offsets, end EXCLUSIVE; `line_col` converts an offset to
Arc 2's 1-based (line, column).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator

from components.compiler_construction.cc_arc3_ast_model import (
    ASTNode, Program, Declaration, Assignment, Print, BinaryExpression, Identifier, IntegerLiteral,
)
from components.compiler_construction.cc_arc3_tree_model import TreeNode, node_span

Span = tuple[int, int]


@dataclass
class VarDeclaration(Declaration):
    """`type IDENTIFIER = expression ;` - a Declaration that also records
    its declared type and the exact spans of the type keyword and name."""
    declared_type: str = "int"
    name_span: Span | None = None
    type_span: Span | None = None
    kind: str = "Declaration"

    def shape(self) -> tuple:
        return ("Declaration", self.declared_type, self.name, self.initializer.shape() if self.initializer else None)


@dataclass
class TargetedAssignment(Assignment):
    target_span: Span | None = None
    kind: str = "Assignment"


@dataclass
class BooleanLiteral(ASTNode):
    value: bool = False
    kind: str = "BooleanLiteral"

    def shape(self) -> tuple:
        return ("BooleanLiteral", self.value)


@dataclass
class UnaryExpression(ASTNode):
    operator: str = "!"
    operand: ASTNode | None = None
    kind: str = "UnaryExpression"

    def shape(self) -> tuple:
        return ("UnaryExpression", self.operator, self.operand.shape())


@dataclass
class Block(ASTNode):
    statements: list[ASTNode] = field(default_factory=list)
    kind: str = "Block"

    def shape(self) -> tuple:
        return ("Block", tuple(s.shape() for s in self.statements))


@dataclass
class IfStatement(ASTNode):
    condition: ASTNode | None = None
    then_block: Block | None = None
    else_block: Block | None = None
    kind: str = "IfStatement"

    def shape(self) -> tuple:
        return ("IfStatement", self.condition.shape(), self.then_block.shape(),
                self.else_block.shape() if self.else_block else None)


_OP_TEXT = {
    "PLUS": "+", "MINUS": "-", "STAR": "*", "SLASH": "/",
    "EQ": "==", "NE": "!=", "LT": "<", "LE": "<=", "GT": ">", "GE": ">=",
    "AND": "&&", "OR": "||", "NOT": "!",
}


def _leaf_span(node: TreeNode) -> Span | None:
    return node_span(node)


def _chain(node: TreeNode, operand_fn) -> ASTNode:
    """Fold `X ::= Y X_tail`, `X_tail ::= OP Y X_tail | epsilon` LEFT-
    associatively (the same folding Arc 3 uses for `+`/`*`)."""
    first, tail = node.children[0], node.children[1]
    result = operand_fn(first)
    while tail.children:
        op_leaf, operand, next_tail = tail.children
        right = operand_fn(operand)
        span = (result.span[0], right.span[1]) if result.span and right.span else None
        result = BinaryExpression(operator=_OP_TEXT[op_leaf.symbol], left=result, right=right, span=span)
        tail = next_tail
    return result


def factor_to_ast(node: TreeNode) -> ASTNode:
    child = node.children[0]
    span = node_span(node)
    if child.symbol == "INTEGER":
        return IntegerLiteral(value=int(child.token.lexeme), span=span)
    if child.symbol == "TRUE":
        return BooleanLiteral(value=True, span=span)
    if child.symbol == "FALSE":
        return BooleanLiteral(value=False, span=span)
    if child.symbol == "IDENTIFIER":
        return Identifier(name=child.token.lexeme, span=span)
    if child.symbol == "LPAREN":
        inner = expression_to_ast(node.children[1])
        inner.span = span   # a parenthesised operand's span INCLUDES its parentheses, so `(a + 2) * 3` never starts mid-expression
        return inner
    if child.symbol == "NOT":
        return UnaryExpression(operator="!", operand=factor_to_ast(node.children[1]), span=span)
    raise ValueError(f"Unrecognized factor shape under {node.symbol}.")


def _term(node: TreeNode) -> ASTNode:
    return _chain(node, factor_to_ast)


def _additive(node: TreeNode) -> ASTNode:
    return _chain(node, _term)


def _relational(node: TreeNode) -> ASTNode:
    return _chain(node, _additive)


def _equality(node: TreeNode) -> ASTNode:
    return _chain(node, _relational)


def _logical_and(node: TreeNode) -> ASTNode:
    return _chain(node, _equality)


def _logical_or(node: TreeNode) -> ASTNode:
    return _chain(node, _logical_and)


def expression_to_ast(node: TreeNode) -> ASTNode:
    """`expression ::= logical_or` - descend through the precedence tower."""
    return _logical_or(node.children[0])


def block_to_ast(node: TreeNode) -> Block:
    return Block(statements=[statement_to_ast(s) for s in _statement_items(node.children[1])], span=node_span(node))


def _statement_items(statement_list: TreeNode) -> list[TreeNode]:
    items: list[TreeNode] = []
    cur = statement_list
    while cur.children:
        items.append(cur.children[0])
        cur = cur.children[1]
    return items


def statement_to_ast(node: TreeNode) -> ASTNode:
    inner = node.children[0]
    span = node_span(node)
    if inner.symbol == "declaration":
        type_leaf = inner.children[0].children[0]
        name_leaf = inner.children[1]
        return VarDeclaration(
            name=name_leaf.token.lexeme, initializer=expression_to_ast(inner.children[3]), span=span,
            declared_type=type_leaf.token.lexeme, name_span=node_span(name_leaf), type_span=node_span(type_leaf),
        )
    if inner.symbol == "assignment":
        target_leaf = inner.children[0]
        return TargetedAssignment(target=target_leaf.token.lexeme, value=expression_to_ast(inner.children[2]),
                                  span=span, target_span=node_span(target_leaf))
    if inner.symbol == "print_statement":
        return Print(value=expression_to_ast(inner.children[2]), span=span)
    if inner.symbol == "if_statement":
        cond = expression_to_ast(inner.children[2])
        then_block = block_to_ast(inner.children[4])
        else_part = inner.children[5]
        else_block = block_to_ast(else_part.children[1]) if else_part.children else None
        return IfStatement(condition=cond, then_block=then_block, else_block=else_block, span=span)
    if inner.symbol == "block":
        return block_to_ast(inner)
    raise ValueError(f"Unrecognized statement shape: {inner.symbol}.")


def cst_to_ast(root: TreeNode, source_length: int = 0) -> Program:
    if root.symbol != "program":
        raise ValueError(f"cst_to_ast expects a 'program' root, got '{root.symbol}'.")
    stmts = [statement_to_ast(s) for s in _statement_items(root.children[0])]
    program = Program(statements=stmts, span=node_span(root) or (0, source_length))
    assign_node_ids(program)
    return program


# ---------------------------------------------------------------------------
# Deterministic identity
# ---------------------------------------------------------------------------


def children_of(node: ASTNode) -> tuple[ASTNode, ...]:
    if isinstance(node, (Program, Block)):
        return tuple(node.statements)
    if isinstance(node, Declaration):
        return (node.initializer,) if node.initializer is not None else ()
    if isinstance(node, Assignment):
        return (node.value,) if node.value is not None else ()
    if isinstance(node, Print):
        return (node.value,) if node.value is not None else ()
    if isinstance(node, IfStatement):
        kids = [node.condition, node.then_block]
        if node.else_block is not None:
            kids.append(node.else_block)
        return tuple(kids)
    if isinstance(node, BinaryExpression):
        return (node.left, node.right)
    if isinstance(node, UnaryExpression):
        return (node.operand,)
    return ()


def walk(node: ASTNode) -> Iterator[ASTNode]:
    """Pre-order traversal."""
    yield node
    for c in children_of(node):
        yield from walk(c)


def assign_node_ids(program: ASTNode) -> dict[str, ASTNode]:
    index: dict[str, ASTNode] = {}
    for i, n in enumerate(walk(program)):
        n.node_id = f"N{i}"  # type: ignore[attr-defined]
        index[n.node_id] = n  # type: ignore[attr-defined]
    return index


def node_id_of(node: ASTNode) -> str:
    return node.node_id  # type: ignore[attr-defined]


def line_col(source: str, offset: int) -> tuple[int, int]:
    """1-based (line, column) of a character offset - Arc 2's convention."""
    offset = max(0, min(offset, len(source)))
    line = source.count("\n", 0, offset) + 1
    last_nl = source.rfind("\n", 0, offset)
    return line, offset - last_nl  # last_nl == -1 -> column offset + 1


def span_text(source: str, span: Span | None) -> str:
    return source[span[0]:span[1]] if span else ""


def span_label(source: str, span: Span | None) -> str:
    if span is None:
        return "(no span)"
    sl, sc = line_col(source, span[0])
    el, ec = line_col(source, span[1])
    return f"{sl}:{sc}-{el}:{ec}"
