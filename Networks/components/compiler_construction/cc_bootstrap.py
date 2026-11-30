"""Mission 0.5 "The Compiler That Builds Itself": Compiler Genealogy /
Bootstrapping graph and Host/Target visualization (Part 14 visual
systems #8 and #9). Also reused by the Sandbox "Host/Target Playground".

Modes via config["mode"]:
    "bootstrap_problem" - Stage 0.5.1.
    "genealogy"         - Stage 0.5.2: interactive compiler-generation graph.
    "bootstrap_concept" - Stage 0.5.3.
    "bootstrap_puzzle"  - Stage 0.5.4.
    "host_target_intro" - Stage 0.5.5.
    "simulator"         - Stage 0.5.6: host/target selector.
    "terminology_traps" - Stage 0.5.7.
    "scenarios"         - Stage 0.5.8.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_model as m

_NAMESPACE = "cc_bootstrap"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "bootstrap_problem": _render_bootstrap_problem,
        "genealogy": _render_genealogy,
        "bootstrap_concept": _render_bootstrap_concept,
        "bootstrap_puzzle": _render_bootstrap_puzzle,
        "host_target_intro": _render_host_target_intro,
        "simulator": _render_simulator,
        "terminology_traps": _render_terminology_traps,
        "scenarios": _render_scenarios,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_bootstrap mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 0.5.1: The Bootstrapping Problem ----------------------------------


def _render_bootstrap_problem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🐣 The Bootstrapping Problem")
    st.markdown(
        "The Foundry is developing a new compiler implementation - written in the very language "
        "that compiler must compile."
    )
    st.markdown("**How can the compiler exist before it can compile itself?**")
    guess = st.text_area("Your guess (no wrong answer here yet - just think it through)", key=f"{instance_id}_guess")
    if guess.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("Hold onto your guess - the next stage's genealogy graph will show you the actual mechanism.")
    if is_complete(instance_id):
        st.caption("✓ Engaged with the bootstrapping puzzle.")


# --- Stage 0.5.2: Compiler Genealogy -----------------------------------------


def _render_genealogy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    inspected = st.session_state.setdefault(f"{_NAMESPACE}_genealogy_instances", {}).setdefault(instance_id, set())
    st.markdown("#### 🌳 Compiler Genealogy")
    for gen in m.GENEALOGY:
        with st.container(border=True):
            label = f"**{gen.label}**" + (f"  (built by {m.GENEALOGY_BY_ID[gen.built_by].label})" if gen.built_by else "  (bootstrap seed)")
            st.markdown(label)
            if st.button(f"Inspect {gen.id.upper()}", key=f"{instance_id}_{gen.id}"):
                inspected.add(gen.id)
            if gen.id in inspected:
                st.markdown(f"- Written in: {gen.written_in}")
                st.caption(gen.note)
    if len(inspected) == len(m.GENEALOGY):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the full compiler genealogy.")


# --- Stage 0.5.3: Bootstrapping Concept --------------------------------------


_BOOTSTRAP_CLAIMS: tuple[dict[str, Any], ...] = (
    {"id": "bc_earlier", "text": "Bootstrapping means installing a compiler from an app store.", "is_true": False},
    {"id": "bc_selfhost", "text": "Self-hosting a compiler (writing it in its own language) creates a chicken-and-egg problem that bootstrapping solves.", "is_true": True},
    {"id": "bc_earlier_tool", "text": "An earlier compiler or toolchain can participate in building a newer one.", "is_true": True},
    {"id": "bc_one_strategy", "text": "There is exactly one correct bootstrapping strategy for every language.", "is_true": False},
)


def _render_bootstrap_concept(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📖 Bootstrapping, Precisely")
    st.markdown(
        "**Bootstrapping**: using an existing (possibly simpler, possibly different-language) "
        "system to build up a new compiler, generation by generation, until it can fully compile itself."
    )
    answered = 0
    for c in _BOOTSTRAP_CLAIMS:
        key = f"{instance_id}_{c['id']}"
        pred = st.radio(c["text"], ["True", "False"], key=key, index=None)
        if pred is not None:
            answered += 1
            correct = (pred == "True") == c["is_true"]
            st.success("Correct.") if correct else st.warning(f"Actually {'true' if c['is_true'] else 'false'}.")
    if answered == len(_BOOTSTRAP_CLAIMS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed understanding of bootstrapping.")


# --- Stage 0.5.4: Bootstrap Puzzle -------------------------------------------


def _render_bootstrap_puzzle(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_puzzle_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🧩 Bootstrap Puzzle")
    st.caption("For each starting condition, decide whether bootstrapping is viable.")
    for c in m.BOOTSTRAP_STARTING_CONDITIONS:
        key = f"{instance_id}_{c['id']}"
        choice = st.radio(c["condition"], ["Viable", "Not viable"], key=key, index=None)
        if choice is not None:
            state[c["id"]] = choice
            correct = (choice == "Viable") == c["viable"]
            st.success(c["why"]) if correct else st.warning(f"Actually {'viable' if c['viable'] else 'not viable'} — {c['why']}")
    if len(state) == len(m.BOOTSTRAP_STARTING_CONDITIONS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Solved the bootstrap puzzle.")


# --- Stage 0.5.5: Cross Compilation Intro ------------------------------------


def _render_host_target_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🖥️➡️📱 Host and Target")
    st.markdown("**HOST**: the machine the compiler itself runs on.\n\n**TARGET**: the environment/architecture the generated program is meant to run on.")
    st.markdown("Example: a compiler runs on an **x86 machine** (host) and produces code for an **ARM target**.")
    st.warning("The distinction is about where the compiler RUNS versus what the generated program targets - not what language the compiler is implemented in.")
    if st.button("I understand host vs target", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Host/target distinction established.")


# --- Stage 0.5.6: Host/Target Simulator --------------------------------------


_HOSTS = ("x86 desktop", "ARM laptop", "build server")
_TARGETS = ("x86 desktop", "ARM laptop", "build server", "embedded microcontroller", "smartphone (ARM)")


def _render_simulator(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎛️ Host/Target Simulator")
    host = st.selectbox("Host (where the compiler runs)", _HOSTS, key=f"{instance_id}_host")
    target = st.selectbox("Target (what the generated program runs on)", _TARGETS, key=f"{instance_id}_target")
    classification = m.classify_host_target(host, target)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if classification == "native":
        st.success(f"**Native compilation** — host and target are the same ({host}).")
    else:
        st.info(f"**Cross compilation** — the compiler runs on {host} but targets {target}.")
    if is_complete(instance_id):
        st.caption("✓ Explored the host/target simulator.")


# --- Stage 0.5.7: Terminology Traps -------------------------------------------


def _render_terminology_traps(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚠️ Terminology Traps")
    answered = 0
    for trap in m.TERMINOLOGY_TRAPS:
        st.markdown(f"**Claim:** {trap['claim']}")
        key = f"{instance_id}_{trap['id']}"
        pred = st.radio("Your diagnosis", ["True", "False"], key=key, index=None, label_visibility="collapsed")
        if pred is not None:
            answered += 1
            correct = (pred == "True") == trap["is_true"]
            st.success(trap["explanation"]) if correct else st.warning(f"Actually false — {trap['explanation']}")
        st.divider()
    if answered == len(m.TERMINOLOGY_TRAPS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Diagnosed every terminology trap.")


# --- Stage 0.5.8: Engineering Scenarios ---------------------------------------


def _render_scenarios(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_scenarios_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🛠️ Engineering Scenarios")
    options = ["native_compilation", "cross_compilation", "bootstrapping"]
    labels = {"native_compilation": "Native compilation", "cross_compilation": "Cross compilation", "bootstrapping": "Bootstrapping"}
    for sc in m.ENGINEERING_SCENARIOS:
        st.markdown(f"**Scenario:** {sc['description']}")
        key = f"{instance_id}_{sc['id']}"
        choice = st.radio("Classify", [labels[o] for o in options], key=key, index=None, label_visibility="collapsed")
        justification = st.text_input("Brief justification", key=f"{instance_id}_{sc['id']}_just")
        if choice is not None and justification.strip():
            state[sc["id"]] = choice
            correct = choice == labels[sc["classification"]]
            st.success("Correct classification, with justification recorded.") if correct else st.warning(f"This is actually **{labels[sc['classification']]}**.")
        st.divider()
    if len(state) == len(m.ENGINEERING_SCENARIOS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Classified every engineering scenario with justification.")
