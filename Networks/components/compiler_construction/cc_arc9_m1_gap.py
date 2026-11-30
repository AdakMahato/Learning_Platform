"""Mission 9.1 "The High-Level Gap": why an intermediate representation exists, before any IR syntax is memorized.

Stage modes (config["mode"]):

    source_vs_ast       9.1.1    hidden_computation  9.1.2    predict_first_step  9.1.3
    facts_vs_decisions  9.1.4    instruction_anatomy 9.1.5    assemble_one        9.1.6
    lower_print_literal 9.1.7    lower_print_sum     9.1.8    find_missing_op     9.1.9
    semantic_gate       9.1.10   attach_provenance   9.1.11   lowering_invariant  9.1.12

Every answer key is derived from the real engine (handoff, lowering, validator); the audit re-derives each one independently.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_mission_kit as mk
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_queries as Q
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction import cc_arc9_validator as va

NAMESPACE = "cc_arc9_m1"
CAPTURED, NOT_CAPTURED = "Captured by the AST", "Not yet captured"
FACT, DECISION = "Semantic fact (already established)", "Lowering decision (made now)"


def source_vs_ast(ctx: mk.Ctx) -> None:
    ctx.header("🌳", "Source vs AST", "The compiler already knows the answer. Now it needs to write down every step. First: what does the syntax tree actually hold?")
    p = ctx.prog("sum")
    ui.show_source(p.source)
    st.code(chr(10).join(Q.ast_lines(p)), language=None)
    rows = [
        ("The operator `+` has the operands 2 and 3", CAPTURED), ("The node for `3` is a child of the `+` node", CAPTURED),
        ("A named place that will hold the result of `2 + 3`", NOT_CAPTURED), ("An explicit list of steps to carry out, in order", NOT_CAPTURED),
        ("`print` consumes the value of `2 + 3`", CAPTURED), ("What happens, step by step, when the program runs", NOT_CAPTURED),
    ]
    items = [ui.Item(t, (CAPTURED, NOT_CAPTURED), c, "A syntax tree records how the program is BUILT (what contains what). It does not record the sequence of computations or where their results are kept.") for t, c in rows]
    solved = ui.choice_task(ctx.inst, "ast", items)
    ctx.complete_if(solved, "Separated what the tree records from what is still missing.")


def hidden_computation(ctx: mk.Ctx) -> None:
    ctx.header("🔎", "Find the Hidden Computation", "`print(2 + 3 * 4);` looks like one line. Select every operation that must become an explicit step before it can run.")
    p = ctx.prog("prec")
    ui.show_source(p.source)
    need = tuple(dict.fromkeys(mk.english(i) for i in p.unit.instructions))
    decoys = ("read the source text again", "decide which operator binds tighter", "look up the type of the literals")
    items = [ui.Item("Operations that must become explicit steps:", tuple(sorted(need + decoys)), tuple(sorted(need)),
                     "Precedence was already decided when the tree was built, and types were already established. What is still implicit is each VALUE being produced, each OPERATION combining values, and the final effect.", multi=True)]
    solved = ui.choice_task(ctx.inst, "hidden", items)
    ctx.complete_if(solved, "Found the computation the tree leaves implicit.")


def predict_first_step(ctx: mk.Ctx) -> None:
    ctx.header("🥇", "Predict the First IR Step", "Predict what the compiler must write first for `print(2);` - then let the engine lower it.")
    p = ctx.prog("lit")
    ui.show_source(p.source)
    first = p.unit.instructions[0]
    items = [ui.PItem("The FIRST instruction emitted has kind:", ir.KINDS, first.kind),
             ui.PItem("Its destination temporary is:", ("t0", "t1", "t2", "t3"), first.dest.name),
             ui.PItem("`print(2);` lowers to how many instructions?", mk.numeric_options(len(p.unit)), str(len(p.unit)))]
    solved = ui.prediction_task(ctx.inst, "first", items, reveal=lambda: ui.show_ir(p.unit, "ForgeIR from the real lowering engine"))
    ctx.complete_if(solved, "Predicted the first step and reconciled with the engine.")


def facts_vs_decisions(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Facts vs Decisions", "Some statements were settled BEFORE lowering (Arc 7/8 established them). Others are choices lowering makes now. Classify each.")
    p = ctx.prog("shadow")
    ui.show_source(p.source)
    v, unit = p.view, p.unit
    uses = [n for n, vn in v.nodes if vn.kind == "Identifier"]
    read_inner = next(i for i in unit.instructions if i.kind == ir.READ and i.a.sid == v.symbol_of(uses[0]).sid)
    rows = [
        (f"the `x` on line 4 refers to symbol {v.symbol_of(uses[0]).sid}", FACT),
        (f"the `x` on line 6 refers to symbol {v.symbol_of(uses[1]).sid}", FACT),
        (f"emit `{read_inner.text()}`", DECISION),
        (f"the two names `x` are different symbols ({v.symbols[0].sid} and {v.symbols[1].sid})", FACT),
        (f"a fresh temporary {read_inner.dest.name} will receive the value that is read", DECISION),
        ("the expression `x` has type int", FACT),
    ]
    items = [ui.Item(t[0].upper() + t[1:], (FACT, DECISION), c, "A fact is something the semantic handoff already established (binding, type, identity). A decision is a choice about HOW to make the program explicit: which instruction, which temporary, which label.") for t, c in rows]
    solved = ui.choice_task(ctx.inst, "fd", items)
    ctx.complete_if(solved, "Separated established meaning from lowering choices.")


def instruction_anatomy(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Instruction Anatomy", "A ForgeIR instruction is structured: a kind, a destination, operands, sometimes an operator, symbol or label. Take real instructions apart.")
    bin_p, read_p, if_p = ctx.prog("prec"), ctx.prog("read_print"), ctx.prog("if_else")
    b = bin_p.unit.instructions[3]
    r = read_p.unit.instructions[2]
    c = next(i for i in if_p.unit.instructions if i.kind == ir.CJUMP)
    st.code(chr(10).join([b.text(), r.text(), c.text()]), language=None)
    opts4 = tuple(dict.fromkeys([b.dest.name, b.a.name, b.b.name, b.op]))
    items = [
        ui.Item(f"In `{b.text()}` the DESTINATION is:", opts4, b.dest.name, "The destination is where the result goes: it is the first temporary written, and nothing earlier in the instruction consumes it."),
        ui.Item(f"In `{b.text()}` the OPERATOR is:", opts4, b.op, "The operator is the one item that is not a temporary."),
        ui.Item(f"Which items in `{b.text()}` are OPERANDS (values consumed)?", opts4, tuple(sorted((b.a.name, b.b.name))), "Operands are the temporaries read to compute the result: neither the destination nor the operator.", multi=True),
        ui.Item(f"In `{r.text()}`, what kind of operand is `{r.a.text()}`?", ("temporary", "symbol", "literal", "label"), "symbol", "A name that starts with S_ is a semantic symbol (a declared variable's identity), not a temporary."),
        ui.Item(f"In `{c.text()}`, what kind of operand is `{c.b.text()}`?", ("temporary", "symbol", "literal", "label"), "label", "Jump and branch instructions name positions in the program: labels."),
    ]
    solved = ui.choice_task(ctx.inst, "anat", items)
    ctx.complete_if(solved, "Identified destination, operands, operator, symbol and label.")


def assemble_one(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "Assemble One Instruction", "Build the instruction that puts the literal of `print(2);` into its first temporary. Choose the kind first, then each field.")
    ui.show_source(F.source_of("lit"))
    solved = mk.builder(ctx, "one", "lit", 0)
    ctx.complete_if(solved, "Built a valid CONST instruction field by field.")
    mk.explore(ctx, "the instruction inspector", V.instruction_inspector, ctx.prog("lit"), index=0)


def lower_print_literal(ctx: mk.Ctx) -> None:
    ctx.header("🖨️", "Lower print(2)", "Lower the whole statement: first the value, then the effect. Append instructions in the order the compiler emits them.")
    ui.show_source(F.source_of("lit"))
    solved = mk.sequence(ctx, "seq", "lit")
    ctx.complete_if(solved, "Lowered print(2) into explicit steps.")


def lower_print_sum(ctx: mk.Ctx) -> None:
    ctx.header("➕", "Lower print(2 + 3)", "Now there are three values to produce: two literals and their sum, then the print.")
    ui.show_source(F.source_of("sum"))
    solved = mk.sequence(ctx, "seq", "sum")
    ctx.complete_if(solved, "Lowered print(2 + 3): literals, operation, effect.")
    mk.explore(ctx, "the expression lowering tree", V.expression_lowering_tree, ctx.prog("sum"))


def find_missing_op(ctx: mk.Ctx) -> None:
    ctx.header("🕳️", "Find the Missing Operation", "This lowering of `print(2 + 3);` lost an instruction. Read the validator's evidence and diagnose.")
    p = ctx.prog("sum")
    broken = mk.seeded("sum", faults.Fault(faults.MISSING_INSTRUCTION, 1))
    ui.show_ir(broken, "The damaged ForgeIR")
    rep = va.validate(broken)
    for i in rep.issues[:2]:
        st.caption(f"[evidence] {i.message}")
    undefined = next(i for i in rep.issues if i.code == "UNDEFINED_TEMP")
    tname = undefined.message.split("consumes ")[1].split(",")[0]
    missing = p.unit.instructions[1]
    cands = tuple(dict.fromkeys([missing.text(), "CONST t1, 2", "CONST t2, 3", "READ t1, S_1"]))
    items = [ui.Item("Which temporary is consumed but never defined?", tuple(sorted({"t0", "t1", "t2"})), tname, "Compare every temporary an instruction consumes with the temporaries some instruction defines."),
             ui.Item("Which instruction is missing?", tuple(sorted(cands)), missing.text(), "The missing instruction must define the undefined temporary with the value the source construct requires.")]
    solved = ui.choice_task(ctx.inst, "miss", items)
    ctx.complete_if(solved, "Diagnosed a missing operation from the validator's evidence.")


def semantic_gate(ctx: mk.Ctx) -> None:
    ctx.header("🚧", "The Semantic Gate", "Lowering proceeds only from a program whose meaning was established. Predict, for each source, whether the engine lowers it.")
    sources = [("a valid program", F.source_of("sum")), ("an undeclared name", F.INVALID_SOURCES["undeclared"]), ("a type error", F.INVALID_SOURCES["type_mismatch"])]
    for title, s in sources:
        ui.show_source(s, title.upper())
    items = [ui.PItem(f"{title.capitalize()}: lowering status", ("LOWERED", "BLOCKED"), P.build_program(s).lowering.status) for title, s in sources]
    solved = ui.prediction_task(ctx.inst, "gate", items, reveal=lambda: [st.caption(f"{t}: {'; '.join(P.build_program(s).view.reasons) or 'meaning established'}") for t, s in sources])
    ctx.complete_if(solved, "Saw that invalid meaning blocks lowering.")


def attach_provenance(ctx: mk.Ctx) -> None:
    ctx.header("🧷", "Attach Source Provenance", "Every generated instruction remembers which AST node produced it. Map each instruction back to its node.")
    p = ctx.prog("sum")
    ui.show_source(p.source)
    nodes = [n for n, vn in p.view.nodes if vn.kind not in ("Program", "StmtList")]
    opts = tuple(f"{n}  {p.view.node(n).kind}  `{p.view.text_of(n)}`" for n in nodes)
    items = []
    for n, i in enumerate(p.unit.instructions):
        nid = i.prov.source_node_id
        items.append(ui.Item(f"Instruction {n} `{i.text()}` was produced by:", opts, f"{nid}  {p.view.node(nid).kind}  `{p.view.text_of(nid)}`",
                             "Ask which source construct this instruction carries out: a literal is lowered by its own node, an operation by the operator node, an effect by the statement node."))
    solved = ui.choice_task(ctx.inst, "prov", items)
    ctx.complete_if(solved, "Mapped instructions back to the syntax they came from.")
    mk.explore(ctx, "the pipeline lens", V.pipeline_lens, p)


def lowering_invariant(ctx: mk.Ctx) -> None:
    ctx.header("📐", "State the Lowering Invariant", "Decide what lowering is FOR - and what it must never do.")
    items = [
        ui.Item("Which statement is the lowering invariant?", ("IR makes hidden computation explicit without changing established meaning", "IR makes programs shorter", "IR replaces the AST because it is faster", "IR repairs semantic errors it discovers"),
                "IR makes hidden computation explicit without changing established meaning", "Lowering is a change of REPRESENTATION. What the program means - its output and the final value of every variable - must stay exactly as it was."),
        ui.Item("If lowering changed what a program prints, lowering was:", ("incorrect", "an optimization", "acceptable if the IR got shorter"), "incorrect", "Meaning is fixed before lowering starts; representation may change, meaning may not."),
        ui.Item("Is ForgeIR an optimized representation?", ("Yes - it removes redundant work", "No - it makes the work explicit, it does not reduce it"), "No - it makes the work explicit, it does not reduce it", "Making explicit and making faster are different jobs; optimization is a separate, later concern."),
        ui.Item("Which question is NOT answered by ForgeIR yet?", ("What steps must happen, in what order?", "Where do temporaries and variables physically live at run time?", "Which symbol does each operand refer to?"),
                "Where do temporaries and variables physically live at run time?", "ForgeIR names values and symbols abstractly. Where they live is a runtime question for a later stage."),
    ]
    solved = ui.choice_task(ctx.inst, "inv", items)
    ctx.complete_if(solved, "Stated the lowering invariant and its limits.")
    mk.save_to_forge(ctx, version=True, principles=(("IR_EXPLICIT", "IR makes hidden computation explicit without changing established meaning."),
                                                     ("IR_NOT_OPTIMIZED", "Making computation explicit is not optimizing it; ForgeIR is a target-neutral representation.")))


MODES = {
    "source_vs_ast": source_vs_ast, "hidden_computation": hidden_computation, "predict_first_step": predict_first_step, "facts_vs_decisions": facts_vs_decisions,
    "instruction_anatomy": instruction_anatomy, "assemble_one": assemble_one, "lower_print_literal": lower_print_literal, "lower_print_sum": lower_print_sum,
    "find_missing_op": find_missing_op, "semantic_gate": semantic_gate, "attach_provenance": attach_provenance, "lowering_invariant": lowering_invariant,
}
render, is_complete = mk.component(NAMESPACE, MODES)
