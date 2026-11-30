"""Mission 14.5 "Survive Register Pressure": register allocation, live ranges and spilling.

Stage modes (config["mode"]):

    why_registers_matter 14.5.1      meet_the_live_range 14.5.2       pressure_appears 14.5.3          six_registers_is_not_infinite 14.5.4
    assign_the_easy_values 14.5.5    two_values_want_the_same_register 14.5.6   choose_a_spill 14.5.7    store_before_you_lose_it 14.5.8
    reload_before_use 14.5.9         compare_allocations 14.5.10      pressure_rescue_lab 14.5.11      register_allocation_review 14.5.12

Registers are fast and few. The learner sees what keeping values in registers saves, measures how many values are live at once (from the real Arc 13 liveness), watches the allocator run out of registers, chooses
a spill victim by the rule that makes it correct and cheap (the value used farthest in the future), and sees that a spill is only half a decision: the value must be stored before its register is reused and
reloaded before its next use.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V

NAMESPACE = "cc_arc14_m5"
YES, NO = mk.YES, mk.NO
R = ISA.NUM_REGISTERS


def _spills(pid: str, k: int) -> int:
    return CG.generate(mk.art(pid, optimize=False).optimized, CG.BackendPolicy(num_registers=k)).spill_slots


def why_registers_matter(ctx: mk.Ctx) -> None:
    ctx.header("⚡", "Why Do Registers Matter?", "The memory-only backend sends every value through memory. Keeping values in registers saves the round trips. Predict the saving, then measure it on the same program.")
    pid = "a14_chain"
    m, r = mk.art(pid, allocation=CG.MEMORY, optimize=False), mk.art(pid, optimize=False)
    cm, cr = MC.cost_of(m.run), MC.cost_of(r.run)
    ui.show_source(m.baseline.source)
    pitems = [ui.PItem("Which backend executes fewer machine steps?", ("memory-only", "registers", "the same"), "registers" if cr.dynamic < cm.dynamic else "memory-only" if cm.dynamic < cr.dynamic else "the same"),
              ui.PItem("How many STOREs does the register backend execute?", mk.numeric_options(cr.stores, cm.stores, cr.stores + 5, cr.stores - 1), str(cr.stores)), ui.PItem("How many LOADs does the register backend execute?", mk.numeric_options(cr.loads, cm.loads, cr.loads + 5, cr.loads - 1), str(cr.loads)),
              ui.PItem("Do the two backends print the same?", ("yes", "no"), "yes" if m.run.final.output_text() == r.run.final.output_text() else "no")]
    ok = ui.prediction_task(ctx.inst, "save", pitems, reveal=lambda: st.dataframe([{"Backend": "memory-only", "Steps": cm.dynamic, "Loads": cm.loads, "Stores": cm.stores}, {"Backend": "registers", "Steps": cr.dynamic, "Loads": cr.loads, "Stores": cr.stores}], hide_index=True, width="stretch"))
    if not ok:
        return
    items = [ui.Item("What does the register backend avoid?", ("storing and reloading a value that is used right away", "computing the values", "printing", "the IR"), "storing and reloading a value that is used right away", "A value used by the next instruction can stay where it was computed."),
             ui.Item("Does the saving change the output?", (NO, YES), NO, "Equivalence is checked against the IR; the output is the same."),
             ui.Item("What limits how many values can stay in registers?", ("there are only six registers", "the output length", "the number of labels", "the IR length"), "there are only six registers", "That limit is what the rest of this mission is about.")]
    solved = ui.choice_task(ctx.inst, "save_q", items)
    ctx.complete_if(solved, "Measured what registers save.")


def meet_the_live_range(ctx: mk.Ctx) -> None:
    ctx.header("📏", "Meet the Live Range", "A value is LIVE from the instruction that defines it to its last use. Its live range is how long it needs a register. Read the ranges of this program from the real liveness analysis.")
    a = mk.art("a14_calc", optimize=False)
    p = a.optimized
    ui.show_source(p.source)
    ui.show_ir(p)
    out = V.live_range_timeline(ctx.inst, p, name="ranges")
    ivs = {iv.value: iv for iv in out["intervals"]}
    pick = "t2"
    prof = dict(RA.pressure_profile(p))
    longest = max(ivs.values(), key=lambda iv: (iv.end - iv.start, -RA.AM_key(iv.value)[1]))
    items = [ui.Item(f"At which IR instruction is {pick} defined?", mk.numeric_options(ivs[pick].start, 2, 3, 6), str(ivs[pick].start), "A range starts at the defining instruction."),
             ui.Item(f"At which IR instruction is {pick} last used?", mk.numeric_options(ivs[pick].end, 4, 5, 8), str(ivs[pick].end), "A range ends at the last use."),
             ui.Item("How many values are live just after instruction 5?", mk.numeric_options(len(prof[5]), 0, 1, 4), str(len(prof[5])), "Count the bars drawn at position 5 in the timeline."),
             ui.Item("Which of t2 and t3 has the longer live range?", ("t2", "t3", "they are equal"), "t2" if ivs["t2"].end - ivs["t2"].start > ivs["t3"].end - ivs["t3"].start else "t3" if ivs["t3"].end - ivs["t3"].start > ivs["t2"].end - ivs["t2"].start else "they are equal", "Compare the lengths of the two bars: a range runs from the definition to the last use.")]
    solved = ui.choice_task(ctx.inst, "range", items)
    ctx.complete_if(solved, "Read live ranges from the real liveness analysis.")


def pressure_appears(ctx: mk.Ctx) -> None:
    ctx.header("📡", "Pressure Appears", "REGISTER PRESSURE at a point is the number of values live there. Every live value needs a place. This program computes a nested sum: see the pressure build up.")
    a = mk.art("a14_pressure7")
    p = a.optimized
    ui.show_source(p.source)
    out = V.register_pressure_radar(ctx.inst, p, name="radar")
    prof = out["profile"]
    first = next(i for i, v in prof if len(v) == out["max"])
    items = [ui.Item("What is the maximum number of values live at once?", mk.numeric_options(out["max"], 5, 6, 8), str(out["max"]), "Read the largest 'Live after it' number."),
             ui.Item("At which IR instruction does the pressure first reach its maximum?", mk.numeric_options(first, first + 1, first - 1, first + 4), str(first), "Find the first row with the largest count."),
             ui.Item(f"How many points are over the limit of {R} registers?", mk.numeric_options(len(out["over"]), 0, 2, 4), str(len(out["over"])), "Count the rows marked OVER the limit."),
             ui.Item("Why does the pressure rise here? (hand-stated)", ("each variable is read before the sum that uses it is finished", "the machine adds a register per instruction", "the IR is invalid", "the output is long"), "each variable is read before the sum that uses it is finished", "A right-nested sum keeps every earlier operand waiting.")]
    solved = ui.choice_task(ctx.inst, "radar_q", items)
    ctx.complete_if(solved, "Measured register pressure at every point.")


def six_registers_is_not_infinite(ctx: mk.Ctx) -> None:
    ctx.header("🚧", "Six Registers Is Not Infinite", "When more values are live than there are registers, something has to give. Predict which register counts force the allocator to spill for this program, then run it.")
    pid = "a14_pressure8"
    a = mk.art(pid)
    p = a.optimized
    mx = RA.max_pressure(p)
    ui.show_source(p.source)
    pitems = [ui.PItem(f"With {k} registers, does the allocator spill?", ("yes", "no"), "yes" if _spills(pid, k) else "no") for k in (3, 6)] + [ui.PItem("With 6 registers, how many spill slots are used?", mk.numeric_options(_spills(pid, 6), 0, 1, 5), str(_spills(pid, 6)))]
    ok = ui.prediction_task(ctx.inst, "limit", pitems, reveal=lambda: V.register_pressure_radar(ctx.inst, p, name="radar"))
    if not ok:
        return
    items = [ui.Item(f"The maximum pressure is {mx} and there are {R} registers. What follows?", ("the allocator must spill at least once", "nothing: eight fit in six", "the program is invalid", "the output changes"), "the allocator must spill at least once" if mx > R else "nothing: eight fit in six", "|Live(p)| > |Registers| at some point forces a spill."),
             ui.Item("Does the spilled program still print the right answer?", (YES, NO), mk.yes_no(a.equivalence.equivalent), "A correct spill changes where a value lives, not what it is."),
             ui.Item("What is the rule that decides whether spilling can be avoided?", ("|Live(p)| <= |Registers| at every program point", "the program has fewer than ten instructions", "the output is short", "only one variable is used"), "|Live(p)| <= |Registers| at every program point", "That is the formal statement the allocator is written from.")]
    solved = ui.choice_task(ctx.inst, "limit_q", items)
    ctx.complete_if(solved, "Found the limit that forces a spill.")


def assign_the_easy_values(ctx: mk.Ctx) -> None:
    ctx.header("🎟️", "Assign the Easy Values", "When registers are plentiful, assignment is simple: give each new value the lowest-numbered FREE register, and free a register as soon as its value has no more uses. Assign these.")
    a = mk.art("a14_calc", optimize=False)
    ev = [e for e in a.gen.events if e.kind == "assign"][:6]
    ui.show_asm(a.gen.items, "ForgeASM (register backend)")
    rows = [(e.value, f"{e.value} - defined by IR instruction {e.ir_index}") for e in ev]
    truth = {(e.value, "reg"): e.reg for e in ev}
    ok = ui.grid_task(ctx.inst, "assign", rows, [("reg", "Gets register", ("R0", "R1", "R2", "R3"))], truth, principle="Take the lowest free register; a register whose value just stopped being needed is free again for the next value.")
    if not ok:
        return
    items = [ui.Item("How many registers does the whole program need?", mk.numeric_options(len(mk.regs_used(a.gen)), 1, 3, 5), str(len(mk.regs_used(a.gen))), "Count the distinct registers named in the listing."),
             ui.Item("Why can `SUB R0, R0, R1` write its result into R0, a source register?", ("R0's value is not needed after the SUB, so its register is free for the result", "SUB ignores its sources", "registers are reset each step", "the machine copies R0 first"), "R0's value is not needed after the SUB, so its register is free for the result", "The allocator releases a dying operand's register BEFORE it picks the destination."),
             ui.Item("Is the assignment unique? (hand-stated)", (NO, YES), NO, "Any consistent assignment is correct; this allocator is deterministic, not the only possible one.")]
    solved = ui.choice_task(ctx.inst, "assign_q", items)
    ctx.complete_if(solved, "Assigned registers with the lowest-free-register rule.")


def two_values_want_the_same_register(ctx: mk.Ctx) -> None:
    ctx.header("⚔️", "Two Values Want the Same Register", "Two values CONFLICT when both are live at the same time: they cannot share a register. Find the conflicting pairs among these values.")
    a = mk.art("a14_calc", optimize=False)
    ivs = [iv for iv in RA.live_intervals(a.optimized) if iv.value in ("t2", "t3", "t4", "t5", "t6")]
    ivs = sorted(ivs, key=lambda iv: RA.AM_key(iv.value))
    V.live_range_timeline(ctx.inst, a.optimized, name="ranges")
    pairs = [(x, y) for i, x in enumerate(ivs) for y in ivs[i + 1:]]
    label = lambda x, y: f"{x.value} and {y.value}"            # noqa: E731
    conflict = frozenset(label(x, y) for x, y in pairs if x.start < y.end and y.start < x.end)
    ok = ui.fact_table_task(ctx.inst, "conflict", [("c", "Pairs that cannot share a register")], tuple(label(x, y) for x, y in pairs), {"c": conflict}, principle="Two ranges conflict when each starts before the other ends. A value that ends at the very instruction another begins does not conflict: the register is freed first.")
    if not ok:
        return
    ex = next(((x, y) for x, y in pairs if x.end == y.start), None)
    items = [ui.Item("How many of the pairs conflict?", mk.numeric_options(len(conflict), 0, 2, 7), str(len(conflict)), "Count the pairs you selected."),
             ui.Item(f"{ex[0].value} ends at instruction {ex[0].end} and {ex[1].value} starts there. May they share a register?", (YES, NO), YES, "The first value's last use is at the instruction that defines the second: the register is free for it.") if ex else
             ui.Item("May two values with disjoint ranges share a register?", (YES, NO), YES, "Yes: they are never live together."),
             ui.Item("What does a conflict mean for the allocator? (hand-stated)", ("the two values need two different registers", "one of them must be deleted", "the program is wrong", "the listing is longer"), "the two values need two different registers", "That is all a conflict says.")]
    solved = ui.choice_task(ctx.inst, "conflict_q", items)
    ctx.complete_if(solved, "Found which values can and cannot share a register.")


def choose_a_spill(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Choose a Spill", "All registers are full and a new value arrives. One resident value must be parked in memory to free its register. The allocator picks the value that will be needed FARTHEST in the future. Choose the victim.")
    a = mk.art("a14_pressure7")
    g = a.gen
    spills = [e for e in g.events if e.kind == "spill"]
    e = spills[0]
    cands = e.candidates
    st.markdown(f"**At IR instruction {e.ir_index}** the registers are full. The resident values and the IR instruction that uses each one NEXT:")
    V.spill_decision_board(ctx.inst, g, reveal=False, name="board")
    farthest = max(cands, key=lambda c: (c[1], -RA.AM_key(c[0])[1]))[0]
    items = [ui.Item("Which value should be spilled?", tuple(v for v, _ in cands), farthest, "Spill the value whose next use is farthest away: it is the one that will wait longest in memory."),
             ui.Item("Why spill the farthest rather than the nearest? (hand-stated)", ("a value needed soon would have to be reloaded almost at once", "the nearest value is always wrong", "farthest values are smaller", "the nearest value cannot be stored"), "a value needed soon would have to be reloaded almost at once", "Spilling a near value costs a reload immediately; a far one may be kept parked a long time."),
             ui.Item("Is the choice of victim a matter of correctness or of cost?", ("cost: any victim gives a correct program, a good one fewer reloads", "correctness only", "neither", "both equally"), "cost: any victim gives a correct program, a good one fewer reloads", "As long as a spilled value is stored and reloaded, the program is correct.")]
    solved = ui.choice_task(ctx.inst, "victim", items)
    ctx.complete_if(solved, "Chose a spill victim by the farthest-next-use rule.")


def store_before_you_lose_it(ctx: mk.Ctx) -> None:
    ctx.header("💾", "Store Before You Lose It", "Freeing a register does not save the value in it. The value must be STORED to its spill slot before the register is reused. Put the events of one spill in order.")
    a = mk.art("a14_pressure7")
    g = a.gen
    sp = next(e for e in g.events if e.kind == "spill")
    spill_aid = next(q.aid for q in g.prov if q.rule == CG.R_SPILL and q.note == f"spill {sp.value}")
    reuse = next(q.aid for q in g.prov if q.aid > spill_aid and g.items[q.aid].writes() == sp.reg)
    reload_aid = next(q.aid for q in g.prov if q.rule == CG.R_RELOAD and q.note.startswith(f"reload {sp.value}"))
    pcs = {aid: pc for pc, aid in enumerate(g.instr_aids())}
    steps = [("store", f"STORE the victim {sp.value} to {sp.where}  ({g.items[spill_aid].text()})", spill_aid), ("reuse", f"the freed register {sp.reg} receives a new value  ({g.items[reuse].text()})", reuse),
             ("reload", f"LOAD {sp.value} back from {sp.where} before its use  ({g.items[reload_aid].text()})", reload_aid)]
    order = [k for k, _, aid in sorted(steps, key=lambda s: s[2])]
    ok = ui.arrange_task(ctx.inst, "order", [(k, t) for k, t, _ in steps], order, hint="The value must be stored before its register is overwritten, and loaded back after that.")
    if not ok:
        return
    v = mk.variants("a14_pressure7", CG.D_MISSING_SPILL)
    bad = v.get(CG.D_MISSING_SPILL)
    be = EQ.compare(bad) if bad is not None else None
    items = [ui.Item("What happens if the STORE is missing but the register is reused anyway?", ("the value is lost and the program computes the wrong thing or faults", "nothing - the value is still in the register", "the program runs faster and is correct", "the label moves"), "the value is lost and the program computes the wrong thing or faults", "Once the register is overwritten, memory has to hold the only copy."),
             ui.Item("What does the equivalence check say about a build that forgets to store the spilled value?", ("DIFFERENT", "EQUIVALENT", "UNDETERMINED"), be.status if be is not None else "DIFFERENT", "The behavior changes: the lost value is later used."),
             ui.Item("At what position does the spill STORE sit relative to the reuse of the register?", mk.numeric_options(1, 0, 2, 3) if False else ("before it", "after it", "at the same time", "it does not matter"), "before it", "The store must come first.")]
    solved = ui.choice_task(ctx.inst, "order_q", items)
    ctx.complete_if(solved, "Ordered a spill: store, reuse, reload.")


def reload_before_use(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Reload Before Use", "A parked value is back in memory, not in a register. An instruction cannot use it until it has been loaded again. See where the allocator puts the reload, and what a build that forgets it does.")
    a = mk.art("a14_pressure7")
    g = a.gen
    sp = next(e for e in g.events if e.kind == "spill")
    rl = next(q for q in g.prov if q.rule == CG.R_RELOAD and q.note.startswith(f"reload {sp.value}"))
    use = next(q for q in g.prov if q.aid > rl.aid and g.items[q.aid].reads() and g.items[rl.aid].rd in g.items[q.aid].reads())
    pcs = {aid: pc for pc, aid in enumerate(g.instr_aids())}
    ui.show_asm(g.items, "ForgeASM", marks={pcs[rl.aid]: f"reloads {sp.value}", pcs[use.aid]: f"uses {sp.value}"})
    pitems = [ui.PItem("Is the reload before or after the instruction that uses the value?", ("before", "after"), "before"), ui.PItem("How many instructions lie between the reload and the use?", mk.numeric_options(pcs[use.aid] - pcs[rl.aid] - 1, 0, 1, 3), str(pcs[use.aid] - pcs[rl.aid] - 1)),
              ui.PItem("Which memory location does the reload read?", (sp.where, "F0.slot0", "F0.temp0", "F0.spill9"), sp.where)]
    ok = ui.prediction_task(ctx.inst, "reload", pitems)
    if not ok:
        return
    bad = mk.variants("a14_pressure7", CG.D_MISSING_RELOAD).get(CG.D_MISSING_RELOAD)
    be = EQ.compare(bad)
    items = [ui.Item("A build that forgets the reload and uses the register anyway: what does its run end with?", tuple(dict.fromkeys([f"{be.target.status}, printing {', '.join(be.target.output) or 'nothing'}", "HALTED, printing 28", "FAULTED, printing nothing", "HALTED, printing 0"])), f"{be.target.status}, printing {', '.join(be.target.output) or 'nothing'}", "Run the deliberately wrong build: the register holds some other value."),
             ui.Item("Does the equivalence check catch it?", (YES, NO), mk.yes_no(not be.equivalent), "The observable output differs from the IR's."),
             ui.Item("Why is a missing reload hard to spot by reading the listing? (hand-stated)", ("every instruction is valid and the code looks plausible", "it has too many instructions", "it uses unknown opcodes", "it never halts"), "every instruction is valid and the code looks plausible", "The listing is well formed; only running it against the IR shows the wrong value.")]
    solved = ui.choice_task(ctx.inst, "reload_q", items)
    ctx.complete_if(solved, "Placed the reload and saw what forgetting it does.")


def compare_allocations(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Compare Allocations", "Three builds of the same program: the memory-only baseline, the faithful register allocator, and one whose spill rule picks the NEAREST next use instead of the farthest. Measure and compare.")
    pid = "a14_pressure8"
    base = mk.art(pid, allocation=CG.MEMORY)
    faith = mk.art(pid)
    badg = CG.generate(faith.optimized, CG.BackendPolicy(defects=(CG.D_WRONG_SPILL_VICTIM,)), faith.analysis)
    rows = {}
    for name, g in (("memory-only", base.gen), ("faithful registers", faith.gen), ("nearest-use victim", badg)):
        r = MC.execute(list(g.items))
        c = MC.cost_of(r)
        rows[name] = (g.spill_slots, c.loads, c.stores, c.dynamic, EQ.compare(g).status)
    st.dataframe([{"Build": k, "Spill slots": v[0], "Loads": v[1], "Stores": v[2], "Steps": v[3], "Verdict": v[4]} for k, v in rows.items()], hide_index=True, width="stretch")
    cheapest = min(rows, key=lambda k: rows[k][3])
    items = [ui.Item("Which build executes the fewest steps?", tuple(rows), cheapest, "Compare the Steps column."),
             ui.Item("Which register builds use spill slots?", ("both register builds", "only the faithful one", "only the nearest-use one", "neither"), "both register builds", "Compare the Spill slots column for the two builds that keep values in registers."),
             ui.Item("Does the nearest-use build give a wrong answer?", (NO, YES), mk.yes_no(rows["nearest-use victim"][4] != "EQUIVALENT"), "Its spills are stored and reloaded correctly; it is merely more expensive."),
             ui.Item("Which build has MORE spill slots, the faithful one or the nearest-use one?", ("the nearest-use one", "the faithful one", "equal"), "the nearest-use one" if rows["nearest-use victim"][0] > rows["faithful registers"][0] else "the faithful one" if rows["faithful registers"][0] > rows["nearest-use victim"][0] else "equal", "Compare the Spill slots column."),
             ui.Item("What does this show about a spill policy? (hand-stated)", ("a policy can be correct and still better or worse", "a worse policy is always wrong", "all policies cost the same", "policies change the output"), "a policy can be correct and still better or worse", "Correctness and quality are separate questions.")]
    solved = ui.choice_task(ctx.inst, "cmp", items)
    ctx.complete_if(solved, "Compared allocation policies by cost and by correctness.")


def pressure_rescue_lab(ctx: mk.Ctx) -> None:
    ctx.header("🧪", "Pressure Rescue Lab", "A program with five values live at once. How many registers does it take to avoid spilling altogether? Find out by running the real allocator with different register counts.")
    pid = "a14_pressure5"
    p = mk.art(pid).optimized
    ui.show_source(p.source)
    spill = frozenset(str(k) for k in (3, 4, 5, 6) if _spills(pid, k) > 0)
    ok = ui.fact_table_task(ctx.inst, "which", [("spill", "Register counts for which the allocator must spill")], ("3", "4", "5", "6"), {"spill": spill}, principle="A spill is forced when the maximum pressure is greater than the number of registers.")
    if not ok:
        return
    mx = RA.max_pressure(p)
    items = [ui.Item("What is the smallest number of registers that avoids every spill?", mk.numeric_options(mx, 3, 4, 6), str(mx), "It equals the maximum pressure: |Live(p)| <= |Registers|."),
             ui.Item("With 3 registers, how many spill slots does the allocator use?", mk.numeric_options(_spills(pid, 3), 0, 1, 4), str(_spills(pid, 3)), "Run the allocator with three registers."),
             ui.Item("Is the 3-register build still correct?", (YES, NO), mk.yes_no(EQ.compare(CG.generate(p, CG.BackendPolicy(num_registers=3))).equivalent), "Spilling trades speed for fewer registers; it does not change the output."),
             ui.Item("Fewer registers can always be handled by spilling, down to what minimum? (hand-stated)", ("three: two operands and a destination", "one", "zero", "two"), "three: two operands and a destination", "An instruction needs two sources and a destination at once.")]
    solved = ui.choice_task(ctx.inst, "which_q", items)
    ctx.complete_if(solved, "Found the register count that avoids spilling and what fewer registers cost.")


def register_allocation_review(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Register Allocation Review", "Review the allocation contract. Select every statement that is true.")
    stm = {"a value occupies a register from its definition to its last use": True, "|Live(p)| <= |Registers| at every point means no spill is needed": True, "the spill victim is the resident value used farthest in the future": True,
           "a spilled value must be stored before its register is reused": True, "a spilled value must be reloaded before its next use": True, "registers survive from one basic block to the next": False,
           "the spill policy changes what the program prints": False, "a value must stay in one register for its whole life": False, "two values that are live together can share a register": False}
    truth = frozenset(k for k, v in stm.items() if v)
    ok = ui.fact_table_task(ctx.inst, "review", [("true", "True statements about register allocation")], tuple(stm), {"true": truth}, principle="Check each statement against what you measured and built in this mission.")
    if not ok:
        return
    items = [ui.Item("What does the allocator read from the Arc 13 analysis?", ("which values are live after each instruction and at the end of each block", "the output of the program", "the number of labels", "the names of the variables"), "which values are live after each instruction and at the end of each block", "Liveness is exactly the pressure information."),
             ui.Item("What must the analysis be, for the allocator to trust it?", ("current for the IR being compiled", "computed once at the start of the course", "written by hand", "identical for every program"), "current for the IR being compiled", "A stale analysis is refused.")]
    items.append(ui.Item("Transfer: the target gets eight registers instead of six. What changes in the allocator?", ("the limit in |Live(p)| <= |Registers| rises; the spill procedure stays the same", "the spill victim rule changes", "values no longer need to be stored before reuse", "the live ranges change"), "the limit in |Live(p)| <= |Registers| rises; the spill procedure stays the same", "Only the number of registers is a parameter: ranges, victims, stores and reloads are unchanged."))
    solved = ui.choice_task(ctx.inst, "review_q", items)
    ctx.complete_if(solved, "Filed the register allocation contract.")
    mk.save_to_forge(ctx, principles=(("PRESSURE_RULE", "If |Live(p)| <= |Registers| at every point no spill is needed; otherwise spill the resident value used farthest in the future, store it before its register is reused and reload it before its next use."),),
                     model=True, policy=CG.DEFAULT_POLICY, verified=("cc14_allocation", mk.prog("a14_pressure7"), CG.DEFAULT_POLICY))


MODES = {"why_registers_matter": why_registers_matter, "meet_the_live_range": meet_the_live_range, "pressure_appears": pressure_appears, "six_registers_is_not_infinite": six_registers_is_not_infinite,
         "assign_the_easy_values": assign_the_easy_values, "two_values_want_the_same_register": two_values_want_the_same_register, "choose_a_spill": choose_a_spill, "store_before_you_lose_it": store_before_you_lose_it,
         "reload_before_use": reload_before_use, "compare_allocations": compare_allocations, "pressure_rescue_lab": pressure_rescue_lab, "register_allocation_review": register_allocation_review}
render, is_complete = mk.component(NAMESPACE, MODES)
