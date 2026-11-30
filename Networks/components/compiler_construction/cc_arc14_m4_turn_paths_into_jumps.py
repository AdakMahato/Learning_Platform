"""Mission 14.4 "Turn Paths into Jumps": lowering control flow.

Stage modes (config["mode"]):

    a_branch_has_meaning 14.4.1    the_ir_diamond 14.4.2         choose_the_target_shape 14.4.3   labels_become_destinations 14.4.4
    lower_the_condition 14.4.5     the_false_path 14.4.6         nested_decisions 14.4.7          join_points_matter 14.4.8
    unreachable_code 14.4.9        pc_detective 14.4.10          broken_branch_lab 14.4.11        control_flow_review 14.4.12

The IR says "continue at T if the condition is true, at F if it is false". The target has one conditional instruction, BRZ ("jump when the register is ZERO"), and an unconditional JMP. The learner lowers a
decision to them, reads the program counter as a detective, and meets the two classic ways a branch goes wrong (the sense inverted, a destination mislabeled).
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc14_audit as AU
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_pipeline as PL
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V
from components.compiler_construction.cc_arc11_program import from_lines

NAMESPACE = "cc_arc14_m4"
YES, NO = mk.YES, mk.NO
F_NEXT = ["CONST t0, true", "CJUMP t0, T, F", "LABEL F", "CONST t2, 2", "PRINT t2", "JUMP E", "LABEL T", "CONST t1, 1", "PRINT t1", "LABEL E"]


def _two_paths(low: bool = False):
    return mk.art("a14_two_paths_low" if low else "a14_two_paths", optimize=False)


def _pcs_run(run: MC.Run) -> list[int]:
    return [e.pc for e in run.events]


def a_branch_has_meaning(ctx: mk.Ctx) -> None:
    ctx.header("🔱", "A Branch Has Meaning", "A decision in the source becomes a CJUMP in the IR: it names the condition and BOTH destinations. Read the CJUMP of this program and say what it requires of the target.")
    a = _two_paths()
    p = a.optimized
    k = next(i for i, x in enumerate(p.instructions) if x.kind == "CJUMP")
    x = p.instructions[k]
    ui.show_source(p.source)
    ui.show_ir(p, marks={k: "the decision"})
    out = a.equivalence.source.output
    items = [ui.Item("Which label does control reach when the condition is TRUE?", (x.b.name, x.c.name, "L_end0", "the next instruction"), x.b.name, "A CJUMP lists the true destination first."),
             ui.Item("Which label does control reach when the condition is FALSE?", (x.c.name, x.b.name, "L_end0", "the next instruction"), x.c.name, "The false destination is the second label."),
             ui.Item("The source says n = 6 and the condition is n > 4. What does the program print?", mk.output_choices_(out, "20", "6"), ", ".join(out), "The condition is true for 6, so the then-arm runs."),
             ui.Item("Does the target machine have an instruction that names two destinations? (hand-stated)", (NO, YES), mk.yes_no(False), "BRZ names one; the other outcome is the next instruction or a JMP."),
             ui.Item("What must the target do that the IR only SAYS?", ("send each outcome of the condition to its destination", "compute the condition twice", "print both arms", "rename the labels"), "send each outcome of the condition to its destination", "The IR states both destinations; the target has to arrange for each to happen.")]
    solved = ui.choice_task(ctx.inst, "cjump", items)
    ctx.complete_if(solved, "Read a CJUMP and what it requires of the target.")


def the_ir_diamond(ctx: mk.Ctx) -> None:
    ctx.header("💎", "The IR Diamond", "A decision with two arms and a join forms a diamond in the control-flow graph. Read its blocks and edges from the real graph.")
    a = _two_paths()
    p = a.optimized
    cfg = CG.cfg_of(p)
    ui.show_ir(p)
    st.dataframe([{"Block": b.id, "Instructions": f"{b.start}-{b.end - 1}", "Ends with": p.instructions[b.end - 1].text()} for b in cfg.blocks], hide_index=True, width="stretch")
    st.dataframe([{"From": e.src, "To": e.dst, "Kind": e.kind} for e in cfg.edges], hide_index=True, width="stretch")
    ids = tuple(b.id for b in cfg.blocks)
    succ = {b: frozenset(e.dst for e in cfg.edges if e.src == b) for b in ids}
    ok = ui.fact_table_task(ctx.inst, "succ", [(b, f"Blocks that follow {b}") for b in ids], ids, succ, principle="Read the edges table: a block's successors are the blocks its edges lead to.")
    if not ok:
        return
    preds = {b: [e.src for e in cfg.edges if e.dst == b] for b in ids}
    join = next(b for b in ids if len(preds[b]) > 1)
    items = [ui.Item("How many basic blocks does the diamond have?", mk.numeric_options(len(ids), 2, 3, 5), str(len(ids)), "Count the rows of the block table."),
             ui.Item("Which block is the join - the one two paths meet in?", ids, join, "The join has two incoming edges."),
             ui.Item("How many edges leave the decision block?", mk.numeric_options(len(succ[ids[0]]), 1, 3, 4), str(len(succ[ids[0]])), "One edge per outcome of the condition.")]
    solved = ui.choice_task(ctx.inst, "succ_q", items)
    ctx.complete_if(solved, "Read the blocks, edges and join of a diamond.")


def choose_the_target_shape(ctx: mk.Ctx) -> None:
    ctx.header("📐", "Choose the Target Shape", "The same decision can be lowered in two shapes. When the FALSE arm comes next in the listing, one shape needs a NOT and the other an extra JMP. Compare the two real listings.")
    p = from_lines(F_NEXT)
    gf = CG.generate(p, CG.BackendPolicy(branch_shape=CG.BRANCH_FALSE))
    gt = CG.generate(p, CG.BackendPolicy(branch_shape=CG.BRANCH_TRUE))
    ui.show_ir(p, "IR (the false arm F comes next)")
    ui.show_asm(gf.items, "Shape A: branch on false")
    ui.show_asm(gt.items, "Shape B: branch on true")
    nf, nt = len(mk.instrs(gf)), len(mk.instrs(gt))
    uses_not = lambda g: any(i.op == "NOT" for i in mk.instrs(g))            # noqa: E731
    pitems = [ui.PItem("How many instructions does Shape A have?", mk.numeric_options(nf, nt, nf + 2, nf - 2), str(nf)), ui.PItem("Which shape contains a NOT?", ("Shape A", "Shape B", "both", "neither"), "Shape A" if uses_not(gf) and not uses_not(gt) else "Shape B" if uses_not(gt) and not uses_not(gf) else "both" if uses_not(gt) else "neither"),
              ui.PItem("Do the two shapes print the same?", ("yes", "no"), "yes" if mk.out_text(MC.execute(list(gf.items))) == mk.out_text(MC.execute(list(gt.items))) else "no")]
    ok = ui.prediction_task(ctx.inst, "shape", pitems)
    if not ok:
        return
    items = [ui.Item("Is the choice of shape a matter of MEANING or of cost?", ("cost: both preserve the behavior", "meaning: one is wrong", "neither", "both"), "cost: both preserve the behavior", "Both shapes are observably equivalent to the IR."),
             ui.Item("BRZ jumps when its register is zero. To branch on TRUE with BRZ, what must be done first?", ("negate the condition with NOT", "add one to it", "print it", "store it"), "negate the condition with NOT", "NOT turns true into 0, which BRZ then jumps on."),
             ui.Item("Do the two shapes have the same number of instructions here?", (YES, NO), mk.yes_no(nf == nt), "Compare the two instruction counts: the NOT in one shape is balanced by the JMP the other needs.")]
    solved = ui.choice_task(ctx.inst, "shape_q", items)
    ctx.complete_if(solved, "Compared the two shapes of a lowered decision.")


def labels_become_destinations(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Labels Become Destinations", "In the listing a label names the position of the next instruction. A branch to a label is a branch to that position. Find the position each label names.")
    a = _two_paths()
    g = a.gen
    lm = g.asm().label_map()
    ui.show_asm(g.items, "ForgeASM")
    rows = [(n, f"the label {n}") for n in sorted(lm, key=lambda n: lm[n])]
    pos = tuple(str(v) for v in sorted(set(lm.values())) + [lm[max(lm, key=lambda n: lm[n])] + 2])
    truth = {(n, "pos"): str(lm[n]) for n in lm}
    ok = ui.grid_task(ctx.inst, "labels", rows, [("pos", "Names the instruction at position", tuple(dict.fromkeys(pos + ("0", "1"))))], truth, principle="A label's position is the number of instructions that come before it.")
    if not ok:
        return
    brz = next(i for i in mk.instrs(g) if i.op == "BRZ")
    items = [ui.Item("Which label does the BRZ jump to?", tuple(lm), brz.label, "Read the BRZ instruction's label."),
             ui.Item("Is a label an instruction the machine executes? (hand-stated)", (NO, YES), NO, "A label only names a position; the instruction count does not include it."),
             ui.Item("What position would the BRZ move the PC to?", mk.numeric_options(lm[brz.label], 0, 7, 20), str(lm[brz.label]), "That label's position from the table.")]
    solved = ui.choice_task(ctx.inst, "labels_q", items)
    ctx.complete_if(solved, "Turned labels into positions and branches into destinations.")


def lower_the_condition(ctx: mk.Ctx) -> None:
    ctx.header("🔢", "Lower the Condition", "The condition of a decision is computed like any other value: a comparison leaves 0 or 1 in a register, and BRZ reads that register. Predict the register's value for two different inputs.")
    hi, lo = _two_paths(), _two_paths(low=True)

    def at_brz(a):
        ev = next(e for e in a.run.events if e.text.startswith("BRZ"))
        return dict(ev.reads)[next(iter(dict(ev.reads)))], ev
    vh, eh = at_brz(hi)
    vl, el = at_brz(lo)
    ui.show_source(hi.baseline.source)
    pitems = [ui.PItem("With n = 6 (n > 4), what does the register BRZ reads hold?", ("0", "1"), str(vh)), ui.PItem("With n = 2, what does it hold?", ("0", "1"), str(vl)),
              ui.PItem("With n = 6, is the BRZ taken?", ("taken", "not taken"), eh.branch), ui.PItem("With n = 2, is the BRZ taken?", ("taken", "not taken"), el.branch)]
    ok = ui.prediction_task(ctx.inst, "cond", pitems, reveal=lambda: V.target_trace(ctx.inst, hi.run, selectable=False, name="t_hi"))
    if not ok:
        return
    items = [ui.Item("Which instruction produced the 0 or 1 that BRZ reads?", ("the comparison (CMPGT)", "the LI before it", "the STORE", "the PRINT"), "the comparison (CMPGT)", "n > 4 lowers to a CMPGT whose result is 0 or 1."),
             ui.Item("BRZ is taken when the register is...", ("0 (the condition was false)", "1 (the condition was true)", "negative", "never"), "0 (the condition was false)", "BRZ jumps on zero, and a false comparison is 0."),
             ui.Item("So BRZ jumps to the ... arm for a false condition (hand-stated)", ("else", "then", "join", "none"), "else", "The false destination is the else arm.")]
    solved = ui.choice_task(ctx.inst, "cond_q", items)
    ctx.complete_if(solved, "Followed a condition from a comparison to a branch.")


def the_false_path(ctx: mk.Ctx) -> None:
    ctx.header("🚫", "The False Path", "When the condition is false the program must skip the then-arm. Predict the false path of this run, then compare it with the true path.")
    lo = _two_paths(low=True)
    ui.show_source(lo.baseline.source)
    pcs = _pcs_run(lo.run)
    asm = lo.gen.asm()
    then_pc = asm.label_map()["L_then0"]
    else_pc = asm.label_map()["L_else0"]
    pitems = [ui.PItem("Does the then-arm's first instruction ever run?", ("yes", "no"), "yes" if then_pc in pcs else "no"), ui.PItem("Does the else-arm's first instruction run?", ("yes", "no"), "yes" if else_pc in pcs else "no"),
              ui.PItem("What does the program print?", ("10", "20", "6", "2"), ", ".join(lo.run.final.output_text()))]
    ok = ui.prediction_task(ctx.inst, "false", pitems, reveal=lambda: V.target_trace(ctx.inst, lo.run, selectable=False, name="t_lo"))
    if not ok:
        return
    items = [ui.Item("What did the BRZ do on this run?", ("jumped over the then-arm to the else-arm", "fell into the then-arm", "halted the machine", "faulted"), "jumped over the then-arm to the else-arm", "A false condition is 0, so the BRZ was taken."),
             ui.Item("How many instructions of the then-arm were executed?", mk.numeric_options(len([p for p in pcs if then_pc <= p < else_pc]), 0, 2, 4), str(len([p for p in pcs if then_pc <= p < else_pc])), "Count the trace rows whose PC lies inside the then-arm."),
             ui.Item("Does the equivalence check agree with the IR on this input?", (YES, NO), mk.yes_no(lo.equivalence.equivalent), "The faithful backend preserves the behavior on both paths.")]
    solved = ui.choice_task(ctx.inst, "false_q", items)
    ctx.complete_if(solved, "Followed the false path through a lowered decision.")


def nested_decisions(ctx: mk.Ctx) -> None:
    ctx.header("🪆", "Nested Decisions", "A decision inside a decision lowers to two BRZ instructions. For each one, decide whether it is taken on this run.")
    a = mk.art("a14_nested", optimize=False)
    ui.show_source(a.baseline.source)
    ui.show_asm(a.gen.items, "ForgeASM")
    V.control_flow_lowering_map(ctx.inst, a.gen, name="cflow")
    brz = [e for e in a.run.events if e.text.startswith("BRZ")]
    rows = [(str(k), f"the BRZ at position {e.pc}: `{e.text}`") for k, e in enumerate(brz)]
    truth = {(str(k), "br"): e.branch for k, e in enumerate(brz)}
    ok = ui.grid_task(ctx.inst, "nest", rows, [("br", "On this run it is", ("taken", "not taken"))], truth, principle="Each BRZ is taken only when the register it reads is 0; read the comparison before it (n > 2, then n > 4 for n = 5).")
    if not ok:
        return
    out = a.equivalence.source.output
    items = [ui.Item("How many BRZ instructions were executed?", mk.numeric_options(len(brz), 1, 3, 4), str(len(brz)), "Count the rows above."),
             ui.Item("What does the program print?", mk.output_choices_(out, "3", "5", "7"), ", ".join(out), "n = 5 passes both tests: x becomes 3 and y stays 2, so x + y is printed."),
             ui.Item("If the outer decision were false, would the inner BRZ run? (hand-stated)", (NO, YES), NO, "The inner decision is inside the then-arm; skipping the arm skips the test.")]
    solved = ui.choice_task(ctx.inst, "nest_q", items)
    ctx.complete_if(solved, "Lowered and followed nested decisions.")


def join_points_matter(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Join Points Matter", "Both arms end at the same place. Run the program with the then-arm and with the else-arm and find the instructions that run in BOTH runs.")
    hi, lo = _two_paths(), _two_paths(low=True)
    g = hi.gen
    hp, lp = set(_pcs_run(hi.run)), set(_pcs_run(lo.run))
    both = hp & lp
    pcs = {aid: pc for pc, aid in enumerate(g.instr_aids())}
    labels = {str(pcs[a]): f"{pcs[a]}: {g.items[a].text()}" for a in g.instr_aids()}
    ui.show_asm(g.items, "ForgeASM")
    ok = ui.fact_table_task(ctx.inst, "both", [("both", "Instructions that run whichever arm is taken")], tuple(labels), {"both": frozenset(str(p) for p in both)}, labels=labels,
                            principle="Run both inputs in your head: the instructions before the branch and after the join run either way; each arm's own instructions do not.")
    if not ok:
        return
    jl = g.asm().label_map()["L_end0"]
    items = [ui.Item("Which instruction is the first of the join (the place both arms reach)?", tuple(labels.values()), labels[str(jl)], "The label L_end0 names it."),
             ui.Item("Why must the then-arm end with a JMP to the join? (hand-stated)", ("otherwise it would fall into the else-arm", "to print its value", "to free a register", "to avoid a fault"), "otherwise it would fall into the else-arm", "The arms are laid out one after the other; the then-arm must jump over the else-arm."),
             ui.Item("How many instructions run in both runs?", mk.numeric_options(len(both), 4, 8, 12), str(len(both)), "Count the instructions you selected.")]
    solved = ui.choice_task(ctx.inst, "both_q", items)
    ctx.complete_if(solved, "Found the instructions both paths share and the join they meet in.")


def unreachable_code(ctx: mk.Ctx) -> None:
    ctx.header("👻", "Unreachable Code", "Some instructions can never run: nothing jumps to them and nothing falls into them. Find them by running the listing.")
    items_ = mk.parse("LI R0, 1", "JMP L", "LI R1, 99", "PRINT R1 ;int", "L:", "PRINT R0 ;int", "HALT")
    run = mk.run_of(items_)
    ran = {e.pc for e in run.events}
    ui.show_asm(items_, "Program")
    instr = [i for i in items_ if isinstance(i, ISA.Instr)]
    labels = {str(k): f"{k}: {i.text()}" for k, i in enumerate(instr)}
    never = frozenset(str(k) for k in range(len(instr)) if k not in ran)
    ok = ui.fact_table_task(ctx.inst, "dead", [("dead", "Instructions that NEVER execute")], tuple(labels), {"dead": never}, labels=labels, principle="Follow the program counter from position 0: a JMP skips what lies between it and its label.")
    if not ok:
        return
    items = [ui.Item("What does the program print?", mk.output_choices_(run.final.output_text(), "99", "1, 99"), ", ".join(run.final.output_text()), "Only the instructions the PC visits can print."),
             ui.Item("Does unreachable code change the observable behavior?", (NO, YES), NO, "It never runs, so it cannot affect output, state or faults."),
             ui.Item("Could a compiler remove it without changing behavior?", (YES, NO), YES, "Removing code that never runs preserves the behavior (proving it never runs is the analysis question of Arc 13).")]
    solved = ui.choice_task(ctx.inst, "dead_q", items)
    ctx.complete_if(solved, "Found code the program counter can never reach.")


def pc_detective(ctx: mk.Ctx) -> None:
    ctx.header("🕵️", "PC Detective", "Two runs of the same listing visited these positions, in order. From the program counter alone, work out which input each run had.")
    hi, lo = _two_paths(), _two_paths(low=True)
    seqs = {"Run X": _pcs_run(lo.run), "Run Y": _pcs_run(hi.run)}
    ui.show_asm(hi.gen.items, "ForgeASM")
    for k, v in seqs.items():
        st.markdown(f"**{k}** visited: `{' → '.join(map(str, v))}`")
    truth = {("X", "n"): "n = 2" if seqs["Run X"] == _pcs_run(lo.run) else "n = 6", ("Y", "n"): "n = 6"}
    ok = ui.grid_task(ctx.inst, "who", [("X", "Run X"), ("Y", "Run Y")], [("n", "The input was", ("n = 6", "n = 2"))], truth, principle="The then-arm starts at its label's position; a run that visits it took the true branch.")
    if not ok:
        return
    lm = hi.gen.asm().label_map()
    items = [ui.Item("Which run visited the else-arm's first instruction?", ("Run X", "Run Y", "both", "neither"), "Run X" if lm["L_else0"] in seqs["Run X"] else "Run Y", f"The else-arm starts at position {lm['L_else0']}."),
             ui.Item("Where did the two runs first differ?", mk.numeric_options(next(i for i, (a_, b_) in enumerate(zip(seqs['Run X'], seqs['Run Y'])) if a_ != b_), 0, 3, 9), str(next(i for i, (a_, b_) in enumerate(zip(seqs['Run X'], seqs['Run Y'])) if a_ != b_)), "Compare the two sequences position by position."),
             ui.Item("What instruction decided it?", ("the BRZ", "the first LI", "the PRINT", "the HALT"), "the BRZ", "The only conditional instruction is the BRZ.")]
    solved = ui.choice_task(ctx.inst, "who_q", items)
    ctx.complete_if(solved, "Recovered an input from the program counter's path.")


def broken_branch_lab(ctx: mk.Ctx) -> None:
    ctx.header("🔧", "Broken Branch Lab", "Two builds of the same decision were made by deliberately wrong generators. Run each against the IR and say what each does wrong, using the branch audit's evidence.")
    p = mk.prog("a14_two_paths_low")
    pols = {"Build 1": CG.BackendPolicy(defects=(CG.D_INVERT_BRANCH,)), "Build 2": CG.BackendPolicy(defects=(CG.D_WRONG_LABEL,))}
    arts = {k: PL.build(p, pol, optimize=False) for k, pol in pols.items()}
    ui.show_source(p.source)
    rows, truth = [], {}
    for k, a in arts.items():
        rows.append((k, f"{k}: prints {mk.out_text(a.run)}"))
        truth[(k, "v")] = "keeps the behavior" if a.equivalence.equivalent else "changes the behavior"
    ok = ui.grid_task(ctx.inst, "judge", rows, [("v", "Run against the IR, it", ("keeps the behavior", "changes the behavior"))], truth, principle="Compare each build's output with the IR's.")
    if not ok:
        return
    b1 = AU.branch_probe(arts["Build 1"].gen)
    bad = [r for r in b1.failed]
    items = [ui.Item("The branch audit of Build 1 reports a mismatch. How many of its rows fail?", mk.numeric_options(len(bad), 0, 1, 3), str(len(bad)), "Count the failing rows of the branch audit."),
             ui.Item("What is the first failing row's requirement and what does the build do?", tuple(dict.fromkeys([f"{bad[0].required}; the build: {bad[0].actual}", f"{bad[0].required}; the build: {bad[0].required}", "no requirement is violated", "every row fails"])), f"{bad[0].required}; the build: {bad[0].actual}", "Read the row: what the IR requires against where the target actually goes."),
             ui.Item("Does a build that prints the right answer on ONE input prove its branches are right? (hand-stated)", (NO, YES), NO, "A wrong branch can still give the right answer for an input that makes both arms agree, or hide behind the other path.")]
    solved = ui.choice_task(ctx.inst, "judge_q", items)
    ctx.complete_if(solved, "Judged two wrong branch lowerings and read the branch audit.")


def control_flow_review(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Control-Flow Review", "Review the contract for lowering control flow. Select every statement that is true.")
    stm = {"BRZ jumps when its register is zero": True, "a false condition is 0 and a true one is 1": True, "the join label is reached by every arm": True, "a JMP at the end of the then-arm keeps it from falling into the else-arm": True,
           "BRZ jumps when its register is nonzero": False, "instructions between a JMP and its label always run": False, "two shapes of a decision can both be correct": True, "a build that prints the right answer on one input is proven correct": False,
           "a label is an instruction the machine executes": False}
    truth = frozenset(k for k, v in stm.items() if v)
    ok = ui.fact_table_task(ctx.inst, "review", [("true", "True statements about lowering control flow")], tuple(stm), {"true": truth}, principle="Check each statement against what you ran in this mission.")
    if not ok:
        return
    items = [ui.Item("Which two things must be right for a lowered decision to be correct?", ("the sense of the branch and the destination of each outcome", "the number of registers and the length", "the names of the labels and the order of the opcodes", "the cost and the shape"), "the sense of the branch and the destination of each outcome", "Inverted sense or a wrong destination changes the behavior; shape and names do not."),
             ui.Item("How is a lowered decision checked?", ("by running both paths and comparing with the IR, and by the branch audit", "by reading it once", "by counting instructions", "by checking the labels' spelling"), "by running both paths and comparing with the IR, and by the branch audit", "Behavior on every path, and each outcome's destination.")]
    items.append(ui.Item("Transfer: the language gains a loop. What must its lowering preserve?", ("each outcome of the loop condition reaches its destination, and the jump back reaches the loop head", "the number of iterations printed", "the names of the labels", "the order of the registers"), "each outcome of the loop condition reaches its destination, and the jump back reaches the loop head", "A loop is a decision whose true arm ends with a jump back; the same two requirements apply."))
    solved = ui.choice_task(ctx.inst, "review_q", items)
    ctx.complete_if(solved, "Approved the control-flow lowering.")
    mk.save_to_forge(ctx, principles=(("BRANCH_SENSE_AND_DESTINATION", "A lowered decision is correct only when each outcome of the condition reaches the destination the IR names: BRZ jumps on zero (false), and the other outcome falls through or jumps."),),
                     model=True, verified=("cc14_control_flow", mk.prog("a14_two_paths"), CG.DEFAULT_POLICY))


MODES = {"a_branch_has_meaning": a_branch_has_meaning, "the_ir_diamond": the_ir_diamond, "choose_the_target_shape": choose_the_target_shape, "labels_become_destinations": labels_become_destinations,
         "lower_the_condition": lower_the_condition, "the_false_path": the_false_path, "nested_decisions": nested_decisions, "join_points_matter": join_points_matter, "unreachable_code": unreachable_code,
         "pc_detective": pc_detective, "broken_branch_lab": broken_branch_lab, "control_flow_review": control_flow_review}
render, is_complete = mk.component(NAMESPACE, MODES)
