"""TOC-2.5: the Arc 2 capstone - the 8-step Final Memory-Design Workbench
on an unfamiliar case, the structured state-meaning check, formal
consolidation (transition/execution/accept-reject/starting state/FSM),
the FSM misconception, light formalization, an optional graph preview,
and the Arc 3 bridge (spec S38-S50, S78-S80).

Modes via config["mode"]:
    "workbench"           - the 8-step guided memory-design challenge.
    "state_meaning_check"  - structured "what does this state mean, and
                             why is it relevant" check.
    "consolidation"        - transition / execution / accept-reject /
                             starting-state recap with a real trace.
    "fsm_definition"       - formal FSM definition + the "short input"
                             misconception, one more time, explicitly.
    "light_formalization"  - the four required FSM ingredients.
    "graph_preview"        - optional formal graph, semantic labels first.
    "bridge"               - the Arc 3 hand-off.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_memory_model as mm, toc_model as m, toc_tokens

_NAMESPACE = "toc_capstone"
_TOTAL_STEPS = 8


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "workbench": _render_workbench,
        "state_meaning_check": _render_state_meaning_check,
        "consolidation": _render_consolidation,
        "fsm_definition": _render_fsm_definition,
        "light_formalization": _render_light_formalization,
        "graph_preview": _render_graph_preview,
        "bridge": _render_bridge,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown memory_capstone mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- The 8-step workbench --------------------------------------------------


def _workbench_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_workbench_instances", {}).setdefault(
        instance_id, {"step": 1, "done_steps": set()}
    )


def _render_workbench(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case = mm.ENDS01_CASE
    machine = mm.MACHINE_ENDS01
    case_file.ensure_case(case)
    state = _workbench_state(instance_id)
    step = state["step"]

    st.markdown(f"#### 🧭 Final Memory-Design Workbench — Step {step} of {_TOTAL_STEPS}")
    st.markdown(f"**Unfamiliar language:** binary strings whose last two symbols are 01.")
    st.caption(f"Alphabet: Σ = {{{', '.join(case.alphabet)}}}")
    st.progress(step / _TOTAL_STEPS)

    ok = _render_step(step, instance_id, machine)
    if ok:
        state["done_steps"].add(step)

    nav1, nav2 = st.columns(2)
    # NOTE: these keys are deliberately NOT "{instance_id}_next"/"_previous" -
    # instance_id defaults to "{mission_id}_{stage_index}", the exact same
    # string mission_ui.render_navigation uses as its own key_prefix, so
    # "_next" would collide with the mission's own Next button key.
    if nav1.button("◀ Previous step", key=f"{instance_id}_wb_prev", disabled=step == 1):
        state["step"] = step - 1
        st.rerun()
    can_advance = step in state["done_steps"]
    if step < _TOTAL_STEPS:
        if nav2.button("Next step ▶", key=f"{instance_id}_wb_next", disabled=not can_advance):
            state["step"] = step + 1
            st.rerun()
    else:
        if can_advance:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.success("✓ Completed the Final Memory-Design Workbench.")


def _render_step(step: int, instance_id: str, machine: mm.MemoryMachine) -> bool:
    key = f"{instance_id}_s{step}"
    if step == 1:
        st.markdown("**Step 1 — What information matters?**")
        choice = st.radio("As symbols arrive, what does the machine actually need to track?",
                           ["The entire input read so far", "The total number of 1s seen",
                            "The most recent one or two symbols", "Only the very first symbol"],
                           key=key, index=None)
        if choice is None:
            return False
        if choice == "The most recent one or two symbols":
            st.success("Right - only recent symbols can affect whether the string ends in 01.")
        else:
            st.info("Consider: does anything from early in the string still matter once we're near the end?")
        return True

    if step == 2:
        st.markdown("**Step 2 — What can be forgotten?**")
        choice = st.radio("What can safely be forgotten?",
                           ["The exact total count of 0s and 1s seen throughout",
                            "Whether the most recent symbol was 0 or 1",
                            "Nothing can be forgotten"],
                           key=key, index=None)
        if choice is None:
            return False
        if "exact total count" in choice:
            st.success("Right - the running totals never affect whether the ending becomes 01.")
        else:
            st.info("Think about whether a total count from early in the string changes the ending.")
        return True

    if step == 3:
        st.markdown("**Step 3 — How many distinct memory situations are required?**")
        guess = st.number_input("Your guess:", min_value=1, max_value=10, value=1, step=1, key=key)
        if st.button("Reveal", key=f"{key}_reveal"):
            st.markdown(f"Exactly **{len(machine.states)}** are required:")
            for s in machine.states:
                st.markdown(f"- **{s.name}** — {s.meaning}")
            st.caption(
                "Even 'nothing read yet' turns out to behave exactly like 'most recent symbol "
                "was 1' - both are just waiting for a 0 - so they share one situation."
            )
            if int(guess) == len(machine.states):
                st.success("Your guess was exactly right!")
            st.session_state[f"{key}_revealed"] = True
        return st.session_state.get(f"{key}_revealed", False)

    if step == 4:
        st.markdown("**Step 4 — Give each state a semantic meaning.**")
        st.caption("Match each state name to its correct meaning.")
        meanings = [s.meaning for s in machine.states]
        all_correct = True
        for s in machine.states:
            picked = st.selectbox(f"What does **{s.name}** mean?", meanings, key=f"{key}_{s.name}", index=None,
                                   placeholder="choose the matching meaning...")
            if picked is None:
                all_correct = False
            elif picked != s.meaning:
                all_correct = False
                st.warning(f"Not quite for {s.name}.")
        if all_correct:
            st.success("All three states correctly matched to their meanings.")
        return all_correct

    if step == 5:
        st.markdown("**Step 5 — Test state updates on symbols.**")
        pairs = [("WAITING", "0"), ("SAW_ZERO", "1"), ("JUST_COMPLETED", "1")]
        all_answered = True
        for (s, sym) in pairs:
            pred = st.selectbox(f"{s} + '{sym}' →", machine.state_names(), key=f"{key}_{s}_{sym}", index=None,
                                 placeholder="predict...")
            if pred is None:
                all_answered = False
            else:
                actual = machine.transition[(s, sym)]
                st.markdown(("✅ Correct" if pred == actual else f"❌ Actually {actual}") + f" — {s}+{sym}→{actual}")
        return all_answered

    if step == 6:
        st.markdown("**Step 6 — Test a longer input.**")
        test_input = "100101"
        trace = machine.run_trace(test_input)
        position = st.slider("Scrub through the execution:", 0, len(trace) - 1, 0, key=key)
        step_data = trace[position]
        st.markdown(f"Read so far: `{test_input[:position] or '(nothing yet)'}`")
        st.markdown(f"Current memory: **{step_data['next_state']}**")
        if position == len(trace) - 1:
            verdict = "ACCEPT" if step_data["next_state"] in machine.accept else "REJECT"
            expected = "ACCEPT" if m.evaluate_rule(test_input, mm.ENDS01_CASE.hidden_rule) else "REJECT"
            st.info(f"Final memory: {step_data['next_state']} → {verdict} (matches Arc 1 membership: {expected})")
            return True
        return False

    if step == 7:
        st.markdown("**Step 7 — Deliberately try to break the memory summary.**")
        st.markdown("What if WAITING and SAW_ZERO were merged into one situation?")
        cont = st.selectbox("Pick a continuation to test the merged design with:", ["1", "0"], key=key)
        if st.button("Test", key=f"{key}_test"):
            # WAITING and SAW_ZERO disagree on reading '1': WAITING+1->WAITING (reject-track),
            # SAW_ZERO+1->JUST_COMPLETED (accept). Any continuation from these two histories
            # that reads a final '1' exposes the merge as broken.
            history_waiting, history_sawzero = "1", "0"  # reach WAITING and SAW_ZERO respectively
            result_a = m.evaluate_rule(history_waiting + cont, mm.ENDS01_CASE.hidden_rule)
            result_b = m.evaluate_rule(history_sawzero + cont, mm.ENDS01_CASE.hidden_rule)
            st.markdown(f"`{history_waiting}{cont}` → {'BELONGS' if result_a else 'DOES NOT BELONG'}  ·  "
                        f"`{history_sawzero}{cont}` → {'BELONGS' if result_b else 'DOES NOT BELONG'}")
            if result_a != result_b:
                st.error("Merging WAITING and SAW_ZERO loses necessary information - this continuation proves it.")
                st.session_state[f"{key}_broke_it"] = True
            else:
                st.info("Try the other continuation.")
        return st.session_state.get(f"{key}_broke_it", False)

    if step == 8:
        st.markdown("**Step 8 — Repair.**")
        st.success(
            "Keeping WAITING and SAW_ZERO separate (the real 3-state design) survives every test. "
            "This is your finished memory design for 'ends in 01'."
        )
        case_file.set_relevant_information("case_ends01", "the most recent one or two symbols read (specifically, whether a 0 has just been read that a following 1 would complete)")
        case_file.set_memory_size_estimate("case_ends01", len(machine.states))
        for s in machine.states:
            st.markdown(f"- **{s.name}** — {s.meaning}")
            case_file.set_state_meaning("case_ends01", s.name, s.meaning)
        return True

    return False


# --- State-meaning structured check ---------------------------------------


def _render_state_meaning_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = mm.MACHINE_ENDS01
    case_file.ensure_case(mm.ENDS01_CASE)

    st.markdown("#### 📝 Final State-Meaning Check")
    st.caption("For each state, confirm what it means and why it matters.")
    all_ok = True
    for s in machine.states:
        with st.container(border=True):
            st.markdown(f"**State:** {s.name}")
            picked_meaning = st.text_area(f"Means (your words):", key=f"{instance_id}_{s.name}_meaning", height=60)
            if not picked_meaning.strip():
                all_ok = False
    submitted = st.button("Submit", key=f"{instance_id}_submit")
    if submitted and all_ok:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded. Here is the reference meaning for each state, to compare against your own:")
        for s in machine.states:
            st.markdown(f"- **{s.name}** — {s.meaning}")
    elif submitted and not all_ok:
        st.warning("Write a meaning for every state before submitting.")

    if is_complete(instance_id):
        st.caption("✓ Completed the state-meaning check.")


# --- Formal consolidation --------------------------------------------------


def _render_consolidation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = mm.MACHINE_ENDS01
    case_file.ensure_case(mm.ENDS01_CASE)
    test_input = "0101"

    st.markdown("#### 📐 Transition, Execution, Accept / Reject")
    st.markdown("**Transition:** the change from one state to another caused by processing an input symbol.")
    st.code("current state  +  symbol  →  next state", language=None)

    st.markdown("**Execution (run):** the sequence of steps the machine performs while processing an input.")
    trace = machine.run_trace(test_input)
    rows = ["Step   Symbol   State"]
    rows.append(f"Start    —      {trace[0]['next_state']}")
    for t in trace[1:]:
        rows.append(f"{t['position']}      {t['symbol']}       {t['next_state']}")
    st.code("\n".join(rows), language=None)
    st.caption("A trace is simply a record of the steps that happened.")

    final_state = trace[-1]["next_state"]
    st.markdown(
        "**Accept / Reject:** at the end of the input, the machine uses its final state to decide "
        "whether the string belongs to the target language."
    )
    verdict = "ACCEPT" if final_state in machine.accept else "REJECT"
    st.info(f"Final state: {final_state} → {verdict}")

    st.markdown(
        "**Starting state:** before reading any input, the machine starts in one particular state."
    )
    st.caption(f"For this language: {machine.start} — {machine.meaning_of(machine.start)}")

    if st.button("Mark reviewed", key=f"{instance_id}_done"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Reviewed transition/execution/accept-reject/starting state.")


# --- FSM definition ---------------------------------------------------------


def _render_fsm_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🧠 Finite-State Machine")
    st.info(
        "A **finite-state machine** is a machine that reads input one symbol at a time and "
        "keeps track of one state from a fixed finite collection of possible states."
    )
    st.markdown(
        "- **input** — read one symbol at a time\n"
        "- **state** — current memory summary\n"
        "- **finite** — a fixed, finite collection of states\n"
        "- **transition** — a defined state update"
    )
    choice = st.radio("\"Finite-state\" means:",
                       ["Only short inputs can be processed", "Only finitely many possible states exist, regardless of input length"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "finitely many" in choice:
            st.success("Correct.")
        else:
            st.warning("Not quite - input length can grow without bound; only the state collection is fixed.")

    if is_complete(instance_id):
        st.caption("✓ Defined the finite-state machine.")


# --- Light formalization -----------------------------------------------


def _render_light_formalization(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 📋 What a Finite-State Machine Needs")
    st.markdown(
        "- **A finite set of states** — the possible memory situations\n"
        "- **A starting state** — the memory situation before any input is read\n"
        "- **Rules for changing state after input symbols** — transitions\n"
        "- **A way to identify accepting states** — which final situations mean \"belongs\""
    )
    st.caption(
        "This is a preview only. Arc 3 will turn these four ingredients into a complete, "
        "formal deterministic machine."
    )
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reviewed the four ingredients of a finite-state machine.")


# --- Optional graph preview -------------------------------------------------


def _render_graph_preview(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = mm.MACHINE_EVEN_ODD

    st.markdown("#### 🕸️ Another Way to Draw the Same Memory System")
    st.caption("Here is another way to draw the memory system you designed for the even-1s language.")
    st.markdown("- circle / node — represents a state\n- arrow — represents a transition\n- symbol on the arrow — the input that triggers it")
    st.code(
        "  (EVEN) --1--> (ODD)\n"
        "    ^ |            ^ |\n"
        "    | 0            | 0\n"
        "    +-+            +-+\n"
        "        \\--------1-------/",
        language=None,
    )
    st.caption("Semantic labels first: EVEN, ODD.")
    show_formal = st.checkbox("Show formal short names too", key=f"{instance_id}_formal")
    if show_formal:
        st.code("q0 = EVEN\nq1 = ODD", language=None)
        st.caption("These are only short names. The meaning of a state still comes from what it remembers.")

    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Previewed the graph representation.")


# --- Arc 3 bridge ------------------------------------------------------------


def _render_bridge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🌉 What Comes Next")
    st.markdown("You now know what the machine's memory needs to remember.")
    st.markdown(
        "**The next question is: how do we systematically turn those memory situations into a "
        "complete deterministic machine?**"
    )
    st.caption("Continuing: Arc 3 — Build the Checker: Deterministic Finite Automata.")

    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Ready for Arc 3.")
