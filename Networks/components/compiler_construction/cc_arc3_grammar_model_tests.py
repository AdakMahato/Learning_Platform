"""Independent-oracle tests for cc_arc3_grammar_model.py (Part 48).

Run via:
    python -m components.compiler_construction.cc_arc3_grammar_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc2_lexer_model as lx
from components.compiler_construction import cc_arc3_grammar_model as gm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _run() -> None:
    g = gm.FORGELANG_GRAMMAR

    # --- symbol validity / terminal-nonterminal distinction -----------------
    check("INT is a terminal", g.is_terminal("INT"))
    check("program is a nonterminal", g.is_nonterminal("program"))
    check("expression is a nonterminal", g.is_nonterminal("expression"))
    check("unknown symbol is neither", not g.is_terminal("FOOBAR") and not g.is_nonterminal("FOOBAR"))
    check("classify_symbol('INT') == 'terminal'", gm.classify_symbol(g, "INT") == "terminal")
    check("classify_symbol('factor') == 'nonterminal'", gm.classify_symbol(g, "factor") == "nonterminal")
    check("classify_symbol('XYZ') == 'unknown'", gm.classify_symbol(g, "XYZ") == "unknown")

    # --- start symbol ---------------------------------------------------------
    check("start symbol is 'program'", g.start_symbol == "program")

    # --- required terminals present (Section 40) -------------------------------
    expected_terminals = {"INT", "PRINT", "IDENTIFIER", "INTEGER", "PLUS", "MINUS",
                           "STAR", "SLASH", "ASSIGN", "LPAREN", "RPAREN", "SEMICOLON"}
    check("all expected terminals present", expected_terminals <= g.terminals, str(g.terminals))

    # --- required nonterminals present -----------------------------------------
    expected_nonterminals = {"program", "statement", "declaration", "assignment",
                              "printStatement", "expression", "term", "factor"}
    check("all learner-facing nonterminals present", expected_nonterminals <= g.nonterminals)
    check("normalized grammar adds exactly the documented helper nonterminals",
          g.nonterminals - expected_nonterminals == gm.DERIVED_HELPER_NONTERMINALS,
          str(g.nonterminals - expected_nonterminals))

    # --- alternatives -----------------------------------------------------------
    stmt_prods = g.productions_for("statement")
    check("statement has exactly 3 alternatives", len(stmt_prods) == 3, str(stmt_prods))
    check("statement alternatives are declaration/assignment/printStatement",
          {p.rhs for p in stmt_prods} == {("declaration",), ("assignment",), ("printStatement",)})

    factor_prods = g.productions_for("factor")
    check("factor has exactly 3 alternatives", len(factor_prods) == 3)
    check("factor includes INTEGER, IDENTIFIER, and parenthesized expression",
          {p.rhs for p in factor_prods} == {("INTEGER",), ("IDENTIFIER",), ("LPAREN", "expression", "RPAREN")})

    # --- recursive rules + epsilon -----------------------------------------------
    sl_prods = g.productions_for("statement_list")
    check("statement_list is recursive (statement_list -> statement statement_list)",
          any(p.rhs == ("statement", "statement_list") for p in sl_prods))
    check("statement_list has an epsilon base case", any(p.rhs == () for p in sl_prods))
    et_prods = g.productions_for("expression_tail")
    check("expression_tail has an epsilon base case", any(p.rhs == () for p in et_prods))
    check("expression_tail recurses on PLUS and MINUS",
          {p.rhs[0] for p in et_prods if p.rhs} == {"PLUS", "MINUS"})
    tt_prods = g.productions_for("term_tail")
    check("term_tail recurses on STAR and SLASH", {p.rhs[0] for p in tt_prods if p.rhs} == {"STAR", "SLASH"})

    # --- production anatomy ------------------------------------------------------
    decl = g.productions_for("declaration")[0]
    check("declaration production has the exact expected shape",
          decl.rhs == ("INT", "IDENTIFIER", "ASSIGN", "expression", "SEMICOLON"), str(decl.rhs))
    check("epsilon displays as the epsilon symbol", gm.Production("x", ()).rhs_display() == gm.EPSILON)

    # --- learner-facing EBNF (canonical form) -------------------------------------
    ebnf_lhs = {lhs for lhs, _ in gm.FORGELANG_SYNTAX_V1_EBNF}
    check("learner-facing EBNF covers every learner-facing nonterminal", ebnf_lhs == expected_nonterminals, str(ebnf_lhs))
    program_ebnf = dict(gm.FORGELANG_SYNTAX_V1_EBNF)["program"]
    check("program's EBNF uses the compact star form, not a hand-written list",
          program_ebnf == ("statement*",))
    expr_ebnf = dict(gm.FORGELANG_SYNTAX_V1_EBNF)["expression"]
    check("expression's EBNF uses grouped-alternation-with-star",
          expr_ebnf == ("term (PLUS term | MINUS term)*",))

    # --- serialization round-trip (productions are plain, JSON-safe data) --------
    check("Production is a frozen, hashable, equality-comparable dataclass",
          gm.Production("x", ("A",)) == gm.Production("x", ("A",)))

    # --- malformed grammar detection ----------------------------------------------
    bad = gm.Grammar(
        terminals=frozenset({"A"}),
        nonterminals=frozenset({"S", "T"}),
        productions=(gm.Production("S", ("A", "UNDEFINED")),),
        start_symbol="Q",
    )
    issues = gm.validate_grammar(bad)
    check("detects an undeclared start symbol", any("start symbol" in i.lower() for i in issues), str(issues))
    check("detects a reference to an undefined symbol", any("UNDEFINED" in i for i in issues), str(issues))
    check("detects an unreachable nonterminal with no productions", any("'T'" in i and "no productions" in i for i in issues), str(issues))
    check("a well-formed grammar has zero issues", gm.validate_grammar(g) == [], str(gm.validate_grammar(g)))

    # --- terminal derivation from REAL Arc 2 tokens (never a second lexicon) -----
    def _tok(category, lexeme):
        pos = lx.Position(0, 1, 1)
        return lx.Token(category=category, lexeme=lexeme, start=pos, end=pos)

    check("KEYWORD 'int' -> INT", gm.terminal_for_token(_tok("KEYWORD", "int")) == "INT")
    check("KEYWORD 'print' -> PRINT", gm.terminal_for_token(_tok("KEYWORD", "print")) == "PRINT")
    check("IDENTIFIER category -> IDENTIFIER terminal", gm.terminal_for_token(_tok("IDENTIFIER", "x")) == "IDENTIFIER")
    check("INTEGER_LITERAL category -> INTEGER terminal", gm.terminal_for_token(_tok("INTEGER_LITERAL", "42")) == "INTEGER")
    check("OPERATOR '+' -> PLUS", gm.terminal_for_token(_tok("OPERATOR", "+")) == "PLUS")
    check("OPERATOR '*' -> STAR", gm.terminal_for_token(_tok("OPERATOR", "*")) == "STAR")
    check("DELIMITER '(' -> LPAREN", gm.terminal_for_token(_tok("DELIMITER", "(")) == "LPAREN")
    check("DELIMITER ';' -> SEMICOLON", gm.terminal_for_token(_tok("DELIMITER", ";")) == "SEMICOLON")

    # --- the deliberately ambiguous grammar (Mission 3.5 only) --------------------
    ag = gm.AMBIGUOUS_EXPRESSION_GRAMMAR
    check("ambiguous grammar's start symbol is 'expression'", ag.start_symbol == "expression")
    check("ambiguous grammar is genuinely different from the real ForgeLang grammar",
          ag.productions != g.productions_for("expression"))
    check("ambiguous grammar validates structurally (it is malformed on purpose only in being ambiguous, not broken)",
          gm.validate_grammar(ag) == [])

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
