"""Arc 9 fixtures: the running ForgeLang V1 examples, the capstone, semantically-invalid inputs, and the tiny ABSTRACT ForgeIR
examples used to teach control-flow graphs.

The abstract IR examples (`IR_EXAMPLES`) are explicitly NOT ForgeLang programs: ForgeLang V1 has no loops, and Arc 9 does not
add any. They exist only so a CFG with a cycle, an unreachable block or a broken edge can be examined.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_ir_model as ir

NL = chr(10)


def _src(*lines: str) -> str:
    return NL.join(lines)


@dataclass(frozen=True)
class Program:
    program_id: str
    title: str
    source: str


CAPSTONE = _src(
    "int limit = 12;", "{", "    int inner = 5;", "    bool ok = inner * 2 < limit;", "",
    "    if (ok || limit == 12) {", "        print(inner + limit);", "    } else {", "        print(limit - inner);", "    }", "}")

_PROGRAMS = (
    Program("lit", "Print a literal", "print(2);"),
    Program("sum", "Print 2 + 3", "print(2 + 3);"),
    Program("prec", "Example A: precedence is already in the tree", "print(2 + 3 * 4);"),
    Program("paren", "Parentheses guide structure only", "print((2 + 3) * 4);"),
    Program("cmp", "A comparison", "print(3 < 5);"),
    Program("not", "Unary not", "print(!true);"),
    Program("logic", "&& and || as value-producing operations", "print(true && false || true);"),
    Program("divide", "Integer division", "print(7 / 2);"),
    Program("two_vars", "Example B: two variables", _src("int x = 3;", "int y = 4;", "print(x + y);")),
    Program("assign", "Declaration then assignment", _src("int x = 3;", "x = x + 1;", "print(x);")),
    Program("shadow", "Example C: shadowing", _src("int x = 10;", "{", "    int x = 20;", "    print(x);", "}", "print(x);")),
    Program("if_else", "Example D: if / else", _src("int x = 5;", "", "if (x < 10) {", "    print(x);", "} else {", "    print(0);", "}")),
    Program("if_only", "if without else", _src("int x = 5;", "if (x > 3) {", "    print(x);", "}")),
    Program("nested_if", "Nested conditionals", _src("int x = 7;", "if (x > 3) {", "    if (x < 10) {", "        print(x);", "    } else {", "        print(0);", "    }", "} else {", "    print(1);", "}")),
    Program("integrated", "Example E: the running integrated program",
            _src("int total = 10;", "{", "    int bonus = 2;", "    bool ready = true;", "    if (ready && bonus < total) {", "        print(total + bonus);", "    }", "}", "print(total);")),
    Program("mixed", "Mixed expressions", _src("int a = 6;", "int b = 3;", "bool big = a / b > 1 && !(a == b);", "print(big);", "print(a - b * 2);")),
    Program("multi_print", "Several print statements", _src("print(1);", "print(2 * 3);", "print(true);")),
    Program("deep_shadow", "Three nested scopes", _src("int v = 1;", "{", "    int v = 2;", "    {", "        int v = 3;", "        print(v);", "    }", "    print(v);", "}", "print(v);")),
    Program("empty", "An empty program", ""),
    Program("else_assign", "Assignment inside branches", _src("int r = 0;", "int n = 4;", "if (n > 2) {", "    r = n * 2;", "} else {", "    r = 0;", "}", "print(r);")),
    Program("divzero", "A run-time fault (division by zero)", "print(1 / 0);"),
    Program("lit_bool", "Print a Boolean literal", "print(true);"),
    Program("nested", "Nested parenthesized expressions", "print((1 + 2) * (3 + 4));"),
    Program("nested_small", "A small nested conditional", _src("if (true) {", "    if (false) {", "        print(1);", "    }", "}")),
    Program("if_assign", "A conditional that assigns", _src("int n = 4;", "if (n > 2) {", "    n = n * 2;", "} else {", "    n = 0;", "}")),
    Program("read_print", "Declare, then print the variable", _src("int x = 3;", "print(x);")),
)
PROGRAMS: dict[str, Program] = {p.program_id: p for p in _PROGRAMS}
ALL_PROGRAMS = _PROGRAMS
PROGRAMS["capstone"] = Program("capstone", "The capstone program", CAPSTONE)

# semantically INVALID or unparseable sources: lowering must be BLOCKED for each
INVALID_SOURCES: dict[str, str] = {
    "syntax": "int x = ;",
    "undeclared": "print(y);",
    "type_mismatch": "bool b = 3;",
    "duplicate": _src("int x = 1;", "int x = 2;", "print(x);"),
    "bad_condition": _src("if (3) {", "    print(1);", "}"),
    "use_before_decl": _src("print(x);", "int x = 3;"),
}


def source_of(pid: str) -> str:
    return PROGRAMS[pid].source


# ------------------------------------------------------------------------------------------------ abstract IR-only examples
IR_EXAMPLES: dict[str, tuple[str, tuple[str, ...], str]] = {
    "diamond": ("A conditional diamond (abstract IR)", (
        "CONST t0, true", "CJUMP t0, L_a, L_b", "LABEL L_a", "CONST t1, 1", "PRINT t1", "JUMP L_end", "LABEL L_b", "CONST t2, 2", "PRINT t2", "LABEL L_end"), "branch and join"),
    "cycle": ("A CFG with a cycle - a transfer example, NOT a ForgeLang feature", (
        "CONST t0, true", "LABEL L_top", "CJUMP t0, L_body, L_out", "LABEL L_body", "JUMP L_top", "LABEL L_out"), "a back edge makes execution unbounded"),
    "unreachable": ("A block no path reaches (abstract IR)", (
        "CONST t0, 1", "JUMP L_end", "LABEL L_dead", "PRINT t0", "LABEL L_end"), "code after an unconditional jump"),
    "straight": ("Straight-line IR (abstract)", ("CONST t0, 1", "CONST t1, 2", "BIN t2, t0, +, t1", "PRINT t2"), "one block"),
    "fall": ("Two blocks joined by fall-through (abstract)", ("CONST t0, 1", "LABEL L_a", "PRINT t0"), "a label starts a new block; control falls into it"),
}


def ir_example(name: str) -> ir.IRUnit:
    return ir.parse_unit(IR_EXAMPLES[name][1])
