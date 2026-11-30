"""Mission 9.2 "One Computation, Many Steps": expression lowering.

Stage modes (config["mode"]):

    literal_const       9.2.1    identifier_read     9.2.2    one_binary          9.2.3
    precedence_lowering 9.2.4    parentheses         9.2.5    canonical_order     9.2.6
    comparison          9.2.7    unary_not           9.2.8    boolean_ops         9.2.9
    operand_order_fault 9.2.10   repair_expression   9.2.11   why_not_ast         9.2.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_lowering as lo
from components.compiler_construction import cc_arc9_mission_kit as mk
from components.compiler_construction import cc_arc9_queries as Q
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction import cc_arc9_validator as va

NAMESPACE = "cc_arc9_m2"


def literal_const(ctx: mk.Ctx) -> None:
    ctx.header("🔣", "Literal → CONST", "A literal needs no other information: it is lowered by putting its value into a fresh temporary.")
    ui.show_source(F.source_of("lit_bool"))
    solved = mk.builder(ctx, "lit", "lit_bool", 0)
    ctx.complete_if(solved, "Lowered a Boolean literal to CONST.")


def identifier_read(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Identifier → READ", "An identifier is lowered by READing the semantic symbol it is bound to into a fresh temporary. Build the READ for `x` in `print(x);`.")
    ui.show_source(F.source_of("read_print"))
    st.caption("The instruction before it, `WRITE S_1, t0`, already stored `x`'s value; `t0` is taken, so the next fresh temporary is `t1`.")
    solved = mk.builder(ctx, "read", "read_print", 2)
    ctx.complete_if(solved, "Lowered an identifier to READ of its symbol.")


def one_binary(ctx: mk.Ctx) -> None:
    ctx.header("➕", "One Binary Operation → BIN", "Both operands are already in temporaries (`t0` holds 2, `t1` holds 3). Build the instruction that combines them.")
    ui.show_source(F.source_of("sum"))
    p = ctx.prog("sum")
    ui.show_ir(ir.IRUnit(p.unit.instructions[:2], p.unit.symbols), "Already emitted")
    solved = mk.builder(ctx, "bin", "sum", 2)
    ctx.complete_if(solved, "Built a BIN from two defined temporaries.")


def precedence_lowering(ctx: mk.Ctx) -> None:
    ctx.header("📏", "2 + 3 * 4: Precedence Is Already in the Tree", "The parser already decided that `3 * 4` binds tighter. The IR phase never rediscovers precedence: it just follows the tree.")
    p = ctx.prog("prec")
    ui.show_source(p.source)
    st.code(chr(10).join(Q.ast_lines(p)), language=None)
    solved = mk.sequence(ctx, "seq", "prec")
    ctx.complete_if(solved, "Lowered nested arithmetic by following the tree.")
    mk.explore(ctx, "the expression lowering tree", V.expression_lowering_tree, p)


def parentheses(ctx: mk.Ctx) -> None:
    ctx.header("( )", "Parentheses Guide Structure, Not Instructions", "Compare `(2 + 3) * 4` with its tree and its IR.")
    p = ctx.prog("paren")
    ui.show_source(p.source)
    st.code(chr(10).join(Q.ast_lines(p)), language=None)
    ui.show_ir(p.unit, "ForgeIR")
    bins = [i for i in p.unit.instructions if i.kind == ir.BIN]
    kinds_present = sorted({vn.kind for _, vn in p.view.nodes})
    items = [ui.Item("Is there a node for the parentheses in the tree?", ("Yes", "No"), "Yes" if any("aren" in k for k in kinds_present) else "No", "Parentheses only told the parser how to group; once grouped, the structure itself carries that information."),
             ui.Item("Is there an instruction for the parentheses in the IR?", ("Yes", "No"), "No", "An instruction exists only for a value, an operation or an effect. Grouping is not any of those."),
             ui.Item("Which operation is emitted FIRST?", ("+", "*"), bins[0].op, "The inner (grouped) operation must have its value before the outer operation can use it."),
             ui.Item("How many BIN instructions are there?", mk.numeric_options(len(bins)), str(len(bins)), "Count the operators in the expression: each needs one operation.")]
    solved = ui.choice_task(ctx.inst, "par", items)
    ctx.complete_if(solved, "Saw that grouping shapes the tree but emits nothing.")


def canonical_order(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Predict the Canonical Lowering Order", "The rules lower a node's operands before the node itself, left before right. Put the nodes of `2 + 3 * 4` in the order their instructions are emitted.")
    p = ctx.prog("prec")
    ui.show_source(p.source)
    order = list(dict.fromkeys(i.prov.source_node_id for i in p.unit.instructions))
    items = [(nid, f"{p.view.node(nid).kind}  `{p.view.text_of(nid)}`") for nid in sorted(order, key=lambda n: int(n[1:]))]
    solved = ui.arrange_task(ctx.inst, "arr", items, order)
    ctx.complete_if(solved, "Ordered the lowering of a nested expression.")


def comparison(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "A Comparison Expression", "`3 < 5` produces a Boolean. Predict how it lowers, then let the engine decide.")
    p = ctx.prog("cmp")
    ui.show_source(p.source)
    bin_ = next(i for i in p.unit.instructions if i.kind == ir.BIN)
    items = [ui.PItem("The operator of the BIN instruction is:", ir.BINARY_OPERATORS, bin_.op), ui.PItem("The THIRD instruction emitted has kind:", ir.KINDS, p.unit.instructions[2].kind),
             ui.PItem("The value printed is:", ("true", "false", "3", "5"), p.execution.output_text()[0])]
    solved = ui.prediction_task(ctx.inst, "cmp", items, reveal=lambda: ui.show_ir(p.unit, "ForgeIR from the real lowering engine"))
    ctx.complete_if(solved, "Predicted how a comparison lowers and what it prints.")


def unary_not(ctx: mk.Ctx) -> None:
    ctx.header("❗", "Unary ! → UN", "A unary operator has one operand. Lower `print(!true);`.")
    ui.show_source(F.source_of("not"))
    solved = mk.sequence(ctx, "seq", "not")
    ctx.complete_if(solved, "Lowered a unary operation.")


def boolean_ops(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "&& and || as Value-Producing Operations", "In ForgeLang V1, `&&` and `||` are ordinary operations on two Boolean values: both operands are evaluated, then combined. Predict the lowering of `true && false || true`.")
    p = ctx.prog("logic")
    ui.show_source(p.source)
    ins = p.unit.instructions
    bins = [i for i in ins if i.kind == ir.BIN]
    first_bin = next(n for n, i in enumerate(ins) if i.kind == ir.BIN)
    both_before = all(any(d.defines() is not None and d.defines().name == op.name for d in ins[:first_bin]) for op in (bins[0].a, bins[0].b))
    items = [ui.PItem("Are BOTH operands of `&&` computed before the `&&` instruction?", ("Yes", "No"), "Yes" if both_before else "No"),
             ui.PItem("Which BIN instruction is emitted FIRST?", ("&&", "||"), bins[0].op), ui.PItem("How many BIN instructions are there?", mk.numeric_options(len(bins)), str(len(bins))),
             ui.PItem("Does lowering create any jump or label for these operators?", ("Yes", "No"), "Yes" if any(i.kind in (ir.JUMP, ir.CJUMP, ir.LABEL) for i in ins) else "No")]
    solved = ui.prediction_task(ctx.inst, "logic", items, reveal=lambda: ui.show_ir(p.unit, "ForgeIR from the real lowering engine"))
    ctx.complete_if(solved, "Saw boolean operators lowered as value-producing operations.")
    mk.save_to_forge(ctx, policies={"lowering_policy": "canonical rule table: literal CONST, identifier READ, unary/binary lower operands left to right then operate"})


def operand_order_fault(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Diagnose Incorrect Operand Ordering", "This lowering of `print(7 / 2);` passes the structural checks and still computes the wrong thing. Diagnose first, then repair.")
    broken = mk.seeded("divide", faults.Fault(faults.SWAPPED_OPERANDS, 2))
    solved = mk.repair(ctx, "fix", "divide", broken, 2, ui.SEMANTIC_DRIFT_INVARIANT)
    ctx.complete_if(solved, "Diagnosed and repaired an operand-order fault; the source comparison confirms it.")
    mk.incident_from_repair(ctx, "cc9_operand_order", "Swapped Operand Order", "IR_RULE_ERROR", "fix", source=F.source_of("divide"), construct="7 / 2",
                            invariant=ui.SEMANTIC_DRIFT_INVARIANT, assumption="If an instruction is well-formed, the expression it came from must be computed correctly.",
                            takeaway="Operand order is part of an operation's meaning: swapping the operands of `/` is structurally valid but changes the result. Only comparing with the source reveals it.")


def repair_expression(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair a Malformed Lowering", "One instruction of `2 + 3 * 4` consumes a temporary nothing defines. Diagnose, then repair.")
    broken = mk.seeded("prec", faults.Fault(faults.UNDEFINED_TEMP, 4, "b:t99"))
    solved = mk.repair(ctx, "fix", "prec", broken, 4, va.INVARIANTS["UNDEFINED_TEMP"])
    ctx.complete_if(solved, "Repaired an undefined-temporary fault and verified it by re-running the engine.")
    mk.incident_from_repair(ctx, "cc9_expr_undefined", "Undefined Temporary in an Expression", "VALIDATION_ERROR", "fix", source=F.source_of("prec"), construct="2 + 3 * 4",
                            invariant=va.INVARIANTS["UNDEFINED_TEMP"], assumption="An operand name that looks plausible must refer to a value that exists.",
                            takeaway="Every temporary an instruction consumes must be defined earlier; the validator states exactly which one is not.")


def why_not_ast(ctx: mk.Ctx) -> None:
    ctx.header("🌲➡️📃", "Why AST Nodes Do Not Remain as Instructions", "Compare the tree of `2 + 3 * 4` with its IR and explain the difference.")
    p = ctx.prog("prec")
    ui.show_source(p.source)
    st.code(chr(10).join(Q.ast_lines(p)), language=None)
    ui.show_ir(p.unit, "ForgeIR")
    silent = tuple(sorted({r.node_kind for r in lo.LOWERING_RULES if not r.emits and r.node_kind in {vn.kind for _, vn in p.view.nodes}}))
    kinds_here = tuple(sorted({vn.kind for _, vn in p.view.nodes if vn.kind in ("Program", "StmtList", "Print", "Binary", "IntegerLiteral")}))
    items = [ui.Item("Which node kinds emit NO instruction of their own?", kinds_here, silent, "A node emits instructions only if its rule produces a value, an operation, a store or an effect. Structural containers just pass the work to their children.", multi=True),
             ui.Item("After lowering, does the IR still contain the tree?", ("Yes - it is the same tree in a new notation", "No - it is an ordered list of explicit steps"), "No - it is an ordered list of explicit steps",
                     "The tree's shape has been spent: its structure determined the ORDER of the steps, and is no longer needed to know what to do next."),
             ui.Item("How many instructions does the IR of `2 + 3 * 4` have?", mk.numeric_options(len(p.unit)), str(len(p.unit)), "Count the lines in the ForgeIR above.")]
    solved = ui.choice_task(ctx.inst, "why", items)
    ctx.complete_if(solved, "Explained why the tree's structure becomes an ordered list of steps.")
    mk.save_to_forge(ctx, principles=(("LOWER_OPERANDS_FIRST", "A node's operands are lowered before the node's own operation, left before right."),
                                       ("TREE_BECOMES_ORDER", "The tree's structure determines the order of instructions; AST nodes do not remain as runtime instructions.")))


MODES = {
    "literal_const": literal_const, "identifier_read": identifier_read, "one_binary": one_binary, "precedence_lowering": precedence_lowering, "parentheses": parentheses,
    "canonical_order": canonical_order, "comparison": comparison, "unary_not": unary_not, "boolean_ops": boolean_ops, "operand_order_fault": operand_order_fault,
    "repair_expression": repair_expression, "why_not_ast": why_not_ast,
}
render, is_complete = mk.component(NAMESPACE, MODES)
