"""Mission 8.6 "Write the Rules": from graphs to syntax-directed definitions and structured equations.

Stage modes (config["mode"]):

    picture_to_rule   8.6.1    equation_anatomy  8.6.2    write_synthesized 8.6.3
    write_inherited   8.6.4    environment_rule  8.6.5    lookup_rule       8.6.6
    type_rule         8.6.7    expected_rule     8.6.8    assemble_rules    8.6.9
    declarative_order 8.6.10   sl_rule_set       8.6.11   rule_blueprint    8.6.12

Learner rules are STRUCTURED data (target + operation + inputs chosen from closed lists), never code.
"""

from __future__ import annotations

import itertools

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_attribution_class_model as cls
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_ui as ui

NAMESPACE = "cc_arc8_m6"

_R = rm.FORGELANG_RULES.by_id
_EQ = lambda rid: _R(rid).equation()


def picture_to_rule(ctx: mk.Ctx) -> None:
    ctx.header("🖼️➡️📝", "Picture to Rule", "Each dependency picture below was created by one rule. Choose the rule whose equation explains it.")
    flow = ctx.flow("assign_ok")
    want = ["R_BIN_TYPE", "R_LHS_TYPE", "R_ASSIGN_RHS_EXPECTED", "R_DECL_ENV_OUT"]
    pool = want + ["R_DECL_CHECK", "R_LIST_NEXT_ENV", "R_ASSIGN_CHECK"]
    opts = tuple(sorted(_EQ(r) for r in pool))
    items = []
    for rid in want:
        edges = [e for e in flow.graph.edges if e.rule_id == rid]
        shown = "; ".join(f"`{e.source}` → `{e.target}`" for e in edges[:3])
        items.append(ui.Item(f"Edges: {shown}", opts, _EQ(rid), "Match the INPUTS of the equation to the edge sources, and its TARGET to the edge target."))
    solved = ui.choice_task(ctx.inst, "pic", items)
    ctx.complete_if(solved, "Matched dependency pictures to their defining rules.")


def equation_anatomy(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Equation Anatomy", "`Target = function(inputs)`. Take apart a real rule.")
    r = _R("R_BIN_TYPE")
    st.code(r.equation(), language=None)
    refs = tuple(sorted({x.text() for x in ui.ref_options("Binary")}))
    have = tuple(sorted(a.text() for a in r.expr.args if isinstance(a, rm.Ref)))
    items = [
        ui.Item("The TARGET (the attribute being defined) is:", (f"{r.kind}.{r.target.attr}", f"{r.kind}.left.type", "operator", "TYPE_RULE"), f"{r.kind}.{r.target.attr}",
                "The target is on the left of `=`: the one value the rule produces."),
        ui.Item("The FUNCTION applied is:", ("TYPE_RULE", "COPY", "LOOKUP", "DECLARE"), r.expr.op, "The function name wraps the inputs on the right of `=`."),
        ui.Item("Which of these are INPUTS read by the function?", refs, have, "Inputs are the attribute references inside the parentheses (intrinsic ones such as `operator` count too).", multi=True),
        ui.Item("How many inputs does it read?", mk.numeric_options(len(r.expr.args)), str(len(r.expr.args)), "Count the arguments inside the parentheses."),
    ]
    solved = ui.choice_task(ctx.inst, "anat", items)
    ctx.complete_if(solved, "Took a semantic equation apart: target, function, inputs.")


def _builder(ctx: mk.Ctx, icon: str, title: str, blurb: str, rule_id: str, done: str) -> None:
    ctx.header(icon, title, blurb)
    r = _R(rule_id)
    st.caption(f"Rule `{rule_id}` applies to `{r.kind}` nodes" + (f" (guard: {r.guard})" if r.guard else "") + ". Choose the operation and its inputs; the engine judges behaviour, not wording.")
    ctx.complete_if(ui.rule_builder_task(ctx.inst, "build", rule_id), done)


def write_synthesized(ctx): _builder(ctx, "⬆️", "Write a Synthesized Rule", "A unary operator's type comes from its operand. Write that rule.", "R_UN_TYPE", "Wrote a synthesized rule verified by the engine.")
def write_inherited(ctx): _builder(ctx, "⬇️", "Write an Inherited Rule", "A declaration's initializer is told the declared type as context. Write the rule that hands it down.", "R_DECL_INIT_EXPECTED", "Wrote an inherited rule verified by the engine.")
def environment_rule(ctx): _builder(ctx, "🌍", "Environment Rule", "A declaration passes on a bigger environment. Write `env_out`.", "R_DECL_ENV_OUT", "Wrote the environment-extension rule.")
def lookup_rule(ctx): _builder(ctx, "🔎", "Symbol Lookup Rule", "An identifier's symbol comes from looking its name up in its environment.", "R_ID_SYMBOL", "Wrote the lookup rule.")
def type_rule(ctx): _builder(ctx, "🏷️", "Type Rule", "An identifier's type is the type of the symbol it resolved to.", "R_ID_TYPE", "Wrote the identifier type rule.")
def expected_rule(ctx): _builder(ctx, "🎯", "Expected-Type Rule", "The right side of an assignment is told to expect the left side's type.", "R_ASSIGN_RHS_EXPECTED", "Wrote the expected-type rule.")


_ASSEMBLE_POOL = ["R_PROG_ENV_IN", "R_PROG_BODY_ENV", "R_LIST_FIRST_ENV", "R_LIST_NEXT_ENV", "R_DECL_INIT_ENV", "R_DECL_SYMBOL", "R_DECL_ENV_OUT", "R_PRINT_ENV",
                  "R_BIN_LEFT_ENV", "R_BIN_RIGHT_ENV", "R_ID_SYMBOL", "R_ID_TYPE", "R_INT_TYPE", "R_BIN_TYPE",
                  "R_IF_COND_EXPECTED", "R_ASSIGN_CHECK", "R_BLOCK_BODY_ENV", "R_UN_TYPE",
                  "R_LIST_NEXT_ENV_ALT", "R_DECL_ENV_OUT_ALT", "R_BIN_TYPE_ALT", "R_ID_TYPE_ALT"]


def assemble_rules(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Rule Set Assembly", "Choose rules so that every `symbol` and `type` of the program below gets its correct value. Some rules are not needed; leave those out or keep them - the engine decides.")
    src = F.source_of("dep_small")
    ui.show_source(src)
    solved = mk.rule_selection_task(ctx.inst, "asm", src, _ASSEMBLE_POOL, ("symbol", "type"), need_l=True)
    ctx.complete_if(solved, "Assembled a rule set that evaluates the program's bindings and types.")
    mk.explore(ctx, "the rule board", V.semantic_rule_board, ctx.flow("dep_small"))


def declarative_order(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Declarative Rule vs Evaluation Order", "Rules say WHAT depends on WHAT - never WHEN to run. Count the valid schedules for one tiny graph.")
    flow = ctx.flow("plus")
    b = mk.first_node(flow, "Binary")
    universe = [mk.iid(c.node_id, "type") for _, c in b.children] + [mk.iid(b.node_id, "type")]
    valid = sum(1 for perm in itertools.permutations(universe) if ev.validate_order(flow.graph, list(perm), set(universe)).valid)
    items = [
        ui.Item(f"How many valid evaluation orders exist for `{'`, `'.join(universe)}`?", mk.numeric_options(valid), str(valid),
                "Count permutations in which both operand types come before the parent type."),
        ui.Item("Does a rule specify when it is evaluated?", ("Yes - rules are executed top to bottom", "No - only what it depends on; the scheduler chooses the order"),
                "No - only what it depends on; the scheduler chooses the order", "An equation names its inputs. Any order respecting the dependencies gives the same values."),
        ui.Item("Two valid schedules of the same rules produce:", ("Possibly different values", "The same values"), "The same values",
                "If every input is ready before use, each rule computes the same result regardless of the order chosen."),
    ]
    solved = ui.choice_task(ctx.inst, "decl", items)
    ctx.complete_if(solved, "Separated declarative dependencies from one particular evaluation order.")


def sl_rule_set(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "S vs L Rule Set", "Classify provided definitions and give evidence: which rule breaks L-attribution?")
    items = []
    for k in ("l_attributed", "acyclic_not_l", "not_l_parent_synth"):
        c = cls.classify(F.TOY_RULESETS[k], F.TOY_CATALOG, F.TOY_SCHEMA)
        label = "S-attributed" if c.s_attributed else ("L-attributed, not S-attributed" if c.l_attributed else "Not L-attributed")
        items.append(ui.Item(f"Toy rule set `{k}` is:", ("S-attributed", "L-attributed, not S-attributed", "Not L-attributed"), label,
                             "S: only synthesized attributes. L: inherited attributes read only the parent's inherited attributes, left siblings and the node's own attributes. Anything else: not L."))
        if c.violations:
            rules = tuple(sorted(r.rule_id for r in F.TOY_RULESETS[k].rules if r.kind == "P"))
            items.append(ui.Item(f"In `{k}`, which rule violates L-attribution?", rules, tuple(sorted({v.rule_id for v in c.violations}))[0],
                                 "Look for an inherited attribute that reads something to the RIGHT of it, or a synthesized attribute of the parent."))
    solved = ui.choice_task(ctx.inst, "sl", items)
    ctx.complete_if(solved, "Classified definitions and pinpointed the violating rule.")
    mk.explore(ctx, "the S / L observatory", V.sl_observatory, F.TOY_RULESETS["acyclic_not_l"], catalog=F.TOY_CATALOG, schema=F.TOY_SCHEMA)
    if solved:
        mk.incident_filer(ctx, "cc8_invalid_l_attribute_dependency", "Invalid L-attributed Dependency", category="INVALID_L_ATTRIBUTE_DEPENDENCY",
                          assumption="Any rule set whose dependency graph has no cycle is a safe attribution.",
                          evidence="A rule defined an inherited attribute from a right sibling (and another from the parent's synthesized attribute); the graph was acyclic all the same.",
                          diagnosis="Class and acyclicity are different properties: the rule set was not L-attributed even though its instantiated graph had no cycle.",
                          takeaway="Check the rule set's attribute class as well as the graph: inherited attributes may read only the parent's inherited attributes, left siblings and the node's own attributes.")


_BLUEPRINT_POOL = ["R_PROG_ENV_IN", "R_PROG_BODY_ENV", "R_LIST_FIRST_ENV", "R_LIST_NEXT_ENV", "R_DECL_INIT_ENV", "R_DECL_INIT_EXPECTED", "R_DECL_SYMBOL", "R_DECL_ENV_OUT",
                   "R_DECL_CHECK", "R_ASSIGN_LHS_ENV", "R_ASSIGN_RHS_ENV", "R_ASSIGN_RHS_EXPECTED", "R_ASSIGN_CHECK", "R_LHS_SYMBOL", "R_LHS_TYPE", "R_INT_TYPE",
                   "R_BIN_LEFT_ENV", "R_BIN_RIGHT_ENV", "R_BIN_TYPE", "R_BIN_CHECK", "R_BOOL_TYPE", "R_UN_TYPE", "R_PRINT_CHECK", "R_IF_COND_EXPECTED", "R_BLOCK_BODY_ENV",
                   "R_LIST_NEXT_ENV_ALT", "R_ASSIGN_CHECK_ALT", "R_DECL_INIT_EXPECTED_ALT", "R_BIN_LEFT_EXPECTED_ALT", "R_BLOCK_ENV_OUT_ALT", "R_BIN_TYPE_ALT"]


def rule_blueprint(ctx: mk.Ctx) -> None:
    ctx.header("🏁", "Semantic Rule Blueprint", "Compose a small complete ForgeLang attribution for the program below. Every environment, expected type, symbol, type and check must evaluate to its correct value, and your set must be L-attributed.")
    src = F.source_of("assign_ok")
    ui.show_source(src)
    solved = mk.rule_selection_task(ctx.inst, "bp", src, _BLUEPRINT_POOL, ("env_in", "expected_type", "symbol", "type", "check"), need_l=True)
    ctx.complete_if(solved, "Composed a complete, L-attributed rule set that the engine verified.")


MODES = {
    "picture_to_rule": picture_to_rule, "equation_anatomy": equation_anatomy, "write_synthesized": write_synthesized, "write_inherited": write_inherited,
    "environment_rule": environment_rule, "lookup_rule": lookup_rule, "type_rule": type_rule, "expected_rule": expected_rule,
    "assemble_rules": assemble_rules, "declarative_order": declarative_order, "sl_rule_set": sl_rule_set, "rule_blueprint": rule_blueprint,
}
render, is_complete = mk.component(NAMESPACE, MODES)
