"""Theory of Computation - Arc 16 shared UI layer: the Investigation
Console (spec S6) - one reusable conceptual framework, not a separate
product per mission. Every Arc 16 mission component renders its own
stages using these shared pieces rather than reinventing case-statement/
evidence-board/model-lane rendering per mission.

ANSWER-LEAKAGE DISCIPLINE (spec S39, tested in `toc_arc16_ui_tests.py`):
`render_case_statement` NEVER renders `spec.expected_classification`,
`spec.proof_strategy`, or `spec.admissible_model_types` - those fields
exist for the Case Pool's own validation and for a mission's internal
completion-checking logic only. `ALL_MODEL_TYPES` and
`ALL_PROOF_STRATEGIES` are deliberately the FULL menus (spec S6 Zone 3:
"do not expose only the subset needed for the current case") - a
mission never filters these lists down to "the right answer's family."
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import streamlit as st

from components.theory_of_computation.toc_arc16_case_pool import CaseSpec

ALL_MODEL_TYPES = (
    "DFA", "NFA", "regular_expression", "CFG", "PDA", "TM",
    "recognizer", "decider", "mapping_reduction", "semantic_undecidability_argument",
)

ALL_PROOF_STRATEGIES = (
    "direct_construction", "equivalence", "closure", "finite_memory_argument",
    "regular_pumping_lemma", "cfl_pumping_lemma", "contradiction",
    "mapping_reduction", "diagonalization", "recognizer_decider_theorem", "rices_theorem",
)


def render_case_statement(spec: CaseSpec, show_examples: bool = True) -> None:
    st.markdown(f"**Problem statement:** {spec.problem_statement}")
    if spec.alphabet:
        st.caption(f"Alphabet: {{{', '.join(spec.alphabet)}}}")
    if show_examples:
        pos = spec.reference_examples.get("positive", [])[:3]
        neg = spec.reference_examples.get("negative", [])[:3]
        pos_disp = [p if len(str(p)) < 40 else str(p)[:40] + "..." for p in pos]
        neg_disp = [n if len(str(n)) < 40 else str(n)[:40] + "..." for n in neg]
        st.code(f"IN the set:     {pos_disp}\nNOT in the set: {neg_disp}")


@dataclass
class EvidenceEntry:
    tag: str  # "OBSERVED" | "INFERRED" | "PROVED"
    text: str


def evidence_board_key(shared: dict[str, Any]) -> list[EvidenceEntry]:
    return shared.setdefault("evidence_board", [])


def render_evidence_board(shared: dict[str, Any]) -> None:
    board = evidence_board_key(shared)
    if not board:
        st.caption("No evidence recorded yet.")
        return
    for e in board:
        icon = {"OBSERVED": "\U0001F441", "INFERRED": "\U0001F4A1", "PROVED": "✅"}.get(e.tag, "•")
        st.markdown(f"{icon} **{e.tag}** — {e.text}")


def add_evidence(shared: dict[str, Any], tag: str, text: str) -> None:
    assert tag in ("OBSERVED", "INFERRED", "PROVED"), f"invalid evidence tag {tag!r}"
    evidence_board_key(shared).append(EvidenceEntry(tag, text))


def render_evidence_capture_widget(shared: dict[str, Any], key: str) -> None:
    """A structured (not free-text-only) evidence-capture control: the
    learner supplies the observation text but MUST classify it, so the
    OBSERVED/INFERRED/PROVED distinction is a real choice, not decoration."""
    col1, col2 = st.columns([3, 1])
    with col1:
        text = st.text_input("Record an observation:", key=f"{key}_evtext")
    with col2:
        tag = st.selectbox("Tag:", ["OBSERVED", "INFERRED", "PROVED"], key=f"{key}_evtag")
    if st.button("Add to Evidence Board", key=f"{key}_evadd") and text.strip():
        add_evidence(shared, tag, text.strip())
        st.success(f"Added as {tag}.")


@dataclass
class DefenseObject:
    claim: str = ""
    evidence: str = ""
    model: str = ""
    construction: str = ""
    attack: str = ""
    repair: str = ""
    proof_method: str = ""
    load_bearing_step: str = ""
    limitations: str = ""
    final_conclusion: str = ""

    def is_complete(self) -> bool:
        required = [self.claim, self.model, self.construction, self.attack,
                    self.proof_method, self.load_bearing_step, self.final_conclusion]
        return all(r.strip() for r in required)
