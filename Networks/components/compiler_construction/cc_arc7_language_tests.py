"""Arc 7 language tests: the ForgeLang V1 extension (lexer + grammar +
parser + AST) and V0 backward compatibility. Expected values are authored
by hand here, never read back from the code under test.

Run via:
    python -m components.compiler_construction.cc_arc7_language_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc2_lexer_model as lx
from components.compiler_construction import cc_arc3_grammar_model as gm3
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc4_syntax_model as sx4
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_language_v1 as L
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("language")

# ---- A. V1 grammar is LL(1), verified through the real Arc 4 machinery ----
c.check("A1: V1 grammar has no LL(1) table conflicts", L.v1_conflicts() == [])
c.check("A2: V1 grammar validates structurally", gm3.validate_grammar(L.V1_GRAMMAR) == [])
# `program` is nullable too: program -> statement_list -> epsilon (an empty program is valid).
hand_nullable = {"program", "statement_list", "else_part", "logical_or_tail", "logical_and_tail", "equality_tail",
                 "relational_tail", "additive_tail", "term_tail"}
c.check("A3: nullable set equals the hand-derived set", set(L.V1_NULLABLE.nullable) == hand_nullable, str(L.V1_NULLABLE.nullable))
fs = L.V1_FIRST.first_sets
c.check("A4: FIRST(statement) hand-derived", set(fs["statement"]) == {"INT", "BOOL", "IDENTIFIER", "PRINT", "IF", "LBRACE"})
c.check("A5: FIRST(expression) hand-derived", set(fs["expression"]) == {"INTEGER", "TRUE", "FALSE", "IDENTIFIER", "LPAREN", "NOT"})
cell = L.V1_TABLE.cell("else_part", "ELSE")
c.check("A6: table cell (else_part, ELSE) uniquely predicts `else_part -> ELSE block`",
        len(cell.productions) == 1 and cell.productions[0].rhs == ("ELSE", "block"))
fo = L.V1_FOLLOW.follow_sets
c.check("A7: FOLLOW(else_part) never contains ELSE (no dangling-else ambiguity) but does contain RBRACE and EOF",
        "ELSE" not in fo["else_part"] and {"RBRACE", "EOF"} <= set(fo["else_part"]))
c.check("A8: the `type` nonterminal predicts INT and BOOL",
        L.V1_TABLE.cell("type", "INT").productions[0].rhs == ("INT",) and L.V1_TABLE.cell("type", "BOOL").productions[0].rhs == ("BOOL",))

# ---- B. V1 lexer --------------------------------------------------------


def toks_of(src):
    r = L.tokenize_v1(src)
    return [(t.category, t.lexeme) for t in r.tokens], r.errors


toks, errs = toks_of("bool ok = a == b || c != d && !e;")
c.check("B1: == != && || ! lex as single tokens",
        toks == [("KEYWORD", "bool"), ("IDENTIFIER", "ok"), ("OPERATOR", "="), ("IDENTIFIER", "a"), ("OPERATOR", "=="),
                 ("IDENTIFIER", "b"), ("OPERATOR", "||"), ("IDENTIFIER", "c"), ("OPERATOR", "!="), ("IDENTIFIER", "d"),
                 ("OPERATOR", "&&"), ("OPERATOR", "!"), ("IDENTIFIER", "e"), ("DELIMITER", ";")] and not errs, str(toks))
toks, _ = toks_of("a <= b >= c < d > e")
c.check("B2: relational operators use maximal munch", [t[1] for t in toks if t[0] == "OPERATOR"] == ["<=", ">=", "<", ">"])
toks, _ = toks_of("true false if else iffy trueish elsewhere")
c.check("B3: keywords win equal-length ties; longer identifiers win by length",
        toks == [("KEYWORD", "true"), ("KEYWORD", "false"), ("KEYWORD", "if"), ("KEYWORD", "else"),
                 ("IDENTIFIER", "iffy"), ("IDENTIFIER", "trueish"), ("IDENTIFIER", "elsewhere")], str(toks))
toks, _ = toks_of("{ }")
c.check("B4: braces are delimiters", toks == [("DELIMITER", "{"), ("DELIMITER", "}")])
c.check("B5: an unknown character is a structured lexical error, not a crash",
        L.parse_v1("int x = 3 @").parser_status == L.STATUS_LEXICAL_ERROR)
c.check("B6: single & and | (not in V1) are lexical errors", bool(toks_of("a & b")[1]) and bool(toks_of("a | b")[1]))

# ---- C. V0 backward compatibility ---------------------------------------
V0_SOURCES = ["int x = 4;", "int x = 4; int y = 7; print(x + y);", "print((x + 2) * (y - 3));",
              "int x = 1; // a comment\nprint(x);", "x = x * 2 / 3 - 1;", "int result = (3 + 4) * 2;"]
v0_rules = lx.compile_rules(lx.build_forgelang_rules())
same_tokens = True
same_parse = True
for src in V0_SOURCES:
    v0 = lx.tokenize(src, v0_rules)
    v1 = L.tokenize_v1(src)
    same_tokens &= ([(t.category, t.lexeme, t.start.index, t.end.index) for t in v0.tokens]
                    == [(t.category, t.lexeme, t.start.index, t.end.index) for t in v1.tokens])
    v0r, v1r = sm3.parse_program(src), L.parse_v1(src)
    same_parse &= v0r.ok and v1r.ok and [s.kind for s in v0r.ast.statements] == [s.kind for s in v1r.ast.statements]
c.check("C1: every V0 program tokenizes identically (category, lexeme, span) under V1", same_tokens)
c.check("C2: every V0 program parses under BOTH pipelines with the same statement kinds", same_parse)
c.check("C3: the V0 lexer is untouched - `true` is still an identifier and `{` still an error",
        [t.category for t in lx.tokenize("true", v0_rules).tokens] == ["IDENTIFIER"] and bool(lx.tokenize("{", v0_rules).errors))
c.check("C4: the V0 predictive grammar is unchanged (12 V0 terminals, no V1 columns)",
        "BOOL" not in sx4.GRAMMAR.terminals and "LBRACE" not in sx4.GRAMMAR.terminals and len(sx4.GRAMMAR.terminals) == 12)
tokens = sm3.tokenize_syntax("int x = 4;")
c.check("C5: the V0 parser still accepts V0 programs",
        pmod.run_parser(sx4.GRAMMAR, sx4.TABLE, sm3.terminals_of(tokens), tokens=tokens).accepted)


def _v0_rejects(src):
    try:
        return not sm3.parse_program(src).ok
    except Exception:
        return True


c.check("C6: the V0 pipeline still rejects V1-only syntax", _v0_rejects("if (x) { print(x); }"))
v0_contract = {"keywords": ["int", "print"], "operators": ["+", "-", "*", "/", "="], "delimiters": ["(", ")", ";"],
               "status": "frozen-for-lexical-analysis"}
snapshot = {k: list(v) if isinstance(v, list) else v for k, v in v0_contract.items()}
v1_view = L.materialize_v1_contract(v0_contract)
c.check("C7: materializing V1 never mutates the V0 contract", v0_contract == snapshot)
c.check("C8: materialized V1 = V0 + delta (V0 entries kept, V1 entries added)",
        set(v1_view["keywords"]) == {"int", "print", "bool", "true", "false", "if", "else"}
        and set(v1_view["operators"]) >= {"+", "==", "&&", "||", "!"} and set(v1_view["delimiters"]) >= {"{", "}"}
        and v1_view["language_version"] == "FL-1" and v1_view["extends"] == "FL-0")

# ---- D. V1 parsing + AST -----------------------------------------------
r = L.parse_v1("int x = 1;\n{\n    bool b = x < 3 && !false;\n    if (b) { print(x); } else { print(0); }\n}")
c.check("D1: a V1 program with block/if/else/&&/! is accepted by the real Arc 5 parser", r.ok and r.trace.accepted)
expected_shape = ("Program", (
    ("Declaration", "int", "x", ("IntegerLiteral", 1)),
    ("Block", (
        ("Declaration", "bool", "b", ("BinaryExpression", "&&", ("BinaryExpression", "<", ("Identifier", "x"), ("IntegerLiteral", 3)),
                                       ("UnaryExpression", "!", ("BooleanLiteral", False)))),
        ("IfStatement", ("Identifier", "b"), ("Block", (("Print", ("Identifier", "x")),)), ("Block", (("Print", ("IntegerLiteral", 0)),))),
    )),
))
c.check("D2: the AST equals the hand-authored expected shape", r.ast.shape() == expected_shape, str(r.ast.shape()))
shape = L.parse_v1("print(1 - 2 - 3);").ast.statements[0].value.shape()
c.check("D3: left associativity gives (1-2)-3",
        shape == ("BinaryExpression", "-", ("BinaryExpression", "-", ("IntegerLiteral", 1), ("IntegerLiteral", 2)), ("IntegerLiteral", 3)))
shape = L.parse_v1("print(a || b && c);").ast.statements[0].value.shape()
c.check("D4: && binds tighter than ||",
        shape == ("BinaryExpression", "||", ("Identifier", "a"), ("BinaryExpression", "&&", ("Identifier", "b"), ("Identifier", "c"))))
shape = L.parse_v1("print(a + b < c == d);").ast.statements[0].value.shape()
c.check("D5: precedence tower: + under < under ==",
        shape == ("BinaryExpression", "==", ("BinaryExpression", "<", ("BinaryExpression", "+", ("Identifier", "a"), ("Identifier", "b")),
                                              ("Identifier", "c")), ("Identifier", "d")))
c.check("D6: `if` without else has no else block", L.parse_v1("if (true) { }").ast.statements[0].else_block is None)
src = "int abc = 12;"
decl = L.parse_v1(src).ast.statements[0]
c.check("D7: declaration spans are exact source offsets (name, type, statement)",
        src[slice(*decl.name_span)] == "abc" and src[slice(*decl.type_span)] == "int" and src[slice(*decl.span)] == src)
c.check("D8: line/column convention is 1-based like Arc 2", ast1.line_col("a\nbc", 3) == (2, 2) and ast1.line_col("a\nbc", 0) == (1, 1))
bad = L.parse_v1("int x = ;")
c.check("D9: a syntax error is a structured parser failure routed to Arc 6 (status + failure + diagnostic)",
        bad.parser_status == L.STATUS_PARSER_REJECTED and bad.parser_failure is not None
        and bad.parser_diagnostic is not None and bad.ast is None)
c.check("D10: `else` without `if` is rejected", L.parse_v1("else { }").parser_status == L.STATUS_PARSER_REJECTED)
c.check("D11: expression statements do not exist in V1", L.parse_v1("true + 3;").parser_status == L.STATUS_PARSER_REJECTED)
c.check("D12: an empty program (and a comment-only program) is accepted", L.parse_v1("").ok and L.parse_v1("// only a comment").ok)


# ---- E. deterministic node identity --------------------------------------
def ids(src):
    L.parse_v1.cache_clear()
    p = L.parse_v1(src)
    return [(n.node_id, n.kind) for n in ast1.walk(p.ast)]


a = ids("int x = 1;\n{ print(x + 2); }")
L.parse_v1("print(1);")  # an unrelated parse in between
b = ids("int x = 1;\n{ print(x + 2); }")
c.check("E1: node ids are identical across reparses (no process-global counter)", a == b)
c.check("E2: ids are pre-order N0, N1, ... with no gaps", [i for i, _ in a] == [f"N{k}" for k in range(len(a))])

# ---- regression: a parenthesised operand's span includes its parentheses (found by the independent oracle) ----
_p = L.parse_v1("print((a + 2) * 3);")
_root = _p.ast.statements[0].value
c.check("F1: `(a + 2) * 3` spans from the opening parenthesis, and its left operand `(a + 2)` includes both parentheses",
        _p.source[slice(*_root.span)] == "(a + 2) * 3" and _p.source[slice(*_root.left.span)] == "(a + 2)")
_q = L.parse_v1("print(!(true && false));")
c.check("F2: a parenthesised operand of `!` keeps its parentheses", _q.source[slice(*_q.ast.statements[0].value.operand.span)] == "(true && false)")
c.finish()
