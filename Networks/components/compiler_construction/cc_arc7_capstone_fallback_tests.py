"""Arc 7 capstone FALLBACK-path tests.

Documented behavior under test (cc_arc7_m8_capstone.final_review):

  * `repair_versions` (the learner's repair chain from 7.8.10/7.8.11) lives in
    mission-shared session state. If it is missing (or holds only the original
    v0), the review CANNOT count as learner-performed repair evidence.
  * The page then shows an explicit notice and derives a repair chain with the
    analyzer purely as CONTINUITY so the learner can still answer the final
    review items about the original program.
  * Filing in that state records `learner_verified=False`,
    `repair_evidence="analyzer-derived (not performed by the learner)"`,
    `repair_steps=0`, does NOT record the analyzer-derived repaired program as a
    verified example, and shows a warning after filing.
  * The canonical Incident Log entry (one, keyed) carries the same flags;
    re-filing never duplicates it; the state re-hydrates deterministically.

The test really removes the in-session repair history mid-mission, then drives
the real widgets of 7.8.12.

Run via:
    python -m components.compiler_construction.cc_arc7_capstone_fallback_tests
"""

from __future__ import annotations

import io
import json
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc7_integration_tests as I
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("capstone fallback")

FALLBACK_EVIDENCE = "analyzer-derived (not performed by the learner)"


def _appest_rehydrate() -> None:
    import json as _json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from components.compiler_construction import cc_forge_state as forge

    backend = st.session_state["_t_backend"]
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))
    st.session_state["_t_project"] = _json.dumps(forge.ensure_project()["semantic_contract"], sort_keys=True)
    st.session_state["_t_log"] = _json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready"] = forge.is_semantic_ready()


def _walk_to_final_review(mid: str = "CC-7.8"):
    from streamlit.testing.v1 import AppTest
    stats = I.Stats()
    at = AppTest.from_function(I._appest_mission_app, default_timeout=120)
    at.session_state["_t_mid"] = mid
    at.run()
    for idx in range(0, 11):        # stages 7.8.1 .. 7.8.11 (including both repair stages)
        ok = I._drive_stage(at, mid, idx, stats)
        assert ok, f"stage {idx + 1} did not complete"
        I._find(at, "button", f"{mid}_{idx}_next").click().run()
    return at, stats


def _all_text(at) -> str:
    return " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [w.value for w in at.warning] + [i.value for i in at.info])


# ---- A. control: with the repair history present the review is learner-verified -------------------------------------------
at_ok, st_ok = _walk_to_final_review()
shared = at_ok.session_state["cc_arc7_state"]["CC-7.8_shared"]
c.check("A1 (control): the walk reaches 7.8.12 with a real repair chain (more than v0) held in shared state", len(shared.get("repair_versions", [])) > 1)
c.check("A2 (control): with history present there is NO fallback notice", not any("No repair history" in i.value for i in at_ok.info))

# ---- B. the fallback: really lose the in-session repair history, then use the real 7.8.12 widgets -------------------------------
at, stats = _walk_to_final_review()
root = at.session_state["cc_arc7_state"]
lost = root["CC-7.8_shared"].pop("repair_versions")
c.check("B1: the repair history (a real chain) was removed from the running session", len(lost) > 1 and "repair_versions" not in root["CC-7.8_shared"])
at.run()
c.check("B2: the fallback notice is shown and states the review will NOT be learner-verified",
        any("No repair history was found" in i.value and "NOT learner-verified" in i.value for i in at.info), str([i.value[:60] for i in at.info]))
ok = I._drive_stage(at, "CC-7.8", 11, stats)
c.check("B3: the final-review widgets can still be completed (continuity) and the review is filed", ok and not at.exception, str(at.exception))
text = _all_text(at)
c.check("B4: after filing, the page warns the review is NOT learner-verified and its repair evidence is analyzer-derived",
        any("Filed as NOT learner-verified" in w.value and "analyzer-derived" in w.value for w in at.warning))
c.check("B5: the repaired-program line is labelled with its evidence source", "repaired (analyzer-derived" in text)

proj = at.session_state["cc_forge_project"]["semantic_contract"]
review = proj["last_review"]
c.check("B6: Forge review records learner_verified=False and repair_steps=0", review["learner_verified"] is False and review["repair_steps"] == 0, str(review))
c.check("B7: Forge review labels the repair evidence as analyzer-derived", review["repair_evidence"] == FALLBACK_EVIDENCE)
c.check("B8: the analyzer-derived repaired program is NOT recorded as a verified example (only the original review case is)",
        {e["id"] for e in proj["verified_examples"]} == {"capstone_review"} and review["verified_case_ids"] == ["capstone_review"], str(proj["verified_examples"]))
c.check("B9: the review still reports the honest analyzer facts (original WITH_ERRORS; derived chain reaches CLEAN) without claiming learner work",
        review["semantic_status"] == "ANALYSIS_COMPLETED_WITH_ERRORS" and review["after_status"] == "ANALYSIS_COMPLETED_CLEAN" and review["learner_verified"] is False)

log = at.session_state["cc_incident_log"]["incidents"]
cap = [i for i in log if (i.get("details") or {}).get("key") == "cc7_capstone_review"]
c.check("B10: exactly one canonical capstone incident exists", len(cap) == 1)
d = cap[0]["details"]
c.check("B11: the canonical incident preserves the distinction (learner_verified False + analyzer-derived evidence)",
        d["learner_verified"] is False and d["repair_evidence"] == FALLBACK_EVIDENCE and d["category"] == "CAPSTONE_REVIEW", str(d))

# re-filing must not duplicate anything
before_ids = [i["id"] for i in at.session_state["cc_incident_log"]["incidents"]]
for _ in range(2):
    btn = I._find(at, "button", "CC-7.8_11_a7_file")
    if btn is not None:
        btn.click().run()
after_log = at.session_state["cc_incident_log"]["incidents"]
c.check("B12: filing again creates no duplicate incident and changes no id", [i["id"] for i in after_log] == before_ids and len(before_ids) == len(set(before_ids)))
c.check("B13: filing again does not silently flip the flag to verified",
        at.session_state["cc_forge_project"]["semantic_contract"]["last_review"]["learner_verified"] is False)

# the repair stages' own completion is untouched by the fallback (it neither adds nor removes learner evidence)
c.check("B14: the fallback never wrote repair evidence into the repair stages (their state is exactly what the learner produced)",
        at.session_state["cc_arc7_state"]["CC-7.8_9"]["repair"]["improving"] >= 1 and "repair_versions" not in at.session_state["cc_arc7_state"]["CC-7.8_shared"])

# ---- C. deterministic re-hydration in fresh sessions ---------------------------------------------------------------------------------
from streamlit.testing.v1 import AppTest

snap = []
for _ in range(2):
    at2 = AppTest.from_function(_appest_rehydrate, default_timeout=60)
    at2.session_state["_t_backend"] = at.session_state["_persistence_backend"]
    at2.run()
    c.check("C0: fresh-session rehydration ran without exception", not at2.exception, str(at2.exception))
    snap.append((at2.session_state["_t_project"], at2.session_state["_t_log"], at2.session_state["_t_ready"]))
c.check("C1: two independent fresh sessions rehydrate byte-identical Forge and Incident Log state", snap[0] == snap[1])
p2 = json.loads(snap[0][0])
log2 = json.loads(snap[0][1])["incidents"]
c.check("C2: rehydrated state still says learner_verified=False with analyzer-derived evidence, in both Forge and log",
        p2["last_review"]["learner_verified"] is False and p2["last_review"]["repair_evidence"] == FALLBACK_EVIDENCE
        and [i["details"]["learner_verified"] for i in log2 if (i.get("details") or {}).get("key") == "cc7_capstone_review"] == [False])
c.check("C3: rehydrated state matches what the running session had", p2 == json.loads(json.dumps(proj)))
c.check("C4 (documented behavior): status semantic_ready is retained because the 7.8.11 gate had been passed; the review itself carries the unverified flag",
        snap[0][2] is True)

# ---- D. a chain holding ONLY the original v0 is also a fallback -----------------------------------------------------------------------
at3, st3 = _walk_to_final_review()
at3.session_state["cc_arc7_state"]["CC-7.8_shared"]["repair_versions"] = [lost[0]]
at3.run()
c.check("D1: a repair chain containing only the untouched original is treated as NO repair evidence (fallback notice shown)",
        any("No repair history was found" in i.value for i in at3.info))
c.finish()
