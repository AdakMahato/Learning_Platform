"""Arc 7, Mission 7.2 ("More States, Same Problem") - dispatched by
`config["mode"]`. Kills the "just add more states" misconception directly:
escalating finite budgets postpone a collision but do not eliminate it for
a language that needs arbitrarily many distinguishable histories.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_finite_memory_model as fm

_NAMESPACE = "memory_budget_stress"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_LANG = fm.ALL_ARC7_LANGUAGES["equal_counts"]
_CASE = fm.CASE_EQUAL_COUNTS
_DIV3 = fm.ALL_ARC7_LANGUAGES["div3"]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "budget_4_and_8")
    dispatch = {
        "budget_4_and_8": _render_budget_4_and_8,
        "budget_16": _render_budget_16,
        "state_budget_challenge": _render_state_budget_challenge,
        "collision_visualization": _render_collision_visualization,
        "collision_proves_failure_check": _render_collision_proves_failure_check,
        "run_separator_search": _render_run_separator_search,
        "compare_finite_example": _render_compare_finite_example,
        "compare_exact_vs_modulo": _render_compare_exact_vs_modulo,
        "vocabulary_intro": _render_vocabulary_intro,
        "mission_synthesis_bridge": _render_mission_synthesis_bridge,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown memory_budget_stress mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 7")
    renderer(config)


def _budget_categories(radius: int) -> list[str]:
    summary = fm.make_bucketed_difference_summary("1", "0", radius)
    histories = fm.generate_prefix_family("all_strings_up_to", 300, ("0", "1"))
    groups = fm.find_collisions(histories, summary)
    return sorted(groups.keys(), key=str), groups


# --- 7.2.1: budgets 4 and 8 -------------------------------------------------


def _render_budget_4_and_8(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "budget48")
    st.markdown("#### 📏 Escalating Budgets: 4, Then 8")
    for n_states, radius in [(4, 1), (8, 3)]:
        cats, groups = _budget_categories(radius)
        st.markdown(f"**Budget = {n_states} states** (difference bucketed at ±{radius}): categories = {cats}")
        collisions = {k: v for k, v in groups.items() if len(v) > 1}
        st.caption(f"{len(collisions)} of {len(cats)} categories already absorb more than one tested history.")
    if st.checkbox("I see that both budgets already show collisions among the tested histories.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Tested 4-state and 8-state budgets.")


# --- 7.2.2: budget 16 (or custom) -------------------------------------------


def _render_budget_16(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "budget16")
    st.markdown("#### 📏 A Bigger Budget: 16 (or Your Own Choice)")
    n_states = st.select_slider("Choose a state budget:", options=[16, 24, 32], value=16, key=f"{instance_id}_n")
    radius = (n_states - 2) // 2
    cats, groups = _budget_categories(radius)
    st.markdown(f"With {n_states} states (radius {radius}), the tested histories still land in {len(cats)} categories.")
    collisions = {k: v for k, v in groups.items() if len(v) > 1}
    st.markdown(f"Collisions among tested histories: {len(collisions)}")
    if st.button("Push the construction further", key=f"{instance_id}_push"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("The construction CAN be pushed farther with a bigger budget - but notice it never seems to "
                "run out of new histories to test. That pattern is what the next stage makes precise.")

    if is_complete(instance_id):
        st.caption("✓ Pushed the budget to 16+ states.")


# --- 7.2.3: THE STATE-BUDGET CHALLENGE --------------------------------------


def _render_state_budget_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "challenge")
    st.markdown("#### 🎯 The State-Budget Challenge")
    n = st.number_input("Enter a number of states N:", min_value=1, max_value=12, value=5, step=1, key=f"{instance_id}_n")
    if st.button("Find N+1 relevant histories", key=f"{instance_id}_find"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        histories = fm.generate_prefix_family("zeros", int(n) + 1)
        st.markdown(f"**{len(histories)} histories** (N+1 = {n}+1), built from the constructive family "
                    f"`0^k` for k = 0..{n}:")
        st.code(", ".join(f"'{h}'" if h else "ε" for h in histories), language=None)
        case_file.record_arc7_history_sample(_CASE.id, histories)

    if is_complete(instance_id):
        st.caption("✓ Generated a genuine N+1-history stress family.")


# --- 7.2.4: Collision visualization (pigeonhole) ---------------------------


def _render_collision_visualization(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pigeonhole")
    st.markdown("#### 🕳️ Pigeonhole Pressure")
    n = st.number_input("Number of states N:", min_value=1, max_value=10, value=4, step=1, key=f"{instance_id}_n")
    histories = fm.generate_prefix_family("zeros", int(n) + 1)
    summary = fm.make_capped_difference_summary("1", "0", int(n) - 1) if n > 1 else fm.make_capped_difference_summary("1", "0", 1)
    groups = fm.find_collisions(histories, summary)
    st.markdown(f"**{len(histories)} histories** → **{len(groups)} available categories** for N={n} states.")
    st.table([{"history": h or "ε", "category": summary.fn(h)} for h in histories])
    collisions = {k: v for k, v in groups.items() if len(v) > 1}
    if len(histories) > len(groups) and collisions:
        st.error(f"By the pigeonhole principle: {len(histories)} histories cannot all get distinct categories "
                 f"from only {len(groups)} - at least one collision is FORCED. Found: {list(collisions.values())[0]}")
        if st.checkbox("I understand this collision is forced, not a coincidence of THIS example.", key=f"{instance_id}_ack"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    else:
        st.info("No forced collision at this budget yet - try a smaller N or increase the history count.")

    if is_complete(instance_id):
        st.caption("✓ Visualized the pigeonhole pressure.")


# --- 7.2.5: does collision alone prove failure? -----------------------------


def _render_collision_proves_failure_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "provefail")
    st.markdown("#### ❓ Does the Collision Itself Prove Failure?")
    options = ["Yes - a collision always means the machine is wrong",
               "No - we still need a suffix that separates the two colliding histories",
               "It depends on how many states the machine has"]
    choice = st.radio("Your answer:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct. A collision is necessary evidence but not sufficient - a real conflict "
                       "requires a continuation the language actually treats differently.")
        else:
            st.warning("Not quite - a collision just means two histories share a memory situation. Whether "
                       "that MATTERS depends on whether some future input needs a different answer for them.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed: collision alone is not enough.")


# --- 7.2.6: run the separator search ---------------------------------------


def _render_run_separator_search(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "runsearch")
    st.markdown("#### 🔍 Run the Separator Search")
    h_a, h_b = "0000", "00000"
    st.markdown(f"Collision pair from the pigeonhole stage: `{h_a}` and `{h_b}`.")
    bound = st.slider("Search suffixes up to length:", 1, 6, 3, key=f"{instance_id}_bound")
    if st.button("Search", key=f"{instance_id}_search"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = fm.find_separator(h_a, h_b, _LANG.predicate, _LANG.alphabet, bound)
        case_file.record_arc7_separating_suffix(_CASE.id, h_a, h_b, result.separator, result.found)
        if result.found:
            st.success(f"Witness found: suffix `{result.separator}` - "
                       f"`{h_a}{result.separator}` and `{h_b}{result.separator}` disagree on membership.")
        else:
            st.info(f"No separator found up to length {bound}. Try a larger bound.")

    if is_complete(instance_id):
        st.caption("✓ Ran a real separator search.")


# --- 7.2.7: compare against a genuinely finite-memory language -------------


def _render_compare_finite_example(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "compare")
    st.markdown("#### ⚖️ A Genuinely Finite-Memory Comparison")
    st.markdown(f"**{_DIV3.description}.** The count of 1s can grow forever too - but does that make this "
                f"language just as hard?")
    histories = fm.generate_prefix_family("ones", 10)
    summary = fm.make_modulo_summary("1", 3)
    groups = fm.find_collisions(histories, summary)
    st.table([{"history": h or "ε", "count mod 3": summary.fn(h)} for h in histories])
    st.markdown(f"Only **{len(groups)} categories** ever appear, no matter how long the family grows.")
    if st.checkbox("I see that count-mod-3 stays finite even though the count itself grows.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.record_arc7_candidate_boundary_case(_CASE.id, "div3", "finite_memory_friendly")

    if is_complete(instance_id):
        st.caption("✓ Contrasted with a genuinely finite-memory language.")


# --- 7.2.8: exact count vs modulo count -------------------------------------


def _render_compare_exact_vs_modulo(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "exactvsmod")
    st.markdown("#### 🔢 Exact Count vs Modulo Count")
    exact = fm.make_exact_count_summary("1")
    modulo = fm.make_modulo_summary("1", 3)
    histories = fm.generate_prefix_family("ones", 8)
    st.table([{"history": h or "ε", "exact count": exact.fn(h), "count mod 3": modulo.fn(h)} for h in histories])
    st.markdown("**What information does `div3` actually need for future decisions?**")
    options = ["The exact count of 1s seen so far", "Only the count of 1s modulo 3", "Both are equally necessary"]
    choice = st.radio("Choose:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - only the remainder ever changes what future input can still do to the verdict.")
        else:
            st.warning("Reconsider: does the machine ever need to tell '3 ones' apart from '6 ones'? Both give "
                       "remainder 0 and behave identically from then on.")

    if is_complete(instance_id):
        st.caption("✓ Distinguished exact-count from modulo-count necessity.")


# --- 7.2.9: formal vocabulary -----------------------------------------------


def _render_vocabulary_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "vocab")
    st.markdown("#### 📖 Formal Vocabulary")
    terms = {
        "finite summary": "A finite-category compression of a history (e.g. parity, modulo-k, a bucket).",
        "distinguishable histories": "Two histories for which some suffix produces different membership results.",
        "indistinguishable histories": "Two histories for which no suffix has been found to differ (evidence, not proof, without a full argument).",
        "separating suffix / witness": "A concrete suffix that proves two histories are distinguishable.",
        "memory requirement": "How many distinct summary categories a language's histories genuinely need.",
    }
    for term, defn in terms.items():
        st.markdown(f"- **{term}** — {defn}")
    term_check = st.selectbox("Which term names a CONCRETE proof that two histories differ?",
                               ["finite summary", "distinguishable histories", "separating suffix / witness", "memory requirement"],
                               key=f"{instance_id}_term")
    if st.button("Check", key=f"{instance_id}_check"):
        if term_check == "separating suffix / witness":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Not quite - re-read the definitions above.")

    if is_complete(instance_id):
        st.caption("✓ Reviewed the formal vocabulary.")


# --- 7.2.10 (last real stage): mission synthesis + bridge ------------------


def _render_mission_synthesis_bridge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "synthesis")
    st.markdown("#### 🧭 Mission Synthesis")
    st.markdown(
        "> Adding more states can postpone a collision, but if the language needs arbitrarily many "
        "distinguishable histories, every fixed finite machine eventually runs out of distinct state summaries."
    )
    st.markdown("**What exactly makes two histories require different states?** That is Mission 7.3's question.")
    if st.checkbox("I'm ready to investigate what a state must actually remember.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Reached the bridge to Mission 7.3.")
