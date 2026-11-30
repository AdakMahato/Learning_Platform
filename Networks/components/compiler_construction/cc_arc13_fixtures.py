"""Arc 13 fixtures: the ForgeLang V1 programs the analyses run on, plus a few IR-level cyclic and unreachable examples.

Every program is real ForgeLang V1 source lowered by Arc 9, bound by Arc 10 and (when a stage needs a run) executed by Arc 11; every fact a mission asks about is computed by the real analysis over it. The IR-level
examples are deliberately written at the IR level: they show an analysis property of cyclic control flow and do NOT add loop syntax to ForgeLang V1.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionProgram

NL = chr(10)
IR_NOTE = ("This example operates at the IR level. It demonstrates an analysis property of cyclic control flow and does not add loop syntax to ForgeLang V1.")


def _src(*lines: str) -> str:
    return NL.join(lines)


@dataclass(frozen=True)
class Program:
    program_id: str
    title: str
    source: str
    blurb: str = ""


_P = (
    Program("a13_first", "Two values added", _src("int x = 1;", "int y = 2;", "print(x + y);"), "Every value comes from exactly one place."),
    Program("a13_redefine", "A variable written twice", _src("int x = 1;", "x = 2;", "print(x);"), "The second write replaces the first."),
    Program("a13_chain", "A chain of computations", _src("int a = 1;", "int b = a + 1;", "int c = b * 2;", "print(c);"), "Each value is needed only until the next one is computed."),
    Program("a13_branch", "A write on one path only", _src("int n = 4;", "int x = 1;", "if (n > 2) {", "    x = 2;", "}", "print(x);"), "Two different writes of x may reach the print."),
    Program("a13_branch_skipped", "The same shape, the other run", _src("int n = 1;", "int x = 1;", "if (n > 2) {", "    x = 2;", "}", "print(x);"), "Same control-flow graph, a different path at run time."),
    Program("a13_arms", "Both paths write", _src("int n = 1;", "int x = 0;", "if (n > 3) {", "    x = 5;", "} else {", "    x = 7;", "}", "print(x);"), "Both arms overwrite x, so the first write never reaches the print."),
    Program("a13_use_arms", "A different variable used in each arm", _src("int n = 3;", "int a = 5;", "int b = 6;", "if (n > 1) {", "    print(a);", "} else {", "    print(b);", "}"), "What is needed later depends on the path."),
    Program("a13_else_use", "A use on one path only", _src("int n = 4;", "int x = 1;", "if (n > 2) {", "    x = 2;", "} else {", "    print(x);", "}"), "The first write of x may still be needed."),
    Program("a13_else_use_taken", "A use on one path only, other run", _src("int n = 1;", "int x = 1;", "if (n > 2) {", "    x = 2;", "} else {", "    print(x);", "}"), "This run takes the path that needs x."),
    Program("a13_shadow", "A shadowed name", _src("int x = 1;", "{", "    int x = 2;", "    print(x);", "}", "print(x);"), "Two variables, one spelling."),
    Program("a13_merge_const", "A constant known across a join", _src("int x = 5;", "int n = 3;", "if (n > 1) {", "    print(n);", "}", "print(x + 1);"), "Nothing on either path changes x."),
    Program("a13_kill_const", "Both arms store the same constant", _src("int n = 3;", "int x = 0;", "if (n > 1) {", "    x = 7;", "} else {", "    x = 7;", "}", "print(x + 1);"), "Every definition that can reach the use stores 7."),
    Program("a13_two_consts", "Both arms store different constants", _src("int n = 3;", "int x = 0;", "if (n > 1) {", "    x = 7;", "} else {", "    x = 8;", "}", "print(x + 1);"), "Different constants can reach the use."),
    Program("a13_dead_store", "A store overwritten on every path", _src("int x = 1;", "int n = 4;", "if (n > 2) {", "    x = 2;", "} else {", "    x = 3;", "}", "print(x);"), "The first write of x is overwritten before any read."),
    Program("a13_live_store", "A store that may still be needed", _src("int x = 1;", "int n = 4;", "if (n > 2) {", "    x = 2;", "}", "print(x);"), "On one path the first write is read."),
    Program("a13_final_value", "A value nothing reads", _src("int y = 5;", "int z = 1;", "print(z);"), "y is written and never read - but is its final value observable?"),
    Program("a13_nested", "Nested branches", _src("int n = 5;", "int x = 1;", "int y = 2;", "if (n > 2) {", "    if (n > 4) {", "        x = 3;", "    } else {", "        y = 4;", "    }", "}", "print(x + y);"), "Definitions merge twice."),
    Program("a13_unreach", "A branch whose condition is false", _src("int x = 1;", "if (false) {", "    x = 9;", "}", "print(x);"), "The analysis follows the graph's edges; it does not evaluate the condition."),
)
PROGRAMS: dict[str, Program] = {p.program_id: p for p in _P}

# IR-level examples (symbols are bound S_k -> a location; no source, so no declared types)
IR_EXAMPLES: dict[str, tuple[str, tuple[str, ...], str]] = {
    "ir_loop": ("A counting loop that sums (IR level)", (
        "CONST t0, 0", "WRITE S_1, t0", "CONST t1, 0", "WRITE S_2, t1", "LABEL L_top", "READ t2, S_1", "CONST t3, 3", "BIN t4, t2, <, t3", "CJUMP t4, L_body, L_out", "LABEL L_body", "READ t5, S_2", "READ t6, S_1",
        "BIN t7, t5, +, t6", "WRITE S_2, t7", "READ t8, S_1", "CONST t9, 1", "BIN t10, t8, +, t9", "WRITE S_1, t10", "JUMP L_top", "LABEL L_out", "READ t11, S_2", "PRINT t11"),
                 "a back edge: facts travel around the cycle until they stop changing"),
    "ir_countdown": ("A counting cycle (IR level)", (
        "CONST t0, 0", "WRITE S_1, t0", "LABEL L_top", "READ t1, S_1", "CONST t2, 3", "BIN t3, t1, <, t2", "CJUMP t3, L_body, L_out", "LABEL L_body", "READ t4, S_1", "CONST t5, 1", "BIN t6, t4, +, t5", "WRITE S_1, t6",
        "PRINT t6", "JUMP L_top", "LABEL L_out"), "the smallest cycle"),
    "ir_const_in_loop": ("A constant used inside a loop (IR level)", (
        "CONST t0, 5", "WRITE S_1, t0", "CONST t1, 0", "WRITE S_2, t1", "LABEL L_top", "READ t2, S_2", "CONST t3, 3", "BIN t4, t2, <, t3", "CJUMP t4, L_body, L_out", "LABEL L_body", "READ t5, S_1", "CONST t6, 1",
        "BIN t7, t5, +, t6", "PRINT t7", "READ t8, S_2", "CONST t9, 1", "BIN t10, t8, +, t9", "WRITE S_2, t10", "JUMP L_top", "LABEL L_out"), "x is written once before the loop and never inside it"),
    "ir_unreach": ("A definition inside code that cannot run (IR level)", ("CONST t9, 0", "WRITE S_1, t9", "JUMP L", "CONST t0, 1", "WRITE S_1, t0", "LABEL L", "READ t1, S_1", "PRINT t1"),
                   "B1 has no path from the entry: statically unreachable, yet the graph still has an edge out of it"),
    "ir_two_loops": ("Two nested back edges (IR level)", (
        "CONST t0, 0", "WRITE S_1, t0", "LABEL L1", "CONST t1, 1", "WRITE S_2, t1", "LABEL L2", "READ t2, S_2", "CONST t3, 2", "BIN t4, t2, +, t3", "WRITE S_2, t4", "READ t5, S_1", "CONST t6, true", "CJUMP t6, L2, L3",
        "LABEL L3", "CONST t7, true", "CJUMP t7, L1, L4", "LABEL L4", "READ t8, S_2", "PRINT t8"), "an inner and an outer cycle"),
}
CATALOG = {**PROGRAMS}


def source_of(pid: str) -> str:
    return PROGRAMS[pid].source


def program_of(pid: str) -> ExecutionProgram:
    if pid in IR_EXAMPLES:
        return ir_program(pid)
    return PR.program_of(source_of(pid))


def ir_program(name: str) -> ExecutionProgram:
    return PR.from_lines(list(IR_EXAMPLES[name][1]), name)


def all_ids() -> tuple[str, ...]:
    return tuple(PROGRAMS) + tuple(IR_EXAMPLES)
