"""Compiler Construction Arc 7's eleven signature visual systems (Part 25).

Every function here takes a REAL `SemanticProgram` and renders a
projection of it obtained through `cc_arc7_semantic_queries` - no symbol,
scope, type or diagnostic is ever authored in this module. Selection is
kept as small, namespaced, instance-scoped session state (never a bare
key); every selection resolves through `Queries.focus`, so every pane that
shows the same entity is fed by the same lookup and cannot drift.

Same deliberate technology choice as Arcs 5/6 (documented there): plain
Streamlit columns / markdown / dataframes / `st.code` rather than a
graphics library. Every rendered value stays AppTest-assertable, and each
visual has a text form by construction (Part 72's accessibility question).

Visuals:
  1 binding_lens            6 type_rule_matrix
  2 symbol_table            7 expression_type_inspector
  3 scope_tree              8 diagnostic_radar
  4 scope_stack             9 cross_reference_graph
  5 shadowing_chamber      10 semantic_pass_timeline
                           11 meaning_map (flagship)
"""

from __future__ import annotations

import functools

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction import cc_arc7_ui as ui


def _guard(fn):
    """A visual needs a real semantic model: for source the parser rejected
    (no AST) it says so instead of fabricating an empty structure."""
    @functools.wraps(fn)
    def wrapper(inst, sp, *args, **kwargs):
        if sp is None or not getattr(sp, "analyzed", False):
            st.info("Not analyzed - the parser did not accept this source, so there is no semantic model to show.")
            return None
        return fn(inst, sp, *args, **kwargs)
    return wrapper


def _pick(inst: str, name: str, label: str, options: list[str], index: int = 0) -> int:
    """A selectbox over `options` returning the selected INDEX; the widget
    key is namespaced per instance + visual."""
    if not options:
        return -1
    choice = st.selectbox(label, options, index=min(index, len(options) - 1), key=ui.ns_key(inst, name))
    return options.index(choice)


def _src(sp: sm.SemanticProgram, f: Q.Focus | None, title: str = "SOURCE") -> None:
    ui.show_source(sp, [f.span] if f is not None and f.span else None, title)


# --- 1. Binding Lens ---------------------------------------------------------


@_guard
def binding_lens(inst: str, sp: sm.SemanticProgram, name: str = "lens") -> Q.Focus | None:
    st.markdown("### 🔎 Binding Lens")
    occs = list(sp.occurrences)
    if not occs:
        st.caption("(this program contains no names)")
        return None
    idx = _pick(inst, f"{name}_occ", "Select a name in the source", [Q.occurrence_label(sp, o) for o in occs])
    f = Q.focus(sp, Q.SEL_OCCURRENCE, occs[idx].occurrence_id)
    c1, c2 = st.columns(2)
    with c1:
        _src(sp, f)
        st.markdown("**AST**")
        node = sp.node_index.get(f.node_id)
        st.markdown(f"- node `{f.node_id}`: {Q.node_label(node) if node is not None else '?'}")
        st.markdown(f"- lives in scope `{f.scope_id}`")
    with c2:
        st.markdown("**BINDING**")
        b = Q.binding_of_occurrence(sp, occs[idx].occurrence_id)
        if b is None:
            st.markdown("- this occurrence is a **declaration**: it creates its own symbol")
        elif b.symbol_id is None:
            st.markdown(f"- `{b.binding_id}`: **unresolved** ({b.failure_reason})")
            for step in b.lookup.steps:
                st.markdown(f"  - searched `{step.scope_id}`: {step.outcome}")
        else:
            st.markdown(f"- `{b.binding_id}` binds this use to `{b.symbol_id}`")
            for step in b.lookup.steps:
                st.markdown(f"  - searched `{step.scope_id}`: {step.outcome}")
        st.markdown("**SYMBOL**")
        sym = Q.symbol(sp, f.symbol_id)
        st.markdown(f"- {Q.symbol_label(sp, sym)}" if sym else "- (no symbol)")
        st.markdown("**DECLARATION**")
        dn = sp.node_index.get(f.declaration_node_id) if f.declaration_node_id else None
        st.markdown(f"- `{f.declaration_node_id}`: {Q.node_label(dn)}" if dn is not None else "- (no declaration)")
    return f


# --- 2. Symbol Table Observatory ----------------------------------------------


@_guard
def symbol_table(inst: str, sp: sm.SemanticProgram, name: str = "symtab") -> Q.Focus | None:
    st.markdown("### 🗂️ Symbol Table Observatory")
    rows = Q.symbol_rows(sp)
    if not rows:
        st.caption("(no symbols: nothing has been declared)")
        return None
    st.dataframe(rows, hide_index=True, width="stretch")
    idx = _pick(inst, f"{name}_sym", "Select a symbol row", [Q.symbol_label(sp, s) for s in sp.symbols])
    f = Q.focus(sp, Q.SEL_SYMBOL, sp.symbols[idx].symbol_id)
    _src(sp, f, "SOURCE (declaration marked)")
    sym = sp.symbols[idx]
    st.caption(f"Owning scope {sym.scope_id}; visible from offset {sym.visibility_start} to {sym.visibility_end}; "
               f"{len(sym.reference_ids)} bound reference(s).")
    return f


# --- 3. Scope Tree --------------------------------------------------------------


@_guard
def scope_tree(inst: str, sp: sm.SemanticProgram, name: str = "sctree") -> Q.Focus | None:
    st.markdown("### 🌳 Scope Tree")
    rows = Q.scope_tree_rows(sp)
    labels = []
    for depth, sc in rows:
        owned = ", ".join(Q.symbol(sp, i).name for i in sc.symbol_ids if Q.symbol(sp, i).status == sm.SYMBOL_CANONICAL) or "no symbols"
        labels.append(f"{'    ' * depth}{'└─ ' if depth else ''}{sc.scope_id} ({sc.origin}) - {owned}")
    st.code("\n".join(labels), language=None)
    idx = _pick(inst, f"{name}_scope", "Select a scope", [f"{sc.scope_id} ({sc.origin}, depth {sc.depth})" for _, sc in rows])
    sc = rows[idx][1]
    f = Q.focus(sp, Q.SEL_SCOPE, sc.scope_id)
    _src(sp, f, f"SOURCE ({sc.scope_id} span marked)")
    visible = sm.visible_symbols(sp.scopes, sp.symbols, sc.scope_id, sc.span[1])
    st.markdown("**Visible at the end of this scope:** " + (", ".join(f"`{s.name}`→{s.symbol_id}" for s in visible) or "nothing"))
    return f


# --- 4. Scope Stack --------------------------------------------------------------


@_guard
def scope_stack(inst: str, sp: sm.SemanticProgram, name: str = "stack") -> Q.Focus | None:
    st.markdown("### 📚 Scope Stack")
    uses = list(Q.use_occurrences(sp))
    if not uses:
        st.caption("(no uses to look up)")
        return None
    idx = _pick(inst, f"{name}_use", "Select a use to look up", [Q.occurrence_label(sp, o) for o in uses])
    occ = uses[idx]
    b = Q.binding_of_occurrence(sp, occ.occurrence_id)
    f = Q.focus(sp, Q.SEL_OCCURRENCE, occ.occurrence_id)
    _src(sp, f)
    st.markdown("**Lookup chain (current scope on top)**")
    lines = []
    for i, step in enumerate(b.lookup.steps):
        arrow = "" if i == 0 else "↓\n"
        detail = {"FOUND": f"FOUND {step.symbol_id}", "NOT_FOUND": "no declaration of this name",
                  "NOT_YET_VISIBLE": f"{step.symbol_id} exists but is not yet visible at this point"}[step.outcome]
        lines.append(f"{arrow}{step.scope_id}: {detail}")
    st.code("\n".join(lines), language=None)
    st.caption("The analyzer stops at the FIRST scope, innermost outward, where a visible declaration is found."
               if b.symbol_id else f"The chain ended without a match: {b.failure_reason}.")
    return f


# --- 5. Shadowing Chamber ---------------------------------------------------------


@_guard
def shadowing_chamber(inst: str, sp: sm.SemanticProgram, name: str = "shadow") -> Q.Focus | None:
    st.markdown("### 🪞 Shadowing Chamber")
    pairs = Q.shadow_pairs(sp)
    if not pairs:
        st.caption("(no declaration in this program shadows another)")
        return None
    idx = _pick(inst, f"{name}_pair", "Select a shadowing pair",
                [f"{i.symbol_id} ({i.name}, {i.scope_id}) shadows {o.symbol_id} ({o.name}, {o.scope_id})" for i, o in pairs])
    inner, outer = pairs[idx]
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**OUTER** `{outer.name}` → `{outer.symbol_id}`")
        st.markdown(f"- scope `{outer.scope_id}`, type `{outer.declared_type}`")
        st.markdown(f"- visible offsets {outer.visibility_start}..{outer.visibility_end}")
    with c2:
        st.markdown(f"**INNER** `{inner.name}` → `{inner.symbol_id}`")
        st.markdown(f"- scope `{inner.scope_id}`, type `{inner.declared_type}`")
        st.markdown(f"- visible offsets {inner.visibility_start}..{inner.visibility_end}")
    st.markdown("**Which one does each use of this name reach, and why?**")
    for b in sp.bindings:
        if b.name != inner.name:
            continue
        occ = Q.occurrence(sp, b.occurrence_id)
        who = f"`{b.symbol_id}`" if b.symbol_id else "nothing"
        why = ("the innermost scope with a visible declaration is searched first" if b.symbol_id == inner.symbol_id
               else "the inner declaration is not in the lookup chain here, so the search reaches the outer one" if b.symbol_id == outer.symbol_id
               else "a different declaration")
        st.markdown(f"- {Q.occurrence_label(sp, occ)} → {who} - {why}")
    st.caption("Shadowing keeps BOTH symbols. The outer symbol is not changed; the inner one only hides it while the inner scope's declaration is visible.")
    return Q.focus(sp, Q.SEL_SYMBOL, inner.symbol_id)


# --- 6. Type Rule Matrix ------------------------------------------------------------


def type_rule_matrix(inst: str, sp: sm.SemanticProgram | None = None, name: str = "matrix") -> str | None:
    """The real rule table. If `sp` is given, an expression can be selected
    and the rule it used is marked."""
    st.markdown("### 🧮 Type Rule Matrix")
    used = None
    if sp is not None and sp.analyzed:
        ops = [n for n in ast1.walk(sp.ast) if sp.expression_types.get(n.node_id) and sp.expression_types[n.node_id].operator]
        if ops:
            idx = _pick(inst, f"{name}_expr", "Select an operator expression", [
                f"{n.node_id}: {ast1.span_text(sp.source, n.span)}" for n in ops])
            tr = sp.expression_types[ops[idx].node_id]
            used = tr.rule_id
            st.caption(f"Selected expression `{ops[idx].node_id}`: operands {tuple(rules.display_type(t) for t in tr.operand_types)} → "
                       f"{'rule ' + tr.rule_id if tr.rule_id else 'NO matching rule (' + tr.status + ')'}")
    table = []
    for r in (*rules.BINARY_RULES, *rules.UNARY_RULES):
        table.append({
            "Operator": r.operator,
            "Operand 1": r.operand_types[0],
            "Operand 2": r.operand_types[1] if r.arity == 2 else "-",
            "Rule": r.rule_id + ("  ◀ used" if r.rule_id == used else ""),
            "Result": r.result_type,
            "Valid?": "yes",
        })
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Any operand combination with no row here is INVALID. Contexts: assignment needs the exact target type; `if` needs bool; `print` accepts int or bool.")
    return used


# --- 7. Expression Type Inspector -------------------------------------------------------


@_guard
def expression_type_inspector(inst: str, sp: sm.SemanticProgram, name: str = "exprtype") -> None:
    st.markdown("### 🌿 Expression Type Inspector")
    roots = Q.expression_roots(sp)
    if not roots:
        st.caption("(no expressions in this program)")
        return
    idx = _pick(inst, f"{name}_root", "Select an expression",
                [f"{r.node_id}: {ast1.span_text(sp.source, r.span)}" for r in roots])
    st.code("\n".join(Q.expression_tree_lines(sp, roots[idx])), language=None)
    tr = sp.expression_types[roots[idx].node_id]
    st.caption(f"Result: {rules.display_type(tr.type)} ({tr.status.lower()})"
               + (f" via {tr.rule_id}" if tr.rule_id else "")
               + ("" if tr.type != rules.UNKNOWN else " - `unresolved` is an internal analysis state, not a ForgeLang type."))


# --- 8. Semantic Diagnostic Radar ----------------------------------------------------------


@_guard
def diagnostic_radar(inst: str, sp: sm.SemanticProgram, name: str = "radar") -> Q.Focus | None:
    st.markdown("### 📡 Semantic Diagnostic Radar")
    if not sp.diagnostics:
        st.success("No semantic diagnostics - analysis completed clean." if sp.analyzed else "Not analyzed.")
        return None
    idx = _pick(inst, f"{name}_diag", "Select a diagnostic",
                [f"{d.diagnostic_id} {d.category} ({d.dependency_status})" for d in sp.diagnostics])
    d = sp.diagnostics[idx]
    f = Q.focus(sp, Q.SEL_DIAGNOSTIC, d.diagnostic_id)
    c1, c2 = st.columns(2)
    with c1:
        _src(sp, f)
    with c2:
        st.markdown(f"**WHERE** {ast1.span_label(sp.source, d.span)} (`{ast1.span_text(sp.source, d.span)}`)")
        st.markdown(f"**WHAT** {d.message}")
        st.markdown(f"**EXPECTED** {d.expected or '-'}")
        st.markdown(f"**ACTUAL** {d.actual or '-'}")
        st.markdown(f"**RELATED** symbol {d.related_symbol_id or '-'}, scope {d.related_scope_id or '-'}")
        st.markdown(f"**EVIDENCE (fact)** {d.fact}")
        st.markdown(f"**DEPENDENCY** {d.dependency_status}" + (f" - caused by {', '.join(d.caused_by)}" if d.caused_by else ""))
        if d.suggestion:
            st.info(d.suggestion + " (a suggestion, not a fact about your intent)")
    return f


# --- 9. Cross-Reference Graph -----------------------------------------------------------------


@_guard
def cross_reference_graph(inst: str, sp: sm.SemanticProgram, name: str = "xref") -> None:
    st.markdown("### 🕸️ Cross-Reference Graph")
    groups, unresolved = Q.cross_reference(sp)
    lines = []
    for sym, uses in groups:
        lines.append(f"{sym.symbol_id}: {sym.name}:{sym.declared_type}  ({sym.scope_id})")
        for i, b in enumerate(uses):
            occ = Q.occurrence(sp, b.occurrence_id)
            branch = "└─" if i == len(uses) - 1 else "├─"
            line, col = ast1.line_col(sp.source, occ.span[0])
            lines.append(f"  {branch} use {i + 1} ({b.binding_id}) line {line}, col {col}")
        if not uses:
            lines.append("  └─ (no uses)")
    for b in unresolved:
        occ = Q.occurrence(sp, b.occurrence_id)
        line, col = ast1.line_col(sp.source, occ.span[0])
        lines.append(f"?: `{b.name}` UNRESOLVED ({b.failure_reason}) at line {line}, col {col}")
    st.code("\n".join(lines) or "(no declarations or uses)", language=None)
    st.caption("Edges come from the analyzer's real bindings, never from matching identical spellings.")


# --- 10. Semantic Pass Timeline -----------------------------------------------------------------


def semantic_pass_timeline(inst: str, sp: sm.SemanticProgram, name: str = "timeline") -> str:
    st.markdown("### ⏱️ Semantic Pass Timeline")
    phase = st.radio("Pass", list(sm.PHASES), horizontal=True, key=ui.ns_key(inst, name, "phase"))
    if not sp.analyzed:
        st.info("Not analyzed - the parser did not accept this source, so no pass ran.")
        return phase
    if phase == "AST":
        st.code("\n".join(f"{n.node_id}: {Q.node_label(n)}" for n in ast1.walk(sp.ast)), language=None)
    elif phase == "SCOPES":
        st.code("\n".join(f"{'  ' * d}{s.scope_id} ({s.origin}) span {s.span}" for d, s in Q.scope_tree_rows(sp)), language=None)
    elif phase == "DECLARATIONS":
        st.dataframe(Q.symbol_rows(sp), hide_index=True, width="stretch") if sp.symbols else st.caption("(no declarations)")
    elif phase == "BINDINGS":
        st.code("\n".join(f"{b.binding_id}: {b.name} -> {b.symbol_id or 'UNRESOLVED (' + str(b.failure_reason) + ')'}" for b in sp.bindings) or "(no uses)", language=None)
    elif phase == "TYPES":
        st.code("\n".join(f"{nid}: {rules.display_type(t.type)} [{t.status.lower()}]" + (f" via {t.rule_id}" if t.rule_id else "")
                          for nid, t in sp.expression_types.items()) or "(no expressions)", language=None)
    elif phase == "DIAGNOSTICS":
        st.code("\n".join(f"{d.diagnostic_id} {d.category} ({d.dependency_status}): {d.message}" for d in sp.diagnostics) or "(none)", language=None)
    else:
        st.markdown(f"parser: **{sp.parser_status}** - semantic: **{sp.semantic_status}**")
        st.json(sm.summarize(sp))
    events = [e for e in sp.trace if e.phase == phase]
    if events:
        with st.expander(f"{phase}: {len(events)} trace event(s)"):
            for e in events[:40]:
                st.caption(f"{e.index}. {e.kind}: {e.detail}")
    return phase


# --- 11. Meaning Map (flagship) --------------------------------------------------------------------


@_guard
def meaning_map(inst: str, sp: sm.SemanticProgram, name: str = "map") -> Q.Focus | None:
    st.markdown("### 🗺️ Meaning Map")
    kinds = ["Name in the source", "Symbol", "Scope", "Diagnostic"]
    kind = st.radio("Start from", kinds, horizontal=True, key=ui.ns_key(inst, name, "kind"))
    f: Q.Focus | None = None
    if kind == kinds[0] and sp.occurrences:
        i = _pick(inst, f"{name}_occ", "Name", [Q.occurrence_label(sp, o) for o in sp.occurrences])
        f = Q.focus(sp, Q.SEL_OCCURRENCE, sp.occurrences[i].occurrence_id)
    elif kind == kinds[1] and sp.symbols:
        i = _pick(inst, f"{name}_sym", "Symbol", [Q.symbol_label(sp, s) for s in sp.symbols])
        f = Q.focus(sp, Q.SEL_SYMBOL, sp.symbols[i].symbol_id)
    elif kind == kinds[2] and sp.scopes:
        i = _pick(inst, f"{name}_scope", "Scope", [f"{s.scope_id} ({s.origin})" for s in sp.scopes])
        f = Q.focus(sp, Q.SEL_SCOPE, sp.scopes[i].scope_id)
    elif kind == kinds[3] and sp.diagnostics:
        i = _pick(inst, f"{name}_diag", "Diagnostic", [f"{d.diagnostic_id} {d.category}" for d in sp.diagnostics])
        f = Q.focus(sp, Q.SEL_DIAGNOSTIC, sp.diagnostics[i].diagnostic_id)
    if f is None:
        st.caption("(nothing of this kind exists in this program)")
        return None
    c1, c2 = st.columns([3, 2])
    with c1:
        _src(sp, f)
    with c2:
        st.markdown("**FOLLOW THE CHAIN**")
        for label, value in Q.chain_steps(sp, f):
            st.markdown(f"**{label}** ↓  {value}")
    related = []
    if f.reference_binding_ids:
        related.append("bound uses: " + ", ".join(f.reference_binding_ids))
    if f.expected or f.actual:
        related.append(f"expected `{f.expected}` / actual `{f.actual}`")
    if f.caused_by:
        related.append("caused by " + ", ".join(f.caused_by))
    if related:
        st.caption("Related: " + "; ".join(related))
    return f
