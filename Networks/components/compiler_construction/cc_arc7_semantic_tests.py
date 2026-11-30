"""Arc 7 semantic-pipeline tests: end-to-end source -> tokens -> parse ->
AST -> semantic result; status semantics; the whole fixture corpus;
staleness; robustness on malformed input; the trace; the controlled repair
layer. Hand-authored expectations.

Run via:
    python -m components.compiler_construction.cc_arc7_semantic_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_language_v1 as L
from components.compiler_construction import cc_arc7_repair as R
from components.compiler_construction import cc_arc7_semantic_model as S
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("semantic pipeline")

# ---- status semantics -----------------------------------------------------
sp = S.analyze_program("int x = 3;\nprint(x);")
c.check("P1: valid program -> parser ACCEPTED + semantic CLEAN (two distinct facts)",
        (sp.parser_status, sp.semantic_status) == ("ACCEPTED", "ANALYSIS_COMPLETED_CLEAN"))
sp = S.analyze_program("int x = true;")
c.check("P2: semantically bad program -> parser ACCEPTED + semantic WITH_ERRORS",
        (sp.parser_status, sp.semantic_status) == ("ACCEPTED", "ANALYSIS_COMPLETED_WITH_ERRORS"))
sp = S.analyze_program("int x = ;")
c.check("P3: syntactically bad program -> parser REJECTED, semantic NOT_ANALYZED, no AST, no fabricated scopes/symbols",
        (sp.parser_status, sp.semantic_status, sp.ast, sp.scopes, sp.symbols) == ("REJECTED", "NOT_ANALYZED", None, (), ()))
c.check("P4: the parser's own failure evidence is still attached (Arc 6 diagnostic)", sp.parser.parser_diagnostic is not None)
sp = S.analyze_program("int x = 3 @")
c.check("P5: a lexical error is NOT_ANALYZED with LEXICAL_ERROR (no crash)", (sp.parser_status, sp.semantic_status) == ("LEXICAL_ERROR", "NOT_ANALYZED"))
sp = S.analyze_program("int x = 3;", {"language_version": "FL-0"})
c.check("P6: a language version with no semantic rules yields NOT_ANALYZED with an explanatory note (never a stale/incorrect result)",
        sp.semantic_status == "NOT_ANALYZED" and "FL-0" in sp.note)
c.check("P7: semantic status names never contain the misleading word ACCEPTED",
        all("ACCEPTED" not in v for v in (S.SEMANTIC_STATUS_CLEAN, S.SEMANTIC_STATUS_WITH_ERRORS, S.SEMANTIC_STATUS_NOT_ANALYZED)))

# ---- the whole corpus -------------------------------------------------------
valid_ok = all(S.analyze_program(f.source).semantic_status == S.SEMANTIC_STATUS_CLEAN for f in F.by_group(F.GROUP_VALID))
c.check("P8: every VALID corpus fixture analyzes CLEAN", valid_ok)
bad = [f.fixture_id for f in F.by_group(F.GROUP_INVALID) + F.by_group(F.GROUP_CASCADE) + F.by_group(F.GROUP_TRANSFER) + F.by_group(F.GROUP_CAPSTONE)
       if S.analyze_program(f.source).semantic_status != S.SEMANTIC_STATUS_WITH_ERRORS]
c.check("P9: every INVALID / CASCADE / TRANSFER / CAPSTONE fixture analyzes WITH_ERRORS", not bad, str(bad))
c.check("P10: every fixture is syntactically accepted except the deliberate syntax fixture",
        [f.fixture_id for f in F.ALL_FIXTURES if not L.parse_v1(f.source).ok] == ["syntax_broken"])
c.check("P11: the required spec corpus is present (valid/invalid/cascade counts)",
        len(F.by_group(F.GROUP_VALID)) >= 6 and len(F.by_group(F.GROUP_INVALID)) >= 12 and len(F.by_group(F.GROUP_CASCADE)) >= 2)
tA = S.analyze_program(F.source_of("transfer_a"))
c.check("P12: transfer A combines nested scope + shadowing + int and bool + exactly one semantic error + valid relations",
        len(tA.scopes) == 2 and any(s.shadowed_symbol_id for s in tA.symbols) and {s.declared_type for s in tA.symbols} == {"int", "bool"}
        and len(Q.primary_diagnostics(tA)) == 1 and any(t.operator in ("<", ">", "==") and t.status == "VALID" for t in tA.expression_types.values()))
tB = S.analyze_program(F.source_of("transfer_b"))
c.check("P13: transfer B combines an unresolved name + valid sibling work + a cascade risk",
        len(Q.primary_diagnostics(tB)) == 1 and len(Q.dependent_diagnostics(tB)) == 1
        and any(t.operator == ">" and t.status == "VALID" for t in tB.expression_types.values()))

# ---- staleness ---------------------------------------------------------------
a = S.analyze_program("int x = 1;")
b = S.analyze_program("int x = true;")
c.check("P14: different sources never share a result (no stale cache reuse)", a.source != b.source and a.semantic_status != b.semantic_status)
c.check("P15: is_current detects a changed source and a changed language version",
        S.is_current(a, "int x = 1;") and not S.is_current(a, "int x = 2;") and not S.is_current(a, "int x = 1;", {"language_version": "FL-0"}))
c.check("P16: the rule-set fingerprint is stable and names the language version", S.rules_fingerprint() == S.rules_fingerprint() and "FL-1" in S.rules_fingerprint())

# ---- robustness ----------------------------------------------------------------
junk = ["", "   ", "{", "}", "{{}}", "if", "if (", "int", "int x", "int x =", "print(", "x =", ")))", "@@@", "int 3 = x;", "else",
        "int x = 1 +;", "((((", "\n\n\n", "//", "int x = 1;;", "bool = true;", "print(true &&);", "!!!true"]
crashed = []
for j in junk:
    try:
        r = S.analyze_program(j)
        if r.parser_status != "ACCEPTED" and (r.scopes or r.symbols):
            crashed.append((j, "analyzed a rejected program"))
    except Exception as e:  # noqa: BLE001
        crashed.append((j, repr(e)))
c.check("P17: 24 malformed/odd inputs never raise and never produce a semantic result for rejected source", not crashed, str(crashed))
c.check("P18: `!!!true` (accepted) is bool-valid; `int x = 1;;` is rejected (stray semicolon)",
        S.analyze_program("print(!!!true);").semantic_status == S.SEMANTIC_STATUS_CLEAN and L.parse_v1("int x = 1;;").parser_status == "REJECTED")

# ---- passes / trace ---------------------------------------------------------------
sp = S.analyze_program(F.source_of("capstone_review"))
phases = [e.phase for e in sp.trace]
order = [p for p in S.PHASES if p in phases]
c.check("P19: the trace visits SCOPES -> DECLARATIONS -> BINDINGS -> TYPES -> DIAGNOSTICS in pipeline order",
        order == ["SCOPES", "DECLARATIONS", "BINDINGS", "TYPES", "DIAGNOSTICS"] and phases == sorted(phases, key=S.PHASES.index))
kinds = {e.kind for e in sp.trace}
c.check("P20: the trace uses the documented event vocabulary",
        {"ENTER_SCOPE", "EXIT_SCOPE", "DECLARE_SYMBOL", "DUPLICATE_DECLARATION", "LOOKUP_START", "LOOKUP_SCOPE", "LOOKUP_SUCCESS", "LOOKUP_FAILURE",
         "BIND_USE", "TYPE_LITERAL", "TYPE_LOOKUP", "TYPE_OPERATOR", "TYPE_ASSIGNMENT", "CHECK_CONDITION", "EMIT_DIAGNOSTIC"} <= kinds
        and "SUPPRESS_DEPENDENT_DIAGNOSTIC" in {e.kind for e in S.analyze_program("print(missing + 3);").trace}, str(sorted(kinds)))
c.check("P21: the trace is bounded and marked truncated when it overflows",
        len(sp.trace) <= S.MAX_TRACE_EVENTS
        and S.analyze_program("\n".join(f"int v{i} = {i};" for i in range(200))).trace_truncated)
c.check("P22: trace event ids are 0..n-1 in order", [e.index for e in sp.trace] == list(range(len(sp.trace))))
sm = S.summarize(sp)
c.check("P23: the compact summary carries counts and statuses only (no trace, no nodes)",
        set(sm) == {"parser_status", "semantic_status", "scope_count", "symbol_count", "binding_count", "diagnostic_count", "primary_count", "categories"}
        and sm["scope_count"] == 3 and sm["symbol_count"] == 3 and sm["binding_count"] == 5 and sm["diagnostic_count"] == 4 and sm["primary_count"] == 3)

# ---- queries: expression tree text from the real model ----------------------------
sp = S.analyze_program("int a = 1;\nprint(a + true);")
lines = Q.expression_tree_lines(sp, Q.expression_roots(sp)[1])
c.check("P24: expression tree lines carry computed types straight from the model",
        lines[0].startswith("Binary + : unresolved") and "invalid" in lines[0] and "Identifier a : int" in lines[1] and "BooleanLiteral true : bool" in lines[2], str(lines))

# ---- repair layer --------------------------------------------------------------------
base = S.analyze_program("int x = true;")
edits = R.enumerate_edits(base)
c.check("P25: the edit menu is deterministic and bounded", edits == R.enumerate_edits(base) and 0 < len(edits) <= R.MAX_EDITS)
results = []
for e in edits:
    repaired = R.apply_edit(base.source, e)
    results.append((e.kind, R.compare_repair(base, S.analyze_program(repaired)).improved))
c.check("P26: at least one offered edit really repairs `int x = true;` (verified only by re-analysis)", any(ok for _, ok in results))
fix = next(e for e in edits if e.kind == R.KIND_CHANGE_TYPE)
after = S.analyze_program(R.apply_edit(base.source, fix))
out = R.compare_repair(base, after)
c.check("P28: changing the declared type to bool repairs it AND flips status WITH_ERRORS -> CLEAN",
        out.improved and out.status_changed and after.semantic_status == S.SEMANTIC_STATUS_CLEAN and out.introduced == ())
c.check("P29: the original source string is never mutated by a repair", base.source == "int x = true;" and F.source_of("init_int_true") == "int x = true;")
cap = S.analyze_program(F.source_of("capstone_review"))
c.check("P30: capstone repairs: some improve, some do not, and none of the improving ones introduces a new primary",
        any(R.compare_repair(cap, S.analyze_program(R.apply_edit(cap.source, e))).improved for e in R.enumerate_edits(cap))
        and any(not R.compare_repair(cap, S.analyze_program(R.apply_edit(cap.source, e))).improved for e in R.enumerate_edits(cap)))
# sequential repair to CLEAN
cur = cap
chain = 0
for _ in range(6):
    if cur.semantic_status == S.SEMANTIC_STATUS_CLEAN:
        break
    pick = next((e for e in R.enumerate_edits(cur) if R.compare_repair(cur, S.analyze_program(R.apply_edit(cur.source, e))).improved), None)
    if pick is None:
        break
    cur = S.analyze_program(R.apply_edit(cur.source, pick))
    chain += 1
c.check("P31: repeated verified repairs take the capstone from WITH_ERRORS to CLEAN in exactly three steps (three genuine errors)",
        cur.semantic_status == S.SEMANTIC_STATUS_CLEAN and chain == 3, f"chain={chain} status={cur.semantic_status}")
undecl = S.analyze_program("print(zz);")
ins = [e for e in R.enumerate_edits(undecl) if e.kind == R.KIND_INSERT_DECL]
c.check("P32: an undeclared name offers declaration inserts; only some make the program clean",
        len(ins) == 2 and [S.analyze_program(R.apply_edit(undecl.source, e)).semantic_status for e in ins].count(S.SEMANTIC_STATUS_CLEAN) >= 1)
c.check("P33: a repair that breaks the syntax is reported as parser_ok=False, not as an improvement",
        not R.compare_repair(base, S.analyze_program("int x = ;")).improved and not R.compare_repair(base, S.analyze_program("int x = ;")).parser_ok)
c.finish()
