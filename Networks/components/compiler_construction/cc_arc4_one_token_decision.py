"""Mission 4.1 "The One-Token Decision": creates the need for predictive
parsing BEFORE FIRST/FOLLOW are named (Part 13). The learner discovers,
through direct experience, that a nonterminal + one lookahead token is
sometimes enough to choose a production and sometimes is not - and that
epsilon-producing alternatives make the "not enough" case hard to see.

Modes via config["mode"]:
    "decision_desk"           - 4.1.1
    "change_lookahead"        - 4.1.2
    "three_doors"             - 4.1.3
    "problem_child"           - 4.1.4
    "vanishing_choice"        - 4.1.5
    "one_lookahead_not_char"  - 4.1.6
    "prediction_machine"      - 4.1.7
    "when_prediction_fails"   - 4.1.8
    "introduce_lookahead"     - 4.1.9
    "introduce_ll1"           - 4.1.10
    "mission_synthesis"       - 4.1.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3

_NAMESPACE = "cc_arc4_one_token_decision"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "decision_desk": _render_decision_desk,
        "change_lookahead": _render_change_lookahead,
        "three_doors": _render_three_doors,
        "problem_child": _render_problem_child,
        "vanishing_choice": _render_vanishing_choice,
        "one_lookahead_not_char": _render_one_lookahead_not_char,
        "prediction_machine": _render_prediction_machine,
        "when_prediction_fails": _render_when_prediction_fails,
        "introduce_lookahead": _render_introduce_lookahead,
        "introduce_ll1": _render_introduce_ll1,
        "mission_synthesis": _render_mission_synthesis,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc4_one_token_decision mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 4.1.1: The Decision Desk ------------------------------------------------


def _render_decision_desk(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗂️ The Decision Desk")
    st.caption("Step 1: Look at the current nonterminal and the one token you're allowed to peek at.")
    st.markdown("**Current nonterminal:** `factor`   **Lookahead token:** `INTEGER`")
    candidates = _G.productions_for("factor")
    labels = [f"{p.lhs} → {p.rhs_display()}" for p in candidates]
    picked = st.radio("Step 2: Which production do you think this lookahead selects?", labels, key=f"{instance_id}_pick", index=None)
    if picked:
        chosen = candidates[labels.index(picked)]
        correct = bool(chosen.rhs) and chosen.rhs[0] == "INTEGER"
        if correct:
            st.success("Correct - `factor → INTEGER` literally begins with the token INTEGER.")
        else:
            st.error(f"Not quite - `{chosen.lhs} → {chosen.rhs_display()}` does not begin with INTEGER. Look at each production's very first symbol.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Made a first one-token production decision.")


# --- 4.1.2: Change the Lookahead ---------------------------------------------


def _render_change_lookahead(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔄 Change the Lookahead")
    st.caption("Step 1: Pick a different lookahead token. Step 2: Pick the production it selects.")
    lookaheads = ["INTEGER", "IDENTIFIER", "LPAREN"]
    lookahead = st.selectbox("Lookahead token", lookaheads, key=f"{instance_id}_la")
    candidates = _G.productions_for("factor")
    labels = [f"{p.lhs} → {p.rhs_display()}" for p in candidates]
    picked = st.radio("Which production does this lookahead select?", labels, key=f"{instance_id}_pick_{lookahead}", index=None)
    tried_key = f"{instance_id}_tried"
    tried = st.session_state.setdefault(tried_key, set())
    if picked:
        chosen = candidates[labels.index(picked)]
        correct = bool(chosen.rhs) and chosen.rhs[0] == lookahead
        if correct:
            st.success(f"Correct - `{chosen.lhs} → {chosen.rhs_display()}` begins with {lookahead}.")
            tried.add(lookahead)
        else:
            st.error(f"`{chosen.lhs} → {chosen.rhs_display()}` does not begin with {lookahead}.")
        if len(tried) >= 3:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed the candidate production changes as the lookahead changes, for all three tokens.")


# --- 4.1.3: Three Statement Doors --------------------------------------------


def _render_three_doors(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚪 Three Statement Doors")
    st.caption("`statement → declaration | assignment | printStatement`. Each of those three has exactly one real ForgeLang production. Pick the lookahead, then the matching door.")
    lookahead = st.selectbox("Lookahead token", ["INT", "IDENTIFIER", "PRINT"], key=f"{instance_id}_la")
    doors = ["declaration", "assignment", "printStatement"]
    picked = st.radio("Which door does this lookahead open?", doors, key=f"{instance_id}_pick_{lookahead}", index=None)
    tried_key = f"{instance_id}_tried"
    tried = st.session_state.setdefault(tried_key, set())
    if picked:
        real_first = _G.productions_for(picked)[0].rhs[0]
        correct = real_first == lookahead
        if correct:
            st.success(f"Correct - {picked} → {_G.productions_for(picked)[0].rhs_display()} begins with {lookahead}.")
            tried.add(lookahead)
        else:
            st.error(f"{picked}'s real production begins with {real_first}, not {lookahead}.")
        if len(tried) >= 3:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Opened all three statement doors with their correct lookahead tokens.")


# --- 4.1.4: The Problem Child -------------------------------------------------


def _render_problem_child(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 😤 The Problem Child")
    et = _G.productions_for("expression_tail")
    st.code("\n".join(f"expression_tail → {p.rhs_display()}" for p in et), language=None)
    st.markdown("**Lookahead:** `RPAREN`")
    options = [f"expression_tail → {p.rhs_display()}" for p in et] + ["None of the visible alternatives obviously match RPAREN"]
    picked = st.radio("Which production can this token predict?", options, key=f"{instance_id}_pick", index=None)
    if picked:
        if picked == options[-1]:
            st.success(
                "Right instinct - RPAREN doesn't textually appear in the PLUS or MINUS alternatives, and ε "
                "consumes no token at all, so nothing here visibly 'matches' RPAREN the way INTEGER visibly "
                "matched `factor → INTEGER`. This is exactly the problem: something IS supposed to happen "
                "here (choosing ε), but one glance at the productions doesn't reveal it."
            )
        else:
            st.error("Look again at what literally sits at the front of each alternative - does RPAREN appear there?")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Felt the difficulty: an ε-producing alternative consumes no token, so it can't be spotted by 'does the lookahead appear first'.")


# --- 4.1.5: The Vanishing Choice ----------------------------------------------


def _render_vanishing_choice(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👻 The Vanishing Choice")
    PG = gm.PREDICTION_WORKED_GRAMMAR
    st.code("A → B C\nB → b | ε\nC → c", language=None)
    st.markdown("**Lookahead:** `c`")
    picked = st.radio(
        "If B can disappear, which symbol is actually responsible for a lookahead of 'c' being possible at the front of A?",
        ["B", "C"], key=f"{instance_id}_pick", index=None,
    )
    if picked:
        if picked == "C":
            st.success("Correct - since B can vanish (B → ε), the token that can legally start A can come from C instead, once B has contributed nothing.")
        else:
            st.error("B's own alternatives are 'b' or ε - neither is 'c'. Look at what's next when B disappears.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Saw why a nullable symbol forces the search to continue into what follows it.")


# --- 4.1.6: One Lookahead Is Not One Character -------------------------------


def _render_one_lookahead_not_char(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 One Lookahead Is Not One Character")
    tokens = sm3.tokenize_syntax("print(x);")
    tok = tokens[0]
    st.markdown("**Arc 2's decision (character level):** looking at `'p'`, `'r'`, `'i'`, `'n'`, `'t'` one character at a time to recognize the keyword `print`.")
    st.code(f"Real Arc 2 Token: category={tok.category!r}, lexeme={tok.lexeme!r}", language=None)
    st.markdown("**Arc 4's decision (token level):** the scanning is already finished - the lookahead is this WHOLE token, `PRINT`, not a character inside it.")
    if st.button("I see the difference between character-level and token-level decisions", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Contrasted Arc 2's character-level scanning against Arc 4's token-level grammar decisions.")


# --- 4.1.7: The Prediction Machine --------------------------------------------


def _render_prediction_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚙️ The Prediction Machine")
    st.caption("Operate the machine: nonterminal + lookahead → candidate productions → is the choice unique?")
    nt = st.selectbox("Nonterminal", ["factor", "statement"], key=f"{instance_id}_nt")
    candidates = _G.productions_for(nt)
    relevant_tokens = sorted({p.rhs[0] for p in candidates if p.rhs})
    lookahead = st.selectbox("Lookahead", relevant_tokens, key=f"{instance_id}_la_{nt}")
    matches = [p for p in candidates if p.rhs and p.rhs[0] == lookahead]
    verdict = st.radio("Is there a unique production this lookahead selects?", ["Yes, exactly one", "No"], key=f"{instance_id}_verdict_{nt}_{lookahead}", index=None)
    if verdict:
        correct = (verdict == "Yes, exactly one") == (len(matches) == 1)
        if correct:
            st.success(f"Correct - {len(matches)} production(s) begin with {lookahead}.")
        else:
            st.error(f"Check again: {len(matches)} production(s) of {nt} actually begin with {lookahead}.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Operated the nonterminal+lookahead→candidates→unique? machine.")


# --- 4.1.8: When Prediction Fails --------------------------------------------


def _render_when_prediction_fails(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧨 When Prediction Fails")
    TG = gm.TWO_DOORS_GRAMMAR
    st.code("\n".join(f"A → {p.rhs_display()}" for p in TG.productions), language=None)
    st.markdown("**Lookahead:** `IDENTIFIER`")
    picked = st.radio(
        "Can one token decide between these two productions?",
        ["Yes, production 1 (A → IDENTIFIER DOOR_X)", "Yes, production 2 (A → IDENTIFIER DOOR_Y)",
         "No - one token cannot distinguish them"],
        key=f"{instance_id}_pick", index=None,
    )
    if picked:
        if picked.startswith("No"):
            st.success("Correct - both productions begin with IDENTIFIER. A single lookahead token cannot tell them apart yet.")
        else:
            st.error("Both productions begin with the SAME token, IDENTIFIER - re-read them.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Found a case where one-token prediction genuinely cannot distinguish two productions.")


# --- 4.1.9: Introduce Lookahead ----------------------------------------------


_LOOKAHEAD_TRACES = [
    ("factor", ("INTEGER", "PLUS", "IDENTIFIER")),
    ("statement", ("PRINT", "LPAREN", "IDENTIFIER", "RPAREN", "SEMICOLON")),
    ("expression_tail", ("RPAREN",)),
]


def _render_introduce_lookahead(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔭 Introduce Lookahead")
    st.info("**lookahead** = the next token available to guide the current production decision. It is exactly ONE token - not the rest of the input.")
    all_correct = True
    for i, (nt, remaining) in enumerate(_LOOKAHEAD_TRACES):
        st.markdown(f"Current nonterminal: `{nt}`, upcoming tokens: `{' '.join(remaining)}`")
        pick = st.selectbox("Which token is THE lookahead here?", list(remaining), key=f"{instance_id}_la_{i}")
        if pick != remaining[0]:
            all_correct = False
    if st.button("Submit my lookahead identifications", key=f"{instance_id}_submit"):
        if all_correct:
            st.success("Correct - the lookahead is always the very next unconsumed token, never a later one.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("At least one selection wasn't the FIRST upcoming token. The lookahead is always the immediate next token.")
    if is_complete(instance_id):
        st.caption("✓ Correctly identified the lookahead token in several traces.")


# --- 4.1.10: Introduce LL(1) --------------------------------------------------


def _render_introduce_ll1(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅻🅻⑴ Introduce LL(1)")
    st.markdown(
        "- **L** (first): the input is read Left to right.\n"
        "- **L** (second): a **L**eftmost derivation is conceptually being constructed.\n"
        "- **1**: exactly **one** lookahead token is used for each production decision.\n"
    )
    st.warning("LL(1) does NOT mean the parser is complete - it names a PREDICTION STRATEGY, not a finished machine.")
    matches = {
        "Read direction": "Left to right",
        "Derivation shape": "Leftmost derivation",
        "Lookahead budget": "One token",
    }
    all_correct = True
    for label, correct_answer in matches.items():
        options = ["Left to right", "Leftmost derivation", "One token", "Right to left", "Unlimited tokens"]
        pick = st.selectbox(label, options, key=f"{instance_id}_{label}")
        if pick != correct_answer:
            all_correct = False
    if st.button("Check my understanding of L, L, 1", key=f"{instance_id}_check"):
        if all_correct:
            st.success("Correct on all three.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("At least one match is wrong - reread the definitions above.")
    if is_complete(instance_id):
        st.caption("✓ Correctly matched every letter of LL(1) to its real meaning.")


# --- 4.1.11: Mission Synthesis ------------------------------------------------


_SYNTHESIS_OPTIONS = [
    "What can begin a production (its possible first tokens)",
    "Whether a structure can disappear without consuming input",
    "What can legally come after a structure that has disappeared",
    "How many total statements a program contains",
    "The exact runtime value a variable will hold",
]
_SYNTHESIS_CORRECT = set(_SYNTHESIS_OPTIONS[:3])


def _render_mission_synthesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Mission Synthesis")
    st.caption("Based on everything you just discovered, what does a real prediction system need to know?")
    picked = st.multiselect("Select every real requirement you observed", _SYNTHESIS_OPTIONS, key=f"{instance_id}_picked")
    if picked:
        if set(picked) == _SYNTHESIS_CORRECT:
            st.success(
                "Exactly right. Arc 4 builds these three things in order: FIRST (what can begin a production), "
                "nullable (whether something can disappear), and FOLLOW (what can come after a nullable structure)."
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Not quite the full, correct set - reconsider based on stages 4.1.4 and 4.1.5.")
    if is_complete(instance_id):
        st.caption("✓ Bridged the investigation into exactly what FIRST will need to formalize.")
