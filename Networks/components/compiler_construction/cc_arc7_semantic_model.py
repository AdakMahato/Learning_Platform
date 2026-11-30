"""Compiler Construction Arc 7's authoritative ForgeLang V1 semantic
analyzer: ONE pure-Python engine (no Streamlit) whose `SemanticProgram`
result feeds every Arc 7 mission, visual, and Sandbox tool.

Observable pass sequence (Part 20), each pass consuming the previous pass's
REAL output:

    AST                       (cc_arc7_language_v1.parse_v1)
     -> build_scopes          scope tree + node -> enclosing-scope map
     -> collect_declarations  symbols in source order (duplicates flagged,
                              shadowing recorded, visibility_start set)
     -> resolve_names         name occurrences + bindings, lookup evidence
     -> infer_expression_types  a TypeResult for every expression node
     -> check_statements      contextual constraints (initializer,
                              assignment, condition, print)
     -> build_diagnostics     PRIMARY / DEPENDENT diagnostics, ordered
     -> SemanticProgram

Policies (documented decisions, Part 8.6/9/11/24):

  * VISIBILITY IS SOURCE-ORDERED. A declaration's symbol becomes visible at
    the END of its declaration statement (`visibility_start` = offset just
    past the `;`) and stays visible to the end of its owning scope, including
    inner scopes. So `int x = x + 1;` cannot see its own `x`, and a use
    before the declaration cannot see it either. Lookup never sees an
    unordered pre-collected map.
  * DUPLICATES: the FIRST declaration in a scope is the canonical symbol;
    a later same-scope declaration is recorded as a symbol with status
    DUPLICATE_REJECTED and `duplicate_of=<canonical id>`. It is never
    registered for lookup, so uses always bind to the canonical symbol.
    Duplicates are NOT shadows: shadowing is only a NESTED-scope relation.
  * UNKNOWN is an internal value. An unresolved name or an invalid
    operator application yields UNKNOWN, never an invented concrete type;
    dependent checks become DEPENDENT diagnostics (or are suppressed).
  * IDs are deterministic: scopes `SC0..` (pre-order), symbols `SY1..`
    (source order), occurrences `O1..`, bindings `B1..`, diagnostics `D1..`
    (sorted by source position), AST nodes `N0..` (pre-order). No global
    counters.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_language_v1 as lang
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction.cc_arc3_ast_model import (
    Program, Declaration, Assignment, Print, BinaryExpression, Identifier, IntegerLiteral,
)

Span = tuple[int, int]

SEMANTIC_STATUS_NOT_ANALYZED = "NOT_ANALYZED"
SEMANTIC_STATUS_CLEAN = "ANALYSIS_COMPLETED_CLEAN"
SEMANTIC_STATUS_WITH_ERRORS = "ANALYSIS_COMPLETED_WITH_ERRORS"

SUPPORTED_LANGUAGE_VERSIONS = (lang.LANGUAGE_VERSION_V1,)

PHASES: tuple[str, ...] = ("AST", "SCOPES", "DECLARATIONS", "BINDINGS", "TYPES", "DIAGNOSTICS", "RESULT")

# Symbol statuses
SYMBOL_CANONICAL = "CANONICAL"
SYMBOL_DUPLICATE_REJECTED = "DUPLICATE_REJECTED"

# Occurrence roles
ROLE_DECLARATION = "DECLARATION"
ROLE_USE = "USE"
ROLE_ASSIGN_TARGET = "ASSIGN_TARGET"

# Lookup step outcomes
STEP_FOUND = "FOUND"
STEP_NOT_FOUND = "NOT_FOUND"
STEP_NOT_YET_VISIBLE = "NOT_YET_VISIBLE"

FAIL_UNDECLARED = "UNDECLARED"
FAIL_USE_BEFORE_DECLARATION = "USE_BEFORE_DECLARATION"

# Diagnostic categories
CAT_UNDECLARED = "UNDECLARED_IDENTIFIER"
CAT_USE_BEFORE = "USE_BEFORE_DECLARATION"
CAT_DUPLICATE = "DUPLICATE_DECLARATION"
CAT_TYPE_MISMATCH = "TYPE_MISMATCH"
CAT_OPERATOR = "INVALID_OPERATOR_OPERANDS"
CAT_CONDITION = "INVALID_CONDITION_TYPE"
CAT_ASSIGNMENT = "INVALID_ASSIGNMENT"
CAT_DEPENDENT = "UNVERIFIABLE_DEPENDENCY"
DIAGNOSTIC_CATEGORIES = (CAT_UNDECLARED, CAT_USE_BEFORE, CAT_DUPLICATE, CAT_TYPE_MISMATCH,
                         CAT_OPERATOR, CAT_CONDITION, CAT_ASSIGNMENT, CAT_DEPENDENT)

DEP_PRIMARY = "PRIMARY"
DEP_DEPENDENT = "DEPENDENT"

MAX_TRACE_EVENTS = 400


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Scope:
    scope_id: str
    parent_scope_id: str | None
    depth: int
    kind: str                    # "global" | "block"
    origin: str                  # "program" | "block" | "if-then" | "if-else"
    span: Span
    node_id: str                 # Program / Block node that owns this scope
    symbol_ids: tuple[str, ...] = ()   # every symbol declared in this scope, source order (incl. duplicates)


@dataclass(frozen=True)
class Symbol:
    symbol_id: str
    name: str
    declared_type: str
    scope_id: str
    declaration_node_id: str
    declaration_span: Span        # the declared NAME's span
    statement_span: Span
    visibility_start: int         # offset at which this symbol becomes visible
    visibility_end: int           # end of the owning scope
    status: str = SYMBOL_CANONICAL
    duplicate_of: str | None = None
    shadowed_symbol_id: str | None = None
    reference_ids: tuple[str, ...] = ()   # binding ids of uses bound to this symbol


@dataclass(frozen=True)
class LookupStep:
    scope_id: str
    outcome: str                 # FOUND | NOT_FOUND | NOT_YET_VISIBLE
    symbol_id: str | None = None


@dataclass(frozen=True)
class LookupEvidence:
    name: str
    from_scope_id: str
    offset: int
    steps: tuple[LookupStep, ...]
    matched_symbol_id: str | None
    failure_reason: str | None

    @property
    def searched_scopes(self) -> tuple[str, ...]:
        return tuple(s.scope_id for s in self.steps)


@dataclass(frozen=True)
class Occurrence:
    occurrence_id: str
    node_id: str
    name: str
    role: str
    span: Span
    scope_id: str
    symbol_id: str | None        # declaration: its own symbol; use: the bound symbol (None if unresolved)


@dataclass(frozen=True)
class Binding:
    binding_id: str
    occurrence_id: str
    use_node_id: str
    name: str
    symbol_id: str | None
    declaration_node_id: str | None
    failure_reason: str | None
    lookup: LookupEvidence


@dataclass(frozen=True)
class TypeResult:
    node_id: str
    type: str                    # int | bool | UNKNOWN
    operator: str | None
    operand_types: tuple[str, ...]
    rule_id: str | None
    status: str                  # VALID | INVALID | INDETERMINATE
    operand_node_ids: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class StatementResult:
    node_id: str
    kind: str                    # VarDeclaration | Assignment | Print | IfStatement
    check: str                   # initializer | assignment | print | condition
    status: str                  # OK | ERROR | UNVERIFIABLE
    expression_node_id: str | None
    expected: str | None
    actual: str | None
    span: Span | None
    detail: str = ""


@dataclass(frozen=True)
class Diagnostic:
    diagnostic_id: str
    category: str
    severity: str
    message: str
    span: Span
    primary_node_id: str
    expected: str | None
    actual: str | None
    related_symbol_id: str | None
    related_scope_id: str | None
    cause: str
    dependency_status: str       # PRIMARY | DEPENDENT
    caused_by: tuple[str, ...]   # diagnostic ids (DEPENDENT only)
    fact: str
    suggestion: str | None


@dataclass(frozen=True)
class TraceEvent:
    index: int
    phase: str
    kind: str
    node_id: str | None
    scope_id: str | None
    symbol_id: str | None
    detail: str


@dataclass(frozen=True)
class SemanticProgram:
    source: str
    language_version: str
    rules_version: str
    parser: lang.V1ParseResult
    semantic_status: str
    ast: Any | None
    node_index: dict
    node_scope: dict
    scopes: tuple[Scope, ...] = ()
    symbols: tuple[Symbol, ...] = ()
    occurrences: tuple[Occurrence, ...] = ()
    bindings: tuple[Binding, ...] = ()
    expression_types: dict = field(default_factory=dict)
    statement_results: tuple[StatementResult, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()
    trace: tuple[TraceEvent, ...] = ()
    trace_truncated: bool = False
    note: str = ""

    @property
    def parser_status(self) -> str:
        return self.parser.parser_status

    @property
    def analyzed(self) -> bool:
        return self.semantic_status != SEMANTIC_STATUS_NOT_ANALYZED


# ---------------------------------------------------------------------------
# Trace recorder (bounded; Part 21)
# ---------------------------------------------------------------------------


class _Trace:
    def __init__(self, limit: int = MAX_TRACE_EVENTS):
        self.events: list[TraceEvent] = []
        self.limit = limit
        self.truncated = False

    def add(self, phase: str, kind: str, detail: str, node_id: str | None = None,
            scope_id: str | None = None, symbol_id: str | None = None) -> None:
        if len(self.events) >= self.limit:
            self.truncated = True
            return
        self.events.append(TraceEvent(len(self.events), phase, kind, node_id, scope_id, symbol_id, detail))


# ---------------------------------------------------------------------------
# Pass 1: scopes
# ---------------------------------------------------------------------------


def build_scopes(program: Program, source: str, trace: _Trace | None = None) -> tuple[tuple[Scope, ...], dict]:
    """Scope tree (pre-order ids) + `node_scope`: node id -> the scope the
    node's content lives in (a Block node maps to the scope IT opens)."""
    trace = trace or _Trace()
    scopes: list[Scope] = []
    node_scope: dict[str, str] = {}

    def new_scope(parent: str | None, depth: int, kind: str, origin: str, span: Span, node_id: str) -> str:
        sid = f"SC{len(scopes)}"
        scopes.append(Scope(sid, parent, depth, kind, origin, span, node_id))
        trace.add("SCOPES", "ENTER_SCOPE", f"enter {origin} scope {sid} (depth {depth})", node_id, sid)
        return sid

    def visit(node, scope_id: str, origin: str = "block") -> None:
        node_scope[node.node_id] = scope_id
        if isinstance(node, ast1.IfStatement):
            visit(node.condition, scope_id)
            visit_block(node.then_block, scope_id, "if-then")
            if node.else_block is not None:
                visit_block(node.else_block, scope_id, "if-else")
            return
        if isinstance(node, ast1.Block):
            raise AssertionError("blocks are entered via visit_block")
        for c in ast1.children_of(node):
            if isinstance(c, ast1.Block):
                visit_block(c, scope_id, "block")
            else:
                visit(c, scope_id)

    def visit_block(block: ast1.Block, parent_id: str, origin: str) -> None:
        parent = next(s for s in scopes if s.scope_id == parent_id)
        sid = new_scope(parent_id, parent.depth + 1, "block", origin, block.span or (0, len(source)), block.node_id)
        node_scope[block.node_id] = sid
        for stmt in block.statements:
            if isinstance(stmt, ast1.Block):
                visit_block(stmt, sid, "block")
            else:
                visit(stmt, sid)
        trace.add("SCOPES", "EXIT_SCOPE", f"exit scope {sid}", block.node_id, sid)

    g = new_scope(None, 0, "global", "program", program.span or (0, len(source)), program.node_id)
    node_scope[program.node_id] = g
    for stmt in program.statements:
        if isinstance(stmt, ast1.Block):
            visit_block(stmt, g, "block")
        else:
            visit(stmt, g)
    trace.add("SCOPES", "EXIT_SCOPE", f"exit scope {g}", program.node_id, g)
    return tuple(scopes), node_scope


def scope_by_id(scopes: tuple[Scope, ...], scope_id: str) -> Scope:
    return next(s for s in scopes if s.scope_id == scope_id)


def scope_chain(scopes: tuple[Scope, ...], scope_id: str) -> tuple[str, ...]:
    """Innermost-first lookup chain: scope, parent, ..., global."""
    by_id = {s.scope_id: s for s in scopes}
    chain = []
    cur: str | None = scope_id
    while cur is not None:
        chain.append(cur)
        cur = by_id[cur].parent_scope_id
    return tuple(chain)


# ---------------------------------------------------------------------------
# Pass 2: declarations
# ---------------------------------------------------------------------------


def collect_declarations(program: Program, scopes: tuple[Scope, ...], node_scope: dict,
                         trace: _Trace | None = None) -> tuple[tuple[Scope, ...], tuple[Symbol, ...]]:
    trace = trace or _Trace()
    by_id = {s.scope_id: s for s in scopes}
    symbols: list[Symbol] = []
    canonical: dict[tuple[str, str], Symbol] = {}   # (scope_id, name) -> canonical symbol

    for node in ast1.walk(program):
        if not isinstance(node, ast1.VarDeclaration):
            continue
        sid = node_scope[node.node_id]
        scope = by_id[sid]
        symbol_id = f"SY{len(symbols) + 1}"
        base = dict(
            symbol_id=symbol_id, name=node.name, declared_type=node.declared_type, scope_id=sid,
            declaration_node_id=node.node_id, declaration_span=node.name_span or node.span,
            statement_span=node.span, visibility_start=node.span[1], visibility_end=scope.span[1],
        )
        first = canonical.get((sid, node.name))
        if first is not None:
            sym = Symbol(**base, status=SYMBOL_DUPLICATE_REJECTED, duplicate_of=first.symbol_id)
            trace.add("DECLARATIONS", "DUPLICATE_DECLARATION",
                      f"`{node.name}` is already declared in {sid} as {first.symbol_id}; {symbol_id} rejected",
                      node.node_id, sid, symbol_id)
        else:
            shadowed = None
            for anc in scope_chain(scopes, sid)[1:]:
                cand = canonical.get((anc, node.name))
                if cand is not None and cand.visibility_start <= node.span[0]:
                    shadowed = cand.symbol_id
                    break
            sym = Symbol(**base, shadowed_symbol_id=shadowed)
            canonical[(sid, node.name)] = sym
            trace.add("DECLARATIONS", "DECLARE_SYMBOL",
                      f"declare {symbol_id}: {node.name} : {node.declared_type} in {sid}"
                      + (f" (shadows {shadowed})" if shadowed else ""), node.node_id, sid, symbol_id)
        symbols.append(sym)

    per_scope: dict[str, list[str]] = {}
    for s in symbols:
        per_scope.setdefault(s.scope_id, []).append(s.symbol_id)
    new_scopes = tuple(replace(s, symbol_ids=tuple(per_scope.get(s.scope_id, ()))) for s in scopes)
    return new_scopes, tuple(symbols)


# ---------------------------------------------------------------------------
# Pass 3: lookup + name resolution
# ---------------------------------------------------------------------------


def lookup_name(scopes: tuple[Scope, ...], symbols: tuple[Symbol, ...], name: str,
                from_scope_id: str, offset: int) -> LookupEvidence:
    """Deterministic lexical lookup with full evidence: walk the scope
    chain innermost-first; in each scope only the CANONICAL symbol of that
    name counts, and only if it has already become visible at `offset`."""
    steps: list[LookupStep] = []
    saw_future = False
    for sid in scope_chain(scopes, from_scope_id):
        cand = next((s for s in symbols if s.scope_id == sid and s.name == name and s.status == SYMBOL_CANONICAL), None)
        if cand is None:
            steps.append(LookupStep(sid, STEP_NOT_FOUND))
        elif cand.visibility_start <= offset:
            steps.append(LookupStep(sid, STEP_FOUND, cand.symbol_id))
            return LookupEvidence(name, from_scope_id, offset, tuple(steps), cand.symbol_id, None)
        else:
            saw_future = True
            steps.append(LookupStep(sid, STEP_NOT_YET_VISIBLE, cand.symbol_id))
    reason = FAIL_USE_BEFORE_DECLARATION if saw_future else FAIL_UNDECLARED
    return LookupEvidence(name, from_scope_id, offset, tuple(steps), None, reason)


def visible_symbols(scopes: tuple[Scope, ...], symbols: tuple[Symbol, ...], scope_id: str, offset: int) -> tuple[Symbol, ...]:
    """Symbols a lookup from (scope_id, offset) would find, one per name
    (the innermost visible declaration wins - the others are shadowed)."""
    seen: dict[str, Symbol] = {}
    for sid in scope_chain(scopes, scope_id):
        for s in symbols:
            if s.scope_id == sid and s.status == SYMBOL_CANONICAL and s.visibility_start <= offset and s.name not in seen:
                seen[s.name] = s
    return tuple(seen.values())


def resolve_names(program: Program, scopes: tuple[Scope, ...], symbols: tuple[Symbol, ...], node_scope: dict,
                  trace: _Trace | None = None) -> tuple[tuple[Symbol, ...], tuple[Occurrence, ...], tuple[Binding, ...]]:
    trace = trace or _Trace()
    symbol_of_decl = {s.declaration_node_id: s for s in symbols}
    raw: list[tuple[int, str, str, str, Span, str]] = []   # (start, node_id, name, role, span, scope)
    for node in ast1.walk(program):
        sid = node_scope[node.node_id]
        if isinstance(node, ast1.VarDeclaration):
            raw.append((node.name_span[0], node.node_id, node.name, ROLE_DECLARATION, node.name_span, sid))
        elif isinstance(node, ast1.TargetedAssignment):
            raw.append((node.target_span[0], node.node_id, node.target, ROLE_ASSIGN_TARGET, node.target_span, sid))
        elif isinstance(node, Identifier):
            raw.append((node.span[0], node.node_id, node.name, ROLE_USE, node.span, sid))
    raw.sort(key=lambda r: (r[0], r[3] != ROLE_DECLARATION))

    occurrences: list[Occurrence] = []
    bindings: list[Binding] = []
    refs: dict[str, list[str]] = {}
    for start, node_id, name, role, span, sid in raw:
        occ_id = f"O{len(occurrences) + 1}"
        if role == ROLE_DECLARATION:
            occurrences.append(Occurrence(occ_id, node_id, name, role, span, sid, symbol_of_decl[node_id].symbol_id))
            continue
        trace.add("BINDINGS", "LOOKUP_START", f"look up `{name}` from {sid} at offset {span[0]}", node_id, sid)
        ev = lookup_name(scopes, symbols, name, sid, span[0])
        for step in ev.steps:
            trace.add("BINDINGS", "LOOKUP_SCOPE", f"search {step.scope_id}: {step.outcome}", node_id, step.scope_id, step.symbol_id)
        bid = f"B{len(bindings) + 1}"
        if ev.matched_symbol_id is not None:
            sym = next(s for s in symbols if s.symbol_id == ev.matched_symbol_id)
            bindings.append(Binding(bid, occ_id, node_id, name, sym.symbol_id, sym.declaration_node_id, None, ev))
            refs.setdefault(sym.symbol_id, []).append(bid)
            trace.add("BINDINGS", "LOOKUP_SUCCESS", f"`{name}` -> {sym.symbol_id}", node_id, sym.scope_id, sym.symbol_id)
            trace.add("BINDINGS", "BIND_USE", f"bind {occ_id} to {sym.symbol_id}", node_id, sid, sym.symbol_id)
            occurrences.append(Occurrence(occ_id, node_id, name, role, span, sid, sym.symbol_id))
        else:
            bindings.append(Binding(bid, occ_id, node_id, name, None, None, ev.failure_reason, ev))
            trace.add("BINDINGS", "LOOKUP_FAILURE", f"`{name}` unresolved ({ev.failure_reason})", node_id, sid)
            occurrences.append(Occurrence(occ_id, node_id, name, role, span, sid, None))
    new_symbols = tuple(replace(s, reference_ids=tuple(refs.get(s.symbol_id, ()))) for s in symbols)
    return new_symbols, tuple(occurrences), tuple(bindings)


# ---------------------------------------------------------------------------
# Pass 4: expression types
# ---------------------------------------------------------------------------


def infer_expression_types(program: Program, bindings: tuple[Binding, ...], symbols: tuple[Symbol, ...],
                           trace: _Trace | None = None) -> dict[str, TypeResult]:
    trace = trace or _Trace()
    sym_by_id = {s.symbol_id: s for s in symbols}
    binding_by_node = {b.use_node_id: b for b in bindings}
    results: dict[str, TypeResult] = {}

    def infer(node) -> TypeResult:
        nid = node.node_id
        if isinstance(node, IntegerLiteral):
            r = TypeResult(nid, rules.INT, None, (), "LIT_INT", rules.STATUS_VALID)
            trace.add("TYPES", "TYPE_LITERAL", f"integer literal {node.value} : int", nid)
        elif isinstance(node, ast1.BooleanLiteral):
            r = TypeResult(nid, rules.BOOL, None, (), "LIT_BOOL", rules.STATUS_VALID)
            trace.add("TYPES", "TYPE_LITERAL", f"boolean literal {str(node.value).lower()} : bool", nid)
        elif isinstance(node, Identifier):
            b = binding_by_node.get(nid)
            if b is not None and b.symbol_id is not None:
                t = sym_by_id[b.symbol_id].declared_type
                r = TypeResult(nid, t, None, (), "IDENT_FROM_SYMBOL", rules.STATUS_VALID, note=f"type of {b.symbol_id}")
                trace.add("TYPES", "TYPE_LOOKUP", f"`{node.name}` : {t} (from {b.symbol_id})", nid, None, b.symbol_id)
            else:
                r = TypeResult(nid, rules.UNKNOWN, None, (), "IDENT_UNRESOLVED", rules.STATUS_INDETERMINATE,
                               note="the name could not be resolved, so its type cannot be established")
                trace.add("TYPES", "TYPE_LOOKUP", f"`{node.name}` : unresolved", nid)
        elif isinstance(node, BinaryExpression):
            left, right = infer(node.left), infer(node.right)
            app = rules.apply_operator(node.operator, (left.type, right.type))
            r = TypeResult(nid, app.result_type, node.operator, app.operand_types, app.rule_id, app.status,
                           (node.left.node_id, node.right.node_id))
            trace.add("TYPES", "TYPE_OPERATOR",
                      f"{node.operator} over ({rules.display_type(left.type)}, {rules.display_type(right.type)}): {app.status}"
                      + (f" via {app.rule_id}" if app.rule_id else ""), nid)
        elif isinstance(node, ast1.UnaryExpression):
            operand = infer(node.operand)
            app = rules.apply_operator(node.operator, (operand.type,))
            r = TypeResult(nid, app.result_type, node.operator, app.operand_types, app.rule_id, app.status, (node.operand.node_id,))
            trace.add("TYPES", "TYPE_OPERATOR",
                      f"{node.operator} over ({rules.display_type(operand.type)}): {app.status}"
                      + (f" via {app.rule_id}" if app.rule_id else ""), nid)
        else:
            raise ValueError(f"not an expression node: {node.kind}")
        results[nid] = r
        return r

    for node in ast1.walk(program):
        if isinstance(node, (Declaration, Assignment, Print)):
            root = node.initializer if isinstance(node, Declaration) else node.value
            if root is not None:
                infer(root)
        elif isinstance(node, ast1.IfStatement):
            infer(node.condition)
    return results


# ---------------------------------------------------------------------------
# Pass 5: statement / context checks
# ---------------------------------------------------------------------------


def check_statements(program: Program, bindings: tuple[Binding, ...], symbols: tuple[Symbol, ...],
                     types: dict[str, TypeResult], trace: _Trace | None = None) -> tuple[StatementResult, ...]:
    trace = trace or _Trace()
    sym_by_id = {s.symbol_id: s for s in symbols}
    binding_by_node = {b.use_node_id: b for b in bindings}
    out: list[StatementResult] = []
    for node in ast1.walk(program):
        if isinstance(node, ast1.VarDeclaration):
            t = types[node.initializer.node_id]
            status = rules.assignment_compatible(node.declared_type, t.type)
            res = StatementResult(node.node_id, "VarDeclaration", "initializer",
                                  {rules.STATUS_VALID: "OK", rules.STATUS_INVALID: "ERROR", rules.STATUS_INDETERMINATE: "UNVERIFIABLE"}[status],
                                  node.initializer.node_id, node.declared_type, t.type, node.initializer.span,
                                  f"initializer type {rules.display_type(t.type)} vs declared {node.declared_type}")
            trace.add("TYPES", "TYPE_ASSIGNMENT", res.detail + f": {res.status}", node.node_id)
        elif isinstance(node, ast1.TargetedAssignment):
            b = binding_by_node.get(node.node_id)
            t = types[node.value.node_id]
            if b is None or b.symbol_id is None:
                res = StatementResult(node.node_id, "Assignment", "assignment", "UNVERIFIABLE", node.value.node_id, None, t.type,
                                      node.span, "assignment target is unresolved, so the assignment cannot be checked")
            else:
                declared = sym_by_id[b.symbol_id].declared_type
                status = rules.assignment_compatible(declared, t.type)
                res = StatementResult(node.node_id, "Assignment", "assignment",
                                      {rules.STATUS_VALID: "OK", rules.STATUS_INVALID: "ERROR", rules.STATUS_INDETERMINATE: "UNVERIFIABLE"}[status],
                                      node.value.node_id, declared, t.type, node.value.span,
                                      f"assigned type {rules.display_type(t.type)} vs target {declared}")
            trace.add("TYPES", "TYPE_ASSIGNMENT", res.detail + f": {res.status}", node.node_id)
        elif isinstance(node, Print):
            t = types[node.value.node_id]
            res = StatementResult(node.node_id, "Print", "print", "OK" if t.type != rules.UNKNOWN else "UNVERIFIABLE",
                                  node.value.node_id, "int or bool", t.type, node.value.span, "print accepts int or bool")
        elif isinstance(node, ast1.IfStatement):
            t = types[node.condition.node_id]
            status = rules.condition_status(t.type)
            res = StatementResult(node.node_id, "IfStatement", "condition",
                                  {rules.STATUS_VALID: "OK", rules.STATUS_INVALID: "ERROR", rules.STATUS_INDETERMINATE: "UNVERIFIABLE"}[status],
                                  node.condition.node_id, rules.BOOL, t.type, node.condition.span,
                                  f"condition type {rules.display_type(t.type)} (bool required)")
            trace.add("TYPES", "CHECK_CONDITION", res.detail + f": {res.status}", node.node_id)
        else:
            continue
        out.append(res)
    return tuple(out)


# ---------------------------------------------------------------------------
# Pass 6: diagnostics
# ---------------------------------------------------------------------------


def _subtree_ids(node) -> set[str]:
    return {n.node_id for n in ast1.walk(node)}


@dataclass
class _RawDiag:
    key: str
    category: str
    message: str
    span: Span
    primary_node_id: str
    expected: str | None
    actual: str | None
    related_symbol_id: str | None
    related_scope_id: str | None
    cause: str
    dependency: str
    caused_by_keys: tuple[str, ...]
    fact: str
    suggestion: str | None


def _cat_rank(cat: str) -> int:
    return DIAGNOSTIC_CATEGORIES.index(cat)


def build_diagnostics(source: str, program: Program, scopes: tuple[Scope, ...], symbols: tuple[Symbol, ...],
                      occurrences: tuple[Occurrence, ...], bindings: tuple[Binding, ...],
                      types: dict[str, TypeResult], statements: tuple[StatementResult, ...],
                      node_index: dict, trace: _Trace | None = None) -> tuple[Diagnostic, ...]:
    trace = trace or _Trace()
    raws: list[_RawDiag] = []
    sym_by_id = {s.symbol_id: s for s in symbols}
    occ_by_node: dict[str, list[Occurrence]] = {}
    for o in occurrences:
        occ_by_node.setdefault(o.node_id, []).append(o)

    # 1) duplicate declarations
    for s in symbols:
        if s.status != SYMBOL_DUPLICATE_REJECTED:
            continue
        first = sym_by_id[s.duplicate_of]
        fl, fc = ast1.line_col(source, first.declaration_span[0])
        raws.append(_RawDiag(
            f"dup:{s.symbol_id}", CAT_DUPLICATE,
            f"`{s.name}` is already declared in this scope (first declared at line {fl}, column {fc}).",
            s.declaration_span, s.declaration_node_id, "a name not yet declared in this scope", f"`{s.name}` already declared",
            first.symbol_id, s.scope_id,
            "two declarations of the same name in one scope", DEP_PRIMARY, (),
            f"scope {s.scope_id} already owns {first.symbol_id} named `{s.name}`; {s.symbol_id} was rejected",
            "Rename one declaration, or remove the repeated one."))

    # 2) unresolved names
    for b in bindings:
        if b.symbol_id is not None:
            continue
        occ = next(o for o in occurrences if o.occurrence_id == b.occurrence_id)
        if b.failure_reason == FAIL_USE_BEFORE_DECLARATION:
            future = next((st.symbol_id for st in b.lookup.steps if st.outcome == STEP_NOT_YET_VISIBLE), None)
            raws.append(_RawDiag(
                f"use:{b.binding_id}", CAT_USE_BEFORE,
                f"`{b.name}` is used before its declaration becomes visible.",
                occ.span, b.use_node_id, "a declaration visible at this point", "no visible declaration yet",
                future, occ.scope_id,
                "a matching declaration exists but only becomes visible after this use (declarations take effect at the end of their statement)",
                DEP_PRIMARY, (),
                f"lookup of `{b.name}` from {occ.scope_id} found {future} but it is not yet visible at offset {occ.span[0]}",
                "Move the declaration before this use, or use a different name."))
        else:
            raws.append(_RawDiag(
                f"use:{b.binding_id}", CAT_UNDECLARED,
                f"`{b.name}` is not declared in any visible scope.",
                occ.span, b.use_node_id, "a visible declaration", "no declaration found",
                None, occ.scope_id,
                "no scope in the lookup chain declares this name", DEP_PRIMARY, (),
                f"searched {', '.join(b.lookup.searched_scopes)}; no declaration of `{b.name}`",
                f"Declare `{b.name}` before this use, or check the spelling."))

    # 3) invalid operator applications
    for nid, tr in types.items():
        if tr.status != rules.STATUS_INVALID or tr.operator is None:
            continue
        node = node_index[nid]
        shown = ", ".join(rules.display_type(t) for t in tr.operand_types)
        app = rules.apply_operator(tr.operator, tr.operand_types)
        expected = " | ".join(app.expected_signatures)
        raws.append(_RawDiag(
            f"op:{nid}", CAT_OPERATOR,
            f"operator `{tr.operator}` cannot be applied to ({shown}).",
            node.span, nid, expected, f"operand types ({shown})", None, None,
            "no type rule matches these operand types", DEP_PRIMARY, (),
            f"operand types ({shown}); rules for `{tr.operator}`: {expected}",
            None))

    # 4) contextual checks
    for st in statements:
        if st.status != "ERROR":
            continue
        node = node_index[st.node_id]
        if st.check == "initializer":
            decl = node
            raws.append(_RawDiag(
                f"ctx:{st.node_id}", CAT_TYPE_MISMATCH,
                f"initializer has type {rules.display_type(st.actual)} but `{decl.name}` is declared {st.expected}.",
                st.span, st.expression_node_id, st.expected, st.actual,
                next((s.symbol_id for s in symbols if s.declaration_node_id == decl.node_id), None),
                next((s.scope_id for s in symbols if s.declaration_node_id == decl.node_id), None),
                "an assignment needs exactly the declared type; ForgeLang has no implicit conversion", DEP_PRIMARY, (),
                f"initializer has type {rules.display_type(st.actual)}; declaration requires {st.expected}",
                f"Optional suggestion: change the declared type to {st.actual}, or change the initializer to an {st.expected} expression."))
        elif st.check == "assignment":
            raws.append(_RawDiag(
                f"ctx:{st.node_id}", CAT_ASSIGNMENT,
                f"cannot assign a value of type {rules.display_type(st.actual)} to `{node.target}` (declared {st.expected}).",
                st.span, st.expression_node_id, st.expected, st.actual,
                next((b.symbol_id for b in bindings if b.use_node_id == st.node_id), None),
                None,
                "an assignment needs exactly the target's declared type", DEP_PRIMARY, (),
                f"assigned value has type {rules.display_type(st.actual)}; target requires {st.expected}",
                f"Optional suggestion: assign an {st.expected} expression to `{node.target}`."))
        elif st.check == "condition":
            raws.append(_RawDiag(
                f"ctx:{st.node_id}", CAT_CONDITION,
                f"an `if` condition must be bool but this expression has type {rules.display_type(st.actual)}.",
                st.span, st.expression_node_id, st.expected, st.actual, None, None,
                "conditions require a Boolean expression; there is no implicit conversion", DEP_PRIMARY, (),
                f"condition has type {rules.display_type(st.actual)}; if requires bool",
                "Optional suggestion: compare the value, e.g. use a relational operator."))

    # 5) dependent diagnostics: one per unverifiable statement whose blockage passes through other work
    primaries = list(raws)
    for st in statements:
        if st.status != "UNVERIFIABLE":
            continue
        node = node_index[st.node_id]
        root_id = st.expression_node_id
        subtree = _subtree_ids(node_index[root_id]) if root_id else set()
        causes = [r for r in primaries if r.primary_node_id in subtree or (st.check == "assignment" and r.primary_node_id == st.node_id)]
        if not causes:
            continue
        target_unresolved = st.check == "assignment" and st.expected is None
        if not target_unresolved and all(r.primary_node_id == root_id for r in causes):
            trace.add("DIAGNOSTICS", "SUPPRESS_DEPENDENT_DIAGNOSTIC",
                      f"{st.kind} check blocked directly by its own primary error; no extra diagnostic", st.node_id)
            continue
        what = {"initializer": "the initializer's type cannot be compared with the declared type",
                "assignment": "the assignment cannot be type-checked",
                "condition": "the condition's type cannot be checked",
                "print": "the printed expression's type cannot be established"}[st.check]
        span = node.span if target_unresolved else st.span
        raws.append(_RawDiag(
            f"dep:{st.node_id}", CAT_DEPENDENT,
            f"{what[0].upper()}{what[1:]} because an earlier error left part of it unresolved.",
            span, root_id or st.node_id, None, None, None, None,
            "a primary error upstream left an operand or target without a reliable type", DEP_DEPENDENT,
            tuple(r.key for r in causes),
            "type of this expression is unresolved (an internal analysis state, not a ForgeLang type)", None))
        trace.add("DIAGNOSTICS", "SUPPRESS_DEPENDENT_DIAGNOSTIC",
                  f"downstream checks of {st.kind} folded into one dependent diagnostic", st.node_id)

    by_key = {r.key: r for r in raws}

    def _order(r: _RawDiag) -> tuple:
        # A DEPENDENT diagnostic is listed right AFTER the last primary it
        # depends on, so the cause always reads before its consequence.
        if r.dependency == DEP_DEPENDENT and r.caused_by_keys:
            pos = max(by_key[k].span[0] for k in r.caused_by_keys)
            return (pos, 1, r.span[1], _cat_rank(r.category), r.key)
        return (r.span[0], 0, r.span[1], _cat_rank(r.category), r.key)

    raws.sort(key=_order)
    key_to_id = {r.key: f"D{i + 1}" for i, r in enumerate(raws)}
    out: list[Diagnostic] = []
    for r in raws:
        scope_id = r.related_scope_id
        out.append(Diagnostic(
            diagnostic_id=key_to_id[r.key], category=r.category, severity="ERROR", message=r.message, span=r.span,
            primary_node_id=r.primary_node_id, expected=r.expected, actual=r.actual,
            related_symbol_id=r.related_symbol_id, related_scope_id=scope_id, cause=r.cause,
            dependency_status=r.dependency, caused_by=tuple(key_to_id[k] for k in r.caused_by_keys),
            fact=r.fact, suggestion=r.suggestion))
        trace.add("DIAGNOSTICS", "EMIT_DIAGNOSTIC", f"{key_to_id[r.key]} {r.category} ({r.dependency})", r.primary_node_id)
    return tuple(out)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def rules_fingerprint() -> str:
    """Identity of the semantic rule set. A stored result computed under a
    different fingerprint must be treated as stale (Part 49)."""
    return f"{lang.LANGUAGE_VERSION_V1}/rules-{rules.RULES_VERSION}/{len(rules.ALL_RULES)}"


@lru_cache(maxsize=256)
def _analyze(source: str, language_version: str) -> SemanticProgram:
    parsed = lang.parse_v1(source)
    if language_version not in SUPPORTED_LANGUAGE_VERSIONS:
        return SemanticProgram(source, language_version, rules.RULES_VERSION, parsed, SEMANTIC_STATUS_NOT_ANALYZED, None, {}, {},
                               note=f"language version {language_version} has no semantic rules in this analyzer")
    if not parsed.ok:
        return SemanticProgram(source, language_version, rules.RULES_VERSION, parsed, SEMANTIC_STATUS_NOT_ANALYZED, None, {}, {},
                               note="the parser did not accept this source, so there is no AST to analyze")
    program = parsed.ast
    node_index = {n.node_id: n for n in ast1.walk(program)}
    trace = _Trace()
    scopes, node_scope = build_scopes(program, source, trace)
    scopes, symbols = collect_declarations(program, scopes, node_scope, trace)
    symbols, occurrences, bindings = resolve_names(program, scopes, symbols, node_scope, trace)
    types = infer_expression_types(program, bindings, symbols, trace)
    statements = check_statements(program, bindings, symbols, types, trace)
    diagnostics = build_diagnostics(source, program, scopes, symbols, occurrences, bindings, types, statements, node_index, trace)
    status = SEMANTIC_STATUS_WITH_ERRORS if diagnostics else SEMANTIC_STATUS_CLEAN
    return SemanticProgram(
        source=source, language_version=language_version, rules_version=rules.RULES_VERSION, parser=parsed,
        semantic_status=status, ast=program, node_index=node_index, node_scope=node_scope, scopes=scopes, symbols=symbols,
        occurrences=occurrences, bindings=bindings, expression_types=types, statement_results=statements,
        diagnostics=diagnostics, trace=tuple(trace.events), trace_truncated=trace.truncated,
    )


def analyze_program(source: str, language_contract: dict[str, Any] | None = None) -> SemanticProgram:
    """The single semantic entry point: source text (+ optional
    materialized language contract) -> `SemanticProgram`. Pure and cached;
    the cache key is (source, language_version), so a changed source or
    version can never return a stale result."""
    version = (language_contract or {}).get("language_version", lang.LANGUAGE_VERSION_V1)
    return _analyze(source, version)


def is_current(sp: SemanticProgram, source: str, language_contract: dict[str, Any] | None = None) -> bool:
    version = (language_contract or {}).get("language_version", lang.LANGUAGE_VERSION_V1)
    return sp.source == source and sp.language_version == version and sp.rules_version == rules.RULES_VERSION


# ---------------------------------------------------------------------------
# Compact summary (what persistence stores - never the trace)
# ---------------------------------------------------------------------------


def summarize(sp: SemanticProgram) -> dict[str, Any]:
    return {
        "parser_status": sp.parser_status,
        "semantic_status": sp.semantic_status,
        "scope_count": len(sp.scopes),
        "symbol_count": len([s for s in sp.symbols if s.status == SYMBOL_CANONICAL]),
        "binding_count": len(sp.bindings),
        "diagnostic_count": len(sp.diagnostics),
        "primary_count": len([d for d in sp.diagnostics if d.dependency_status == DEP_PRIMARY]),
        "categories": sorted({d.category for d in sp.diagnostics}),
    }
