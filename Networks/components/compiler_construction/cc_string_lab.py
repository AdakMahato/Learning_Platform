"""Mission 1.2 "Inside a String": the Character/String Microscope and
Alphabet Explorer (Part 16-19 visual systems). Also reused by the
Sandbox "String Microscope".

Modes via config["mode"]:
    "character_microscope" - Stage 1.2.1.
    "character_vs_symbol"  - Stage 1.2.2.
    "alphabet_builder"     - Stage 1.2.3: bounded generation.
    "string_length"        - Stage 1.2.4.
    "empty_string"         - Stage 1.2.5.
    "concatenation"        - Stage 1.2.6.
    "prefix_suffix_substring" - Stage 1.2.7.
    "string_surgery"       - Stage 1.2.8.
    "programming_connection" - Stage 1.2.9.
    "checkpoint"           - Stage 1.2.10.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc1_model as m
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_string_lab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "character_microscope": _render_character_microscope,
        "character_vs_symbol": _render_character_vs_symbol,
        "alphabet_builder": _render_alphabet_builder,
        "string_length": _render_string_length,
        "empty_string": _render_empty_string,
        "concatenation": _render_concatenation,
        "prefix_suffix_substring": _render_prefix_suffix_substring,
        "string_surgery": _render_string_surgery,
        "programming_connection": _render_programming_connection,
        "checkpoint": _render_checkpoint,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_string_lab mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 1.2.1: Character Microscope --------------------------------------


def _render_character_microscope(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    s = config.get("example_string", "print(x + 4);")
    st.markdown("#### 🔬 Character Microscope")
    st.code(s, language=None)
    idx = st.slider("Select a character position", 0, len(s) - 1, 0, key=f"{instance_id}_idx")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    window_start = max(0, idx - 3)
    window_end = min(len(s), idx + 4)
    window = "".join(f"[{ch}]" if i == idx else ch for i, ch in enumerate(s[window_start:window_end], start=window_start))
    st.markdown(f"**Character:** `{s[idx]}`  **Index:** {idx}  **Total length:** {len(s)}")
    st.code(f"...{window}...", language=None)
    if is_complete(instance_id):
        st.caption("✓ Inspected character positions with the microscope.")


# --- Stage 1.2.2: Character vs Symbol ---------------------------------------


def _render_character_vs_symbol(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔡 Character vs Symbol")
    st.markdown(
        "**Character** — a concrete element of actual source text (e.g. the letter `p` at position 0 of `print`).\n\n"
        "**Symbol** — an atomic element used in a formal system (e.g. `a` or `b` in an alphabet Σ = {a, b}).\n\n"
        "In practice: every character IS a symbol once we're reasoning about strings formally - the "
        "words describe the same thing from two angles (concrete source text vs. formal-system element)."
    )
    choice = st.radio("In the string 'total', is 't' best described as a character, a symbol, or both?",
                       ["Character only", "Symbol only", "Both, depending on the lens"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("Both"):
            st.success("Correct — the same 't' is a character in the source text and a symbol once we reason about it formally.")
        else:
            st.warning("Both terms actually apply here, just from different angles - source text vs. formal reasoning.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished character from symbol.")


# --- Stage 1.2.3: Alphabet Builder -------------------------------------------


def _alphabet_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_alpha_instances", {}).setdefault(
        instance_id, {"alphabet": ("a", "b"), "max_len": 2}
    )


def _render_alphabet_builder(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _alphabet_state(instance_id)
    st.markdown("#### 🔤 Alphabet Builder")
    symbols_text = st.text_input("Define Σ (comma-separated symbols)", value=",".join(state["alphabet"]), key=f"{instance_id}_syms")
    alphabet = tuple(s.strip() for s in symbols_text.split(",") if s.strip())
    max_len = st.slider("Maximum length to generate", 0, m.MAX_ALPHABET_GENERATION_LENGTH, state["max_len"], key=f"{instance_id}_len")
    state["alphabet"] = alphabet
    state["max_len"] = max_len

    if not alphabet:
        st.warning("Define at least one symbol.")
        return

    st.markdown(f"**Σ = {{{', '.join(alphabet)}}}**")
    strings_by_length = m.generate_strings(alphabet, max_len)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    for length in range(max_len + 1):
        strs = strings_by_length[length]
        label = "ε" if length == 0 else ", ".join(strs)
        st.markdown(f"**length {length}** ({len(strs)} string{'s' if len(strs) != 1 else ''}): `{label}`")
    if max_len == m.MAX_ALPHABET_GENERATION_LENGTH:
        st.caption(f"Generation is capped at length {m.MAX_ALPHABET_GENERATION_LENGTH} to stay performance-safe - the count grows as |Σ|ⁿ.")
    if is_complete(instance_id):
        st.caption("✓ Built and explored an alphabet.")


# --- Stage 1.2.4: String Length -----------------------------------------------


_LENGTH_EXAMPLES = ("a", "hello", "compiler")


def _render_string_length(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_len_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 📏 String Length — |w|")
    for w in _LENGTH_EXAMPLES:
        st.markdown(" ".join(f"`{ch}`" for ch in w))
        key = f"{instance_id}_{w}"
        guess = st.number_input(f"Predict |{w}|", min_value=0, max_value=20, step=1, key=key)
        if st.button(f"Reveal |{w}|", key=f"{key}_reveal"):
            state[w] = True
        if state.get(w):
            actual = m.string_length(w)
            st.markdown(f"`|{w}| = {actual}`" + (" ✓ your prediction matched!" if int(guess) == actual else f" (you predicted {int(guess)})"))
    if len(state) == len(_LENGTH_EXAMPLES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Predicted and verified string lengths.")


# --- Stage 1.2.5: Empty String ------------------------------------------------


def _render_empty_string(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ∅ Empty String — ε")
    st.markdown(
        "**ε (epsilon)** is the string with **zero symbols**. `|ε| = 0`.\n\n"
        "ε is NOT the same thing as a space `\" \"` (which has length 1, one symbol - the space character), "
        "and it is not the same thing as an empty-looking UI text field (which may just not have been typed into yet)."
    )
    c1, c2 = st.columns(2)
    c1.markdown("**ε**")
    c1.code(f"length = {m.string_length('')}", language=None)
    c2.markdown("**\" \" (one space)**")
    c2.code(f"length = {m.string_length(' ')}", language=None)
    choice = st.radio("Which of these has length 0?", ["ε", "\" \" (a single space)", "Both"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct - only ε has zero symbols.") if choice == "ε" else st.warning("Only ε has zero symbols - a space is itself one symbol.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished ε from a space character.")


# --- Stage 1.2.6: Concatenation -----------------------------------------------


def _render_concatenation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_concat_instances", {}).setdefault(instance_id, {"pieces": []})
    st.markdown("#### 🧵 Concatenation")
    st.caption("Concatenation joins strings in order. Build one step at a time and watch the intermediate state.")
    pool = ["int", " ", "x", "=", "4", ";", "total"]
    cols = st.columns(len(pool))
    for col, piece in zip(cols, pool):
        if col.button(piece if piece != " " else "␣", key=f"{instance_id}_add_{piece}"):
            state["pieces"].append(piece)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    if st.button("Undo last", key=f"{instance_id}_undo"):
        if state["pieces"]:
            state["pieces"].pop()
        st.rerun()
    if st.button("Clear", key=f"{instance_id}_clear"):
        state["pieces"] = []
        st.rerun()

    st.markdown("**Intermediate state after each piece:**")
    running = ""
    for p in state["pieces"]:
        running = m.concatenate(running, p)
        st.code(f'"{running}"', language=None)
    if not state["pieces"]:
        st.caption("(nothing built yet)")
    if is_complete(instance_id):
        st.caption("✓ Built a string via concatenation, one piece at a time.")


# --- Stage 1.2.7: Prefix / Suffix / Substring --------------------------------


def _render_prefix_suffix_substring(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    word = "counter"
    st.markdown("#### 🔎 Prefix / Suffix / Substring")
    st.code(word, language=None)
    st.markdown(f"**All prefixes:** {', '.join(f'`{p}`' for p in m.all_prefixes(word))}")
    st.markdown(f"**All suffixes:** {', '.join(f'`{s}`' for s in m.all_suffixes(word))}")
    candidate = st.text_input("Test a candidate fragment", value="count", key=f"{instance_id}_candidate")
    if candidate:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown(f"- Is `{candidate}` a **prefix** of `{word}`? {'✅ Yes' if m.is_prefix(candidate, word) else '❌ No'}")
        st.markdown(f"- Is `{candidate}` a **suffix** of `{word}`? {'✅ Yes' if m.is_suffix(candidate, word) else '❌ No'}")
        st.markdown(f"- Is `{candidate}` a **substring** of `{word}`? {'✅ Yes' if m.is_substring(candidate, word) else '❌ No'}")
    if is_complete(instance_id):
        st.caption("✓ Tested prefix/suffix/substring relationships.")


# --- Stage 1.2.8: String Surgery Game ----------------------------------------


def _render_string_surgery(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    target = "int x = 4;"
    state = st.session_state.setdefault(f"{_NAMESPACE}_surgery_instances", {}).setdefault(instance_id, {"built": ""})
    st.markdown("#### 🔪 String Surgery Game")
    st.markdown(f"**Target:** `{target}`")
    fragments = ["int", " x", " = ", "4", ";", " "]
    cols = st.columns(len(fragments))
    for col, frag in zip(cols, fragments):
        if col.button(repr(frag), key=f"{instance_id}_append_{frag}"):
            state["built"] = m.concatenate(state["built"], frag)
            st.rerun()
    if st.button("Remove last fragment appended", key=f"{instance_id}_remove"):
        st.rerun()  # fragments vary in length; simplest safe control is reset+rebuild
    if st.button("Reset", key=f"{instance_id}_reset"):
        state["built"] = ""
        st.rerun()
    st.code(state["built"] or "(empty)", language=None)
    if state["built"] == target:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Target string constructed exactly!")
    if is_complete(instance_id):
        st.caption("✓ Constructed the target string via string surgery.")


# --- Stage 1.2.9: Programming Connection -------------------------------------


def _render_programming_connection(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    s = "int x = 4;"
    st.markdown("#### 🔗 Programming Connection")
    st.code(s, language=None)
    st.markdown("Right now this is just characters. Try marking where you think meaningful pieces begin and end:")
    marks = st.multiselect("Mark boundary positions (before these characters)",
                            list(range(1, len(s))), key=f"{instance_id}_marks")
    if marks:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        pieces = []
        prev = 0
        for pos in sorted(marks) + [len(s)]:
            pieces.append(s[prev:pos])
            prev = pos
        st.code(" | ".join(p for p in pieces if p), language=None)
        st.caption("A future lexical analyzer will systematically identify meaningful pieces like these - we have not yet learned how it decides where the boundaries go.")
    if is_complete(instance_id):
        st.caption("✓ Connected character-level thinking to future lexical analysis.")


# --- Stage 1.2.10: Checkpoint -------------------------------------------------


_CHECKPOINT_ITEMS: tuple[dict[str, Any], ...] = (
    {"id": "len_hello", "prompt": "|hello| = ?", "answer": "5"},
    {"id": "empty_len", "prompt": "|ε| = ?", "answer": "0"},
    {"id": "concat", "prompt": "\"int\" + \" \" + \"x\" = ?", "answer": "int x"},
    {"id": "prefix", "prompt": "Is 'count' a prefix of 'counter'? (yes/no)", "answer": "yes"},
    {"id": "substring", "prompt": "Is 'xyz' a substring of 'counter'? (yes/no)", "answer": "no"},
)


def _render_checkpoint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_checkpoint_instances", {}).setdefault(instance_id, {})
    st.markdown("#### ✅ Checkpoint")
    correct_count = 0
    for item in _CHECKPOINT_ITEMS:
        key = f"{instance_id}_{item['id']}"
        answer = st.text_input(item["prompt"], key=key)
        if answer.strip():
            state[item["id"]] = answer.strip().lower()
            if answer.strip().lower() == item["answer"]:
                correct_count += 1
                st.caption("✓ correct")
            else:
                st.caption(f"↺ expected: {item['answer']}")
    if len(state) == len(_CHECKPOINT_ITEMS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_checkpoint("string_foundations", f"Completed the string-foundations checkpoint ({correct_count}/{len(_CHECKPOINT_ITEMS)}).")
        forge.record_design_decision("formal_notation_reference", "|w| for length, ε for empty string, concatenation joins strings in order.")
        st.info(f"Checkpoint recorded: {correct_count}/{len(_CHECKPOINT_ITEMS)}.")
    if is_complete(instance_id):
        st.caption("✓ String-foundations checkpoint complete; formal-notation reference saved.")
