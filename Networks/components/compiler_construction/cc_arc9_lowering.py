"""The ONE authoritative ForgeLang V1 -> ForgeIR lowering engine.

    validated AST + semantic handoff (LoweringView)  --lowering context-->  ForgeIR (IRUnit)

Design rules (all enforced by tests):

  * ONE closed, structured RULE TABLE (`LOWERING_RULES`): every node kind maps to exactly one rule; the engine dispatches
    through that table and nowhere else. Missions, visuals, the Sandbox and the validator READ the table, never re-implement it.
  * Temporaries and labels come from an explicit, instance-scoped `LoweringContext` (no module-level counters, no randomness):
    the same source always yields the same names, in the same order, on every rerun.
  * FRESH temporaries only: every computed value gets a new name (reuse is a later question, once liveness can justify it).
  * Every instruction carries STRUCTURAL provenance (source node, span, rule id, symbol id, destination temporary).
  * Lowering consumes the semantic handoff; it never re-derives scopes or types, and it refuses to run on a program whose
    meaning was not established (BLOCKED_*), rather than inventing behaviour for it.

Canonical policy (evaluation order): for `a op b` the left operand is lowered first, then the right, then the operation.
Conditionals lower to CJUMP with explicit true/false targets and an explicit join label (see R_IF).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from components.compiler_construction import cc_arc9_handoff as hand
from components.compiler_construction import cc_arc9_ir_model as ir


@dataclass(frozen=True)
class LoweringPolicy:
    temp_prefix: str = "t"
    label_prefix: str = "L_"
    fresh_temporaries: bool = True

    def to_dict(self) -> dict:
        return {"temp_prefix": self.temp_prefix, "label_prefix": self.label_prefix, "fresh_temporaries": self.fresh_temporaries}


DEFAULT_POLICY = LoweringPolicy()


@dataclass(frozen=True)
class LoweringRule:
    rule_id: str
    node_kind: str
    emits: tuple[str, ...]
    summary: str
    yields_value: bool = False


LOWERING_RULES: tuple[LoweringRule, ...] = (
    LoweringRule("R_PROGRAM", "Program", (), "lower the statement list in order; the program node itself emits nothing"),
    LoweringRule("R_STMTLIST", "StmtList", (), "lower each statement in source order"),
    LoweringRule("R_BLOCK", "Block", (), "lower the statements; the braces disappear (symbol identities remain)"),
    LoweringRule("R_DECL", "Declaration", (ir.WRITE,), "lower the initializer to a temporary, then WRITE it to the declared symbol"),
    LoweringRule("R_ASSIGN", "Assignment", (ir.WRITE,), "lower the right-hand side to a temporary, then WRITE it to the target symbol"),
    LoweringRule("R_PRINT", "Print", (ir.PRINT,), "lower the value to a temporary, then PRINT it"),
    LoweringRule("R_IF", "If", (ir.CJUMP, ir.LABEL, ir.JUMP), "lower the condition, CJUMP to explicit then/else(or end) targets, lower each branch, join at an end label"),
    LoweringRule("R_LIT_INT", "IntegerLiteral", (ir.CONST,), "CONST into a fresh temporary", True),
    LoweringRule("R_LIT_BOOL", "BooleanLiteral", (ir.CONST,), "CONST into a fresh temporary", True),
    LoweringRule("R_IDENT", "Identifier", (ir.READ,), "READ the bound symbol into a fresh temporary", True),
    LoweringRule("R_UNARY", "Unary", (ir.UN,), "lower the operand, then UN into a fresh temporary", True),
    LoweringRule("R_BINARY", "Binary", (ir.BIN,), "lower the LEFT operand, then the RIGHT, then BIN into a fresh temporary", True),
)
RULE_FOR_KIND = {r.node_kind: r for r in LOWERING_RULES}
RULE_BY_ID = {r.rule_id: r for r in LOWERING_RULES}


class LoweringContext:
    """Instance-scoped allocator + emitter. A fresh context per lowering; nothing is shared or global."""

    def __init__(self, view: hand.LoweringView, policy: LoweringPolicy = DEFAULT_POLICY):
        self.view, self.policy = view, policy
        self.instructions: list[ir.Instr] = []
        self._temps = 0
        self._ifs = 0

    def new_temp(self) -> str:
        name = f"{self.policy.temp_prefix}{self._temps}"
        self._temps += 1
        return name

    def new_if_labels(self, has_else: bool) -> tuple[str, str | None, str]:
        n = self._ifs
        self._ifs += 1
        p = self.policy.label_prefix
        return f"{p}then{n}", (f"{p}else{n}" if has_else else None), f"{p}end{n}"

    def emit(self, ins: ir.Instr) -> None:
        self.instructions.append(ins)

    def prov(self, nid: str, rule_id: str, symbol_id: str | None = None, temp: str | None = None) -> ir.Prov:
        return ir.Prov(nid, self.view.node(nid).span, rule_id, symbol_id, temp)


# ------------------------------------------------------------------------------------------------ handlers (keyed by rule id)
def _lower(ctx: LoweringContext, nid: str):
    rule = RULE_FOR_KIND[ctx.view.node(nid).kind]
    return _HANDLERS[rule.rule_id](ctx, nid, rule)


def _statements(ctx: LoweringContext, nid: str, rule) -> None:
    for _, c in ctx.view.node(nid).children:
        _lower(ctx, c)


def _decl(ctx, nid, rule):
    init = ctx.view.kids(nid)["initializer"]
    t = _lower(ctx, init)
    sid = ctx.view.symbol_of(nid).sid
    ctx.emit(ir.write(sid, t, ctx.prov(nid, rule.rule_id, sid)))


def _assign(ctx, nid, rule):
    kids = ctx.view.kids(nid)
    t = _lower(ctx, kids["rhs"])
    sid = ctx.view.symbol_of(kids["lhs"]).sid
    ctx.emit(ir.write(sid, t, ctx.prov(nid, rule.rule_id, sid)))


def _print(ctx, nid, rule):
    t = _lower(ctx, ctx.view.kids(nid)["value"])
    ctx.emit(ir.print_(t, ctx.prov(nid, rule.rule_id)))


def _if(ctx, nid, rule):
    kids = ctx.view.kids(nid)
    c = _lower(ctx, kids["condition"])
    then_l, else_l, end_l = ctx.new_if_labels("else" in kids)
    P = lambda: ctx.prov(nid, rule.rule_id)
    ctx.emit(ir.cjump(c, then_l, else_l or end_l, P()))
    ctx.emit(ir.label(then_l, P()))
    _lower(ctx, kids["then"])
    if else_l is not None:
        ctx.emit(ir.jump(end_l, P()))
        ctx.emit(ir.label(else_l, P()))
        _lower(ctx, kids["else"])
    ctx.emit(ir.label(end_l, P()))


def _lit(ctx, nid, rule):
    t = ctx.new_temp()
    node = ctx.view.node(nid)
    ctx.emit(ir.const(t, node.value, ctx.prov(nid, rule.rule_id, None, t)))
    return t


def _ident(ctx, nid, rule):
    t = ctx.new_temp()
    sid = ctx.view.symbol_of(nid).sid
    ctx.emit(ir.read(t, sid, ctx.prov(nid, rule.rule_id, sid, t)))
    return t


def _unary(ctx, nid, rule):
    o = _lower(ctx, ctx.view.kids(nid)["operand"])
    t = ctx.new_temp()
    ctx.emit(ir.unary(t, ctx.view.node(nid).operator, o, ctx.prov(nid, rule.rule_id, None, t)))
    return t


def _binary(ctx, nid, rule):
    kids = ctx.view.kids(nid)
    left = _lower(ctx, kids["left"])
    right = _lower(ctx, kids["right"])
    t = ctx.new_temp()
    ctx.emit(ir.binary(t, left, ctx.view.node(nid).operator, right, ctx.prov(nid, rule.rule_id, None, t)))
    return t


_HANDLERS = {
    "R_PROGRAM": _statements, "R_STMTLIST": _statements, "R_BLOCK": _statements, "R_DECL": _decl, "R_ASSIGN": _assign, "R_PRINT": _print, "R_IF": _if,
    "R_LIT_INT": _lit, "R_LIT_BOOL": _lit, "R_IDENT": _ident, "R_UNARY": _unary, "R_BINARY": _binary,
}
assert set(_HANDLERS) == set(RULE_BY_ID), "every rule in the table has exactly one handler"

LOWERED = "LOWERED"
BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class LoweringResult:
    status: str                      # LOWERED | BLOCKED
    view: hand.LoweringView
    unit: ir.IRUnit | None = None
    reasons: tuple[str, ...] = ()
    blocked_status: str | None = None

    @property
    def lowered(self) -> bool:
        return self.status == LOWERED


def lower_view(view: hand.LoweringView, policy: LoweringPolicy = DEFAULT_POLICY) -> LoweringResult:
    if not view.ready:
        return LoweringResult(BLOCKED, view, None, view.reasons, view.status)
    ctx = LoweringContext(view, policy)
    _lower(ctx, view.order()[0])
    return LoweringResult(LOWERED, view, ir.IRUnit(tuple(ctx.instructions), view.symbols))


@lru_cache(maxsize=256)
def lower_source(source: str, policy: LoweringPolicy = DEFAULT_POLICY) -> LoweringResult:
    return lower_view(hand.build_view(source), policy)


def rule_rows() -> list[dict]:
    return [{"Rule": r.rule_id, "Node kind": r.node_kind, "Emits": ", ".join(r.emits) or "(nothing)", "What it does": r.summary} for r in LOWERING_RULES]
