"""Shared scaffolding for Arc 7's eight mission components.

`component(namespace, modes)` turns a `{mode_name: function(ctx)}` table
into the `(render, is_complete)` pair the visualization registry expects -
the same `render(config)` / `is_complete(instance_id)` contract every
earlier arc's mission components implement (mode chosen by
`config["mode"]`).

The option/label generators below derive every learner-facing choice and
every correct answer from a REAL `SemanticProgram` (Part 68): a mission
stage builds `Item`/`PItem` lists from the analyzer's output and hands them
to the shared task widgets in `cc_arc7_ui`. Nothing here authors a
symbol, type or diagnostic by hand.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction import cc_arc7_ui as ui


@dataclass
class Ctx:
    inst: str
    config: dict[str, Any]
    namespace: str

    def sp(self, fixture_id: str) -> sm.SemanticProgram:
        return sm.analyze_program(F.source_of(fixture_id))

    def header(self, icon: str, title: str, blurb: str = "") -> None:
        st.markdown(f"#### {icon} {title}")
        if blurb:
            st.markdown(blurb)

    def complete_if(self, condition: bool, text: str) -> None:
        if condition:
            ui.mark_done(self.inst, self.namespace)
        ui.done_caption(self.inst, self.namespace, text)

    @property
    def done(self) -> bool:
        return ui.is_done(self.inst, self.namespace)

    @property
    def shared(self) -> dict[str, Any]:
        """Mission-level state shared between this mission's stages
        (namespaced by the mission id, never a bare key)."""
        mission_id = self.inst.rsplit("_", 1)[0]
        return ui.state(f"{mission_id}_shared")

    def key(self, *parts: str) -> str:
        return ui.ns_key(self.inst, *parts)


def component(namespace: str, modes: dict[str, Callable[[Ctx], None]]):
    def render(config: dict[str, Any] | None = None) -> None:
        config = config or {}
        mode = config.get("mode")
        fn = modes.get(mode)
        if fn is None:
            st.error(f"Unknown {namespace} mode: '{mode}'")
            return
        fn(Ctx(ui.instance_of(config), config, namespace))

    def is_complete(instance_id: str) -> bool:
        return ui.is_done(instance_id, namespace)

    render.modes = modes  # type: ignore[attr-defined]  - lets content tests verify every YAML mode really exists
    return render, is_complete


def file_incident(key: str, title: str, category: str, case_id: str, sp: sm.SemanticProgram, assumption: str,
                  evidence: str, diagnosis: str, takeaway: str) -> str:
    """Append (idempotently, by stable key) one semantic incident to the
    SINGLE canonical Compiler Incident Log. The narrative fields carry facts
    the analyzer actually produced; nothing here is a second incident store."""
    from components.compiler_construction import cc_forge_state as forge
    return forge.record_incident_keyed(
        key, title, assumption, evidence, diagnosis, takeaway,
        details={"category": category, "case_id": case_id, "semantic_status": sp.semantic_status,
                 "primary_findings": sorted({d.category for d in sp.diagnostics if d.dependency_status == sm.DEP_PRIMARY}), "verified": True})


# ---------------------------------------------------------------------------
# Labels derived from the analyzer's output
# ---------------------------------------------------------------------------


def line_of(sp: sm.SemanticProgram, offset: int) -> int:
    return ast1.line_col(sp.source, offset)[0]


def symbol_labels(sp: sm.SemanticProgram) -> dict[str, str]:
    """symbol id -> a unique, learner-facing label (never the bare id)."""
    labels: dict[str, str] = {}
    seen: dict[str, int] = {}
    for s in sp.symbols:
        base = f"the `{s.name}` declared on line {line_of(sp, s.declaration_span[0])}"
        seen[base] = seen.get(base, 0) + 1
        labels[s.symbol_id] = base if seen[base] == 1 else f"{base} (column {ast1.line_col(sp.source, s.declaration_span[0])[1]})"
    return labels


UNRESOLVED_UNDECLARED = "unresolved - no declaration exists"
UNRESOLVED_LATER = "unresolved - declared, but not yet visible here"
NO_DECLARATION = "no declaration"


def bind_options(sp: sm.SemanticProgram, name: str | None = None, canonical_only: bool = True) -> tuple[str, ...]:
    labels = symbol_labels(sp)
    opts = [labels[s.symbol_id] for s in sp.symbols if (name is None or s.name == name) and (not canonical_only or s.status == sm.SYMBOL_CANONICAL)]
    return tuple(opts) + (UNRESOLVED_UNDECLARED, UNRESOLVED_LATER)


def bind_actual(sp: sm.SemanticProgram, b: sm.Binding) -> str:
    if b.symbol_id is not None:
        return symbol_labels(sp)[b.symbol_id]
    return UNRESOLVED_LATER if b.failure_reason == sm.FAIL_USE_BEFORE_DECLARATION else UNRESOLVED_UNDECLARED


def route_text(searched: tuple[str, ...]) -> str:
    """One canonical wording for a lookup route: 'SC2 only' / 'SC2 then SC1 then SC0'."""
    return f"{searched[0]} only" if len(searched) == 1 else " then ".join(searched)


def scope_label(sp: sm.SemanticProgram, sc: sm.Scope) -> str:
    if sc.kind == "global":
        return f"{sc.scope_id} - the global scope"
    return f"{sc.scope_id} - {sc.origin} block starting on line {line_of(sp, sc.span[0])}"


def scope_options(sp: sm.SemanticProgram) -> tuple[str, ...]:
    return tuple(scope_label(sp, s) for s in sp.scopes)


def occ_text(sp: sm.SemanticProgram, occ: sm.Occurrence) -> str:
    line, col = ast1.line_col(sp.source, occ.span[0])
    return f"`{occ.name}` at line {line}, column {col}"


def snippet(sp: sm.SemanticProgram, node) -> str:
    return ast1.span_text(sp.source, node.span)


TYPE_OPTIONS = ("int", "bool", "invalid - no rule applies", "unresolved - cannot be established")


def type_choice(tr: sm.TypeResult) -> str:
    if tr.status == rules.STATUS_INVALID:
        return TYPE_OPTIONS[2]
    if tr.status == rules.STATUS_INDETERMINATE or tr.type == rules.UNKNOWN:
        return TYPE_OPTIONS[3]
    return tr.type


def numeric_options(lo: int, hi: int) -> tuple[str, ...]:
    return tuple(str(i) for i in range(lo, hi + 1))


def expr_result(source_expr: str, prelude: str = "") -> tuple[sm.SemanticProgram, sm.TypeResult]:
    """Analyze `print(<expr>);` (after an optional declaration prelude) and
    return the ROOT expression's real TypeResult - the one honest way any
    stage asks 'what does the type checker say about this expression?'."""
    sp = sm.analyze_program(f"{prelude}print({source_expr});")
    roots = Q.expression_roots(sp)
    return sp, sp.expression_types[roots[-1].node_id]


def verdict_choice(sp: sm.SemanticProgram, tr: sm.TypeResult) -> str:
    """valid/invalid framing used by the lab-style stages."""
    return "valid" if tr.status == rules.STATUS_VALID else ("invalid" if tr.status == rules.STATUS_INVALID else "cannot be decided yet")


# ---------------------------------------------------------------------------
# Item builders (all answers from the analyzer)
# ---------------------------------------------------------------------------

_PRINCIPLE_BIND = "A use binds to the NEAREST declaration that is already visible at that point in the source, searching from the current scope outward."
_PRINCIPLE_ROLE = "A declaration introduces a name (its statement starts with a type); a use refers to a name that already exists."
_PRINCIPLE_TYPE = "A type comes from the type rules for the operator (or the declared type of the symbol), never from how the expression looks."


def bind_items(sp: sm.SemanticProgram, occs=None) -> list[ui.Item]:
    items = []
    for o in (occs if occs is not None else Q.use_occurrences(sp)):
        b = Q.binding_of_occurrence(sp, o.occurrence_id)
        if b is None:
            continue
        items.append(ui.Item(f"Which declaration does {occ_text(sp, o)} reach?", bind_options(sp, name=None),
                             bind_actual(sp, b), _PRINCIPLE_BIND))
    return items


def bind_pitems(sp: sm.SemanticProgram, occs=None) -> list[ui.PItem]:
    out = []
    for o in (occs if occs is not None else Q.use_occurrences(sp)):
        b = Q.binding_of_occurrence(sp, o.occurrence_id)
        if b is None:
            continue
        out.append(ui.PItem(f"Which declaration will {occ_text(sp, o)} reach?", bind_options(sp), bind_actual(sp, b)))
    return out


ROLE_LABELS = {sm.ROLE_DECLARATION: "declaration (creates the name)", sm.ROLE_USE: "use (refers to an existing name)",
               sm.ROLE_ASSIGN_TARGET: "assignment target (a use that receives a value)"}


def role_items(sp: sm.SemanticProgram, occs=None) -> list[ui.Item]:
    return [ui.Item(f"What is {occ_text(sp, o)}?", tuple(ROLE_LABELS.values()), ROLE_LABELS[o.role], _PRINCIPLE_ROLE)
            for o in (occs if occs is not None else sp.occurrences)]


def type_items(sp: sm.SemanticProgram, nodes) -> list[ui.Item]:
    return [ui.Item(f"Type of `{snippet(sp, n)}` ({Q.node_label(n)}):", TYPE_OPTIONS, type_choice(sp.expression_types[n.node_id]), _PRINCIPLE_TYPE)
            for n in nodes]


def type_pitems(sp: sm.SemanticProgram, nodes) -> list[ui.PItem]:
    return [ui.PItem(f"Type of `{snippet(sp, n)}`:", TYPE_OPTIONS, type_choice(sp.expression_types[n.node_id])) for n in nodes]


def expression_nodes(sp: sm.SemanticProgram, root, post_order: bool = True) -> list:
    out: list = []

    def walk(n) -> None:
        for c in ast1.children_of(n):
            if not isinstance(c, ast1.Block):
                walk(c)
        out.append(n)

    walk(root)
    return out


def symbol_field_items(sp: sm.SemanticProgram, symbols, *, with_status: bool = False, with_type: bool = True, with_scope: bool = True) -> list[ui.Item]:
    items = []
    for s in symbols:
        who = f"`{s.name}` declared on line {line_of(sp, s.declaration_span[0])}"
        if with_type:
            items.append(ui.Item(f"{who}: declared type", ("int", "bool"), s.declared_type, "The declared type is written in the declaration itself."))
        if with_scope:
            items.append(ui.Item(f"{who}: owning scope", scope_options(sp), scope_label(sp, Q.scope(sp, s.scope_id)),
                                 "A symbol belongs to the scope of the block (or global program) that contains its declaration statement."))
        if with_status:
            items.append(ui.Item(f"{who}: status", ("canonical symbol", "rejected duplicate"),
                                 "canonical symbol" if s.status == sm.SYMBOL_CANONICAL else "rejected duplicate",
                                 "The FIRST declaration of a name in a scope is canonical; a later same-scope declaration is rejected, not shadowed."))
    return items


def shadow_label(sp: sm.SemanticProgram, inner: sm.Symbol, outer: sm.Symbol) -> str:
    labels = symbol_labels(sp)
    return f"{labels[inner.symbol_id]} hides {labels[outer.symbol_id]}"
