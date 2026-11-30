"""TOC-2.3: learner-driven memory design across multiple cases - the
divisible-by-three discovery, the Memory Budget constraint, the finite-vs-
short-input and finite-does-not-mean-two demonstrations, over-compression
(exactly two a's) and under-compression (the Memory Debugger), and the
"one state, many histories" consolidation (Arc 2 spec S20-S30).

Modes via config["mode"]:
    "discover_case"            - plain-language discovery of remainder
                                 0/1/2 for the divisible-by-3 case, modulo
                                 introduced only afterward, as optional
                                 vocabulary.
    "memory_budget"            - "you may use only N memory situations."
    "finite_growth"            - finite-state != short input, and
                                 finite != two states.
    "over_compression"         - exactly-two-a's: 3+ a's collapse into
                                 MORE_THAN_TWO, with a real history-
                                 convergence visual.
    "under_compression"        - the Memory Debugger: a deliberately
                                 broken 2-state design is shown failing.
    "one_state_many_histories" - generic consolidation.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_memory_model as mm, toc_tokens

_NAMESPACE = "toc_memory_workbench"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "discover_case": _render_discover_case,
        "memory_budget": _render_memory_budget,
        "finite_growth": _render_finite_growth,
        "over_compression": _render_over_compression,
        "under_compression": _render_under_compression,
        "one_state_many_histories": _render_one_state_many_histories,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown memory_design_workbench mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Discover the divisible-by-3 case -----------------------------------


def _render_discover_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case = mm.DIV3_CASE
    machine = mm.MACHINE_DIV3

    st.markdown("#### 🔢 A New Case: Divisible by Three")
    st.markdown(
        "Binary strings containing a number of 1s that is divisible by 3 - like 0, 3, 6, 9, ... 1s."
    )
    st.code("0 ones, 3 ones, 6 ones, 9 ones, ...", language=None)

    guess = st.number_input(
        "How many different memory situations do you think the machine could need?",
        min_value=1, max_value=10, value=1, step=1, key=f"{instance_id}_guess",
    )
    if st.button("Check my guess", key=f"{instance_id}_check"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.ensure_case(case)
        case_file.set_relevant_information(case.id, "the remainder when the number of 1s seen so far is divided by 3")
        case_file.set_memory_size_estimate(case.id, len(machine.states))
        for s in machine.states:
            case_file.set_state_meaning(case.id, s.name, s.meaning)
        st.markdown("**Here is why 3 situations are exactly enough:**")
        st.markdown(
            "When we divide the number of 1s seen so far by 3, only the **remainder** matters "
            "for deciding whether the count is divisible by 3 - the remainder is always 0, 1, or 2."
        )
        rows = []
        for count in range(7):
            rows.append(f"{count} ones → remainder {count % 3}")
        st.code("\n".join(rows), language=None)
        st.markdown(
            "So the machine needs exactly **3** memory situations: remainder 0, remainder 1, "
            "remainder 2."
        )
        st.caption(
            "The formal word for this idea is **modulo** - \"count mod 3\" means exactly "
            "\"the remainder when count is divided by 3.\" It is optional vocabulary; the "
            "remainder idea itself is what matters."
        )
        if int(guess) == 3:
            st.success("Your guess of 3 was exactly right!")

    if is_complete(instance_id):
        st.caption("✓ Discovered the remainder-based memory for divisibility by 3.")


# --- Memory budget --------------------------------------------------------


def _render_memory_budget(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case_id = config.get("case_id", "case_a")
    budget = config.get("budget", 2)
    machine = mm.ALL_MACHINES[case_id]
    case = mm.ALL_MEMORY_CASES[case_id]

    st.markdown("#### 💰 Memory Budget")
    st.caption(
        "These memory situations are a conceptual model. They are not individual physical "
        "memory cells or bits."
    )
    st.markdown(f"**You may use only {budget} memory situation{'s' if budget != 1 else ''}.**")
    st.markdown(f"Language: {_case_description(case)}")

    guess = st.radio(f"Is a budget of {budget} enough for this language?", ["Yes", "No"],
                      key=f"{instance_id}_guess", index=None)
    if st.button("Reveal", key=f"{instance_id}_reveal") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.ensure_case(case)
        actual_needed = len(machine.states)
        case_file.set_memory_size_estimate(case_id, actual_needed)
        enough = budget >= actual_needed
        st.markdown(f"This language's memory design actually needs **{actual_needed}** situations:")
        for s in machine.states:
            st.markdown(f"- **{s.name}** — {s.meaning}")
            case_file.set_state_meaning(case_id, s.name, s.meaning)
        if (guess == "Yes") == enough:
            st.success(f"Correct — a budget of {budget} is {'enough' if enough else 'NOT enough'}.")
        else:
            st.warning(f"Actually, a budget of {budget} is {'enough' if enough else 'not enough'}.")

    if is_complete(instance_id):
        st.caption("✓ Reasoned about a memory budget.")


def _case_description(case) -> str:
    from components.theory_of_computation import toc_model as m
    return m.describe_rule(case.hidden_rule)


# --- Finite growth / finite != two ----------------------------------------


def _render_finite_growth(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case_id = config.get("case_id", "case_a")
    machine = mm.ALL_MACHINES[case_id]

    st.markdown("#### ♾️ Finite-State Does Not Mean Short Input")
    lengths = [10, 100, 1_000, 1_000_000]
    st.markdown("**Input length vs. number of possible memory situations:**")
    for n in lengths:
        sample = ("01" * ((n // 2) + 1))[:n]
        visited = {step["next_state"] for step in machine.run_trace(sample)}
        st.markdown(f"input length **{n:,}** → memory situations available: **{len(machine.states)}** "
                    f"(visited: {len(visited)})")
    st.caption("The input can become arbitrarily long. What stays finite is the collection of possible memory states.")

    st.divider()
    st.markdown("#### 🔢 Finite Does Not Mean Two")
    st.markdown("A *finite* collection can contain 2 states, 3 states, 4 states, 10 states, even 100 states.")
    st.code("2 states — finite\n3 states — finite\n4 states — finite\n10 states — finite\n100 states — finite", language=None)

    choice = st.radio("\"Finite-state\" means:", ["The machine always has exactly two states",
                                                    "The machine has some fixed, finite number of states (could be 2, 3, 100, ...)"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "fixed, finite number" in choice:
            st.success("Correct.")
        else:
            st.warning("Not quite - finite just means a fixed, countable collection, not specifically two.")

    if is_complete(instance_id):
        st.caption("✓ Distinguished finite-state from short-input and from two-state.")


# --- Over-compression: exactly two a's ------------------------------------


def _render_over_compression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = mm.MACHINE_EXACTLY_TWO
    case_file.ensure_case(mm.ALL_MEMORY_CASES["case_c"])

    st.markdown("#### 🗜️ Do We Need a Situation for Every Count?")
    st.markdown("Target: strings containing **exactly two** a's.")
    counts_line = ", ".join(str(c) for c in range(7)) + ", ..."
    st.code(counts_line, language=None)

    choice = st.radio(
        "Once we have seen more than two a's, does the exact count still matter for \"exactly two\"?",
        ["Yes, we still need to track the exact count", "No, any count above two behaves the same from here on"],
        key=f"{instance_id}_pred", index=None,
    )
    if st.button("Reveal", key=f"{instance_id}_reveal") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct = "No" in choice
        if correct:
            st.success("Correct — once the count exceeds two, no future input can bring it back down.")
        else:
            st.warning("Actually, once the count exceeds two, it can never become exactly two again.")

        st.markdown("**History convergence:**")
        col1, col2 = st.columns(2)
        with col1:
            st.caption("These histories:")
            for h in ["aa", "aba", "aab"]:
                toc_tokens.render_token_strip(h)
            st.markdown("↓")
            with st.container(border=True):
                st.markdown("**TWO**")
        with col2:
            st.caption("These histories:")
            for h in ["aaaa", "baaba", "aaaab"]:
                toc_tokens.render_token_strip(h)
            st.markdown("↓")
            with st.container(border=True):
                st.markdown("**MORE_THAN_TWO**")
        st.caption("3, 4, 5, 6, ... a's can all be represented by MORE_THAN_TWO.")

    if is_complete(instance_id):
        st.caption("✓ Discovered that counts above two can be compressed into one situation.")


# --- Under-compression: the Memory Debugger -------------------------------


def _render_under_compression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    from components.theory_of_computation import toc_model as m
    case_file.ensure_case(mm.ALL_MEMORY_CASES["case_c"])

    st.markdown("#### 🐞 The Memory Debugger: Too Little Memory")
    st.markdown(
        "Here is a candidate design for \"exactly two a's\" that uses only **2** memory "
        "situations:"
    )
    for s in mm.BROKEN_MACHINE_ONE_PLUS.states:
        st.markdown(f"- **{s.name}** — {s.meaning}")

    a, b = "a", "aa"
    st.markdown(f"**History A:** `{a}`  ·  **History B:** `{b}`")
    state_a = mm.BROKEN_MACHINE_ONE_PLUS.state_after(a)
    state_b = mm.BROKEN_MACHINE_ONE_PLUS.state_after(b)
    st.markdown(f"Under this design, A reaches **{state_a}** and B reaches **{state_b}**.")

    continuation = st.selectbox("Pick a continuation to test with:", ["", "a", "b"],
                                 format_func=lambda c: c if c else "(end the string here)",
                                 key=f"{instance_id}_cont")
    if st.button("Test this continuation", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        rule = mm.ALL_MEMORY_CASES["case_c"].hidden_rule
        result_a = m.evaluate_rule(a + continuation, rule)
        result_b = m.evaluate_rule(b + continuation, rule)
        label_a = "BELONGS" if result_a else "DOES NOT BELONG"
        label_b = "BELONGS" if result_b else "DOES NOT BELONG"
        case_file.record_tested_continuation("case_c", a, b, continuation, result_a != result_b)
        st.markdown(f"`{a}{continuation}` → **{label_a}**  ·  `{b}{continuation}` → **{label_b}**")
        if result_a != result_b:
            st.error(
                f"Your memory summary merged two histories that the future actually needs to "
                f"distinguish. Both reached '{state_a}', but they need different correct answers "
                f"here. The missing information: whether exactly one or exactly two a's have "
                f"been seen - '1+' throws that distinction away."
            )
        else:
            st.info("This particular continuation didn't expose a difference - try another one.")

    st.caption(
        "Repair: give ONE and TWO separate memory situations instead of merging them into "
        "'1+'. That is exactly MACHINE_EXACTLY_TWO's own design."
    )

    if is_complete(instance_id):
        st.caption("✓ Found and diagnosed an insufficient memory design.")


# --- One state, many histories --------------------------------------------


def _render_one_state_many_histories(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = mm.MACHINE_EVEN_ODD
    histories = ["1", "01", "111", "10101"]

    st.markdown("#### 🧩 One State, Many Histories")
    st.markdown("A state does not uniquely identify the full input history.")
    for h in histories:
        state = machine.state_after(h)
        toc_tokens.render_token_strip(h)
        st.caption(f"→ {state}")

    choice = st.radio("\"Same state\" means:", ["Same history", "Same relevant memory situation, not necessarily the same history"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "not necessarily" in choice:
            st.success("Correct.")
        else:
            st.warning("Not quite - many different histories can share one state.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed that shared states don't imply shared histories.")
