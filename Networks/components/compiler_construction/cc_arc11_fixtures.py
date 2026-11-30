"""Arc 11 fixtures: the ForgeLang V1 programs the machine executes (Arc 10's set plus a few chosen for execution), the capstone, and the IR-level examples.

The IR-level examples (`IR_PROGRAMS`) are deliberately written at the IR level. They show that an execution engine can revisit an instruction; they do NOT add loop
syntax to ForgeLang V1. Each carries its own symbol cells so the machine can run it without a source program.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc10_fixtures as F10
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionProgram

NL = chr(10)
LOOP_NOTE = ("This example is deliberately written at the IR level. It demonstrates that an execution engine can revisit an instruction; "
             "it does not add loop syntax to ForgeLang V1.")


def _src(*lines: str) -> str:
    return NL.join(lines)


Program = F10.Program

_NEW = (
    Program("first", "The first step", _src("int x = 2;", "print(x + 1);")),
    Program("calc", "Arithmetic with temporaries", _src("int a = 6;", "int b = 3;", "print(a * b - a / b);")),
    Program("branch_then", "A branch whose condition is true", _src("int n = 7;", "if (n > 5) {", "    print(1);", "} else {", "    print(2);", "}", "print(n);")),
    Program("branch_else", "The same branch with a false condition", _src("int n = 3;", "if (n > 5) {", "    print(1);", "} else {", "    print(2);", "}", "print(n);")),
    Program("join_only", "A branch with no else (one join)", _src("int n = 4;", "if (n > 9) {", "    print(100);", "}", "print(n);")),
    Program("flag_branch", "A boolean variable decides", _src("bool flag = 3 > 1;", "int k = 0;", "if (flag) {", "    k = 4;", "}", "print(k);")),
    Program("two_prints", "Two outputs in order", _src("int a = 5;", "print(a);", "a = a + 1;", "print(a);")),
    Program("ex_capstone", "The Execution Review program", _src("int stock = 7;", "int need = 4;", "{", "    int spare = stock - need;", "    if (spare > 2) {", "        print(spare);", "    } else {", "        print(0);", "    }", "}",
                                                                 "print(stock);")),
    Program("ex_capstone_else", "The Execution Review program, other branch", _src("int stock = 5;", "int need = 4;", "{", "    int spare = stock - need;", "    if (spare > 2) {", "        print(spare);", "    } else {", "        print(0);", "    }", "}",
                                                                                   "print(stock);")),
    Program("ex_capstone_zero", "The Execution Review program with a zero divisor", _src("int stock = 8;", "int need = 4;", "int share = stock / (stock - need * 2);", "print(share);")),
)
PROGRAMS: dict[str, Program] = {**F10.PROGRAMS, **{p.program_id: p for p in _NEW}}
ALL_PROGRAMS = tuple(PROGRAMS.values())
CAPSTONE = "ex_capstone"


def source_of(pid: str) -> str:
    return PROGRAMS[pid].source


def program_of(pid: str) -> ExecutionProgram:
    return PR.program_of(source_of(pid))


# ------------------------------------------------------------------------------------------------ IR-level examples
IR_PROGRAMS: dict[str, tuple[str, tuple[str, ...], tuple[tuple[str, str], ...], str]] = {
    "countdown": ("A counting cycle that EXITS (IR level)", (
        "CONST t0, 0", "WRITE S_1, t0", "LABEL L_top", "READ t1, S_1", "CONST t2, 3", "BIN t3, t1, <, t2", "CJUMP t3, L_body, L_out", "LABEL L_body", "READ t4, S_1", "CONST t5, 1",
        "BIN t6, t4, +, t5", "WRITE S_1, t6", "PRINT t6", "JUMP L_top", "LABEL L_out"), (("S_1", "F0.slot0"),), "a back edge, repeated pcs, then a normal halt"),
    "spin": ("A cycle that never exits within any budget (IR level)", (
        "CONST t0, true", "LABEL L_top", "CJUMP t0, L_body, L_out", "LABEL L_body", "JUMP L_top", "LABEL L_out"), (), "STEP_LIMIT_REACHED is not termination"),
    "diamond": ("A conditional diamond (IR level)", (
        "CONST t0, true", "CJUMP t0, L_a, L_b", "LABEL L_a", "CONST t1, 1", "PRINT t1", "JUMP L_end", "LABEL L_b", "CONST t2, 2", "PRINT t2", "LABEL L_end"), (), "one branch executes, one join"),
    "jump_over": ("A jump over code (IR level)", (
        "CONST t0, 1", "JUMP L_end", "PRINT t0", "LABEL L_end", "CONST t1, 9", "PRINT t1"), (), "present in the program, never executed"),
    "straight": ("Straight-line IR", ("CONST t0, 4", "CONST t1, 5", "BIN t2, t0, +, t1", "PRINT t2"), (), "one instruction per step"),
}


def ir_program(name: str) -> ExecutionProgram:
    return PR.from_lines(IR_PROGRAMS[name][1], name)


def ir_program_with_cells(name: str) -> ExecutionProgram:
    import dataclasses
    p = PR.from_lines(IR_PROGRAMS[name][1], name)
    cells = IR_PROGRAMS[name][2]
    return dataclasses.replace(p, symbol_cells=tuple(cells)) if cells else p
