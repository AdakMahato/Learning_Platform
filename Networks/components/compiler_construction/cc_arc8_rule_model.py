"""Arc 8's structured semantic-rule representation (Parts 32-35).

A rule is DATA, never code: a `RuleDefinition` whose right-hand side is a
bounded vocabulary of `Expr` operations over `Ref` (an attribute of the node
itself or of one of its child roles) and `Const` values. There is no `eval`,
no `exec`, no learner-supplied Python anywhere: `eval_expr` is a plain
interpreter over this closed vocabulary.

    RuleDefinition
      rule_id   stable id, e.g. R_BIN_TYPE
      kind      the node kind (production) the rule belongs to
      target    Ref(role, attr): `self.type`, `left.env_in`, `cur.env_in` ...
      expr      Expr(op, args)   e.g. TYPE_RULE(operator, left.type, right.type)
      guard     "" | first | next | last | empty | has_else   (list/optional shape)
      root_only an inherited attribute of the ROOT defined on the root itself

The same rule objects drive everything: dependency instantiation, evaluation,
the rule board, the learner's rule builder, S/L classification and the
fingerprint used to key derived results (Part 31).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable

from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction import cc_arc8_type_flow_model as tf
from components.compiler_construction.cc_arc8_attribute_model import (
    CATALOG, SCHEMA, Catalog, Schema, INHERITED, SYNTHESIZED, INTRINSIC, UNKNOWN, LIST_ROLES,
    D_ENV, D_SYMBOL, D_TYPE, D_CHECK, D_SCOPE, D_NAME, D_OPERATOR, D_VALUE, D_NODE_ID,
)

MAX_RULES = 64
ANY = "*"


@dataclass(frozen=True)
class Ref:
    role: str
    attr: str

    def text(self, catalog: Catalog = CATALOG) -> str:
        a = catalog.get(self.attr)
        intrinsic = a is not None and a.direction == INTRINSIC
        if self.role == "self":
            return self.attr if intrinsic else f"self.{self.attr}"
        return f"{self.role}.{self.attr}"


@dataclass(frozen=True)
class Const:
    value: str

    def text(self, catalog: Catalog = CATALOG) -> str:
        return self.value


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple = ()

    def refs(self) -> tuple[Ref, ...]:
        return tuple(a for a in self.args if isinstance(a, Ref))

    def text(self, catalog: Catalog = CATALOG) -> str:
        return f"{self.op}({', '.join(a.text(catalog) for a in self.args)})"


# operation -> (argument domains, result domain)   (ANY = pass through the argument's domain)
OPS: dict[str, tuple[tuple[str, ...], str]] = {
    "COPY": ((ANY,), ANY),
    "KEEP_ENV": ((D_ENV,), D_ENV),
    "CONST": ((), ANY),
    "ENTER_SCOPE": ((D_ENV, D_NODE_ID), D_ENV),
    "DECLARE": ((D_ENV, D_SYMBOL), D_ENV),
    "DECLARE_SYMBOL": ((D_ENV, D_NAME, D_TYPE, D_NODE_ID), D_SYMBOL),
    "LOOKUP": ((D_ENV, D_NAME), D_SYMBOL),
    "TYPE_OF": ((D_SYMBOL,), D_TYPE),
    "SCOPE_OF": ((D_ENV,), D_SCOPE),
    "TYPE_RULE": ((D_OPERATOR, D_TYPE, D_TYPE), D_TYPE),
    "UNARY_TYPE_RULE": ((D_OPERATOR, D_TYPE), D_TYPE),
    "COMPATIBLE": ((D_TYPE, D_TYPE), D_CHECK),
    "OPERATOR_CHECK": ((D_OPERATOR, D_TYPE, D_TYPE), D_CHECK),
    "UNARY_OPERATOR_CHECK": ((D_OPERATOR, D_TYPE), D_CHECK),
    "PRINT_CHECK": ((D_TYPE,), D_CHECK),
    "UNKNOWN_VALUE": ((), ANY),
}

CONST_DOMAIN = {"EMPTY_ENV": D_ENV, "int": D_TYPE, "bool": D_TYPE, UNKNOWN: D_TYPE, "VALID": D_CHECK, "INVALID": D_CHECK}

GUARDS = ("", "first", "next", "last", "empty", "has_else")


@dataclass(frozen=True)
class RuleDefinition:
    rule_id: str
    kind: str
    target: Ref
    expr: Expr
    note: str = ""
    guard: str = ""
    root_only: bool = False

    def equation(self, catalog: Catalog = CATALOG) -> str:
        t = self.target
        tgt = f"{self.kind}.{t.attr}" if t.role == "self" else f"{self.kind}.{t.role}.{t.attr}"
        return f"{tgt} = {self.expr.text(catalog)}"

    def sources(self) -> tuple[Ref, ...]:
        return self.expr.refs()


@dataclass(frozen=True)
class RuleSet:
    rules: tuple[RuleDefinition, ...]

    def by_id(self, rule_id: str) -> RuleDefinition | None:
        return next((r for r in self.rules if r.rule_id == rule_id), None)

    def for_kind(self, kind: str) -> tuple[RuleDefinition, ...]:
        return tuple(r for r in self.rules if r.kind == kind)

    def replace(self, rule: RuleDefinition) -> "RuleSet":
        return RuleSet(tuple(rule if r.rule_id == rule.rule_id else r for r in self.rules))

    def without(self, rule_id: str) -> "RuleSet":
        return RuleSet(tuple(r for r in self.rules if r.rule_id != rule_id))

    def with_rule(self, rule: RuleDefinition) -> "RuleSet":
        return RuleSet(self.rules + (rule,))

    def fingerprint(self, catalog_version: str | None = None) -> str:
        payload = json.dumps([rule_to_dict(r) for r in self.rules], sort_keys=True)
        if catalog_version is not None:
            payload += "|" + catalog_version
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# serialization (safe: only the closed vocabulary can be read back)
# ---------------------------------------------------------------------------


def _arg_to_dict(a) -> dict:
    return {"ref": [a.role, a.attr]} if isinstance(a, Ref) else {"const": a.value}


def rule_to_dict(r: RuleDefinition) -> dict[str, Any]:
    return {"id": r.rule_id, "kind": r.kind, "target": [r.target.role, r.target.attr], "op": r.expr.op,
            "args": [_arg_to_dict(a) for a in r.expr.args], "note": r.note, "guard": r.guard, "root_only": r.root_only}


def rule_from_dict(d: dict[str, Any]) -> RuleDefinition:
    if d["op"] not in OPS:
        raise ValueError(f"unknown operation {d['op']!r} (not in the rule vocabulary)")
    args = tuple(Ref(*a["ref"]) if "ref" in a else Const(a["const"]) for a in d["args"])
    return RuleDefinition(d["id"], d["kind"], Ref(*d["target"]), Expr(d["op"], args), d.get("note", ""), d.get("guard", ""), bool(d.get("root_only", False)))


def ruleset_to_dicts(rs: RuleSet) -> list[dict]:
    return [rule_to_dict(r) for r in rs.rules]


def ruleset_from_dicts(ds: list[dict]) -> RuleSet:
    return RuleSet(tuple(rule_from_dict(d) for d in ds))


# ---------------------------------------------------------------------------
# validation (Part 34/35): precise evidence, never a silent repair
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Problem:
    code: str
    message: str
    evidence: str = ""


def _ref_domain(ref: Ref, kind: str, catalog: Catalog, schema: Schema) -> tuple[str | None, list[Problem]]:
    probs: list[Problem] = []
    a = catalog.get(ref.attr)
    if a is None:
        return None, [Problem("SOURCE_ATTR_UNKNOWN", f"`{ref.attr}` is not an attribute in the catalog.", ref.text(catalog))]
    kinds = schema.kinds_of_role(kind, ref.role)
    if not kinds:
        return None, [Problem("ROLE_INVALID", f"`{ref.role}` is not a child role of {kind}.", ref.text(catalog))]
    if not (kinds & a.kinds):
        return None, [Problem("SOURCE_NOT_APPLICABLE", f"`{ref.attr}` does not apply to {'/'.join(sorted(kinds))} (the kind at role `{ref.role}`).", ref.text(catalog))]
    return a.domain, probs


def validate_rule(rule: RuleDefinition, catalog: Catalog = CATALOG, schema: Schema = SCHEMA) -> list[Problem]:
    probs: list[Problem] = []
    if not schema.has_kind(rule.kind):
        return [Problem("UNKNOWN_KIND", f"`{rule.kind}` is not a node kind.", rule.kind)]
    if rule.guard not in GUARDS:
        probs.append(Problem("GUARD_INVALID", f"unknown guard `{rule.guard}`."))
    if rule.expr.op not in OPS:
        return probs + [Problem("UNKNOWN_OP", f"`{rule.expr.op}` is not in the rule vocabulary.", rule.expr.op)]
    tgt = rule.target
    tdef = catalog.get(tgt.attr)
    if tdef is None:
        return probs + [Problem("TARGET_ATTR_UNKNOWN", f"`{tgt.attr}` is not an attribute in the catalog.", tgt.attr)]
    if tdef.direction == INTRINSIC:
        probs.append(Problem("TARGET_INTRINSIC", f"`{tgt.attr}` is intrinsic information: it is given by the syntax, never computed by a rule.", tgt.attr))
    tkinds = schema.kinds_of_role(rule.kind, tgt.role)
    if not tkinds:
        probs.append(Problem("TARGET_ROLE_INVALID", f"`{tgt.role}` is not a role of {rule.kind}.", tgt.role))
    elif not (tkinds & tdef.kinds):
        probs.append(Problem("TARGET_NOT_APPLICABLE", f"`{tgt.attr}` does not apply to {'/'.join(sorted(tkinds))}.", f"{tgt.role}.{tgt.attr}"))
    # direction legality (Parts 18/19): synthesized targets belong to the node itself; inherited ones to a child (or the root)
    if tdef.direction == SYNTHESIZED and tgt.role != "self":
        probs.append(Problem("DIRECTION_MISMATCH", f"`{tgt.attr}` is SYNTHESIZED, so a rule for {rule.kind} may only define it on the node itself (`self`), not on `{tgt.role}`.", f"{tgt.role}.{tgt.attr}"))
    if tdef.direction == INHERITED and tgt.role == "self" and not (rule.root_only and rule.kind in schema.root_kinds):
        probs.append(Problem("DIRECTION_MISMATCH", f"`{tgt.attr}` is INHERITED, so it is defined by the PARENT's rule for a child role; {rule.kind} may not define its own inherited `{tgt.attr}` (only the root may).", f"self.{tgt.attr}"))
    # argument arity + domains
    arg_domains, result_domain = OPS[rule.expr.op]
    args = rule.expr.args
    if rule.expr.op in ("CONST",):
        if len(args) != 1 or not isinstance(args[0], Const):
            probs.append(Problem("ARITY", "CONST takes exactly one constant value."))
        elif args[0].value not in CONST_DOMAIN:
            probs.append(Problem("CONST_UNKNOWN", f"`{args[0].value}` is not a known constant.", args[0].value))
        elif tdef is not None and CONST_DOMAIN[args[0].value] != tdef.domain:
            probs.append(Problem("DOMAIN_MISMATCH", f"constant `{args[0].value}` is a {CONST_DOMAIN[args[0].value]} value but `{tgt.attr}` holds a {tdef.domain}.", args[0].value))
    else:
        if len(args) != len(arg_domains):
            probs.append(Problem("ARITY", f"{rule.expr.op} takes {len(arg_domains)} input(s), got {len(args)}."))
        for i, a in enumerate(args):
            if isinstance(a, Const):
                probs.append(Problem("CONST_ARGUMENT", f"input {i + 1} of {rule.expr.op} must be an attribute, not a constant."))
                continue
            dom, sub = _ref_domain(a, rule.kind, catalog, schema)
            probs.extend(sub)
            want = arg_domains[i] if i < len(arg_domains) else None
            if dom is not None and want not in (None, ANY) and dom != want:
                probs.append(Problem("DOMAIN_MISMATCH", f"input {i + 1} of {rule.expr.op} must be a {want} value, but `{a.text(catalog)}` is a {dom}.", a.text(catalog)))
            if a.role == tgt.role and a.attr == tgt.attr:
                probs.append(Problem("SELF_DEPENDENCY", f"`{a.text(catalog)}` depends on itself.", a.text(catalog)))
        if rule.expr.op == "COPY" and len(args) == 1 and isinstance(args[0], Ref) and tdef is not None:
            dom, _ = _ref_domain(args[0], rule.kind, catalog, schema)
            if dom is not None and dom != tdef.domain:
                probs.append(Problem("DOMAIN_MISMATCH", f"COPY would put a {dom} value into `{tgt.attr}`, which holds a {tdef.domain}.", args[0].text(catalog)))
        elif result_domain not in (ANY,) and tdef is not None and result_domain != tdef.domain:
            probs.append(Problem("DOMAIN_MISMATCH", f"{rule.expr.op} produces a {result_domain} value but `{tgt.attr}` holds a {tdef.domain}.", rule.expr.op))
    # list roles only inside list kinds
    roles_used = {tgt.role} | {a.role for a in args if isinstance(a, Ref)}
    if (roles_used & set(LIST_ROLES)) and rule.kind not in schema.list_kinds:
        probs.append(Problem("ROLE_INVALID", f"roles {sorted(roles_used & set(LIST_ROLES))} only exist inside a statement list.", rule.kind))
    return probs


def validate_ruleset(rs: RuleSet, catalog: Catalog = CATALOG, schema: Schema = SCHEMA) -> list[Problem]:
    probs: list[Problem] = []
    if len(rs.rules) > MAX_RULES:
        probs.append(Problem("BOUNDS", f"{len(rs.rules)} rules exceed the bound of {MAX_RULES}."))
    ids = [r.rule_id for r in rs.rules]
    for rid in sorted({i for i in ids if ids.count(i) > 1}):
        probs.append(Problem("DUPLICATE_ID", f"rule id `{rid}` is used more than once.", rid))
    seen: dict[tuple, str] = {}
    for r in rs.rules:
        key = (r.kind, r.target.role, r.target.attr, r.guard)
        if key in seen:
            probs.append(Problem("DUPLICATE_TARGET", f"{r.rule_id} and {seen[key]} both define {r.kind}.{r.target.role}.{r.target.attr}.", r.rule_id))
        else:
            seen[key] = r.rule_id
        probs.extend(Problem(p.code, f"{r.rule_id}: {p.message}", p.evidence) for p in validate_rule(r, catalog, schema))
    return probs


# ---------------------------------------------------------------------------
# the interpreter (closed vocabulary)
# ---------------------------------------------------------------------------


class EvalError(Exception):
    """A modeled rule-execution failure (wrong kind of value fed to an operation)."""


def _const_value(name: str):
    return {"EMPTY_ENV": sf.EMPTY_ENV, "int": "int", "bool": "bool", UNKNOWN: UNKNOWN, "VALID": "VALID", "INVALID": "INVALID"}[name]


def eval_expr(expr: Expr, get: Callable[[Ref], Any]) -> Any:
    op = expr.op
    if op == "UNKNOWN_VALUE":
        return UNKNOWN
    if op == "CONST":
        return _const_value(expr.args[0].value)
    vals = [get(a) for a in expr.args]
    if op == "COPY":
        return vals[0]

    def need_env(v):
        if not isinstance(v, sf.Env):
            raise EvalError(f"{op} needs an environment, got {type(v).__name__}")
        return v

    if op == "KEEP_ENV":
        return need_env(vals[0])
    if op == "ENTER_SCOPE":
        return sf.enter_scope(need_env(vals[0]), str(vals[1]))
    if op == "DECLARE_SYMBOL":
        return sf.make_symbol(need_env(vals[0]), str(vals[1]), str(vals[2]), str(vals[3]))
    if op == "DECLARE":
        return sf.declare(need_env(vals[0]), vals[1])
    if op == "LOOKUP":
        return sf.lookup(need_env(vals[0]), str(vals[1]))
    if op == "TYPE_OF":
        return tf.type_of_symbol(vals[0])
    if op == "SCOPE_OF":
        return sf.scope_of(need_env(vals[0]))
    if op == "TYPE_RULE":
        return tf.type_rule(str(vals[0]), vals[1], vals[2])
    if op == "UNARY_TYPE_RULE":
        return tf.unary_type_rule(str(vals[0]), vals[1])
    if op == "COMPATIBLE":
        return tf.compatible(vals[0], vals[1])
    if op == "OPERATOR_CHECK":
        return tf.operator_check(str(vals[0]), vals[1], vals[2])
    if op == "UNARY_OPERATOR_CHECK":
        return tf.unary_operator_check(str(vals[0]), vals[1])
    if op == "PRINT_CHECK":
        return tf.print_check(vals[0])
    raise EvalError(f"unknown operation {op}")


# ---------------------------------------------------------------------------
# the canonical ForgeLang attribution (Part 14)
# ---------------------------------------------------------------------------


def _R(rid, kind, trole, tattr, op, *args, note="", guard="", root=False) -> RuleDefinition:
    return RuleDefinition(rid, kind, Ref(trole, tattr), Expr(op, tuple(args)), note, guard, root)


def _r(role, attr) -> Ref:
    return Ref(role, attr)


FORGELANG_RULES = RuleSet((
    # Program (14.1)
    _R("R_PROG_ENV_IN", "Program", "self", "env_in", "CONST", Const("EMPTY_ENV"), note="The program starts with an empty environment.", root=True),
    _R("R_PROG_BODY_ENV", "Program", "body", "env_in", "COPY", _r("self", "env_in"), note="The body receives the program's environment."),
    _R("R_PROG_ENV_OUT", "Program", "self", "env_out", "COPY", _r("body", "env_out"), note="The program ends with whatever the body produced."),
    _R("R_PROG_SCOPE", "Program", "self", "scope", "SCOPE_OF", _r("self", "env_in"), note="The program belongs to the global scope."),
    # StmtList (14.2): left-to-right inherited flow
    _R("R_LIST_FIRST_ENV", "StmtList", "first", "env_in", "COPY", _r("self", "env_in"), guard="first", note="The first statement receives the list's environment."),
    _R("R_LIST_NEXT_ENV", "StmtList", "cur", "env_in", "COPY", _r("prev", "env_out"), guard="next", note="Each later statement receives the environment its left sibling produced."),
    _R("R_LIST_ENV_OUT", "StmtList", "self", "env_out", "COPY", _r("last", "env_out"), guard="last", note="The list ends with the last statement's output environment."),
    _R("R_LIST_EMPTY_ENV_OUT", "StmtList", "self", "env_out", "COPY", _r("self", "env_in"), guard="empty", note="An empty list changes nothing."),
    # Block (14.3)
    _R("R_BLOCK_INNER_ENV", "Block", "self", "inner_env", "ENTER_SCOPE", _r("self", "env_in"), _r("self", "node_id"), note="inner_env summarizes the scope a block opens: the SAME ENTER_SCOPE(env_in, node_id) its body receives. It is derived from the block's own env_in and is NOT an input to the body (a parent's synthesized attribute may not flow down)."),
    _R("R_BLOCK_SCOPE", "Block", "self", "scope", "SCOPE_OF", _r("self", "inner_env"), note="The block introduces the scope of its inner environment."),
    # NOTE: computed directly from the parent's INHERITED env_in (not from the synthesized inner_env) so the rule set stays inside
    # the L-attributed profile: an inherited attribute of a child may not depend on a synthesized attribute of its parent.
    _R("R_BLOCK_BODY_ENV", "Block", "body", "env_in", "ENTER_SCOPE", _r("self", "env_in"), _r("self", "node_id"), note="The body's inherited env_in is computed directly from the BLOCK'S inherited env_in: ENTER_SCOPE(Block.env_in, Block.node_id). Reading the block's synthesized inner_env here would pass a parent's synthesized attribute down, which L-attribution forbids."),
    _R("R_BLOCK_ENV_OUT", "Block", "self", "env_out", "KEEP_ENV", _r("self", "env_in"), note="Block-local declarations never escape: the outer environment is restored."),
    # Declaration (14.4)
    _R("R_DECL_INIT_ENV", "Declaration", "initializer", "env_in", "COPY", _r("self", "env_in"), note="The initializer cannot see the declaration being created."),
    _R("R_DECL_INIT_EXPECTED", "Declaration", "initializer", "expected_type", "COPY", _r("self", "declared_type"), note="The declared type is the context the initializer is expected to fit."),
    _R("R_DECL_SYMBOL", "Declaration", "self", "symbol", "DECLARE_SYMBOL", _r("self", "env_in"), _r("self", "name"), _r("self", "declared_type"), _r("self", "node_id"),
       note="A declaration creates a symbol, judged against the environment it is declared in."),
    _R("R_DECL_ENV_OUT", "Declaration", "self", "env_out", "DECLARE", _r("self", "env_in"), _r("self", "symbol"), note="After the declaration the symbol is visible."),
    _R("R_DECL_CHECK", "Declaration", "self", "check", "COMPATIBLE", _r("initializer", "expected_type"), _r("initializer", "type"), note="The initializer's type must match the declared type."),
    # Assignment (14.11)
    _R("R_ASSIGN_LHS_ENV", "Assignment", "lhs", "env_in", "COPY", _r("self", "env_in"), note="The target name is looked up in the statement's environment."),
    _R("R_ASSIGN_RHS_ENV", "Assignment", "rhs", "env_in", "COPY", _r("self", "env_in"), note="The right-hand side sees the same environment."),
    _R("R_ASSIGN_RHS_EXPECTED", "Assignment", "rhs", "expected_type", "COPY", _r("lhs", "type"), note="Left-sibling flow: the right-hand side is expected to fit the target's type."),
    _R("R_ASSIGN_CHECK", "Assignment", "self", "check", "COMPATIBLE", _r("lhs", "type"), _r("rhs", "type"), note="The assigned value's type must match the target's type."),
    _R("R_ASSIGN_ENV_OUT", "Assignment", "self", "env_out", "KEEP_ENV", _r("self", "env_in"), note="An assignment does not change the environment."),
    # LHS / Identifier (14.5)
    _R("R_LHS_SYMBOL", "LHS", "self", "symbol", "LOOKUP", _r("self", "env_in"), _r("self", "name"), note="The target resolves through the environment."),
    _R("R_LHS_TYPE", "LHS", "self", "type", "TYPE_OF", _r("self", "symbol"), note="The target has its symbol's type (unresolved -> UNKNOWN)."),
    _R("R_ID_SYMBOL", "Identifier", "self", "symbol", "LOOKUP", _r("self", "env_in"), _r("self", "name"), note="An identifier resolves through its environment."),
    _R("R_ID_TYPE", "Identifier", "self", "type", "TYPE_OF", _r("self", "symbol"), note="An identifier has its symbol's type (unresolved -> UNKNOWN)."),
    # Literals (14.6/14.7)
    _R("R_INT_TYPE", "IntegerLiteral", "self", "type", "CONST", Const("int"), note="An integer literal has type int."),
    _R("R_BOOL_TYPE", "BooleanLiteral", "self", "type", "CONST", Const("bool"), note="A Boolean literal has type bool."),
    # Binary (14.8)
    _R("R_BIN_LEFT_ENV", "Binary", "left", "env_in", "COPY", _r("self", "env_in"), note="The left operand sees the expression's environment."),
    _R("R_BIN_RIGHT_ENV", "Binary", "right", "env_in", "COPY", _r("self", "env_in"), note="The right operand sees the expression's environment."),
    _R("R_BIN_TYPE", "Binary", "self", "type", "TYPE_RULE", _r("self", "operator"), _r("left", "type"), _r("right", "type"), note="Binary type evaluation needs both operand types."),
    _R("R_BIN_CHECK", "Binary", "self", "check", "OPERATOR_CHECK", _r("self", "operator"), _r("left", "type"), _r("right", "type"), note="The operator must accept these operand types."),
    # Unary (14.9)
    _R("R_UN_ENV", "Unary", "operand", "env_in", "COPY", _r("self", "env_in"), note="The operand sees the expression's environment."),
    _R("R_UN_TYPE", "Unary", "self", "type", "UNARY_TYPE_RULE", _r("self", "operator"), _r("operand", "type"), note="Unary type evaluation needs the operand type."),
    _R("R_UN_CHECK", "Unary", "self", "check", "UNARY_OPERATOR_CHECK", _r("self", "operator"), _r("operand", "type"), note="The operator must accept this operand type."),
    # Print (14.12)
    _R("R_PRINT_ENV", "Print", "value", "env_in", "COPY", _r("self", "env_in"), note="The printed expression sees the statement's environment."),
    _R("R_PRINT_CHECK", "Print", "self", "check", "PRINT_CHECK", _r("value", "type"), note="print accepts any int or bool value."),
    _R("R_PRINT_ENV_OUT", "Print", "self", "env_out", "KEEP_ENV", _r("self", "env_in"), note="print does not change the environment."),
    # If (14.13/14.14)
    _R("R_IF_COND_ENV", "If", "condition", "env_in", "COPY", _r("self", "env_in"), note="The condition sees the statement's environment."),
    _R("R_IF_COND_EXPECTED", "If", "condition", "expected_type", "CONST", Const("bool"), note="An if condition is expected to be bool."),
    _R("R_IF_THEN_ENV", "If", "then", "env_in", "COPY", _r("self", "env_in"), note="The then-block's parent context is the outer environment."),
    _R("R_IF_ELSE_ENV", "If", "else", "env_in", "COPY", _r("self", "env_in"), guard="has_else", note="The else-block's parent context is the outer environment."),
    _R("R_IF_CHECK", "If", "self", "check", "COMPATIBLE", _r("condition", "expected_type"), _r("condition", "type"), note="The condition's type must be the expected bool."),
    _R("R_IF_ENV_OUT", "If", "self", "env_out", "KEEP_ENV", _r("self", "env_in"), note="Branch-local declarations do not leak out of the if."),
))

assert len(FORGELANG_RULES.rules) <= MAX_RULES
