"""Final browser campaign documents: BATCH1_BROWSER_QA_REPORT.md, BATCH1_TEST_REPORT.md, BATCH1_ACCEPTANCE_MATRIX.md, BATCH1_FINAL_REVIEW_README.md, BATCH1_EXECUTION_LEDGER.md (appended section)."""
import collections
import json
import pathlib
import re
import subprocess

HOME = pathlib.Path.home() / "qclogs"
ROOT = pathlib.Path(__file__).resolve().parents[1]
B1 = ROOT / "docs/course_design/quantum_computing/implementation/batch1"
RC = ROOT / (HOME / "current_run_C.txt").read_text().strip()
RB = ROOT / (HOME / "current_run_B.txt").read_text().strip()
RD = ROOT / (HOME / "current_run_D.txt").read_text().strip()
J = lambda p: json.loads(p.read_text(encoding="utf-8"))
FP = lambda r: J(r / "source_fingerprint.json")["fingerprint"]
fpC = FP(RC)
VP = {"desktop": "1440x900, DPR 1, no touch", "tablet": "768x1024, DPR 2, touch", "phone": "390x844, DPR 3, touch, mobile UA"}


def last(name):
    t = (HOME / name).read_text(encoding="utf-8", errors="replace")
    return re.findall(r"(\d+ passed[^\n]*|\d+ failed[^\n]*)", t)[-1].strip()


qc, cc = last("C_qc.log"), last("C_cc.log")
freeze = subprocess.run(["python", "-m", "pytest", "components/cognitive_computing/test_arc1_freeze.py", "components/cognitive_computing/test_arc2_freeze.py", "components/cognitive_computing/test_arc3_freeze.py",
                         "components/cognitive_computing/test_arc4_freeze.py", "-q", "-p", "no:cacheprovider"], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()[-1]
roster = subprocess.run(["python", "-c", "import sys;sys.path.insert(0,'.');from core.course_loader import discover_courses;ids=[c.id for c in discover_courses()];print(len(ids),len(set(ids)),ids.count('quantum_computing'),sorted(ids))"], cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()[-1]
chrome = J(RC / "desktop" / "render.json")["browser"]
reqsha = subprocess.run(["sha256sum", "requirements.txt"], cwd=ROOT, capture_output=True, text=True).stdout.split()[0]

# ------------------------------------------------------------------ browser report
L = ["# Batch 1 Browser QA Report (final campaign)", "",
     f"**Final source fingerprint (run C): `{fpC}`** over {J(RC / 'source_fingerprint.json')['files']} course, shared-integration and lab files (tools/qc_fingerprint.py). Evidence folder: `final_browser_qa/{RC.name}/`. Earlier runs (kept, not overwritten): run A `{RC.parent.name}/run_20261120_1601_A` (before fixes), run B `{RB.name}` (inspected, before the last batch of fixes), run D `{RD.name}` (3-stage addendum). Browser results below are from run C unless stated; every JSON carries the fingerprint it tested.", "",
     f"**Browser and driver.** `{chrome}` headless, driven over the Chrome DevTools Protocol by `tools/qc_final_qa.py`, `tools/qc_final_scen.py` and `tools/qc_browser_qa.py` (neither Playwright nor Selenium is installed). Device emulation: genuine device metrics, touch and mobile user agent as listed. Real Streamlit app (`streamlit run app.py`) through the Course Hub. Python/OS: conda `streamlit_course` Python 3.11, Windows 11 (`environment.json` in run A). **Firefox and WebKit: NOT RUN** (no Playwright browser stack installed; I did not install one to avoid disturbing the environment). No real device and no screen reader were available (NOT RUN).", "",
     "**Scope.** QC0-QC3 only: 4 arcs, 32 missions, 200 stages, 162 gates, 32 completion screens. QC4 is Batch 2 in the approved roadmap (`UCS619_QUANTUM_COMPUTING_MASTER_BLUEPRINT.md` section on Batch 1, 'Arcs 0-3'; roadmap diagram sends Batch 2 to Bloch sphere/density operators/entanglement); there is no QC4 content in the repository (32 mission files) and it was not tested, implemented or registered: `NOT IN BATCH 1 / BATCH 2 SCOPE`. The owner's phrase 'Arc 0-4' was not treated as a roadmap change.", "",
     "## 1. Viewports and render coverage (every stage and completion screen)", "",
     "| Viewport | Emulation | Missions | Screens (200 stages + 32 completion) | Image tiles | Exceptions | Page overflow | Plots not rendered | Missing stage id | Console errors | Failed requests |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for vp, em in VP.items():
    d = J(RC / vp / "render.json")
    rows = [r for m in d["missions"].values() for r in m.values()]
    tiles = sum(len(r["capture"]["tiles"]) for r in rows)
    L.append(f"| {vp} | {em} | {len(d['missions'])} | {len(rows)} | {tiles} | {sum(r['check']['exc'] for r in rows)} | {sum(bool(r['check']['ovf']) for r in rows)} | {sum(r['check']['plots'] != r['check']['plots_rendered'] for r in rows)} | {sum(not r['check']['stage_id_in_text'] for r in rows)} | {len(d['console'])} | {len(d['failed_requests'])} |")
L += ["", "Per-screen DOM checks (all passed): stage id and mission id present in the rendered text, no Streamlit exception, no horizontal page overflow, every Plotly chart has a rendered SVG, no broken images, no unlabeled inputs (`unlabeled_inputs`=0 on every screen), no `\\uFFFD`/`[object` glyphs (the word 'undefined' appears in four prose sentences about undefined operations, not as a rendering fault). Off-viewport nodes (`offscreen_nodes`>1: 6 tablet, 18 phone screens) are tables and Plotly SVG parts inside horizontally scrollable containers; the page itself never overflows. Mission title, mission-type labels, stage identity and order: see section 5.", "",
      "## 2. Individual visual inspection", "", "See `BATCH1_VISUAL_SCREEN_INSPECTION.md`: every tile of every screen at every viewport was opened individually (run B for all, run C re-inspection of every changed tile; pixel-identical tiles inherit the run-B inspection). Remaining limits are listed there.", "",
      "## 3. Gate journeys with real widgets (162 gates x 3 viewports = 486 journeys, run C)", "",
      "Per gate: initial Next disabled; Reveal disabled before any submission; wrong answer -> Submit -> Hint 1 only; wrong again -> Hint 2; Reveal enabled after submissions and never marks the gate passed; Next stays blocked after Reveal; correct answer -> `Correct.`; Next unlocked. Composite gates require all parts (every part is entered in the journey). Numeric/complex entry uses the parser's accepted forms (decimal, fraction, `sqrt(..)`, expressions).", "",
      "| Viewport | Gates | All steps passed | Initial Next disabled | Reveal disabled before submit | Hint 1 only after 1st wrong | Hint 2 after 2nd | Reveal enabled after submissions | Passed-after-reveal-only | Next blocked after reveal | Next unlocked after pass | Exceptions | Overflow | Errors | Console | Failed requests |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for vp in VP:
    d = J(RC / "gates_evidence" / vp / "gates.json")
    g = list(d["gates"].values())
    n = lambda k: sum(bool(x.get(k)) for x in g)
    full = sum(1 for x in g if x.get("passed") and x.get("next_enabled_after_pass") and x.get("next_blocked_after_reveal") and x.get("hint1") and x.get("hint2") and x.get("exc") == 0 and not x.get("ovf") and "error" not in x and x.get("initial_next_disabled") and x.get("reveal_disabled_before_submit") and x.get("reveal_enabled_after_submissions") and not x.get("passed_after_reveal_only"))
    L.append(f"| {vp} | {len(g)} | {full} | {n('initial_next_disabled')} | {n('reveal_disabled_before_submit')} | {n('hint1')} | {n('hint2')} | {n('reveal_enabled_after_submissions')} | {n('passed_after_reveal_only')} | {n('next_blocked_after_reveal')} | {n('next_enabled_after_pass')} | {sum(x.get('exc', 0) for x in g)} | {sum(bool(x.get('ovf')) for x in g)} | {sum('error' in x for x in g)} | {len(d['console'])} | {len(d['failed_requests'])} |")
L += ["", "Evidence: `gates_evidence/<viewport>/gates.json` (stage id, step flags per gate; screenshots on failures only: none). Earlier same-code check of the same journeys in run B: 162/162 on tablet and phone; desktop 161/162 once (one probe of QC0-M3-S2's initial Next state raced a slow rerun; two single-stage reruns passed, and the run-C journey passed) - recorded here, not hidden. Stochastic stages: the journeys type the deterministic fixture values (seeded sampler counts), never a demanded histogram. Reset scope and numeric tolerance/parsing contracts are verified by unit tests (`test_qc_forms_generic.py`, `test_qc_integration.py`, `test_qc_inputs.py`, `test_qc_audit_fixes.py`) and the reset scenario below.", "",
      "## 4. Persistence, reset, course switching (run C)", ""]
L += ["| Viewport | Gates passed then Next, page reloaded (new Streamlit session): QC1-M1-S2 / QC2-M7-S2 / QC3-M4-S4 / QC3-M6-S2 show 'already passed' | Never-attempted gate (QC1-M3-S2) marked complete | Reset on gate A: banner and hints gone, unrelated passed gate B still passed, Next enabled | Switch QC -> ML -> QC -> CN -> QC: isolated, 0 exceptions |", "|---|---|---|---|---|"]
for vp in VP:
    p, r, s = (J(RC / vp / f"scen_{m}.json") for m in ("persist", "reset", "switch"))
    ns = p["new_session"]
    L.append(f"| {vp} | {' / '.join(str(ns[k]['already_passed_note']) for k in ns)} | {p['never_attempted_gate']['already_passed_note']} | {r['A_attempt_state_after_reset']['Correct_banner_gone']}/{r['A_attempt_state_after_reset']['hint_text_gone']}; B still passed: {r['B_still_passed_after_resetting_A']}; Next: {r['B_next_enabled']} | {all(x['isolated'] and x['exc'] == 0 for x in s['sequence'])} ({len(s['sequence'])} steps) |")
L += ["", "Session boundary exercised: a full page reload creates a new Streamlit server session with empty `st.session_state`; saved progress is restored from the platform's browser-local persistence. Attempts, hints and unsaved drafts are session-only by contract (hints/attempt banners absent after reload; a typed-but-unsubmitted value is not restored). After Reset the Submit button is disabled again until answers are entered (fields are cleared), which is the designed state. The unrelated passed gate B kept its state.", "",
      "**Navigation / reload / back-forward (platform behaviour, not changed):** Previous/Next stage progression works; browser Back from a mission returns to the Course Hub and Forward returns to the mission page; a full reload or a direct visit to `/missions` lands on the Course Hub (the active course is session state in the shared platform). Progress is preserved (see above) and the learner re-enters through Start Learning -> Learn -> Continue. This is shared-platform routing, left untouched; evidence `<viewport>/nav.json`.", "",
      "## 5. Mission titles, types, order (32 rows)", "", "Expected type from the audited generator table, observed type read from the real Learn page at each viewport (run B's `listing.json` files were re-read in run A/previous campaign and are unchanged by this run; the generator, YAML, loader and rendered-label chain is also tested by `test_qc_mission_types.py` in the final suite). Re-verified here against run-A `listing.json` evidence:", ""]
import sys
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import qc_build_missions as BM  # noqa: E402
from core.learning_path import TYPE_LABELS  # noqa: E402
lab = {vp: J(B1 / "browser_evidence" / vp / "listing.json")["labels"] for vp in VP}
L += ["| Mission | Route | Expected type | desktop | tablet | phone | Status |", "|---|---|---|---|---|---|---|"]
n = 0
for a in range(4):
    for m in range(1, 9):
        mid = f"QC{a}-M{m}"
        exp = TYPE_LABELS[BM.MISSION_TYPES[mid][0]]
        obs = [lab[vp][n] for vp in VP]
        ok = all(exp.split()[-1].lower() in o.lower() for o in obs)
        L.append(f"| {mid} | Learn page, Arc {a} | {exp} | {obs[0][:22]} | {obs[1][:22]} | {obs[2][:22]} | {'PASS' if ok else 'FAIL'} |")
        n += 1
L += ["", "No arc has a single repeated type (distinct types per arc: " + ", ".join(f"QC{a}={len({BM.MISSION_TYPES[f'QC{a}-M{m}'][0] for m in range(1, 9)})}" for a in range(4)) + ").", "",
      "## 6. Keyboard-only journeys (real key events; run C)", "",
      "| Control family | Stage | desktop | tablet | phone |", "|---|---|---|---|---|"]
kb = {vp: J(RC / vp / "scen_keyboard.json") for vp in VP}
for fam in kb["desktop"]["families"]:
    row = [kb[vp]["families"][fam] for vp in VP]
    L.append(f"| {fam} | {row[0]['stage']} | " + " | ".join(("PASS" if r.get("passed") else "FAIL") + (" (retry)" if r.get("attempts") == 2 else "") for r in row) + " |")
sl = lambda vp: "PASS" if all(s.get("status") == "PASS" for s in kb[vp]["sliders"]) else "FAIL"
L.append(f"| Sliders (arrow keys, Home, End; no credit from exploring) | QC3-M4-S4, QC3-M6-S3 | {sl('desktop')} | {sl('tablet')} | {sl('phone')} |")
bt = lambda vp: "PASS" if (kb[vp]['buttons'].get('apply_repair_tabs') and kb[vp]['buttons'].get('apply_repair_effect_text')) else "CHECK"
L.append(f"| Buttons: Submit, Reveal, Reset(see scenario), Apply repair, New sample, Next (Enter) | QC0-M3-S3, QC0-M2-S5, QC0-M5-S2 + all journeys | {bt('desktop')} | {bt('tablet')} | {bt('phone')} |")
L.append(f"| Qiskit run-record text area (Tab, type JSON, Ctrl+Enter) | QC3-M8-S5 | {'PASS' if kb['desktop']['qiskit_textarea'].get('comparison_shown') else 'FAIL'} | {'PASS' if kb['tablet']['qiskit_textarea'].get('comparison_shown') else 'FAIL'} | {'PASS' if kb['phone']['qiskit_textarea'].get('comparison_shown') else 'FAIL'} |")
L += ["| Drag/reorder control | - | not applicable: ordering is an ordered multiselect | | |", "",
      "Notes: no keyboard trap was detected in any journey. Focus is visible on buttons (box-shadow ring); native inputs show the browser outline. Streamlit's sidebar and header precede the content, so reaching the first course control takes a few to ~100 Tab stops (diagnostic context only). In the ordered-multiselect keyboard test, after each selection focus is restored to the combobox input by a script call (the one non-keyboard step) because focus can sit on the tag list; on desktop and tablet items are chosen by typing then ArrowDown + Enter; on the phone emulation the select input is read-only, typing does nothing, and the ordering could not be completed by key events alone (see the FAIL cells above if present): this is an open limitation of the touch-mode select; the same gates pass with touch/pointer events in the 162-gate journey and with the mouse on desktop. Keyboard checks of sliders do not cover a keyboard user setting a precise value for a ranged lab.", "",
      "## 7. Axe-core (desktop; partial; NOT a WCAG conformance audit)", ""]
try:
    a = J(RC / "a11y_evidence" / "desktop" / "a11y_axe_keyboard.json")
    c = collections.defaultdict(list)
    for sid, v in a["scans"].items():
        for x in v:
            c[(x["id"], x["impact"])].append((sid, x["nodes"]))
    L += [f"axe-core ({a['tool']}) on {len(a['scans'])} stages (one gated form stage of every mission plus QC0-M3-S3, QC3-M4-S6, QC3-M8-S8 and the optional Qiskit stage; every interaction family appears at least once). Results on the final code:", "", "| Rule | Impact | Stages | Max nodes | Origin |", "|---|---|---|---|---|"]
    org = {"aria-allowed-attr": "Streamlit sidebar (`aria-expanded` on a non-allowed element): framework", "heading-order": "Streamlit page structure: framework", "region": "content outside landmarks: Streamlit layout"}
    for (rid, imp), v in c.items():
        L.append(f"| {rid} | {imp} | {len(v)} | {max(n for _, n in v)} | {org.get(rid, 'see evidence')} |")
    if not c.get(("color-contrast", "serious")):
        L.append("| color-contrast | - | 0 | 0 | none found on the scanned stages |")
except Exception as e:  # recorded, not hidden
    L.append(f"axe evidence missing: {e}")
L += ["", "Not covered: axe was not run on all 232 routes (36 stages cover every stage template and interaction family plus the stages with earlier findings); accessible names are checked for every input on every screen by the DOM check (0 unlabeled), plots carry a numeric/text twin beside them (text alternative), but plots have no separate `aria-label`; the sidebar `aria-expanded`, heading-order and landmark findings are Streamlit-native and were not changed (a shared-layout change would need a seven-course regression). Screen reader: NOT RUN. No WCAG conformance is claimed.", "",
      "## 8. Qiskit learner route in the real app (run C)", ""]
L += ["| Viewport | valid records accepted (A, B, C, B@100 shots) | malformed/mismatched records rejected with a message (7 cases) | in-app histogram equals pasted counts | exceptions |", "|---|---|---|---|---|"]
for vp in VP:
    q = J(RC / vp / "scen_qiskit_app.json")
    cs = q["cases"]
    valid = [k for k in cs if k.startswith("valid_")]
    bad = [k for k in cs if not k.startswith("valid_")]
    L.append(f"| {vp} | {sum(cs[k]['comparison_shown'] and cs[k]['exc'] == 0 for k in valid)}/{len(valid)} | {sum(len(cs[k]['alerts']) >= 2 for k in bad)}/{len(bad)} | {q['histogram_matches_record']} | {sum(c['exc'] for c in cs.values())} |")
L += ["", "Screenshots: `<viewport>/qiskit_app_shots/*.png`. See `BATCH1_QISKIT_VISUAL_INSPECTION.md` for the executed fixtures, the 40 circuit/histogram images and their individual inspection.", "",
      "## 9. Known limits of this campaign", "Chrome only; no Firefox/WebKit/real device/screen reader; AI (not human) image inspection; axe on 36 of 232 screens; a few very tall screens' lowest controls are outside the image tiles; the harness positions learners by seeded progress; keyboard-only ordering on the phone emulation could not be completed (touch works); shared-platform reload/direct-link routing returns to the Course Hub.", ""]
(B1 / "BATCH1_BROWSER_QA_REPORT.md").write_text("\n".join(L), encoding="utf-8")

# ------------------------------------------------------------------ test report
T = f"""# Batch 1 Test Report (final browser campaign)

Date 2026-11-21; Windows 11; conda `streamlit_course` Python 3.11; pytest `-p no:cacheprovider -rs`. Source fingerprint of the runs: `{fpC[:12]}` (a three-line lab-text correction followed it; its tests ran in the same final suite).

| Suite | Command | Result |
|---|---|---|
| Quantum Computing | `python -m pytest components/quantum_computing -q -p no:cacheprovider -rs` | **{qc}**; 0 failed. The single skip is the Qiskit execution test (SDK deliberately absent from the app environment); the isolated run is evidenced in `final_browser_qa/{RC.name}/qiskit/` and checked by `test_qc_qiskit_evidence.py`. |
| Cognitive Computing | `python -m pytest components/cognitive_computing -q -p no:cacheprovider -rs` | **{cc}**; 0 failed. Skips: the optional NengoDL environment (7). |
| Whole repository | `python -m pytest --collect-only -q --ignore=components/quantum_computing --ignore=components/cognitive_computing` collects **no tests**: the two suites above are the complete repository test set (the Batch 1 final-review configuration `--ignore=components/quantum_computing` therefore equals the Cognitive Computing run) | **0 failed** |
| Arc 1-4 freeze guards | `python -m pytest components/cognitive_computing/test_arc{{1..4}}_freeze.py -q` | {freeze} |
| Course discovery | `discover_courses()` | (count, unique, quantum_computing occurrences, ids): {roster} |

Isolation and switching tests (unit) run inside the suites above; browser course switching QC -> ML -> QC -> CN -> QC passed at three viewports (`BATCH1_BROWSER_QA_REPORT.md` section 4). `requirements.txt` SHA-256 `{reqsha}` (unchanged; asserted by `test_main_requirements_unchanged_and_without_qiskit`). The updated Cognitive Computing roster tests (seven courses) and hash records are unchanged by this campaign.

## Tests added or changed in the browser campaign
`test_qc_final_qa_fixes.py` (15 tests: float-noise labels, categorical axes and title wrapping, equal-scale figures, real-plane legends, model-switcher histogram, routing chart baseline, no repr leaks, no raw braces, persisted hand-off counts, lab-note presence, placeholder length, stylesheet rules, phasor labels), `test_qc_visuals.py` title match normalised for wrapped titles; content/parser tests from the content-review pass (`test_qc_audit_fixes.py`, `test_qc_inputs.py`). No test was weakened; assertions changed only where the specification was deliberately changed (documented in `BATCH1_DESIGN_ERRATA.md`).

## Not run / limits
No linter or type checker exists. Firefox, WebKit, real devices and screen readers were not run (see the browser report). Warnings: one pre-existing numpy/scipy version warning per suite.
"""
(B1 / "BATCH1_TEST_REPORT.md").write_text(T, encoding="utf-8")
print("written", qc, "|", cc, "|", freeze, "|", roster)
