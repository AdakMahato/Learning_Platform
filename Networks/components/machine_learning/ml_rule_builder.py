"""ML-000 "The Rulebook Problem": the interactive rule-builder experience.

Two sections, selected via config["section"]:

    "predict"      - the opening interaction: a handful of individual
                      deliveries, one at a time, each with an ON TIME /
                      LATE prediction button and immediate feedback.
    "rule_builder"  - the main interaction: the learner assembles an
                      IF/AND/THEN rule from simple conditions and tests
                      it against every historical delivery at once,
                      including several that are specifically designed
                      to break any single simple rule (the "turning
                      point" the activity's whole argument rests on).

Course-specific (DashDrop, deliveries) by design - this component isn't
meant to be reused by a future non-ML course, unlike components.machine_learning.pipeline_diagram.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

# --- The historical delivery dataset ---------------------------------------
# Every row here is used by BOTH sections: "predict" shows the first four
# as individual prediction cards; "rule_builder" tests a rule against all
# of them. The last four are the spec's explicit rule-breaking examples -
# no simple IF/AND/THEN rule the learner can build gets all of these
# right, which is the entire point.

_DELIVERIES: list[dict[str, Any]] = [
    {"order": "#1048", "distance_km": 4.8, "weather": "Heavy Rain", "traffic": "Medium", "time": "6:20 PM", "vehicle": "Bike", "actual": "LATE"},
    {"order": "#1049", "distance_km": 2.0, "weather": "Clear", "traffic": "Low", "time": "5:00 PM", "vehicle": "Bike", "actual": "ON TIME"},
    {"order": "#1050", "distance_km": 6.5, "weather": "Clear", "traffic": "High", "time": "6:00 PM", "vehicle": "Car", "actual": "LATE"},
    {"order": "#1051", "distance_km": 1.5, "weather": "Clear", "traffic": "Low", "time": "3:00 PM", "vehicle": "Bike", "actual": "ON TIME"},
    {"order": "#1052", "distance_km": 5.8, "weather": "Clear", "traffic": "Low", "time": "4:00 PM", "vehicle": "Car", "actual": "ON TIME"},
    {"order": "#1053", "distance_km": 2.1, "weather": "Heavy Rain", "traffic": "Low", "time": "5:30 PM", "vehicle": "Bike", "actual": "LATE"},
    {"order": "#1054", "distance_km": 3.4, "weather": "Clear", "traffic": "Light", "time": "5:45 PM", "vehicle": "Bike", "actual": "LATE"},
    {"order": "#1055", "distance_km": 8.0, "weather": "Clear", "traffic": "High", "time": "6:10 PM", "vehicle": "Car", "actual": "ON TIME"},
]

_BREAKING_ORDER_IDS = {"#1052", "#1053", "#1054", "#1055"}

_HINTS = [
    "Look at the examples that your rule gets wrong.",
    "Are there exceptions to your rule?",
    "What if the system could learn from many examples instead of following only rules you wrote?",
]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "predict")
    if section == "predict":
        _render_predict(instance_id)
    elif section == "rule_builder":
        _render_rule_builder(instance_id)
    else:
        st.error(f"Unknown ml_rule_builder section: '{section}'")


def _state() -> dict[str, Any]:
    return st.session_state.setdefault("ml_rule_builder_instances", {})


def is_complete(instance_id: str) -> bool:
    return _state().get(instance_id, {}).get("complete", False)


# --- Section: predict ------------------------------------------------------


def _render_predict(instance_id: str) -> None:
    st.markdown("#### 📦 DashDrop Operations — Today's Deliveries")
    st.caption("You're new on the operations team. Before anything else, try predicting a few deliveries yourself.")

    all_state = _state()
    my_state = all_state.setdefault(instance_id, {})
    cards = _DELIVERIES[:4]
    answers: dict[str, str] = my_state.setdefault("predict_answers", {})

    shown_index = len(answers)
    if shown_index >= len(cards):
        correct = sum(1 for c in cards if answers.get(c["order"]) == c["actual"])
        st.success(f"You predicted {correct} of {len(cards)} correctly.")
        my_state["complete"] = True
        return

    card = cards[shown_index]
    with st.container(border=True):
        st.markdown(f"**ORDER {card['order']}**")
        st.markdown(
            f"- Distance: **{card['distance_km']} km**\n"
            f"- Weather: **{card['weather']}**\n"
            f"- Traffic: **{card['traffic']}**\n"
            f"- Time: **{card['time']}**\n"
            f"- Vehicle: **{card['vehicle']}**"
        )
        st.markdown("**Your prediction:**")
        col1, col2 = st.columns(2)
        with col1:
            on_time_clicked = st.button("✅ ON TIME", key=f"{instance_id}_predict_{shown_index}_ontime", use_container_width=True)
        with col2:
            late_clicked = st.button("⏰ LATE", key=f"{instance_id}_predict_{shown_index}_late", use_container_width=True)

    if on_time_clicked or late_clicked:
        guess = "ON TIME" if on_time_clicked else "LATE"
        answers[card["order"]] = guess
        st.rerun()


# --- Section: rule_builder ---------------------------------------------


_FIELD_OPTIONS = {
    "Distance (km)": "distance_km",
    "Weather": "weather",
    "Traffic": "traffic",
    "Vehicle": "vehicle",
}
_WEATHER_VALUES = ["Heavy Rain", "Clear", "Light"]
_TRAFFIC_VALUES = ["Low", "Medium", "High", "Light"]
_VEHICLE_VALUES = ["Bike", "Car"]


def _condition_matches(delivery: dict[str, Any], field: str, value: Any) -> bool:
    if field == "distance_km":
        return delivery["distance_km"] > value
    return delivery[field] == value


def _render_condition_row(row_num: int, key_prefix: str) -> tuple[str, Any] | None:
    st.markdown(f"**Condition {row_num}**")
    col1, col2 = st.columns([1, 1])
    with col1:
        label = st.selectbox("Field", ["(none)"] + list(_FIELD_OPTIONS), key=f"{key_prefix}_field")
    if label == "(none)":
        return None
    field = _FIELD_OPTIONS[label]
    with col2:
        if field == "distance_km":
            value = st.number_input("greater than (km)", min_value=0.0, max_value=20.0, value=5.0, step=0.5, key=f"{key_prefix}_value")
        elif field == "weather":
            value = st.selectbox("equals", _WEATHER_VALUES, key=f"{key_prefix}_value")
        elif field == "traffic":
            value = st.selectbox("equals", _TRAFFIC_VALUES, key=f"{key_prefix}_value")
        else:
            value = st.selectbox("equals", _VEHICLE_VALUES, key=f"{key_prefix}_value")
    return field, value


def _render_rule_builder(instance_id: str) -> None:
    st.markdown("#### 🛠️ Build a Rule")
    guidance_panel.render_task_intro(
        "Build a rule (IF ... AND ... THEN LATE) and test it against every delivery DashDrop has on record.",
        why="This is exactly how the current team already works - hand-written rules.",
        look_for="How many deliveries your rule gets right, and which ones it gets wrong.",
    )

    key_prefix = f"{instance_id}_rb"
    st.markdown("**IF**")
    cond1 = _render_condition_row(1, f"{key_prefix}_c1")
    st.markdown("**AND** *(optional)*")
    cond2 = _render_condition_row(2, f"{key_prefix}_c2")
    st.markdown("**THEN →** predict **LATE**")

    if st.button("▶ Test this rule against all deliveries", key=f"{key_prefix}_test"):
        my_state = _state().setdefault(instance_id, {})
        my_state["tested"] = True
        my_state["complete"] = True
        my_state["conditions"] = [c for c in (cond1, cond2) if c]
        st.rerun()

    my_state = _state().get(instance_id, {})
    if not my_state.get("tested"):
        return

    conditions = my_state.get("conditions", [])
    correct = 0
    rows = []
    for d in _DELIVERIES:
        predicted_late = bool(conditions) and all(_condition_matches(d, f, v) for f, v in conditions)
        predicted = "LATE" if predicted_late else "ON TIME"
        is_right = predicted == d["actual"]
        correct += is_right
        rows.append((d, predicted, is_right))

    st.divider()
    st.markdown(f"**Result: {correct} of {len(_DELIVERIES)} correct**")
    for d, predicted, is_right in rows:
        icon = "✅" if is_right else "❌"
        breaking = " 🔎" if d["order"] in _BREAKING_ORDER_IDS else ""
        st.markdown(
            f"{icon} `{d['order']}` — {d['distance_km']}km, {d['weather']}, {d['traffic']} traffic, "
            f"{d['vehicle']} → actual **{d['actual']}**, your rule says **{predicted}**{breaking}"
        )

    if correct < len(_DELIVERIES):
        st.warning(
            "🔎-marked deliveries are the tricky ones. Try adjusting your rule above - "
            "notice that fixing one of them tends to break another."
        )
        guidance_panel.render_progressive_hints(_HINTS)
    else:
        st.info(
            "You got every delivery on this list right! But this rule was built by looking "
            "at exactly these deliveries - try it on a driver's next 100 deliveries, and see "
            "if it still holds up. Keep going to see why that matters."
        )
