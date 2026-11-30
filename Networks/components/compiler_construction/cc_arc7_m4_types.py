"""Mission 7.4 "Types Draw the Rules": concrete, computational type checking.
Stage modes:

    same_shape 7.4.1          meet_int 7.4.2            meet_bool 7.4.3
    type_the_literals 7.4.4   build_rule_matrix 7.4.5   arithmetic_test 7.4.6
    relational_test 7.4.7     equality_test 7.4.8       boolean_test 7.4.9
    condition_test 7.4.10     mixed_type_challenge 7.4.11
    complete_derivation 7.4.12

Every verdict comes from analyzing a real `print(...)` program through the
V1 pipeline - the rule table is `cc_arc7_semantic_rules`, never re-coded here.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_language_v1 as lang
from components.compiler_construction import cc_arc7_mission_kit as mk
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

NAMESPACE = "cc_arc7_m4"

_LIT = {"int": "3", "bool": "true"}


def _skeleton(node) -> tuple:
    """AST shape with literal KINDS erased - two expressions have the same
    SYNTAX shape iff their skeletons match."""
    lit = ("IntegerLiteral", "BooleanLiteral")
    if node.kind in lit:
        return ("Literal",)
    return (node.kind, getattr(node, "operator", None), tuple(_skeleton(c) for c in ast1.children_of(node)))


def same_shape(ctx: mk.Ctx) -> None:
    ctx.header("👯", "Two Expressions, Same Shape", "`3 + 4` and `true + 4` have the same syntax. Do they have the same meaning? Predict both the parser's and the analyzer's verdicts.")
    a, b = mk.expr_result("3 + 4")[0], mk.expr_result("true + 4")[0]
    st.code("print(3 + 4);\nprint(true + 4);", language=None)
    ok = lambda sp: "accepted" if sp.parser_status == "ACCEPTED" else "rejected"  # noqa: E731
    sem = lambda sp: "valid" if sp.semantic_status == sm.SEMANTIC_STATUS_CLEAN else "invalid"  # noqa: E731
    items = [
        ui.PItem("Does the PARSER accept `3 + 4`?", ("accepted", "rejected"), ok(a)),
        ui.PItem("Does the PARSER accept `true + 4`?", ("accepted", "rejected"), ok(b)),
        ui.PItem("Is `3 + 4` semantically valid?", ("valid", "invalid"), sem(a)),
        ui.PItem("Is `true + 4` semantically valid?", ("valid", "invalid"), sem(b)),
        ui.PItem("Do the two expressions have the same syntax-tree SHAPE (ignoring which literal appears)?", ("same shape", "different shape"),
                 "same shape" if _skeleton(Q.expression_roots(a)[0]) == _skeleton(Q.expression_roots(b)[0]) else "different shape"),
    ]
    solved = ui.prediction_task(ctx.inst, "shape", items, reveal=lambda: V.diagnostic_radar(ctx.inst, b, "reveal"))
    ctx.complete_if(solved, "Saw that identical syntax can have different semantic validity.")


def _classify_expressions(ctx: mk.Ctx, name: str, exprs: tuple[str, ...], want: str, prelude: str = "") -> bool:
    options = tuple(exprs)
    correct = tuple(e for e in exprs if mk.expr_result(e, prelude)[1].type == want and mk.expr_result(e, prelude)[1].status == rules.STATUS_VALID)
    items = [ui.Item(f"Select every expression of type {want}:", options, correct,
                     "An expression's type comes from its operator's rule (or its literal/variable), and an INVALID expression has no type at all.", multi=True)]
    return ui.choice_task(ctx.inst, name, items)


def meet_int(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Meet int", "Integers are whole-number values. Which expressions produce one?")
    exprs = ("3", "true", "3 + 4", "3 < 4", "(1 + 2) * 3", "!false", "10 / 2 - 1")
    st.code("\n".join(f"print({e});" for e in exprs), language=None)
    solved = _classify_expressions(ctx, "ints", exprs, "int")
    ctx.complete_if(solved, "Identified every int-typed expression.")


def meet_bool(ctx: mk.Ctx) -> None:
    ctx.header("🔘", "Meet bool", "Booleans are `true` or `false`. Note that comparing two integers PRODUCES a bool.")
    exprs = ("true", "3", "3 < 4", "!true", "3 == 3", "true && 1", "1 + 2 > 2 || false")
    st.code("\n".join(f"print({e});" for e in exprs), language=None)
    solved = _classify_expressions(ctx, "bools", exprs, "bool")
    ctx.complete_if(solved, "Identified every bool-typed expression, including the invalid one.")


def type_the_literals(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Type the Literals", "Every expression has a type - even the smallest ones. Label these.")
    exprs = ("3", "17", "true", "false", "0")
    items = [ui.Item(f"Type of `{e}`:", ("int", "bool"), mk.expr_result(e)[1].type, "Digits form an int literal; `true` and `false` are bool literals.") for e in exprs]
    solved = ui.choice_task(ctx.inst, "lits", items)
    ctx.complete_if(solved, "Typed every literal.")


def build_rule_matrix(ctx: mk.Ctx) -> None:
    ctx.header("🧮", "Build the Rule Matrix", "Arithmetic has exactly one legal signature. Decide the outcome for each combination.")
    combos = (("+", "int", "int"), ("-", "bool", "int"), ("*", "int", "bool"), ("/", "int", "int"), ("+", "bool", "bool"), ("-", "int", "int"))
    opts = ("int", "invalid - no rule applies")
    items = []
    for op, lt, rt in combos:
        _, tr = mk.expr_result(f"{_LIT[lt]} {op} {_LIT[rt]}")
        actual = tr.type if tr.status == rules.STATUS_VALID else opts[1]
        items.append(ui.Item(f"{lt} {op} {rt}:", opts, actual, "Arithmetic operators accept two ints and produce an int. Nothing else has a rule."))
    solved = ui.choice_task(ctx.inst, "matrix", items, check_label="Check the matrix")
    if solved:
        V.type_rule_matrix(ctx.inst, None, "reveal")
    ctx.complete_if(solved, "Constructed the arithmetic rows of the type-rule matrix.")


def _type_lab(ctx: mk.Ctx, name: str, operators: tuple[str, ...], synth: list[ui.Item], intro: str) -> bool:
    st.markdown(intro)
    s = ui.state(ctx.inst).setdefault(name, {"runs": []})
    c1, c2, c3 = st.columns(3)
    with c1:
        left = st.selectbox("Left operand type", ["int", "bool"], key=ctx.key(name, "left"))
    with c2:
        op = st.selectbox("Operator", list(operators), key=ctx.key(name, "op"))
    unary = op in rules.UNARY_OPERATORS
    with c3:
        right = st.selectbox("Right operand type", ["int", "bool"], key=ctx.key(name, "right"), disabled=unary)
    if st.button("Run the type checker", key=ctx.key(name, "run")):
        expr = f"{op}{_LIT[left]}" if unary else f"{_LIT[left]} {op} {_LIT[right]}"
        sp, tr = mk.expr_result(expr)
        s["runs"].append({"expr": expr, "verdict": tr.status, "type": tr.type, "rule": tr.rule_id})
        st.rerun()
    valid = [r for r in s["runs"] if r["verdict"] == rules.STATUS_VALID]
    invalid = [r for r in s["runs"] if r["verdict"] == rules.STATUS_INVALID]
    for i, r in enumerate(s["runs"][-6:], 1):
        st.caption(f"[run{i}] `{r['expr']}` → " + (f"{r['type']} via {r['rule']}" if r["verdict"] == rules.STATUS_VALID else "INVALID - no rule applies"))
    st.caption(f"Experiments so far: {len(s['runs'])} ({len(valid)} valid, {len(invalid)} invalid). Run at least one of each before the synthesis question opens.")
    if not (valid and invalid):
        return False
    return ui.choice_task(ctx.inst, f"{name}_synth", synth)


def arithmetic_test(ctx: mk.Ctx) -> None:
    ctx.header("➕", "Arithmetic Test", "Use the real type checker. Try combinations until you can state the rule.")
    synth = [ui.Item("Arithmetic (+ - * /) is valid exactly when:", ("both operands are int", "the operands have the same type", "at least one operand is int"),
                     "both operands are int", "Two bools have the same type but arithmetic on bools still has no rule."),
             ui.Item("A valid arithmetic expression has type:", ("int", "bool"), "int", "All four arithmetic rules produce int.")]
    solved = _type_lab(ctx, "arith", ("+", "-", "*", "/"), synth, "Choose operand types and an arithmetic operator, then run.")
    ctx.complete_if(solved, "Derived the arithmetic typing rule from real experiments.")


def relational_test(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Relational Test", "`<  <=  >  >=` compare values. What must be compared, and what do they produce?")
    synth = [ui.Item("Ordering (< <= > >=) is valid exactly when:", ("both operands are int", "the operands have the same type", "either operand is int"),
                     "both operands are int", "Booleans have no ordering, even two of the same type."),
             ui.Item("A valid ordering comparison has type:", ("int", "bool"), "bool", "Comparisons answer yes/no.")]
    solved = _type_lab(ctx, "rel", ("<", "<=", ">", ">="), synth, "Choose operand types and a relational operator, then run.")
    ctx.complete_if(solved, "Derived the relational typing rule from real experiments.")


def equality_test(ctx: mk.Ctx) -> None:
    ctx.header("🟰", "Equality Test", "`==` and `!=` look like ordering operators but follow a different rule.")
    synth = [ui.Item("Equality (== !=) is valid exactly when:", ("both operands are int", "both are the SAME type (int with int, or bool with bool)", "the operands can be converted to a common type"),
                     "both are the SAME type (int with int, or bool with bool)", "ForgeLang has no conversions - the types must already match."),
             ui.Item("Can two bools be compared with `==`?", ("Yes", "No"), "Yes", "Equality is defined for bool as well as int, unlike ordering.")]
    solved = _type_lab(ctx, "eq", ("==", "!="), synth, "Choose operand types and an equality operator, then run.")
    ctx.complete_if(solved, "Separated equality typing from ordering typing.")


def boolean_test(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Boolean Operator Test", "`&&`, `||` and `!` combine truth values.")
    synth = [ui.Item("`&&` and `||` are valid exactly when:", ("both operands are bool", "both operands are int", "either operand is bool"), "both operands are bool",
                     "Boolean operators take Booleans only - an int is not 'truthy'."),
             ui.Item("Is `!3` valid?", ("Yes - non-zero is false", "No - `!` needs a bool"), "No - `!` needs a bool", "There are no implicit numeric/Boolean conversions.")]
    solved = _type_lab(ctx, "bool", ("&&", "||", "!"), synth, "Choose operand types and a Boolean operator, then run. (`!` uses only the left operand.)")
    ctx.complete_if(solved, "Derived the Boolean typing rules.")


def condition_test(ctx: mk.Ctx) -> None:
    ctx.header("❓", "Condition Test", "An `if` needs a Boolean condition. Predict which of these four conditions the analyzer accepts.")
    sp = ctx.sp("condition_set")
    ui.show_source(sp)
    conds = [st_ for st_ in sp.statement_results if st_.check == "condition"]
    items = []
    for c in conds:
        items.append(ui.PItem(f"`if ({ast1.span_text(sp.source, c.span)})` is:", ("valid", "invalid"), "valid" if c.status == "OK" else "invalid"))
    solved = ui.prediction_task(ctx.inst, "conds", items, reveal=lambda: V.diagnostic_radar(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted which conditions are Boolean and which are not.")


def mixed_type_challenge(ctx: mk.Ctx) -> None:
    ctx.header("🎲", "Mixed-Type Challenge", "Unfamiliar combinations of `int` and `bool` values. Give each expression's result.")
    sp = ctx.sp("mixed_types")
    ui.show_source(sp)
    roots = [r for r in Q.expression_roots(sp)][2:]
    solved = ui.choice_task(ctx.inst, "mixed", mk.type_items(sp, roots), check_label="Check the results")
    ctx.complete_if(solved, "Typed five mixed expressions, including two invalid ones.")


def complete_derivation(ctx: mk.Ctx) -> None:
    ctx.header("🌲", "Complete Type Derivation", "Assign a type to EVERY node of this expression tree, leaves first.")
    sp = ctx.sp("type_derivation")
    ui.show_source(sp)
    root = Q.expression_roots(sp)[-1]
    nodes = mk.expression_nodes(sp, root)
    solved = ui.choice_task(ctx.inst, "tree", mk.type_items(sp, nodes), check_label="Check the derivation")
    if solved:
        V.expression_type_inspector(ctx.inst, sp, "reveal")
    ctx.complete_if(solved, "Derived the type of every node in a structured expression tree.")


render, is_complete = mk.component(NAMESPACE, {
    "same_shape": same_shape, "meet_int": meet_int, "meet_bool": meet_bool, "type_the_literals": type_the_literals,
    "build_rule_matrix": build_rule_matrix, "arithmetic_test": arithmetic_test, "relational_test": relational_test,
    "equality_test": equality_test, "boolean_test": boolean_test, "condition_test": condition_test,
    "mixed_type_challenge": mixed_type_challenge, "complete_derivation": complete_derivation,
})
