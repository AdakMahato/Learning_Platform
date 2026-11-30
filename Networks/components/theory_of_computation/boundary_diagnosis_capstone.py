"""Arc 7 capstone (Mission 7.6, "Diagnose the Boundary") - dispatched by
`config["mode"]`.

Language: strings over {a,b} whose length is a multiple of 3 AND contain
an even number of b's - deliberately fresh (not reused from 7.1-7.5) and
deliberately a "confusing but regular" trap: it SOUNDS like it needs
unbounded memory ("multiple of 3" sounds like counting forever) but is
actually finite-memory-friendly (the product of two small saturating
counters, 3 x 2 = 6 states). This forces genuine diagnosis rather than
pattern-matching against the arc's own worked "candidate hard" examples.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, dfa_graph, toc_finite_memory_model as fm

_NAMESPACE = "boundary_diagnosis_capstone"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_LANG = fm.CAPSTONE_LANGUAGE
_CASE = fm.CASE_CAPSTONE


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "introduce_and_hypothesis")
    dispatch = {
        "introduce_and_hypothesis": _render_introduce_and_hypothesis,
        "identify_information": _render_identify_information,
        "design_compression": _render_design_compression,
        "generate_histories_search": _render_generate_histories_search,
        "analyze_collision": _render_analyze_collision,
        "find_separator": _render_find_separator,
        "scale_argument": _render_scale_argument,
        "evidence_vs_proof_checkpoint": _render_evidence_vs_proof_checkpoint,
        "case_file_defense": _render_case_file_defense,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown boundary_diagnosis_capstone mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 7")
    renderer(config)


# --- 7.6.1 + 7.6.2: introduce the unfamiliar language + hypothesis --------


def _render_introduce_and_hypothesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "introduce")
    st.markdown("#### 🧭 Diagnose the Boundary: An Unfamiliar Language")
    st.markdown(f"**Specification:** {_LANG.description}.")
    positives = [w for w in _CASE.specimens if _LANG.predicate(w)]
    negatives = [w for w in _CASE.specimens if not _LANG.predicate(w)]
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Belongs:**")
        st.code(", ".join(f"'{w}'" if w else "ε" for w in positives), language=None)
    with col2:
        st.markdown("**Does not belong:**")
        st.code(", ".join(f"'{w}'" if w else "ε" for w in negatives), language=None)

    choice = st.radio("Your hypothesis:", ["Finite-memory-friendly", "Candidate hard", "Uncertain"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Record hypothesis", key=f"{instance_id}_record") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc7_language_hypothesis(_CASE.id, choice)
        st.success(f"Recorded as a HYPOTHESIS: {choice}. You'll test this over the next several stages.")

    if is_complete(instance_id):
        st.caption("✓ Recorded an initial hypothesis for the unfamiliar language.")


# --- 7.6.3: identify the information a machine would need ------------------


def _render_identify_information(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "identify")
    st.markdown("#### 🔍 What Information Would a Machine Need?")
    options = ["The exact length of the string read so far",
               "The length modulo 3, combined with the parity of the number of b's seen so far",
               "The full sequence of symbols in order"]
    choice = st.radio("Choose:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc7_required_information(_CASE.id, "length mod 3, combined with parity of the count of b's")
            st.success("Correct - both facts are individually finite, and their combination is still finite "
                       "(3 x 2 = 6 possibilities).")
        else:
            st.warning("Reconsider - do you need the EXACT length, or just enough to know length mod 3?")

    if is_complete(instance_id):
        st.caption("✓ Identified the required information.")


# --- 7.6.4: design a finite compression -------------------------------------


def _render_design_compression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "design")
    st.markdown("#### 🎨 Design a Finite Compression")
    st.markdown("Propose a summary combining (length mod 3) and (count of b's mod 2):")
    if st.button("Build combined summary", key=f"{instance_id}_build"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc7_memory_scheme(_CASE.id, "length mod 3 combined with b-count mod 2", budget=6)
        st.success("Combined summary defined: 3 x 2 = 6 categories.")
        st.markdown(f"This matches the real reference machine exactly: {len(_LANG.dfa.states)} states.")
        st.plotly_chart(dfa_graph.render_figure(_LANG.dfa), use_container_width=True, key=f"{instance_id}_g")

    if is_complete(instance_id):
        st.caption("✓ Designed a finite compression scheme.")


# --- 7.6.5: generate histories and search for collisions -------------------


def _render_generate_histories_search(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "generate")
    st.markdown("#### 🧪 Generate Histories and Search")
    histories = fm.generate_prefix_family("all_strings_up_to", 40, ("a", "b"))
    def combined_summary(w: str) -> tuple[int, int]:
        return (len(w) % 3, w.count("b") % 2)
    groups: dict[tuple[int, int], list[str]] = {}
    for h in histories:
        groups.setdefault(combined_summary(h), []).append(h)
    if st.button("Search for collisions", key=f"{instance_id}_search"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.record_arc7_history_sample(_CASE.id, histories[:15])
        st.markdown(f"Generated {len(histories)} histories, grouped into {len(groups)} categories.")
        biggest = max(groups.values(), key=len)
        st.markdown(f"Largest colliding group ({combined_summary(biggest[0])}): {biggest[:8]}")
        st.session_state[f"{instance_id}_groups"] = groups

    if is_complete(instance_id):
        st.caption("✓ Generated histories and located collisions.")


# --- 7.6.6: does this collision matter? -------------------------------------


def _render_analyze_collision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "analyze")
    st.markdown("#### 🔬 Does This Collision Matter?")
    h_a, h_b = "aaa", "aaaaaa"  # both length%3==0, both 0 b's -> should collide AND be harmless (both truly equivalent)
    st.markdown(f"Collision pair: `{h_a}` and `{h_b}` (both length mod 3 = 0, both 0 b's).")
    choice = st.radio("Your prediction:", ["A separator will be found - the collision is a real conflict",
                                            "No separator will be found - this collision appears harmless"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Test your prediction", key=f"{instance_id}_test"):
        result = fm.find_separator(h_a, h_b, _LANG.predicate, _LANG.alphabet, 6)
        case_file.record_arc7_separating_suffix(_CASE.id, h_a, h_b, result.separator, result.found)
        matches_harmless = not result.found and "harmless" in (choice or "")
        matches_real = result.found and "real conflict" in (choice or "")
        if matches_harmless or matches_real:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Your prediction matched: found={result.found}.")
        else:
            st.warning(f"Actual result: found={result.found}. Compare this to your prediction and reconsider why.")

    if is_complete(instance_id):
        st.caption("✓ Analyzed whether a real collision mattered.")


# --- 7.6.7: find/build a separating suffix ----------------------------------


def _render_find_separator(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "findsep")
    st.markdown("#### 🔎 Find a Separating Suffix")
    h_a, h_b = "aaa", "aaaa"  # length mod 3: 0 vs 1 -> should differ eventually
    bound = st.slider("Search bound:", 1, 6, 3, key=f"{instance_id}_bound")
    if st.button("Search", key=f"{instance_id}_search"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = fm.find_separator(h_a, h_b, _LANG.predicate, _LANG.alphabet, bound)
        case_file.record_arc7_separating_suffix(_CASE.id, h_a, h_b, result.separator, result.found)
        if result.found:
            st.success(f"`{h_a}` + `{result.separator}` vs `{h_b}` + `{result.separator}` disagree - "
                       f"genuine witness found.")
        else:
            st.info(f"No separator found up to length {bound} - try a larger bound.")

    if is_complete(instance_id):
        st.caption("✓ Found a real separating suffix.")


# --- 7.6.8: scale the argument ----------------------------------------------


def _render_scale_argument(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "scale")
    st.markdown("#### 📏 Scale the Argument")
    st.markdown("Would the SAME reasoning (pigeonhole collision + separator search) work for a machine with:")
    for n in [2, 20, 2000]:
        st.markdown(f"- **{n} states?**")
    choice = st.radio("Your answer:", ["Yes for all of them - the reasoning is machine-independent",
                                        "Only for small N", "No - each N needs a totally different argument"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Yes"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the pigeonhole argument only ever depends on the COUNT of states, never on "
                       "which particular machine you picked.")
        else:
            st.warning("Reconsider - what did the Mission 7.5 argument actually use about N?")

    if is_complete(instance_id):
        st.caption("✓ Identified the machine-independent scaling pattern.")


# --- 7.6.9: evidence vs proof checkpoint ------------------------------------


def _render_evidence_vs_proof_checkpoint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "checkpoint")
    st.markdown("#### ⚖️ Evidence vs Proof Checkpoint")
    observed = st.text_area("What was experimentally OBSERVED?",
                             value="Tested collisions and separators on several sample histories.",
                             key=f"{instance_id}_observed")
    inferred = st.text_area("What was INFERRED (but not yet proved)?",
                             value="The language appears finite-memory-friendly based on the 6-category compression.",
                             key=f"{instance_id}_inferred")
    still_needed = st.text_area("What would STILL need a formal proof?",
                                 value="A rigorous argument (e.g. Arc 8's proof technique) that no smaller "
                                       "compression works, and that this 6-state machine is truly correct.",
                                 key=f"{instance_id}_needed")
    if st.button("Save", key=f"{instance_id}_save") and observed.strip() and inferred.strip() and still_needed.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc7_evidence_vs_proof(_CASE.id, observed.strip(), inferred.strip(), still_needed.strip())
        st.success("Saved.")

    if is_complete(instance_id):
        st.caption("✓ Completed the evidence-vs-proof checkpoint.")


# --- 7.6.10 (last real stage): the structured Case File defense ------------


def _render_case_file_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defense")
    st.markdown("#### 🛡️ Case File Defense")
    st.markdown("Defend your diagnosis by matching each stage of the investigation to what actually happened.")

    questions = [
        ("Why does a finite machine have only limited state summaries?",
         ["Because it has finitely many states, each summarizing possibly many histories",
          "Because it can only read finite strings"],
         0),
        ("Why can a collision occur?",
         ["Because the pigeonhole principle forces it once histories outnumber states",
          "Because the machine was built incorrectly"],
         0),
        ("Why is a collision alone insufficient?",
         ["Because it doesn't yet show the language needs different treatment for the two histories",
          "Because collisions never actually happen"],
         0),
        ("How does a separating suffix matter?",
         ["It is a concrete witness that the language treats the two histories differently",
          "It merely makes the string longer"],
         0),
        ("Why does needing arbitrarily many distinctions defeat every finite budget?",
         ["Because no fixed N states can ever provide arbitrarily many distinct summaries",
          "Because computers eventually run out of memory"],
         0),
        ("Why is this a proof STRATEGY rather than one more failed construction?",
         ["Because it is parameterized over an arbitrary N, not tied to one specific machine",
          "Because it uses bigger numbers than earlier attempts"],
         0),
    ]
    all_correct = True
    answers = []
    for i, (q, opts, correct_idx) in enumerate(questions):
        pick = st.radio(q, opts, key=f"{instance_id}_q{i}", index=None)
        answers.append(pick)
        if pick != opts[correct_idx]:
            all_correct = False

    diagnosis = st.selectbox("Final verdict for THIS language:",
                              ["Finite-memory-friendly (a real finite compression exists)",
                               "Candidate hard (appears to require unbounded distinctions)"],
                              key=f"{instance_id}_verdict")

    if st.button("Submit defense", key=f"{instance_id}_submit"):
        if None not in answers and all_correct and diagnosis.startswith("Finite-memory-friendly"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc7_final_diagnosis(_CASE.id, diagnosis)
            st.success("Defense accepted. Correct verdict: this language IS finite-memory-friendly - the "
                       "'multiple of 3' framing sounded unbounded, but length-mod-3 combined with b-count-mod-2 "
                       "is a genuine finite compression.")
            st.markdown("**Bridge to Arc 8:** We have discovered the finite-memory wall. Next, we need a formal "
                        "proof technique.")
        elif None in answers:
            st.warning("Answer every question before submitting.")
        elif not diagnosis.startswith("Finite-memory-friendly"):
            st.warning("Reconsider your verdict - review Mission 7.6.4's compression design.")
        else:
            st.warning("One or more reasoning answers need reconsideration - review the earlier stages.")

    if is_complete(instance_id):
        st.caption("✓ Defended the final diagnosis with structured reasoning.")
