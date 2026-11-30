"""MLX-5.4: building deep intuition for the confusion matrix - not just
its four acronyms, but WHY each one is named what it's named, read from
two different directions, and connected to why precision/recall exist.

Sections via config["section"]:
    "sort"          - generic label-sorting exercise. `sort_mode` picks
                      what the learner is sorting into:
                        "correct_incorrect" - Correct / Incorrect only,
                            no vocabulary yet (actual-vs-predicted intro).
                        "true_false"        - True / False only, before
                            Positive/Negative is combined in.
                        "cell" (default)    - the full TP/TN/FP/FN sort,
                            reused as-is for the independent transfer
                            scenario later in the same experience.
                      Wrong answers get a reasoned explanation (why it's
                      True/False, why it's Positive/Negative, therefore
                      which cell), not just an X.
    "reveal_cell"   - builds ONE named cell (e.g. True Positive) from a
                      single concrete example, showing the True/False
                      and Positive/Negative reasoning explicitly, then
                      drops it into a running mini-matrix that already
                      shows any earlier `filled_before` cells - this is
                      how TP/TN/FP/FN each get introduced one at a time
                      instead of all four appearing at once.
    "live_flip"     - (unchanged mechanism) each example's predicted
                      label is a toggle; the matrix, TP/TN/FP/FN,
                      total/correct counts, and accuracy recompute live.
                      Also the accuracy-trap engine when configured with
                      an imbalanced set plus `allow_preset_all_negative`.
    "explain_matrix" - the completed 2x2 matrix as clickable cells; each
                      click reveals a full reasoning card (actual,
                      predicted, True/False, Positive/Negative,
                      real-world consequence) for a representative
                      example of that cell.
    "dual_read"     - highlights, on the same completed matrix, either
                      the ACTUAL-positive row (TP/FN) or the
                      PREDICTED-positive column (TP/FP) depending on a
                      toggle - the exact two groupings precision and
                      recall are each built from.

Config (common):
    instance_id: str
    positive_label / negative_label: str (default "Positive"/"Negative")

Config ("sort"):
    sort_mode: "correct_incorrect" | "true_false" | "cell"
    examples: [{"id": str, "actual": str, "predicted": str}, ...]

Config ("reveal_cell"):
    cell: "TP" | "TN" | "FP" | "FN"
    example: {"actual": str, "predicted": str}
    filled_before: [cell names already placed in the mini-matrix]
    consequence: str (optional, real-world meaning of this cell)

Config ("live_flip"):
    examples: [{"id": str, "actual": 0|1, "note": str}, ...]
    allow_preset_all_negative: bool (default False)

Config ("explain_matrix"):
    counts: {"tp": int, "tn": int, "fp": int, "fn": int}
    cell_examples: {"TP": {"actual","predicted"}, "TN": {...}, "FP": {...}, "FN": {...}}
    consequences: {"TP": str, "TN": str, "FP": str, "FN": str}  (optional)

Config ("dual_read"):
    counts: {"tp": int, "tn": int, "fp": int, "fn": int}
    frame: "actual_vs_predicted" (default) | "metrics_preview"
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_CELLS = ["TP", "TN", "FP", "FN"]
_CELL_NAMES = {"TP": "True Positive", "TN": "True Negative", "FP": "False Positive", "FN": "False Negative"}
_DEFAULT_CONSEQUENCES = {
    "TP": "The model correctly caught a real positive case.",
    "TN": "The model correctly cleared a real negative case.",
    "FP": "A false alarm - the model flagged something that wasn't actually positive.",
    "FN": "A missed positive - the model let a real positive case through unflagged.",
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_confusion_matrix_lab_instances", {})
    return all_instances.setdefault(instance_id, {"assignments": {}, "toggles": {}, "clicked_cells": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_confusion_matrix_lab_instances", {}).get(instance_id, {})
    section = state.get("_section")
    if section == "sort":
        return bool(state.get("all_correct"))
    if section == "live_flip":
        return len(state.get("toggles_tried", set())) >= 2
    if section == "reveal_cell":
        return bool(state.get("placed"))
    if section == "explain_matrix":
        return len(state.get("clicked_cells", set())) >= 4
    if section == "dual_read":
        return len(state.get("views_seen", set())) >= 2
    return False


def _cell_for(actual: str, predicted: str, positive_label: str) -> str:
    is_actual_pos = actual == positive_label
    is_pred_pos = predicted == positive_label
    if is_actual_pos and is_pred_pos:
        return "TP"
    if not is_actual_pos and not is_pred_pos:
        return "TN"
    if not is_actual_pos and is_pred_pos:
        return "FP"
    return "FN"


def _reasoning(actual: str, predicted: str, positive_label: str, negative_label: str) -> tuple[bool, bool, str, str]:
    """Return (is_true, is_predicted_positive, cell, reasoning_sentence)."""
    is_true = actual == predicted
    is_pred_pos = predicted == positive_label
    cell = _cell_for(actual, predicted, positive_label)
    truth_bit = (
        f"The prediction matches reality (predicted **{predicted}**, actually **{actual}**), so it IS **TRUE**."
        if is_true
        else f"The prediction does NOT match reality (predicted **{predicted}**, actually **{actual}**), so it cannot be TRUE - it is **FALSE**."
    )
    class_bit = (
        f"The model predicted **{positive_label}**, our positive class, so it's **POSITIVE**."
        if is_pred_pos
        else f"The model predicted **{negative_label}**, our negative class, so it's **NEGATIVE**."
    )
    sentence = f"{truth_bit} {class_bit} That makes this a **{_CELL_NAMES[cell]} ({cell})**."
    return is_true, is_pred_pos, cell, sentence


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "sort")
    state = _state(instance_id)
    state["_section"] = section
    renderers = {
        "sort": _render_sort,
        "live_flip": _render_live_flip,
        "reveal_cell": _render_reveal_cell,
        "explain_matrix": _render_explain_matrix,
        "dual_read": _render_dual_read,
    }
    renderers.get(section, _render_sort)(instance_id, state, config)


# --- "sort" ------------------------------------------------------------


def _render_sort(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    positive_label = config.get("positive_label", "Positive")
    negative_label = config.get("negative_label", "Negative")
    sort_mode = config.get("sort_mode", "cell")
    examples: list[dict[str, str]] = config.get("examples", [])

    if sort_mode == "correct_incorrect":
        options = ["Correct prediction", "Incorrect prediction"]
        answer_fn = lambda a, p: "Correct prediction" if a == p else "Incorrect prediction"
        prompt = "Sort each delivery into what actually happened"
    elif sort_mode == "true_false":
        options = ["True", "False"]
        answer_fn = lambda a, p: "True" if a == p else "False"
        prompt = "Does the prediction agree with reality? Sort each one."
    else:
        options = _CELLS
        answer_fn = lambda a, p: _cell_for(a, p, positive_label)
        prompt = "Sort each observation into the correct cell"

    st.markdown(f"##### {prompt}")
    for ex in examples:
        with st.container(border=True):
            st.markdown(f"Actual: **{ex['actual']}** · Predicted: **{ex['predicted']}**")
            current = state["assignments"].get(ex["id"], "— choose —")
            choice = st.selectbox(
                "This belongs in:", ["— choose —"] + options, index=(["— choose —"] + options).index(current),
                key=f"{instance_id}_{ex['id']}",
            )
            state["assignments"][ex["id"]] = choice

    if st.button("Check my sorting", key=f"{instance_id}_check"):
        correctness = {ex["id"]: state["assignments"].get(ex["id"]) == answer_fn(ex["actual"], ex["predicted"]) for ex in examples}
        state["correctness"] = correctness
        state["all_correct"] = all(correctness.values())
        st.rerun()

    if "correctness" in state:
        for ex in examples:
            ok = state["correctness"].get(ex["id"], False)
            if ok:
                st.markdown(f"✅ {ex['id']}: correct.")
            else:
                if sort_mode == "cell":
                    _, _, _, sentence = _reasoning(ex["actual"], ex["predicted"], positive_label, negative_label)
                    st.markdown(f"❌ {ex['id']}: {sentence}")
                else:
                    st.markdown(f"❌ {ex['id']}: the correct answer is **{answer_fn(ex['actual'], ex['predicted'])}**.")
        if state["all_correct"]:
            st.success("Every observation sorted correctly.")


# --- "reveal_cell" -------------------------------------------------------


def _mini_grid(filled: dict[str, str], highlight: str | None, negative_label: str, positive_label: str) -> None:
    def cell_html(name: str) -> str:
        is_new = name == highlight
        has_value = name in filled
        bg = "#F5A623" if is_new else ("#2ECC71" if has_value else "#EEEEEE")
        color = "white" if has_value or is_new else "#999"
        label = filled.get(name, "?")
        return f'<div style="background:{bg};color:{color};border-radius:6px;padding:14px;text-align:center;font-weight:600;">{label}</div>'

    st.markdown(
        f"""
        <table style="width:100%; text-align:center; border-collapse: separate; border-spacing: 6px;">
          <tr><td></td><td><b>Predicted {negative_label}</b></td><td><b>Predicted {positive_label}</b></td></tr>
          <tr><td><b>Actual {negative_label}</b></td><td>{cell_html('TN')}</td><td>{cell_html('FP')}</td></tr>
          <tr><td><b>Actual {positive_label}</b></td><td>{cell_html('FN')}</td><td>{cell_html('TP')}</td></tr>
        </table>
        """,
        unsafe_allow_html=True,
    )


def _render_reveal_cell(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    positive_label = config.get("positive_label", "Positive")
    negative_label = config.get("negative_label", "Negative")
    cell = config.get("cell", "TP")
    example = config.get("example", {})
    filled_before: list[str] = config.get("filled_before", [])
    consequence = config.get("consequence")

    actual, predicted = example.get("actual"), example.get("predicted")
    is_true, is_pos, computed_cell, sentence = _reasoning(actual, predicted, positive_label, negative_label)

    st.markdown(f"**Actual:** {actual} · **Predicted:** {predicted}")
    st.markdown(sentence)
    if consequence:
        st.info(consequence)

    filled = {c: c for c in filled_before}
    st.markdown("###### The matrix so far")
    _mini_grid(filled, computed_cell if not state.get("placed") else computed_cell, negative_label, positive_label)

    if not state.get("placed"):
        if st.button(f"Place this in the matrix → {computed_cell}", key=f"{instance_id}_place"):
            state["placed"] = True
            st.rerun()
    else:
        st.success(f"{_CELL_NAMES[computed_cell]} ({computed_cell}) is now on the matrix.")


# --- "explain_matrix" ----------------------------------------------------


def _render_explain_matrix(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    positive_label = config.get("positive_label", "Positive")
    negative_label = config.get("negative_label", "Negative")
    counts: dict[str, int] = config.get("counts", {})
    cell_examples: dict[str, dict[str, str]] = config.get("cell_examples", {})
    consequences: dict[str, str] = {**_DEFAULT_CONSEQUENCES, **config.get("consequences", {})}

    st.markdown("##### Click any cell to see exactly why it's named what it's named")
    label_row = st.columns([1, 1, 1])
    label_row[1].markdown(f"**Predicted {negative_label}**")
    label_row[2].markdown(f"**Predicted {positive_label}**")

    row1 = st.columns([1, 1, 1])
    row1[0].markdown(f"**Actual {negative_label}**")
    if row1[1].button(f"TN\n{counts.get('tn', 0)}", key=f"{instance_id}_TN"):
        state["selected"] = "TN"
        state["clicked_cells"].add("TN")
    if row1[2].button(f"FP\n{counts.get('fp', 0)}", key=f"{instance_id}_FP"):
        state["selected"] = "FP"
        state["clicked_cells"].add("FP")

    row2 = st.columns([1, 1, 1])
    row2[0].markdown(f"**Actual {positive_label}**")
    if row2[1].button(f"FN\n{counts.get('fn', 0)}", key=f"{instance_id}_FN"):
        state["selected"] = "FN"
        state["clicked_cells"].add("FN")
    if row2[2].button(f"TP\n{counts.get('tp', 0)}", key=f"{instance_id}_TP"):
        state["selected"] = "TP"
        state["clicked_cells"].add("TP")

    selected = state.get("selected")
    if selected:
        ex = cell_examples.get(selected, {})
        with st.container(border=True):
            st.markdown(f"#### {_CELL_NAMES[selected]} ({selected})")
            st.markdown(f"**Actual:** {ex.get('actual', '?')} · **Predicted:** {ex.get('predicted', '?')}")
            _, _, _, sentence = _reasoning(ex.get("actual", ""), ex.get("predicted", ""), positive_label, negative_label)
            st.markdown(sentence)
            st.caption(consequences.get(selected, ""))

    total = sum(counts.values())
    st.caption(f"Cells explored: {len(state['clicked_cells'])} / 4 · Total observations across the matrix: {total}")
    if is_complete(instance_id):
        st.success("You've read every cell of the matrix and can explain how each name is built.")


# --- "dual_read" ---------------------------------------------------------


def _render_dual_read(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    positive_label = config.get("positive_label", "Positive")
    negative_label = config.get("negative_label", "Negative")
    counts: dict[str, int] = config.get("counts", {})
    frame = config.get("frame", "actual_vs_predicted")
    views_seen = state.setdefault("views_seen", set())

    view_options = ["By actual class", "By predicted class"]
    view = st.radio("Read the matrix:", view_options, key=f"{instance_id}_view", horizontal=True)
    views_seen.add(view)

    def cell_html(name: str, active: bool) -> str:
        bg = "#4C9AFF" if active else "#EEEEEE"
        color = "white" if active else "#999"
        return f'<div style="background:{bg};color:{color};border-radius:6px;padding:14px;text-align:center;font-weight:600;">{name}<br>{counts.get(name.lower(), 0)}</div>'

    active_cells = {"TP", "FN"} if view == view_options[0] else {"TP", "FP"}

    st.markdown(
        f"""
        <table style="width:100%; text-align:center; border-collapse: separate; border-spacing: 6px;">
          <tr><td></td><td><b>Predicted {negative_label}</b></td><td><b>Predicted {positive_label}</b></td></tr>
          <tr><td><b>Actual {negative_label}</b></td><td>{cell_html('TN', 'TN' in active_cells)}</td><td>{cell_html('FP', 'FP' in active_cells)}</td></tr>
          <tr><td><b>Actual {positive_label}</b></td><td>{cell_html('FN', 'FN' in active_cells)}</td><td>{cell_html('TP', 'TP' in active_cells)}</td></tr>
        </table>
        """,
        unsafe_allow_html=True,
    )

    if view == view_options[0]:
        if frame == "metrics_preview":
            st.info(f"Everything that was **actually {positive_label}**: TP (found) + FN (missed). This grouping is exactly what **recall** measures in the next experience.")
        else:
            st.info(f"Reading by ACTUAL class: of everything actually {positive_label}, TP is what the model correctly found, FN is what it missed.")
    else:
        if frame == "metrics_preview":
            st.info(f"Everything the model **predicted {positive_label}**: TP (right) + FP (wrong). This grouping is exactly what **precision** measures in the next experience.")
        else:
            st.info(f"Reading by PREDICTED class: of everything the model called {positive_label}, TP was actually right, FP was actually wrong.")

    if is_complete(instance_id):
        st.success("You've read this same matrix from both directions - actual-class rows and predicted-class columns.")


# --- "live_flip" (unchanged mechanism, richer live readout) --------------


def _render_live_flip(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    positive_label = config.get("positive_label", "Positive")
    negative_label = config.get("negative_label", "Negative")
    examples: list[dict[str, Any]] = config.get("examples", [])
    allow_preset = config.get("allow_preset_all_negative", False)
    state.setdefault("toggles_tried", set())

    if allow_preset and st.button(f"Preset: predict '{negative_label}' for everyone", key=f"{instance_id}_preset"):
        for ex in examples:
            state["toggles"][ex["id"]] = negative_label
        state["toggles_tried"].add("preset_all_negative")
        st.rerun()

    st.markdown("##### Toggle each prediction and watch the matrix update")
    for ex in examples:
        actual_label = positive_label if ex["actual"] == 1 else negative_label
        prev = state["toggles"].get(ex["id"])
        default = prev or actual_label
        cols = st.columns([2, 2])
        cols[0].markdown(f"**{ex['id']}** (actual: {actual_label})" + (f" — {ex['note']}" if ex.get("note") else ""))
        pred = cols[1].radio("Predicted", [negative_label, positive_label], index=[negative_label, positive_label].index(default), key=f"{instance_id}_{ex['id']}_pred", horizontal=True, label_visibility="collapsed")
        if prev is not None and pred != prev:
            state["toggles_tried"].add(ex["id"])
        state["toggles"][ex["id"]] = pred

    tp = sum(1 for ex in examples if ex["actual"] == 1 and state["toggles"].get(ex["id"], positive_label if ex["actual"] == 1 else negative_label) == positive_label)
    fn = sum(1 for ex in examples if ex["actual"] == 1 and state["toggles"].get(ex["id"], positive_label if ex["actual"] == 1 else negative_label) == negative_label)
    tn = sum(1 for ex in examples if ex["actual"] == 0 and state["toggles"].get(ex["id"], negative_label) == negative_label)
    fp = sum(1 for ex in examples if ex["actual"] == 0 and state["toggles"].get(ex["id"], negative_label) == positive_label)
    total = tp + tn + fp + fn
    correct = tp + tn
    accuracy = correct / total if total else 0.0
    recall_pos = tp / (tp + fn) if (tp + fn) else 0.0

    st.divider()
    st.markdown("##### Live confusion matrix")
    st.dataframe({"": ["Actual Positive", "Actual Negative"], "Predicted Positive": [tp, fp], "Predicted Negative": [fn, tn]}, width="stretch", hide_index=True)
    cols = st.columns(5)
    cols[0].metric("TP/TN/FP/FN", f"{tp}/{tn}/{fp}/{fn}")
    cols[1].metric("Total predictions", total)
    cols[2].metric("Correct (TP+TN)", correct)
    cols[3].metric("Accuracy", f"{accuracy:.0%}")
    cols[4].metric(f"Recall ({positive_label})", f"{recall_pos:.0%}")
    st.caption(f"Every one of these {total} predictions lands in exactly one cell: TP + TN + FP + FN = {tp}+{tn}+{fp}+{fn} = {total}.")

    if is_complete(instance_id):
        st.success("You've watched predictions move between cells and seen accuracy and recall respond very differently.")
