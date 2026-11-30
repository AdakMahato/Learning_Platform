"""Compiler Construction Arc 3's AST model and the REAL parse-tree -> AST
transform (Mission 3.7). The transform is a genuine structural walk of
whatever CST it is given (built from a real derivation, see
cc_arc3_tree_model.py) - it is never special-cased per example. Folding
`expression_tail`/`term_tail` chains left-to-right is exactly what makes
the AST's binary operators left-associative (Part 24), even though the
underlying EBNF-expanded CST is right-recursive.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.compiler_construction.cc_arc3_tree_model import TreeNode, node_span


@dataclass
class ASTNode:
    kind: str
    span: tuple[int, int] | None = None

    def shape(self) -> tuple:
        raise NotImplementedError


@dataclass
class Program(ASTNode):
    statements: list[ASTNode] = field(default_factory=list)
    kind: str = "Program"

    def shape(self) -> tuple:
        return ("Program", tuple(s.shape() for s in self.statements))


@dataclass
class Declaration(ASTNode):
    name: str = ""
    initializer: ASTNode | None = None
    kind: str = "Declaration"

    def shape(self) -> tuple:
        return ("Declaration", self.name, self.initializer.shape() if self.initializer else None)


@dataclass
class Assignment(ASTNode):
    target: str = ""
    value: ASTNode | None = None
    kind: str = "Assignment"

    def shape(self) -> tuple:
        return ("Assignment", self.target, self.value.shape() if self.value else None)


@dataclass
class Print(ASTNode):
    value: ASTNode | None = None
    kind: str = "Print"

    def shape(self) -> tuple:
        return ("Print", self.value.shape() if self.value else None)


@dataclass
class BinaryExpression(ASTNode):
    operator: str = ""
    left: ASTNode | None = None
    right: ASTNode | None = None
    kind: str = "BinaryExpression"

    def shape(self) -> tuple:
        return ("BinaryExpression", self.operator, self.left.shape(), self.right.shape())


@dataclass
class Identifier(ASTNode):
    name: str = ""
    kind: str = "Identifier"

    def shape(self) -> tuple:
        return ("Identifier", self.name)


@dataclass
class IntegerLiteral(ASTNode):
    value: int = 0
    kind: str = "IntegerLiteral"

    def shape(self) -> tuple:
        return ("IntegerLiteral", self.value)


_OP_NAME = {"PLUS": "+", "MINUS": "-", "STAR": "*", "SLASH": "/"}


def _find_child(node: TreeNode, symbol: str) -> TreeNode | None:
    return next((c for c in node.children if c.symbol == symbol), None)


def _statement_list_items(node: TreeNode) -> list[TreeNode]:
    """Flattens the right-recursive `statement_list -> statement
    statement_list | ε` scaffolding into a plain list - this flattening IS
    the AST abstraction step for Mission 3.7's "Program has a list of
    statements", not a special case per example."""
    items: list[TreeNode] = []
    cur = node
    while cur.children:
        items.append(cur.children[0])  # the `statement` node
        cur = cur.children[1]  # the next `statement_list`
    return items


def _expression_chain(node: TreeNode) -> tuple[TreeNode, list[tuple[str, TreeNode]]]:
    """Given an `expression` (or `term`) node built from the real
    EBNF-star-derived grammar (`X -> factor_or_term X_tail`, `X_tail ->
    OP factor_or_term X_tail | ε`), returns (first_operand_subtree,
    [(operator_symbol, operand_subtree), ...]) in left-to-right order."""
    first = node.children[0]
    tail = node.children[1]
    pairs: list[tuple[str, TreeNode]] = []
    while tail.children:
        op_leaf, operand, next_tail = tail.children
        pairs.append((op_leaf.symbol, operand))
        tail = next_tail
    return first, pairs


def factor_to_ast(node: TreeNode) -> ASTNode:
    """`factor -> INTEGER | IDENTIFIER | LPAREN expression RPAREN`."""
    child = node.children[0]
    span = node_span(node)
    if child.symbol == "INTEGER":
        return IntegerLiteral(value=int(child.token.lexeme), span=span)
    if child.symbol == "IDENTIFIER":
        return Identifier(name=child.token.lexeme, span=span)
    if child.symbol == "LPAREN":
        return expression_to_ast(node.children[1])
    raise ValueError(f"Unrecognized factor shape under node {node.symbol}.")


def term_to_ast(node: TreeNode) -> ASTNode:
    first, pairs = _expression_chain(node)
    result = factor_to_ast(first)
    for op_symbol, operand in pairs:
        right = factor_to_ast(operand)
        span = (result.span[0], right.span[1]) if result.span and right.span else None
        result = BinaryExpression(operator=_OP_NAME[op_symbol], left=result, right=right, span=span)
    return result


def expression_to_ast(node: TreeNode) -> ASTNode:
    """Folds the expression's `(PLUS term | MINUS term)*` chain
    LEFT-associatively - two same-precedence operators in a row become
    `BinaryExpression(op2, BinaryExpression(op1, a, b), c)`, never the
    right-nested shape the raw CST's right-recursion might suggest."""
    first, pairs = _expression_chain(node)
    result = term_to_ast(first)
    for op_symbol, operand in pairs:
        right = term_to_ast(operand)
        span = (result.span[0], right.span[1]) if result.span and right.span else None
        result = BinaryExpression(operator=_OP_NAME[op_symbol], left=result, right=right, span=span)
    return result


def statement_to_ast(node: TreeNode) -> ASTNode:
    inner = node.children[0]
    span = node_span(node)
    if inner.symbol == "declaration":
        name_tok = inner.children[1].token
        init = expression_to_ast(inner.children[3])
        return Declaration(name=name_tok.lexeme, initializer=init, span=span)
    if inner.symbol == "assignment":
        name_tok = inner.children[0].token
        value = expression_to_ast(inner.children[2])
        return Assignment(target=name_tok.lexeme, value=value, span=span)
    if inner.symbol == "printStatement":
        value = expression_to_ast(inner.children[2])
        return Print(value=value, span=span)
    raise ValueError(f"Unrecognized statement shape: {inner.symbol}.")


def cst_to_ast(root: TreeNode) -> Program:
    """The real, single, non-example-specific parse-tree -> AST
    transformation (Part 26). `root` must be a `program` node built by
    `cc_arc3_tree_model.build_tree_from_derivation` over
    `cc_arc3_grammar_model.FORGELANG_GRAMMAR`."""
    if root.symbol != "program":
        raise ValueError(f"cst_to_ast expects a 'program' root, got '{root.symbol}'.")
    statement_list_node = root.children[0]
    statements = [statement_to_ast(s) for s in _statement_list_items(statement_list_node)]
    span = node_span(root)
    return Program(statements=statements, span=span)


def ast_shape(node: ASTNode) -> tuple:
    return node.shape()
