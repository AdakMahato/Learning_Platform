"""Mission 14.1 "Meet ForgeCPU": what a target machine is, before any translation is attempted.

Stage modes (config["mode"]):

    missing_final_step 14.1.1        what_target_understands 14.1.2   inside_an_instruction 14.1.3     registers_or_memory 14.1.4
    meet_machine_state 14.1.5        assemble_tiny_program 14.1.6     step_the_target 14.1.7           what_makes_jump_different 14.1.8
    faults_have_shapes 14.1.9        target_cost 14.1.10              translate_before_you_code 14.1.11  forgecpu_readiness_review 14.1.12

High guidance. The learner sees what ForgeIR leaves unsaid, meets the machine that will run the translation (registers, memory, a program counter, a handful of instructions), operates it, writes a tiny program
for it, and learns how a branch, a fault and the cost of a listing look on it. ForgeCPU is a teaching architecture; the readiness review records the target the rest of the arc will translate to.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V

NAMESPACE = "cc_arc14_m1"
YES, NO = mk.YES, mk.NO
PID = "a14_sum"
ALL_OPS = tuple(ISA.OPCODES)


def _reads_set(op: str) -> frozenset[str]:
    return frozenset(o for o in ALL_OPS if ISA.ISA_TABLE[o]["reads"] == op)


def missing_final_step(ctx: mk.Ctx) -> None:
    ctx.header("🧱", "The Missing Final Step", "ForgeIR is a precise description of what a program means. It is not something a processor can run. Look at what this IR names, and at what it never says.")
    a = mk.art(PID, optimize=False)
    p = a.baseline
    ui.show_source(p.source)
    ui.show_ir(p)
    temps = sorted({i.dest.name for i in p.instructions if i.dest is not None})
    names_register = any(r in i.text() for i in p.instructions for r in ISA.REGISTERS)
    items = [ui.Item("How many different temporaries does this ForgeIR program name?", mk.numeric_options(len(temps), 1, 2, 3), str(len(temps)), "Count the distinct t-names on the left of CONST, READ and BIN."),
             ui.Item("How many registers does the target machine, ForgeCPU-1, have?", mk.numeric_options(ISA.NUM_REGISTERS, 2, 4, 8), str(ISA.NUM_REGISTERS), "The architecture map lists R0 up to R5."),
             ui.Item("Does any ForgeIR instruction say which register or memory cell holds a temporary?", (NO, YES), mk.yes_no(names_register), "Read the listing: the temporaries are names, not places."),
             ui.Item("What must a backend decide, for every value, that ForgeIR leaves open?", ("where the value lives and which target instruction computes each step", "what the value means", "whether the program is well typed", "which source line it came from"),
                     "where the value lives and which target instruction computes each step", "The meaning and the types are already settled; what is missing is a place and an instruction."),
             ui.Item("What must stay the same through the translation?", ("the observable behavior: status, output, final values and fault", "the number of instructions", "the names of the temporaries", "the order of the registers"),
                     "the observable behavior: status, output, final values and fault", "Everything else may change; the behavior is the contract.")]
    solved = ui.choice_task(ctx.inst, "gap", items)
    V.forgecpu_architecture_map(ctx.inst, name="arch_gap")
    ctx.complete_if(solved, "Saw what ForgeIR leaves open and what a backend must preserve.")


def what_target_understands(ctx: mk.Ctx) -> None:
    ctx.header("📖", "What Does the Target Understand?", "A target machine understands a fixed list of instructions - nothing else. Read the instruction table, then answer from it.")
    rows = [{"Opcode": o, "Form": r["form"], "Meaning": r["meaning"], "Reads": r["reads"], "Writes": r["writes"], "Faults": r["faults"]} for o, r in ISA.ISA_TABLE.items()]
    st.dataframe(rows, hide_index=True, width="stretch")
    truth = {"mem_write": frozenset(o for o in ALL_OPS if ISA.ISA_TABLE[o]["writes"] == "loc"), "mem_read": frozenset(o for o in ALL_OPS if ISA.ISA_TABLE[o]["reads"] == "loc"),
             "pc": frozenset(o for o in ALL_OPS if ISA.ISA_TABLE[o]["writes"] == "PC"), "div0": frozenset(o for o in ALL_OPS if "DIVIDE_BY_ZERO" in ISA.ISA_TABLE[o]["faults"]),
             "nosrc": frozenset(o for o in ALL_OPS if ISA.ISA_TABLE[o]["reads"] == "-")}
    ok = ui.fact_table_task(ctx.inst, "table", [("mem_read", "Instructions that READ memory"), ("mem_write", "Instructions that WRITE memory"), ("pc", "Instructions that change the program counter"),
                                                ("div0", "Instructions that can fault with DIVIDE_BY_ZERO"), ("nosrc", "Instructions that read no register")], ALL_OPS, truth,
                            principle="Read the Reads, Writes and Faults columns of the table for each row.")
    if not ok:
        return
    items = [ui.Item("How many different opcodes does ForgeCPU-1 have?", mk.numeric_options(len(ALL_OPS), 12, 16, 30), str(len(ALL_OPS)), "Count the rows of the table."),
             ui.Item("Can a ForgeCPU instruction name a ForgeIR temporary such as t3?", (NO, YES), NO, "Operands are registers (R0-R5) or memory locations (F0.slotN, F0.tempN, F0.spillN)."),
             ui.Item("Does ForgeCPU-1 have CALL, RET, a stack or any real-processor instruction set?", (NO, YES), mk.yes_no(any(o in ALL_OPS for o in ("CALL", "RET", "PUSH", "POP"))), "The table is complete: every instruction the machine understands is in it."),
             ui.Item("How many instructions compare two values and produce 0 or 1?", mk.numeric_options(len(ISA.COMPARE), 2, 4, 8), str(len(ISA.COMPARE)), "Count the CMP rows.")]
    solved = ui.choice_task(ctx.inst, "table_q", items)
    ctx.complete_if(solved, "Read the instruction table and answered from it.")


def inside_an_instruction(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Inside an Instruction", "Every instruction names an operation, what it reads and what it writes. Decide, for each instruction, what it reads and what it changes.")
    samples = ["LI R0, 5", "ADD R2, R0, R1", "LOAD R1, F0.slot0", "STORE F0.temp3, R2", "NOT R4, R3", "BRZ R2, L", "PRINT R2 ;int", "HALT"]
    parsed = [ISA.parse_line(s) for s in samples]
    rd = lambda i: {0: "no register", 1: "one register", 2: "two registers"}[len(i.reads())]            # noqa: E731

    def wr(i: ISA.Instr) -> str:
        return {"STORE": "a memory location", "JMP": "the program counter", "BRZ": "the program counter", "PRINT": "the output", "HALT": "the machine status"}.get(i.op, "a register")
    rows = [(str(k), s) for k, s in enumerate(samples)]
    truth = {}
    for k, i in enumerate(parsed):
        truth[(str(k), "reads")] = rd(i)
        truth[(str(k), "writes")] = wr(i)
    cols = [("reads", "Reads", ("no register", "one register", "two registers")), ("writes", "Writes", ("a register", "a memory location", "the program counter", "the output", "the machine status"))]
    ok = ui.grid_task(ctx.inst, "anatomy", rows, cols, truth, principle="Read the form: the sources are what it reads, the destination is what it writes. LOAD reads memory but writes a register; STORE does the opposite.")
    if not ok:
        return
    items = [ui.Item("In `ADD R2, R0, R1`, which register receives the result?", ("R2", "R0", "R1"), "R2", "The first register of a three-register instruction is the destination."),
             ui.Item("In `SUB R2, R0, R1`, which register is the minuend (the one subtracted FROM)?", ("R0", "R1", "R2"), "R0", "The first SOURCE is the minuend: SUB rd, ra, rb computes ra - rb."),
             ui.Item("Does `LOAD R1, F0.slot0` change memory?", (NO, YES), NO, "LOAD copies a memory value into a register; only STORE changes memory.")]
    solved = ui.choice_task(ctx.inst, "anatomy_q", items)
    ctx.complete_if(solved, "Told what each instruction reads and what it writes.")


def registers_or_memory(ctx: mk.Ctx) -> None:
    ctx.header("🗃️", "Registers or Memory?", "ForgeCPU has two kinds of places for values. Predict what each holds after this program, then see the machine.")
    lines = ("LI R0, 5", "STORE F0.slot0, R0", "LI R0, 9", "LOAD R1, F0.slot0", "PRINT R1 ;int", "HALT")
    items_ = mk.parse(*lines)
    ui.show_asm(items_, "Program")
    run = mk.run_of(items_)
    fin = run.final
    opts = lambda v: mk.numeric_options(v, 5, 9, 14)            # noqa: E731
    pitems = [ui.PItem("After the program, what does R0 hold?", opts(fin.reg("R0")), str(fin.reg("R0"))), ui.PItem("After the program, what does R1 hold?", opts(fin.reg("R1")), str(fin.reg("R1"))),
              ui.PItem("After the program, what does F0.slot0 hold?", opts(fin.memory()["F0.slot0"]), str(fin.memory()["F0.slot0"])), ui.PItem("What is printed?", opts(int(fin.output_text()[0])), fin.output_text()[0])]
    ok = ui.prediction_task(ctx.inst, "predict", pitems, reveal=lambda: ui.show_state(fin))
    if not ok:
        return
    items = [ui.Item("Which place still held 5 after `LI R0, 9` overwrote R0?", ("the memory location F0.slot0", "R0", "R1", "no place"), "the memory location F0.slot0", "STORE copied the 5 out of R0 before it was overwritten."),
             ui.Item("What is a register in this machine? (hand-stated)", ("a small, fast place that an instruction can read and write directly", "a part of memory that survives the program", "a name the compiler uses for a variable", "a kind of instruction"),
                     "a small, fast place that an instruction can read and write directly", "Registers are the places ALU instructions work on; there are only six."),
             ui.Item("Can ADD take its operands straight from memory? (hand-stated)", (NO, YES), NO, "ADD reads registers. A value in memory has to be LOADed into a register first.")]
    solved = ui.choice_task(ctx.inst, "predict_q", items)
    ctx.complete_if(solved, "Separated the places a value can live: registers and memory.")


def meet_machine_state(ctx: mk.Ctx) -> None:
    ctx.header("🕹️", "Meet the Machine State", "The whole machine at any moment is its PC, its registers, its memory, its output and its status. Step this program one instruction at a time and watch each change.")
    items_ = mk.parse("LI R0, 2", "LI R1, 3", "ADD R2, R0, R1", "PRINT R2 ;int", "HALT")
    ok, _ = ui.machine_task(ctx.inst, "step", items_, lambda s: s.state.status == MC.HALTED, goal_text="step until the machine HALTs")
    if not ok:
        return
    after3 = ui.fold_machine(items_, [("step",)] * 3).state
    final = ui.fold_machine(items_, [("run",)]).state
    qs = [ui.Item("After three steps, what is the PC (the position of the NEXT instruction)?", mk.numeric_options(after3.pc, 1, 2, 4), str(after3.pc), "Each completed instruction advances the PC by one (when it is not a jump)."),
          ui.Item("After three steps, what does R2 hold?", mk.numeric_options(after3.reg("R2"), 2, 3, 6), str(after3.reg("R2")), "ADD R2, R0, R1 stored R0 + R1 in R2."),
          ui.Item("How many steps did the whole run take?", mk.numeric_options(final.steps, 3, 4, 6), str(final.steps), "Count every instruction executed, HALT included."),
          ui.Item("What is the final status?", ("HALTED", "FAULTED", "RUNNING", "STEP LIMIT"), MC.STATUS_TEXT[final.status], "HALT sets the status to HALTED.")]
    solved = ui.choice_task(ctx.inst, "step_q", qs)
    ctx.complete_if(solved, "Followed the machine state step by step.")


def assemble_tiny_program(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Assemble a Tiny Program", "Write a ForgeASM program that prints 7 (the sum of 3 and 4) and halts. Build it line by line, run it, and check it.")
    ok, cur = ui.assemble_task(ctx.inst, "tiny", lambda items: mk.prints(items, "7"), goal_text="a program that prints 7 and ends HALTED", ops=("LI", "ADD", "SUB", "MUL", "MOV", "PRINT", "HALT"),
                               principle="The machine must end HALTED (end with HALT) and PRINT the value 7. Registers must hold a value before an instruction reads them.",
                               reference=tuple(mk.parse("LI R0, 3", "LI R1, 4", "ADD R2, R0, R1", "PRINT R2 ;int", "HALT")))
    if not ok:
        return
    n = len([i for i in cur if isinstance(i, ISA.Instr)])
    items = [ui.Item("How many instructions does your program have?", mk.numeric_options(n, 3, 4, 5), str(n), "Count the lines of your listing."),
             ui.Item("Does the shortest correct program for this task need ADD?", (NO, YES), NO, "LI R0, 7 then PRINT then HALT already prints 7 - an addition is one way, not the only way."),
             ui.Item("Two correct programs may differ. What must they share?", ("the observable behavior: here, the output 7 and the HALTED status", "the same registers", "the same instructions", "the same length"),
                     "the observable behavior: here, the output 7 and the HALTED status", "Registers, instruction choice and length are free; the behavior is not.")]
    solved = ui.choice_task(ctx.inst, "tiny_q", items)
    ctx.complete_if(solved, "Wrote and verified a tiny ForgeASM program.")


def step_the_target(ctx: mk.Ctx) -> None:
    ctx.header("👣", "Step the Target", "A program with a decision. Predict what the machine does at the branch, lock your prediction, then read the real trace.")
    items_ = mk.parse("LI R0, 0", "BRZ R0, L", "LI R1, 1", "PRINT R1 ;int", "L:", "LI R1, 2", "PRINT R1 ;int", "HALT")
    ui.show_asm(items_, "Program")
    run = mk.run_of(items_)
    brz = run.events[1]
    pitems = [ui.PItem("After BRZ executes, what is the PC?", mk.numeric_options(brz.pc_after, 2, 3, 5), str(brz.pc_after)), ui.PItem("Does the branch go to its label?", ("taken", "not taken"), brz.branch),
              ui.PItem("What does the program print?", ("2", "1", "1, 2", ui.NOTHING_PRINTED), ", ".join(run.final.output_text()))]
    ok = ui.prediction_task(ctx.inst, "predict", pitems, reveal=lambda: V.target_trace(ctx.inst, run, selectable=False, name="trace"))
    if not ok:
        return
    items = [ui.Item("The instruction at position 2 (`LI R1, 1`) never ran. Why?", ("BRZ jumped over it because R0 was 0", "it has a fault", "the machine skipped every third instruction", "PRINT removed it"), "BRZ jumped over it because R0 was 0", "BRZ with a zero register continues at its label."),
             ui.Item("How many instructions did the machine execute in total?", mk.numeric_options(run.final.steps, 5, 6, 8), str(run.final.steps), "Count the rows of the trace.")]
    solved = ui.choice_task(ctx.inst, "trace_q", items)
    ctx.complete_if(solved, "Predicted a branch and read the real trace.")


def what_makes_jump_different(ctx: mk.Ctx) -> None:
    ctx.header("↪️", "What Makes a Jump Different?", "Most instructions continue with the next one. A jump does not. Decide, for each case, where control goes next.")
    cases = [("BRZ, register is 0", ["LI R0, 0", "BRZ R0, L", "HALT", "L:", "HALT"], 1), ("BRZ, register is 5", ["LI R0, 5", "BRZ R0, L", "HALT", "L:", "HALT"], 1),
             ("JMP", ["JMP L", "HALT", "L:", "HALT"], 0), ("ADD", ["LI R0, 1", "ADD R1, R0, R0", "HALT"], 1)]
    truth = {}
    rows = []
    for k, (name, lines, which) in enumerate(cases):
        run = mk.run_of(mk.parse(*lines))
        ev = run.events[which]
        truth[(str(k), "next")] = "the next instruction" if ev.pc_after == ev.pc + 1 else "the label's position"
        rows.append((str(k), name))
    ok = ui.grid_task(ctx.inst, "jumps", rows, [("next", "Control continues at", ("the next instruction", "the label's position"))], truth,
                      principle="Run each case in your head: BRZ goes to its label only when the register is 0; JMP always goes to its label; ADD never changes the flow.")
    if not ok:
        return
    items = [ui.Item("BRZ R0, L means: (the rule)", ("if R0 == 0 then PC := L, otherwise PC := PC + 1", "if R0 != 0 then PC := L", "always PC := L", "if R0 == 1 then PC := L"), "if R0 == 0 then PC := L, otherwise PC := PC + 1", "The ISA table states it exactly."),
             ui.Item("Is there an instruction 'branch if non-zero'?", (NO, YES), mk.yes_no("BRNZ" in ALL_OPS), "There is only BRZ; a branch on true is built from NOT and BRZ."),
             ui.Item("What is a label in a listing?", ("a name for the position of the next instruction", "an instruction that takes a cycle", "a register", "a comment"), "a name for the position of the next instruction", "A label is not executed; it names a place.")]
    solved = ui.choice_task(ctx.inst, "jumps_q", items)
    ctx.complete_if(solved, "Told what a jump does to the program counter.")


def faults_have_shapes(ctx: mk.Ctx) -> None:
    ctx.header("💥", "Faults Have Shapes", "A machine can stop for a reason that is not HALT. Each reason is a fault with a category. Match each listing to the fault it ends with.")
    progs = [("divide by a zero register", ["LI R0, 5", "LI R1, 0", "DIV R2, R0, R1", "HALT"]), ("add using a register nothing wrote", ["ADD R0, R1, R2", "HALT"]),
             ("load a location nothing wrote", ["LOAD R0, F0.slot3", "HALT"]), ("run off the end with no HALT", ["LI R0, 1"]), ("jump to a label that does not exist", ["JMP Nowhere", "HALT"])]
    rows, truth = [], {}
    for k, (name, lines) in enumerate(progs):
        r = mk.run_of(mk.parse(*lines))
        rows.append((str(k), f"{name}:   " + "  ;  ".join(lines)))
        truth[(str(k), "fault")] = r.final.fault.code
    codes = tuple(sorted({v for v in truth.values()} | {"INVALID_REGISTER", "INPUT_EXHAUSTED"}))
    ok = ui.grid_task(ctx.inst, "faults", rows, [("fault", "The machine ends FAULTED with", codes)], truth,
                      principle="Ask what the machine cannot do: divide by zero, read a register or location nothing wrote, leave the program, or use an undefined label.")
    if not ok:
        return
    items = [ui.Item("Which of these faults is also one the IR itself can have, so both runs must agree on it?", ("DIVIDE_BY_ZERO", "EXECUTION_PC_ERROR", "UNINITIALIZED_REGISTER", "INVALID_PROGRAM"), "DIVIDE_BY_ZERO", "A division by zero is a property of the program's meaning; the others are mistakes a backend can make."),
             ui.Item("Is a fault part of a program's observable behavior?", (YES, NO), YES, "How a run ends - HALTED or FAULTED, and with what fault - is observable."),
             ui.Item("A listing that runs off its end without HALT: is that a quiet stop?", (NO, YES), NO, "It is an EXECUTION_PC_ERROR fault, not a normal stop.")]
    solved = ui.choice_task(ctx.inst, "faults_q", items)
    ctx.complete_if(solved, "Matched listings to the faults they end with.")


def target_cost(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Target Cost", "Two correct programs can cost different amounts. Cost is counted, not guessed: the instructions in the listing, the steps a run takes and the loads and stores it makes. Predict, then measure.")
    pid = "a14_calc"
    mem, reg = mk.art(pid, allocation=CG.MEMORY, optimize=False), mk.art(pid, optimize=False)
    cm, cr = MC.cost_of(mem.run), MC.cost_of(reg.run)
    ui.show_source(mem.baseline.source)
    pitems = [ui.PItem("How many static instructions does the memory-only listing have?", mk.numeric_options(cm.static, cr.static, cm.static + 8, cm.static - 8), str(cm.static)),
              ui.PItem("How many static instructions does the register listing have?", mk.numeric_options(cr.static, cm.static, cr.static + 6, cr.static - 6), str(cr.static)),
              ui.PItem("Which listing executes more steps?", ("the memory-only one", "the register one", "they are the same"), "the memory-only one" if cm.dynamic > cr.dynamic else "the register one" if cr.dynamic > cm.dynamic else "they are the same"),
              ui.PItem("How many loads does the register listing execute?", mk.numeric_options(cr.loads, cm.loads, 0, cr.loads + 3), str(cr.loads))]
    ok = ui.prediction_task(ctx.inst, "cost", pitems, reveal=lambda: st.dataframe([{"Backend": "memory-only", "Static": cm.static, "Steps": cm.dynamic, "Loads": cm.loads, "Stores": cm.stores}, {"Backend": "registers", "Static": cr.static, "Steps": cr.dynamic, "Loads": cr.loads, "Stores": cr.stores}], hide_index=True, width="stretch"))
    if not ok:
        return
    items = [ui.Item("Do the two listings print the same output?", (YES, NO), mk.yes_no(mem.run.final.output_text() == reg.run.final.output_text()), "Both are verified equivalent to the IR."),
             ui.Item("Does the cheaper listing mean something different?", (NO, YES), NO, "Cost is not meaning: the observable behavior is identical."),
             ui.Item("If a cheaper listing printed a different number, would it be a better compiler output?", (NO, YES), NO, "A translation that changes behavior is wrong however cheap it is.")]
    solved = ui.choice_task(ctx.inst, "cost_q", items)
    ctx.complete_if(solved, "Measured the cost of two correct listings without confusing cost with meaning.")


def translate_before_you_code(ctx: mk.Ctx) -> None:
    ctx.header("📝", "Translate Before You Code", "Before writing a translator, translate one IR instruction by hand: decide the order of the steps, then choose the correct ForgeASM for it.")
    pid = "a14_order"
    g = mk.gen(pid, allocation=CG.MEMORY, optimize=False)
    ir_p = mk.art(pid, allocation=CG.MEMORY, optimize=False).optimized
    k = next(i for i, x in enumerate(ir_p.instructions) if x.kind == "BIN" and x.op == "-")
    seq = [p for p in g.prov if p.ir_index == k]
    labels = {CG.R_TEMP_LOAD: "Bring an operand from its memory location into a register", CG.R_ARITH: "Apply the operation to the two registers", CG.R_TEMP_STORE: "Store the result where its temporary lives"}
    items_ = [(f"s{n}", f"{labels[p.rule]} ({g.items[p.aid].text()})") for n, p in enumerate(seq)]
    st.markdown(f"The IR instruction: `{ir_p.instructions[k].text()}`")
    ok = ui.arrange_task(ctx.inst, "order", items_, [f"s{n}" for n in range(len(seq))], hint="An operand must be in a register before an instruction can use it, and a result must exist before it is stored.")
    if not ok:
        return
    v = mk.variants(pid, CG.D_SWAP_NONCOMMUTATIVE, allocation=CG.MEMORY, optimize=False)
    a, b = [i for i, p in enumerate(g.prov) if p.ir_index == k][0], [i for i, p in enumerate(g.prov) if p.ir_index == k][-1]
    opts, good = mk.listing_options(v["faithful"], *[x for kk, x in v.items() if kk != "faithful"], window=None)
    texts = lambda gg: "  /  ".join(gg.items[i].text() for i in range(a, b + 1))            # noqa: E731
    cand = tuple(dict.fromkeys([texts(v["faithful"])] + [texts(x) for kk, x in v.items() if kk != "faithful"]))
    cand = cand + ("  /  ".join(texts(v["faithful"]).split("  /  ")[::-1]),) if len(cand) < 3 else cand
    items = [ui.Item(f"Which ForgeASM correctly translates `{ir_p.instructions[k].text()}` (memory-only)?", tuple(dict.fromkeys(cand)), texts(v["faithful"]), "SUB computes its first source minus its second; the first source is the IR's left operand, loaded first.")]
    solved = ui.choice_task(ctx.inst, "pick", items)
    ctx.complete_if(solved, "Translated one IR instruction by hand: order of steps, then the right instructions.")


def forgecpu_readiness_review(ctx: mk.Ctx) -> None:
    ctx.header("✅", "ForgeCPU Readiness Review", "Before translating a whole program, confirm what you know of the target. Select every statement that is true of ForgeCPU-1.")
    stm = {"six registers R0-R5": len(ISA.REGISTERS) == 6, "a SUB reads (first source) - (second source)": True, "DIV by zero ends the machine FAULTED": True, "BRZ jumps when its register is 0": True,
           "PRINT removes the value from its register": False, "a program that runs off its end quietly stops": False, "booleans are stored as 0 and 1": True, "a LOAD may read a location nothing wrote": False,
           "an ADD may take an operand straight from memory": False, "a run that ends HALTED has the same status as one that ends FAULTED": False}
    opts = tuple(stm)
    truth = frozenset(k for k, v in stm.items() if v)
    ok = ui.fact_table_task(ctx.inst, "review", [("true", "True statements about ForgeCPU-1")], opts, {"true": truth}, principle="Check each statement against the instruction table and the machine runs you have seen.")
    if not ok:
        return
    items = [ui.Item("What will every later mission judge a translation by?", ("observable equivalence with the IR: status, output, final values, fault", "the shortest listing", "the fewest registers", "the same instruction names as the IR"), "observable equivalence with the IR: status, output, final values, fault", "Meaning is the contract; size and speed come second."),
             ui.Item("Is ForgeCPU a real processor? (hand-stated)", (NO, YES), NO, "It is a teaching architecture: only the parts a backend must reason about.")]
    items.append(ui.Item("Transfer: a different target has sixteen registers and a CALL instruction. Which lessons of this mission still apply to it?", ("its instructions have defined reads, writes and faults, values need places, and a translation is judged by observable behavior", "none: a different target needs a different kind of compiler", "only the lessons about the number of registers", "only the lessons about the HALT instruction"), "its instructions have defined reads, writes and faults, values need places, and a translation is judged by observable behavior", "The details change with the target; what a backend must preserve and reason about does not."))
    solved = ui.choice_task(ctx.inst, "review_q", items)
    ctx.complete_if(solved, "Confirmed what the target is and what a translation must preserve.")
    mk.save_to_forge(ctx, principles=(("TARGET_IS_TEACHING", "ForgeCPU is a teaching architecture; a translation is judged by observable equivalence, not by size or speed."),), model=True,
                     policy=CG.DEFAULT_POLICY)


MODES = {"missing_final_step": missing_final_step, "what_target_understands": what_target_understands, "inside_an_instruction": inside_an_instruction, "registers_or_memory": registers_or_memory,
         "meet_machine_state": meet_machine_state, "assemble_tiny_program": assemble_tiny_program, "step_the_target": step_the_target, "what_makes_jump_different": what_makes_jump_different,
         "faults_have_shapes": faults_have_shapes, "target_cost": target_cost, "translate_before_you_code": translate_before_you_code, "forgecpu_readiness_review": forgecpu_readiness_review}
render, is_complete = mk.component(NAMESPACE, MODES)
