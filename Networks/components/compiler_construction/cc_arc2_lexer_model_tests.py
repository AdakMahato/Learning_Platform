"""Independent-oracle tests for cc_arc2_lexer_model.py: candidate
matching, longest-match/priority arbitration, and the full ForgeLang V0
tokenizer, including every adversarial example from the Arc 2 design
brief (Part 33). Expected token sequences are hand-specified.

Run via:
    python -m components.compiler_construction.cc_arc2_lexer_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc2_lexer_model as lx

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


RULES = lx.build_forgelang_rules()
COMPILED = lx.compile_rules(RULES)


def cats(src: str) -> list[tuple[str, str]]:
    return [(t.category, t.lexeme) for t in lx.tokenize(src, COMPILED).tokens]


def errs(src: str) -> list[str]:
    return [e.character for e in lx.tokenize(src, COMPILED).errors]


# --- Candidate matches / arbitration -----------------------------------------

candidates = lx.candidate_matches(COMPILED, "print2", 0)
by_name = {c.rule_name: c for c in candidates}
check("candidate KEYWORD_PRINT accepts length 5 on 'print2'", by_name["KEYWORD_PRINT"].length == 5)
check("candidate IDENTIFIER accepts length 6 on 'print2'", by_name["IDENTIFIER"].length == 6)
winner = lx.arbitrate(candidates)
check("arbitration winner on 'print2' is IDENTIFIER (longest match beats keyword)", winner.category == "IDENTIFIER")
check("winning lexeme length is 6", winner.length == 6)

candidates_kw = lx.candidate_matches(COMPILED, "print", 0)
winner_kw = lx.arbitrate(candidates_kw)
check("arbitration winner on 'print' (exact) is KEYWORD (length tie broken by priority)", winner_kw.category == "KEYWORD")

candidates_slash = lx.candidate_matches(COMPILED, "//x", 0)
by_name_slash = {c.rule_name: c for c in candidates_slash}
check("SLASH rule's candidate length on '//x' is 1 (only consumes one '/')", by_name_slash["SLASH"].length == 1)
check("COMMENT rule's candidate length on '//x' is 3 (consumes the whole line)", by_name_slash["COMMENT"].length == 3)
winner_slash = lx.arbitrate(candidates_slash)
check("arbitration winner on '//x' is COMMENT (longest match beats slash)", winner_slash.rule_name == "COMMENT")

check("arbitrate([]) returns None", lx.arbitrate(()) is None)
no_match = lx.candidate_matches(COMPILED, "@", 0)
check("arbitrate on '@' (no rule matches) returns None", lx.arbitrate(no_match) is None)


# --- Full tokenization: exact expected sequences (Part 33's adversarial set) --

check("'int' -> [(KEYWORD, int)]", cats("int") == [("KEYWORD", "int")])
check("'print' -> [(KEYWORD, print)]", cats("print") == [("KEYWORD", "print")])
check("'int2' -> [(IDENTIFIER, int2)]  (NOT keyword+integer)", cats("int2") == [("IDENTIFIER", "int2")])
check("'print2' -> [(IDENTIFIER, print2)]  (NOT keyword+integer)", cats("print2") == [("IDENTIFIER", "print2")])
check("'_x' -> [(IDENTIFIER, _x)]", cats("_x") == [("IDENTIFIER", "_x")])
check("'_x2' -> [(IDENTIFIER, _x2)]", cats("_x2") == [("IDENTIFIER", "_x2")])
check("'x' -> [(IDENTIFIER, x)]", cats("x") == [("IDENTIFIER", "x")])
check("'counter2' -> [(IDENTIFIER, counter2)]", cats("counter2") == [("IDENTIFIER", "counter2")])
check("'0' -> [(INTEGER_LITERAL, 0)]", cats("0") == [("INTEGER_LITERAL", "0")])
check("'007' -> [(INTEGER_LITERAL, 007)]  (one token, not three)", cats("007") == [("INTEGER_LITERAL", "007")])
check("'42' -> [(INTEGER_LITERAL, 42)]", cats("42") == [("INTEGER_LITERAL", "42")])
check("'+' -> [(OPERATOR, +)]", cats("+") == [("OPERATOR", "+")])
check("'-' -> [(OPERATOR, -)]", cats("-") == [("OPERATOR", "-")])
check("'*' -> [(OPERATOR, *)]", cats("*") == [("OPERATOR", "*")])
check("'/' -> [(OPERATOR, /)]", cats("/") == [("OPERATOR", "/")])
check("'=' -> [(OPERATOR, =)]", cats("=") == [("OPERATOR", "=")])
check("'(' -> [(DELIMITER, ()]", cats("(") == [("DELIMITER", "(")])
check("')' -> [(DELIMITER, ))]", cats(")") == [("DELIMITER", ")")])
check("';' -> [(DELIMITER, ;)]", cats(";") == [("DELIMITER", ";")])
check("'//' -> [] (comment, skipped entirely)", cats("//") == [])
check("'// comment' -> [] (comment, skipped entirely)", cats("// comment") == [])
check("'int x = 4;' -> full expected sequence",
      cats("int x = 4;") == [("KEYWORD", "int"), ("IDENTIFIER", "x"), ("OPERATOR", "="),
                              ("INTEGER_LITERAL", "4"), ("DELIMITER", ";")])
check("'int x = 4; // comment' -> comment fully skipped, same tokens as without it",
      cats("int x = 4; // comment") == cats("int x = 4;"))
check("'print(x);' -> full expected sequence",
      cats("print(x);") == [("KEYWORD", "print"), ("DELIMITER", "("), ("IDENTIFIER", "x"),
                             ("DELIMITER", ")"), ("DELIMITER", ";")])
check("'2abc' -> INTEGER_LITERAL('2') then IDENTIFIER('abc') (maximal munch per position)",
      cats("2abc") == [("INTEGER_LITERAL", "2"), ("IDENTIFIER", "abc")])
check("'@' -> no tokens, one error", cats("@") == [] and errs("@") == ["@"])

# --- Empty / whitespace / comment-only / multi-line --------------------------

check("empty source -> no tokens, no errors", cats("") == [] and errs("") == [])
check("whitespace-only source -> no tokens", cats("   \t  ") == [])
check("comment-only source -> no tokens", cats("// just a comment") == [])
multiline = "int x = 4;\nint y = 7;\nprint(x + y);"
check("multi-line source tokenizes without error",
      errs(multiline) == [] and len(cats(multiline)) > 0)
check("repeated comments both fully skipped",
      cats("// one\n// two\nint x = 4;") == cats("int x = 4;"))
check("multiple whitespace characters (spaces+tabs) collapse to nothing",
      cats("int  \t  x") == cats("int x"))
check("adjacent tokens without whitespace: 'x=4' tokenizes correctly without spaces",
      cats("x=4") == [("IDENTIFIER", "x"), ("OPERATOR", "="), ("INTEGER_LITERAL", "4")])
check("adjacent delimiters without whitespace: '();' tokenizes correctly",
      cats("();") == [("DELIMITER", "("), ("DELIMITER", ")"), ("DELIMITER", ";")])

# --- Source position tracking (Part 24): exact line/column, end exclusive ----

result = lx.tokenize("int x = 4;", COMPILED)
t0 = result.tokens[0]
check("token 0 ('int') starts at index 0, line 1, col 1", (t0.start.index, t0.start.line, t0.start.column) == (0, 1, 1))
check("token 0 ('int') end is EXCLUSIVE: index 3 (one past the 't')", t0.end.index == 3)
t1 = result.tokens[1]  # 'x' after "int "
check("token 1 ('x') starts at index 4 (after 'int ')", t1.start.index == 4)

ml_result = lx.tokenize("int x = 4;\nint y = 7;", COMPILED)
line2_tokens = [t for t in ml_result.tokens if t.start.line == 2]
check("multi-line source: line 2 has tokens with line == 2", len(line2_tokens) > 0)
check("multi-line source: first line-2 token ('int') starts at column 1", line2_tokens[0].start.column == 1)

skip_result = lx.tokenize("int  x", COMPILED)
check("skipped whitespace still advances position: 'x' after 'int  ' starts at index 5",
      skip_result.tokens[1].start.index == 5)
check("skipped region is recorded in .skipped, not silently dropped", len(skip_result.skipped) == 1)

# --- Lexical error object shape -----------------------------------------------

err_result = lx.tokenize("int x = 4 @ 3;", COMPILED)
check("exactly one lexical error for 'int x = 4 @ 3;'", len(err_result.errors) == 1)
the_error = err_result.errors[0]
check("the error's offending character is '@'", the_error.character == "@")
check("the error carries a real source position (not None)", the_error.position is not None)
check("tokenization continues after the error (later tokens still produced)",
      any(t.lexeme == "3" for t in err_result.tokens))

# --- Trace shape (Part 7's Lexer trace requirements) --------------------------

trace = lx.tokenize_trace("x=4", COMPILED)
check("tokenize_trace produces one step per emitted+skipped unit (3 for 'x=4')", len(trace) == 3)
check("each trace step exposes real candidates (not empty)", all(len(s["candidates"]) > 0 for s in trace))
check("each successful trace step names its winning rule", all(s["winner"] is not None for s in trace))

error_trace = lx.tokenize_trace("@", COMPILED)
check("tokenize_trace on '@' produces exactly one step with an error message", len(error_trace) == 1 and error_trace[0]["error"] is not None)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
