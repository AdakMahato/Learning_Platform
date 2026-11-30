"""Arc 12 fixtures: the ForgeLang V1 programs the optimizer works on, plus a few source-less ForgeIR examples.

Every program is real ForgeLang V1 source lowered by Arc 9, bound by Arc 10 and executed by Arc 11 - the optimizer never sees a hand-drawn "program". The source-less IR examples are
deliberately written at the IR level (no source, so no declared symbol types): they show what the optimizer must NOT assume when it does not know a type.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc11_fixtures as F11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionProgram

NL = chr(10)
IR_NOTE = ("This example is written at the IR level. It demonstrates a property of ForgeIR optimization; it does not add syntax to ForgeLang V1. Because it has no source program, "
           "the optimizer is not told the type of any symbol.")


def _src(*lines: str) -> str:
    return NL.join(lines)


@dataclass(frozen=True)
class Program:
    program_id: str
    title: str
    source: str
    blurb: str = ""


_NEW = (
    Program("redundant_sum", "A sum known before the program runs", _src("int a = 2 + 3;", "print(a);"), "Correct, and it still adds 2 and 3 every time it runs."),
    Program("fold_chain", "Two operations on literals", _src("print(2 + 3 * 4);"), "Folding one operation can leave another foldable."),
    Program("fold_unsafe", "A literal expression that faults", _src("print(8 / (4 - 4));"), "Part of it can be folded; the division must keep its run-time fault."),
    Program("fold_mixed", "Arithmetic with variables and literals", _src("int a = 6;", "int b = 3;", "print(a * b - a / b);"), "The values travel through storage before they are used."),
    Program("prop_write", "A variable written twice", _src("int x = 1;", "x = 2;", "print(x);"), "Which write does the last read see?"),
    Program("prop_chain", "A value used several times", _src("int k = 4;", "print(k);", "print(k + 1);", "print(k * 2);"), "One constant, several reads."),
    Program("copy_join", "A copy made after a join", _src("int a = 5;", "if (a > 3) {", "    print(1);", "}", "int b = a;", "print(b);"), "After the join nothing is known about a, but b is a copy of it."),
    Program("copy_changed", "A copy whose original changes", _src("int a = 5;", "if (a > 3) {", "    print(1);", "}", "int b = a;", "a = 9;", "print(b);"), "The original changed after the copy was made."),
    Program("alg_join", "Identity operands after a join", _src("int n = 7;", "if (n > 3) {", "    print(n);", "}", "print(n + 0);", "print(n * 1);"), "n is an integer, but nothing says which."),
    Program("alg_mul", "Multiplying and dividing by one after a join", _src("int n = 6;", "if (n > 2) {", "    print(n);", "}", "print(1 * n);", "print(n / 1);"), "The one can be on either side of a product, only on the right of a quotient."),
    Program("alg_trap", "A value divided by itself", _src("int x = 4;", "if (x > 2) {", "    print(1);", "}", "print(x / x);"), "Is x / x always 1?"),
    Program("branch_const", "A branch with a known condition", _src("if (3 > 1) {", "    print(1);", "} else {", "    print(2);", "}", "print(9);"), "The condition is made of literals."),
    Program("branch_known", "A branch whose condition is a literal", _src("if (true) {", "    print(1);", "} else {", "    print(2);", "}", "print(9);"), "The condition is the literal true."),
    Program("unreach_region", "One decided branch and one open branch", _src("if (true) {", "    print(1);", "} else {", "    print(2);", "}", "int n = 8;", "if (n > 5) {", "    print(3);", "} else {", "    print(4);", "}", "print(n);"),
            "Only one of the two else-blocks can never run."),
    Program("zero_div", "A division by a variable that is zero", _src("int a = 8;", "int b = 0;", "print(a / b);"), "A valid program that faults when it runs."),
    Program("lit_sum", "A sum of two literals", _src("print(7 + 5);"), "Both operands are literals."),
    Program("fold_kinds", "Four different operations on literals", _src("print(3 < 5);", "print(true && false);", "print(!true);", "print(9 / 2);"), "Comparison, logic, negation and division of literals."),
    Program("lit_zero_div", "A literal division by zero", _src("print(8 / 0);"), "A valid program whose only operation faults."),
    Program("fold_mix", "Foldable operations around one that faults", _src("print(2 * 3);", "print(5 / 0);", "print(10 - 4);"), "Some operations can be folded; one must keep its fault."),
    Program("new_expr", "An unfamiliar arithmetic expression", _src("print(3 * 4 - 5);"), "Two operations on literals, one feeding the other."),
    Program("inc_update", "An account balance updated in place", _src("int total = 10;", "int fee = 2;", "total = total - fee;", "print(total);"), "total is written twice."),
    Program("pipe_demo", "A computed total decides a branch", _src("int base = 4;", "int rate = 3;", "int total = base * rate + 2 * 5;", "if (total > 20) {", "    print(1);", "} else {", "    print(2);", "}", "print(total);"),
            "Several values travel through storage; one comparison decides the branch."),
    Program("pipe_area", "A computed area decides a branch", _src("int w = 6;", "int h = 7;", "int area = w * h;", "if (area > 40) {", "    print(area);", "} else {", "    print(0);", "}"), "Fold, propagate, decide."),
    Program("pipe_identity", "Identity operands after a join", _src("int n = 5;", "print(n + 0);", "print(n * 1);", "if (n > 2) {", "    print(n / n);", "}", "print(n);"), "Identities, a division by itself and a branch."),
    Program("pipe_fault", "A program that faults after printing", _src("int a = 4;", "int b = 2;", "print(a + b);", "print(a / (b - 2));", "print(a);"), "The pipeline must keep the fault."),
    # the six capstone programs
    Program("cap_fold", "Review program: a division of literals", _src("print(17 / 5 - 1);"), "Integer division truncates."),
    Program("cap_prop", "Review program: stock updated in place", _src("int stock = 9;", "stock = stock - 4;", "print(stock);"), "The same variable is written twice."),
    Program("cap_alg", "Review program: load divided by itself", _src("int load = 6;", "if (load > 2) {", "    print(load);", "}", "print(load / load);"), "x / x again, in new clothes."),
    Program("cap_branch", "Review program: a computed constant condition", _src("int lim = 10;", "if (3 * 4 > 10) {", "    print(1);", "} else {", "    print(2);", "}", "print(lim);"), "The condition is made of literals."),
    Program("cap_region", "Review program: a decided branch and an open branch", _src("if (true) {", "    print(1);", "} else {", "    print(2);", "}", "int n = 8;", "if (n > 5) {", "    print(3);", "} else {", "    print(4);", "}", "print(n);"),
            "Two else-blocks; only one is statically unreachable."),
    Program("cap_polarity", "Review program: a literal comparison", _src("if (2 * 2 > 3) {", "    print(1);", "} else {", "    print(2);", "}"), "Which branch does the comparison select?"),
)
PROGRAMS: dict[str, Program] = {p.program_id: p for p in _NEW}
ALL_PROGRAMS = tuple(PROGRAMS.values())

# the Arc 11 programs that are also good optimizer material (their sources are Arc 11's)
BORROWED = ("first", "calc", "branch_then", "two_prints", "shadow", "ex_capstone", "ex_capstone_zero", "join_only", "flag_branch")
SHARED = {pid: Program(pid, F11.PROGRAMS[pid].title, F11.PROGRAMS[pid].source) for pid in BORROWED}
CATALOG: dict[str, Program] = {**PROGRAMS, **SHARED}


def source_of(pid: str) -> str:
    return CATALOG[pid].source


def program_of(pid: str) -> ExecutionProgram:
    return PR.program_of(source_of(pid))


# ------------------------------------------------------------------------------------------------ source-less ForgeIR examples
IR_EXAMPLES: dict[str, tuple[str, tuple[str, ...], str]] = {
    "ir_unknown_type": ("An identity operand on a value of unknown type", ("CONST t9, 4", "WRITE S_1, t9", "LABEL L_join", "READ t0, S_1", "CONST t1, 0", "BIN t2, t0, +, t1", "PRINT t2"),
                        "x + 0 is only x if x is an integer"),
    "ir_jump_over": ("Code the program jumps over", ("CONST t0, 1", "JUMP L_end", "PRINT t0", "LABEL L_end", "CONST t1, 9", "PRINT t1"), "present in the program, never executed, statically unreachable"),
    "ir_straight": ("Straight-line arithmetic", ("CONST t0, 4", "CONST t1, 5", "BIN t2, t0, +, t1", "PRINT t2"), "three instructions that compute one known value"),
    "ir_untaken": ("A reachable block this run does not take", ("CONST t9, 2", "WRITE S_1, t9", "LABEL L_join", "READ t0, S_1", "CONST t1, 5", "BIN t2, t0, >, t1", "CJUMP t2, L_then, L_else", "LABEL L_then", "CONST t3, 1",
                                                                  "PRINT t3", "JUMP L_end", "LABEL L_else", "CONST t4, 2", "PRINT t4", "LABEL L_end"), "one block does not run in this execution, yet it is reachable"),
}


# (label, ForgeIR lines, the rule asked about, the instruction index): the algebraic cases of Mission 12.4. Source-less on purpose: no symbol has a declared type.
ALG_CASES: tuple[tuple[str, tuple[str, ...], str, int], ...] = (
    ("x + 0 where x is the constant 4", ("CONST t0, 4", "CONST t1, 0", "BIN t2, t0, +, t1", "PRINT t2"), "ALG_ADD_ZERO", 2),
    ("0 - x where x is the constant 5", ("CONST t0, 5", "CONST t1, 0", "BIN t2, t1, -, t0", "PRINT t2"), "ALG_ADD_ZERO", 2),
    ("x * 1 where x was read from storage after a label", ("LABEL L", "READ t0, S_1", "CONST t1, 1", "BIN t2, t0, *, t1", "PRINT t2"), "ALG_MUL_ONE", 3),
    ("x / x where x is the constant 5", ("CONST t0, 5", "BIN t1, t0, /, t0", "PRINT t1"), "ALG_DIV_SELF", 1),
    ("x / x where x is the constant 0", ("CONST t0, 0", "BIN t1, t0, /, t0", "PRINT t1"), "ALG_DIV_SELF", 1),
    ("x + 0 whose result is used after a label", ("CONST t0, 5", "CONST t1, 0", "BIN t2, t0, +, t1", "LABEL L", "PRINT t2"), "ALG_ADD_ZERO", 2),
    ("x * 0 (zero is not the identity of a product)", ("CONST t0, 5", "CONST t1, 0", "BIN t2, t0, *, t1", "PRINT t2"), "ALG_MUL_ONE", 2),
)


def alg_case_program(k: int) -> ExecutionProgram:
    return PR.from_lines(list(ALG_CASES[k][1]), ALG_CASES[k][0])


def ir_example(name: str) -> ExecutionProgram:
    return PR.from_lines(IR_EXAMPLES[name][1], name)
