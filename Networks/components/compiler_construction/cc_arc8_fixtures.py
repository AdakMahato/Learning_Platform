"""Arc 8 fixture corpus: SOURCE TEXT (ForgeLang V1), toy schemas, and rule-set
mutations. Fixtures carry no semantic answers - every value any stage shows is
computed by the Arc 8 engine (and independently re-derived by the oracle tests).

ForgeLang V1 is Arc 7's; nothing here defines a language.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction.cc_arc8_attribute_model import (
    AttributeDef, Catalog, FlowNode, FlowTree, Schema, INHERITED, SYNTHESIZED, INTRINSIC, D_TYPE, D_NODE_ID,
)

CAPSTONE = """int total = 10;

{
    int bonus = 2;
    bool ready = true;

    if (ready && bonus < total) {
        print(total + bonus);
    }
}

print(total);"""


@dataclass(frozen=True)
class Program:
    program_id: str
    title: str
    source: str


_PROGRAMS = (
    Program("capstone", "The running example", CAPSTONE),
    Program("source_order", "Use before declaration", "print(x);\nint x = 3;"),
    Program("left_sibling", "Left-sibling flow", "int x = 3;\nx = 4;"),
    Program("shadowing", "Shadowing", "int x = 1;\n\n{\n    int x = 2;\n    print(x);\n}\n\nprint(x);"),
    Program("transfer_scope", "Transfer: nested scopes and source order", "print(total);\n\n{\n    int total = 4;\n    print(total);\n}\n\nint total = 9;"),
    Program("assign_ok", "A valid assignment", "int x = 4;\nx = 2 + 3;"),
    Program("assign_bad", "An invalid assignment", "bool ready = true;\nready = 2 + 3;"),
    Program("plus", "Case A: 3 + 4", "print(3 + 4);"),
    Program("decl_print", "Case B: declare then print", "int x = 3;\nprint(x);"),
    Program("bad_condition", "Case G: an integer condition", "if (3) {\n    print(1);\n}"),
    Program("unary", "Unary not", "print(!true);"),
    Program("expr_small", "A small expression tree", "print((1 + 2) * 3);"),
    Program("expr_bool", "A Boolean expression tree", "print(1 < 2 && !false);"),
    Program("duplicate", "Duplicate declaration", "int x = 1;\nint x = 2;\nprint(x);"),
    Program("unknown_id", "An unknown identifier", "print(missing + 1);"),
    Program("empty", "Empty program", ""),
    Program("nested_empty", "Nested empty blocks", "{\n    {\n    }\n}"),
    Program("if_else", "if / else scopes", "int n = 5;\nif (n > 2) {\n    int label = 1;\n    print(label);\n} else {\n    int label = 2;\n    print(label + n);\n}"),
    Program("transfer_nested", "Transfer: a small nested program", "int a = 1;\n{\n    bool flag = a > 0;\n    print(flag);\n}"),
    Program("deep", "Deeply nested (bounded)", "int d = 1;\n{\n    int d = 2;\n    {\n        int d = 3;\n        {\n            print(d);\n        }\n    }\n}"),
    Program("expr_transfer", "Transfer: an unfamiliar expression", "print(2 * 3 + 4 > 9 || !false);"),
    Program("dep_small", "A small program for a full dependency graph", "int x = 3;\nprint(x + 1);"),
    Program("probe_ops", "Operand-type probes", "print(1 + true);"+chr(10)+"print(true + 1);"+chr(10)+"print(true && 1);"+chr(10)+"print(1 && true);"+chr(10)+"print(1 == true);"+chr(10)+"print(!1);"),
    Program("mixed", "Mixed valid and invalid", "int a = 1;\nbool b = a;\nprint(a + true);"),
)
PROGRAMS: dict[str, Program] = {p.program_id: p for p in _PROGRAMS}
ALL_PROGRAMS = _PROGRAMS


def source_of(pid: str) -> str:
    return PROGRAMS[pid].source


# ---------------------------------------------------------------------------
# toy schema for the S/L-attribution exercises and the acyclicity-vs-class contrast
# (kinds P -> x1 x2 x3 ; X leaf). Same engine, different DATA.
# ---------------------------------------------------------------------------

TOY_CATALOG = Catalog((
    AttributeDef("h", INHERITED, D_TYPE, frozenset({"P", "X"}), "toy inherited attribute"),
    AttributeDef("s", SYNTHESIZED, D_TYPE, frozenset({"P", "X"}), "toy synthesized attribute"),
    AttributeDef("t", SYNTHESIZED, D_TYPE, frozenset({"P", "X"}), "second toy synthesized attribute"),
    AttributeDef("node_id", INTRINSIC, D_NODE_ID, frozenset({"P", "X"}), "node id"),
), "toy-1")

_X = frozenset({"X"})
TOY_SCHEMA = Schema({"P": ("x1", "x2", "x3"), "X": ()}, expr_kinds=frozenset({"X"}), root_kinds=frozenset({"P"}), list_kinds=frozenset(),
                    role_kinds={("P", "x1"): _X, ("P", "x2"): _X, ("P", "x3"): _X})


def toy_tree() -> FlowTree:
    root = FlowNode("T0", "P", intrinsics={"node_id": "T0"})
    for i, role in enumerate(("x1", "x2", "x3"), 1):
        c = FlowNode(f"T{i}", "X", intrinsics={"node_id": f"T{i}"}, parent_id="T0")
        root.children.append((role, c))
    nodes = {"T0": root}
    for _, c in root.children:
        nodes[c.node_id] = c
    return FlowTree(root, "", nodes)


def _T(rid, kind, trole, tattr, op, *args, root=False):
    return rm.RuleDefinition(rid, kind, rm.Ref(trole, tattr), rm.Expr(op, tuple(args)), "", "", root)


def _ref(role, attr):
    return rm.Ref(role, attr)


_LEAVES = (
    _T("X_S", "X", "self", "s", "CONST", rm.Const("int")),
    _T("X_T", "X", "self", "t", "CONST", rm.Const("bool")),
)

TOY_RULESETS: dict[str, rm.RuleSet] = {
    # only synthesized attributes are defined -> S-attributed (and L-attributed)
    "s_attributed": rm.RuleSet(_LEAVES + (
        _T("P_S", "P", "self", "s", "COPY", _ref("x1", "s")),
        _T("P_T", "P", "self", "t", "COPY", _ref("x3", "t")),
    )),
    # inherited info from the parent and from a LEFT sibling -> L-attributed, not S-attributed
    "l_attributed": rm.RuleSet(_LEAVES + (
        _T("P_H", "P", "self", "h", "CONST", rm.Const("int"), root=True),
        _T("P_X1_H", "P", "x1", "h", "COPY", _ref("self", "h")),
        _T("P_X2_H", "P", "x2", "h", "COPY", _ref("x1", "s")),
        _T("P_X3_H", "P", "x3", "h", "COPY", _ref("x2", "s")),
        _T("P_S", "P", "self", "s", "COPY", _ref("x3", "s")),
    )),
    # x1's inherited attribute reads x3 (a RIGHT sibling): not L-attributed, yet the instance graph is ACYCLIC
    "acyclic_not_l": rm.RuleSet(_LEAVES + (
        _T("P_H", "P", "self", "h", "CONST", rm.Const("int"), root=True),
        _T("P_X1_H", "P", "x1", "h", "COPY", _ref("x3", "s")),
        _T("P_X2_H", "P", "x2", "h", "COPY", _ref("self", "h")),
        _T("P_X3_H", "P", "x3", "h", "COPY", _ref("self", "h")),
        _T("P_S", "P", "self", "s", "COPY", _ref("x1", "s")),
    )),
    # x1's inherited attribute reads the PARENT'S synthesized attribute: not L-attributed
    "not_l_parent_synth": rm.RuleSet(_LEAVES + (
        _T("P_H", "P", "self", "h", "CONST", rm.Const("int"), root=True),
        _T("P_X1_H", "P", "x1", "h", "COPY", _ref("self", "s")),
        _T("P_S", "P", "self", "s", "COPY", _ref("x2", "s")),
    )),
    # legal L-attributed definition whose ROOT ties its inherited attribute to its own synthesized one -> CYCLIC instance graph
    "l_but_cyclic": rm.RuleSet((
        _T("X_S", "X", "self", "s", "COPY", _ref("self", "h")),
        _T("P_H", "P", "self", "h", "COPY", _ref("self", "s"), root=True),
        _T("P_X1_H", "P", "x1", "h", "COPY", _ref("self", "h")),
        _T("P_X2_H", "P", "x2", "h", "COPY", _ref("self", "h")),
        _T("P_X3_H", "P", "x3", "h", "COPY", _ref("self", "h")),
        _T("P_S", "P", "self", "s", "COPY", _ref("x1", "s")),
    )),
    # S-attributed (no inherited attribute at all) yet the instance graph is CYCLIC: s <-> t on the same node
    "s_but_cyclic": rm.RuleSet((
        _T("X_S", "X", "self", "s", "COPY", _ref("self", "t")),
        _T("X_T", "X", "self", "t", "COPY", _ref("self", "s")),
        _T("P_S", "P", "self", "s", "COPY", _ref("x1", "s")),
    )),
}


# ---------------------------------------------------------------------------
# rule-set mutations (BROKEN attributions for the break/repair stages)
# ---------------------------------------------------------------------------


def _replace_arg(rule: rm.RuleDefinition, index: int, new_ref: rm.Ref) -> rm.RuleDefinition:
    args = list(rule.expr.args)
    args[index] = new_ref
    return rm.RuleDefinition(rule.rule_id, rule.kind, rule.target, rm.Expr(rule.expr.op, tuple(args)), rule.note, rule.guard, rule.root_only)


def broken_env_skips_left(base: rm.RuleSet = rm.FORGELANG_RULES) -> rm.RuleSet:
    """Environment propagation bug: each statement receives its LEFT sibling's INPUT environment,
    so declarations never reach later statements."""
    return base.replace(_replace_arg(base.by_id("R_LIST_NEXT_ENV"), 0, rm.Ref("prev", "env_in")))


def broken_assign_check(base: rm.RuleSet = rm.FORGELANG_RULES) -> rm.RuleSet:
    """Wrong dependency: the assignment compares the right-hand side's type with ITSELF."""
    return base.replace(_replace_arg(base.by_id("R_ASSIGN_CHECK"), 0, rm.Ref("rhs", "type")))


def broken_binary_right(base: rm.RuleSet = rm.FORGELANG_RULES) -> rm.RuleSet:
    """Wrong source: a binary expression's type uses its LEFT operand twice."""
    return base.replace(_replace_arg(base.by_id("R_BIN_TYPE"), 2, rm.Ref("left", "type")))


def broken_block_leak(base: rm.RuleSet = rm.FORGELANG_RULES) -> rm.RuleSet:
    """Scope bug: a block hands out the environment its BODY produced, so block-local declarations leak."""
    r = base.by_id("R_BLOCK_ENV_OUT")
    return base.replace(rm.RuleDefinition(r.rule_id, r.kind, r.target, rm.Expr("COPY", (rm.Ref("body", "env_out"),)), r.note, r.guard, r.root_only))


def broken_cycle(base: rm.RuleSet = rm.FORGELANG_RULES) -> rm.RuleSet:
    """A literal takes its type from the surrounding context, and the context is taken from the
    literal's own type: `initializer.expected_type <- initializer.type <- expected_type` - a cycle."""
    lit = rm.RuleDefinition("R_INT_TYPE", "IntegerLiteral", rm.Ref("self", "type"), rm.Expr("COPY", (rm.Ref("self", "expected_type"),)), "broken: literal type from context")
    exp = rm.RuleDefinition("R_DECL_INIT_EXPECTED", "Declaration", rm.Ref("initializer", "expected_type"), rm.Expr("COPY", (rm.Ref("initializer", "type"),)), "broken: context from the initializer's type")
    return base.replace(lit).replace(exp)


def broken_future_sibling(base: rm.RuleSet = rm.FORGELANG_RULES) -> rm.RuleSet:
    """`left.expected_type` reads the RIGHT sibling's type: legal-looking, acyclic, but not L-attributed."""
    extra = rm.RuleDefinition("R_BIN_LEFT_EXPECTED", "Binary", rm.Ref("left", "expected_type"), rm.Expr("COPY", (rm.Ref("right", "type"),)), "left context taken from the right operand")
    return base.with_rule(extra)


BROKEN_RULESETS = {
    "env_skips_left": broken_env_skips_left,
    "assign_check": broken_assign_check,
    "binary_right": broken_binary_right,
    "block_leak": broken_block_leak,
    "cycle": broken_cycle,
    "future_sibling": broken_future_sibling,
}


# ---------------------------------------------------------------------------
# DECOY rules: plausible-but-wrong ALTERNATIVE definitions offered beside the right ones in the rule-selection
# stages. Each has a neutral id (`_ALT`), defines the SAME target as a canonical rule (selecting both is a
# duplicate definition) or breaks a property (wrong values, an L-attribution violation). "Select everything"
# therefore cannot pass: the learner has to read the equations and choose.
# ---------------------------------------------------------------------------


def _D(rid, kind, trole, tattr, op, *args, guard=""):
    return rm.RuleDefinition(rid, kind, rm.Ref(trole, tattr), rm.Expr(op, tuple(args)), "alternative definition", guard)


DECOY_RULES: dict[str, rm.RuleDefinition] = {r.rule_id: r for r in (
    _D("R_LIST_NEXT_ENV_ALT", "StmtList", "cur", "env_in", "COPY", rm.Ref("prev", "env_in"), guard="next"),
    _D("R_BIN_TYPE_ALT", "Binary", "self", "type", "TYPE_RULE", rm.Ref("self", "operator"), rm.Ref("left", "type"), rm.Ref("left", "type")),
    _D("R_ASSIGN_CHECK_ALT", "Assignment", "self", "check", "COMPATIBLE", rm.Ref("rhs", "type"), rm.Ref("rhs", "type")),
    _D("R_BLOCK_ENV_OUT_ALT", "Block", "self", "env_out", "COPY", rm.Ref("body", "env_out")),
    _D("R_DECL_INIT_EXPECTED_ALT", "Declaration", "initializer", "expected_type", "COPY", rm.Ref("initializer", "type")),
    _D("R_DECL_ENV_OUT_ALT", "Declaration", "self", "env_out", "KEEP_ENV", rm.Ref("self", "env_in")),
    _D("R_ID_TYPE_ALT", "Identifier", "self", "type", "CONST", rm.Const("int")),
    _D("R_BIN_LEFT_EXPECTED_ALT", "Binary", "left", "expected_type", "COPY", rm.Ref("right", "type")),
)}


def all_rules_by_id() -> dict[str, rm.RuleDefinition]:
    return {**{r.rule_id: r for r in rm.FORGELANG_RULES.rules}, **DECOY_RULES}
