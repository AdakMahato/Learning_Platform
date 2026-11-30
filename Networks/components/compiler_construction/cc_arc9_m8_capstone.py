"""Mission 9.8 "The IR Review": the constructive capstone.

The learner BUILDS the IR of one integrated program piece by piece (stages 5-8), ASSEMBLES the pieces (stage 9), and then the real block
builder, CFG builder, validator, interpreter and source comparison run on the learner's own unit (stages 10-12). Nothing downstream of
stage 9 is a pre-generated answer: leaders, blocks, edges and the verdict are all derived from the unit the learner assembled.

Stage modes (config["mode"]):

    inspect_handoff 9.8.1   inventory 9.8.2        lowering_plan 9.8.3    temp_ledger 9.8.4
    build_declarations 9.8.5   build_uses 9.8.6    build_condition 9.8.7  build_control 9.8.8
    assemble 9.8.9          find_leaders 9.8.10    build_cfg 9.8.11       review_and_file 9.8.12
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

import streamlit as st

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_equivalence as eqv
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_ir_visuals as V
from components.compiler_construction import cc_arc9_mission_kit as mk
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_queries as Q
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction import cc_arc9_validator as va
from components.compiler_construction import cc_forge_state as forge

NAMESPACE = "cc_arc9_m8"
FIXTURE = "capstone"

# segments of the canonical lowering, as (key, title, instruction indices, stage that builds it)
SEGMENTS = (
    ("A", "Declarations of `limit` and `inner`", (0, 1, 2, 3), 5),
    ("D1", "Declaration of `ok`", (4, 5, 6, 7, 8, 9), 7),
    ("D2", "Value of the condition `ok || limit == 12`", (10, 11, 12, 13, 14), 7),
    ("CJ", "Conditional branch", (15,), 8),
    ("LT", "Label: then-region", (16,), 8),
    ("B1", "Then-region body: `print(inner + limit);`", (17, 18, 19, 20), 6),
    ("JE", "Jump over the else-region", (21,), 8),
    ("LE", "Label: else-region", (22,), 8),
    ("B2", "Else-region body: `print(limit - inner);`", (23, 24, 25, 26), 6),
    ("LN", "Label: end of the `if`", (27,), 8),
)
CONTROL_KEYS = ("CJ", "LT", "JE", "LE", "LN")


def _canon() -> P.IRProgram:
    return P.build_program(F.source_of(FIXTURE))


def _seg_instrs(key: str) -> list[ir.Instr]:
    idx = next(ix for k, _, ix, _ in SEGMENTS if k == key)
    return [_canon().unit.instructions[n] for n in idx]


# ------------------------------------------------------------------------------------------------ learner evidence
def _task_state(ctx: mk.Ctx, stage: int, name: str) -> dict:
    return ui.state(ctx.stage_inst(stage)).get(name, {})


def _built(ctx: mk.Ctx, key: str) -> list[ir.Instr] | None:
    """The instructions the learner built for one segment (only if that task was SOLVED), else None."""
    if key in CONTROL_KEYS:
        s = _task_state(ctx, 8, "E")
        if not s.get("solved"):
            return None
        seq = list(s["seq"])
        if key == "CJ":
            return [x for x in seq if x.kind == ir.CJUMP][:1] or None
        if key == "JE":
            return [x for x in seq if x.kind == ir.JUMP][:1] or None
        labels = [x for x in seq if x.kind == ir.LABEL]
        return [labels[{"LT": 0, "LE": 1, "LN": 2}[key]]] if len(labels) == 3 else None
    stage = next(st_ for k, _, _, st_ in SEGMENTS if k == key)
    s = _task_state(ctx, stage, key)
    return list(s["seq"]) if s.get("solved") else None


def _learner_unit(ctx: mk.Ctx) -> ir.IRUnit | None:
    """The learner's unit: their own solved segments, in the order THEY arranged them at stage 9 (only if that arrangement was solved)."""
    arr = _task_state(ctx, 9, "arr")
    if not arr.get("solved"):
        return None
    canon = _canon().unit
    out = _assemble(ctx, arr["order"])
    if out is None:
        return None
    # provenance is structural metadata the ENGINE attaches (never part of what the learner builds): each instruction receives the provenance of the
    # instruction it STRUCTURALLY matches, so renamed temporaries and reordered independent instructions keep correct provenance
    matched = eqv.match_provenance(out, canon)
    return ir.IRUnit(tuple(matched if matched is not None else out), canon.symbols)


def _assemble(ctx: mk.Ctx, order: list[str]) -> list[ir.Instr] | None:
    """The learner's pieces concatenated in the given order (None if a piece is missing)."""
    out: list[ir.Instr] = []
    for key in order:
        seg = _built(ctx, key)
        if seg is None:
            return None
        out += seg
    return out


def _need(ctx: mk.Ctx, stages: tuple[int, ...]) -> bool:
    missing = [k for k in stages if not ui.state(ctx.stage_inst(k)) or not any(v.get("solved") for v in ui.state(ctx.stage_inst(k)).values() if isinstance(v, dict))]
    if missing:
        st.info(f"Complete stage(s) {', '.join(f'9.8.{k}' for k in missing)} first - this stage works on the IR you built there.")
        return False
    return True


# ------------------------------------------------------------------------------------------------ stages 1-4: understand before building
def inspect_handoff(ctx: mk.Ctx) -> None:
    ctx.header("📥", "Inspect the Semantic Handoff", "Lowering starts from a program whose meaning is already established by Arcs 7 and 8. Read what the handoff provides for this program.")
    p = _canon()
    ui.show_source(p.source)
    st.code(chr(10).join(f"{r['Stage']}: {r['Result']}" for r in Q.pipeline_rows(p)[:2]), language=None)
    items = [ui.Item("How many distinct symbols does the handoff provide?", mk.numeric_options(len(p.view.symbols)), str(len(p.view.symbols)), "Every declaration introduces one symbol, even when spellings repeat."),
             ui.Item("What is the status of the handoff for this program?", ("READY", "BLOCKED_SEMANTICS", "BLOCKED_SYNTAX"), "READY", "The program is valid, so lowering may begin."),
             ui.Item("Who decides that `limit` inside the block means the OUTER `limit`?", ("the semantic handoff (scope resolution)", "the lowering engine", "the interpreter"), "the semantic handoff (scope resolution)",
                     "Meaning was established before lowering. Lowering consumes the binding; it never re-derives it."),
             ui.Item("What will each identifier use lower to?", ("a READ of its symbol into a fresh temporary", "a CONST of its value", "a WRITE"), "a READ of its symbol into a fresh temporary", "A use reads the symbol; the value is not known statically.")]
    solved = ui.choice_task(ctx.inst, "hand", items)
    ctx.complete_if(solved, "Inspected the handoff the lowering will consume.")


def inventory(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Inventory the Constructs", "List what the lowering must handle. Count from the source and the syntax tree shown.")
    p = _canon()
    ui.show_source(p.source)
    c = Counter(vn.kind for _, vn in p.view.nodes)
    items = [ui.Item("Declarations:", mk.numeric_options(c["Declaration"]), str(c["Declaration"]), "Count the `int` / `bool` declarations, including the one inside the block."),
             ui.Item("`print` statements:", mk.numeric_options(c["Print"]), str(c["Print"]), "One in each branch."),
             ui.Item("Binary operations (every operator application):", mk.numeric_options(c["Binary"]), str(c["Binary"]), "Count `*`, `<`, `||`, `==`, `+`, `-`."),
             ui.Item("Integer literals:", mk.numeric_options(c["IntegerLiteral"]), str(c["IntegerLiteral"]), "12, 5, 2 and the 12 in the condition."),
             ui.Item("Identifier uses (reads of a name):", mk.numeric_options(c["Identifier"]), str(c["Identifier"]), "Every occurrence of a name that is NOT being declared."),
             ui.Item("Conditionals:", mk.numeric_options(c["If"]), str(c["If"]), "One `if` with an `else`.")]
    solved = ui.choice_task(ctx.inst, "inv", items)
    ctx.complete_if(solved, "Inventoried the constructs to lower.")


def lowering_plan(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Plan the Lowering Order", "Put the parts of the program in the order the lowering engine emits their instructions.")
    ui.show_source(F.source_of(FIXTURE))
    items = [(k, t) for k, t, _, _ in SEGMENTS]
    solved = ui.arrange_task(ctx.inst, "plan", items, [k for k, *_ in SEGMENTS])
    ctx.complete_if(solved, "Planned the order in which the parts lower.")


def temp_ledger(ctx: mk.Ctx) -> None:
    ctx.header("🧾", "Predict the Temporary Ledger", "Temporaries are numbered in the order values are produced, across the whole unit. Predict the numbering before you build.")
    ui.show_source(F.source_of(FIXTURE))
    p = _canon()
    u = p.unit
    last = [i.dest.name for i in u.instructions if i.dest is not None][-1]
    cond = next(n for n, i in enumerate(u.instructions) if i.kind == ir.CJUMP)
    cond_t = u.instructions[cond].a.name
    then_first = next(i.dest.name for i in u.instructions[17:] if i.dest is not None)
    else_first = next(i.dest.name for i in u.instructions[23:] if i.dest is not None)
    total = len({i.dest.name for i in u.instructions if i.dest is not None})
    ts = tuple(f"t{k}" for k in range(0, 20))
    items = [ui.Item("How many temporaries does the whole unit define?", mk.numeric_options(total), str(total), "Each computed value gets one fresh temporary; count the values: literals, reads and operations."),
             ui.Item("Which temporary holds the value of the whole condition (the CJUMP's operand)?", tuple(ts[:14]), cond_t, "The condition is the LAST value computed before the branch."),
             ui.Item("First temporary defined in the then-region:", tuple(ts[8:16]), then_first, "Numbering continues from the condition - nothing resets at a label."),
             ui.Item("First temporary defined in the else-region:", tuple(ts[8:18]), else_first, "The else-region continues after the then-region: the counter is global to the unit, not per region."),
             ui.Item("Last temporary defined:", tuple(ts[10:20]), last, "Add the else-region's values to the then-region's.")]
    solved = ui.choice_task(ctx.inst, "ledger", items)
    ctx.complete_if(solved, "Predicted the temporary numbering of the whole unit.")


# ------------------------------------------------------------------------------------------------ stages 5-8: build the pieces
def _piece(ctx: mk.Ctx, name: str, key: str, title: str) -> bool:
    expected = _seg_instrs(key)
    opts = ui.options_for(_canon().unit)
    st.markdown(f"**Build: {title}**")
    return ui.sequence_builder_task(ctx.inst, name, expected, opts, title=f"Your instructions for {key}", mode="equivalent")


def build_declarations(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "Build the Declarations", "Declarations come first, in source order. Build the IR of the two declarations that precede the block's conditional.")
    ui.show_source(F.source_of(FIXTURE))
    solved = _piece(ctx, "A", "A", "`int limit = 12;` then `int inner = 5;`")
    ctx.complete_if(solved, "Built the declarations.")


def build_uses(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Build the Two Branch Bodies", "Each `print` reads its identifiers by SYMBOL. Note which `limit` and `inner` each body refers to. Temporaries continue the unit-wide numbering.")
    ui.show_source(F.source_of(FIXTURE))
    a = _piece(ctx, "B1", "B1", "`print(inner + limit);`")
    b = _piece(ctx, "B2", "B2", "`print(limit - inner);`")
    ctx.complete_if(a and b, "Built both branch bodies.")


def build_condition(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Build the Comparison and the Condition", "First `bool ok = inner * 2 < limit;`, then the condition value `ok || limit == 12` (value-producing: no short-circuit).")
    ui.show_source(F.source_of(FIXTURE))
    a = _piece(ctx, "D1", "D1", "`bool ok = inner * 2 < limit;`")
    b = _piece(ctx, "D2", "D2", "the value of `ok || limit == 12`")
    ctx.complete_if(a and b, "Built the declaration of `ok` and the condition value.")


def build_control(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Build the Control Skeleton", "Build ONLY the control instructions, in the order they appear in the final unit: the branch, the then-label, the jump over else, the else-label, the end label. Labels are named `L_then0`, `L_else0`, `L_end0`.")
    ui.show_source(F.source_of(FIXTURE))
    canon = _canon().unit
    expected = [canon.instructions[n] for n in (15, 16, 21, 22, 27)]
    opts = ui.options_for(canon)
    solved = ui.sequence_builder_task(ctx.inst, "E", expected, opts, title="Your control instructions", mode="equivalent")
    ctx.complete_if(solved, "Built the control skeleton.")


# ------------------------------------------------------------------------------------------------ stage 9: assemble
def assemble(ctx: mk.Ctx) -> None:
    ctx.header("🧰", "Assemble the Unit", "You built ten pieces. Arrange them into the unit, in execution order: declarations, condition, branch, then-region, join jump, else-region, end label.")
    ui.show_source(F.source_of(FIXTURE))
    if not _need(ctx, (5, 6, 7, 8)):
        return
    if any(_built(ctx, k) is None for k, *_ in SEGMENTS):
        st.info("One of your earlier pieces is not solved yet - return to stages 9.8.5-9.8.8.")
        return
    items = [(k, f"{t} - {len(_built(ctx, k))} instruction(s)") for k, t, _, _ in SEGMENTS]
    canon = _canon().unit
    st.caption("Contract - VALID REPRESENTATION: any order of your pieces whose assembled unit is a valid equivalent of the program is accepted (control structure and dependencies decide).")
    solved = ui.arrange_task(ctx.inst, "arr", items, [k for k, *_ in SEGMENTS],
                             accept=lambda order: len(order) == len(SEGMENTS) and (lambda u: u is not None and eqv.valid_equivalent(u, canon))(_assemble(ctx, order)))
    if solved:
        unit = _learner_unit(ctx)
        if unit is not None:
            ui.show_ir(unit, f"YOUR assembled ForgeIR ({len(unit)} instructions)")
            rep = va.validate(unit)
            st.caption(f"Validator on your unit: **{rep.status}** ({len(rep.issues)} issue(s)).")
    ctx.complete_if(solved, "Assembled your own pieces into one unit.")


# ------------------------------------------------------------------------------------------------ stages 10-11: derived structure of the learner's unit
def find_leaders(ctx: mk.Ctx) -> None:
    ctx.header("🚩", "Find the Leaders of YOUR Unit", "Choose the leaders of the unit you assembled. The blocks your choice produces are derived and checked against the real block builder.")
    if not _need(ctx, (9,)):
        return
    unit = _learner_unit(ctx)
    if unit is None:
        st.info("Assemble the unit correctly at stage 9.8.9 first.")
        return
    solved = ui.leaders_task(ctx.inst, "lead", unit, frozenset(cfgm.find_leaders(unit)))
    ctx.complete_if(solved, "Found the leaders of your own unit.")


def build_cfg(ctx: mk.Ctx) -> None:
    ctx.header("🕸️", "Build the CFG of YOUR Unit", "Connect the blocks of the unit you assembled. Every edge must be justified by how its block ends.")
    if not _need(ctx, (9,)):
        return
    unit = _learner_unit(ctx)
    if unit is None:
        st.info("Assemble the unit correctly at stage 9.8.9 first.")
        return
    cfg = cfgm.build_cfg(unit)
    st.code(chr(10).join(f"{b.id}: instructions {b.start}–{b.end - 1}" for b in cfg.blocks), language=None)
    solved = ui.cfg_edges_task(ctx.inst, "edges", [b.id for b in cfg.blocks], cfg.edge_set(), unit=unit, blocks=cfg.blocks)
    ctx.complete_if(solved, "Built the CFG of your own unit.")


# ------------------------------------------------------------------------------------------------ stage 12: verify, repair, file
def _evidence(ctx: mk.Ctx) -> dict:
    return {"stages": {k: any(v.get("solved") for v in ui.state(ctx.stage_inst(k)).values() if isinstance(v, dict)) for k in range(1, 12)}}


def review_and_file(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Verify, Repair and File the Review", "Run the whole pipeline on the unit YOU built, repair one seeded fault in it, then file the IR contract.")
    ev = _evidence(ctx)
    missing = [k for k, ok in ev["stages"].items() if not ok]
    if missing:
        st.info(f"Complete stage(s) {', '.join(f'9.8.{k}' for k in missing)} first - this review is built from your own work in them.")
        return
    unit = _learner_unit(ctx)
    if unit is None:
        st.info("Assemble the unit correctly at stage 9.8.9 first.")
        return
    src = F.source_of(FIXTURE)
    mine = P.build_program(src, unit)
    st.markdown("**The pipeline on YOUR unit**")
    st.code(chr(10).join(f"{'✓' if ok else '✗'} {n}" for n, ok in mine.ladder) + chr(10) + f"status: {mine.status}", language=None)
    items = [ui.Item("Status of the pipeline on your unit:", (P.LADDER[-1], P.LADDER[3], P.STATUS_INVALID), mine.status, "Read the ladder above: the status is the highest rung reached."),
             ui.Item("Output your IR prints when executed:", tuple(dict.fromkeys((" | ".join(mine.execution.output_text()), "24", "7", "5 | 7"))), " | ".join(mine.execution.output_text()), "Read the interpreter's output."),
             ui.Item("Does that agree with the source-level reference?", ("Yes", "No"), "Yes" if mine.reconciliation and mine.reconciliation.match else "No", "Read the comparison: ordered output and final symbol values."),
             ui.Item("Does this agreement prove the lowering is correct for every program?", ("Yes", "No - it is evidence about this program only"), "No - it is evidence about this program only",
                     "One program's agreement is verification of that program. Correctness for all programs needs argument beyond a single run.")]
    solved = ui.choice_task(ctx.inst, "final", items, check_label="Submit the review")
    if not solved:
        return
    st.markdown("**Repair**: a colleague introduced one fault into your unit. Diagnose it and repair it.")
    f = next(x for x in faults.enumerate_faults(unit) if x.kind == faults.WRONG_SYMBOL and x.index == 17)
    broken = faults.inject(unit, f)
    repaired, _ = ui.ir_repair_task(ctx.inst, "fix", src, broken, 17, va.INVARIANTS["PROVENANCE_MISMATCH"], ui.options_for(unit, extra_temps=2))
    if repaired:
        log = ui.state(ctx.inst)["fix"]["log"]
        verified = any(r["verified"] for r in log)
        if st.button("File the IR review in the Compiler Forge", key=ctx.key("file")):
            forge.set_ir_version(ir.IR_VERSION, list(ir.KINDS))
            forge.set_ir_policies(lowering_policy="one authoritative rule table (closed): one handler per syntax-node kind; consumes the Arc 8 semantic handoff",
                                  temporary_policy="fresh, deterministic, instance-scoped temporaries t0, t1, ...; one per computed value; never reused; no global counter",
                                  label_policy="L_then<n>, L_else<n>, L_end<n>; n counts `if` statements in pre-order; instance-scoped",
                                  symbol_operand_policy="operands name semantic symbol ids (S_<declaration node>); spelling never identifies a symbol; storage stays abstract",
                                  control_flow_policy="if -> CJUMP then/else labels, JUMP to end after the then-region; conditions evaluate as values (no short-circuit)",
                                  cfg_conventions="leaders: first instruction, every label, every instruction after a jump/branch; edges: jump, true, false, fall; reachability from the entry block")
            for pid, text in (("IR_MAKES_EXPLICIT", "IR makes hidden computation explicit without changing established meaning."),
                              ("VERIFY_LADDER", "Verification is a ladder - present, valid, CFG-valid, executed, reconciled - and each rung claims only what it checked.")):
                forge.add_ir_principle(pid, text)
            forge.add_ir_verified_example("capstone_ir_review", src, P.compact_summary(mine))
            forge.set_last_ir_program({"case_id": FIXTURE, "fingerprint": mine.fingerprint, "instructions": len(unit), "blocks": len(mine.cfg.blocks), "status": mine.status, "learner_built": True})
            forge.set_ir_capstone_evidence({"case_id": FIXTURE, "learner_built_instructions": len(unit), "blocks": len(mine.cfg.blocks), "edges": len(mine.cfg.edges),
                                            "repair_steps": len(log), "repair_verified": verified, "status": mine.status})
            forge.record_incident_keyed(
                "cc9_capstone_review", "IR Review",
                initial_assumption="If the IR prints the right answer, the IR is right.",
                observed_evidence=f"Your {len(unit)}-instruction unit reached {mine.status}; {len(mine.cfg.blocks)} blocks and {len(mine.cfg.edges)} edges were derived from it. A seeded wrong-symbol fault was repaired in {len(log)} edit(s) (verified: {verified}).",
                diagnosis="Correct IR needs every operand to name the right symbol or temporary; the validator, the CFG invariants and the source comparison each check a different part.",
                learning_takeaway="Build IR from rules, derive blocks and the CFG from it, verify it on every rung, and repair by editing one instruction and re-running everything.",
                details={"category": "CAPSTONE_IR_REVIEW", "case_id": FIXTURE, "status": mine.status, "repair_verified": verified})
            forge.set_ir_status("ir_ready")
            forge.set_arc_status("Arc 9 complete")
            ui.state(ctx.inst)["filed"] = True
        if ui.state(ctx.inst).get("filed"):
            ui.forge_status_panel()
            ui.mark_done(ctx.inst, NAMESPACE)
    ui.done_caption(ctx.inst, NAMESPACE, "Filed the IR review: contract, verified example and a canonical incident are now in the Compiler Forge.")


MODES = {
    "inspect_handoff": inspect_handoff, "inventory": inventory, "lowering_plan": lowering_plan, "temp_ledger": temp_ledger,
    "build_declarations": build_declarations, "build_uses": build_uses, "build_condition": build_condition, "build_control": build_control,
    "assemble": assemble, "find_leaders": find_leaders, "build_cfg": build_cfg, "review_and_file": review_and_file,
}
render, is_complete = mk.component(NAMESPACE, MODES)
