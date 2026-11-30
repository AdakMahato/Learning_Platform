"""Mission 1.1 "The Language Detective": establishes that a programming
language is a set of strings defined by rules, via the Language
Observatory-lite membership game and rule-switching lab. Also reused by
the Sandbox "Language Membership Lab".

Modes via config["mode"]:
    "foundry_assignment" - Stage 1.1.1.
    "language_or_random" - Stage 1.1.2.
    "formal_intro"       - Stage 1.1.3.
    "membership_game"    - Stage 1.1.4.
    "change_the_rule"    - Stage 1.1.5: swappable real rule engine.
    "apply_to_forgelang" - Stage 1.1.6.
    "know_dont_know"     - Stage 1.1.7.
    "detective_case"     - Stage 1.1.8.
    "artifact_update"    - Stage 1.1.9.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc1_model as m
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_language_detective"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "foundry_assignment": _render_foundry_assignment,
        "language_or_random": _render_language_or_random,
        "formal_intro": _render_formal_intro,
        "membership_game": _render_membership_game,
        "change_the_rule": _render_change_the_rule,
        "apply_to_forgelang": _render_apply_to_forgelang,
        "know_dont_know": _render_know_dont_know,
        "detective_case": _render_detective_case,
        "artifact_update": _render_artifact_update,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_language_detective mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 1.1.1: Foundry Assignment ----------------------------------------


def _render_foundry_assignment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Foundry Assignment")
    st.markdown(
        "The Compiler Foundry has a compiler architecture, but the team has discovered a more "
        "fundamental problem: **the engineers do not yet have a precise definition of the language "
        "they are supposed to compile.** You are assigned as Language Design Engineer."
    )
    candidates = ["int x = 4;\nprint(x);", "int x = 4\nprint(x);", "Print(x);", "int 4x = 5;"]
    for c in candidates:
        st.code(c, language="c")
    st.markdown("**What evidence would you need before deciding which of these are valid?**")
    answer = st.text_area("Your reasoning", key=f"{instance_id}_reasoning")
    if answer.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("Keep this in mind - valid/invalid cannot always be decided from intuition alone. That's exactly why the Foundry needs a precise language definition.")
    if is_complete(instance_id):
        st.caption("✓ Took the Foundry assignment.")


# --- Stage 1.1.2: Language or Random Text? ----------------------------------


_TEXTS = ("hello", "101010", "int x = 4;", "banana", "print(x);")


def _render_language_or_random(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_lor_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔤 Language or Random Text?")
    st.markdown("**Which of these are simply strings, and which could belong to a particular language?**")
    for t in _TEXTS:
        st.code(t, language=None)
        choice = st.radio("Your call", ["Just a string", "Could belong to a language"],
                           key=f"{instance_id}_{t}", index=None, label_visibility="collapsed")
        if choice is not None:
            state[t] = choice
    if len(state) == len(_TEXTS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success(
            "Every one of these IS a string of characters. Whether it belongs to a particular "
            "LANGUAGE depends entirely on the rules defining that language - a string being "
            "'ordinary text' and a string being a language member are not opposites."
        )
    if is_complete(instance_id):
        st.caption("✓ Compared strings against the idea of language membership.")


# --- Stage 1.1.3: Formal Language Introduction ------------------------------


def _render_formal_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📖 Formal Language Introduction")
    st.markdown(
        "**Language** — a collection of strings satisfying specified rules.\n\n"
        "**Valid string** — a string that satisfies a language's rules (it IS a member).\n\n"
        "**Invalid string** — a string that does not satisfy the rules (it is NOT a member).\n\n"
        "**Language membership** — the question of whether a specific string belongs to a specific language."
    )
    st.markdown("**Tiny example language L = strings ending in A.**")
    for w in ("A", "BA", "BBA", "AB", "BBB"):
        member = m.toy_membership("ends_in_a", w)
        st.markdown(f"- `{w}` — {'✅ member of L' if member else '❌ not a member of L'}")
    if st.button("I understand: a language is a set of strings satisfying rules", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Formal language vocabulary introduced.")


# --- Stage 1.1.4: Language Membership Game ----------------------------------


def _render_membership_game(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_game_instances", {}).setdefault(instance_id, {})
    rule = m.TOY_RULE_BY_ID["ends_in_a"]
    st.markdown("#### 🎮 Language Membership Game")
    st.caption(f"Rule (revealed after each guess): {rule.label}")
    for w in m.TOY_CANDIDATE_STRINGS:
        with st.container(border=True):
            st.code(w if w else "ε (empty string)", language=None)
            key = f"{instance_id}_{w}"
            if key not in state:
                c1, c2 = st.columns(2)
                if c1.button("BELONGS", key=f"{key}_yes"):
                    state[key] = "BELONGS"
                    st.rerun()
                if c2.button("DOES NOT BELONG", key=f"{key}_no"):
                    state[key] = "DOES NOT BELONG"
                    st.rerun()
            else:
                actual = m.toy_membership(rule.id, w)
                guessed_belongs = state[key] == "BELONGS"
                correct = guessed_belongs == actual
                verdict = "BELONGS" if actual else "DOES NOT BELONG"
                if correct:
                    st.success(f"Correct — `{w or 'ε'}` {verdict.lower()} (rule: {rule.label}).")
                else:
                    st.warning(f"Actually {verdict} — `{w or 'ε'}` (rule: {rule.label}).")
    if len(state) == len(m.TOY_CANDIDATE_STRINGS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Played the membership game for every candidate.")


# --- Stage 1.1.5: Change the Rule --------------------------------------------


def _render_change_the_rule(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔄 Change the Rule")
    st.caption("The underlying model genuinely changes with your selection - not just the picture.")
    rule_label = st.selectbox("Choose a language rule", [r.label for r in m.TOY_RULES], key=f"{instance_id}_rule")
    rule = next(r for r in m.TOY_RULES if r.label == rule_label)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.markdown(f"**L = {rule.label}**")
    for w in m.TOY_CANDIDATE_STRINGS:
        member = m.toy_membership(rule.id, w)
        st.markdown(f"- `{w if w else 'ε'}` — {'✅ member' if member else '❌ not a member'}")
    if is_complete(instance_id):
        st.caption("✓ Explored membership under multiple rules.")


# --- Stage 1.1.6: Apply to ForgeLang -----------------------------------------


def _render_apply_to_forgelang(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛠️ Apply to ForgeLang")
    st.markdown(
        "ForgeLang is also defined by rules. A source file is a string, but being a **valid ForgeLang "
        "program** requires satisfying ForgeLang's rules - just like membership in the tiny toy "
        "languages you just explored."
    )
    st.code(m.PRIMARY_EXAMPLE_1, language="c")
    st.caption("We have not yet formally specified every ForgeLang rule - that begins in earnest in Mission 1.4.")
    if st.button("I see the connection to ForgeLang", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Connected the membership idea to ForgeLang.")


# --- Stage 1.1.7: What We Know / Don't Know ----------------------------------


_KNOWLEDGE_ITEMS: tuple[dict[str, Any], ...] = (
    {"text": "'print' is a reserved keyword.", "decidable": True},
    {"text": "'2x' cannot be a valid identifier.", "decidable": True},
    {"text": "Whether an entire multi-statement program is grammatically well-formed.", "decidable": False},
    {"text": "'25' is an integer literal.", "decidable": True},
    {"text": "Whether a variable is used before being declared.", "decidable": False},
)


def _render_know_dont_know(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_kdk_instances", {}).setdefault(instance_id, {})
    st.markdown("#### ⚖️ What We Know / Don't Know")
    st.caption("An important specification-completeness lesson: some questions we can already answer, others need rules we haven't defined yet.")
    for i, item in enumerate(_KNOWLEDGE_ITEMS):
        st.markdown(f"**{item['text']}**")
        key = f"{instance_id}_{i}"
        choice = st.radio("Can we decide this yet?",
                           ["Decidable from what we've defined so far", "Not yet decidable - the rule hasn't been introduced"],
                           key=key, index=None, label_visibility="collapsed")
        if choice is not None:
            state[i] = choice
            correct = choice.startswith("Decidable") == item["decidable"]
            st.success("Correct.") if correct else st.warning("Actually the opposite - specification completeness matters here.")
    if len(state) == len(_KNOWLEDGE_ITEMS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished decidable from not-yet-decidable questions.")


# --- Stage 1.1.8: Language Detective Case ------------------------------------


def _render_detective_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_case_instances", {}).setdefault(
        instance_id, {"identified": False, "classified": {}, "explained": False}
    )
    rule = m.DETECTIVE_RULE
    st.markdown("#### 🕵️ Language Detective Case")
    st.caption("A new tiny fictional language. Investigate it.")
    for w in m.DETECTIVE_CANDIDATES:
        member = m.toy_membership(rule.id, w)
        st.markdown(f"- `{w}` — {'IN the language' if member else 'NOT in the language'}")

    guess = st.text_input("1. What rule do you think defines this language?", key=f"{instance_id}_guess")
    if guess.strip():
        state["identified"] = True

    st.markdown("2. Classify these new examples using your hypothesis:")
    for w in ("ABBA", "BAB", "AAB"):
        key = f"{instance_id}_{w}"
        choice = st.radio(f"`{w}`", ["IN the language", "NOT in the language"], key=key, index=None)
        if choice is not None:
            state["classified"][w] = choice

    explanation = st.text_area("3. Explain one of your decisions", key=f"{instance_id}_explain")
    if explanation.strip():
        state["explained"] = True

    if state["identified"] and len(state["classified"]) == 3 and state["explained"]:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Case investigated. The actual rule: strings whose first and last symbol are the same.")
        for w in ("ABBA", "BAB", "AAB"):
            actual = "IN the language" if m.toy_membership(rule.id, w) else "NOT in the language"
            got = state["classified"].get(w)
            st.markdown(f"`{w}` → your answer: **{got}**, actual: **{actual}**")
    if is_complete(instance_id):
        st.caption("✓ Solved the Language Detective Case.")


# --- Stage 1.1.9: Artifact Update ---------------------------------------------


def _render_artifact_update(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Compiler Forge Project — Updated")
    forge.add_example("valid", "int x = 4;\nprint(x);", "Confirmed valid under current known conventions.")
    forge.add_example("boundary", "int x = 4\nprint(x);", "Missing semicolon - not yet decidable without a full grammar rule.")
    forge.record_checkpoint("language_foundations", "Established the concept of a language as a set of strings satisfying rules, and applied it to ForgeLang.")
    for c in ("formal_language", "language_membership"):
        forge.record_discovered_concept(c)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    project = forge.ensure_project()
    st.success("Recorded language foundations, initial valid example, and one boundary example.")
    st.json({"examples": project["examples"], "checkpoints": [c["id"] for c in project["learning"]["checkpoints"]]})
    if is_complete(instance_id):
        st.caption("✓ Forge Project updated with language foundations.")
