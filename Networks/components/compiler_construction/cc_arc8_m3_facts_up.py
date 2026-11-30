"""Mission 8.3 "Facts Flow Up": synthesized attributes and S-attributed definitions.

Stage modes (config["mode"]):

    bottom_up_problem 8.3.1   literal_type        8.3.2   unary_type          8.3.3
    binary_type       8.3.4   build_dependency    8.3.5   evaluate_one_parent 8.3.6
    evaluate_tree     8.3.7   what_synthesized    8.3.8   s_attributed_def    8.3.9
    classify_rulesets 8.3.10  transfer_case       8.3.11  s_checkpoint        8.3.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribute_visuals as V
from components.compiler_construction import cc_arc8_attribution_class_model as cls
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_queries as Q
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_ui as ui

NAMESPACE = "cc_arc8_m3"


def _type_instances(flow):
    return [i for i in mk.instance_items_by_attr(flow, "type")]


def bottom_up_problem(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "The Bottom-Up Problem", "`(1 + 2) * 3` has a type - but no node can state it until the nodes BELOW it have.")
    flow = ctx.flow("expr_small")
    ui.show_source(flow.source)
    root = next(n for n in flow.tree.walk() if n.kind == "Binary")
    target = mk.iid(root.node_id, "type")
    needs = tuple(sorted(flow.graph.pred()[target]))
    opts = tuple(sorted(_type_instances(flow)))
    items = [ui.Item(f"Before `{target}` can be known, which `type` instances must be known first (directly)?", opts, needs,
                     "A parent's type is built from its operands' types. Look one level down - not at the parent itself and not at unrelated nodes.", multi=True)]
    solved = ui.choice_task(ctx.inst, "up", items)
    ctx.complete_if(solved, "Saw that a parent's fact depends on its children's facts.")


def literal_type(ctx: mk.Ctx) -> None:
    ctx.header("🔣", "Literal Type", "A Boolean literal knows its type from its own syntax - build that rule.")
    flow = ctx.flow("expr_bool")
    lit = mk.first_node(flow, "BooleanLiteral")
    st.caption(f"Node `{lit.node_id}` is the literal `{lit.intrinsics.get('value')}`; it depends on no other node.")
    solved = ui.rule_builder_task(ctx.inst, "lit", "R_BOOL_TYPE")
    ctx.complete_if(solved, "Built the Boolean-literal type rule.")


def unary_type(ctx: mk.Ctx) -> None:
    ctx.header("❗", "Unary Type", "`!true`: predict the operand's type, the unary node's type, and whether the operator accepts its operand.")
    flow = ctx.flow("unary")
    u = mk.first_node(flow, "Unary")
    (_, operand), = u.children
    ids = [mk.iid(operand.node_id, "type"), mk.iid(u.node_id, "type")]
    items = mk.type_pitems(flow, ids) + [ui.PItem(f"`{mk.iid(u.node_id, 'check')}` will be:", mk.CHECK_OPTIONS, ev.value_text(flow.value(mk.iid(u.node_id, "check"))))]
    solved = ui.prediction_task(ctx.inst, "un", items, reveal=lambda: st.code("\n".join(Q.chain_lines(flow, ids[1])), language=None))
    ctx.complete_if(solved, "Predicted a unary node's type from its operand and reconciled with the engine.")


def binary_type(ctx: mk.Ctx) -> None:
    ctx.header("➕", "Binary Type", "The type of `a + b` is computed from the operator and BOTH operand types. Build the rule.")
    flow = ctx.flow("plus")
    b = mk.first_node(flow, "Binary")
    st.caption(f"Node `{b.node_id}` is a Binary node; its operator is `{b.intrinsics.get('operator')}`.")
    solved = ui.rule_builder_task(ctx.inst, "bin", "R_BIN_TYPE")
    ctx.complete_if(solved, "Built the binary type rule and verified it against probe programs.")


def build_dependency(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Build the Dependency", "Draw the `type` dependency graph of the whole expression: operands feed their parents.")
    flow = ctx.flow("expr_small")
    universe = sorted(_type_instances(flow))
    solved = ui.edge_builder_task(ctx.inst, "edges", flow, universe, mk.expected_edges(flow, universe))
    ctx.complete_if(solved, "Drew every child → parent type dependency.")


def evaluate_one_parent(ctx: mk.Ctx) -> None:
    ctx.header("⚙️", "Evaluate One Parent", "Take the `<` node of `1 < 2 && !false`. Predict what the engine computes from its operands.")
    flow = ctx.flow("expr_bool")
    lt = next(n for n in flow.tree.walk() if n.kind == "Binary" and n.intrinsics.get("operator") == "<")
    t, c = mk.iid(lt.node_id, "type"), mk.iid(lt.node_id, "check")
    items = mk.type_pitems(flow, [t]) + [ui.PItem(f"`{c}` will be:", mk.CHECK_OPTIONS, ev.value_text(flow.value(c)))]
    solved = ui.prediction_task(ctx.inst, "one", items, reveal=lambda: st.code("\n".join(Q.chain_lines(flow, t)), language=None))
    ctx.complete_if(solved, "Predicted one parent's value from its children.")


def evaluate_tree(ctx: mk.Ctx) -> None:
    ctx.header("🌲", "Evaluate the Entire Tree", "Schedule every `type` instance of `(1 + 2) * 3`. Any order that evaluates operands before parents is valid - there are several.")
    flow = ctx.flow("expr_small")
    universe = sorted(_type_instances(flow))
    solved = ui.order_task(ctx.inst, "order", flow, universe)
    ctx.complete_if(solved, "Produced a valid bottom-up schedule.")
    mk.explore(ctx, "how facts flow up the tree", V.upward_flow_view, flow)


def what_synthesized(ctx: mk.Ctx) -> None:
    ctx.header("🧠", "What Does \"Synthesized\" Mean?", "You have now watched it happen; here is the vocabulary. Check it against real rules.")
    rules = ["R_BIN_TYPE", "R_UN_TYPE", "R_PRINT_CHECK"]
    items = []
    for rid in rules:
        r = rm.FORGELANG_RULES.by_id(rid)
        items.append(ui.Item(f"`{rid}`: `{r.equation()}` - the inputs come from the target node's:", ("children", "parent", "left sibling", "a context passed down"),
                             "children", "Read the roles in the equation: `left`, `right`, `operand`, `value` name children of the node being defined."))
        items.append(ui.Item(f"`{r.target.attr}` in `{rid}` is:", ("synthesized", "inherited"), am.CATALOG.direction(r.target.attr),
                             "If the node computes it from below, it is synthesized; if context hands it in, inherited."))
    solved = ui.choice_task(ctx.inst, "def", items)
    ctx.complete_if(solved, "Connected 'synthesized' to rules whose inputs are the node's own children.")


def s_attributed_def(ctx: mk.Ctx) -> None:
    ctx.header("📖", "S-Attributed Definition", "An attribution is S-attributed when it defines ONLY synthesized attributes. Test that on real rule sets.")
    toy = lambda k: cls.classify(F.TOY_RULESETS[k], F.TOY_CATALOG, F.TOY_SCHEMA)
    canon = cls.classify(rm.FORGELANG_RULES)
    cases = [("toy rule set `s_attributed`", toy("s_attributed").s_attributed), ("toy rule set `l_attributed`", toy("l_attributed").s_attributed),
             ("the full ForgeLang attribution", canon.s_attributed)]
    items = [ui.Item(f"Is {name} S-attributed?", ("Yes", "No"), "Yes" if v else "No",
                     "Look for ANY rule that defines an inherited attribute (context passed down or sideways). One is enough to disqualify the set.") for name, v in cases]
    items.append(ui.Item("Which attributes does the full ForgeLang attribution define as INHERITED?", tuple(a.name for a in am.ATTRIBUTES if a.direction != "intrinsic"),
                         tuple(sorted(canon.inherited_defined)), "Filter the catalog by direction, then keep the ones with defining rules.", multi=True))
    solved = ui.choice_task(ctx.inst, "sdef", items)
    ctx.complete_if(solved, "Applied the S-attributed definition to real rule sets.")


def classify_rulesets(ctx: mk.Ctx) -> None:
    ctx.header("🗂️", "Classify Rule Sets", "Six toy rule sets. Classify each. A set can be S-attributed and still contain a cycle - class is not the same as acyclicity.")
    order = ("s_attributed", "l_attributed", "acyclic_not_l", "not_l_parent_synth", "l_but_cyclic", "s_but_cyclic")
    items = []
    for k in order:
        c = cls.classify(F.TOY_RULESETS[k], F.TOY_CATALOG, F.TOY_SCHEMA)
        items.append(ui.Item(f"Toy rule set `{k}` is S-attributed:", ("Yes", "No"), "Yes" if c.s_attributed else "No",
                             "S-attributed means no inherited attribute is defined at all; it says nothing about whether the dependency graph has a cycle."))
    solved = ui.choice_task(ctx.inst, "cls", items)
    ctx.complete_if(solved, "Classified six rule sets without confusing class with acyclicity.")


def transfer_case(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Transfer Case", "An unfamiliar expression: predict the synthesized types bottom-up before the engine runs.")
    flow = ctx.flow("expr_transfer")
    ui.show_source(flow.source)
    nodes = [n for n in flow.tree.walk() if n.kind in ("Binary", "Unary")]
    ids = [mk.iid(n.node_id, "type") for n in nodes]
    items = mk.type_pitems(flow, ids)
    solved = ui.prediction_task(ctx.inst, "tr", items, reveal=lambda: st.code("\n".join(Q.tree_lines(flow)), language=None))
    ctx.complete_if(solved, "Predicted a whole unfamiliar expression's types.")


def s_checkpoint(ctx: mk.Ctx) -> None:
    ctx.header("🏁", "S-Attribute Construction Checkpoint", "Compose a synthesized-only attribution that gives every expression node of the program below its correct type. Decoys define inherited context - they break the S-attributed property.")
    src = F.source_of("expr_transfer")
    ui.show_source(src)
    pool = ["R_INT_TYPE", "R_BOOL_TYPE", "R_BIN_TYPE", "R_BIN_TYPE_ALT", "R_UN_TYPE", "R_BIN_LEFT_ENV", "R_ID_TYPE", "R_PRINT_ENV", "R_UN_ENV", "R_PRINT_CHECK"]
    solved = mk.rule_selection_task(ctx.inst, "sel", src, pool, ("type",), need_s=True)
    ctx.complete_if(solved, "Composed a verified synthesized-only attribution.")


MODES = {
    "bottom_up_problem": bottom_up_problem, "literal_type": literal_type, "unary_type": unary_type, "binary_type": binary_type,
    "build_dependency": build_dependency, "evaluate_one_parent": evaluate_one_parent, "evaluate_tree": evaluate_tree,
    "what_synthesized": what_synthesized, "s_attributed_def": s_attributed_def, "classify_rulesets": classify_rulesets,
    "transfer_case": transfer_case, "s_checkpoint": s_checkpoint,
}
render, is_complete = mk.component(NAMESPACE, MODES)
