"""Compiler Construction Arc 8's attribute domain model (pure Python).

Three ideas kept strictly apart (Arc 8 Part 8):

    AST NODE            != ATTRIBUTE INSTANCE       (`Binary` vs `N12.type`)
    ATTRIBUTE DEFINITION != ATTRIBUTE INSTANCE      (`type` vs `N12.type`)
    SEMANTIC RULE        != EVALUATION STEP         (an equation vs one assignment)

This module holds
  * the attribute CATALOG (definitions: name, direction, value domain, the
    node kinds they apply to),
  * the SCHEMA (which child roles each node kind has, in left-to-right order),
  * the FLOW TREE - an adapter around Arc 7's frozen V1 AST (never a second
    parser): the same deterministic node ids `N0, N1, ...`, plus two kinds of
    PSEUDO-NODES that make the attribute story uniform: a `StmtList` under every
    Program/Block (id `<owner>.body`) and an `LHS` under every assignment (id
    `<assignment>.lhs`).

Parentheses do not exist in Arc 7's AST (they only widen a span), so there is no
Paren node here; the spec's parenthesised-expression rule is the identity and
is therefore vacuous over this tree.

The catalog and schema are DATA. Every function that needs them takes them as
parameters (defaulting to ForgeLang's) so the same engine also runs the toy
schemas used by the S/L-attribution exercises.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction.cc_arc3_ast_model import Identifier, IntegerLiteral, BinaryExpression, Print

CATALOG_VERSION = "1.0"

INHERITED = "inherited"
SYNTHESIZED = "synthesized"
INTRINSIC = "intrinsic"
DIRECTIONS = (INHERITED, SYNTHESIZED, INTRINSIC)

# value domains
D_ENV, D_SYMBOL, D_TYPE, D_CHECK, D_SCOPE = "environment", "symbol", "type", "check", "scope"
D_NAME, D_OPERATOR, D_VALUE, D_NODE_ID = "name", "operator", "value", "node_id"

UNKNOWN = "UNKNOWN"          # internal analysis value - never a ForgeLang type
VALID, INVALID = "VALID", "INVALID"


@dataclass(frozen=True)
class AttributeDef:
    name: str
    direction: str
    domain: str
    kinds: frozenset[str]
    description: str

    @property
    def derived(self) -> bool:
        return self.direction != INTRINSIC


_EXPR_KINDS = frozenset({"Identifier", "IntegerLiteral", "BooleanLiteral", "Binary", "Unary"})
_STMT_KINDS = frozenset({"Declaration", "Assignment", "Print", "If", "Block"})

ATTRIBUTES: tuple[AttributeDef, ...] = (
    AttributeDef("env_in", INHERITED, D_ENV, frozenset({"Program", "StmtList", "Block", "Declaration", "Assignment", "Print", "If", "Binary", "Unary", "Identifier", "LHS", "IntegerLiteral", "BooleanLiteral"}),
                 "What declarations/context are visible at this node?"),
    AttributeDef("env_out", SYNTHESIZED, D_ENV, frozenset({"Program", "StmtList", "Block", "Declaration", "Assignment", "Print", "If"}),
                 "What environment is available after this node has been processed?"),
    AttributeDef("inner_env", SYNTHESIZED, D_ENV, frozenset({"Block"}),
                 "Supporting attribute: the environment inside a block (its scope entered)."),
    AttributeDef("symbol", SYNTHESIZED, D_SYMBOL, frozenset({"Identifier", "LHS", "Declaration"}),
                 "Which declaration does this name refer to (or, for a declaration, which symbol does it create)?"),
    AttributeDef("type", SYNTHESIZED, D_TYPE, _EXPR_KINDS | {"LHS"}, "What type does this expression have?"),
    AttributeDef("expected_type", INHERITED, D_TYPE, _EXPR_KINDS, "What type does the surrounding construct expect here?"),
    AttributeDef("check", SYNTHESIZED, D_CHECK, frozenset({"Declaration", "Assignment", "Print", "If", "Binary", "Unary"}),
                 "Does this construct satisfy the semantic rule being checked (VALID / INVALID / UNKNOWN)?"),
    AttributeDef("scope", SYNTHESIZED, D_SCOPE, frozenset({"Program", "Block"}), "What lexical scope does this node introduce or belong to?"),
    # ---- intrinsic information: already present in the syntax, never computed ----
    AttributeDef("name", INTRINSIC, D_NAME, frozenset({"Identifier", "LHS", "Declaration"}), "Identifier spelling."),
    AttributeDef("value", INTRINSIC, D_VALUE, frozenset({"IntegerLiteral", "BooleanLiteral"}), "Literal value."),
    AttributeDef("operator", INTRINSIC, D_OPERATOR, frozenset({"Binary", "Unary"}), "Operator spelling."),
    AttributeDef("declared_type", INTRINSIC, D_TYPE, frozenset({"Declaration"}), "The type written in the declaration."),
    AttributeDef("node_id", INTRINSIC, D_NODE_ID, frozenset({"Program", "StmtList", "Block", "Declaration", "Assignment", "Print", "If", "Binary", "Unary", "Identifier", "LHS", "IntegerLiteral", "BooleanLiteral"}),
                 "The node's own deterministic id."),
)

# deterministic tie-break priority among attributes of one node (an implementation choice, not a semantic requirement)
ATTRIBUTE_PRIORITY: tuple[str, ...] = ("env_in", "inner_env", "scope", "env_out", "symbol", "expected_type", "type", "check")


@dataclass(frozen=True)
class Catalog:
    attributes: tuple[AttributeDef, ...]
    version: str = CATALOG_VERSION

    def get(self, name: str) -> AttributeDef | None:
        return next((a for a in self.attributes if a.name == name), None)

    def names(self) -> tuple[str, ...]:
        return tuple(a.name for a in self.attributes)

    def derived(self) -> tuple[AttributeDef, ...]:
        return tuple(a for a in self.attributes if a.derived)

    def direction(self, name: str) -> str | None:
        a = self.get(name)
        return a.direction if a else None

    def applicable(self, kind: str) -> tuple[AttributeDef, ...]:
        return tuple(a for a in self.attributes if kind in a.kinds)


CATALOG = Catalog(ATTRIBUTES)


@dataclass(frozen=True)
class Schema:
    """Child roles per node kind, in LEFT-TO-RIGHT production order, and the
    kind classes a role may hold."""
    roles: dict
    expr_kinds: frozenset[str] = _EXPR_KINDS
    root_kinds: frozenset[str] = frozenset({"Program"})
    list_kinds: frozenset[str] = frozenset({"StmtList"})
    role_kinds: dict = field(default_factory=dict)      # (kind, role) -> frozenset of child kinds that role can hold
    list_element_kinds: frozenset[str] = frozenset({"Declaration", "Assignment", "Print", "If", "Block"})

    def kinds_of_role(self, kind: str, role: str) -> frozenset[str]:
        """Kinds a role may hold; `self` is the node's own kind."""
        if role == "self":
            return frozenset({kind})
        if kind in self.list_kinds and role in LIST_ROLES:
            return self.list_element_kinds if role != "self" else frozenset({kind})
        return self.role_kinds.get((kind, role), frozenset())

    def role_order(self, kind: str) -> tuple[str, ...]:
        return tuple(self.roles.get(kind, ()))

    def position(self, kind: str, role: str) -> int | None:
        order = self.role_order(kind)
        return order.index(role) if role in order else None

    def has_kind(self, kind: str) -> bool:
        return kind in self.roles


SCHEMA = Schema({
    "Program": ("body",), "StmtList": (), "Block": ("body",), "Declaration": ("initializer",),
    "Assignment": ("lhs", "rhs"), "Print": ("value",), "If": ("condition", "then", "else"),
    "Binary": ("left", "right"), "Unary": ("operand",),
    "Identifier": (), "IntegerLiteral": (), "BooleanLiteral": (), "LHS": (),
}, role_kinds={
    ("Program", "body"): frozenset({"StmtList"}), ("Block", "body"): frozenset({"StmtList"}),
    ("Declaration", "initializer"): _EXPR_KINDS, ("Assignment", "lhs"): frozenset({"LHS"}), ("Assignment", "rhs"): _EXPR_KINDS,
    ("Print", "value"): _EXPR_KINDS, ("If", "condition"): _EXPR_KINDS, ("If", "then"): frozenset({"Block"}), ("If", "else"): frozenset({"Block"}),
    ("Binary", "left"): _EXPR_KINDS, ("Binary", "right"): _EXPR_KINDS, ("Unary", "operand"): _EXPR_KINDS,
})

# roles that only exist inside a StmtList (a variable-length production `StmtList -> Stmt1 ... Stmtn`)
LIST_ROLES = ("first", "cur", "prev", "last")


# ---------------------------------------------------------------------------
# Flow tree (adapter over the frozen Arc 7 AST)
# ---------------------------------------------------------------------------


@dataclass
class FlowNode:
    node_id: str
    kind: str
    children: list = field(default_factory=list)          # [(role, FlowNode)]
    intrinsics: dict = field(default_factory=dict)
    span: tuple[int, int] | None = None
    parent_id: str | None = None

    def child(self, role: str):
        return next((c for r, c in self.children if r == role), None)

    def child_roles(self) -> list[str]:
        return [r for r, _ in self.children]


@dataclass
class FlowTree:
    root: FlowNode
    source: str
    nodes: dict = field(default_factory=dict)             # node_id -> FlowNode, pre-order

    def walk(self):
        def rec(n):
            yield n
            for _, c in n.children:
                yield from rec(c)
        yield from rec(self.root)

    def label(self, node_id: str) -> str:
        n = self.nodes[node_id]
        i = n.intrinsics
        if n.kind in ("Identifier", "LHS"):
            return f"{node_id} {n.kind} {i.get('name')}"
        if n.kind == "Declaration":
            return f"{node_id} Declaration {i.get('declared_type')} {i.get('name')}"
        if n.kind in ("Binary", "Unary"):
            return f"{node_id} {n.kind} {i.get('operator')}"
        if n.kind in ("IntegerLiteral", "BooleanLiteral"):
            return f"{node_id} {n.kind} {i.get('value')}"
        return f"{node_id} {n.kind}"

    def text(self, node_id: str) -> str:
        n = self.nodes[node_id]
        return ast1.span_text(self.source, n.span) if n.span else ""


def _stmt_list(owner_id: str, statements, conv) -> FlowNode:
    node = FlowNode(f"{owner_id}.body", "StmtList")
    for i, s in enumerate(statements):
        child = conv(s)
        child.parent_id = node.node_id            # a statement's parent is the StmtList that holds it
        node.children.append((f"s{i}", child))
    return node


def build_flow_tree(program, source: str) -> FlowTree:
    """Convert Arc 7's V1 AST (already carrying deterministic `N<k>` ids) into
    the attribute-flow tree. Node ids of real AST nodes are Arc 7's own."""
    nodes: dict[str, FlowNode] = {}

    def conv(a) -> FlowNode:
        nid = a.node_id
        kind = a.kind
        if kind == "Program":
            n = FlowNode(nid, "Program", span=a.span)
            n.children.append(("body", _stmt_list(nid, a.statements, conv)))
        elif kind == "Block":
            n = FlowNode(nid, "Block", span=a.span)
            n.children.append(("body", _stmt_list(nid, a.statements, conv)))
        elif kind == "Declaration":
            n = FlowNode(nid, "Declaration", intrinsics={"name": a.name, "declared_type": a.declared_type}, span=a.span)
            n.children.append(("initializer", conv(a.initializer)))
        elif kind == "Assignment":
            n = FlowNode(nid, "Assignment", span=a.span)
            n.children.append(("lhs", FlowNode(f"{nid}.lhs", "LHS", intrinsics={"name": a.target}, span=a.target_span)))
            n.children.append(("rhs", conv(a.value)))
        elif kind == "Print":
            n = FlowNode(nid, "Print", span=a.span)
            n.children.append(("value", conv(a.value)))
        elif kind == "IfStatement":
            n = FlowNode(nid, "If", span=a.span)
            n.children.append(("condition", conv(a.condition)))
            n.children.append(("then", conv(a.then_block)))
            if a.else_block is not None:
                n.children.append(("else", conv(a.else_block)))
        elif kind == "BinaryExpression":
            n = FlowNode(nid, "Binary", intrinsics={"operator": a.operator}, span=a.span)
            n.children.append(("left", conv(a.left)))
            n.children.append(("right", conv(a.right)))
        elif kind == "UnaryExpression":
            n = FlowNode(nid, "Unary", intrinsics={"operator": a.operator}, span=a.span)
            n.children.append(("operand", conv(a.operand)))
        elif kind == "Identifier":
            n = FlowNode(nid, "Identifier", intrinsics={"name": a.name}, span=a.span)
        elif kind == "IntegerLiteral":
            n = FlowNode(nid, "IntegerLiteral", intrinsics={"value": a.value}, span=a.span)
        elif kind == "BooleanLiteral":
            n = FlowNode(nid, "BooleanLiteral", intrinsics={"value": a.value}, span=a.span)
        else:
            raise ValueError(f"unsupported AST kind {kind}")
        n.intrinsics["node_id"] = nid
        for _, c in n.children:
            c.parent_id = nid
            c.intrinsics.setdefault("node_id", c.node_id)
        return n

    root = conv(program)

    def index(n):
        nodes[n.node_id] = n
        n.intrinsics.setdefault("node_id", n.node_id)
        for _, c in n.children:
            index(c)

    index(root)
    return FlowTree(root, source, nodes)


def instance_id(node_id: str, attr: str) -> str:
    return f"{node_id}.{attr}"


def split_instance_id(iid: str) -> tuple[str, str]:
    node_id, attr = iid.rsplit(".", 1)
    return node_id, attr
