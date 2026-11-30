"""Arc 13, Mission 13.7 ("Hard Language, Soft Language") - dispatched by
config["mode"]. ALSO the "toc_cfl_boundary_lab" Sandbox signature system
(mode "sandbox_explore").

Prevents the misconception "if a language looks complicated, it is
non-context-free" (master prompt S18/S29) with a genuine positive
control (aⁿbᵐcⁿ - looks scary, IS context-free, only ONE relationship is
required) and a genuine negative control ({ww} - looks simple, is
PROVEN non-context-free here using witness 0ᵖ1ᵖ0ᵖ1ᵖ, independently
verified to actually work with this arc's own exhaustive checker before
being used - unlike the naive witness 0ᵖ10ᵖ1, which this module's own
test suite documents as a genuine dead end for direct pumping at this
witness's own choice of decomposition).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, pda_graph, toc_tokens
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_cfl_pumping_model as cpm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "cfl_boundary_lab"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_ABC_PDA = pm.ALL_REFERENCE_PDAS["abc_capstone"]
_ABC_PRED = pm.INDEPENDENT_PREDICATES["abc_capstone"]


def is_ww(w: str) -> bool:
    """L = { ww : w ∈ {0,1}* } - independent plain-Python predicate."""
    n = len(w)
    if n % 2 != 0:
        return False
    half = n // 2
    return w[:half] == w[half:]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "pre_classification")
    dispatch = {
        "pre_classification": _render_pre_classification,
        "pda_challenge": _render_pda_challenge,
        "cfg_challenge": _render_cfg_challenge,
        "pumping_pressure": _render_pumping_pressure,
        "apparently_complicated_but_cfl": _render_complicated_but_cfl,
        "apparently_simple_but_non_cfl": _render_simple_but_non_cfl,
        "evidence_vs_proof": _render_evidence_vs_proof,
        "transfer_problem": _render_transfer_problem,
        "boundary_map": _render_boundary_map,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown cfl_boundary_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 13")
    renderer(config)


def _render_pre_classification(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎲 Pre-Classification")
    st.markdown("Before any evidence - guess: is each language context-free?")
    langs = ["aⁿbᵐcⁿ (a's and c's must match in count, b's unrestricted)", "{ww} (a string immediately followed by an exact copy of itself)"]
    picks = {}
    for lang in langs:
        picks[lang] = st.radio(lang, ["Context-free", "Not context-free"], key=f"{instance_id}_{hash(lang)%10000}", index=None)
    if st.button("Lock in my guesses", key=f"{instance_id}_mark") and all(picks.values()):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("Keep these guesses in mind - the next stages will test them with real evidence.")
    if is_complete(instance_id):
        st.caption("✓ Recorded pre-evidence guesses for calibration.")


def _render_pda_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ PDA Challenge: aⁿbᵐcⁿ")
    st.markdown("A real, working PDA from Arc 9 already recognizes this language:")
    st.plotly_chart(pda_graph.render_figure(_ABC_PDA), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test string", ["abc", "aabbbc", "abbbbbc", "aabc"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    if st.button("Test", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = pm.check_acceptance_bounded(_ABC_PDA, w, pm.ACCEPT_EMPTY_STACK, max_nodes=300, max_depth=100)
        st.markdown(f"PDA verdict: **{result.found_accepting_path}**  ·  Independent predicate: **{_ABC_PRED(w)}**")
    if is_complete(instance_id):
        st.caption("✓ Confirmed a real, working PDA exists for aⁿbᵐcⁿ.")


def _render_cfg_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 CFG Challenge: aⁿbᵐcⁿ")
    st.markdown("A grammar is just as easy: `S → a S c | B`, `B → b B | ε`.")
    st.markdown("Only ONE relationship (count(a) = count(c)) is enforced - the b's are structurally free.")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized why a grammar for aⁿbᵐcⁿ is straightforward.")


def _render_pumping_pressure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 Pumping Pressure Test")
    p = 4
    z = "a" * p + "b" * p + "c" * p
    proof = cpm.check_non_cfl_proof(z, p, _ABC_PRED)
    st.code(f"z = {z}, p = {p}\nAll decompositions broken: {proof.all_broken}\n"
            f"Unbroken decompositions: {len(proof.unbroken)} / {proof.total_decompositions}", language=None)
    st.markdown("The Pumping Lemma correctly does **NOT** produce a universal contradiction here - "
                "consistent with aⁿbᵐcⁿ genuinely being context-free.")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed the Pumping Lemma does not falsely flag a real CFL.")


def _render_complicated_but_cfl(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💡 Apparently Complicated, Actually CFL")
    st.info("aⁿbᵐcⁿ LOOKS like it has three independent letters to track - but only ONE relationship "
            "(count(a) = count(c)) is ever required. `m` is completely free. One stack handles this easily.")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Understood why a scary-looking language can still be comfortably context-free.")


def _render_simple_but_non_cfl(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚠️ Apparently Simple, Actually Non-CFL")
    st.markdown("**{ww}** - a string immediately followed by an exact copy of itself. No separator, unlike Arc 9's w#wᴿ.")
    p = 3
    z = "0" * p + "1" * p + "0" * p + "1" * p
    toc_tokens.render_token_strip(z)
    if st.button("Run the full proof", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        proof = cpm.check_non_cfl_proof(z, p, is_ww)
        st.code(f"z = {z}, p = {p}\nAll decompositions broken: {proof.all_broken}\n"
                f"Total decompositions checked: {proof.total_decompositions}", language=None)
        if proof.all_broken:
            st.success(f"Status: `{cpm.STATUS_PROVED}` - {{ww}} is NOT context-free.")
        st.caption(
            "Why not w#wᴿ's PDA trick? Without a separator (and without reversal), a single stack "
            "cannot both PUSH a copy of the first half and later verify it against the second half IN "
            "THE SAME ORDER - pushing reverses order, which is exactly what made w#wᴿ solvable and is "
            "exactly what breaks a plain copy check."
        )
    if is_complete(instance_id):
        st.caption("✓ Proved a simple-looking language is genuinely non-context-free.")


def _render_evidence_vs_proof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Evidence vs. Proof, Revisited")
    st.markdown("Four honest statuses - never collapse them into a single 'yes/no':")
    for status, meaning in [
        (cpm.STATUS_CONSTRUCTED, "A real PDA or CFG was built and verified against test strings."),
        (cpm.STATUS_EXPERIMENTALLY_SUPPORTED, "Repeated attempts failed, but not every possible strategy was ruled out."),
        (cpm.STATUS_PROOF_OBLIGATION_COMPLETE, "Every required proof case has been discharged."),
        (cpm.STATUS_PROVED, "A complete, checked argument (pumping or closure) rules out every possibility."),
    ]:
        st.markdown(f"- **{status}** - {meaning}")
    choice = st.radio("A language with NO known PDA/grammar attempt yet, and no pumping attempt yet, should be labeled:",
                       [cpm.STATUS_PROVED, "UNRESOLVED"], key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == "UNRESOLVED":
            st.success("Correct - never default to PROVED without an actual completed argument.")
        else:
            st.warning("Without any real construction or proof attempt yet, the honest label is UNRESOLVED.")
    if is_complete(instance_id):
        st.caption("✓ Used the full honest status vocabulary, including UNRESOLVED.")


def _render_transfer_problem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 Transfer Problem")
    st.markdown("New language: **L = { 0ⁱ1ʲ2ʲ3ⁱ : i, j ≥ 0 }**. Classify it using real evidence.")

    def is_0i1j2j3i(w: str) -> bool:
        i = 0
        while i < len(w) and w[i] == "0":
            i += 1
        j1 = i
        while j1 < len(w) and w[j1] == "1":
            j1 += 1
        j2 = j1
        while j2 < len(w) and w[j2] == "2":
            j2 += 1
        k = j2
        while k < len(w) and w[k] == "3":
            k += 1
        if k != len(w):
            return False
        return (j1 - i) == (j2 - j1) and (k - j2) == i

    w = st.selectbox("Test a string", ["0123", "01223", "00112233", "0313"], key=f"{instance_id}_w")
    toc_tokens.render_token_strip(w)
    st.markdown(f"Membership: **{is_0i1j2j3i(w)}**")
    choice = st.radio("Which method fits best?",
                       ["Direct PDA/CFG construction (this is comfortably context-free - nest i on the outside, j in the middle)",
                        "CFL Pumping Lemma (this is non-context-free)"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("Direct"):
            st.success("Correct - a stack can push for 0s, push for 1s, pop for 2s (matching j), then pop for 3s (matching i) - genuinely nested, one obligation resolved before the next begins.")
        else:
            st.warning("Look at the structure: i and j never need to be compared to EACH OTHER directly, and the nesting is clean (0s outermost, matched last by 3s).")
    if is_complete(instance_id):
        st.caption("✓ Transferred the classification skill to a genuinely unfamiliar language.")


def _render_boundary_map(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗺️ The CFL Boundary Map")
    rows = [
        ("0ⁿ1ⁿ", "PDA exists", "CFG exists", cpm.STATUS_PROVED + " (context-free)"),
        ("balanced parentheses", "PDA exists", "CFG exists", cpm.STATUS_PROVED + " (context-free)"),
        ("w#wᴿ", "PDA exists", "CFG exists", cpm.STATUS_PROVED + " (context-free)"),
        ("aⁿbᵐcⁿ", "PDA exists", "CFG exists", cpm.STATUS_PROVED + " (context-free)"),
        ("0ⁿ1ⁿ2ⁿ", "construction pressure (Mission 13.1-13.3)", "no known construction", cpm.STATUS_PROVED + " (non-context-free, Mission 13.5)"),
        ("{ww}", "no known construction", "no known construction", cpm.STATUS_PROVED + " (non-context-free, this mission)"),
    ]
    for name, pda_status, cfg_status, verdict in rows:
        with st.container(border=True):
            st.markdown(f"**{name}**")
            st.caption(f"Stack strategy: {pda_status}  ·  Grammar strategy: {cfg_status}  ·  Status: {verdict}")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reviewed the full CFL boundary map built from real evidence this arc produced.")


# --- Sandbox -------------------------------------------------------------------


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 CFL Boundary Lab")
    st.caption("Classify any string against several real languages this arc has investigated.")
    w = st.text_input("String (over 0,1,2,3,a,b,c as relevant)", value="0011", key=f"{instance_id}_w")
    st.markdown(f"aⁿbᵐcⁿ membership: **{_ABC_PRED(w) if all(c in 'abc' for c in w) else 'n/a (wrong alphabet)'}**")
    st.markdown(f"0ⁿ1ⁿ2ⁿ membership: **{tpm.zero_n_one_n_two_n(w) if all(c in '012' for c in w) else 'n/a (wrong alphabet)'}**")
    st.markdown(f"{{ww}} membership: **{is_ww(w) if all(c in '01' for c in w) else 'n/a (wrong alphabet)'}**")
    st.markdown(f"0ⁿ1ⁿ membership: **{fm.zero_n_one_n(w) if all(c in '01' for c in w) else 'n/a (wrong alphabet)'}**")
    if st.button("Mark explored", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored the boundary lab freely.")
