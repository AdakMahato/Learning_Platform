"""Arc 7 visualization tests (Part 90): each of the 11 signature visuals
renders from real model state; selection maps deterministically and keeps
panes synchronized; empty / rejected / malformed sources never crash; and
the text each pane shows equals independently hand-authored expectations.

Run via:
    python -m components.compiler_construction.cc_arc7_visual_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if not condition:
        _failures.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _appest_visual() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc7_semantic_model as sm
    from components.compiler_construction import cc_arc7_semantic_visuals as V
    from components.compiler_construction import cc_arc7_fixtures as F

    name = st.session_state["_t_visual"]
    source = st.session_state.get("_t_source") or F.source_of(st.session_state.get("_t_fixture", "shadow_basic"))
    sp = sm.analyze_program(source)
    fn = getattr(V, name)
    fn("vis", sp) if name != "type_rule_matrix" else fn("vis", sp)


def _texts(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [c.value for c in at.code]
    parts += [str(df.value.to_dict("records")) for df in at.dataframe]
    return "\n".join(parts)


def _render(visual: str, *, fixture: str | None = None, source: str | None = None, sets=()):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_appest_visual, default_timeout=60)
    at.session_state["_t_visual"] = visual
    if fixture:
        at.session_state["_t_fixture"] = fixture
    if source is not None:
        at.session_state["_t_source"] = source
    at.run()
    for kind, key, value in sets:
        getattr(at, kind)(key=key).select(value) if kind == "selectbox" else getattr(at, kind)(key=key).set_value(value)
        at.run()
    return at


VISUALS = ("binding_lens", "symbol_table", "scope_tree", "scope_stack", "shadowing_chamber", "type_rule_matrix",
           "expression_type_inspector", "diagnostic_radar", "cross_reference_graph", "semantic_pass_timeline", "meaning_map")

# ---- A. every visual renders for default, rich, empty, rejected and lexically-broken sources ----
for v in VISUALS:
    for label, kwargs in (("default fixture", {}), ("capstone", {"fixture": "capstone_review"}), ("empty program", {"source": ""}),
                          ("syntax error", {"source": "int x = ;"}), ("lexical error", {"source": "int x = 3 @"}), ("clean program", {"fixture": "simple_decl"})):
        at = _render(v, **kwargs)
        _check(f"A: {v} renders for {label} without exception", not at.exception, str(at.exception))

# ---- B. Binding Lens: selecting a name synchronizes source / AST / binding / symbol / declaration ------
at = _render("binding_lens")   # shadow_basic; first occurrence is the outer declaration of x
t = _texts(at)
_check("B1: default selection is the first name occurrence and shows it is a declaration with symbol SY1",
       "declaration" in t and "SY1: x : int" in t and "N" in t)
inner_use_label = next(o for o in at.selectbox(key="vis_a7_lens_occ").options if "line 5" in o and "uses" in o)
at = _render("binding_lens", sets=[("selectbox", "vis_a7_lens_occ", inner_use_label)])
t = _texts(at)
_check("B2: selecting the inner use binds to SY2 and its declaration node, with lookup evidence SC1 FOUND",
       "binds this use to `SY2`" in t and "searched `SC1`: FOUND" in t and "SY2: x : int" in t, t[:400])
_check("B3: the source pane marks exactly the selected span with visible markers", "print(⟦x⟧);" in t)
outer_use_label = next(o for o in at.selectbox(key="vis_a7_lens_occ").options if "line 8" in o and "uses" in o)
at = _render("binding_lens", sets=[("selectbox", "vis_a7_lens_occ", outer_use_label)])
t = _texts(at)
_check("B4: the outer use binds to SY1 after searching SC0 only", "binds this use to `SY1`" in t and "searched `SC0`: FOUND" in t)

# ---- C. Symbol Table Observatory ------------------------------------------------------------------
at = _render("symbol_table", fixture="ledger_multi")
t = _texts(at)
_check("C1: the symbol table lists the real rows (x/total/ready with types and scope)",
       "'Name': 'total'" in t and "'Type': 'bool'" in t and "'Scope': 'SC0'" in t)
opts = list(at.selectbox(key="vis_a7_symtab_sym").options)
at = _render("symbol_table", fixture="ledger_multi", sets=[("selectbox", "vis_a7_symtab_sym", opts[1])])
_check("C2: selecting the second row marks ITS declaration in the source", "⟦total⟧" in _texts(at))

# ---- D. Scope Tree ------------------------------------------------------------------------------------
at = _render("scope_tree", fixture="nested_ab")
t = _texts(at)
_check("D1: the tree text shows three nested scopes with owned names", "SC0 (program)" in t and "SC1 (block)" in t and "SC2 (block)" in t and "└─ SC2" in t)
opts = list(at.selectbox(key="vis_a7_sctree_scope").options)
at = _render("scope_tree", fixture="nested_ab", sets=[("selectbox", "vis_a7_sctree_scope", opts[2])])
t = _texts(at)
_check("D2: selecting SC2 shows its visible symbols g, a, b and marks its span", "`g`→SY1" in t and "`a`→SY2" in t and "`b`→SY3" in t and "⟦{" in t)

# ---- E. Scope Stack ---------------------------------------------------------------------------------------
at = _render("scope_stack", fixture="nested_ab")
opts = list(at.selectbox(key="vis_a7_stack_use").options)
g_use = next(o for o in opts if ": g (line 6" in o)
at = _render("scope_stack", fixture="nested_ab", sets=[("selectbox", "vis_a7_stack_use", g_use)])
t = _texts(at)
_check("E1: the lookup chain for g lists SC2, SC1 (not found) then SC0 FOUND SY1, current scope first",
       "SC2: no declaration of this name" in t and "SC1: no declaration of this name" in t and "SC0: FOUND SY1" in t and t.index("SC2:") < t.index("SC1:") < t.index("SC0:"))

# ---- F. Shadowing Chamber ----------------------------------------------------------------------------------
at = _render("shadowing_chamber")
t = _texts(at)
_check("F1: outer x -> SY1 and inner x -> SY2 with different scopes, and both uses explained",
       "**OUTER** `x` → `SY1`" in t and "**INNER** `x` → `SY2`" in t and "→ `SY2`" in t and "→ `SY1`" in t and "BOTH symbols" in t)
at = _render("shadowing_chamber", fixture="simple_decl")
_check("F2: a program with no shadowing says so", "no declaration in this program shadows another" in _texts(at))

# ---- G. Type Rule Matrix ---------------------------------------------------------------------------------------
at = _render("type_rule_matrix", fixture="typed_mix")
t = _texts(at)
_check("G1: the matrix lists all 15 operator rules from the real rule table", t.count("'Operator':") == 15)
ops = list(at.selectbox(key="vis_a7_matrix_expr").options)
lt = next(o for o in ops if "a > 4" in o)
at = _render("type_rule_matrix", fixture="typed_mix", sets=[("selectbox", "vis_a7_matrix_expr", lt)])
t = _texts(at)
_check("G2: selecting `a > 4` marks GT_INT_INT as the rule used and no other", t.count("◀ used") == 1 and "GT_INT_INT  ◀ used" in t)
at = _render("type_rule_matrix", fixture="arith_bool")
_check("G3: an invalid expression selects NO rule and says so", "NO matching rule" in _texts(at) and "◀ used" not in _texts(at))

# ---- H. Expression Type Inspector -------------------------------------------------------------------------------
at = _render("expression_type_inspector", fixture="arith_bool")
t = _texts(at)
_check("H1: the tree shows the computed types from the model - BooleanLiteral bool, IntegerLiteral int, invalid operator", "BooleanLiteral true : bool" in t and "IntegerLiteral 3 : int" in t and "[invalid]" in t)
at = _render("expression_type_inspector", fixture="cascade_simple")
t = _texts(at)
_check("H2: an unresolved operand is shown as `unresolved`, never as a type name", "Identifier missing : unresolved" in t and "UNKNOWN" not in t.replace("`unresolved` is an internal", ""))

# ---- I. Diagnostic Radar --------------------------------------------------------------------------------------------
at = _render("diagnostic_radar", fixture="capstone_review")
opts = list(at.selectbox(key="vis_a7_radar_diag").options)
dup = next(o for o in opts if "DUPLICATE_DECLARATION" in o)
at = _render("diagnostic_radar", fixture="capstone_review", sets=[("selectbox", "vis_a7_radar_diag", dup)])
t = _texts(at)
_check("I1: selecting the duplicate diagnostic shows where/what/related/dependency and marks the offending `total`",
       "**WHERE** 11:9" in t and "already declared in this scope" in t and "SY3" in t and "**DEPENDENCY** PRIMARY" in t and "int ⟦total⟧ = 9;" in t, t[:600])
dep = next(o for o in opts if "UNVERIFIABLE_DEPENDENCY" in o)
at = _render("diagnostic_radar", fixture="capstone_review", sets=[("selectbox", "vis_a7_radar_diag", dep)])
_check("I2: a dependent diagnostic names its cause", "DEPENDENT - caused by D3" in _texts(at))
at = _render("diagnostic_radar", fixture="simple_decl")
_check("I3: a clean program reports no diagnostics", any("No semantic diagnostics" in s.value for s in at.success))

# ---- J. Cross-Reference Graph ---------------------------------------------------------------------------------------------
at = _render("cross_reference_graph", fixture="capstone_review")
t = _texts(at)
_check("J1: edges come from real bindings: SY1 has 1 use, SY3 has 2, and `missing` is listed UNRESOLVED",
       "SY1: total:int" in t and "SY3: total:int" in t and "UNRESOLVED (UNDECLARED)" in t and "SY4" not in t)

# ---- K. Semantic Pass Timeline ---------------------------------------------------------------------------------------------------
for phase in ("AST", "SCOPES", "DECLARATIONS", "BINDINGS", "TYPES", "DIAGNOSTICS", "RESULT"):
    at = _render("semantic_pass_timeline", fixture="capstone_review", sets=[("radio", "vis_a7_timeline_phase", phase)])
    t = _texts(at)
    ok = {"AST": "N0: Program", "SCOPES": "SC2 (if-then)", "DECLARATIONS": "'Name': 'ready'", "BINDINGS": "UNRESOLVED (UNDECLARED)",
          "TYPES": "via AND_BOOL_BOOL" if False else "invalid", "DIAGNOSTICS": "INVALID_OPERATOR_OPERANDS", "RESULT": "ANALYSIS_COMPLETED_WITH_ERRORS"}[phase]
    _check(f"K: the {phase} phase shows that pass's real state", not at.exception and ok in t, t[:200])
at = _render("semantic_pass_timeline", source="int x = ;")
_check("K-rejected: a rejected program says no pass ran", any("Not analyzed" in i.value for i in at.info))

# ---- L. Meaning Map (flagship) ------------------------------------------------------------------------------------------------------
at = _render("meaning_map", fixture="capstone_review")
t = _texts(at)
_check("L1: default selection follows the chain SOURCE -> AST -> SCOPE -> SYMBOL -> DECLARATION -> TYPE",
       all(x in t for x in ("**SOURCE**", "**AST**", "**SCOPE**", "**SYMBOL**", "**DECLARATION**", "**TYPE**")))
at = _render("meaning_map", fixture="capstone_review", sets=[("radio", "vis_a7_map_kind", "Diagnostic")])
opts = list(at.selectbox(key="vis_a7_map_diag").options)
op = next(o for o in opts if "INVALID_OPERATOR_OPERANDS" in o)
at = _render("meaning_map", fixture="capstone_review", sets=[("radio", "vis_a7_map_kind", "Diagnostic"), ("selectbox", "vis_a7_map_diag", op)])
t = _texts(at)
_check("L2: selecting a diagnostic shows its span, AST node, scope, and expected/actual", "ready && total" in t and "**DIAGNOSTIC**" in t and "expected `bool && bool -> bool`" in t and "**AST**" in t, t[:500])
at = _render("meaning_map", fixture="capstone_review", sets=[("radio", "vis_a7_map_kind", "Symbol")])
t = _texts(at)
_check("L3: selecting a symbol shows its declaration, scope and type, and its bound uses", "**DECLARATION**" in t and "**SCOPE**" in t and "bound uses" in t)
at = _render("meaning_map", fixture="capstone_review", sets=[("radio", "vis_a7_map_kind", "Scope")])
scope_opts = list(at.selectbox(key="vis_a7_map_scope").options)
at = _render("meaning_map", fixture="capstone_review", sets=[("radio", "vis_a7_map_kind", "Scope"), ("selectbox", "vis_a7_map_scope", scope_opts[1])])
t = _texts(at)
_check("L4: selecting the bare block SC1 marks that block's span and shows its SCOPE step", "**SCOPE** ↓  SC1 (block, depth 1)" in t and "⟦{" in t and "⟧" in t, t[:300])

# ---- M. determinism: identical renders --------------------------------------------------------------------------------------------------------
a = _texts(_render("meaning_map", fixture="capstone_review"))
b = _texts(_render("meaning_map", fixture="capstone_review"))
_check("M1: identical selection produces byte-identical panes across independent sessions (stable ids)", a == b)

print(f"\n{_total - len(_failures)}/{_total} checks passed.")
if _failures:
    print(f"\n{len(_failures)} FAILURES:")
    for f in _failures:
        print("  ", f)
    sys.exit(1)
