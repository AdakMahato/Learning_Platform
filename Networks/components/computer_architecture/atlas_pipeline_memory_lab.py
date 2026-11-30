"""ATLAS Pipeline & Memory Lab: the Arc 13 (final capstone) engine for
Phase 4 - the machine is functionally correct, but slower than expected.

    pipeline_fault          - ADD R1,R2,R3 / SUB R4,R1,R5 with forwarding
                            disabled -> real RAW-hazard stall via
                            pipeline_model.simulate_pipeline; diagnose,
                            enable forwarding, re-verify (same output,
                            fewer cycles, lower CPI).
    branch_prediction_scenario - a branch-heavy outcome sequence run
                            through the real 2-bit predictor; change
                            initial state, re-run, compare accuracy.
    cache_scenario          - a real address trace exposing conflict
                            misses via cache_model.run_workload.
    cache_numerical         - AMAT Design A vs. B, then the "does lower
                            AMAT guarantee lower whole-program time?"
                            reasoning question.
    arithmetic_diagnostic   - a real Booth-multiplication fault (a wrong
                            operand genuinely fed into the algorithm).

    Arc 13 (final capstone) Phase 4
          v
    components.computer_architecture.final_capstone_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture import final_capstone_model as fc

_NAMESPACE = "atlaspipemem"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "pipeline_fault")
    renderer = {
        "pipeline_fault": _render_pipeline_fault,
        "branch_prediction_scenario": _render_branch_prediction,
        "cache_scenario": _render_cache_scenario,
        "cache_numerical": _render_cache_numerical,
        "arithmetic_diagnostic": _render_arithmetic_diagnostic,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown atlas_pipeline_memory_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_pipeline_fault(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🏭 Correct, But Slow: Pipeline Stalls")
    key = f"{_NAMESPACE}_{instance_id}_pipe"
    phase = st.session_state.get(f"{key}_phase", "evidence")

    if phase == "evidence":
        nofwd = fc.run_pipeline_scenario(fc.FORWARDING_FAULT_PROGRAM, forwarding=False)
        st.markdown("**Program:** `ADD R1, R2, R3` then `SUB R4, R1, R5`")
        st.code(f"cycles = {nofwd['counters']['cycles']}\nstall_cycles_data = {nofwd['counters']['stall_cycles_data']}\nregisters_final = {nofwd['registers_final']}", language=None)
        st.session_state[f"{key}_nofwd"] = nofwd
        if st.button("Predict the cause", key=f"{key}_p1"):
            st.session_state[f"{key}_phase"] = "predict"
            st.rerun()
    elif phase == "predict":
        st.radio("Why might this take extra cycles?", ["A RAW dependency between the two instructions is being handled by stalling instead of forwarding", "The ALU is simply slow"], index=None, key=f"{key}_pg")
        if st.session_state.get(f"{key}_pg") is not None and st.button("Diagnose", key=f"{key}_p2"):
            st.session_state[f"{key}_phase"] = "diagnose"
            st.rerun()
    elif phase == "diagnose":
        diag = st.radio("Diagnose:", ["Forwarding is disabled for a genuine RAW dependency", "The ALU hardware is broken", "This is a branch misprediction"], index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if diag.startswith("Forwarding is disabled"):
                guidance_panel.render_success("Correct.")
                st.session_state[f"{key}_phase"] = "trace"
                st.rerun()
            else:
                st.warning("The result is correct (just slow) and no branch is involved - look at the stall_cycles_data counter above.")
    elif phase == "trace":
        nofwd = st.session_state[f"{key}_nofwd"]
        st.code(f"RAW dependency: SUB needs R1, which ADD hasn't written back yet\n  -> forwarding unavailable\n  -> stall\n  -> stall_cycles_data = {nofwd['counters']['stall_cycles_data']}", language=None)
        if st.button("Proceed to repair", key=f"{key}_p4"):
            st.session_state[f"{key}_phase"] = "repair"
            st.rerun()
    elif phase == "repair":
        if st.button("Enable forwarding", key=f"{key}_apply"):
            fwd = fc.run_pipeline_scenario(fc.FORWARDING_FAULT_PROGRAM, forwarding=True)
            st.session_state[f"{key}_fwd"] = fwd
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.session_state[f"{key}_phase"] = "verify"
            st.rerun()
    elif phase == "verify":
        nofwd = st.session_state[f"{key}_nofwd"]
        fwd = st.session_state[f"{key}_fwd"]
        st.code(f"without forwarding: {nofwd['counters']['cycles']} cycles, stalls={nofwd['counters']['stall_cycles_data']}\nwith forwarding:    {fwd['counters']['cycles']} cycles, stalls={fwd['counters']['stall_cycles_data']}\nregisters match: {fwd['registers_final'] == nofwd['registers_final']}", language=None)
        if fwd["counters"]["cycles"] <= nofwd["counters"]["cycles"] and fwd["registers_final"] == nofwd["registers_final"]:
            guidance_panel.render_success("✅ Verified - same correct result, fewer cycles, with forwarding enabled.")
        else:
            st.warning("Not yet improved - return to Repair.")


def _render_branch_prediction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔀 Is Branch Prediction the Bottleneck?")
    key = f"{_NAMESPACE}_{instance_id}_bp"
    outcomes = config.get("outcomes", [True, True, True, False, True, True, False, True, True, True])

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A branch-heavy workload's real outcome sequence is about to run through the 2-bit predictor. Predict "
            "whether branch prediction is a MEANINGFUL bottleneck here, before looking at the numbers.",
            why="Don't assume - the evidence below will tell you either way.",
        )
    st.session_state[key] = True

    guess = st.radio("Is branch prediction a meaningful bottleneck for this sequence?", ["Yes, clearly", "No, clearly not", "Need to see the numbers first"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Run predictor", key=f"{key}_run"):
        st.session_state[f"{key}_result"] = fc.run_branch_predictor_scenario(outcomes)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_result"):
        result = st.session_state[f"{key}_result"]
        st.code(f"{result}", language=None)
        guidance_panel.render_explanation("Whether this accuracy actually matters depends on how often branches occur AND the misprediction penalty - the same frequency x penalty reasoning as everywhere else in this course.")


def _render_cache_scenario(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🗃️ A Cache Address Trace")
    key = f"{_NAMESPACE}_{instance_id}_cache"
    addresses = config.get("addresses", [0, 16, 32, 0, 16, 32, 0, 16, 32])

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"This address trace repeatedly touches {sorted(set(addresses))} in a small 2-way cache. Predict "
            "whether you expect mostly hits or mostly misses on the REPEATED accesses.",
            why="Conflict misses are a real, diagnosable pathology - not every miss is compulsory.",
        )
    st.session_state[key] = True

    guess = st.radio("What do you expect for the repeated accesses?", ["Mostly hits - the cache should have this data already", "Mostly misses - conflict misses despite the data having been seen before"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Run the trace", key=f"{key}_run"):
        config_, _ = fc.build_cache_state(dict(address_width=10, cache_capacity_bytes=32, block_size_bytes=16, associativity=1))
        st.session_state[f"{key}_result"] = fc.run_cache_address_trace(addresses, config_)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_result"):
        result = st.session_state[f"{key}_result"]
        st.code(f"{result}", language=None)
        guidance_panel.render_explanation("With only 2 lines and direct mapping, addresses 0/16/32 alias onto the same set, repeatedly evicting each other before reuse - real conflict misses, not compulsory ones.")


def _render_cache_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🧮 AMAT: Design A vs. Design B")
    key = f"{_NAMESPACE}_{instance_id}_amat"
    design_a = {"hit_time": 2, "miss_rate": 0.05, "miss_penalty": 40}
    design_b = {"hit_time": 3, "miss_rate": 0.02, "miss_penalty": 40}

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Design A: hit={design_a['hit_time']}ns, miss rate={design_a['miss_rate']*100:.0f}%, penalty={design_a['miss_penalty']}ns. "
            f"Design B: hit={design_b['hit_time']}ns, miss rate={design_b['miss_rate']*100:.0f}%, penalty={design_b['miss_penalty']}ns. "
            "Predict which has the lower AMAT.",
            why="AMAT = hit_time + miss_rate x miss_penalty - a real formula, not a guess.",
        )
    st.session_state[key] = True

    guess = st.radio("Which design has the lower AMAT?", ["Design A", "Design B"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Calculate", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        cmp = fc.compare_cache_designs(design_a, design_b)
        st.code(f"A = {design_a['hit_time']} + {design_a['miss_rate']}({design_a['miss_penalty']}) = {cmp['amat_a']:.2f} ns\nB = {design_b['hit_time']} + {design_b['miss_rate']}({design_b['miss_penalty']}) = {cmp['amat_b']:.2f} ns", language=None)
        if guess == f"Design {cmp['lower_amat']}":
            guidance_panel.render_success(f"Correct - Design {cmp['lower_amat']} has the lower AMAT.")
        else:
            guidance_panel.render_think_again(f"Design {cmp['lower_amat']} actually has the lower AMAT ({min(cmp['amat_a'], cmp['amat_b']):.2f} ns).")

        guess2 = st.radio("Does the lower AMAT guarantee lower WHOLE-PROGRAM execution time?", ["Yes, always", "No - AMAT is one contribution; other factors (base CPI, other stalls, clock rate) also determine total time"], index=None, key=f"{key}_guess2")
        if guess2 is not None and st.button("Reveal reasoning", key=f"{key}_reveal2"):
            st.session_state[f"{key}_revealed2"] = True
            st.rerun()
        if st.session_state.get(f"{key}_revealed2"):
            if guess2.startswith("No"):
                guidance_panel.render_success("Correct.")
            else:
                guidance_panel.render_think_again("AMAT is only the memory-access contribution - the rest of the machine (base CPI, other stalls, clock rate) still determines whole-program time.")
            guidance_panel.render_explanation("A lower AMAT is a genuinely good sign for the memory system specifically, but 'lower AMAT' and 'faster whole program' are not the same claim - this requires reasoning from the larger machine, not just the cache formula.")


def _render_arithmetic_diagnostic(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("### 🔢 An Arithmetic-Unit Fault")
    key = f"{_NAMESPACE}_{instance_id}_arith"
    phase = st.session_state.get(f"{key}_phase", "evidence")
    multiplicand, multiplier, faulty_multiplier = 7, -6, -5

    if phase == "evidence":
        faulty = fc.run_arithmetic_scenario(multiplicand, multiplier, faulty_multiplier=faulty_multiplier)
        st.markdown(f"**Intended operation:** {multiplicand} x {multiplier} (signed Booth multiplication)")
        st.code(f"final product = {faulty['result']['product']}\nBooth iteration states = {len(faulty['states'])} steps recorded", language=None)
        st.session_state[f"{key}_faulty"] = faulty
        if st.button("Predict the cause", key=f"{key}_p1"):
            st.session_state[f"{key}_phase"] = "predict"
            st.rerun()
    elif phase == "predict":
        st.radio("What's your best guess?", ["The Booth algorithm itself has a bug", "One of the operands actually fed into the multiplier was wrong"], index=None, key=f"{key}_pg")
        if st.session_state.get(f"{key}_pg") is not None and st.button("Diagnose", key=f"{key}_p2"):
            st.session_state[f"{key}_phase"] = "diagnose"
            st.rerun()
    elif phase == "diagnose":
        faulty = st.session_state[f"{key}_faulty"]
        st.code(f"intended_multiplier = {faulty['intended_multiplier']}\nactual_multiplier_used = {faulty['actual_multiplier_used']}", language=None)
        diag = st.radio("Diagnose:", ["The Booth algorithm has a bug", "A register-read/control fault fed the wrong operand into the multiplier"], index=None, key=f"{key}_diag")
        if diag is not None and st.button("Confirm diagnosis", key=f"{key}_p3"):
            if diag.startswith("A register-read"):
                guidance_panel.render_success("Correct - the algorithm itself is fine; the wrong VALUE was supplied to it.")
                st.session_state[f"{key}_phase"] = "verify"
                st.rerun()
            else:
                st.warning("Compare intended_multiplier against actual_multiplier_used above - the algorithm's own steps are internally consistent.")
    elif phase == "verify":
        if st.button("Repair: supply the correct operand and re-run", key=f"{key}_apply"):
            correct = fc.run_arithmetic_scenario(multiplicand, multiplier)
            st.session_state[f"{key}_correct"] = correct
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        if st.session_state.get(f"{key}_correct"):
            correct = st.session_state[f"{key}_correct"]
            st.code(f"repaired product = {correct['result']['product']} (reference = {correct['reference_result']}, verified={correct['verified']})", language=None)
            if correct["verified"]:
                guidance_panel.render_success(f"✅ Verified - {multiplicand} x {multiplier} = {correct['result']['product']}, matching the independently-computed reference.")
