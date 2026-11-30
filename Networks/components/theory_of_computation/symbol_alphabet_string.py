"""Symbol, alphabet, and string introduction (Arc 1 spec S13-18).

Modes via config["mode"]:
    "symbol"     - introduces the individual symbol.
    "alphabet"   - introduces the alphabet, Sigma, and brace/set notation.
    "string_intro" - unpacks finite/ordered/from-an-alphabet and lets the
                     learner build a string by appending symbol tokens
                     (never a plain text box - genuine manipulation).
    "validity"   - classify candidate strings as valid/invalid over a
                   given alphabet, with reasoning on reveal.
    "anatomy"    - the String Anatomy Viewer: click a token to see its
                   position, then length and |w| notation.

Every mode ends with `mark_interacted` on the action that constitutes real
engagement (a submitted check, a built string, a reveal), never on mere
rendering - see components.interaction_tracking's own contract.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_model as m, toc_tokens

_NAMESPACE = "toc_symstr"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "symbol": _render_symbol,
        "alphabet": _render_alphabet,
        "string_intro": _render_string_intro,
        "validity": _render_validity,
        "anatomy": _render_anatomy,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown symbol_alphabet_string mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Symbol ---------------------------------------------------------------


def _render_symbol(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    example = config.get("example_symbols", ["0", "1"])

    st.markdown("#### 🔹 Symbol")
    st.markdown("Each individual item such as 0 or 1 is a **symbol**.")
    st.code(" ".join(f"[{s}]" for s in example), language=None)

    st.markdown("**How many individual symbols are shown above?**")
    answer = st.number_input("Your answer", min_value=0, max_value=20, step=1, key=f"{instance_id}_count")
    if st.button("Check", key=f"{instance_id}_check"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if int(answer) == len(example):
            st.success(f"Correct — there are {len(example)} symbols shown.")
        else:
            st.warning(f"Not quite. Count each bracketed item: there are {len(example)} symbols shown.")

    if is_complete(instance_id):
        st.caption("✓ Checked.")


# --- Alphabet ---------------------------------------------------------------


def _render_alphabet(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    alphabet = config.get("alphabet", ["0", "1"])

    st.markdown("#### 🔤 Alphabet")
    st.code(" ".join(f"[{s}]" for s in alphabet), language=None)
    st.markdown("**What collection of symbols are these strings allowed to use?**")
    st.markdown(
        "An **alphabet** is a finite, non-empty collection of symbols. "
        "We use the Greek letter **Σ (Sigma)** as notation for an alphabet."
    )
    st.markdown(
        "Braces `{ }` let us list the elements of a set, so we write an alphabet as, for example:"
    )
    st.code(f"Σ = {{{', '.join(alphabet)}}}", language=None)
    st.caption("A few other alphabets, written the same way:")
    st.code("Σ = {0,1}\nΣ = {a,b}\nΣ = {x,y,z}", language=None)

    st.markdown("**Comprehension check:** which of these symbols belongs to this alphabet?")
    distractor = next((s for s in ["c", "z", "2", "9"] if s not in alphabet), "z")
    candidates = list(alphabet) + [distractor]
    choice = st.radio("Pick one", candidates, key=f"{instance_id}_pick", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice in alphabet:
            st.success(f"Correct — '{choice}' is one of the symbols in Σ = {{{', '.join(alphabet)}}}.")
        else:
            st.warning(f"'{choice}' is not in this alphabet. This alphabet only allows: {', '.join(alphabet)}.")

    if is_complete(instance_id):
        st.caption("✓ Checked.")


# --- String intro: build one from tokens ------------------------------------


def _string_builder_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_builder_instances", {}).setdefault(instance_id, {"built": ""})


def _render_string_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    alphabet = config.get("alphabet", ["0", "1"])
    state = _string_builder_state(instance_id)

    st.markdown("#### 🧵 String")
    st.markdown(
        "A **string** is a finite, ordered sequence of symbols from an alphabet."
    )
    st.markdown(
        "- **finite** — a limited number of symbols\n"
        "- **ordered** — position matters\n"
        "- **from an alphabet** — every symbol must come from the allowed alphabet"
    )

    st.markdown("**Build a string yourself, one symbol at a time:**")
    cols = st.columns(len(alphabet) + 2)
    for i, sym in enumerate(alphabet):
        if cols[i].button(f"Append [{sym}]", key=f"{instance_id}_append_{sym}"):
            state["built"] += sym
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    if cols[-2].button("Undo last", key=f"{instance_id}_undo"):
        state["built"] = state["built"][:-1]
        st.rerun()
    if cols[-1].button("Clear", key=f"{instance_id}_clear"):
        state["built"] = ""
        st.rerun()

    st.markdown("**Your string so far:**")
    toc_tokens.render_token_strip(state["built"])

    if is_complete(instance_id):
        st.caption("✓ You built a string from symbol tokens.")


# --- String validity -------------------------------------------------------


def _validity_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_validity_instances", {}).setdefault(
        instance_id, {"answers": {}, "revealed": False}
    )


def _render_validity(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    alphabet = config.get("alphabet", ["a", "b"])
    candidates: list[str] = config.get("candidates", ["aab", "bab", "c"])
    state = _validity_state(instance_id)
    options = ["— not yet decided —", "A string over this alphabet", "NOT a string over this alphabet"]

    st.markdown("#### ✅ String Validity")
    st.markdown(f"Σ = {{{', '.join(alphabet)}}}. **Which of these are strings over this alphabet?**")

    for w in candidates:
        with st.container(border=True):
            toc_tokens.render_token_strip(w)
            current = state["answers"].get(w, options[0])
            choice = st.selectbox("Your answer", options, index=options.index(current),
                                   key=f"{instance_id}_{w}", disabled=state["revealed"])
            state["answers"][w] = choice

    all_decided = len(state["answers"]) == len(candidates) and all(v != options[0] for v in state["answers"].values())
    if not state["revealed"]:
        if st.button("Reveal reasoning", disabled=not all_decided, key=f"{instance_id}_reveal"):
            state["revealed"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    else:
        for w in candidates:
            valid = m.is_valid_string(w, alphabet)
            actual = options[1] if valid else options[2]
            if valid:
                reason = f"every symbol in `{w}` comes from Σ = {{{', '.join(alphabet)}}}."
            else:
                bad = next(ch for ch in w if ch not in alphabet)
                reason = f"'{bad}' is not in the alphabet {{{', '.join(alphabet)}}}."
            st.markdown(f"`{w}` → **{actual}** — {reason}")


# --- String anatomy: position, length, |w| ----------------------------------


def _render_anatomy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    w = config.get("example_string", "10110")

    st.markdown("#### 🧬 String Anatomy")
    st.markdown(f"Let's call this string **w**. So `w = {w}`.")
    st.caption("w is simply a convenient name for the string - not a new kind of object.")

    st.markdown("**Click a symbol to inspect its position:**")
    clicked = toc_tokens.render_anatomy_strip(w, key_prefix=instance_id)
    if clicked is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info(f"Position: {clicked}\n\nSymbol: {w[clicked - 1]}")

    st.markdown(
        "The **length** of a string is the number of symbols it contains. "
        "We write this as **|w|**, meaning \"the length of the string named w\"."
    )
    st.code(f"w = {w}\n|w| = {len(w)}", language=None)
    st.caption("This is a length, not the absolute-value operation from arithmetic - the same bars, a different meaning here.")

    if is_complete(instance_id):
        st.caption("✓ Explored this string's anatomy.")
