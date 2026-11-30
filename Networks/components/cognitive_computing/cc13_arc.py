"""Arc 13 assembly: the arc API (gates, labbook journal, state, UI) built by the shared Arc 9-16 runtime from the arc's public content and its server-side keys."""

from __future__ import annotations

from components.cognitive_computing import cc13_model as M
from components.cognitive_computing.cc13_keys import KEYS
from components.cognitive_computing.cc916_runtime import make_arc

FINAL_STAGE = "arc13_meaning_baseline"
DERIVED = ("scenario", "contribution")
X = "the operator reported a leak near the valve with the gauge"


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": "G13 (synthetic toy grammar)", "productions": len(M.GRAMMAR), "words": sum(len(w) for w in M.LEX.values()),
                               "note": "toy grammar and closed lexicon; frames are not understanding"}, "contribution": None}
    if P("m8_parse") and P("m8_filter") and P("m8_choose"):
        ps = M.parses(X)
        valid = [i + 1 for i, t in enumerate(ps) if not M.check(M.frame(t))]
        out["contribution"] = {"record": "meaning_report", "sentence": "X", "parses": len(ps), "valid_readings": valid, "policy": "LA", "chosen": ps.index(M.low_attachment(ps)) + 1,
                               "flags": ["ambiguous", "semantic_filter_applied"], "limitations": sorted(A("m8_commit").get("limitations", [])) if P("m8_commit") else []}
    return out


ARC = make_arc(13, KEYS, final_stage=FINAL_STAGE, derive=_derive, derived_keys=DERIVED,
               note="Synthetic toy grammar G13 with a closed lexicon: structures and frames are computed by rules, not by understanding language.")
