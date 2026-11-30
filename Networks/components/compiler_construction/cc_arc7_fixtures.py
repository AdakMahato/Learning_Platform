"""Compiler Construction Arc 7's explicit semantic fixture corpus (Part 40).

Fixtures are SOURCE TEXT ONLY. Every semantic fact any mission, visual or
Sandbox tool shows about a fixture comes from running
`cc_arc7_semantic_model.analyze_program` on it - nothing here (and nothing
downstream) hard-codes a symbol, a type or a diagnostic (Part 68).

V1 has no expression statements, so the spec's bare-expression invalid
examples (`true + 3;`, `3 && true;`, `!3;`, `true == 3;`) are wrapped in
`print(...)` - the same expressions in the only position the grammar allows.
"""

from __future__ import annotations

from dataclasses import dataclass

GROUP_VALID = "valid"
GROUP_INVALID = "invalid"
GROUP_CASCADE = "cascade"
GROUP_TRANSFER = "transfer"
GROUP_CAPSTONE = "capstone"
GROUP_SYNTAX = "syntax"


@dataclass(frozen=True)
class Fixture:
    fixture_id: str
    title: str
    group: str
    source: str


CAPSTONE_SOURCE = """int total = 10;

{
    bool ready = true;
    int total = 4;

    if (ready && total) {
        print(total);
    }

    int total = 9;
}

print(total + missing);"""

_FIXTURES: tuple[Fixture, ...] = (
    # ---- valid --------------------------------------------------------
    Fixture("simple_decl", "Declare and print", GROUP_VALID, "int x = 3;\nprint(x);"),
    Fixture("bool_decl", "A Boolean variable", GROUP_VALID, "bool ready = true;\nprint(ready);"),
    Fixture("nested_read", "Read an outer name from a block", GROUP_VALID, "int x = 1;\n{\n    print(x);\n}"),
    Fixture("shadow_basic", "The suspicious program (shadowing)", GROUP_VALID,
            "int x = 1;\n\n{\n    int x = 2;\n    print(x);\n}\n\nprint(x);"),
    Fixture("if_relational", "A relational condition", GROUP_VALID, "if (3 < 4) {\n    print(true);\n}"),
    Fixture("if_boolean", "A Boolean condition", GROUP_VALID, "if (true && false) {\n    print(3);\n}"),
    Fixture("three_level", "Three levels of x", GROUP_VALID,
            "int x = 1;\nprint(x);\n{\n    int x = 2;\n    print(x);\n    {\n        int x = 3;\n        print(x);\n    }\n    print(x);\n}\nprint(x);"),
    Fixture("ledger_multi", "Several declarations", GROUP_VALID,
            "int x = 1;\nint total = 4;\nbool ready = true;\nprint(total);"),
    Fixture("visibility_demo", "Declarations become visible in order", GROUP_VALID,
            "int a = 1;\nint b = a + 1;\n{\n    int c = b + a;\n    print(c);\n}\nprint(b);"),
    Fixture("sibling_blocks", "Sibling blocks reuse a name", GROUP_VALID,
            "int x = 1;\n{\n    int y = 2;\n    print(y);\n}\n{\n    int y = 3;\n    print(x + y);\n}"),
    Fixture("nested_ab", "Nested scopes A and B", GROUP_VALID,
            "int g = 1;\n{\n    int a = 2;\n    {\n        int b = 3;\n        print(g + a + b);\n    }\n    print(a);\n}\nprint(g);"),
    Fixture("if_else_scopes", "if / else blocks are separate scopes", GROUP_VALID,
            "int n = 5;\nif (n > 2) {\n    int label = 1;\n    print(label);\n} else {\n    int label = 2;\n    print(label + n);\n}"),
    Fixture("typed_mix", "int and bool together", GROUP_VALID,
            "int a = 6;\nbool big = a > 4;\nbool same = big == true;\nprint(same || false);"),
    # ---- invalid ------------------------------------------------------
    Fixture("use_before", "Use before declaration", GROUP_INVALID, "print(x);\nint x = 3;"),
    Fixture("self_ref", "Self-referencing initializer", GROUP_INVALID, "int x = x + 1;"),
    Fixture("dup_same_scope", "Same name, same scope", GROUP_INVALID, "int x = 1;\nint x = 2;"),
    Fixture("init_int_true", "int initialized with a Boolean", GROUP_INVALID, "int x = true;"),
    Fixture("init_bool_3", "bool initialized with an integer", GROUP_INVALID, "bool ready = 3;"),
    Fixture("arith_bool", "Boolean arithmetic", GROUP_INVALID, "print(true + 3);"),
    Fixture("and_int_bool", "Boolean operator on an int", GROUP_INVALID, "print(3 && true);"),
    Fixture("not_int", "Negating an int", GROUP_INVALID, "print(!3);"),
    Fixture("cond_int", "Integer condition", GROUP_INVALID, "if (3) {\n    print(1);\n}"),
    Fixture("eq_mixed", "Mixed equality", GROUP_INVALID, "print(true == 3);"),
    Fixture("rel_bool", "Ordering Booleans", GROUP_INVALID, "print(true < false);"),
    Fixture("assign_mismatch", "Assignment type mismatch", GROUP_INVALID, "bool x = true;\nx = 4;"),
    Fixture("scope_leak", "A name used after its scope ended", GROUP_INVALID, "{\n    int y = 1;\n}\nprint(y);"),
    Fixture("undeclared", "Undeclared name", GROUP_INVALID, "print(x);"),
    # ---- cascade ------------------------------------------------------
    Fixture("cascade_simple", "One unresolved name inside an expression", GROUP_CASCADE, "print(missing + 3);"),
    Fixture("cascade_chain", "An unresolved name feeding a later statement", GROUP_CASCADE,
            "int total = 5;\nint bigger = total + missing * 2;\nprint(bigger);"),
    Fixture("cascade_nested_op", "An invalid operation inside a larger expression", GROUP_CASCADE, "print((true + 3) * 2);"),
    # ---- syntax vs semantics ------------------------------------------
    Fixture("syntax_broken", "A syntax error", GROUP_SYNTAX, "int x = ;"),
    Fixture("semantic_broken", "A semantic error", GROUP_SYNTAX, "int x = true;"),
    # ---- transfer -----------------------------------------------------
    Fixture("transfer_a", "Transfer A: shadowing plus one type error", GROUP_TRANSFER,
            "int limit = 10;\nbool ok = limit > 5;\n{\n    int limit = 3;\n    bool ok = limit == 3;\n    print(ok);\n    limit = ok;\n}\nprint(limit);"),
    Fixture("transfer_b", "Transfer B: unresolved name beside valid work", GROUP_TRANSFER,
            "int base = 4;\nint scaled = base * factor;\nbool big = base > 2;\nprint(scaled + 1);\nprint(big);"),
    # ---- capstone -----------------------------------------------------
    Fixture("capstone_review", "The semantic code review", GROUP_CAPSTONE, CAPSTONE_SOURCE),
)

_MISSION_FIXTURES: tuple[Fixture, ...] = (
    Fixture("binding_checkpoint", "Binding checkpoint program", GROUP_VALID, """int n = 5;
{
    int n = 6;
    int m = n + 1;
    print(m);
}
print(n);"""),
    Fixture("shadow_no_inner", "The block without an inner declaration", GROUP_VALID, """int x = 1;

{
    print(x);
}

print(x);"""),
    Fixture("scope_source_order", "Shadowing starts only after the inner declaration", GROUP_VALID, """int v = 1;
{
    print(v);
    int v = 2;
    print(v);
}
print(v);"""),
    Fixture("post_exit", "After the block ends", GROUP_INVALID, """int a = 1;
{
    int b = 2;
    print(b);
}
print(a);
print(b);"""),
    Fixture("scope_recon", "Scope reconstruction program", GROUP_VALID, """int top = 1;
if (top > 0) {
    int a = 1;
    {
        int b = a;
        print(b);
    }
} else {
    int c = top;
    print(c);
}"""),
    Fixture("ledger_checkpoint", "Name ledger checkpoint program", GROUP_INVALID, """int a = 1;
bool flag = a > 0;
{
    int a = 2;
    int b = a + 3;
    print(b);
}
int flag = 5;"""),
    Fixture("order_challenge", "Source-order challenge", GROUP_VALID, """int v = 1;
print(v);
{
    print(v);
    int v = 2;
    print(v);
}"""),
    Fixture("unresolved_names", "Two kinds of unresolved name", GROUP_INVALID, """int known = 1;
print(known + unknown1);
{
    print(later);
    int later = 2;
}
print(later);"""),
    Fixture("dup_names", "Duplicates in two scopes", GROUP_INVALID, """int x = 1;
int x = 2;
print(x);
{
    int y = 1;
    int y = 2;
    print(y);
}"""),
    Fixture("condition_set", "Four conditions", GROUP_INVALID, """int x = 2;
bool ready = true;
if (x < 3) { }
if (ready) { }
if (3) { }
if (x + 1) { }"""),
    Fixture("mixed_types", "Mixed-type challenge", GROUP_INVALID, """int a = 2;
bool p = true;
print(a * 2 < a + 5);
print(p && a);
print(!(a > 1) || p);
print(a == p);
print(a + 4);"""),
    Fixture("type_derivation", "Type derivation tree", GROUP_VALID, """int a = 2;
int b = 7;
bool c = true;
bool d = false;
print((a + 2) * 3 > b && !(c == d));"""),
    Fixture("mixed_errors", "Mixed-error case", GROUP_INVALID, """int a = 1;
bool a = true;
print(a + b);
int c = a < 2;
if (c) {
    print(1);
}"""),
    Fixture("dup_use", "A duplicate followed by a use", GROUP_INVALID, """int x = 1;
int x = 2;
print(x);"""),
    Fixture("pass_demo", "Whole-pass demonstration", GROUP_INVALID, """int limit = 10;
bool ok = limit > 5;
{
    int limit = 3;
    print(limit + extra);
    ok = limit;
}"""),
)

_FIXTURES = _FIXTURES + _MISSION_FIXTURES

FIXTURES: dict[str, Fixture] = {f.fixture_id: f for f in _FIXTURES}


def get(fixture_id: str) -> Fixture:
    return FIXTURES[fixture_id]


def source_of(fixture_id: str) -> str:
    return FIXTURES[fixture_id].source


def by_group(group: str) -> tuple[Fixture, ...]:
    return tuple(f for f in _FIXTURES if f.group == group)


ALL_FIXTURES: tuple[Fixture, ...] = _FIXTURES
