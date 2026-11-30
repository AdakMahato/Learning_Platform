"""Arc 7's four Sandbox tools. They are open-experimentation surfaces built
on EXACTLY the same analyzer, queries and visuals the missions use (Part
44: one domain model, multiple educational views) - none re-implements
scoping, lookup or typing, and none marks a mission complete.

Modes (config["mode"]):
    symbol_table_workshop   - Sandbox 1
    scope_explorer          - Sandbox 2
    type_rule_lab           - Sandbox 3
    semantic_analyzer_lab   - Sandbox 4
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_repair as repair
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

MAX_CUSTOM_CHARS = 1500
CUSTOM = "(write my own program)"
_EXAMPLES = tuple(f for f in F.ALL_FIXTURES if f.fixture_id != "syntax_broken")


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    inst = ui.instance_of(config)
    dispatch = {"symbol_table_workshop": _symbol_table_workshop, "scope_explorer": _scope_explorer,
                "type_rule_lab": _type_rule_lab, "semantic_analyzer_lab": _semantic_analyzer_lab}
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc7_sandbox mode: '{mode}'")
        return
    fn(inst)


def is_complete(instance_id: str) -> bool:
    """Sandbox experimentation never completes a mission (CLAUDE.md §27)."""
    return True


def _source_picker(inst: str, default: str = "shadow_basic") -> tuple[str, sm.SemanticProgram]:
    labels = [f"{f.title} [{f.fixture_id}]" for f in _EXAMPLES] + [CUSTOM]
    default_index = next(i for i, f in enumerate(_EXAMPLES) if f.fixture_id == default)
    choice = st.selectbox("Source example", labels, index=default_index, key=ui.ns_key(inst, "example"))
    if choice == CUSTOM:
        seed = ui.state(inst).setdefault("custom_seed", F.source_of(default))
        text = st.text_area("Your ForgeLang V1 program", value=seed, height=180, max_chars=MAX_CUSTOM_CHARS, key=ui.ns_key(inst, "custom"))
        source = text
    else:
        source = _EXAMPLES[labels.index(choice)].source
    sp = sm.analyze_program(source)
    if not sp.analyzed:
        _not_analyzed(sp)
    return source, sp


def _not_analyzed(sp: sm.SemanticProgram) -> None:
    ui.show_plain_source(sp.source)
    st.warning(f"Not analyzed - parser status: {sp.parser_status}. {sp.note}")
    st.caption("Only the parser's own evidence is shown. No error recovery was attempted: Arc 6's recovery strategies apply to the V0 grammar, not to ForgeLang V1.")
    diag = sp.parser.parser_diagnostic
    if diag is not None:
        st.caption(f"Parser evidence: unexpected `{diag.evidence.unexpected}`; expected one of {', '.join(sorted(diag.evidence.expected)) or '(nothing)'}.")
    elif sp.parser.lex_errors:
        st.caption(f"Lexical error: {sp.parser.lex_errors[0].message}")


# --- Sandbox 1: Symbol Table Workshop ---------------------------------------------


def _symbol_table_workshop(inst: str) -> None:
    st.markdown("### 🗂️ Symbol Table Workshop")
    source, sp = _source_picker(inst, "shadow_basic")
    if not sp.analyzed:
        return
    ui.show_source(sp)
    tab_syms, tab_lookup, tab_scope, tab_vis, tab_dup, tab_refs = st.tabs(
        ["Symbols", "Lookup", "Scope ownership", "Visibility", "Duplicates", "References"])
    with tab_syms:
        V.symbol_table(inst, sp, "symtab")
    with tab_lookup:
        names = sorted({o.name for o in sp.occurrences})
        if not names:
            st.caption("(this program contains no names to look up)")
        else:
            name = st.selectbox("Name to look up", names, key=ui.ns_key(inst, "lk_name"))
            points = [(f"at {Q.occurrence_label(sp, o)}", o.scope_id, o.span[0]) for o in sp.occurrences]
            points += [(f"at the end of {sc.scope_id}", sc.scope_id, sc.span[1]) for sc in sp.scopes]
            idx = st.selectbox("Look up from", [p[0] for p in points], key=ui.ns_key(inst, "lk_from"))
            _, scope_id, offset = points[[p[0] for p in points].index(idx)]
            ev = sm.lookup_name(sp.scopes, sp.symbols, name, scope_id, offset)
            st.code("\n".join(f"{s.scope_id}: {s.outcome}" + (f" {s.symbol_id}" if s.symbol_id else "") for s in ev.steps), language=None)
            st.markdown(f"**Result:** `{ev.matched_symbol_id}`" if ev.matched_symbol_id else f"**Result:** unresolved ({ev.failure_reason})")
    with tab_scope:
        V.scope_tree(inst, sp, "scopes")
    with tab_vis:
        if not sp.symbols:
            st.caption("(no symbols)")
        for s in sp.symbols:
            st.markdown(f"- `{s.symbol_id}` **{s.name}**: visible from offset {s.visibility_start} to {s.visibility_end}"
                        + (f" - shadows `{s.shadowed_symbol_id}`" if s.shadowed_symbol_id else ""))
    with tab_dup:
        dups = [s for s in sp.symbols if s.status == sm.SYMBOL_DUPLICATE_REJECTED]
        if not dups:
            st.success("No duplicate declarations.")
        for s in dups:
            st.markdown(f"- `{s.symbol_id}` repeats `{s.name}` from `{s.duplicate_of}` in scope `{s.scope_id}` - rejected.")
    with tab_refs:
        V.cross_reference_graph(inst, sp, "refs")


# --- Sandbox 2: Scope Explorer -------------------------------------------------------


def _scope_stack_after(sp: sm.SemanticProgram, step: int) -> tuple[str, ...]:
    events = [e for e in sp.trace if e.kind in ("ENTER_SCOPE", "EXIT_SCOPE")][:step]
    stack: list[str] = []
    for e in events:
        if e.kind == "ENTER_SCOPE":
            stack.append(e.scope_id)
        elif stack:
            stack.pop()
    return tuple(reversed(stack))


def _scope_explorer(inst: str) -> None:
    st.markdown("### 🧭 Scope Explorer")
    source, sp = _source_picker(inst, "nested_ab")
    if not sp.analyzed:
        return
    ui.show_source(sp)
    V.scope_tree(inst, sp, "tree")
    events = [e for e in sp.trace if e.kind in ("ENTER_SCOPE", "EXIT_SCOPE")]
    step = st.slider("Enter/exit step", 0, len(events), 0, key=ui.ns_key(inst, "step"))
    stack = _scope_stack_after(sp, step)
    st.markdown("**Current scope stack (top first):** " + (" → ".join(stack) if stack else "(empty - analysis not started or finished)"))
    if step:
        e = events[step - 1]
        st.caption(f"Last event: {e.kind} {e.scope_id}")
    if stack:
        visible_at = Q.scope(sp, stack[0]).span[1] - 1
        vis = sm.visible_symbols(sp.scopes, sp.symbols, stack[0], visible_at)
        st.markdown("**Visible symbols at the end of the current scope:** " + (", ".join(f"`{s.name}`→{s.symbol_id}" for s in vis) or "none"))
    V.scope_stack(inst, sp, "route")
    V.shadowing_chamber(inst, sp, "shadow")


# --- Sandbox 3: Type Rule Laboratory ------------------------------------------------------

_PRELUDE = "int x = 5;\nbool flag = true;\n"
_OPERANDS = {
    "3 (int literal)": "3", "17 (int literal)": "17", "true (bool literal)": "true", "false (bool literal)": "false",
    "x (int variable)": "x", "flag (bool variable)": "flag", "missing (undeclared name)": "missing",
    "(3 + 4)": "(3 + 4)", "(3 < 4)": "(3 < 4)", "(true && false)": "(true && false)", "(3 + true)": "(3 + true)", "(x == 5)": "(x == 5)",
}
_ADVERSARIAL = ("true + 3", "3 && true", "!3", "true < false", "3 == true", "missing + 3", "(3 + true) * 2", "x + flag", "!(x < 3) || flag", "x < 3 == flag")


def _type_rule_lab(inst: str) -> None:
    st.markdown("### 🧮 Type Rule Laboratory")
    st.caption(f"Program prelude (fixed): `int x = 5;` and `bool flag = true;`. The expression below is placed in `print(...)`.")
    mode = st.radio("Build", ["Compose an expression", "Try an adversarial example"], horizontal=True, key=ui.ns_key(inst, "how"))
    if mode == "Compose an expression":
        unary = st.checkbox("Use a unary `!`", key=ui.ns_key(inst, "unary"))
        ops = list(_OPERANDS)
        if unary:
            operand = st.selectbox("Operand", ops, key=ui.ns_key(inst, "u_operand"))
            expr = f"!{_OPERANDS[operand]}"
        else:
            c1, c2, c3 = st.columns(3)
            with c1:
                left = st.selectbox("Left operand", ops, key=ui.ns_key(inst, "left"))
            with c2:
                op = st.selectbox("Operator", list(rules.BINARY_OPERATORS), key=ui.ns_key(inst, "op"))
            with c3:
                right = st.selectbox("Right operand", ops, index=1, key=ui.ns_key(inst, "right"))
            expr = f"{_OPERANDS[left]} {op} {_OPERANDS[right]}"
    else:
        expr = st.selectbox("Adversarial expression", list(_ADVERSARIAL), key=ui.ns_key(inst, "adv"))
    sp = sm.analyze_program(f"{_PRELUDE}print({expr});")
    st.code(f"print({expr});", language=None)
    if not sp.analyzed:
        _not_analyzed(sp)
        return
    root = Q.expression_roots(sp)[-1]
    tr = sp.expression_types[root.node_id]
    st.markdown("**Expression → AST → types**")
    st.code("\n".join(Q.expression_tree_lines(sp, root)), language=None)
    st.markdown(f"- operand types: {tuple(rules.display_type(t) for t in tr.operand_types) if tr.operator else '(a single operand)'}")
    st.markdown(f"- rule selected: `{tr.rule_id or 'none'}`")
    st.markdown(f"- result type: **{rules.display_type(tr.type)}** - verdict: **{tr.status}**")
    used = V.type_rule_matrix(inst, sp, "matrix")
    if sp.diagnostics:
        V.diagnostic_radar(inst, sp, "radar")


# --- Sandbox 4: Semantic Analyzer Lab -----------------------------------------------------------


def _semantic_analyzer_lab(inst: str) -> None:
    st.markdown("### 🔬 Semantic Analyzer Lab")
    source, sp = _source_picker(inst, "capstone_review")
    st.markdown(f"Parser status: **{sp.parser_status}** · Semantic status: **{sp.semantic_status}**")
    if not sp.analyzed:
        return
    tabs = st.tabs(["Source", "AST", "Scopes", "Symbols", "Bindings", "Types", "Diagnostics", "Semantic summary"])
    with tabs[0]:
        ui.show_source(sp)
    with tabs[1]:
        st.code("\n".join(f"{n.node_id}: {Q.node_label(n)}  {ast1.span_label(sp.source, n.span)}" for n in ast1.walk(sp.ast)), language=None)
    with tabs[2]:
        V.scope_tree(inst, sp, "scopes")
    with tabs[3]:
        V.symbol_table(inst, sp, "symbols")
    with tabs[4]:
        V.binding_lens(inst, sp, "bindings")
        V.cross_reference_graph(inst, sp, "xref")
    with tabs[5]:
        V.expression_type_inspector(inst, sp, "types")
    with tabs[6]:
        V.diagnostic_radar(inst, sp, "diagnostics")
    with tabs[7]:
        V.semantic_pass_timeline(inst, sp, "timeline")
        V.meaning_map(inst, sp, "map")
    with st.expander("Try a controlled repair (experiment only - nothing is saved)"):
        edits = repair.enumerate_edits(sp)
        if not edits:
            st.caption("(no edits available)")
        else:
            labels = [e.label for e in edits]
            choice = st.selectbox("Edit", labels, key=ui.ns_key(inst, "edit"))
            edit = edits[labels.index(choice)]
            new_sp = sm.analyze_program(repair.apply_edit(sp.source, edit))
            outcome = repair.compare_repair(sp, new_sp)
            st.markdown(f"Re-run: parser **{new_sp.parser_status}**, semantic **{new_sp.semantic_status}**; "
                        f"primary errors {outcome.before_primary} → {outcome.after_primary}"
                        + (" - improved" if outcome.improved else ""))
            ui.show_plain_source(new_sp.source, title="REPAIRED SOURCE (separate version)")
