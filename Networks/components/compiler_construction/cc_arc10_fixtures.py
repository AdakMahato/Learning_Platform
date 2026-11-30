"""Arc 10 fixtures: ForgeLang V1 programs (all valid, all inside the frozen V1) and the small, clearly-labelled GENERAL RUNTIME TRANSFER data
(regions, activation records). Transfer data is NOT a ForgeLang V1 feature: ForgeLang V1 has no functions, no calls, no heap allocation syntax.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_fixtures as F9
from components.compiler_construction.cc_arc9_fixtures import INVALID_SOURCES, Program


def _src(*lines: str) -> str:
    return "\n".join(lines)


EXTRA = (
    Program("basic", "Two variables and a sum", _src("int total = 10;", "int bonus = 2;", "print(total + bonus);")),
    Program("alloc", "Three variables", _src("int total = 10;", "int bonus = 2;", "bool ready = total > bonus;", "print(total + bonus);")),
    Program("nested_scope", "A block with its own variable", _src("int a = 1;", "{", "    int b = 2;", "    print(a + b);", "}", "print(a);")),
    Program("tiny", "One variable", _src("int a = 2;", "print(a);")),
    Program("temps3", "Several temporaries", _src("int a = 2;", "int b = 3;", "print(a * b + a);")),
    Program("shadow_write", "An inner write to a shadowing variable", _src("int x = 10;", "{", "    int x = 20;", "    x = x + 1;", "    print(x);", "}", "print(x);")),
    Program("outer_write", "An inner block writes the outer variable", _src("int n = 1;", "{", "    n = n + 5;", "}", "print(n);")),
    Program("sibling_blocks", "Two sibling blocks", _src("int a = 1;", "{", "    int b = 2;", "    print(b);", "}", "{", "    int c = 3;", "    print(c);", "}", "print(a);")),
    Program("rt_capstone", "The Runtime Memory Review program", _src(
        "int limit = 12;", "", "{", "    int value = 5;", "", "    {", "        int limit = 4;", "        bool ready = value < limit;", "", "        if (ready) {",
        "            print(value + limit);", "        }", "    }", "}", "", "print(limit);")),
)
ALL_PROGRAMS: tuple[Program, ...] = tuple({p.program_id: p for p in (*F9.ALL_PROGRAMS, *EXTRA)}.values())
PROGRAMS: dict[str, Program] = {p.program_id: p for p in ALL_PROGRAMS}
SHADOW = "shadow"
CAPSTONE = "rt_capstone"


def source_of(pid: str) -> str:
    return PROGRAMS[pid].source


# ---------------------------------------------------------------------------------------------------- general runtime transfer data (NOT ForgeLang V1)
TRANSFER_NOTE = "GENERAL RUNTIME CONCEPT - NOT A FORGELANG V1 FEATURE. ForgeLang V1 has no functions, no calls, no heap allocation and no static data."


@dataclass(frozen=True)
class Scenario:
    sid: str
    text: str
    region: str          # STACK | HEAP | STATIC
    discipline: str      # the lifetime discipline that explains the region
    v1: bool             # True: part of ForgeLang V1's runtime model; False: transfer example only


SCENARIOS: tuple[Scenario, ...] = (
    Scenario("block_local", "an `int` declared inside a ForgeLang block", "STACK", "tied to entering and leaving a nested scope", True),
    Scenario("temp_value", "the Arc 9 temporary `t5` holding one intermediate value", "STACK", "tied to the program frame's execution", True),
    Scenario("call_local", "a local variable of a function that another function called", "STACK", "tied to one call: created at the call, gone at the return", False),
    Scenario("return_info", "the place a call must return to", "STACK", "tied to one call: part of its activation record", False),
    Scenario("grown_list", "a list whose size is only known while running and which must outlive the function that built it", "HEAP", "not tied to nested call or block structure", False),
    Scenario("handed_buffer", "a buffer created by one part of a program and released later by another", "HEAP", "not tied to nested call or block structure", False),
    Scenario("program_counter_total", "a counter that must keep its value from program start to program end", "STATIC", "lasts as long as the whole program", False),
    Scenario("fixed_table", "a read-only table of constants used by the whole program", "STATIC", "lasts as long as the whole program", False),
)
REGION_FACTS = {
    "STACK": {"purpose": "storage for structured execution contexts: frames, scopes, locals, temporaries", "lifetime": "created and released in nested (last-in, first-out) order with the context that owns it",
              "example": "ForgeLang V1: the program frame F0 with its source slots and temporary cells", "v1": "CURRENT FORGELANG V1 MODEL"},
    "HEAP": {"purpose": "dynamic storage whose lifetime is not tied to nested call or block structure", "lifetime": "created and released at times the program chooses (or a runtime decides)",
             "example": "a list grown while the program runs", "v1": "TRANSFER EXAMPLE ONLY - ForgeLang V1 has no heap allocation"},
    "STATIC": {"purpose": "storage that lasts for the whole run of the program", "lifetime": "from program start to program end",
               "example": "a table of constants", "v1": "TRANSFER EXAMPLE ONLY - ForgeLang V1 has no static data"},
}
ACTIVATION_PARTS = (
    ("parameters", "the values the caller handed to this call"),
    ("locals", "the variables declared inside the called routine"),
    ("temporaries", "intermediate values while the routine runs"),
    ("return information", "where execution continues when the call finishes"),
    ("caller relationship", "which frame made this call"),
)
CALL_SEQUENCE = ("call f: push frame F1", "inside f, call g: push frame F2", "g returns: pop frame F2", "f returns: pop frame F1")
