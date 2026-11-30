"""Compiler Construction Arc 7's controlled source-repair layer (Part 51/52).

The learner never types free-form code. They pick ONE edit from a bounded,
deterministically enumerated menu of source transformations
(`enumerate_edits`); `apply_edit` produces a SEPARATE repaired source
string (the original fixture is never mutated); the caller then re-runs the
REAL lexer -> parser -> AST -> semantic pipeline on the repaired source and
`compare_repair` reports what actually changed. A repair is "successful"
only by that re-analysis - never because the learner chose an expected
string.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction.cc_arc3_ast_model import BinaryExpression, Identifier

MAX_EDITS = 40

KIND_CHANGE_TYPE = "CHANGE_DECLARED_TYPE"
KIND_DELETE = "DELETE_STATEMENT"
KIND_RENAME = "RENAME_DECLARATION"
KIND_REPLACE_EXPR = "REPLACE_EXPRESSION"
KIND_INSERT_DECL = "INSERT_DECLARATION"
KIND_COMPARE = "COMPARE_CONDITION"


@dataclass(frozen=True)
class Edit:
    edit_id: str
    kind: str
    start: int
    end: int
    replacement: str
    label: str


def _lc(source: str, offset: int) -> str:
    line, col = ast1.line_col(source, offset)
    return f"line {line}"


def _free_name(source: str, base: str) -> str:
    n = 2
    while f"{base}{n}" in source:
        n += 1
    return f"{base}{n}"


def _statement_containing(sp: sm.SemanticProgram, node_id: str):
    """The innermost statement (a direct child of a Program/Block) whose span
    contains `node_id`'s span."""
    target = sp.node_index[node_id].span
    owners = [n for n in ast1.walk(sp.ast) if isinstance(n, (ast1.Block,)) or n is sp.ast]
    cands = []
    for owner in owners:
        for st in owner.statements:
            if st.span and target and st.span[0] <= target[0] and target[1] <= st.span[1]:
                cands.append(st)
    if not cands:
        return None
    # deepest containing statement wins (smallest span)
    return min(cands, key=lambda n: n.span[1] - n.span[0])


def enumerate_edits(sp: sm.SemanticProgram) -> tuple[Edit, ...]:
    """A deterministic, bounded menu of controlled edits for an ACCEPTED
    program: repairs relevant to its primary diagnostics first, then a few
    generally-available edits (so the menu never reveals the answer)."""
    if not sp.analyzed:
        return ()
    src = sp.source
    edits: list[Edit] = []
    seen: set[tuple[int, int, str]] = set()

    def add(kind: str, start: int, end: int, repl: str, label: str) -> None:
        key = (start, end, repl)
        if key in seen or len(edits) >= MAX_EDITS:
            return
        seen.add(key)
        edits.append(Edit(f"E{len(edits) + 1}", kind, start, end, repl, label))

    for d in sp.diagnostics:
        if d.dependency_status != sm.DEP_PRIMARY:
            continue
        node = sp.node_index.get(d.primary_node_id)
        if d.category in (sm.CAT_UNDECLARED, sm.CAT_USE_BEFORE):
            name = src[d.span[0]:d.span[1]]
            stmt = _statement_containing(sp, d.primary_node_id)
            if stmt is not None:
                for t, init in (("int", "0"), ("bool", "false")):
                    add(KIND_INSERT_DECL, stmt.span[0], stmt.span[0], f"{t} {name} = {init};\n",
                        f"Insert `{t} {name} = {init};` before the statement at {_lc(src, stmt.span[0])}")
        elif d.category == sm.CAT_DUPLICATE:
            sym = next((s for s in sp.symbols if s.declaration_node_id == d.primary_node_id), None)
            if sym is not None:
                add(KIND_RENAME, sym.declaration_span[0], sym.declaration_span[1], _free_name(src, sym.name),
                    f"Rename the repeated declaration of `{sym.name}` ({_lc(src, sym.declaration_span[0])}) to `{_free_name(src, sym.name)}`")
        elif d.category in (sm.CAT_TYPE_MISMATCH, sm.CAT_ASSIGNMENT):
            decl_type = d.expected or rules.INT
            lit = "0" if decl_type == rules.INT else "false"
            add(KIND_REPLACE_EXPR, d.span[0], d.span[1], lit,
                f"Replace `{src[d.span[0]:d.span[1]]}` ({_lc(src, d.span[0])}) with the {decl_type} literal `{lit}`")
        elif d.category == sm.CAT_CONDITION:
            text = src[d.span[0]:d.span[1]]
            add(KIND_COMPARE, d.span[0], d.span[1], f"{text} != 0",
                f"Turn the condition `{text}` ({_lc(src, d.span[0])}) into the comparison `{text} != 0`")
            add(KIND_REPLACE_EXPR, d.span[0], d.span[1], "true", f"Replace the condition `{text}` ({_lc(src, d.span[0])}) with `true`")
        elif d.category == sm.CAT_OPERATOR and isinstance(node, (BinaryExpression, ast1.UnaryExpression)):
            operands = [node.left, node.right] if isinstance(node, BinaryExpression) else [node.operand]
            tr = sp.expression_types.get(node.node_id)
            app = rules.apply_operator(tr.operator, tr.operand_types)
            for i in app.bad_operand_indices:
                opnd = operands[i]
                accepted = sorted({r.operand_types[i] for r in rules.rules_for_operator(tr.operator, len(operands))})
                for t in accepted:
                    lit = "1" if t == rules.INT else "true"
                    add(KIND_REPLACE_EXPR, opnd.span[0], opnd.span[1], lit,
                        f"Replace operand `{src[opnd.span[0]:opnd.span[1]]}` ({_lc(src, opnd.span[0])}) with the {t} literal `{lit}`")

    for n in ast1.walk(sp.ast):
        if isinstance(n, ast1.VarDeclaration):
            other = rules.BOOL if n.declared_type == rules.INT else rules.INT
            add(KIND_CHANGE_TYPE, n.type_span[0], n.type_span[1], other,
                f"Change the declared type of `{n.name}` ({_lc(src, n.span[0])}) to {other}")
            add(KIND_DELETE, n.span[0], n.span[1], "", f"Delete the declaration of `{n.name}` ({_lc(src, n.span[0])})")
    return tuple(edits)


def apply_edit(source: str, edit: Edit) -> str:
    """Return the repaired source as a NEW string (original untouched)."""
    return source[:edit.start] + edit.replacement + source[edit.end:]


def _signature(sp: sm.SemanticProgram, d: sm.Diagnostic) -> tuple[str, str]:
    return (d.category, sp.source[d.span[0]:d.span[1]])


@dataclass(frozen=True)
class RepairOutcome:
    parser_ok: bool
    before_status: str
    after_status: str
    before_primary: int
    after_primary: int
    resolved: tuple[tuple[str, str], ...]
    introduced: tuple[tuple[str, str], ...]

    @property
    def status_changed(self) -> bool:
        return self.before_status != self.after_status

    @property
    def improved(self) -> bool:
        """Fewer primary errors AND no new ones: a genuine repair."""
        return self.parser_ok and self.after_primary < self.before_primary and not self.introduced


def compare_repair(before: sm.SemanticProgram, after: sm.SemanticProgram) -> RepairOutcome:
    bp = [d for d in before.diagnostics if d.dependency_status == sm.DEP_PRIMARY]
    ap = [d for d in after.diagnostics if d.dependency_status == sm.DEP_PRIMARY]
    bsig = [_signature(before, d) for d in bp]
    asig = [_signature(after, d) for d in ap]
    resolved, introduced = list(bsig), []
    for s in asig:
        if s in resolved:
            resolved.remove(s)
        else:
            introduced.append(s)
    return RepairOutcome(after.analyzed, before.semantic_status, after.semantic_status, len(bp), len(ap),
                         tuple(resolved), tuple(introduced))
