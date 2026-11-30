"""Logic Gate Lab: the Arc 2 engine for Experiences 2.1-2.3.

Four modes share one state model - a small number of Boolean inputs, a
function of them, and a truth table:

    rule_discovery  - 2.1: a real yes/no scenario, no gate name announced,
                      the learner predicts/manipulates/records outcomes
                      until a rule emerges.
    gate_deep_dive  - 2.2: AND / OR / NOT / XOR, each with a real situation,
                      an interactive truth table, and reverse
                      identification (given a table, name the gate).
    composition     - 2.3: authorized AND (valid_pin OR override), built
                      from simpler gates.
    de_morgan_check - 2.3: the De Morgan equivalence, revealed only after
                      the learner has already committed a prediction (in
                      the mission's own preceding choice stage) - kept as
                      its own mode, and its own later stage, specifically
                      so the reveal cannot land before the prediction the
                      way the composition mode's old unconditional table
                      once did.

    Arc 2 experiences 2.1-2.3
          v
    components.computer_architecture.logic_model - pure Boolean logic
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.logic_model import (
    GATE_ARITY, GATES, authorized_access, de_morgan_equivalence_table, de_morgan_or_side_table, gate_and,
    gate_not, gate_or, gate_truth_table, identify_gate_from_outputs, truth_table,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "gate_deep_dive")
    renderer = {
        "rule_discovery": _render_rule_discovery,
        "gate_deep_dive": _render_gate_deep_dive,
        "composition": _render_composition,
        "de_morgan_check": _render_de_morgan_check,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown logic_gate_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "logicgate")


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, "logicgate")


def _render_truth_table(rows: list[dict[str, Any]], input_labels: list[str], output_label: str = "Output", highlight_inputs: tuple[int, ...] | None = None) -> None:
    """A compact, aligned truth table - one row per input combination, the
    matching row highlighted (bolded) when the learner has live inputs set,
    so the table reads as "here is where you are right now," not a
    disconnected reference chart."""
    header = " | ".join(input_labels) + f" | {output_label}"
    st.markdown(f"**{header}**")
    lines = []
    for row in rows:
        marker = "-> " if highlight_inputs is not None and tuple(row["inputs"]) == tuple(highlight_inputs) else "   "
        line = marker + " | ".join(str(v) for v in row["inputs"]) + f" |   {row['output']}"
        lines.append(line)
    st.code("\n".join(lines), language=None)


# --- Experience 2.1: The Machine Needs Rules --------------------------------


def _render_rule_discovery(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚦 Safety Interlock")
    key = f"logicgate_{instance_id}_discover"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A machine press only runs when the safety guard is DOWN and the operator's foot pedal is PRESSED. "
            "For each of the four possible combinations, predict whether the press should run - then set the switches and check.",
            why="Real machines make exactly this kind of yes/no decision, constantly, from more than one condition at once.",
            look_for="Try every one of the four combinations before drawing a conclusion - one or two cases can be misleading.",
        )
    st.session_state[key] = True

    col1, col2 = st.columns(2)
    with col1:
        guard_down = st.checkbox("Safety guard is DOWN", key=f"{key}_guard")
    with col2:
        pedal_pressed = st.checkbox("Foot pedal is PRESSED", key=f"{key}_pedal")

    guard_v, pedal_v = int(guard_down), int(pedal_pressed)
    combo = (guard_v, pedal_v)

    predict_key = f"{key}_predict_{combo}"
    if predict_key not in st.session_state:
        st.radio("Before running it: should the press run for this combination?", ["Yes, it should run", "No, it should not run"], index=None, key=f"{key}_predict_radio")
    prediction = st.session_state.get(f"{key}_predict_radio")

    if st.button("Run the press", key=f"{key}_run"):
        if prediction is None:
            st.info("Make your prediction above first - that's the point of trying every combination.")
        else:
            st.session_state[predict_key] = prediction
            discovered = st.session_state.setdefault(f"{key}_discovered", {})
            discovered[combo] = gate_and(guard_v, pedal_v)

    discovered: dict[tuple[int, int], int] = st.session_state.get(f"{key}_discovered", {})
    if combo in discovered:
        actual = discovered[combo]
        actual_text = "runs" if actual else "does NOT run"
        st.success(f"Guard={guard_v}, Pedal={pedal_v} → the press **{actual_text}**.")
        predicted_run = prediction == "Yes, it should run" if prediction else None
        if predicted_run is not None:
            if predicted_run == bool(actual):
                guidance_panel.render_observation("Your prediction matched.")
            else:
                guidance_panel.render_think_again("Your prediction didn't match this time - that's exactly the kind of case worth remembering.")

    st.divider()
    st.markdown(f"**Combinations tried: {len(discovered)} / 4**")
    if discovered:
        rows = [{"inputs": c, "output": v} for c, v in sorted(discovered.items())]
        _render_truth_table(rows, ["Guard", "Pedal"], "Runs?", highlight_inputs=combo)

    if len(discovered) == 4:
        st.success("**The rule you just found:** the press runs only when BOTH the guard is down AND the pedal is pressed. Every other combination refuses to run.")
        guidance_panel.render_next_step("This behavior - output is 1 only when every input is 1 - has a name and a symbol. That's next.")

    # Running the press with at least one genuinely committed prediction
    # is the required interaction here - the checkboxes simply sitting at
    # their unset starting state is not.
    if discovered:
        _mark(instance_id)


# --- Experience 2.2: When Two Conditions Become One Decision ---------------

_GATE_SCENARIOS: dict[str, dict[str, str]] = {
    "AND": {
        "situation": "A car only starts when the key is turned AND the brake is pressed.",
        "rule": "Output is 1 only when every input is 1.",
    },
    "OR": {
        "situation": "A fire alarm sounds when smoke is detected OR the manual pull station is triggered.",
        "rule": "Output is 1 when at least one input is 1.",
    },
    "NOT": {
        "situation": "A \"door open\" warning light is on exactly when the door sensor reads NOT closed.",
        "rule": "Output is always the opposite of the single input.",
    },
    "XOR": {
        "situation": "A hallway light is controlled by two switches, one at each end - flipping either one changes the light, but if both are toggled it's back off.",
        "rule": "Output is 1 when exactly one input is 1 - never when both are (that's the difference from OR).",
    },
}


def _render_gate_deep_dive(instance_id: str, config: dict[str, Any]) -> None:
    gate_name = config.get("gate", "AND")
    scenario = _GATE_SCENARIOS.get(gate_name, _GATE_SCENARIOS["AND"])
    st.markdown(f"#### 🔲 The {gate_name} Gate")
    key = f"logicgate_{instance_id}_{gate_name}"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"Real situation: {scenario['situation']}",
            why="Set the inputs yourself and watch the output - the rule should become obvious before it's stated.",
            look_for="Try every combination of A (and B, if there is one) before reading the table below as confirmation.",
        )
    st.session_state[key] = True

    touch = interaction_tracking.make_touch_callback(f"{key}_inputs")
    arity = GATE_ARITY[gate_name]
    if arity == 1:
        a = int(st.checkbox("Input A", key=f"{key}_a", on_change=touch))
        inputs = (a,)
        output = GATES[gate_name](a)
    else:
        col1, col2 = st.columns(2)
        a = int(col1.checkbox("Input A", key=f"{key}_a", on_change=touch))
        b = int(col2.checkbox("Input B", key=f"{key}_b", on_change=touch))
        inputs = (a, b)
        output = GATES[gate_name](a, b)

    st.markdown(f"**{' , '.join(f'{n}={v}' for n, v in zip('AB', inputs))} → Output = `{output}`**")

    st.divider()
    st.markdown("**Full truth table**")
    rows = gate_truth_table(gate_name)
    labels = ["A"] if arity == 1 else ["A", "B"]
    _render_truth_table(rows, labels, "Output", highlight_inputs=inputs)
    st.caption(f"{len(rows)} rows total = 2^{arity} possible input combinations - every one of them is shown, not a sample.")

    if gate_name == "XOR":
        guidance_panel.render_explanation("XOR = 1 when exactly one input is 1. It is NOT simply another name for OR: at input (1,1), OR outputs 1 but XOR outputs 0 - that single row is the entire difference.")
        col_a, col_b = st.columns(2)
        or_at_11 = gate_or(1, 1)
        from components.computer_architecture.logic_model import gate_xor
        xor_at_11 = gate_xor(1, 1)
        col_a.metric("OR(1,1)", or_at_11)
        col_b.metric("XOR(1,1)", xor_at_11)

    reverse_guessed_correctly = False
    if config.get("show_reverse_identify", True):
        st.divider()
        st.markdown("**Reverse direction: table → gate name**")
        st.caption("Given only this output column (same input order as above), which gate produced it?")
        guess = st.selectbox("This table's output column matches which gate?", ["AND", "OR", "XOR", "NAND", "NOR"], key=f"{key}_guess", index=None, placeholder="Choose a gate")
        if guess:
            actual_name = identify_gate_from_outputs(tuple(r["output"] for r in rows)) if arity == 2 else gate_name
            if guess == actual_name:
                st.success(f"Correct - this is {actual_name}.")
                reverse_guessed_correctly = True
            else:
                st.error(f"Not quite - this table's output column actually matches {actual_name}, not {guess}. Compare row by row.")

    # Toggling at least one input, or completing the reverse-identify
    # guess, is the required interaction - the gate's starting (0,0)
    # reading is not.
    if interaction_tracking.was_touched(f"{key}_inputs") or reverse_guessed_correctly:
        _mark(instance_id)


# --- Experience 2.3: Build a Decision from Simpler Decisions ----------------


def _render_composition(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔐 Access Control: authorized AND (valid_pin OR override)")
    key = f"logicgate_{instance_id}_compose"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A door should unlock when: the badge is authorized, AND EITHER the PIN is valid OR a supervisor override is active. "
            "Set all three switches and watch every stage of the decision compute, live.",
            why="Complicated logic is built by composing simple gates - nothing here is a new primitive.",
        )
    st.session_state[key] = True

    touch = interaction_tracking.make_touch_callback(f"{key}_inputs")
    col1, col2, col3 = st.columns(3)
    authorized = int(col1.checkbox("Badge authorized", key=f"{key}_auth", on_change=touch))
    valid_pin = int(col2.checkbox("Valid PIN entered", key=f"{key}_pin", on_change=touch))
    override = int(col3.checkbox("Supervisor override", key=f"{key}_override", on_change=touch))

    pin_or_override = gate_or(valid_pin, override)
    unlock = gate_and(authorized, pin_or_override)

    st.markdown("**Step-by-step composition**")
    st.code(
        f"valid_pin OR override        = OR({valid_pin}, {override})        = {pin_or_override}\n"
        f"authorized AND (that result) = AND({authorized}, {pin_or_override}) = {unlock}",
        language=None,
    )
    if unlock:
        st.success("🔓 Door unlocks.")
    else:
        st.error("🔒 Door stays locked.")

    st.divider()
    st.markdown("**Full truth table** (all 8 combinations)")
    rows = truth_table(3, authorized_access)
    _render_truth_table(rows, ["Auth", "PIN", "Override"], "Unlock", highlight_inputs=(authorized, valid_pin, override))

    def _set_edge_case():
        # Runs as an on_click CALLBACK, executed by Streamlit BEFORE the
        # script reruns from the top - the three checkboxes above haven't
        # been instantiated yet at that point, so writing their backing
        # session_state keys here is safe. Doing this same write inline
        # inside an `if st.button(...):` body crashes, because those
        # checkboxes already instantiated with these exact keys earlier in
        # that same run.
        st.session_state[f"{key}_auth"] = False
        st.session_state[f"{key}_pin"] = True
        st.session_state[f"{key}_override"] = True
        st.session_state[f"{key}_inputs__touched"] = True

    st.divider()
    st.markdown("**Edge case worth noticing**")
    st.caption("What if the badge is NOT authorized, but both the PIN is valid and the override is on?")
    edge_col1, edge_col2 = st.columns(2)
    with edge_col1:
        st.button("Set this edge case", key=f"{key}_edge", on_click=_set_edge_case)
    with edge_col2:
        st.caption("The door stays locked - `authorized` is the outer AND, so nothing on the PIN/override side can substitute for it.")

    # Toggling at least one of the three switches (directly, or via the
    # edge-case button) is the required interaction - the requirement's
    # starting all-off reading is not.
    if interaction_tracking.was_touched(f"{key}_inputs"):
        _mark(instance_id)


def _render_de_morgan_check(instance_id: str, config: dict[str, Any]) -> None:
    """The De Morgan equivalence, deliberately its own mode and its own
    (later) mission stage: the mission's preceding `choice` stage is
    where the learner commits a prediction about whether NOT(A AND B)
    equals (NOT A) OR (NOT B) for every row - this mode never reveals the
    actual table until that prediction has already been made, and even
    then only after a real click, not merely on render.

    `law` selects which of the two De Morgan laws this instance checks:
    "and_side" (default) - NOT(A AND B) = (NOT A) OR (NOT B) - or
    "or_side" - the mirror law, NOT(A OR B) = (NOT A) AND (NOT B) - added
    so the OR-side law is verified by table exactly like the AND-side one,
    not left as a citation the learner only answers a multiple-choice
    question about."""
    law = config.get("law", "and_side")
    st.markdown("#### ✅ Verify Your Prediction")
    key = f"logicgate_{instance_id}_demorgan_{law}"
    if law == "or_side":
        claim = "NOT(A OR B) equals (NOT A) AND (NOT B)"
    else:
        claim = "NOT(A AND B) equals (NOT A) OR (NOT B)"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"You just predicted whether {claim} for every row. Reveal the actual truth-table check below and compare.",
            why="A claim about every possible input is exactly what a truth table is for - checking it beats trusting it.",
        )
    st.session_state[key] = True

    if st.button("Reveal the truth-table check", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True

    if st.session_state.get(f"{key}_revealed"):
        # Clicking to reveal the check is the required interaction here.
        _mark(instance_id)

        if law == "or_side":
            dm_rows = de_morgan_or_side_table()
            st.markdown("**A | B | NOT(A OR B) | (NOT A) AND (NOT B) | Match?**")
            lines = [f"{a} | {b} |      {nO}        |          {aN}          |  {'YES' if m else 'NO'}"
                     for (a, b, nO, aN, m) in [(r['inputs'][0], r['inputs'][1], r['not_or'], r['and_of_nots'], r['match']) for r in dm_rows]]
        else:
            dm_rows = de_morgan_equivalence_table()
            st.markdown("**A | B | NOT(A AND B) | (NOT A) OR (NOT B) | Match?**")
            lines = [f"{a} | {b} |      {nA}         |         {oN}          |  {'YES' if m else 'NO'}"
                     for (a, b, nA, oN, m) in [(r['inputs'][0], r['inputs'][1], r['not_and'], r['or_of_nots'], r['match']) for r in dm_rows]]
        st.code("\n".join(lines), language=None)
        all_match = all(r["match"] for r in dm_rows)
        if all_match:
            st.success("Every row matches - the two expressions are provably equivalent, not just coincidentally similar.")
        if law == "or_side":
            guidance_panel.render_next_step("Both De Morgan laws now hold up under the same test: a truth table, checked row by row, not just cited as a rule to memorize.")
        else:
            guidance_panel.render_next_step("Two ways of writing the same rule can look completely different and still compute exactly the same thing.")
