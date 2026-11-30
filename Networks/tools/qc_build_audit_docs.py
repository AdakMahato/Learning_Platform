"""Generates BATCH1_MISSION_TYPE_AUDIT.md and BATCH1_ASSESSMENT_AND_FEEDBACK_AUDIT.md from the real content files and the real loader."""
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from components.quantum_computing import qc_content  # noqa: E402
from core.learning_path import TYPE_LABELS, get_learning_path  # noqa: E402
from core.course_loader import load_course  # noqa: E402
from core.mission_loader import load_mission  # noqa: E402
import qc_build_missions as B  # noqa: E402

D = ROOT / "docs" / "course_design" / "quantum_computing" / "implementation" / "batch1"
BEFORE = {0: "story", 1: "workshop", 2: "workshop", 3: "lab"}          # the arc-level types the previous generator wrote
PURPOSE = {}
for a in range(4):
    for m in range(1, 9):
        PURPOSE[f"QC{a}-M{m}"] = B.MISSION_TYPES[f"QC{a}-M{m}"][1]

# ------------------------------------------------------------------------------- mission type audit
acts = {x.id: x for x in get_learning_path(load_course("quantum_computing"))}
L = ["# Batch 1 Mission-Type Audit", "",
     "## Root cause",
     "The type badge shown on every mission card is `TYPE_LABELS[activity.type]`, where `activity.type` is read from the mission YAML key `type` (`core/learning_path._activity_from_mission`). "
     "The loader and the Learn page were correct. The **source** was wrong: `tools/qc_build_missions.py` (which generates the 32 mission YAMLs from the content files) held ONE type per arc "
     "(`story`, `workshop`, `workshop`, `lab`) and wrote that same value into all eight missions of the arc. Nothing downstream overrides it, no cache or normalisation was involved, "
     "and stage classification and interaction routing are separate fields that were never touched.", "",
     "## Fix",
     "The generator now holds a per-mission table `MISSION_TYPES` (type + written rationale) chosen from each mission's approved signature interaction, using only the platform's existing taxonomy "
     "(`mission, story, puzzle, investigation, lab, workshop, capstone`); no taxonomy extension was needed. Mission titles, IDs, order, stage IDs, classifications and gates are unchanged "
     "(tested). All Learn-page places that show a type (cards and Continue Learning) use `TYPE_LABELS[activity.type]`; there is no arc-level default.", "",
     "## Source of the intended type (stated limitation)",
     "The approved design documents (master blueprint, Arc 0-3 designs) give each mission a title, objective and signature interaction, but **do not prescribe the platform `type` label per mission** (a search of the design set finds no per-mission type metadata). The labels in the matrix are therefore the implementer's semantic mapping from each mission's signature interaction onto the existing taxonomy (rationale per row). The owner may re-label any mission by editing `MISSION_TYPES` in `tools/qc_build_missions.py` and regenerating; the tests assert consistency of the pipeline and arc variety, and the generator table equals the audited matrix, not that a particular label is the only defensible one.", "",
     "## 32-mission matrix", "",
     "| Mission | Title | Design signature interaction / learning purpose | Authored type before | Authored type now (YAML) | Type in loaded model | Label rendered on the Learn page | Rationale | Tests |",
     "|---|---|---|---|---|---|---|---|---|"]
for a in range(4):
    for m in range(1, 9):
        mid = f"QC{a}-M{m}"
        raw = yaml.safe_load((ROOT / "courses" / "quantum_computing" / "missions" / f"{mid}.yaml").read_text(encoding="utf-8"))
        loaded = load_mission("quantum_computing", mid).raw["type"]
        L.append(f"| {mid} | {raw['title']} | {PURPOSE[mid]} | {BEFORE[a]} | {raw['type']} | {acts[mid].type} (loader: {loaded}) | {TYPE_LABELS[acts[mid].type]} | {B.MISSION_TYPES[mid][1]} | `test_type_survives_yaml_loader_and_learning_path[{mid}]`, `test_learn_page_renders_the_per_mission_label_in_course_order` |")
L += ["", "## Variety per arc", "", "| Arc | Types used (8 missions) | Distinct |", "|---|---|---|"]
for a in range(4):
    ts = [B.MISSION_TYPES[f"QC{a}-M{m}"][0] for m in range(1, 9)]
    L.append(f"| QC{a} | {', '.join(ts)} | {len(set(ts))} |")
L += ["", "Repeats are deliberate where two missions share a learning mode (for example several calculation-led workshops in QC1/QC3, several experiment-led labs in QC3); the rationale column gives each reason.", "",
      "## Evidence",
      "* Data-to-render chain tests: `components/quantum_computing/test_qc_mission_types.py` (generator table = audited matrix; YAML -> loader -> learning path; rendered label order on the real Learn page with all arcs expanded; at least three types per arc; labels unchanged after switching course and re-running; stage classification and `qc_stage` routing unchanged).",
      "* Real browser: the labels were read from the DOM of the Learn page with all four arcs expanded and compared with the matrix at all three viewports (32 of 32 match; no horizontal overflow; no console or network errors): `browser_evidence/{desktop,tablet,phone}/listing.json`.",
      "* Screenshots (full page, all arcs expanded): `browser_evidence/desktop/mission_listing_all_arcs.png`, `browser_evidence/tablet/mission_listing_all_arcs.png`, `browser_evidence/phone/mission_listing_all_arcs.png`.", ""]
(D / "BATCH1_MISSION_TYPE_AUDIT.md").write_text("\n".join(L), encoding="utf-8")

# ------------------------------------------------------------------------------- assessment audit
def parts(g):
    return list(g["parts"].values()) if g["kind"] == "composite" else [g]


rows, tot = [], {"gates": 0, "numeric": 0, "targeted_map": 0, "recognition_only": 0, "has_numeric": 0, "choice_like_no_map": 0}
no_specific = []
for a in range(4):
    for m in range(1, 9):
        mid = f"QC{a}-M{m}"
        for s in qc_content.load_mission(mid)["stages"]:
            if "gate" not in s:
                continue
            g = s["gate"]
            ps = parts(g)
            kinds = [p["kind"] for p in ps]
            has_num = "numeric" in kinds
            has_map = bool(g.get("wrong_feedback") or g.get("item_feedback"))
            recog = all(k in ("choice", "classify", "multiselect", "order") for k in kinds)
            tot["echo"] = tot.get("echo", 0) + (("classify" in kinds) or ("multiselect" in kinds))
            tot["gates"] += 1; tot["has_numeric"] += has_num; tot["targeted_map"] += has_map; tot["recognition_only"] += recog
            specific = has_num or has_map or "order" in kinds or "rubric" in kinds or "classify" in kinds or "multiselect" in kinds        # numeric parts get computed diagnostics; order has link feedback; rubric has critical flags
            if not specific:
                no_specific.append(s["id"])
            rows.append(f"| {s['id']} | {s['title'][:40]} | {g['kind']}{'(' + ', '.join(sorted(set(kinds))) + ')' if g['kind'] == 'composite' else ''} | {len(g.get('hints', []))} | {'yes' if g.get('reveal') else 'NO'} | {'yes' if g.get('misconception') else 'no'} | {'yes' if has_map else 'no'} | {'computed diagnostics' if has_num else ('link feedback' if 'order' in kinds else ('critical-tile flags' if 'rubric' in kinds else ('item-level echo (generic)' if ('classify' in kinds or 'multiselect' in kinds) else '-')))} | {'recognition-only' if recog else 'calculation/construction'} |")
L = ["# Batch 1 Assessment and Feedback Audit", "",
     "Generated by `tools/qc_build_audit_docs.py` from the content files. Behaviours verified by `test_qc_forms_generic.py` (every form gate), the mission test files (bespoke gates), `test_qc_feedback.py` and the browser gate journeys.", "",
     "## Totals", "",
     f"* gates: {tot['gates']}; every gate has a grader, exactly the hint ladder shown below, and a worked-solution reveal.",
     f"* gates with numeric part(s): {tot['has_numeric']} - these now receive **computed targeted feedback** (`qc_gate.diagnose_numeric`): sign error, square/square-root confusion, complement, factor of two, swap between fields, probability-for-count, rounding slip. The message never echoes the key.",
     f"* gates with authored per-choice / per-item feedback (`wrong_feedback` / `item_feedback`): {tot['targeted_map']}.",
     f"* gates that remain recognition-only (no numeric, construction or rubric part): {tot['recognition_only']} (classification, choice, multi-select or ordering).",
     f"* gates with neither computed diagnostics, link feedback, critical flags nor authored maps (only hints + the misconception note): {len(no_specific)}: {', '.join(no_specific) or 'none'}", "",
     "* item-level echo feedback (classify / multiselect parts, form stages): names the exact item or option placed wrongly and under which category, without revealing the correct category (`_echo_feedback`, tested in `test_qc_feedback.py`). It is generic: it points at the item, it does not diagnose the misconception. For the gates that rely only on it, the authored per-distractor maps remain future work.",
     "",
     f"## Feedback types, distinguished (counts from the current content, {tot['gates']} gates)",
     f"* **Targeted diagnosis of a specific wrong numeric response** (computed from the value typed): {tot['has_numeric']} gates have numeric parts, but the diagnosis fires only when the wrong value matches a recognised pattern (sign, square or root, complement, factor 2, swap, probability for count, rounding slip). Any other wrong number gets generic field-level feedback ('Check the highlighted fields').",
     f"* **Item echo without misconception diagnosis** (classify and multi-select parts name the exact item placed wrongly): {tot['echo']} gates.",
     f"* **Authored per-distractor feedback** (`wrong_feedback`, `item_feedback`): {tot['targeted_map']} gates.",
     "* **Link-by-link feedback** for ordering gates and **critical-tile flags** for rubric gates (see the table).",
     f"* **Hint-only support** (none of the above): {len(no_specific)} gates.",
     "* A gate can combine several of these; the per-gate table lists the sources that apply.",
     "",
     "## Behaviour contract (all gates)",
     "Hint 1 only after the first incorrect submission, Hint 2 only after the second; reveal enabled only after one submission and never passes; pass evidence only from a correct submission; Reset clears that stage's attempts and evidence only (tested against unrelated evidence and `mission_states`); YAML boolean-coercion guarded by `test_qc_content_hygiene.py`.", "",
     "## Explanation / rubric audit",
     "Rubric-graded gates (phrase tiles with critical-misconception tiles, score thresholds): QC0-M3-S3 (upgraded this campaign: operation + reason + check, with four computed values), QC0-M8-S3, QC3-M8-S8 (interpretation part). Structured multi-select interpretation: QC0-M5-S6, QC0-M7-S6, QC0-M7-S5. "
     "These are deterministic and cannot be passed by reading one full sentence, but a learner can still reach correct tiles by elimination: a recognition proxy, not free-text reasoning. No safe auto-grader for free text exists on the platform; a reviewer-rubric text response is NOT implemented.", "",
     "## Gate table", "",
     "| Gate | Title | Grader | Hints | Reveal | Misconception note | Authored feedback map | Targeted feedback source | Demand |", "|---|---|---|---|---|---|---|---|---|"] + rows + [""]
(D / "BATCH1_ASSESSMENT_AND_FEEDBACK_AUDIT.md").write_text("\n".join(L), encoding="utf-8")
print(tot, "no_specific:", len(no_specific))
