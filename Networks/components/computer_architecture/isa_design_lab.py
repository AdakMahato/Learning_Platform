"""ISA Design Lab: the Arc 5 engine for Experiences 5.8-5.10.

    instruction_density - 5.8: the SAME task done two ways - several
                           simple instructions vs. one denser, more
                           capable instruction - counted and compared
                           honestly, as a real tradeoff, not a verdict.
    risc_cisc_compare    - 5.9: RISC and CISC presented as two real,
                           still-coexisting DESIGN TENDENCIES (never
                           "good" vs "bad"), using this course's own
                           teaching ISA as one labelled data point.
    isa_as_contract      - 5.10: the ISA is what software can rely on
                           (opcodes' meanings, formats, visible state);
                           HOW it's implemented underneath (single-cycle,
                           multi-step-sequenced as this course built it,
                           or something else entirely) is free to vary
                           as long as that contract holds.

TECHNOLOGY NOTE: comparisons here are inherently tabular (two designs,
several dimensions) - st.columns/st.table communicate this directly and
accessibly; a diagram would need to invent visual encoding for something
a table already states unambiguously.

    Arc 5 experiences 5.8-5.10
          v
    components.computer_architecture.isa_model (v1 + v2, both cited directly)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "instruction_density")
    renderer = {
        "instruction_density": _render_density,
        "risc_cisc_compare": _render_compare,
        "isa_as_contract": _render_contract,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown isa_design_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "isadesign")


# --- Experience 5.8: instruction density ----------------------------------


def _render_density(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚖️ Fewer, Denser Instructions vs. More, Simpler Ones")
    key = f"isadesign_{instance_id}_density"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "The task: compute R1 <- 4 x R2, using only this course's real teaching ISA. Work out how many instructions it actually takes, using only ADD/ADDI - there is no MUL instruction here.",
            why="Counting real instructions for a real task is how 'instruction density' stops being an abstract phrase and becomes something you can measure.",
        )
    st.session_state[key] = True

    n_guess = st.number_input("How many instructions does R1 <- 4 x R2 take, using only ADD (no MUL)?", min_value=1, value=1, step=1, key=f"{key}_guess")
    if st.button("Reveal one real solution", key=f"{key}_reveal"):
        interaction_tracking.mark_interacted(instance_id, "isadesign")
        st.session_state[f"{key}_revealed"] = True
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        st.code("ADD R1, R2, R2     ; R1 <- 2 x R2\nADD R1, R1, R1     ; R1 <- 2 x (2 x R2) = 4 x R2", language=None)
        if int(n_guess) == 2:
            guidance_panel.render_success("Exactly 2 - doubling twice reaches x4 without ever needing a multiply instruction at all.")
        else:
            guidance_panel.render_think_again("It only takes 2 ADD instructions - repeated doubling reaches x4 without any dedicated multiply hardware.")

        st.divider()
        st.markdown("**Now the OTHER design: imagine this ISA had a MUL instruction**")
        st.code("MUL R1, R2, #4     ; R1 <- R2 x 4, in one instruction", language=None)
        c1, c2 = st.columns(2)
        with c1:
            st.metric("This course's real ISA", "2 instructions")
            st.caption("...but every instruction is one this machine's simple ALU already does - no new hardware needed.")
        with c2:
            st.metric("A MUL-equipped ISA", "1 instruction")
            st.caption("...but MUL needs real multiplier hardware - genuinely more complex circuitry than an adder.")
        guidance_panel.render_explanation(
            "This is the actual tradeoff, with no value judgment attached: a denser instruction set can express the same task in FEWER instructions, at the cost of needing more capable (and more complex, more expensive to build correctly) hardware to execute each one. "
            "A sparser instruction set needs MORE instructions per task, but every one of them stays simple to build and verify. Neither direction is 'better' in general - they are different, real, defensible design points."
        )

    if config.get("show_second_computation", True) and st.session_state.get(f"{key}_revealed"):
        st.divider()
        st.markdown("**Try a second, harder count yourself: R1 ← 6 × R2**")
        st.caption("Doubling alone reaches 2x, 4x, 8x - not 6x. This one needs an extra idea.")
        n_guess2 = st.number_input("How many ADD instructions does R1 <- 6 x R2 take (you may use a scratch register)?", min_value=1, value=1, step=1, key=f"{key}_guess2")
        if st.button("Reveal this one too", key=f"{key}_reveal2"):
            st.session_state[f"{key}_revealed2"] = True
            st.rerun()
        if st.session_state.get(f"{key}_revealed2"):
            st.code(
                "ADD R1, R2, R2     ; R1 <- 2 x R2\n"
                "ADD R3, R1, R1     ; R3 <- 2 x (2 x R2) = 4 x R2   (a SCRATCH register - not the final answer yet)\n"
                "ADD R1, R3, R1     ; R1 <- 4xR2 + 2xR2 = 6 x R2",
                language=None,
            )
            if int(n_guess2) == 3:
                guidance_panel.render_success("Exactly 3 - and this one genuinely needs a scratch register (R3) to hold 4xR2 while 2xR2 is still needed, unlike the x4 case above.")
            else:
                guidance_panel.render_think_again("It takes 3 ADD instructions - reaching 6x needs an intermediate 4xR2 held in a scratch register, then added to the still-needed 2xR2.")
            guidance_panel.render_explanation(
                "Counting real instructions for a real task is what makes 'instruction density' something you can measure, not just a phrase - and different multipliers can need a genuinely different NUMBER of instructions, not always the same count as the x4 case."
            )

    if config.get("show_second_example", True) and st.session_state.get(f"{key}_revealed"):
        st.divider()
        st.markdown("**A second real example already inside this course's own ISA**")
        st.code(
            "This ISA's LOAD/STORE:      LOAD R1, [20]         (must load into a register FIRST)\n"
            "                             ADD  R2, R1, R3        (THEN operate on it)\n\n"
            "A hypothetical denser ISA:  ADD  R2, [20], R3      (operate DIRECTLY on a memory operand, one instruction)",
            language=None,
        )
        st.caption("This course's ISA made the first choice on purpose (a 'load-store' design) - every ALU operation only ever touches registers, never memory directly. That's a real, deliberate design decision you've been using since Arc 4, now named.")


# --- Experience 5.9: RISC vs CISC, as tendencies --------------------------

_ROWS = [
    ("Typical instruction length", "Fixed (every instruction the same width)", "Often variable (common operations shorter, rare ones longer)"),
    ("Where ALU operands may live", "Registers only (load-store design)", "Registers OR memory directly"),
    ("Instructions needed per task (typically)", "More, but each stays simple", "Fewer, but some are more complex to build"),
    ("Decode complexity", "Simpler - one fixed layout to interpret", "More complex - several possible layouts"),
    ("This course's own teaching ISA", "Matches this tendency (fixed 16-bit width, load-store, simple opcodes)", "—"),
    ("Real-world examples (as of this course)", "ARM, RISC-V", "x86 (historically)"),
]


def _render_compare(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧭 RISC and CISC: Two Real Tendencies, Not a Winner and a Loser")
    key = f"isadesign_{instance_id}_compare"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Read the comparison below, then decide: is one of these tendencies simply better than the other?",
            why="It's tempting to treat 'more instructions' as automatically worse, or 'denser hardware' as automatically better - neither framing survives contact with how these machines are actually used and built today.",
        )
    st.session_state[key] = True

    st.markdown("**RISC tendency** (Reduced Instruction Set Computer) vs. **CISC tendency** (Complex Instruction Set Computer)")
    for label, risc, cisc in _ROWS:
        c0, c1, c2 = st.columns([1.2, 1, 1])
        c0.markdown(f"**{label}**")
        c1.caption(risc)
        c2.caption(cisc)

    answer = st.radio(
        "Is it accurate to say 'RISC is simply the better design'?",
        [
            "Yes - fewer, simpler instructions is always the correct choice",
            "No - they're different tendencies with real tradeoffs; both remain in genuine, successful use, and modern chips often blend techniques from each",
        ],
        key=f"{key}_verdict", index=None,
    )
    if answer is not None:
        interaction_tracking.mark_interacted(instance_id, "isadesign")
        if answer.startswith("No"):
            guidance_panel.render_success(
                "Correct. Modern high-performance x86 chips (a historically CISC-tendency design) internally translate their own instructions into simpler, RISC-like micro-operations before executing them - the two tendencies aren't even fully separate in practice anymore."
            )
        else:
            guidance_panel.render_think_again(
                "Neither tendency is a universal 'winner' - CISC-tendency designs remain enormously successful (x86 dominates many markets), and RISC-tendency designs remain enormously successful (ARM dominates mobile, RISC-V is growing fast). The right choice depends on the actual constraints: power budget, compiler maturity, workload, manufacturing cost, and more."
            )
    guidance_panel.render_explanation(
        "This course's own teaching ISA leans RISC in every design choice it made: fixed-width instructions, a strict load-store split, and simple, single-purpose opcodes. That was a genuine, stated design decision for THIS teaching computer (see Arc 4's ISA header) - not a claim that this is the only correct way to build one."
    )


# --- Experience 5.10: ISA as contract --------------------------------------


def _render_contract(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📜 The ISA Is a Contract, Not an Implementation")
    key = f"isadesign_{instance_id}_contract"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Arc 4 built ONE specific implementation of this ISA - fetch, then decode, then a multi-step sequenced execute (T0, T1, T2...). Predict: could a completely different internal implementation run the EXACT SAME compiled program and still be considered 'the same machine' from software's point of view?",
            why="Software is written once against the ISA - it should keep working even if the hardware underneath it is later rebuilt completely differently.",
        )
    st.session_state[key] = True

    prediction = st.radio(
        "Could a different internal implementation (say, one that computes a LOAD's effective address and reads memory in the same cycle, instead of two separate sequenced steps) still correctly run the identical program?",
        [
            "Yes - as long as the final register/memory outcomes match what every opcode's specification promises",
            "No - changing the internal timing changes what the program actually computes",
        ],
        key=f"{key}_predict", index=None,
    )
    if prediction is not None:
        interaction_tracking.mark_interacted(instance_id, "isadesign")
        if prediction.startswith("Yes"):
            guidance_panel.render_success(
                "Correct. The T0/T1/T2 timing table from Experience 4.8 is ONE valid implementation choice - not part of what the ISA itself promises. A faster implementation that reached the identical final state through fewer or reordered internal steps would be an equally valid implementation of the SAME ISA."
            )
        else:
            guidance_panel.render_think_again(
                "The specific timing (how many internal steps, in what order) is an IMPLEMENTATION detail. What the ISA actually promises is only the final, visible outcome - which registers/memory change, and to what - not the internal path taken to get there."
            )

    st.divider()
    st.markdown("**What the contract covers, precisely**")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**The ISA PROMISES (must never silently change):**")
        st.markdown("- What each opcode means\n- Instruction format / field widths\n- Visible register and memory semantics\n- Addressing mode behavior")
    with c2:
        st.markdown("**Free to vary underneath (NOT part of the contract):**")
        st.markdown("- Number of internal cycles per instruction\n- Whether stages overlap (pipelining - not yet covered)\n- Physical circuit design\n- Clock speed")
    guidance_panel.render_explanation(
        "This is exactly why a program compiled once can keep running correctly on a completely redesigned, much faster processor released years later, as long as that processor still honors the same ISA contract - the compiled program never had to know, or care, how any instruction was actually carried out underneath."
    )
