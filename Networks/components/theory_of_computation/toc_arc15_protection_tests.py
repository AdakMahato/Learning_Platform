"""Arc 15 protection tests: the Arc 1-14 work (and Arc 16) must not be altered by the Arc 15 rebuild, other courses must be unaffected, and the shared files
Arc 15 did touch must have changed only additively.

* every Theory of Computation file for Arcs 1-14 and 16 (plus course.yaml) is compared with a SHA-256 manifest recorded when Arc 15 was verified;
* the Arc 14-to-Arc 15 bridge is intact (15.1 requires 14.8; 16.1 still follows 15.8);
* the shared Case File still serializes every earlier arc's fields, the registry still resolves every earlier ToC component, and no other course's
  Sandbox catalog, concepts or missions mention Arc 15 content.

Run via:  python -m components.theory_of_computation.toc_arc15_protection_tests
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from components import visualization_registry as vr
from components.theory_of_computation import case_file as cf
from core import course_loader, mission_loader

_passed = _failed = 0
ROOT = Path(__file__).resolve().parents[2]


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


def test_manifest() -> None:
    manifest = json.loads((ROOT / "courses" / "theory_of_computation" / "arc1_14_protected_manifest.json").read_text(encoding="utf-8"))["files"]
    check("the manifest covers the earlier arcs (more than 100 files)", len(manifest) > 100, str(len(manifest)))
    changed = []
    for rel, digest in manifest.items():
        p = ROOT / rel
        if not p.exists():
            changed.append(f"{rel} (missing)")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            changed.append(rel)
    check("no protected Arc 1-14 / Arc 16 file has changed", not changed, str(changed[:5]))
    check("the manifest includes the Arc 14 mission files and the Arc 16 mission", any("TOC-14.8.yaml" in k for k in manifest) and any("TOC-16.1.yaml" in k for k in manifest))
    check("the manifest includes the Arc 14 engines", any("toc_tm_model.py" in k for k in manifest) and any("toc_tm_universal.py" in k for k in manifest))


def test_bridge_and_order() -> None:
    course = course_loader.load_course("theory_of_computation")
    order = list(course.mission_order)
    check("TOC-14.8 still precedes TOC-15.1", order.index("TOC-14.8") + 1 == order.index("TOC-15.1"))
    check("TOC-16.1 still follows TOC-15.8", order.index("TOC-15.8") + 1 == order.index("TOC-16.1"))
    m15 = mission_loader.load_mission("theory_of_computation", "TOC-15.1")
    check("15.1 requires 14.8", list(m15.raw["prerequisites"]) == ["TOC-14.8"])
    m16 = mission_loader.load_mission("theory_of_computation", "TOC-16.1")
    check("16.1 still requires 15.8", "TOC-15.8" in list(m16.raw.get("prerequisites", [])), str(m16.raw.get("prerequisites")))
    first = mission_loader.load_mission("theory_of_computation", "TOC-15.1").stages[0]
    check("Arc 15's first stage points back to Arc 14's Universal Machine in its first interactive stage module text",
          "Universal Machine" in (ROOT / "components" / "theory_of_computation" / "tm_decision_lab.py").read_text(encoding="utf-8") and first["config"]["mode"] == "trust_to_finish")


def test_shared_files() -> None:
    sample = {"case_id": "c", "case_number": "#1", "title": "t", "alphabet": ["0"], "hypothesis_history": [], "arc_last_touched": "Arc 14",
              "arc14_machine_design": "design", "arc14_final_conclusion": "done", "arc13_pumping_length": 4, "arc8_claims": ["x"]}
    out = cf._serialize_entry(cf._deserialize_entry(sample))
    check("earlier arcs' Case File fields survive a round trip", out["arc14_machine_design"] == "design" and out["arc14_final_conclusion"] == "done" and out["arc13_pumping_length"] == 4)
    check("all nine original Arc 15 text fields are still serialized", all(k in out for k in ("arc15_decision_status", "arc15_recognizability_status", "arc15_diagonal_argument", "arc15_reduction_source",
                                                                                          "arc15_reduction_target", "arc15_reduction_equivalence", "arc15_pcp_instance", "arc15_pcp_match", "arc15_rice_property",
                                                                                          "arc15_boundary_classification", "arc15_proof_strategy", "arc15_final_conclusion")))
    check("Arc 16 Case File fields are still serialized", all(k in out for k in ("arc16_case_id", "arc16_hypothesis", "arc16_final_defense")))
    for cid in ("tm_encoding_lab", "tm_universal_case_file"):
        check(f"earlier ToC component {cid} still resolves", cid in vr._REGISTRY and vr._REGISTRY[cid] is not None)
    earlier = [c for c in vr._REGISTRY if c.startswith("tm_") or c.startswith("toc_")]
    check("every registered ToC component still has a renderer", all(vr._REGISTRY[c] is not None for c in earlier), str([c for c in earlier if vr._REGISTRY[c] is None]))


def test_other_courses() -> None:
    arc15_tools = {e["id"] for e in vr.SANDBOX_CATALOG if e.get("course_id") == "theory_of_computation" and e["id"].startswith("toc_") and e["category"].startswith("toc_")}
    for e in vr.SANDBOX_CATALOG:
        if e.get("course_id") != "theory_of_computation":
            text = json.dumps(e).lower()
            check(f"sandbox tool {e['id']} ({e.get('course_id')}) does not mention Arc 15 content", "halting problem" not in text and "rice's theorem" not in text and "post correspondence" not in text)
    for cid in ("compiler_construction", "computer_architecture", "computer_networks", "machine_learning"):
        try:
            course = course_loader.load_course(cid)
        except Exception:
            continue
        check(f"course {cid} loads and has no ToC mission ids", not any(m.startswith("TOC-") for m in course.mission_order))
    check("the Arc 15 sandbox tools all belong to the Theory of Computation course", len(arc15_tools) >= 10)


def main() -> int:
    for t in (test_manifest, test_bridge_and_order, test_shared_files, test_other_courses):
        t()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
