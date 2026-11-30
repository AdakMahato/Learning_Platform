"""Arc 14 assembly: the arc API (gates, labbook journal, state, UI) built by the shared Arc 9-16 runtime from the arc's public content and its server-side keys."""

from __future__ import annotations

from components.cognitive_computing import cc14_model as M
from components.cognitive_computing import cc14_scenarios as S
from components.cognitive_computing.cc14_keys import KEYS
from components.cognitive_computing.cc916_runtime import make_arc

FINAL_STAGE = "arc14_language_baseline"
DERIVED = ("scenario", "contribution")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "documents": ["R14", "R15"], "note": "rule-based workflows on synthetic reports; no language understanding"}, "contribution": None}
    if P("m8_message") and P("m8_story") and P("m8_summary"):
        msg = M.fill(S.R15)
        out["contribution"] = {"record": "language_report", "document": "R15", "message_claims": len(msg["claims"]), "flags": msg["flags"], "story_path": M.story_path(M.story_variables(S.R15)),
                               "limitations": sorted(A("m8_commit").get("limitations", [])) if P("m8_commit") else []}
    return out


ARC = make_arc(14, KEYS, final_stage=FINAL_STAGE, derive=_derive, derived_keys=DERIVED, note=S.UNIVERSAL_NOTE)
