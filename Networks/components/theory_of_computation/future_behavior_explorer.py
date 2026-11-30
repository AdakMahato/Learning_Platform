"""Arc 7, Mission 7.3 ("What Must a State Remember?") - dispatched by
`config["mode"]`. The conceptual center of the arc: the Future Behavior
Matrix (rows=prefixes, columns=suffixes, cells=accept/reject) and the
witness/separator finder built directly on
toc_finite_memory_model.find_separator.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_finite_memory_model as fm

_NAMESPACE = "future_behavior_explorer"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_LANG = fm.ALL_ARC7_LANGUAGES["equal_counts"]
_CASE = fm.CASE_EQUAL_COUNTS
_PROFILE_SUFFIXES = ["", "0", "1", "00", "01", "10", "11"]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "same_state_and_examples")
    dispatch = {
        "same_state_and_examples": _render_same_state_and_examples,
        "future_behavior_profile": _render_future_behavior_profile,
        "compare_profiles": _render_compare_profiles,
        "witness_finder": _render_witness_finder,
        "choose_separator": _render_choose_separator,
        "no_short_witness": _render_no_short_witness,
        "pigeonhole_pressure": _render_pigeonhole_pressure,
        "collision_separator_sequence": _render_collision_separator_sequence,
        "reverse_engineer_memory": _render_reverse_engineer_memory,
        "classify_compressible": _render_classify_compressible,
        "formal_synthesis_bridge": _render_formal_synthesis_bridge,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown future_behavior_explorer mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 7")
    renderer(config)


def _profile(prefix: str, suffixes: list[str]) -> list[tuple[str, bool]]:
    return [(suf, _LANG.predicate(prefix + suf)) for suf in suffixes]


# --- 7.3.1 + 7.3.2: same-state question + worked examples ------------------


def _render_same_state_and_examples(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "samestate")
    st.markdown("#### 🪞 If Two Histories Share a State...")
    st.markdown("Suppose a correct machine ends up in the SAME state after reading prefix `u` and prefix `v`. "
                "What must be true about every possible future suffix `x`?")
    options = ["The machine can react differently to x for u vs v, as long as it's usually right",
               "u·x and v·x must always get the SAME final accept/reject result",
               "Only short suffixes x need to agree"]
    choice = st.radio("Choose the correct answer:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - a deterministic machine has no way to react differently once it has "
                       "forgotten which one it started from.")
            st.markdown("**Worked example:** `01` and `10` both keep equal counts. Watch a few completions:")
            for suf in ["", "0", "1", "00"]:
                r1, r2 = _LANG.predicate("01" + suf), _LANG.predicate("10" + suf)
                st.markdown(f"`01{suf}` → {'BELONGS' if r1 else 'no'}  ·  `10{suf}` → {'BELONGS' if r2 else 'no'} "
                            f"{'✓ agree' if r1 == r2 else '✗ DISAGREE'}")
        else:
            st.warning("Reconsider - a DFA's next move depends only on its current state, never on how it got there.")

    if is_complete(instance_id):
        st.caption("✓ Established the same-state constraint.")


# --- 7.3.3: future behavior profile -----------------------------------------


def _render_future_behavior_profile(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "profile")
    st.markdown("#### 📋 A Prefix's Future Behavior Profile")
    prefix = st.text_input("Prefix to profile:", value="00", key=f"{instance_id}_prefix")
    if st.button("Build profile", key=f"{instance_id}_build"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        prof = _profile(prefix, _PROFILE_SUFFIXES)
        st.table([{"suffix": s or "ε", "result": "✓ belongs" if v else "✗ rejects"} for s, v in prof])
        case_file.record_arc7_future_behavior_profile(_CASE.id, prefix, prof)
        st.caption("This is an EXPERIMENTAL profile over the tested suffixes only - not a complete "
                   "mathematical characterization of every possible future.")

    if is_complete(instance_id):
        st.caption("✓ Built a future-behavior profile.")


# --- 7.3.4: compare two profiles side by side -------------------------------


def _render_compare_profiles(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "compareprof")
    st.markdown("#### 🔬 The Future Behavior Matrix")
    col1, col2 = st.columns(2)
    with col1:
        u = st.text_input("Prefix u:", value="00", key=f"{instance_id}_u")
    with col2:
        v = st.text_input("Prefix v:", value="0000", key=f"{instance_id}_v")
    if st.button("Compare", key=f"{instance_id}_cmp"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        prof_u = _profile(u, _PROFILE_SUFFIXES)
        prof_v = _profile(v, _PROFILE_SUFFIXES)
        rows = []
        differs_at = []
        for (su, ru), (sv, rv) in zip(prof_u, prof_v):
            rows.append({"suffix": su or "ε", f"u={u!r}": "✓" if ru else "×", f"v={v!r}": "✓" if rv else "×",
                         "differs?": "⚠ YES" if ru != rv else ""})
            if ru != rv:
                differs_at.append(su)
        st.table(rows)
        case_file.record_arc7_future_behavior_profile(_CASE.id, u, prof_u)
        case_file.record_arc7_future_behavior_profile(_CASE.id, v, prof_v)
        if differs_at:
            st.error(f"A differing column is a witness: suffix `{differs_at[0]}` separates `{u}` and `{v}`.")
            case_file.record_arc7_separating_suffix(_CASE.id, u, v, differs_at[0], True)
        else:
            st.info("No differing column among the tested suffixes - evidence only, not a proof of equivalence.")
            case_file.record_arc7_separating_suffix(_CASE.id, u, v, None, False)

    if is_complete(instance_id):
        st.caption("✓ Built the Future Behavior Matrix for a real pair.")


# --- 7.3.5: the witness/separator finder tool ------------------------------


def _render_witness_finder(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "witnessfinder")
    st.markdown("#### 🔎 The Witness Finder")
    col1, col2, col3 = st.columns(3)
    with col1:
        u = st.text_input("Prefix u:", value="01", key=f"{instance_id}_u")
    with col2:
        v = st.text_input("Prefix v:", value="10", key=f"{instance_id}_v")
    with col3:
        bound = st.slider("Max suffix length B:", 0, 6, 3, key=f"{instance_id}_b")
    if st.button("Search for a separator", key=f"{instance_id}_search"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = fm.find_separator(u, v, _LANG.predicate, _LANG.alphabet, bound)
        case_file.record_arc7_separating_suffix(_CASE.id, u, v, result.separator, result.found)
        if result.found:
            st.success(f"Witness found: `{result.separator}`.")
        else:
            st.info(f"No separator found up to length {bound}. This is NOT the same as 'equivalent' - "
                    f"only 'not found within this bound.'")
        st.caption(f"Tested {len(result.tested_suffixes)} suffixes in deterministic increasing-length order.")

    if is_complete(instance_id):
        st.caption("✓ Used the witness finder on a real pair.")


# --- 7.3.6: learner chooses the separating suffix ---------------------------


def _render_choose_separator(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "chooseseparator")
    st.markdown("#### ✅ Choose a Separating Suffix")
    u, v = "0", "000"
    st.markdown(f"Prefixes: `{u}` and `{v}`. Which of these suffixes separates them?")
    candidates = ["", "1", "11", "0"]
    choice = st.radio("Pick one:", candidates, format_func=lambda s: s or "ε", key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        ra, rb = _LANG.predicate(u + choice), _LANG.predicate(v + choice)
        if ra != rb:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc7_separating_suffix(_CASE.id, u, v, choice, True)
            st.success(f"Correct - `{choice or 'ε'}` really does separate `{u}` and `{v}` "
                       f"({'BELONGS' if ra else 'no'} vs {'BELONGS' if rb else 'no'}).")
        else:
            st.warning(f"`{choice or 'ε'}` does not separate them ({ra} vs {rb} agree) - try another suffix.")

    if is_complete(instance_id):
        st.caption("✓ Correctly identified a separating suffix.")


# --- 7.3.7: a pair with no short witness ------------------------------------


def _render_no_short_witness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "noshortwitness")
    st.markdown("#### 🕳️ No Short Witness Found")
    u, v = "01", "10"
    bound = st.slider("Search bound:", 1, 8, 4, key=f"{instance_id}_bound")
    if st.button("Search", key=f"{instance_id}_search"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = fm.find_separator(u, v, _LANG.predicate, _LANG.alphabet, bound)
        case_file.record_arc7_separating_suffix(_CASE.id, u, v, result.separator, result.found)
        if result.found:
            st.warning(f"A separator WAS found: `{result.separator}` (try lowering the bound to see the 'not found' case).")
        else:
            st.info(f"**No short witness has been found** up to length {bound}. "
                    f"We say this - never 'these are proven equivalent.'")
    st.caption("(In fact `01` and `10` genuinely never diverge under equal-counts - but that would require "
               "a separate argument to establish, not just a bounded search coming up empty.)")

    if is_complete(instance_id):
        st.caption("✓ Practiced the 'no short witness' wording discipline.")


# --- 7.3.8: pigeonhole pressure ---------------------------------------------


def _render_pigeonhole_pressure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pigeonhole73")
    st.markdown("#### 🕳️ Many Prefixes, Finite States")
    n = st.number_input("Suppose a machine has this many states:", min_value=2, max_value=10, value=4, key=f"{instance_id}_n")
    histories = fm.generate_prefix_family("zeros", int(n) + 1)
    st.markdown(f"Here are **{len(histories)}** prefixes (N+1 for N={n}): {histories}")
    st.markdown(f"With only {n} states available, at least two of these {len(histories)} prefixes MUST share a state.")
    if st.checkbox("I understand this is forced by the pigeonhole principle, for any such machine.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Connected pigeonhole pressure to prefix families.")


# --- 7.3.9: the full collision -> separator -> contradiction sequence -----


def _render_collision_separator_sequence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "sequence")
    st.markdown("#### ⛓️ The Contradiction Chain")
    steps = [
        "Two histories collide into the same state.",
        "The machine must react identically to every suffix from that state.",
        "The language requires a DIFFERENT result for some suffix.",
        "Contradiction: the machine cannot be both identical-reacting and correct.",
    ]
    st.caption("Assign each statement to its position in the causal chain (1st through 4th).")
    picks = [
        st.selectbox(f"Step {i + 1}:", steps, key=f"{instance_id}_step{i}", index=None)
        for i in range(4)
    ]
    if st.button("Check order", key=f"{instance_id}_check"):
        if None not in picks and picks == steps:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct chain - this exact sequence is the heart of the Arc 7 argument.")
        elif None in picks:
            st.warning("Assign all four steps before checking.")
        else:
            st.warning("Not quite in order yet - reconsider the causal order: collision happens first, then "
                       "forced identical reaction, then the language's real requirement, then contradiction.")

    if is_complete(instance_id):
        st.caption("✓ Assembled the contradiction chain correctly.")


# --- 7.3.10: reverse-engineer required memory across several languages ----


def _render_reverse_engineer_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reverse")
    st.markdown("#### 🔧 Reverse-Engineer the Required Memory")
    options = {
        "ends_in_b": "the identity of the most recent symbol",
        "odd_1s": "the parity of the count of 1s",
        "count_diff_mod_5": "the running difference, taken modulo 5",
        "equal_counts": "the exact running difference (unbounded)",
    }
    lang_id = st.selectbox("Pick a language:", list(options.keys()), format_func=lambda k: fm.ALL_ARC7_LANGUAGES[k].description,
                            key=f"{instance_id}_lang")
    guess = st.selectbox("What information does it need to remember?", list(options.values()), key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if guess == options[lang_id]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Not quite - think about the SMALLEST fact that changes future acceptance.")

    if is_complete(instance_id):
        st.caption("✓ Reverse-engineered required memory for a language.")


# --- 7.3.11: classify (not just regular/non-regular) ------------------------


def _render_classify_compressible(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classify73")
    st.markdown("#### 🏷️ Classify: Compressible or Not?")
    items = ["ends_in_b", "count_diff_mod_5", "equal_counts", "zero_n_one_n"]
    answers: dict[str, str] = {}
    for item in items:
        lang = fm.ALL_ARC7_LANGUAGES.get(item) or None
        desc = lang.description if lang else "strings of the form 0^n 1^n"
        answers[item] = st.radio(desc, ["Finitely compressible", "Candidate unbounded-distinction requirement"],
                                  key=f"{instance_id}_{item}", index=None)
    if st.button("Check all", key=f"{instance_id}_check"):
        correct = {"ends_in_b": "Finitely compressible", "count_diff_mod_5": "Finitely compressible",
                   "equal_counts": "Candidate unbounded-distinction requirement",
                   "zero_n_one_n": "Candidate unbounded-distinction requirement"}
        if all(answers[k] == correct[k] for k in items):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All correct.")
        else:
            wrong = [k for k in items if answers[k] != correct[k]]
            st.warning(f"Reconsider: {', '.join(wrong)}.")

    if is_complete(instance_id):
        st.caption("✓ Classified compressibility for several languages.")


# --- 7.3.12 (last real stage): formal synthesis + bridge to Arc 6 ---------


def _render_formal_synthesis_bridge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "synthesis73")
    st.markdown("#### 🧭 Formal Synthesis")
    st.info("Recall Arc 6: states can be MERGED when no future continuation distinguishes them.")
    st.markdown(
        "> If infinitely many histories require pairwise different future behavior, no finite state set "
        "can preserve all of those distinctions."
    )
    st.markdown("**What if a language requires arbitrarily many histories to remain distinguishable?** "
                "That is the inverse pressure of minimization, and Mission 7.4 investigates exactly which "
                "kinds of information create that pressure.")
    if st.checkbox("I see the connection: Arc 6 merges when possible, Arc 7 asks when it's NOT possible.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Connected minimization (Arc 6) to the finite-memory wall (Arc 7).")
