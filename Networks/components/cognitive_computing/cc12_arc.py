"""Arc 12 assembly: the arc API (gates, labbook journal, state, UI) built by the shared Arc 9-16 runtime from the arc's public content and its server-side keys."""

from __future__ import annotations

from components.cognitive_computing import cc12_model as M
from components.cognitive_computing import cc12_scenarios as S
from components.cognitive_computing.cc12_keys import KEYS
from components.cognitive_computing.cc916_runtime import make_arc

FINAL_STAGE = "arc12_rule_baseline"
DERIVED = ("scenario", "contribution")


def _derive(jr: dict, P, A) -> dict:
    out: dict = {"scenario": {"canonical_id": S.DATASET_ID, "domains": sorted(S.DOMAINS), "note": "synthetic closed worlds; labels are the supervisors' decisions under a written rule"}, "contribution": None}
    if P("m8_rule4") and P("m8_compare"):
        G = S.GAS
        rules = sorted({" & ".join(G.rule_of(x)) for x in G.instances if G.truth(x)})
        out["contribution"] = {"record": "explainable_rules", "domain": "GAS", "rules": rules, "positives_covered": len(M.union_coverage(G, [r.split(" & ") for r in rules])),
                               "instances": G.n_instances(), "limitations": sorted(A("m8_commit").get("limitations", [])) if P("m8_commit") else []}
    return out


ARC = make_arc(12, KEYS, final_stage=FINAL_STAGE, derive=_derive, derived_keys=DERIVED, note=S.UNIVERSAL_NOTE)
