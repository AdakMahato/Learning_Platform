"""Arc 7, Mission 7.4 ("Find the Information That Cannot Be Compressed") -
dispatched by `config["mode"]`. Prevents overgeneralization: some kinds of
information compress into finite states (modulo, threshold), others
resist it (exact matching counts, mirrored content, nesting depth).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_finite_memory_model as fm

_NAMESPACE = "compression_attack_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "counting_case_and_dependency")
    dispatch = {
        "counting_case_and_dependency": _render_counting_case_and_dependency,
        "matching_case": _render_matching_case,
        "palindrome_case": _render_palindrome_case,
        "nesting_case": _render_nesting_case,
        "finite_counter_comparison": _render_finite_counter_comparison,
        "modulo_compression": _render_modulo_compression,
        "threshold_compression": _render_threshold_compression,
        "compression_design_studio": _render_compression_design_studio,
        "language_diagnosis": _render_language_diagnosis,
        "case_file_update": _render_case_file_update,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown compression_attack_lab mode: '{mode}'")
        return
    renderer(config)


# --- 7.4.1 + 7.4.2: 0^n1^n counting case ------------------------------------


def _render_counting_case_and_dependency(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "counting")
    case = fm.CASE_ZERO_N_ONE_N
    case_file.ensure_case(case, arc_label="Arc 7")
    lang = fm.ALL_ARC7_LANGUAGES["zero_n_one_n"]
    st.markdown("#### 🔢 The Counting Case: 0ⁿ1ⁿ")
    st.markdown(f"**Language:** {lang.description}.")
    n = st.slider("Number of leading 0s already read (n):", 0, 8, 3, key=f"{instance_id}_n")
    prefix = "0" * n
    st.markdown(f"After reading `{prefix or 'ε'}`, exactly how many more 1s would complete membership?")
    guess = st.number_input("Your answer:", min_value=0, max_value=20, value=0, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if int(guess) == n:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc7_required_information(case.id, "the exact number of leading 0s read so far")
            st.success(f"Correct - exactly {n} more 1s are required, and this exact number changes with n.")
        else:
            st.warning(f"Not quite - reconsider: {prefix or 'ε'} needs exactly n={n} more 1s to balance.")

    if is_complete(instance_id):
        st.caption("✓ Established that the required future depends on the EXACT count of 0s read.")


# --- 7.4.3: matching case (equal counts) ------------------------------------


def _render_matching_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "matching")
    case = fm.CASE_EQUAL_COUNTS
    case_file.ensure_case(case, arc_label="Arc 7")
    lang = fm.ALL_ARC7_LANGUAGES["equal_counts"]
    st.markdown("#### ⚖️ The Matching Case: Equal Counts")
    st.markdown(f"**Language:** {lang.description}.")
    prefix = st.text_input("Prefix so far:", value="0001", key=f"{instance_id}_prefix")
    diff = prefix.count("1") - prefix.count("0")
    st.markdown(f"Running difference (1s - 0s): **{diff}**")
    st.markdown("What growing RELATIONSHIP must the machine preserve for a correct future decision?")
    options = ["The exact difference between the two counts", "Only whether the difference is positive or negative",
               "Nothing - the order of symbols is all that matters"]
    choice = st.radio("Choose:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[0]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the exact difference is needed because it can be undone by exactly that many "
                       "opposite symbols later, and no fewer.")
        else:
            st.warning("Reconsider: could a wrong guess at the exact difference cause a wrong final verdict?")

    if is_complete(instance_id):
        st.caption("✓ Identified the growing relationship equal-counts requires.")


# --- 7.4.4: palindrome-style case (mirror) ----------------------------------


def _render_palindrome_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "palindrome")
    case = fm.CASE_MIRROR
    case_file.ensure_case(case, arc_label="Arc 7")
    lang = fm.ALL_ARC7_LANGUAGES["mirror"]
    st.markdown("#### 🪞 The Mirror Case")
    st.markdown(f"**Language:** {lang.description}.")
    u = st.text_input("First half u (before the # separator):", value="011", key=f"{instance_id}_u")
    st.markdown(f"After reading `{u}#`, what must the machine remember to check the rest?")
    options = ["Just the length of u", "The exact sequence of symbols in u, in order",
               "Only the number of 1s in u"]
    choice = st.radio("Choose:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc7_required_information(case.id, "the exact sequence of symbols in the first half, in order")
            st.success(f"Correct - `{u}` requires exactly `{u[::-1]}` afterward; a different u before the # "
                       f"almost always requires a different continuation. (We defer HOW a machine could store "
                       f"this to a later arc - here we only ask WHAT information is needed.)")
        else:
            st.warning("Reconsider - two different values of u with the same length or same symbol-count can "
                       "still need completely different completions.")

    if is_complete(instance_id):
        st.caption("✓ Identified what the mirror language needs to remember.")


# --- 7.4.5: nesting case (balanced parens intuition only) ------------------


def _render_nesting_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "nesting")
    case = fm.CASE_BALANCED_PARENS
    case_file.ensure_case(case, arc_label="Arc 7")
    st.markdown("#### 🪺 The Nesting Case (Intuition Only)")
    st.markdown("Balanced-delimiter examples: `()`, `(())`, `((()))`.")
    examples = ["(", "((", "((("]
    st.table([{"prefix": e, "open parens still needing a close": e.count("(")} for e in examples])
    st.markdown("**What grows here?**")
    options = ["The total string length only", "The current 'nesting depth' (open parens not yet closed)",
               "Nothing grows - a fixed few states are always enough"]
    choice = st.radio("Choose:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the current nesting depth can grow without bound. HOW a machine might track "
                       "an unbounded depth (a stack) is a question for a later arc - here we only note that "
                       "the depth itself is the growing quantity.")
        else:
            st.warning("Reconsider what changes as more '(' are read without a matching ')'.")

    if is_complete(instance_id):
        st.caption("✓ Identified nesting depth as the growing quantity (stacks deferred to a later arc).")


# --- 7.4.6: finite counter comparison ---------------------------------------


def _render_finite_counter_comparison(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "finitecounter")
    st.markdown("#### 🆚 A Saturating Counter vs Equal Counts")
    lang_a = fm.ALL_ARC7_LANGUAGES["at_least_three_1s"]
    lang_b = fm.ALL_ARC7_LANGUAGES["equal_counts"]
    st.markdown(f"**A:** {lang_a.description}. **B:** {lang_b.description}.")
    st.markdown("**Why can A saturate into a small finite set of categories, while B appears to keep needing more?**")
    options = ["A's relevant count stops mattering past a fixed threshold; B's relevant difference never stops mattering",
               "A has fewer symbols in its alphabet",
               "B is simply a longer language description"]
    choice = st.radio("Choose:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == options[0]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - once A sees three 1s, no future input can change the verdict; B's balance "
                       "can always be tipped back by enough of the other symbol, no matter how large it gets.")
        else:
            st.warning("Reconsider what a THIRD 1 changes for A versus what one more 0 or 1 changes for B.")

    if is_complete(instance_id):
        st.caption("✓ Contrasted a saturating counter with a non-saturating one.")


# --- 7.4.7: modulo compression ----------------------------------------------


def _render_modulo_compression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "modulo")
    st.markdown("#### 🔁 Modulo Compression")
    k = st.select_slider("Modulus k:", options=[3, 5], value=3, key=f"{instance_id}_k")
    summary = fm.make_modulo_summary("1", k)
    exact = fm.make_exact_count_summary("1")
    histories = fm.generate_prefix_family("ones", 12)
    st.table([{"history": h or "ε", "exact count": exact.fn(h), f"count mod {k}": summary.fn(h)} for h in histories])
    if st.checkbox(f"I see that count-mod-{k} stays within {k} categories no matter how long the family grows.",
                   key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Confirmed modulo compression stays finite.")


# --- 7.4.8: threshold compression -------------------------------------------


def _render_threshold_compression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "threshold")
    st.markdown("#### 🚧 Threshold Compression")
    st.markdown("`count(0) ≤ 7` can use buckets: 0,1,2,3,4,5,6,7,8+.")
    st.markdown("**Can this same bucketing strategy decide EXACT equality of counts for arbitrary numbers?**")
    options = ["Yes - just use enough buckets", "No - a bucket beyond the threshold conflates every larger count together"]
    choice = st.radio("Choose:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if "No" in choice:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            summary = fm.make_threshold_summary("0", 4)
            st.success("Correct. Demonstration: with threshold 4, both '0000' and '00000' bucket to the same "
                       f"category (`{summary.fn('0000')}` vs `{summary.fn('00000')}`) - exact equality between "
                       "them is lost forever once bucketed.")
        else:
            st.warning("Reconsider: what happens to two DIFFERENT large counts once both exceed the threshold?")

    if is_complete(instance_id):
        st.caption("✓ Found the reason threshold bucketing cannot decide exact equality.")


# --- 7.4.9: Compression Design Studio ---------------------------------------


def _render_compression_design_studio(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "studio")
    case = fm.CASE_EQUAL_COUNTS
    case_file.ensure_case(case, arc_label="Arc 7")
    lang = fm.ALL_ARC7_LANGUAGES["equal_counts"]
    st.markdown("#### 🎨 Compression Design Studio")
    st.markdown(f"Design a finite summary for: {lang.description}.")
    choices = {
        "Parity of the difference": fm.make_parity_summary("1"),
        "Sign of the difference": fm.make_sign_summary("1", "0"),
        "Difference capped at ±3": fm.make_capped_difference_summary("1", "0", 3),
        "Difference modulo 4": fm.make_count_diff_mod_summary("1", "0", 4),
    }
    label = st.selectbox("Your proposed summary:", list(choices.keys()), key=f"{instance_id}_pick")
    if st.button("Test this summary", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        summary = choices[label]
        histories = fm.generate_prefix_family("zeros", 8) + fm.generate_prefix_family("ones", 8)
        groups = fm.find_collisions(histories, summary)
        collisions = {k: v for k, v in groups.items() if len(v) > 1}
        case_file.set_arc7_memory_scheme(case.id, label)
        st.markdown(f"Categories used: {len(groups)}. Collisions among tested histories: {len(collisions)}.")
        if collisions:
            h_a, h_b = next(iter(collisions.values()))[:2]
            sep = fm.find_separator(h_a, h_b, lang.predicate, lang.alphabet, 6)
            case_file.record_arc7_collision(case.id, summary.id, [h_a, h_b])
            case_file.record_arc7_separating_suffix(case.id, h_a, h_b, sep.separator, sep.found)
            if sep.found:
                st.error(f"'{label}' loses needed information: `{h_a}` and `{h_b}` collide, and `{sep.separator}` "
                         f"separates them under the real language.")
            else:
                st.info(f"`{h_a}` and `{h_b}` collide under '{label}', but no separator was found up to length 6 "
                        f"for THIS pair - evidence only.")
        else:
            st.info("No collisions among the tested histories for this summary (yet).")

    if is_complete(instance_id):
        st.caption("✓ Tested a proposed compression scheme end-to-end.")


# --- 7.4.10: language diagnosis ---------------------------------------------


def _render_language_diagnosis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "diagnosis")
    st.markdown("#### 🩺 Language Diagnosis")
    items = {
        "zeros_at_most_seven": fm.ALL_ARC7_LANGUAGES["zeros_at_most_seven"],
        "zero_n_one_n": fm.ALL_ARC7_LANGUAGES["zero_n_one_n"],
        "count_diff_mod_5": fm.ALL_ARC7_LANGUAGES["count_diff_mod_5"],
        "balanced_parens": fm.ALL_ARC7_LANGUAGES["balanced_parens"],
    }
    answers = {}
    for key, lang in items.items():
        answers[key] = st.radio(lang.description,
                                 ["Finite-memory-friendly", "Candidate unbounded-memory challenge", "Uncertain"],
                                 key=f"{instance_id}_{key}", index=None)
    if st.button("Check diagnoses", key=f"{instance_id}_check"):
        correct = {"zeros_at_most_seven": "Finite-memory-friendly", "zero_n_one_n": "Candidate unbounded-memory challenge",
                   "count_diff_mod_5": "Finite-memory-friendly", "balanced_parens": "Candidate unbounded-memory challenge"}
        if all(answers[k] == correct[k] for k in items):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            for k in items:
                case_file.record_arc7_candidate_boundary_case(
                    fm.CASE_EQUAL_COUNTS.id, k,
                    "finite_memory_friendly" if correct[k] == "Finite-memory-friendly" else "candidate_hard")
            st.success("All correct.")
        else:
            wrong = [k for k in items if answers[k] != correct[k]]
            st.warning(f"Reconsider: {', '.join(wrong)}.")

    if is_complete(instance_id):
        st.caption("✓ Diagnosed several unfamiliar languages.")


# --- 7.4.11 (last real stage): Case File update -----------------------------


def _render_case_file_update(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "casefileupdate")
    case = fm.CASE_EQUAL_COUNTS
    case_file.ensure_case(case, arc_label="Arc 7")
    st.markdown("#### 📁 Case File Update")
    st.markdown("Record your investigation findings for the equal-counts language.")
    required_info = st.text_input("Required information:", value="the exact running difference between counts",
                                   key=f"{instance_id}_info")
    scheme = st.selectbox("Attempted compression:", ["sign of the difference", "difference modulo 4", "capped difference at ±3"],
                           key=f"{instance_id}_scheme")
    confidence = st.select_slider("Current confidence this is a candidate-hard language:",
                                   options=["low", "medium", "high"], value="high", key=f"{instance_id}_conf")
    unproved = st.text_area("What remains unproved?",
                             value="A rigorous argument that works for an arbitrary finite number of states.",
                             key=f"{instance_id}_unproved")
    if st.button("Save to Case File", key=f"{instance_id}_save") and required_info.strip() and unproved.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc7_required_information(case.id, required_info.strip())
        case_file.set_arc7_memory_scheme(case.id, scheme)
        case_file.set_arc7_evidence_vs_proof(case.id, f"confidence: {confidence}",
                                              "compression attempts repeatedly lose needed information",
                                              unproved.strip())
        st.success("Saved.")

    if is_complete(instance_id):
        st.caption("✓ Updated the Case File with this investigation's findings.")
