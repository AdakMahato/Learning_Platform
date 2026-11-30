"""Arc 13, Mission 13.4 ("The CFL Pumping Machine") - dispatched by
config["mode"]. ALSO the "toc_cfl_pumping_machine" Sandbox signature
system (mode "sandbox_explore").

Every number/result on screen is computed by toc_cfl_pumping_model.py -
never a decorative diagram (master prompt S12/S63). The canonical witness
is z = 0^p 1^p 2^p with p=3, the exact running example from Missions
13.1-13.3.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_tokens
from components.theory_of_computation import toc_cfl_pumping_model as cpm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "cfl_pumping_machine"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_P = 3
_Z = "0" * _P + "1" * _P + "2" * _P  # "000111222"


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "retrieve_regular_pumping_lemma")
    dispatch = {
        "retrieve_regular_pumping_lemma": _render_retrieve_regular,
        "five_pieces": _render_five_pieces,
        "two_pumpable_regions": _render_two_pumpable_regions,
        "pumping_window": _render_pumping_window,
        "exact_theorem_conditions": _render_exact_theorem_conditions,
        "quantifier_tracker": _render_quantifier_tracker,
        "valid_invalid_decompositions": _render_valid_invalid_decompositions,
        "why_one_decomposition_insufficient": _render_why_one_insufficient,
        "pump_i_0": _render_pump_i0,
        "pump_i_2": _render_pump_i2,
        "language_invariant_inspector": _render_invariant_inspector,
        "positive_control": _render_positive_control,
        "misleading_successful_pump": _render_misleading_pump,
        "structured_theorem_assembly": _render_theorem_assembly,
        "independent_theorem_explanation": _render_independent_explanation,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown cfl_pumping_machine mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 13")
    renderer(config)


def _render_retrieve_regular(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Retrieve the Regular Pumping Lemma")
    st.markdown("Arc 8's version: `w = xyz`, `|xy| ≤ p`, `|y| > 0`, and `xyⁱz ∈ L` for every `i ≥ 0` - "
                "ONE pumpable region, `y`.")
    choice = st.radio("The CFL version will need MORE pumpable regions because:",
                       ["A CFG's derivation can recurse in two independent places at once, not just one",
                        "CFLs are simply bigger, so more letters are needed"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "recurse in two" in choice:
            st.success("Correct.")
        else:
            st.warning("Think about a grammar like S → 0 S 1 - the recursion happens on BOTH sides of the middle at once.")
    if is_complete(instance_id):
        st.caption("✓ Retrieved the regular Pumping Lemma as a starting point.")


def _render_five_pieces(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 5️⃣ Five Pieces: u, v, w, x, y")
    toc_tokens.render_token_strip(_Z)
    st.markdown(f"z = `{_Z}`, p = {_P}. Split it into u, v, w, x, y.")
    u = st.text_input("u", value="00", key=f"{instance_id}_u")
    v = st.text_input("v", value="0", key=f"{instance_id}_v")
    w = st.text_input("w", value="", key=f"{instance_id}_w")
    x = st.text_input("x", value="1", key=f"{instance_id}_x")
    y = st.text_input("y", value="11222", key=f"{instance_id}_y")
    if st.button("Check reconstruction", key=f"{instance_id}_check"):
        d = cpm.CFLDecomposition(u, v, w, x, y)
        if d.z == _Z:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"u+v+w+x+y = {d.z!r} correctly reconstructs z.")
        else:
            st.warning(f"u+v+w+x+y = {d.z!r} does not equal z = {_Z!r}. Adjust the pieces.")
    if is_complete(instance_id):
        st.caption("✓ Reconstructed z from five real pieces.")


def _render_two_pumpable_regions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Two Pumpable Regions")
    d = cpm.CFLDecomposition("00", "0", "", "1", "11222")
    st.code(d.label(), language=None)
    st.markdown("Both **v** and **x** get pumped together: `u vⁱ w xⁱ y`.")
    i = st.slider("i", 0, 3, 2, key=f"{instance_id}_i")
    st.code(f"pump({i}) = {d.pump(i)!r}", language=None)
    choice = st.radio("If we only pumped v and left x fixed, would this still be the CFL Pumping Lemma?",
                       ["Yes, same thing", "No - the theorem specifically pumps v AND x together, by the same i"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct.")
        else:
            st.warning("The theorem's own statement pairs v and x under the same exponent i - see uvⁱwxⁱy.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed v and x are pumped together, by the same i.")


def _render_pumping_window(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🪟 The Pumping Window")
    d = cpm.CFLDecomposition("00", "0", "", "1", "11222")
    start, end = d.vwx_span()
    st.code(_Z, language=None)
    st.caption(f"vwx window spans positions [{start}, {end}) - length {end - start}, out of p = {_P}.")
    st.markdown(f"`vwx` = `{d.vwx}`")
    choice = st.radio(f"Can this window (length {end-start}) ever be longer than p={_P}?",
                       ["Yes, if u is small enough", "No - |vwx| ≤ p is a hard constraint of the theorem"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - |vwx| ≤ p always, regardless of where the window sits.")
        else:
            st.warning("|vwx| ≤ p is a REQUIRED constraint on every valid decomposition, not a coincidence of this example.")
    if is_complete(instance_id):
        st.caption("✓ Identified the pumping window and its length constraint.")


def _render_exact_theorem_conditions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Exact Theorem Conditions")
    candidates = {
        "valid": cpm.CFLDecomposition("00", "0", "", "1", "11222"),
        "too_long": cpm.CFLDecomposition("", "0001", "", "1", "1222"),
        "empty_vx": cpm.CFLDecomposition("000", "", "1", "", "11222"),
    }
    key = st.selectbox("Choose a candidate decomposition to check", list(candidates), key=f"{instance_id}_pick")
    d = candidates[key]
    st.code(d.label(), language=None)
    if st.button("Validate", key=f"{instance_id}_validate"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        v = cpm.validate_cfl_decomposition(_Z, _P, d)
        for r in v.reasons:
            (st.success if "exceeds" not in r and "= 0" not in r else st.error)(r)
        st.markdown(f"**Overall valid: {v.valid}**")
    if is_complete(instance_id):
        st.caption("✓ Checked a decomposition against both real theorem constraints.")


def _render_quantifier_tracker(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Quantifier Tracker")
    st.markdown("Assemble the theorem's quantifier structure, in the correct order.")
    labels = {q.id: q.symbol for q in cpm.CFL_PUMPING_LEMMA_QUANTIFIERS}
    order = []
    remaining = list(labels)
    for i in range(len(labels)):
        pick = st.selectbox(f"Step {i + 1}", [""] + [labels[k] for k in remaining], key=f"{instance_id}_step{i}")
        if pick:
            picked_id = next(k for k, v in labels.items() if v == pick)
            order.append(picked_id)
            remaining = [k for k in remaining if k != picked_id]
    if st.button("Check order", key=f"{instance_id}_check") and len(order) == len(labels):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if cpm.check_quantifier_order(order):
            st.success("Correct quantifier order!")
        else:
            for err in cpm.diagnose_quantifier_order(order):
                st.warning(err)
    if is_complete(instance_id):
        st.caption("✓ Assembled the theorem's exact quantifier order.")


def _render_valid_invalid_decompositions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Valid or Invalid?")
    all_decomps = cpm.all_valid_decompositions(_Z, _P)
    sample_valid = all_decomps[len(all_decomps) // 2]
    sample_invalid = cpm.CFLDecomposition("", "00011", "", "1", "1222")  # |vwx| way over p
    picks = {}
    for label, d in [("A", sample_valid), ("B", sample_invalid)]:
        st.markdown(f"**Decomposition {label}:** {d.label()}")
        picks[label] = st.radio(f"Is decomposition {label} valid?", ["Valid", "Invalid"], key=f"{instance_id}_{label}", index=None)
    if st.button("Check both", key=f"{instance_id}_check") and all(picks.values()):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct_a = cpm.validate_cfl_decomposition(_Z, _P, sample_valid).valid
        correct_b = cpm.validate_cfl_decomposition(_Z, _P, sample_invalid).valid
        ok_a = (picks["A"] == "Valid") == correct_a
        ok_b = (picks["B"] == "Valid") == correct_b
        st.markdown(f"A: {'✓ correct' if ok_a else '✗ incorrect'} (actually {'valid' if correct_a else 'invalid'})")
        st.markdown(f"B: {'✓ correct' if ok_b else '✗ incorrect'} (actually {'valid' if correct_b else 'invalid'})")
    if is_complete(instance_id):
        st.caption("✓ Classified real decompositions as valid or invalid.")


def _render_why_one_insufficient(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚠️ Why One Decomposition Is Not Enough")
    st.markdown("**Claim:** \"I picked v='00' inside the 0-block, pumped it, and it left the language. Done - non-CFL!\"")
    choice = st.radio("Is this a valid non-CFL proof?",
                       ["Yes, one broken decomposition proves it", "No - a proof must handle EVERY valid decomposition, not just one convenient choice"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - this is exactly BAD ARGUMENT 1. Mission 13.5 builds the full universal-coverage proof.")
        else:
            st.warning("The Pumping Lemma says SOME decomposition exists satisfying the conditions - an adversary could have picked a DIFFERENT one that survives.")
    if is_complete(instance_id):
        st.caption("✓ Rejected the single-decomposition fallacy explicitly.")


def _render_pump_i0(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 0️⃣ Pump i = 0")
    d = cpm.CFLDecomposition("00", "0", "", "1", "11222")
    pumped = d.pump(0)
    st.code(f"z = {_Z}\npump(0) = {pumped}", language=None)
    predicted = st.radio("Does this pumped string stay in 0ⁿ1ⁿ2ⁿ?", ["Yes", "No"], key=f"{instance_id}_pred", index=None)
    if st.button("Reveal", key=f"{instance_id}_reveal") and predicted is not None:
        actual = tpm.zero_n_one_n_two_n(pumped)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown(f"Actual: **{'IN' if actual else 'NOT IN'}** language.")
        if (predicted == "Yes") == actual:
            st.success("Correct.")
        else:
            st.warning(f"Recount: {pumped} has counts {pumped.count('0')},{pumped.count('1')},{pumped.count('2')}.")
    if is_complete(instance_id):
        st.caption("✓ Pumped with i=0 and checked the real result.")


def _render_pump_i2(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 2️⃣ Pump i = 2")
    d = cpm.CFLDecomposition("00", "0", "", "1", "11222")
    pumped = d.pump(2)
    st.code(f"z = {_Z}\npump(2) = {pumped}", language=None)
    predicted = st.radio("Does this pumped string stay in 0ⁿ1ⁿ2ⁿ?", ["Yes", "No"], key=f"{instance_id}_pred", index=None)
    if st.button("Reveal", key=f"{instance_id}_reveal") and predicted is not None:
        actual = tpm.zero_n_one_n_two_n(pumped)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown(f"Actual: **{'IN' if actual else 'NOT IN'}** language.")
        if (predicted == "Yes") == actual:
            st.success("Correct.")
        else:
            st.warning(f"Recount: {pumped} has counts {pumped.count('0')},{pumped.count('1')},{pumped.count('2')}.")
    if is_complete(instance_id):
        st.caption("✓ Pumped with i=2 and checked the real result.")


def _render_invariant_inspector(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📊 Language Invariant Inspector")
    d = cpm.CFLDecomposition("00", "0", "", "1", "11222")
    i = st.slider("i", 0, 4, 1, key=f"{instance_id}_i")
    pumped = d.pump(i)
    n0, n1, n2 = pumped.count("0"), pumped.count("1"), pumped.count("2")
    st.code(f"pump({i}) = {pumped}\ncount(0)={n0}  count(1)={n1}  count(2)={n2}", language=None)
    required_ok = n0 == n1 == n2
    st.markdown(f"Required invariant count(0)=count(1)=count(2): **{'HOLDS' if required_ok else 'BROKEN'}**")
    if st.button("Mark inspected", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the required invariant break as i varies away from 1.")


def _render_positive_control(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Positive Control: a Real CFL")
    z2 = "0" * _P + "1" * _P
    d = cpm.CFLDecomposition("0", "0", "", "1", "11")
    if d.z != z2:
        d = cpm.CFLDecomposition("", "0", "0", "1", "11")
    st.markdown(f"Same machine, different witness: z = `{z2}` (0ⁿ1ⁿ, a REAL context-free language).")
    i = st.slider("i", 0, 4, 2, key=f"{instance_id}_i")
    pumped = d.pump(i)
    st.code(f"pump({i}) = {pumped}", language=None)
    actual = fm.zero_n_one_n(pumped)
    st.markdown(f"In 0ⁿ1ⁿ: **{actual}**")
    choice = st.radio("Some decompositions of 0ⁿ1ⁿ survive EVERY pump. Does this mean the Pumping Lemma is useless for CFLs?",
                       ["Yes, since it doesn't always break things", "No - the lemma is a NECESSARY condition; a real CFL is SUPPOSED to survive for at least one decomposition"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct.")
        else:
            st.warning("A real CFL MUST have a surviving decomposition - that's exactly what the theorem guarantees, not a flaw.")
    if is_complete(instance_id):
        st.caption("✓ Verified the lemma does not falsely break a real CFL.")


def _render_misleading_pump(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎭 A Misleading Successful Pump")
    st.markdown("**Claim:** \"I found a decomposition of my witness that pumps successfully for every i I tried - "
                "therefore my language is context-free.\"")
    choice = st.radio("Is this argument valid?",
                       ["Yes, surviving pumping proves CFL membership", "No - the Pumping Lemma is necessary, not sufficient; surviving pumping never PROVES context-freeness"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - this is exactly BAD ARGUMENT 4.")
        else:
            st.warning("Passing a pumping test is never a proof of membership - only a real construction (PDA or CFG) proves that.")
    if is_complete(instance_id):
        st.caption("✓ Rejected 'successful pumping proves CFL' explicitly.")


def _render_theorem_assembly(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Structured Theorem Assembly: the Disprover's Game")
    st.markdown("The THEOREM's own quantifiers (previous stage) describe what always holds. Using the lemma "
                "to DISPROVE context-freeness flips who controls each choice:")
    labels = {s.id: s.description for s in cpm.NON_CFL_GAME_STEPS}
    order = []
    remaining = list(labels)
    for i in range(len(labels)):
        pick = st.selectbox(f"Step {i + 1}", [""] + [labels[k] for k in remaining], key=f"{instance_id}_step{i}")
        if pick:
            picked_id = next(k for k, v in labels.items() if v == pick)
            order.append(picked_id)
            remaining = [k for k in remaining if k != picked_id]
    if st.button("Check order", key=f"{instance_id}_check") and len(order) == len(labels):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if cpm.check_game_order(order):
            st.success("Correct - this exact sequence is what Mission 13.5 puts into practice.")
        else:
            st.warning("Reorder: the disprover assumes, then gets an arbitrary p, then chooses z, then must handle ANY decomposition, then chooses i.")
    if is_complete(instance_id):
        st.caption("✓ Assembled the disprover's game order, distinct from the theorem's own quantifiers.")


def _render_independent_explanation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗣️ Explain It Yourself")
    blank1 = st.selectbox("The theorem's guarantee holds for...", ["one specific z chosen by us", "every z ∈ L with |z| ≥ p"], key=f"{instance_id}_b1", index=None)
    blank2 = st.selectbox("...and guarantees a decomposition exists such that pumping...", ["sometimes keeps the string in L", "ALWAYS keeps the string in L, for every i ≥ 0"], key=f"{instance_id}_b2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and blank1 and blank2:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        ok = blank1.startswith("every") and blank2.startswith("ALWAYS")
        if ok:
            st.success("Correct - you've stated the theorem precisely.")
        else:
            st.warning("Revisit the quantifier tracker stage - both blanks should reflect universal guarantees, not one-off cases.")
    if is_complete(instance_id):
        st.caption("✓ Stated the theorem's guarantee precisely in your own structured terms.")


# --- Sandbox: open exploration ------------------------------------------------


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 CFL Pumping Machine")
    st.caption("Build your own witness and decomposition, then pump it freely.")
    p = st.number_input("p", min_value=1, max_value=6, value=3, key=f"{instance_id}_p")
    z = st.text_input("Witness z", value="000111222", key=f"{instance_id}_z")
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        u = st.text_input("u", value="00", key=f"{instance_id}_u")
    with col2:
        v = st.text_input("v", value="0", key=f"{instance_id}_v")
    with col3:
        w = st.text_input("w", value="", key=f"{instance_id}_w")
    with col4:
        x = st.text_input("x", value="1", key=f"{instance_id}_x")
    with col5:
        y = st.text_input("y", value="11222", key=f"{instance_id}_y")
    d = cpm.CFLDecomposition(u, v, w, x, y)
    validation = cpm.validate_cfl_decomposition(z, p, d)
    for r in validation.reasons:
        st.caption(r)
    if validation.valid:
        i = st.slider("i", 0, 5, 1, key=f"{instance_id}_i")
        pumped = d.pump(i)
        st.code(f"pump({i}) = {pumped}", language=None)
        if st.button("Mark explored", key=f"{instance_id}_mark"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    else:
        st.error("This decomposition does not satisfy the theorem's constraints - adjust u/v/w/x/y or p.")
    if is_complete(instance_id):
        st.caption("✓ Explored a custom witness and decomposition freely.")
