"""ForgeLang programs for Arc 14: teaching fixtures for the target, selection, storage, control-flow, register-pressure and capstone missions. Every program terminates, so each has a determinate behavior to compare
the ForgeCPU run against. (Arc 13's `cc_arc13_fixtures` programs are reused where they already serve; these add what the backend needs: operand order, division, booleans, a join, deep expressions, shadowing.)"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionProgram

NL = "\n"


@dataclass(frozen=True)
class Fixture:
    pid: str
    title: str
    purpose: str
    source: str


def _src(*lines: str) -> str:
    return NL.join(lines) + NL


FIXTURES = (
    Fixture("a14_sum", "Add two values", "the smallest complete program: constants, storage, an addition, output", _src("int x = 3;", "int y = 4;", "print(x + y);")),
    Fixture("a14_order", "Subtract and divide", "operand order: SUB and DIV are not commutative", _src("int a = 9;", "int b = 4;", "print(a - b);", "print(a / b);", "print(b - a);")),
    Fixture("a14_calc", "A calculated result", "a short chain of arithmetic whose result depends on operand order", _src("int a = 7;", "int b = 2;", "int c = a - b;", "int d = a / b;", "print(c * 3 - d);")),
    Fixture("a14_divzero", "Divide by zero", "a fault the target must report with the same category as the IR", _src("int a = 5;", "int z = 0;", "print(a / z);")),
    Fixture("a14_compare", "Comparisons", "comparison lowering: each comparison produces 0 or 1", _src("int a = 3;", "int b = 5;", "print(a < b);", "print(a >= b);", "print(a == b);", "print(a != b);")),
    Fixture("a14_equal_compare", "Equal operands", "a strict comparison of equal values is false; a non-strict one is true", _src("int a = 4;", "int b = 4;", "print(a < b);", "print(a <= b);", "print(a > b);", "print(a >= b);")),
    Fixture("a14_bool", "Boolean values", "boolean lowering: && || ! on 0/1 values", _src("int a = 3;", "bool p = a > 1;", "bool q = a > 5;", "print(p && q);", "print(p || q);", "print(!q);")),
    Fixture("a14_two_paths", "Two paths", "a conditional with two arms and a join", _src("int n = 6;", "int r = 0;", "if (n > 4) {", "    r = 10;", "} else {", "    r = 20;", "}", "print(r);")),
    Fixture("a14_two_paths_low", "Two paths, other input", "the same shape with the other arm taken", _src("int n = 2;", "int r = 0;", "if (n > 4) {", "    r = 10;", "} else {", "    r = 20;", "}", "print(r);")),
    Fixture("a14_if_only", "One arm", "a conditional with only a then-arm", _src("int n = 1;", "int x = 5;", "if (n > 4) {", "    x = x + 1;", "}", "print(x);")),
    Fixture("a14_nested", "Nested decisions", "a decision inside a decision", _src("int n = 5;", "int x = 1;", "int y = 2;", "if (n > 2) {", "    if (n > 4) {", "        x = 3;", "    } else {", "        y = 4;", "    }", "}", "print(x + y);")),
    Fixture("a14_shadow", "Same name, two variables", "shadowing changes identity, not physics: two variables spelled alike need two locations", _src("int x = 5;", "{", "    int x = 9;", "    print(x);", "}", "print(x);")),
    Fixture("a14_shadow_calc", "Stored value", "a shadowing variable computed from the outer one", _src("int x = 5;", "int y = x + 1;", "{", "    int x = y * 2;", "    print(x - 1);", "}", "print(x + y);")),
    Fixture("a14_pressure5", "Five values at once", "five live values: more than three registers, fewer than six", _src("int a = 1;", "int b = 2;", "int c = 3;", "int d = 4;", "int e = 5;", "print(a + (b + (c + (d + e))));")),
    Fixture("a14_pressure7", "Seven values at once", "seven live values: one more than the six registers can hold", _src("int a = 1;", "int b = 2;", "int c = 3;", "int d = 4;", "int e = 5;", "int f = 6;", "int g = 7;", "print(a + (b + (c + (d + (e + (f + g))))));")),
    Fixture("a14_pressure8", "Eight values at once", "eight live values: two more than six registers", _src("int a = 1;", "int b = 2;", "int c = 3;", "int d = 4;", "int e = 5;", "int f = 6;", "int g = 7;", "int h = 8;", "print(a - (b - (c - (d - (e - (f - (g - h)))))));")),
    Fixture("a14_crowded", "A crowded block", "a deep right-nested expression whose operands are all live together", _src("int a = 9;", "int b = 8;", "int c = 7;", "int d = 6;", "int e = 5;", "int f = 4;", "int g = 3;", "int h = 2;", "print(a * (b + (c * (d + (e * (f + (g * h)))))));")),
    Fixture("a14_chain", "A long chain", "each value feeds the next: constants the optimizer can fold", _src("int a = 2;", "int b = a * 3;", "int c = b + a;", "int d = c - a;", "int e = d * 2;", "print(e);")),
    Fixture("a14_overwrite", "A value that changes", "one variable is written twice; a later read must see the LATER value", _src("int a = 2;", "int b = a * 3;", "a = b + 1;", "int c = a * 2;", "print(c);", "print(a);")),
    Fixture("a14_final", "The final build", "decisions, booleans and arithmetic in one program", _src("int i = 4;", "int s = 0;", "if (i > 3) {", "    s = i * 2 + 1;", "} else {", "    s = i - 1;", "}", "bool ok = s > 1 && i == 4;", "if (ok) {", "    print(s);", "} else {", "    print(0 - s);", "}", "print(s - i);")),
)
BY_ID = {f.pid: f for f in FIXTURES}
# Programs whose values the optimizer would fold away: the register-pressure fixtures are compiled from the UNOPTIMIZED IR so that all their operands are live together.
UNOPTIMIZED = ("a14_pressure5", "a14_pressure7", "a14_pressure8", "a14_crowded")


def optimize_for(pid: str) -> bool:
    return pid not in UNOPTIMIZED


def all_ids() -> tuple[str, ...]:
    return tuple(f.pid for f in FIXTURES)


@lru_cache(maxsize=None)
def program_of(pid: str) -> ExecutionProgram:
    if pid not in BY_ID:
        raise KeyError(f"unknown Arc 14 fixture {pid!r}; expected one of {all_ids()}")
    return PR.program_of(BY_ID[pid].source)


def source_of(pid: str) -> str:
    return BY_ID[pid].source
