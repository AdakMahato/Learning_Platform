"""Arc 7, Mission 7.1 ("The Machine That Keeps Forgetting") - dispatched
by `config["mode"]`.

This mission revisits Arc 2's "state = compact summary of relevant past"
on a language whose relevant summary keeps growing: strings with an equal
number of 0s and 1s. Every membership check goes through
toc_finite_memory_model.equal_zeros_and_ones - never re-derived here.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_finite_memory_model as fm, toc_tokens

_NAMESPACE = "memory_collision_lab"
# Deliberately NOT f"{_NAMESPACE}_instances" - see subset_construction_board.py's
# own note; that exact key format belongs to interaction_tracking alone.
_STATE_KEY = f"{_NAMESPACE}_local_state"

_LANG = fm.ALL_ARC7_LANGUAGES["equal_counts"]
_CASE = fm.CASE_EQUAL_COUNTS


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro_and_growth")
    dispatch = {
        "intro_and_growth": _render_intro_and_growth,
        "small_budget_fail": _render_small_budget_fail,
        "saturation_bucket": _render_saturation_bucket,
        "state_summary_reveal": _render_state_summary_reveal,
        "create_collision": _render_create_collision,
        "find_separator_stage": _render_find_separator_stage,
        "try_cleverer_summary": _render_try_cleverer_summary,
        "record_hypothesis": _render_record_hypothesis,
        "formal_synthesis_bridge": _render_formal_synthesis_bridge,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown memory_collision_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 7")
    renderer(config)


# --- 7.1.1 + 7.1.2: Introduce the language, watch the difference grow -----


def _render_intro_and_growth(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 🔁 The Machine That Keeps Forgetting")
    st.markdown(f"**Target language:** {_LANG.description}.")

    positives = [w for w in _CASE.specimens if _LANG.predicate(w)]
    negatives = [w for w in _CASE.specimens if not _LANG.predicate(w)]
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Belongs:**")
        st.code(", ".join(f"'{w}'" if w else "'' (empty)" for w in positives), language=None)
    with col2:
        st.markdown("**Does not belong:**")
        st.code(", ".join(f"'{w}'" if w else "'' (empty)" for w in negatives), language=None)

    st.markdown("**Watch the running difference (count of 1s minus count of 0s) as the string grows:**")
    example = "0010110100"
    running = 0
    rows = []
    for i, ch in enumerate(example):
        running += 1 if ch == "1" else -1
        rows.append({"position": i + 1, "symbol": ch, "running difference": running})
    st.table(rows)
    st.caption("Notice the quantity itself can grow without any fixed limit as the string gets longer.")

    st.markdown("**What would a correct checker need to know, at any point, to finish correctly?**")
    options = [
        "The total length of the string so far",
        "The running difference between the number of 1s and 0s seen so far",
        "The exact sequence of symbols, in order",
        "Whether the string started with a 0 or a 1",
    ]
    choice = st.radio("Choose the single most accurate answer:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc7_required_information(_CASE.id, "the running difference between the number of 1s and 0s seen so far")
            st.success("Correct - the running difference is exactly what a correct checker must keep track of.")
        else:
            st.warning("Not quite - think about what changes as new symbols arrive, and what a correct final "
                       "decision (equal counts) actually depends on.")

    if is_complete(instance_id):
        st.caption("✓ Identified the running difference as the relevant information.")


# --- 7.1.3: Try a deliberately small budget --------------------------------


def _render_small_budget_fail(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "smallbudget")
    st.markdown("#### 🧪 Try a Small Memory Budget")
    st.markdown("Suppose the machine is only allowed to remember the running difference **capped at ±1** "
                "(three situations: -1, 0, +1).")
    summary = fm.make_capped_difference_summary("1", "0", 1)
    histories = fm.generate_prefix_family("zeros", 5) + fm.generate_prefix_family("ones", 5)
    groups = fm.find_collisions(histories, summary)
    collisions = {k: v for k, v in groups.items() if len(v) > 1}

    st.markdown("**Histories tested and where they land:**")
    st.table([{"history": h or "ε", "summary category": summary.fn(h)} for h in histories])

    st.markdown(f"With only {len(set(summary.fn(h) for h in histories))} categories available, "
                f"{len(collisions)} categories absorb more than one history.")
    if st.checkbox("I see a collision building up as the strings grow.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("Hold that thought - we are NOT yet claiming this collision proves anything. "
                "The next stages ask whether it actually matters.")

    if is_complete(instance_id):
        st.caption("✓ Observed a small budget collapsing many histories together.")


# --- 7.1.4: Saturation / bucketing -----------------------------------------


def _render_saturation_bucket(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "bucket")
    st.markdown("#### 🪣 A Bigger (Still Finite) Bucket")
    radius = st.select_slider("Bucket radius (values beyond ±radius are merged into an overflow bucket):",
                               options=[1, 2, 3], value=2, key=f"{instance_id}_radius")
    summary = fm.make_bucketed_difference_summary("1", "0", radius)
    test_string = st.text_input("Test a string against this bucket:", value="000111", key=f"{instance_id}_test")
    if st.button("Run", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        running = 0
        trace = []
        for ch in test_string:
            running += 1 if ch == "1" else (-1 if ch == "0" else 0)
            trace.append(running)
        final_bucket = summary.fn(test_string)
        st.markdown(f"Running difference trace: {trace}")
        st.markdown(f"Final bucket: **{final_bucket}**")
        case_file.set_arc7_memory_scheme(_CASE.id, f"bucketed difference (radius {radius})", budget=2 * radius + 2)

    if is_complete(instance_id):
        st.caption(f"✓ Tested a bucketed compression scheme.")


# --- 7.1.5: What histories does one compressed state represent? -----------


def _render_state_summary_reveal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reveal")
    st.markdown("#### 🔎 What Does One Situation Actually Represent?")
    st.info("Recall from Arc 2: a state is a compact summary of many possible histories, not a single one.")
    summary = fm.make_bucketed_difference_summary("1", "0", 2)
    histories = fm.generate_prefix_family("all_strings_up_to", 60, ("0", "1"))
    groups = fm.find_collisions(histories, summary)
    category = st.selectbox("Pick a summary category to inspect:", sorted(groups.keys(), key=str),
                             key=f"{instance_id}_cat")
    members = groups.get(category, [])
    st.markdown(f"**Histories that summarize to `{category}`** (showing up to 12):")
    st.code(", ".join(f"'{h}'" if h else "ε" for h in members[:12]), language=None)
    if st.checkbox("I see that one summary category stands for many different histories.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.record_arc7_history_sample(_CASE.id, members[:12])

    if is_complete(instance_id):
        st.caption("✓ Reconnected 'state' to 'summary of many histories'.")


# --- 7.1.6: Create a collision ----------------------------------------------


def _render_create_collision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "collide")
    st.markdown("#### 💥 Create a Collision")
    summary = fm.make_bucketed_difference_summary("1", "0", 2)
    st.markdown("Using the radius-2 bucket, pick two histories and see whether they land in the same bucket.")
    options = fm.generate_prefix_family("zeros", 6) + fm.generate_prefix_family("ones", 6)
    options = sorted(set(options), key=lambda w: (len(w), w))
    col1, col2 = st.columns(2)
    with col1:
        h_a = st.selectbox("History A:", options, index=options.index("000") if "000" in options else 0, key=f"{instance_id}_a")
    with col2:
        h_b = st.selectbox("History B:", options, index=options.index("0000") if "0000" in options else 1, key=f"{instance_id}_b")

    if st.button("Compare", key=f"{instance_id}_cmp"):
        cat_a, cat_b = summary.fn(h_a), summary.fn(h_b)
        st.markdown(f"`{h_a or 'ε'}` → bucket **{cat_a}**  ·  `{h_b or 'ε'}` → bucket **{cat_b}**")
        if h_a != h_b and cat_a == cat_b:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc7_collision(_CASE.id, summary.id, [h_a, h_b])
            st.session_state[f"{instance_id}_collision_pair"] = (h_a, h_b)
            st.success("Collision confirmed - both histories share the same memory situation.")
            st.markdown("**Can the machine still distinguish them later?** That's the next question.")
        else:
            st.warning("These two histories do not collide - pick a different pair (try two different lengths "
                       "of the same repeated symbol).")

    if is_complete(instance_id):
        st.caption("✓ Produced a genuine collision.")


# --- 7.1.7: Find a separating suffix ---------------------------------------


def _render_find_separator_stage(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "separate")
    st.markdown("#### 🧩 Find a Separating Suffix")
    h_a, h_b = "00", "0000"
    st.markdown(f"Collision pair: `{h_a}` and `{h_b}` (both bucket to the same radius-2 summary).")
    suffix = st.selectbox("Choose a continuation to test:", ["", "1", "11", "111", "0", "00"], key=f"{instance_id}_suf")
    if st.button("Test this continuation", key=f"{instance_id}_test"):
        ra = _LANG.predicate(h_a + suffix)
        rb = _LANG.predicate(h_b + suffix)
        st.markdown(f"`{h_a}{suffix}` → **{'BELONGS' if ra else 'DOES NOT BELONG'}**")
        st.markdown(f"`{h_b}{suffix}` → **{'BELONGS' if rb else 'DOES NOT BELONG'}**")
        case_file.record_arc7_separating_suffix(_CASE.id, h_a, h_b, suffix if ra != rb else None, ra != rb)
        if ra != rb:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.error(f"`{suffix}` IS a separating suffix - a genuine witness that these two histories cannot "
                     f"safely share one memory situation.")
        else:
            st.info(f"`{suffix}` does not separate them. That is evidence only - try another continuation.")

    if is_complete(instance_id):
        st.caption("✓ Found a real separating suffix.")


# --- 7.1.8: Try a cleverer summary ------------------------------------------


def _render_try_cleverer_summary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "clever")
    st.markdown("#### 🧠 Could a Cleverer Finite Summary Work?")
    choices = {
        "Parity of the difference (even/odd)": fm.make_parity_summary("1"),
        "Sign of the difference (-, 0, +)": fm.make_sign_summary("1", "0"),
        "Difference modulo 3": fm.make_count_diff_mod_summary("1", "0", 3),
        "Difference threshold at 5": fm.make_threshold_summary("1", 5),
    }
    label = st.selectbox("Pick an alternative finite summary to try:", list(choices.keys()), key=f"{instance_id}_pick")
    summary = choices[label]
    test_pair = st.selectbox("Test it on a growing pair:", [("00", "0000"), ("000", "000000"), ("0", "000")],
                              format_func=lambda p: f"{p[0]} vs {p[1]}", key=f"{instance_id}_pair")
    if st.button("Check for a collision, then search for a separator", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        h_a, h_b = test_pair
        collide = summary.fn(h_a) == summary.fn(h_b)
        st.markdown(f"Under **{label}**: `{h_a}` → `{summary.fn(h_a)}`, `{h_b}` → `{summary.fn(h_b)}` "
                    f"({'collide' if collide else 'do not collide'})")
        if collide:
            sep = fm.find_separator(h_a, h_b, _LANG.predicate, _LANG.alphabet, 6)
            case_file.record_arc7_separating_suffix(_CASE.id, h_a, h_b, sep.separator, sep.found)
            if sep.found:
                st.warning(f"This summary also fails: `{sep.separator}` separates `{h_a}` and `{h_b}`.")
            else:
                st.info(f"No separator found up to length {sep.bound} for this pair - evidence only, "
                        f"not a proof this summary always works.")

    if is_complete(instance_id):
        st.caption("✓ Tried an alternative finite summary.")


# --- 7.1.9: Record a hypothesis --------------------------------------------


def _render_record_hypothesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "hypothesis")
    st.markdown("#### 📝 Record Your Hypothesis")
    st.markdown("Based on what you've seen, classify this language:")
    options = ["Finite-memory-friendly - a fixed finite summary appears sufficient",
               "Candidate hard - appears to require arbitrarily many distinguishable histories",
               "Uncertain - not enough evidence yet"]
    choice = st.radio("Your hypothesis:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Record hypothesis", key=f"{instance_id}_record") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc7_language_hypothesis(_CASE.id, choice)
        case_file.record_arc7_candidate_boundary_case(_CASE.id, "equal_counts",
                                                       "candidate_hard" if "Candidate hard" in choice else
                                                       ("finite_memory_friendly" if "friendly" in choice else "uncertain"))
        st.success(f"Recorded as a **HYPOTHESIS** (not a proved theorem): {choice}")

    if is_complete(instance_id):
        st.caption("✓ Recorded a hypothesis in the Case File.")


# --- 7.1.10 (folded into the mission's completion stage in the YAML, but
# implemented here as a real final interactive stage per the platform's
# own convention that every mission's LAST real stage should still be a
# genuine interaction, with the type:completion YAML stage providing the
# short recap immediately after) --------------------------------------------


def _render_formal_synthesis_bridge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "synthesis")
    st.markdown("#### 🧭 Formal Synthesis")
    st.markdown(
        "> A finite-state machine has finitely many states. Each state summarizes many possible histories. "
        "If two histories share a state, the machine must treat them identically for every future continuation. "
        "Therefore, if some continuation requires different answers, those histories cannot safely share a state."
    )
    st.markdown("**Can increasing the number of states solve this problem forever?**")
    options = ["Yes - eventually enough states will always work",
               "No - more states can postpone a collision, but may not eliminate the underlying problem",
               "It depends on which specific machine you build"]
    choice = st.radio("Choose the best answer:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc7_machine_independent_argument(
                _CASE.id, "More states can postpone a collision but may not eliminate it if arbitrarily many "
                          "histories require distinct treatment.")
            st.success("Correct - that is exactly what Mission 7.2 investigates next.")
        else:
            st.warning("Not quite - think about whether a FIXED number of states can ever be enough if the "
                       "language keeps requiring NEW distinctions as strings grow.")

    if is_complete(instance_id):
        st.caption("✓ Reached the bridge question to Mission 7.2.")
