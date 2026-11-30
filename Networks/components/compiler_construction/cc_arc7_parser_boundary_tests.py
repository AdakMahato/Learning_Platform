"""Arc 7 V1 parser / recovery BOUNDARY contract tests.

Contract: Arc 7 has a V1 lexer/parser but NO V1 error recovery (Arc 6's
STOP/PANIC/PHRASE strategies are V0-only). Therefore:

  * valid V1 source -> lexer -> parser -> AST -> semantic analysis, with
    parser ACCEPTED and an honest semantic status;
  * malformed V1 source -> structured parser/lexer evidence and NOTHING else:
    no SemanticProgram content, no clean/ready claim, no recovery claim, and no
    trace of it in the Forge Project or the Incident Log.

Run via:
    python -m components.compiler_construction.cc_arc7_parser_boundary_tests
"""

from __future__ import annotations

import io
import re
import sys
from pathlib import Path

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc7_language_v1 as L
from components.compiler_construction import cc_arc7_semantic_model as S
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("parser boundary")
CC_DIR = Path(__file__).resolve().parent

# ---- A. valid V1: lexer -> parser -> AST -> semantic analysis ---------------------------------------------------------------
src = "int n = 4;\nif (n > 2) {\n    bool big = true;\n    print(big);\n}"
lexed = L.tokenize_v1(src)
c.check("A1: the V1 lexer produces tokens with no lexical errors", lexed.tokens and not lexed.errors)
parsed = L.parse_v1(src)
c.check("A2: the real Arc 5 parser ACCEPTS it (trace accepted, terminals mapped, AST present)",
        parsed.parser_status == "ACCEPTED" and parsed.trace.accepted and parsed.ast is not None and len(parsed.terminals) == len(lexed.tokens))
c.check("A3: an accepted parse carries NO parser failure evidence", parsed.parser_failure is None and parsed.parser_diagnostic is None)
sp = S.analyze_program(src)
c.check("A4: semantic analysis then runs on that AST: parser ACCEPTED + semantic CLEAN, with real scopes and symbols",
        (sp.parser_status, sp.semantic_status) == ("ACCEPTED", "ANALYSIS_COMPLETED_CLEAN") and len(sp.scopes) == 2 and len(sp.symbols) == 2)
sp2 = S.analyze_program("int n = true;")
c.check("A5: accepted + semantic errors is a THIRD, distinct state (not confusable with a parser failure)",
        (sp2.parser_status, sp2.semantic_status) == ("ACCEPTED", "ANALYSIS_COMPLETED_WITH_ERRORS") and sp2.ast is not None)

# ---- B. malformed V1: structured parser evidence, no semantic-analysis claims -------------------------------------------------
MALFORMED = {
    "missing initializer": "int x = ;",
    "missing semicolon": "int x = 3",
    "unclosed block": "{ int x = 1;",
    "stray closing brace": "int x = 1; }",
    "else without if": "else { print(1); }",
    "unbalanced paren": "print((1 + 2);",
    "declaration without name": "int = 3;",
    "bare expression statement": "true + 3;",
    "error after valid statements": "int a = 1;\nint b = 2;\nprint(a +);",
    "if without block": "if (true) print(1);",
    "lexical error": "int x = 3 @ 4;",
    "single ampersand": "bool b = true & false;",
}
for label, bad in MALFORMED.items():
    r = L.parse_v1(bad)
    s = S.analyze_program(bad)
    rejected = r.parser_status in ("REJECTED", "LEXICAL_ERROR")
    c.check(f"B[{label}]: parser status is REJECTED/LEXICAL_ERROR", rejected, r.parser_status)
    c.check(f"B[{label}]: no AST and NO SemanticProgram content (no scopes, symbols, occurrences, bindings, types, statement results, diagnostics, trace)",
            s.ast is None and not (s.scopes or s.symbols or s.occurrences or s.bindings or s.expression_types or s.statement_results or s.diagnostics or s.trace) and not s.node_index)
    c.check(f"B[{label}]: semantic status is NOT_ANALYZED - never CLEAN and never WITH_ERRORS", s.semantic_status == "NOT_ANALYZED" and not s.analyzed)
    c.check(f"B[{label}]: the compact summary says NOT_ANALYZED with zero counts (nothing a Forge record could mistake for a result)",
            S.summarize(s)["semantic_status"] == "NOT_ANALYZED" and S.summarize(s)["diagnostic_count"] == 0 and S.summarize(s)["symbol_count"] == 0)
    if r.parser_status == "REJECTED":
        c.check(f"B[{label}]: structured parser evidence exists (failure kind, stack top, lookahead, expected set)",
                r.parser_failure is not None and r.parser_failure.top_symbol and r.parser_diagnostic is not None and r.parser_diagnostic.evidence.expected is not None)
    else:
        c.check(f"B[{label}]: structured LEXICAL evidence exists (position + message)", bool(r.lex_errors) and r.lex_errors[0].position.line >= 1 and r.lex_errors[0].message)

# ---- C. the parser evidence is truthful about V1 (hand-authored expectations) ----------------------------------------------------
f = L.parse_v1("int x = ;").parser_failure
d = L.parse_v1("int x = ;").parser_diagnostic
c.check("C1: `int x = ;` fails at lookahead SEMICOLON with a V1 nonterminal on top (not a V0 grammar symbol)",
        f.lookahead == "SEMICOLON" and f.top_symbol in L.V1_GRAMMAR.nonterminals | L.V1_GRAMMAR.terminals)
c.check("C2: the expected set is the V1 expression starters (INTEGER TRUE FALSE IDENTIFIER LPAREN NOT)",
        set(d.evidence.expected) >= {"INTEGER", "TRUE", "FALSE", "IDENTIFIER", "LPAREN", "NOT"}, str(d.evidence.expected))
f2 = L.parse_v1("else { }").parser_failure
c.check("C3: `else` without `if` reports lookahead ELSE at the start of a statement (a V1-only terminal)", f2.lookahead == "ELSE")
c.check("C4: a rejected program is never `current` for any semantic contract", not S.is_current(S.analyze_program("int x = ;"), "int x = 3;"))

# ---- D. the Forge Project and Incident Log never see a malformed V1 program ---------------------------------------------------------
def _appest_forge_untouched() -> None:
    import json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.visualization_registry import render_visualization
    from components.compiler_construction import cc_arc7_semantic_model as sm

    course = load_course("compiler_construction")
    set_active_course(course)
    st.session_state["_persistence_backend"] = p.InMemoryStorageBackend()
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)
    before = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True)
    for src in st.session_state["_t_sources"]:
        sm.analyze_program(src)
    st.session_state["_t_untouched_after_analysis"] = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True) == before
    for mode in ("symbol_table_workshop", "scope_explorer", "semantic_analyzer_lab"):
        for src in st.session_state["_t_sources"]:
            st.session_state[f"_t_seed_{mode}"] = src
        render_visualization("cc_arc7_sandbox", {"mode": mode, "instance_id": f"b_{mode}"})
    sc = forge.ensure_project()["semantic_contract"]
    st.session_state["_t_status"] = sc["status"]
    st.session_state["_t_examples"] = list(sc["verified_examples"])
    st.session_state["_t_review"] = sc["last_review"]
    st.session_state["_t_ready"] = forge.is_semantic_ready()
    st.session_state["_t_log"] = list(forge.ensure_log()["incidents"])


from streamlit.testing.v1 import AppTest

at = AppTest.from_function(_appest_forge_untouched, default_timeout=90)
at.session_state["_t_sources"] = list(MALFORMED.values())
at.run()
c.check("D0: the forge-isolation AppTest ran without exception", not at.exception, str(at.exception))
if not at.exception:
    s = at.session_state
    c.check("D1: analyzing every malformed program leaves the persisted Forge Project and Incident Log byte-identical", s["_t_untouched_after_analysis"])
    c.check("D2: semantic_contract is still 'not started', not semantic_ready, with no verified example and no review",
            s["_t_status"] == "not started" and s["_t_ready"] is False and list(s["_t_examples"]) == [] and s["_t_review"] is None)
    c.check("D3: no incident was created", list(s["_t_log"]) == [])

# ---- E. learner-visible truthfulness in the Sandbox ---------------------------------------------------------------------------------
TOOL_ENTRIES = {"symbol_table_workshop": "cc_symbol_table_workshop", "scope_explorer": "cc_scope_explorer", "semantic_analyzer_lab": "cc_semantic_analyzer_lab"}


def _appest_sandbox_tool() -> None:
    import streamlit as st
    from components.visualization_registry import render_visualization
    render_visualization("cc_arc7_sandbox", {"mode": st.session_state["_t_mode"], "instance_id": st.session_state["_t_inst"]})


def _tool_text(mode: str, source: str):
    inst = f"sandbox_{TOOL_ENTRIES[mode]}"
    at_ = AppTest.from_function(_appest_sandbox_tool, default_timeout=60)
    at_.session_state["_t_mode"], at_.session_state["_t_inst"] = mode, inst
    at_.run()
    at_.selectbox(key=f"{inst}_a7_example").select("(write my own program)")
    at_.run()
    at_.text_area(key=f"{inst}_a7_custom").set_value(source)
    at_.run()
    text = " ".join([m.value for m in at_.markdown] + [x.value for x in at_.caption] + [w.value for w in at_.warning] + [i.value for i in at_.info] + [e.value for e in at_.error] + [x.value for x in at_.success])
    return at_, text


for mode in TOOL_ENTRIES:
    at_, text = _tool_text(mode, "int x = ;")
    c.check(f"E1[{mode}]: a malformed program says 'Not analyzed' with parser status REJECTED and shows no semantic result",
            not at_.exception and any("Not analyzed" in w.value and "REJECTED" in w.value for w in at_.warning) and not at_.dataframe and "ANALYSIS_COMPLETED" not in text)
    c.check(f"E2[{mode}]: it states plainly that NO recovery was attempted for V1 and never claims STOP/PANIC/PHRASE recovery",
            "No error recovery was attempted" in text and not re.search(r"\b(PANIC|PHRASE|recovered|recovery (performed|applied|succeeded))\b", text))
    c.check(f"E3[{mode}]: no 'clean', 'ready' or 'analysis completed' wording appears for the rejected program",
            not re.search(r"semantic[- ]ready|analysis completed|completed clean|No semantic diagnostics", text, re.I))

lab, text = _tool_text("semantic_analyzer_lab", "int x = ;")
c.check("E4: the lab's status line for a parser failure reads REJECTED / NOT_ANALYZED", "Parser status: **REJECTED**" in text and "Semantic status: **NOT_ANALYZED**" in text)
lab, text = _tool_text("semantic_analyzer_lab", "int x = 3;\nprint(x);")
c.check("E5: the same line for accepted + clean reads ACCEPTED / ANALYSIS_COMPLETED_CLEAN", "Parser status: **ACCEPTED**" in text and "Semantic status: **ANALYSIS_COMPLETED_CLEAN**" in text)
lab, text = _tool_text("semantic_analyzer_lab", "int x = true;")
c.check("E6: and for accepted + errors reads ACCEPTED / ANALYSIS_COMPLETED_WITH_ERRORS", "Parser status: **ACCEPTED**" in text and "Semantic status: **ANALYSIS_COMPLETED_WITH_ERRORS**" in text)
lab, text = _tool_text("semantic_analyzer_lab", "int x = 3 @ 4;")
c.check("E7: a lexical failure is reported as LEXICAL_ERROR / NOT_ANALYZED with the lexical evidence, no recovery claim",
        "Parser status: **LEXICAL_ERROR**" in text and "Semantic status: **NOT_ANALYZED**" in text and "Lexical error" in text and "No error recovery was attempted" in text)

# ---- F. the boundary is structural: Arc 7 never invokes Arc 6 recovery -------------------------------------------------------------------
arc7_src = {p.name: p.read_text(encoding="utf-8") for p in CC_DIR.glob("cc_arc7_*.py") if not p.name.endswith("_tests.py") and p.name != "cc_arc7_test_kit.py"}
forbidden_imports = ("cc_arc6_recovery_model", "cc_arc6_panic_recovery_model", "cc_arc6_phrase_recovery_model", "cc_arc6_error_production_model", "run_recovery", "run_panic_recovery")
c.check("F1: no Arc 7 production module imports or calls any Arc 6 recovery engine (only the generic failure/diagnostic capture)",
        not [n for n, t in arc7_src.items() if any(x in t for x in forbidden_imports)])
c.check("F2: the only Arc 6 module Arc 7 uses is the generic diagnostic model (grammar and table are parameters there)",
        {m for t in arc7_src.values() for m in re.findall(r"cc_arc6_\w+", t)} == {"cc_arc6_diagnostic_model"})
visible = " ".join(arc7_src[n] for n in arc7_src if n.startswith(("cc_arc7_m", "cc_arc7_sandbox", "cc_arc7_ui", "cc_arc7_semantic_visuals")))
c.check("F3: learner-visible Arc 7 text never claims STOP / PANIC / PHRASE recovery was performed for V1",
        not re.search(r"(performed|applied|ran|running|used)\s+(STOP|PANIC|PHRASE|panic-mode|phrase-level)|recovery (was )?(performed|applied)", visible, re.I))
c.check("F4: the Forge status panel labels Arc 6 recovery as V0-grammar-only",
        "Arc 6 recovery / diagnostics (V0 grammar only)" in arc7_src["cc_arc7_ui.py"])
c.finish()
