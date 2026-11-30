"""ML-044 "Teach the Machine About Categories": two sections.

"bad"    - shows the tempting label-encoding shortcut (Bike=1, Car=2,
           Scooter=3) and lets the learner compute the "distance"
           between two categories under that scheme, making the
           accidental numeric ordering concretely visible (Car is
           "closer" to Bike than Scooter is, for no real reason).
"onehot" - the learner picks a category and watches its one-hot vector
           appear column-by-column, then does the reverse: given a
           vector, name the category.

Config:
    instance_id: str
    section: "bad" | "onehot"
    categories: [str, ...]
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_encoding_lab_instances", {})
    return all_instances.setdefault(instance_id, {"forward_seen": set(), "reverse_correct": set(), "bad_explored": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_encoding_lab_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "bad":
        return bool(state.get("bad_explored"))
    if section == "onehot":
        return len(state.get("forward_seen", set())) >= 1 and len(state.get("reverse_correct", set())) >= 2
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "onehot")
    categories: list[str] = config.get("categories", ["Bike", "Car", "Scooter"])
    state = _state(instance_id)
    state["_last_section"] = section
    if section == "bad":
        _render_bad(instance_id, state, categories)
    else:
        _render_onehot(instance_id, state, categories)


def _render_bad(instance_id: str, state: dict[str, Any], categories: list[str]) -> None:
    label_map = {cat: i + 1 for i, cat in enumerate(categories)}
    st.markdown("##### 🔢 The tempting shortcut: label encoding")
    st.dataframe({"vehicle_type": categories, "encoded as": [label_map[c] for c in categories]}, width="stretch", hide_index=True)

    st.markdown("Pick two categories and see how \"far apart\" the model would think they are:")
    col1, col2 = st.columns(2)
    with col1:
        a = st.selectbox("Category A", categories, key=f"{instance_id}_bad_a")
    with col2:
        b = st.selectbox("Category B", categories, index=min(1, len(categories) - 1), key=f"{instance_id}_bad_b")

    distance = abs(label_map[a] - label_map[b])
    st.metric(f"Numeric distance between {a} and {b}", distance)
    state["bad_explored"] = True

    if distance == 0:
        st.caption("Same category - distance 0, as expected.")
    else:
        st.warning(
            f"The model now believes {a} and {b} are {distance} unit{'s' if distance != 1 else ''} apart - "
            "purely because of the order we happened to assign numbers in. Bike, Car, and Scooter have no "
            "real numeric ordering, so this \"distance\" is meaningless and can quietly mislead a "
            "distance-based model."
        )


def _render_onehot(instance_id: str, state: dict[str, Any], categories: list[str]) -> None:
    st.markdown("##### ✅ One-hot encoding: one column per category")
    st.caption("No column is \"bigger\" than another - each category gets its own independent 0/1 column.")

    chosen = st.selectbox("Pick a category to encode", categories, key=f"{instance_id}_forward")
    vector = [1 if c == chosen else 0 for c in categories]
    st.dataframe({c: [v] for c, v in zip(categories, vector)}, width="stretch", hide_index=True)
    st.code(f"{chosen} → [{', '.join(str(v) for v in vector)}]", language=None)
    state["forward_seen"].add(chosen)

    st.divider()
    st.markdown("##### 🔁 Now reverse it")
    import random
    if f"{instance_id}_reverse_vec" not in st.session_state:
        st.session_state[f"{instance_id}_reverse_vec"] = random.choice(categories)
    target_cat = st.session_state[f"{instance_id}_reverse_vec"]
    target_vec = [1 if c == target_cat else 0 for c in categories]
    st.dataframe({c: [v] for c, v in zip(categories, target_vec)}, width="stretch", hide_index=True)
    guess = st.radio("Which category does this vector represent?", categories, key=f"{instance_id}_reverse_guess")
    if st.button("Check", key=f"{instance_id}_reverse_check"):
        if guess == target_cat:
            state["reverse_correct"].add(target_cat)
            st.success("Correct!")
        else:
            st.error(f"Not quite - the 1 is in the '{target_cat}' column.")
        del st.session_state[f"{instance_id}_reverse_vec"]
        st.rerun()

    if is_complete(instance_id):
        st.success("You've encoded categories forward and reverse-read a one-hot vector.")
