"""Pipeline Capstone Lab: the Arc 6 engine for Experience 6.7, "Keep the
Pipeline Moving."

    flagship_timeline - one configurable instruction stream mixing every
                        hazard type this arc built (independent
                        instructions, a RAW dependency, a load-use
                        dependency, a branch, and an optional structural
                        conflict), with a real controller (forwarding
                        on/off, shared-memory on/off, STEP/PLAY/RESET),
                        "follow the instruction" and "follow the
                        dependency" selection, and a real performance
                        report at the end.
    diagnosis         - two independent, evidence-first fault scenarios:
                        a missing load-use stall (silently wrong result)
                        and a broken branch flush (wrong-path instruction
                        allowed to corrupt state). Nothing here names the
                        fault before the learner diagnoses it.
    workload_compare  - four workloads (independent / RAW-heavy / branch-
                        heavy / memory-heavy) run through the same real
                        engine, compared side by side, with a required
                        written explanation.
    depth_tradeoff    - splitting the slowest stage in two: the real
                        clock-period benefit, weighed against the real
                        costs (one more pipeline register, one more cycle
                        of branch penalty if the split touches EX).

TECHNOLOGY NOTE: see pipeline_model.render_timeline_html's own docstring
for the full flagship-timeline technology evaluation.

    Arc 6 experience 6.7 (capstone)
          v
    components.computer_architecture.pipeline_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.pipeline_model import (
    simulate_pipeline, render_timeline_html, nonpipeline_time, pipeline_time_ideal,
    speedup, effective_cpi, clock_period_from_stages,
)

_FLAGSHIP_PROGRAM = {
    100: "ADD R1, R2, R3",     # independent
    101: "SUB R4, R1, R5",     # RAW on R1 - forwardable
    102: "LOAD R6, [20]",      # load
    103: "ADD R7, R6, R2",     # load-use on R6
    104: "CMP R1, R1",         # always equal -> guarantees the branch below is taken, for a deterministic demo
    105: "BEQ #97",            # pc_after_fetch=106, target=203 -> offset = 203-106 = 97
    106: "SUB R2, R2, R2",     # wrong-path if taken
    107: "AND R3, R3, R3",     # wrong-path if taken
    203: "ADD R5, R5, R1",     # branch target
}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "flagship_timeline")
    renderer = {
        "flagship_timeline": _render_flagship,
        "diagnosis": _render_diagnosis,
        "workload_compare": _render_workload,
        "depth_tradeoff": _render_depth_tradeoff,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown pipeline_capstone_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "pipecapstone")


def _flagship_program(config: dict[str, Any]) -> dict[int, str]:
    return config.get("program", _FLAGSHIP_PROGRAM)


def _render_flagship(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏁 Keep the Pipeline Moving")
    key = f"pipecapstone_{instance_id}_flagship"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "One real instruction stream, carrying every kind of hazard this arc built: an independent instruction, a RAW dependency, a "
            "load-use dependency, and a branch. Configure forwarding and memory sharing, then STEP or PLAY through it.",
            why="This is the same pipeline from every earlier experience - nothing new is being taught here, only everything running together at once.",
        )
    st.session_state[key] = True

    program = _flagship_program(config)
    c1, c2 = st.columns(2)
    with c1:
        forwarding = st.toggle("Forwarding enabled", value=True, key=f"{key}_fwd")
    with c2:
        shared = st.toggle("Shared instruction/data memory", value=config.get("shared_memory", False), key=f"{key}_shared")

    if f"{key}_cycle" not in st.session_state:
        st.session_state[f"{key}_cycle"] = 1
    schedule = simulate_pipeline(program, min(program), forwarding=forwarding, shared_memory=shared, max_cycles=40)
    total = schedule["counters"]["cycles"]
    cur = min(st.session_state[f"{key}_cycle"], total)

    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("▶ STEP", key=f"{key}_step", disabled=cur >= total):
            st.session_state[f"{key}_cycle"] = cur + 1
            interaction_tracking.mark_interacted(instance_id, "pipecapstone")
            st.rerun()
    with b2:
        if st.button("⏭ PLAY to end", key=f"{key}_play"):
            st.session_state[f"{key}_cycle"] = total
            interaction_tracking.mark_interacted(instance_id, "pipecapstone")
            st.rerun()
    with b3:
        if st.button("↺ RESET", key=f"{key}_reset"):
            st.session_state[f"{key}_cycle"] = 1
            st.rerun()

    partial_trace = schedule["trace"][:cur]

    names = {i.index: i.text for i in schedule["instructions"]}
    follow = st.selectbox("Follow one instruction through time", ["(none)"] + [f"{idx}: {t}" for idx, t in names.items()],
                           key=f"{key}_follow")
    highlight = None if follow == "(none)" else int(follow.split(":")[0])

    st.markdown(render_timeline_html({"trace": partial_trace, "journeys": schedule["journeys"]}, highlight_index=highlight), unsafe_allow_html=True)

    if cur >= total:
        st.divider()
        st.markdown("**Pipeline register inspection at the final cycle**")
        last = schedule["trace"][-1]
        cols = st.columns(4)
        for (label, stage), col in zip([("IF/ID", "ID"), ("ID/EX", "EX"), ("EX/MEM", "MEM"), ("MEM/WB", "WB")], cols):
            slot = last["stages"][stage]
            with col:
                st.markdown(f"**{label}**")
                st.code(slot.get("text") or slot.get("kind", "empty"), language=None)

        st.divider()
        st.markdown("**Performance report**")
        n = len(schedule["instructions"])
        k = 5
        counters = schedule["counters"]
        base_cycles = n  # ideal CPI=1 baseline for n instructions once pipelined
        t_non = nonpipeline_time(n, k, 1.0)
        t_pipe_ideal = pipeline_time_ideal(n, k, 1.0)
        actual_cycles = counters["cycles"]
        cpi_actual = actual_cycles / n if n else 0
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Instructions", n)
        c2.metric("Total cycles (actual)", actual_cycles)
        c3.metric("Ideal cycles (no hazards)", int(t_pipe_ideal))
        c4.metric("CPI (actual)", f"{cpi_actual:.2f}")
        st.code(
            f"Data-hazard stall cycles: {counters['stall_cycles_data']}\n"
            f"Structural stall cycles:  {counters['stall_cycles_structural']}\n"
            f"Flush (wrong-path) cycles: {counters['flush_cycles']}\n"
            f"Non-pipelined baseline (n x k x t): {t_non:.0f} cycles\n"
            f"Speedup vs. non-pipelined: {speedup(t_non, actual_cycles):.2f}x",
            language=None,
        )
        biggest = max(
            [("data-hazard stalls", counters["stall_cycles_data"]), ("structural stalls", counters["stall_cycles_structural"]),
             ("branch flushes", counters["flush_cycles"])],
            key=lambda p: p[1],
        )
        st.info(f"**Which factor cost this run the most?** {biggest[0]}, at {biggest[1]} extra cycles.")


_FAULT_LABELS = {
    "missing_load_use_stall": "The load-use stall was never inserted - the consumer read the loaded value one cycle too early",
    "broken_branch_flush": "A taken branch's wrong-path instructions were never flushed - they ran to completion",
    "correct": "Nothing is wrong - this run matches the correct machine exactly",
}


def _faulty_missing_load_use(program: dict[int, str], pc0: int, registers: dict[int, int]) -> dict[int, int]:
    """Deliberately-broken simulation: forwards a LOAD's value to an
    immediately-dependent consumer WITHOUT the mandatory stall, exactly as
    if the load-use detection logic were missing. Reads whatever the
    register held BEFORE the load (the load hasn't written it yet) -
    silently wrong, never an exception."""
    regs = dict(registers)
    addrs = sorted(program)
    pending_writes: dict[int, int] = {}
    for i, addr in enumerate(addrs):
        text = program[addr]
        from components.computer_architecture.isa_model import assemble_v2, decode_v2, control_signals_v2
        d = decode_v2(assemble_v2(text))
        control = control_signals_v2(d["opcode"])
        if d["opcode"] == "ADD":
            val = regs.get(d["rs1"], 0) + regs.get(d["rs2"], 0)
        elif d["opcode"] == "SUB":
            val = regs.get(d["rs1"], 0) - regs.get(d["rs2"], 0)
        elif d["opcode"] == "LOAD":
            from components.computer_architecture.pipeline_model import _mem_read
            addr_val = regs.get(d["rs1"], 0) + d["imm"]
            val = _mem_read(program, addr_val)  # the real loaded value - NOT yet visible to the very next instruction in this faulty model
            pending_writes[d["rd"]] = val
            continue
        else:
            continue
        if control.get("RegWrite"):
            regs[d["rd"]] = val
    # Faulty machine now (belatedly, wrongly) commits the load
    regs.update(pending_writes)
    return regs


def _render_diagnosis(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🩺 Diagnose a Broken Pipeline")
    key = f"pipecapstone_{instance_id}_diag"
    fault = config.get("fault", "missing_load_use_stall")
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A colleague's pipeline produced the evidence below. Compare it against what the correct machine (which you've been running all "
            "arc) would produce, and diagnose what's actually wrong before revealing the explanation.",
            why="Every pipeline hazard mechanism you've built is a real design decision that can be implemented incorrectly - being able to spot the symptom is the transferable skill.",
        )
    st.session_state[key] = True

    if fault == "missing_load_use_stall":
        program = {100: "LOAD R1, [20]", 101: "ADD R3, R1, R4"}
        correct = simulate_pipeline(program, 100, forwarding=True, registers={4: 5})
        correct_regs = correct["registers_final"]
        faulty_regs = _faulty_missing_load_use(program, 100, {4: 5})
        st.markdown("**Intended program**")
        st.code("100 LOAD R1, [20]\n101 ADD R3, R1, R4", language=None)
        st.markdown("**Expected final registers (correct machine)**")
        st.code(f"R1={correct_regs.get(1)}, R3={correct_regs.get(3)}", language=None)
        st.markdown("**Actual final registers (colleague's machine)**")
        st.code(f"R1={faulty_regs.get(1, 0)}, R3={faulty_regs.get(3, 0)}", language=None)
        st.caption("Cycle count reported by the colleague's machine: one cycle FEWER than the correct machine used for this same program.")
    else:
        program = {100: "CMP R1, R2", 101: "BEQ #98", 102: "ADD R2, R2, R2", 103: "SUB R3, R3, R3", 200: "AND R4, R4, R4"}
        registers = {1: 5, 2: 5, 3: 9, 4: 0}
        correct = simulate_pipeline(program, 100, forwarding=True, registers=dict(registers))
        # Faulty: branch taken but no flush -> wrong-path ADD/SUB allowed to complete normally, sequentially, ignoring the redirect
        faulty_prog_no_target = {100: "CMP R1, R2", 101: "BEQ #98", 102: "ADD R2, R2, R2", 103: "SUB R3, R3, R3"}
        faulty = simulate_pipeline(faulty_prog_no_target, 100, forwarding=True, registers=dict(registers))
        st.markdown("**Intended program** (BEQ at 101 targets address 200; R1==R2, so it should be TAKEN)")
        st.code("100 CMP R1, R2\n101 BEQ #98      (-> 200 if taken)\n102 ADD R2, R2, R2\n103 SUB R3, R3, R3\n...\n200 AND R4, R4, R4", language=None)
        st.markdown("**Expected final registers (correct machine, branch taken)**")
        st.code(f"R2={correct['registers_final'].get(2)}, R3={correct['registers_final'].get(3)}, R4={correct['registers_final'].get(4)}", language=None)
        st.markdown("**Actual final registers (colleague's machine)**")
        st.code(f"R2={faulty['registers_final'].get(2)}, R3={faulty['registers_final'].get(3)}, R4={faulty['registers_final'].get(4, 0)}", language=None)

    options = list(_FAULT_LABELS.keys())
    diagnosis = st.selectbox("Based on the evidence above, what actually went wrong?", options,
                              format_func=lambda k: _FAULT_LABELS[k], index=None, placeholder="Pick a diagnosis", key=f"{key}_pick")
    if diagnosis is not None:
        if diagnosis == fault:
            st.success(f"Correct diagnosis: {_FAULT_LABELS[fault]}.")
            st.session_state[f"{key}_diagnosed"] = True
        else:
            st.error("Not quite - compare the expected vs. actual registers (and cycle count) field by field against each candidate explanation.")

    if st.session_state.get(f"{key}_diagnosed"):
        interaction_tracking.mark_interacted(instance_id, "pipecapstone")
        st.divider()
        if fault == "missing_load_use_stall":
            st.caption(
                "R3 came out wrong because the consumer read R1 one cycle before the LOAD's data was actually available - exactly the load-use "
                "hazard this arc built a mandatory stall to prevent. The reported cycle count matches: one cycle less than correct, because "
                "the required stall never happened."
            )
            st.markdown("**Repair**: reinstate the load-use hazard check (LOAD in ID/EX, consumer's source register matches) and stall one cycle.")
        else:
            st.caption(
                "R2 and R3 hold wrong values because the wrong-path ADD/SUB were allowed to complete and corrupt real state, instead of being "
                "flushed the instant the branch resolved taken. R4 never got set because the pipeline never actually redirected to address 200."
            )
            st.markdown("**Repair**: when BEQ resolves taken, discard whatever is in IF/ID and ID/EX (flush) and redirect PC to the real target.")
        st.success("✅ Diagnosis complete - the evidence, not a guess, identified the fault.")


def _render_workload(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ Same Pipeline, Four Different Workloads")
    key = f"pipecapstone_{instance_id}_workload"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Four small programs, same pipeline, same configuration. Run each, compare cycles and CPI, then explain in your own words WHY they "
            "differ so much.",
            why="Real workloads aren't identical - a pipeline's performance depends heavily on what kind of code is actually running on it.",
        )
    st.session_state[key] = True

    workloads = {
        "A - Independent arithmetic": {100: "ADD R1,R2,R3", 101: "SUB R4,R5,R6", 102: "AND R7,R2,R3", 103: "ADD R1,R1,R1"},
        "B - Long RAW chain": {100: "ADD R1,R2,R3", 101: "ADD R1,R1,R2", 102: "ADD R1,R1,R2", 103: "ADD R1,R1,R2"},
        "C - Frequent branches": {100: "CMP R1,R2", 101: "BEQ #98", 102: "ADD R3,R3,R3", 200: "CMP R1,R2", 201: "BEQ #98", 202: "SUB R4,R4,R4", 300: "ADD R5,R5,R5"},
        "D - Heavy memory use": {100: "LOAD R1,[20]", 101: "LOAD R2,[21]", 102: "ADD R3,R1,R2", 103: "LOAD R4,[22]"},
    }
    results = {}
    for name, prog in workloads.items():
        sched = simulate_pipeline(prog, min(prog), forwarding=True, shared_memory=False, registers={1: 5, 2: 5})
        n = len(sched["instructions"])
        results[name] = (sched["counters"]["cycles"], sched["counters"]["cycles"] / n if n else 0, sched["counters"])

    cols = st.columns(4)
    for (name, (cycles, cpi, counters)), col in zip(results.items(), cols):
        with col:
            st.markdown(f"**{name}**")
            st.metric("Cycles", cycles)
            st.metric("CPI", f"{cpi:.2f}")
            st.caption(f"stalls={counters['stall_cycles_data']}, flushes={counters['flush_cycles']}")

    explanation = st.text_area("In your own words: why do these four CPI values differ so much, given the SAME pipeline configuration?",
                                key=f"{key}_explain", height=100)
    if explanation.strip():
        interaction_tracking.mark_interacted(instance_id, "pipecapstone")
        guidance_panel.render_observation(
            "Workload A has no dependencies at all (CPI closest to 1). Workload B's every instruction depends on the last, exercising forwarding "
            "on every single cycle. Workload C pays a real flush cost whenever CMP/BEQ resolves taken. Workload D's repeated LOADs each cost "
            "whatever load-use or structural cost applies. Same hardware, very different real-world CPI - performance is a property of the "
            "PROGRAM running on the pipeline, not of the pipeline alone."
        )


def _render_depth_tradeoff(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔬 Should the Slowest Stage Be Split in Two?")
    key = f"pipecapstone_{instance_id}_depth"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "EX is this pipeline's slowest stage. Splitting it into EX1+EX2 could shorten the clock period - see the real number, then weigh it "
            "against real costs.",
            why="This is the arc's final open question: deeper pipelines aren't automatically better, they're a genuine, quantifiable tradeoff.",
        )
    st.session_state[key] = True

    stage_times = config.get("stage_times", {"IF": 2.0, "ID": 1.0, "EX": 3.0, "MEM": 2.0, "WB": 1.0})
    current_clock = clock_period_from_stages(stage_times)
    split_times = dict(stage_times)
    del split_times["EX"]
    split_times["EX1"] = split_times["EX2"] = stage_times["EX"] / 2
    new_clock = clock_period_from_stages(split_times)

    c1, c2 = st.columns(2)
    c1.metric("Current clock period (5 stages)", f"{current_clock:.1f} ns")
    c2.metric("Clock period if EX splits in two (6 stages)", f"{new_clock:.1f} ns")

    choice = st.radio(
        "Is splitting EX into EX1+EX2 simply a better design?",
        ["Yes - a faster clock is always better", "No - it's a real tradeoff: faster clock, but a deeper pipeline with its own new costs"],
        index=None, key=f"{key}_choice",
    )
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, "pipecapstone")
        if choice.startswith("No"):
            guidance_panel.render_success("Correct - every benefit here comes with a real, specific cost.")
        else:
            guidance_panel.render_think_again("The faster clock is real, but so are the costs below - neither side is free.")
        st.markdown("**Benefit**")
        st.code(f"Clock period: {current_clock:.1f} ns -> {new_clock:.1f} ns (every instruction's stages now run faster, cycle for cycle)", language=None)
        st.markdown("**Costs**")
        st.markdown(
            "- One more pipeline register (EX1/EX2), carrying partial ALU state across it\n"
            "- If a branch resolves in EX, splitting EX may push branch resolution later - a LARGER branch penalty, not the same one\n"
            "- Forwarding and hazard-detection logic must now reason about one more pipeline stage\n"
            "- More total instructions in flight at once - fill/drain overhead grows slightly"
        )
        guidance_panel.render_explanation(
            "This is exactly why 'more pipeline stages are always better' is false, and why 'every real processor uses the same five stages' is "
            "also false. Real designs choose their own depth based on exactly this kind of tradeoff, for their own target workloads and technology - "
            "this teaching pipeline's five stages were always a deliberate simplification, never a universal law."
        )
        st.divider()
        st.markdown("**Where this leaves the next question**")
        st.info(
            "This arc's pipeline starts one instruction per cycle, in the ORIGINAL program order, one at a time. A natural next question: "
            "what if the processor could start MULTIPLE instructions every cycle, and what if instructions didn't have to execute in their "
            "original order at all?"
        )
