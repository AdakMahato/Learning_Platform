"""Mission 1.6 "Write the Language Contract": the Specification
Consistency Checker, Specification Diff, and ForgeLang Contract Viewer
(Part 23, 25 visual systems).

Modes via config["mode"]:
    "informal_vs_precise"    - Stage 1.6.1.
    "contract_anatomy"       - Stage 1.6.2.
    "token_inventory_builder" - Stage 1.6.3.
    "example_builder"        - Stage 1.6.4.
    "consistency_checker"    - Stage 1.6.5: real validator on real state.
    "spec_diff"              - Stage 1.6.6: Specification Diff.
    "engineering_review"     - Stage 1.6.7.
    "contract_freeze"        - Stage 1.6.8.
    "handoff_package"        - Stage 1.6.9: ForgeLang Contract Viewer.
    "artifact_save"          - Stage 1.6.10.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc1_model as m
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_contract"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "informal_vs_precise": _render_informal_vs_precise,
        "contract_anatomy": _render_contract_anatomy,
        "token_inventory_builder": _render_token_inventory_builder,
        "example_builder": _render_example_builder,
        "consistency_checker": _render_consistency_checker,
        "spec_diff": _render_spec_diff,
        "engineering_review": _render_engineering_review,
        "contract_freeze": _render_contract_freeze,
        "handoff_package": _render_handoff_package,
        "artifact_save": _render_artifact_save,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_contract mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 1.6.1: Informal vs Precise ------------------------------------------


def _render_informal_vs_precise(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📝 Informal vs Precise")
    st.markdown("**A:** \"Variables have names and use numbers.\"")
    st.markdown("**B:** \"An identifier begins with a letter or underscore and continues with letters, digits, or underscores.\"")
    choice = st.radio("Which is more implementation-ready, and why?", ["A", "B"], key=f"{instance_id}_choice", index=None)
    reason = st.text_area("Explain your choice", key=f"{instance_id}_reason")
    if choice is not None and reason.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct — B is precise enough that two engineers would implement identical recognition rules; A leaves open questions (can a name START with a number? are underscores allowed?).") if choice == "B" else st.warning("B is actually the implementation-ready one - A is too vague to implement consistently.")
    if is_complete(instance_id):
        st.caption("✓ Compared informal and precise specification language.")


# --- Stage 1.6.2: Language Contract Anatomy ------------------------------------


def _render_contract_anatomy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧬 Language Contract Anatomy")
    st.code(
        "Language Contract\n"
        "├── vocabulary\n"
        "├── lexical categories\n"
        "├── naming rules\n"
        "├── literals\n"
        "├── operators\n"
        "├── delimiters\n"
        "├── comments\n"
        "├── whitespace\n"
        "├── case sensitivity\n"
        "└── examples",
        language=None,
    )
    if st.button("I understand the contract's anatomy", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Contract anatomy reviewed.")


# --- Stage 1.6.3: Token Inventory Builder --------------------------------------


_INVENTORY_ROWS: tuple[dict[str, str], ...] = (
    {"example": "int", "role": "declaration"},
    {"example": "print", "role": "output"},
    {"example": "x", "role": "variable name"},
    {"example": "25", "role": "numeric literal"},
    {"example": "+", "role": "addition"},
    {"example": "=", "role": "assignment"},
    {"example": "(", "role": "grouping/call delimiter"},
    {"example": ")", "role": "grouping/call delimiter"},
    {"example": ";", "role": "statement boundary"},
)


def _render_token_inventory_builder(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_inventory_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 📋 Token Inventory Builder")
    categories = ("KEYWORD", "IDENTIFIER", "INTEGER_LITERAL", "PLUS", "ASSIGN", "LPAREN", "RPAREN", "SEMICOLON")
    for row in _INVENTORY_ROWS:
        key = f"{instance_id}_{row['example']}"
        cat = st.selectbox(f"`{row['example']}` ({row['role']}) → category",
                            ["— choose —"] + list(categories), key=key)
        if cat != "— choose —":
            state[row["example"]] = cat
    if len(state) == len(_INVENTORY_ROWS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Token inventory constructed - reused consistently with the categories established in Mission 1.3.")
    if is_complete(instance_id):
        st.caption("✓ Built the token inventory table.")


# --- Stage 1.6.4: Valid / Invalid Example Builder ------------------------------


def _render_example_builder(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Valid / Invalid Example Builder")
    candidates = ("int x = 4;", "print(x);", "2x", "Print(x);", "25abc")
    kinds = ("valid", "invalid lexical", "requires later syntax rules")
    state = st.session_state.setdefault(f"{_NAMESPACE}_examplebuild_instances", {}).setdefault(instance_id, {})
    for c in candidates:
        key = f"{instance_id}_{c}"
        kind = st.selectbox(f"`{c}`", ["— choose —"] + list(kinds), key=key)
        if kind != "— choose —":
            state[c] = kind
            forge_kind = {"valid": "valid", "invalid lexical": "invalid", "requires later syntax rules": "boundary"}[kind]
            forge.add_example(forge_kind, c)
    if len(state) == len(candidates):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Built the valid/invalid/boundary example set.")


# --- Stage 1.6.5: Specification Consistency Checker ----------------------------


def _render_consistency_checker(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Specification Consistency Checker")
    project = forge.ensure_project()
    contract = project["language_contract"]
    case_sensitivity = project["language"].get("case_sensitivity")
    issues = m.validate_contract(contract, case_sensitivity)
    issues += m.check_example_consistency(project["examples"])
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if issues:
        st.warning(f"{len(issues)} issue(s) found in your actual project data:")
        for i in issues:
            st.markdown(f"- {i}")
    else:
        st.success("No issues found — your language contract is complete and internally consistent.")
    if is_complete(instance_id):
        st.caption("✓ Ran the real specification consistency checker on your project data.")


# --- Stage 1.6.6: Before/After Specification Diff ------------------------------


def _diff_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_diff_instances", {}).setdefault(instance_id, {})


def _render_spec_diff(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _diff_state(instance_id)
    st.markdown("#### 🔀 Specification Diff")
    before = {"identifier_rule": "letters and numbers"}
    st.markdown("**BEFORE:**")
    st.code(before["identifier_rule"], language=None)
    repaired = st.text_area("Repair the identifier rule", value="starts with letter/_; continues with letter/digit/_", key=f"{instance_id}_repair")
    if repaired.strip():
        after = {"identifier_rule": repaired.strip()}
        diff = m.diff_contracts(before, after)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown("**AFTER:**")
        st.code(repaired, language=None)
        if diff:
            st.markdown("**Rules changed:**")
            for field, change in diff.items():
                st.markdown(f"- `{field}`: `{change['before']}` → `{change['after']}`")
        examples = ["25", "counter2", "2value"]
        reclass = m.reclassify_examples_after_change(examples)
        st.markdown("**Affected examples (current classification under the real ForgeLang V0 rules):**")
        for ex, cat in reclass.items():
            st.markdown(f"- `{ex}` → {cat}")
    if is_complete(instance_id):
        st.caption("✓ Produced a real before/after specification diff.")


# --- Stage 1.6.7: Engineering Review --------------------------------------------


_REVIEW_QUESTIONS: tuple[dict[str, Any], ...] = (
    {"q": "Is `int` a keyword?", "answer_contains": "yes"},
    {"q": "Is `int2` an identifier?", "answer_contains": "yes"},
    {"q": "Is `Print` the same as `print`?", "answer_contains": "no"},
    {"q": "What happens to spaces?", "answer_contains": "separat"},
    {"q": "What starts a comment?", "answer_contains": "//"},
    {"q": "What counts as an integer literal?", "answer_contains": "digit"},
    {"q": "Is `2x` a valid identifier?", "answer_contains": "no"},
)


def _render_engineering_review(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_review_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 👩‍💻 Engineering Review")
    st.caption("A fictional second engineer is asking you these questions - answer from the specification.")
    for i, q in enumerate(_REVIEW_QUESTIONS):
        answer = st.text_input(q["q"], key=f"{instance_id}_{i}")
        if answer.strip():
            state[i] = answer.strip()
            hit = q["answer_contains"] in answer.lower()
            st.caption("✓ looks right" if hit else "↺ double-check against the frozen rules")
    if len(state) == len(_REVIEW_QUESTIONS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Answered the full engineering review.")


# --- Stage 1.6.8: Contract Freeze ------------------------------------------------


def _render_contract_freeze(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧊 Contract Freeze")
    project = forge.ensure_project()
    contract = project["language_contract"]
    case_sensitivity = project["language"].get("case_sensitivity")
    issues = m.validate_contract(contract, case_sensitivity) + m.check_example_consistency(project["examples"])
    has_examples = any(project["examples"].values())

    if issues or not has_examples:
        st.warning("Cannot freeze yet - resolve these first:")
        for i in issues:
            st.markdown(f"- {i}")
        if not has_examples:
            st.markdown("- No examples recorded yet.")
    else:
        st.success("All consistency checks pass and example coverage exists. Ready to freeze.")
        if st.button("🧊 Freeze ForgeLang V0", key=f"{instance_id}_freeze"):
            forge.freeze_language_contract()
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.balloons()

    if forge.is_language_contract_frozen():
        st.info("Status: **Frozen for lexical analysis**. This means ForgeLang V0 is now a stable input contract for the next compiler phase - not that the language can never evolve in a later version.")
    if is_complete(instance_id):
        st.caption("✓ ForgeLang V0 frozen for lexical analysis.")


# --- Stage 1.6.9: Handoff Package (ForgeLang Contract Viewer) ------------------


def _render_handoff_package(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📦 ForgeLang Contract Viewer")
    project = forge.ensure_project()
    status = project["language_contract"].get("status", "draft")
    st.markdown(f"**ForgeLang V0** — Status: **{'Frozen for Lexical Analysis' if status == 'frozen-for-lexical-analysis' else 'Draft'}**")
    st.markdown(f"**Keywords:** {', '.join(m.KEYWORDS)}")
    st.markdown("**Identifiers:** letter/_ first, then letter/digit/_")
    st.markdown("**Integer literals:** decimal digits")
    st.markdown(f"**Operators:** {' '.join(m.OPERATORS)}")
    st.markdown(f"**Delimiters:** {' '.join(m.DELIMITERS)}")
    st.markdown(f"**Comments:** {m.COMMENT_START}...")
    st.markdown("**Whitespace:** space/tab/newline")
    st.markdown("**Case:** case-sensitive")
    st.markdown("**Valid examples:** " + ", ".join(f"`{e['text']}`" for e in project["examples"]["valid"][:5]) or "(none yet)")
    st.markdown("**Boundary examples:** " + ", ".join(f"`{e['text']}`" for e in project["examples"]["boundary"][:5]) or "(none yet)")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the handoff package - this view is the stable reference future arcs build upon.")


# --- Stage 1.6.10: Artifact Save --------------------------------------------------


def _render_artifact_save(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Compiler Forge Project — Contract Finalized")
    forge.record_checkpoint("language_contract_written", "Turned the informal ForgeLang V0 design into a precise, validated, engineering-ready language contract.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    project = forge.ensure_project()
    st.success("Finalized language contract persisted to your Compiler Forge Project.")
    st.json(project["language_contract"])
    if is_complete(instance_id):
        st.caption("✓ Language contract saved.")
