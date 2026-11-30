"""Writes BATCH1_TEST_REPORT.md, BATCH1_ACCEPTANCE_MATRIX.md, BATCH1_FINAL_REVIEW_README.md and BATCH1_EXECUTION_LEDGER.md from the final run logs and evidence JSON."""
import hashlib
import json
import pathlib
import re
import subprocess

HOME = pathlib.Path.home() / "qclogs"
D = pathlib.Path(__file__).resolve().parents[1] / "docs/course_design/quantum_computing/implementation/batch1"
E = D / "browser_evidence"
ROOT = D.parents[4]


def tail_summary(p):
    t = p.read_text(encoding="utf-8", errors="replace")
    m = re.findall(r"(\d+ passed[^\n]*|\d+ failed[^\n]*)", t)
    return m[-1].strip() if m else "NO SUMMARY LINE"


qc_final = tail_summary(HOME / "final_qc2.log")
qc_prior = tail_summary(HOME / "final_qc.log")
other = tail_summary(HOME / "final_other2.log")
other_prior = tail_summary(HOME / "final_other.log")
frozen = len(re.findall(r"^_+ test_six_courses_still_discovered_with_unchanged_isolation _+$", (HOME / "final_other2.log").read_text(encoding="utf-8", errors="replace"), re.M))
freeze = subprocess.run(["python", "-m", "pytest", "components/cognitive_computing/test_arc1_freeze.py", "components/cognitive_computing/test_arc2_freeze.py", "components/cognitive_computing/test_arc3_freeze.py",
                         "components/cognitive_computing/test_arc4_freeze.py", "-q", "-p", "no:cacheprovider"], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()[-1]
req_sha = hashlib.sha256((ROOT / "requirements.txt").read_bytes()).hexdigest()
sample = {vp: json.loads((E / vp / "gates_post_css_sample.json").read_text(encoding="utf-8")) for vp in ("desktop", "tablet", "phone")}
sample_line = "; ".join(f"{vp}: {sum(1 for x in d['gates'].values() if x.get('passed') and x.get('next_enabled_after_pass') and not x.get('error'))}/{len(d['gates'])}" for vp, d in sample.items())

(D / "BATCH1_TEST_REPORT.md").write_text(f"""# Batch 1 Test Report (final)

Environment: Windows 11, Python 3.11 (conda env `streamlit_course`), pytest, `-p no:cacheprovider`, repository `D:\\Streamlit\\Networks`, dates 2026-11-17. Optional Qiskit environment (separate, `C:\\Users\\Manish Joshi\\qlab`): Python 3.11.15, qiskit 2.6.2, qiskit-aer 0.18.2.

## Final post-change results
| Suite | Command | Result |
|---|---|---|
| Quantum Computing (final, after the last code change) | `python -m pytest components/quantum_computing -q -p no:cacheprovider -rs` | **{qc_final}** (0 failed). One skip: the Qiskit execution test, because the SDK is deliberately absent from the app environment; the isolated run is evidenced separately (`qiskit_visual_evidence/`, `test_qc_qiskit_evidence.py` reads the saved run records). |
| Everything else in the repository (final) | `python -m pytest --ignore=components/quantum_computing -q -p no:cacheprovider -rs` | **{other}**. The failures are exactly the {frozen} protected roster assertions described below; skips are the optional NengoDL environment. |
| CC Arc 1-4 freeze guards | `python -m pytest components/cognitive_computing/test_arc{{1..4}}_freeze.py -q` | {freeze} |
| Earlier final-boundary runs (superseded by the rows above) | same commands, before the last two style-only edits | QC: {qc_prior}; others: {other_prior} |

The repository suite is **not fully green**: {frozen} tests fail and cannot be fixed without owner approval. They are isolated here and nowhere else.

## The {frozen} owner-blocked failures
`components/cognitive_computing/test_arc{{1,2,3,4}}_registry.py::test_six_courses_still_discovered_with_unchanged_isolation` assert `len(ids) == 6`; course discovery returns seven because UCS619 Quantum Computing is registered. These are stale roster expectations, not observed behaviour regressions of the Cognitive Computing course. The four files are hash-protected by the Arc 1-4 freeze guards (they are byte-identical to the recorded hashes; see `BATCH1_FILE_MANIFEST.md`). **No file or hash was edited, no test was weakened.** Proposed change and hash procedure (not applied, needs approval): `OWNER_DECISION_CC_ARC1-4_FREEZE_ROSTER.md`. An unprotected test in the QC suite (`test_roster_is_the_original_six_plus_quantum_computing_and_sorted`) proves that the six legacy courses are unchanged and Quantum Computing is the only addition; the Arc 5-8 registry tests (not protected) were updated to seven and pass.

## Regression boundaries verified
Seven courses discovered once each; six legacy IDs unchanged; `components/visualization_registry.py`: the Quantum Computing change is exactly four added lines (one import, one comment, one `_REGISTRY` entry, one `_COMPLETION_CHECKS` entry), no removals, `qc_stage` registered once (`test_registry_file_change_is_additions_only_four_lines`, `test_the_component_is_registered_once...`); `requirements.txt` unchanged, SHA-256 `{req_sha}` (`test_main_requirements_unchanged_and_without_qiskit`); no `qiskit*` module imported by app startup or by the course modules, with the SDK absent and with the SDK importable (`qiskit_visual_evidence/app_isolation_check.txt`, subprocess test); course switching QC -> ML -> QC -> CN with isolated content (browser, desktop and phone).

## Tests added or changed in this campaign (all passing)
`test_qc_mission_types.py`, `test_qc_feedback.py` (9), `test_qc_visuals.py` (12), `test_qc_audit_fixes.py` (10), `test_qc_qiskit_evidence.py` (4), persistence tests in `test_qc_integration.py`, parser and expression-grammar tests in `test_qc_inputs.py` (55), ordering tests in `test_qc_forms_generic.py` / `test_qc_m1.py` / `test_qc_m3.py`, key updates in `test_qc_arc1.py`, `test_qc_arc2.py`, `test_qc_m7.py`.
Tests whose expectations were deliberately changed (reasons in `BATCH1_DESIGN_ERRATA.md`): `test_qc_inputs.py` (previously rejected `2+3` is now an accepted expression; `1/2/3` stays rejected), `test_qc_m7.py` (SD tolerance 1e-3 -> 1e-2: 13.7 now accepted, 13.75 and 13.5 still rejected), `test_qc_arc1.py` (QC1-M4-S3 target, QC1-M2-S3 angle), `test_qc_arc2.py` (QC2-M3-S3 set B). No test was weakened to make a defect pass: each change follows a documented content or specification fix.

## Browser and other verification
See `BATCH1_BROWSER_QA_REPORT.md`. After the last two style-only edits (table-header colour; plain-text code block in the Qiskit stage) a sampled gate journey (the first gated stage of every mission, 32 gates per viewport) was rerun: {sample_line}. Full 162-gate journeys, the 232-screen renders and persistence runs were completed on the preceding code state (differences: those two style-only lines).

## Static checks and limits
No linter or type checker exists in the repository. No `eval`/`exec`/`subprocess` in course code (hygiene test; the expression parser is a grammar). Not run: Firefox, WebKit, real devices, screen readers.
""", encoding="utf-8")

(D / "BATCH1_EXECUTION_LEDGER.md").write_text(f"""# Batch 1 Execution Ledger (final audit completion campaign)

State recovered at start (2026-11-17): `git status --short --branch` saved to `~/qclogs/git_status_final_start.txt` (branch main; working tree with pre-existing user changes preserved; nothing committed or pushed). No browser or test job was running; the earlier gate/render results were already on disk and were then superseded by fresh post-change runs.

| Step | Action | Result |
|---|---|---|
| 1 | Recover state, inspect processes and evidence | clean; no duplicate jobs started |
| 2 | Qiskit isolated env check (qlab: qiskit 2.6.2, aer 0.18.2), install matplotlib + pylatexenc into it | OK; lab requirements file updated (lab only) |
| 3 | `labs/quantum_qiskit/make_visual_evidence.py` run (4000 shots, seed 7) | exit 0, RESULT PASS; 20 circuits + 8 histograms saved |
| 4 | Visual inspection of the images; 3 visual defects found (table `-` bullet, toolbar overlap on phone, legend over annotation) | fixed, regenerated, re-inspected |
| 5 | In-app Qiskit record histogram + table; screenshots at 3 viewports | done |
| 6 | SDK-present/absent app isolation check | pass (`app_isolation_check.txt`) |
| 7 | Four independent per-arc content reviews (subagents) | 200-row matrix; 22 DEFECT, 62 CONCERN, 116 PASS before fixes |
| 8 | Fixes: expression parser, irrational-key tolerance, SD tolerance, QC1-M4-S3, QC2-M3-S3, QC1-M2-S3, QC3-M8-S2, wording/feedback fixes | tests added; QC suite green |
| 9 | Visual improvements: span dots, Gram / U-dagger-U heatmaps | tests added |
| 10 | Accessibility: contrast fixes (captions, slider, table header, code block), 36-stage axe scan, two keyboard journeys | contrast 0 nodes; 3 framework rules remain |
| 11 | Final QC pytest | {qc_final} |
| 12 | Final other-courses pytest | {other} ({frozen} owner-blocked) |
| 13 | Browser: 162 gates x 3 viewports; render 232 x 3; ordering phone reruns x2; persistence x3; Qiskit view x3; listing x3; switch x2; sampled gates after style edits | see browser report |
| 14 | Documents regenerated | this folder |

Commands are recorded in the reports; the generators are `tools/qc_build_*.py`. Blocked or denied during the campaign: none in this phase (an earlier shell command that combined an edit with a test run was denied by the permission layer and was redone with the Edit tool; no protected file was touched). External limits: none; no resume point is needed.
""", encoding="utf-8")

(D / "BATCH1_ACCEPTANCE_MATRIX.md").write_text(f"""# Batch 1 Acceptance Matrix (final)

PASS = evidence exists; FAIL; BLOCKED = needs an owner decision or an unavailable resource; NOT RUN. Severity is the impact if the item were wrong.

| # | Criterion | Status | Evidence | Severity | Owner decision |
|---|---|---|---|---|---|
| 1 | 200 stages, 162 gates, classification (32 F, 3 optional, 3 hand-off) present; 32 missions | PASS | inventory test, content | High | - |
| 2 | Mission types vary per mission; root cause identified; data, loader and rendered-label tests; 32/32 in the browser at 3 viewports | PASS | `BATCH1_MISSION_TYPE_AUDIT.md`, `listing.json` x3 | Medium | The designs do not prescribe the label; confirm the mapping |
| 3 | At least 3 distinct types per arc, titles/IDs/order unchanged | PASS | audit tables, tests | Low | - |
| 4 | Course registered once; 7 courses; 6 legacy unchanged; isolation A-B-A-B | PASS | tests; browser switch (desktop, phone) | High | - |
| 5 | Registry change = 4 added lines; requirements.txt unchanged; no Qiskit at startup (SDK absent and present) | PASS | tests, `app_isolation_check.txt`, manifest | High | - |
| 6 | Persistence: a passed gate survives a new session through `mission_states`; attempts/hints session-only; reveal never passes; reset scoped | PASS | tests; reload journey on 3 viewports | High | - |
| 7 | Gate behaviour (hints, reveal, pass, Next gating) for all 162 gates at desktop, tablet and phone | PASS (162/162 x 3; sampled rerun after the last style edits) | `gates.json` x3 | High | - |
| 8 | Phone ordering control: 3 independent phone runs + tablet + desktop | PASS | `gates_order_phone_rerun{{1,2}}.json` + full runs | Medium | - |
| 9 | Render of every stage and completion screen at 3 viewports; no exception/overflow/console/network error | PASS | `render.json` x3 | High | - |
| 10 | Independent mathematical oracles incl. QC3 O01-O21; all numeric keys recomputed | PASS | math audit; reviewers; tests | Critical | - |
| 11 | Content review of all 200 stages | PASS as an AI review + implementer triage; **not** a human expert review | `BATCH1_CONTENT_REVIEW_MATRIX.md` | High | Decide whether a human subject-matter review is required |
| 12 | Critical/High content defects | PASS (all fixed: QC1-M4-S3, QC2-M3-S3, QC3-M6-S4, QC3-M6-S6, QC3-M8-S7) | errata E-17-1..3 | High | - |
| 13 | Medium/Low content defects | OPEN (documented): transcription-leak pattern, undefined vocabulary in QC1, real-valued conjugation examples, wording items | content matrix | Medium | Prioritise a rewrite pass |
| 14 | Feedback beyond hints for all gates; types distinguished | PASS (0 hint-only gates); generic feedback remains for unrecognised numbers; 45 recognition-only gates | assessment audit | Medium | - |
| 15 | Explanation gates measure explanation | PARTIAL: tile/multiselect proxies; no free-text grader | assessment audit | Medium | Accept proxies or fund a reviewer-rubric design |
| 16 | Visual inventory of all 200 stages; central graphics implemented; remaining table/text decisions justified | PASS with documented trade-offs | `BATCH1_VISUAL_INVENTORY.md`, visual audit | Medium | - |
| 17 | Screenshot review of all stages | PARTIAL: all 232 captured and contact sheets made; 6 of 32 sheets inspected by eye (thumbnail level); 26 NOT REVIEWED by eye | browser report | Medium | - |
| 18 | Qiskit isolated install and execution | PASS (qiskit 2.6.2, aer 0.18.2; fixtures A, B, C; 2- and 3-qubit order) | `qiskit_visual_evidence/` | Medium | - |
| 19 | Qiskit circuit diagrams and Aer histograms generated and inspected | PASS (20 circuits, 8 histograms; 13 of 28 images opened individually, remainder checked numerically; 3 defects fixed) | `qiskit_visual_evidence/README.md` | Medium | - |
| 20 | Qiskit learner path (local script + in-app validator with histogram) screenshots at 3 viewports | PASS | `qiskit_stage_with_record.png` x3 | Low | - |
| 21 | Axe-core: contrast | PASS on 36 scanned stages (0 nodes) | browser report | Medium | - |
| 22 | Axe-core: framework rules (`aria-allowed-attr` critical on the Streamlit sidebar, heading order, regions) | OPEN, framework-level; a shared-layout change was not made | browser report | Medium | Decide whether a shared-layout fix is wanted |
| 23 | Keyboard-only journeys | PARTIAL: numeric/complex gate and radio gate pass; sliders, ordered multiselect not keyboard-tested | browser report | Medium | - |
| 24 | Screen reader, WCAG conformance | NOT RUN; no conformance claim | - | Medium | - |
| 25 | Firefox / WebKit / real devices | NOT RUN (Chrome 157 emulation only) | - | Medium | - |
| 26 | Quantum Computing suite | PASS: {qc_final} | `BATCH1_TEST_REPORT.md` | High | - |
| 27 | Repository suite | **FAIL (4 owner-blocked)**: {other} | `BATCH1_TEST_REPORT.md` | High | **Approve the roster test update (see owner decision document)** |
| 28 | Protected CC Arc 1-4 files unmodified; freeze guards | PASS ({freeze}) | manifest | High | - |
| 29 | Learner effectiveness | NOT RUN (no study); protocol written | instructional audit | - | - |
| 30 | Human expert review | NOT RUN | - | - | - |
| 31 | Reports consistent with the final state; superseded statements marked | PASS | this folder | Low | - |
| 32 | No commit, push or deploy; Batch 2 not started | PASS | `git log` unchanged | High | - |

**Overall: NOT ready to accept unconditionally.** Blocking item: #27 (owner approval for the four frozen roster tests). Non-blocking owner decisions: #2, #11, #13, #15, #22.
""", encoding="utf-8")

(D / "BATCH1_FINAL_REVIEW_README.md").write_text(f"""# Batch 1 Final Review README

**Status: READY FOR OWNER REVIEW, with one blocking owner decision (the four frozen roster tests). This is an evidence package, not an acceptance.** UCS619 Quantum Computing, Arcs 0-3: 32 missions, 200 stages, 162 gates. Nothing committed, pushed or deployed; Batch 2 not started.

## Read in this order
1. `BATCH1_ACCEPTANCE_MATRIX.md` - every criterion with PASS / FAIL / BLOCKED / NOT RUN.
2. `BATCH1_TEST_REPORT.md` - QC suite {qc_final}; rest of repo {other} (4 owner-blocked).
3. `OWNER_DECISION_CC_ARC1-4_FREEZE_ROSTER.md` - the decision needed from you.
4. `BATCH1_BROWSER_QA_REPORT.md` - 162 gates x 3 viewports, 232 screens x 3, reload persistence, ordering reruns, keyboard and axe results (Chrome only).
5. `BATCH1_MISSION_TYPE_AUDIT.md` - the root cause (generator wrote one type per arc) and the 32-row matrix.
6. `qiskit_visual_evidence/README.md` - Qiskit circuits and Aer histograms.
7. `BATCH1_CONTENT_REVIEW_MATRIX.md` (200 stages), `BATCH1_CONTENT_AND_SYLLABUS_AUDIT.md`, `BATCH1_MATHEMATICAL_CORRECTNESS_AUDIT.md`, `BATCH1_ASSESSMENT_AND_FEEDBACK_AUDIT.md`, `BATCH1_VISUAL_AND_INTERACTION_AUDIT.md`, `BATCH1_VISUAL_INVENTORY.md`, `BATCH1_INSTRUCTIONAL_QUALITY_AUDIT.md`, `BATCH1_DESIGN_ERRATA.md`, `BATCH1_POST_IMPLEMENTATION_AUDIT_PLAN.md`, `BATCH1_IMPLEMENTATION_REPORT.md` (dated checkpoints), `BATCH1_FILE_MANIFEST.md`, `BATCH1_EXECUTION_LEDGER.md`.

## What was verified (current truth)
Mission types per mission (32/32 in the browser); passed gates persist across a reload through `mission_states` (attempts and hints do not); numeric keys independently recomputed; Qiskit 2.6.2 / Aer 0.18.2 executed in an isolated venv with 20 Qiskit-drawn circuits and 8 Aer-count histograms inspected; the course cannot import Qiskit at startup; `requirements.txt` untouched; registry change is 4 added lines.

## Defects found and fixed in this campaign (selection)
Irrational answers could not be entered from the decimals the course printed (parser and tolerance); a non-orthogonal example set (QC2-M3-S3); a gate instance printed in the teaching (QC1-M4-S3); a bullet instead of a sign in a table; plot toolbar over chart titles on phones; low-contrast captions, slider labels, table headers and code tokens.

## Limits you should know
Independent review was by AI reviewers of the same model family, not human experts; no learner study; Chrome only (no Firefox, WebKit, real devices or screen readers); WCAG conformance not assessed; 26 of 32 contact sheets not inspected by eye; Medium open content items (transcription-leak pattern, undefined vocabulary in QC1, real-valued conjugation examples); explanation gates are recognition proxies.

## Run it
`streamlit run app.py`, choose Quantum Computing. Tests: `python -m pytest components/quantum_computing -q -p no:cacheprovider`. Optional Qiskit lab: `labs/quantum_qiskit/` (`requirements-qiskit.txt`, `run_fixture.py --draw DIR`, `make_visual_evidence.py`) in a separate virtual environment; not required.
""", encoding="utf-8")
print("reports written")
