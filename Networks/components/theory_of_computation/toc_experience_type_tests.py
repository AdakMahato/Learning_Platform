"""Permanent, course-wide guard against the "investigation is the default"
drift the learning-experience audit found and partially fixed (spec S36).

Two independent checks:
  (A) every mission's top-level `type:` field must be a real, existing
      platform activity type (never invented, never silently defaulted).
  (B) wherever a stage carries the ToC-scoped `experience_type` metadata
      key (added so far only to the Arc 14 missions redesigned this pass -
      TOC-14.2/14.6/14.7), its value must be one of the master prompt's own
      controlled vocabulary values - never an invented or misspelled one,
      and never silently defaulting to INVESTIGATION.

This does NOT assert a fixed count of any type (a brittle test the audit's
own instructions explicitly warn against) - it asserts structural validity:
no invalid values, and investigation is not overwhelmingly dominant.

Run via:
    python -m components.theory_of_computation.toc_experience_type_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from core import course_loader as cl
from core import mission_loader as ml

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


_VALID_MISSION_TYPES = {"mission", "story", "puzzle", "investigation", "lab", "workshop", "capstone"}

_VALID_STAGE_EXPERIENCE_TYPES = {
    "STORY", "PUZZLE", "WORKSHOP", "SIMULATION", "DEBUGGING", "TRANSLATION_STUDIO", "PROOF_LAB",
    "COUNTEREXAMPLE_HUNT", "FORENSIC", "CLASSIFICATION_CHALLENGE", "EXPLANATION", "INVESTIGATION", "CAPSTONE",
}

course = cl.load_course("theory_of_computation")

mission_types: dict[str, str] = {}
stage_experience_types: list[tuple[str, str, str]] = []  # (mission_id, instance_id, value)

for mission_id in course.mission_order:
    mission = ml.load_mission("theory_of_computation", mission_id)
    mtype = str(mission.raw.get("type", "")).strip()
    mission_types[mission_id] = mtype
    check(f"{mission_id}: mission type '{mtype}' is a real, existing platform activity type",
          mtype in _VALID_MISSION_TYPES, mtype)
    for stage in mission.stages:
        if stage.get("type") != "visualization":
            continue
        cfg = stage.get("config", {}) or {}
        exp_type = cfg.get("experience_type")
        if exp_type is not None:
            instance_id = cfg.get("instance_id", "?")
            stage_experience_types.append((mission_id, instance_id, exp_type))
            check(f"{mission_id}/{instance_id}: experience_type '{exp_type}' is in the controlled vocabulary",
                  exp_type in _VALID_STAGE_EXPERIENCE_TYPES, exp_type)

check(f"course-wide mission types loaded for all {len(mission_types)} missions",
      len(mission_types) == len(course.mission_order))

check("investigation is NOT the default/dominant mission type course-wide (the exact drift this audit fixed)",
      sum(1 for t in mission_types.values() if t == "investigation") < len(mission_types) * 0.5,
      f"{sum(1 for t in mission_types.values() if t == 'investigation')}/{len(mission_types)} are 'investigation'")

check("at least 4 distinct mission types are genuinely used course-wide",
      len(set(mission_types.values())) >= 4, str(set(mission_types.values())))

check(f"at least one mission carries real stage-level experience_type metadata ({len(stage_experience_types)} stages tagged)",
      len(stage_experience_types) > 0)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
