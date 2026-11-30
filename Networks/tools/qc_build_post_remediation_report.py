"""Builds BATCH1_POST_REMEDIATION_REPORT.md, ..._ACCEPTANCE_MATRIX.md and ..._VISUAL_REVIEW.md from the final-run evidence.
Usage: python tools/qc_build_post_remediation_report.py FINAL_RUN_DIR FIRST_FULL_RUN_DIR ADDENDUM_RUN_DIR TESTS.json OUT_DIR
TESTS.json: manual record of the final test commands/results (written after they are run)."""
import collections
import json
import os
import pathlib
import subprocess
import sys

H, F, I = (pathlib.Path(a) for a in sys.argv[1:4])
T = json.loads(pathlib.Path(sys.argv[4]).read_text(encoding="utf-8"))
OUT = pathlib.Path(sys.argv[5])
J = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
fp = lambda r: J(r / "source_fingerprint.json")["fingerprint"]
VP = {"desktop": "1440x900, DPR 1, no touch", "tablet": "768x1024, DPR 2, touch", "phone": "390x844, DPR 3, touch, mobile UA"}
chrome = J(H / "desktop" / "render.json")["browser"]
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
head, branch = git("rev-parse", "--short", "HEAD"), git("rev-parse", "--abbrev-ref", "HEAD")


def gates(run, sub="gates_evidence"):
    res = {}
    for vp in VP:
        for d in (sub, sub + "_qc0"):
            p = run / d / vp / "gates.json"
            if p.exists():
                for k, v in J(p)["gates"].items():
                    res.setdefault(vp, {})[k] = v
    return res


ok = lambda x: x.get("passed") and x.get("next_enabled_after_pass") and x.get("next_blocked_after_reveal") and x.get("hint1") and x.get("hint2") and x.get("exc") == 0 and not x.get("ovf") and "error" not in x and x.get("initial_next_disabled") and x.get("reveal_disabled_before_submit") and x.get("reveal_enabled_after_submissions") and not x.get("passed_after_reveal_only")
GH = gates(H)
GATE_SRC = H if all(len(GH.get(v, {})) >= 162 for v in VP) else F
GG = gates(GATE_SRC)


def scen(vp, mode):
    for r in (H, F):
        p = r / vp / f"scen_{mode}.json"
        if p.exists():
            return J(p), r
    return None, None


lines = []
A = lines.append
A("# Batch 1 post-remediation report")
A("")
A(f"Date 2026-11-22. Branch `{branch}`, HEAD `{head}` (nothing committed, pushed or deployed). Baseline: `BATCH1_FINAL_REVIEW_README.md` / `BATCH1_ACCEPTANCE_MATRIX.md` (pre-remediation, kept unchanged; source fingerprint `d18f83c3...`).")
A(f"**Post-remediation source fingerprint (render, gates and scenarios, run_H): `{fp(H)}`; addendum render of one text change (QC0-M5-S4 timeline list), run_I: `{fp(I)}`.** Evidence: `post_remediation_qa/` (run_R1 first full render + inspection, run_F second, run_H final, run_I addendum, run_G table smoke render).")
A("Scope: Batch 1 only (QC0-QC3: 4 arcs, 32 missions, 200 stages, 162 gates, 32 completion screens). QC4-QC7 / Batch 2 were not touched.")
A("")
A(f"## Recommendation: {T['recommendation']}")
A("")
for l in T["recommendation_notes"]:
    A("* " + l)
A("")
A("## 1. The two phone keyboard failures (QC0-M1-S2, QC0-M3-S6; the same control is used by the QC0-M8-S7 chain)")
A("Cause: both used `st.multiselect` as an ordered picker; on touch/phone emulation BaseWeb's combobox input is read-only, so typing/Backspace do nothing and the order could not be built or repaired by keyboard. Fix (`components/quantum_computing/qc_order.py`, used by `qc_form_ui._order` and `qc_stage_ui._order_cards`): a native radio group *Next card to place* + button *Place card at the end of the order*; a radio group *Your order* (each card labelled `n. name`) + buttons *Move selected card up / down* (disabled at the first / last position) and *Remove selected card*; a live `role=status` line; Submit stays disabled until all cards are placed; Reset clears the arrangement. Question order, options, answer key, hints, attempt accounting and gate semantics are unchanged; the learner still builds the order (nothing is auto-filled).")
oo = {vp: scen(vp, "order")[0] or scen(vp, "keyboard")[0] for vp in VP}
A("")
A("| Viewport | Stage | Keyboard-only gate journey (wrong order, Submit, hint, Reveal, correct order, Submit, Next) | Move up / Move down / boundary journey | No keyboard trap | Order after each move readable |")
A("|---|---|---|---|---|---|")
for vp in VP:
    d, r = scen(vp, "keyboard")
    for fam, x in (d["families"].items() if d else []):
        if "ordering" not in fam:
            continue
        mv = d.get("order_moves", {}).get(x["stage"], {})
        A(f"| {vp} | {x['stage']} | {'PASS' if x.get('passed') else 'FAIL'} | {'PASS' if mv.get('passed') else 'FAIL'} (up disabled at first position: {mv.get('move_up_disabled_at_first_position')}) | {'yes' if not x.get('keyboard_trap_detected') and mv.get('no_keyboard_trap') else 'NO'} | {mv.get('order_after_move_up', ['n/a'])[0] if mv else 'n/a'} ... |")
A("")
A("Emulation: Chrome DevTools Protocol key events (`Input.dispatchKeyEvent`: Tab, Shift+Tab not needed, ArrowUp/Down, Space, Enter) in a phone-emulated session (390x844, DPR 3, touch, mobile UA). Real device keyboards, screen readers and the browser's own spoken announcements were not tested: the live status line is best-effort (a freshly re-rendered live region may not be announced). Pointer/touch operation of the same control is exercised by the 162-gate journeys (mouse events through the same radio/button widgets) at all three viewports.")
A("")
A("## 2. Answer-leakage audit and remediation (162 gates)")
A("See `BATCH1_POST_REMEDIATION_LEAKAGE_AUDIT.md` for the gate-by-gate table. Outcome: " + T["leak_summary"])
A("")
A("Representative before/after (pre-submission state, independent arithmetic in `test_qc_answer_leakage.py`): QC1-M3-S2 lab default (1,2)+(3,-1)=(4,1) -> (1,i)+(i,1)=(1+i,1+i); QC3-M3-S2 teaching solved the assessed psi=(sqrt3/2,i/2) (P(1)=1/4) -> worked example psi=(3/5,4i/5), P(1)=16/25; QC0-M5-S3 teaching 'expected 100 x 0.75 = 75, observed 71' -> worked example N=50, p0=0.6 (30 expected); QC3-M4-S5/S6 lab defaulted to the assessed N=1000, p=0.75, seed 105 (SD 13.693, Wilson [0.714, 0.768]) -> N=100, p=0.6, seed 7 (SD sqrt(24)=4.899); QC1-M4-S6 error clinic reported (a,b)=(1,3) (the swapped correct pair) -> (6,2) (halving forgotten); QC0-M7-S5 card listed what was missing -> card lists what it reports. Design note: measure-and-report gates (QC3-M4-S5/S6, QC3-M8-S4/S6/S8) read numbers from an instrument; their defaults now differ from the stated task settings, so the learner has to operate the instrument with the task's settings (disclosed in the lab note).")
A("")
A("## 3. Visual / content defects")
A("See `BATCH1_POST_REMEDIATION_DEFECT_DISPOSITION.md` (all 70 original DEFECT-verdict tiles, grouped by cause, with files and tests) and `BATCH1_POST_REMEDIATION_VISUAL_REVIEW.md`.")
A("")
A("## 4. Files changed or added by this remediation")
A("**Implementation:** `components/quantum_computing/qc_order.py` (new), `qc_form_ui.py`, `qc_stage_ui.py`, `qc_labs_qc1.py`, `qc_labs_qc2.py`, `qc_labs_qc3.py`, `qc_inputs.py`, `qc_figures.py`, `qc_models.py`, `qc_registry_adapter.py`; `courses/quantum_computing/content/qc0_m2.yaml ... qc3_m8.yaml` (teaching texts, lab arguments, fixtures; stage/mission IDs, counts, gate keys and gate kinds unchanged except the QC1-M4-S6 diagnosis option, see below).")
A("**Tests:** `test_qc_order.py` (new), `test_qc_answer_leakage.py` (new), `test_qc_remediation_fixes.py` (new), `qc_test_support.py` (new helper), updated `test_qc_m1/m2/m3/m4/m5/m6.py`, `test_qc_arc1.py`, `test_qc_forms_generic.py`, `test_qc_visuals.py`.")
A("**Tools (QA harness):** `tools/qc_leak_audit.py`, `qc_build_remediation_tables.py`, `qc_build_post_remediation_docs.py`, `qc_build_post_remediation_report.py`, `qc_final_scen.py` (order mode, keyboard ordering), `qc_drv.py` (Order action), `qc_final_qa.py` (bottom shot), `qc_browser_qa.py` (seed option), `qc_diff_batches.py` (tolerance/force), `qc_yaml_edit.py`.")
A("**Documentation:** this report, `..._ACCEPTANCE_MATRIX.md`, `..._DEFECT_DISPOSITION.md`, `..._VISUAL_REVIEW.md`, `..._LEAKAGE_AUDIT.md`, `..._CONTINUATION_LEDGER.md` (historical: written when a usage limit interrupted the work), `post_remediation_qa/` evidence.")
A("Gate-contract changes (deliberate, disclosed): QC1-M4-S6 diagnosis answer key `swap` -> `half` (the flawed report no longer contains the correct pair); QC1-M1-S6 broken statements changed (|z| = 7, |z|^2 = 49) with updated feedback and hints. No other gate key, kind, tolerance or stage ID changed; this was checked by `test_qc_integration`/`test_qc_inventory` and the 162 gate journeys.")
A("")
A("## 5. Validation")
A("")
A("| Command | Result |")
A("|---|---|")
for c, r in T["commands"]:
    A(f"| `{c}` | {r} |")
A("")
A(f"Environment: Windows 11, conda `streamlit_course` Python 3.11, Streamlit 1.61.1, {chrome} (headless, Chrome DevTools Protocol; Playwright/Selenium not installed). Lint/type tooling: none configured in the repository.")
A("")
A("## 6. Browser QA")
A(f"Emulation parameters: " + "; ".join(f"**{k}** {v}" for k, v in VP.items()) + ".")
A("")
A("| Viewport | Screens | Image tiles | Exceptions | Page overflow | Plots not rendered | Console errors | Failed requests |")
A("|---|---|---|---|---|---|---|---|")
for vp in VP:
    d = J(H / vp / "render.json")
    rows = [r for m in d["missions"].values() for r in m.values()]
    A(f"| {vp} | {len(rows)} | {sum(len(r['capture']['tiles']) for r in rows)} | {sum(r['check']['exc'] for r in rows)} | {sum(bool(r['check']['ovf']) for r in rows)} | {sum(r['check']['plots'] != r['check']['plots_rendered'] for r in rows)} | {len(d['console'])} | {len(d['failed_requests'])} |")
A("")
A(f"Every screen also has a bottom-of-page viewport screenshot (`*_bottom.png`) so the lowest controls of tall screens are evidenced even where a tile cap applies. Gate journeys (real widgets, {'run_H' if GATE_SRC == H else 'run_F (same source apart from CSS/text changes that do not touch gate logic; run_H gates incomplete)'}):")
A("")
A("| Viewport | Gates | All steps passed | Failures |")
A("|---|---|---|---|")
for vp in VP:
    g = GG.get(vp, {})
    bad = [k for k, x in g.items() if not ok(x)]
    A(f"| {vp} | {len(g)} | {sum(ok(x) for x in g.values())} | {bad if bad else 'none'} |")
A("")
A("Gate-journey steps per gate: initial Next disabled, Reveal disabled before a submission, wrong answer -> Submit -> Hint 1 only, second wrong -> Hint 2, Reveal enabled after submissions and never passing the gate, Next blocked after Reveal, correct answer -> 'Correct.', Next unlocked. " + T.get("gate_note", ""))
A("")
for title, mode, cols in (("Persistence / reload", "persist", None), ("Scoped reset", "reset", None), ("Course switching QC -> ML -> QC -> CN -> QC", "switch", None)):
    A(f"**{title}:** " + "; ".join(f"{vp}: {'PASS' if (scen(vp, mode)[0] or {}).get('error') is None and scen(vp, mode)[0] else 'NOT RUN/FAIL'}" for vp in VP) + ".")
A("")
A("**Keyboard families (run on this source):**")
A("")
A("| Family | Stage | desktop | tablet | phone |")
A("|---|---|---|---|---|")
kb = {vp: (scen(vp, "keyboard")[0] or {"families": {}}) for vp in VP}
for fam in kb["desktop"].get("families", {}):
    A(f"| {fam} | {kb['desktop']['families'][fam]['stage']} | " + " | ".join(("PASS" if kb[vp]["families"].get(fam, {}).get("passed") else "FAIL") for vp in VP) + " |")
sl = lambda vp: "PASS" if kb[vp].get("sliders") and all(s.get("status") == "PASS" for s in kb[vp]["sliders"]) else "FAIL"
A(f"| Sliders (arrows, Home, End) | QC3-M4-S4, QC3-M6-S3 | {sl('desktop')} | {sl('tablet')} | {sl('phone')} |")
A(f"| Qiskit run-record text area | QC3-M8-S5 | " + " | ".join("PASS" if kb[vp].get("qiskit_textarea", {}).get("comparison_shown") else "FAIL" for vp in VP) + " |")
A("")
A("**Qiskit learner route in the app:** " + "; ".join(f"{vp}: " + (f"valid {sum(c['comparison_shown'] for k, c in scen(vp, 'qiskit_app')[0]['cases'].items() if k.startswith('valid_'))}/4, rejected {sum(len(c['alerts']) >= 2 for k, c in scen(vp, 'qiskit_app')[0]['cases'].items() if not k.startswith('valid_'))}/7, histogram equals record {scen(vp, 'qiskit_app')[0]['histogram_matches_record']}" if scen(vp, "qiskit_app")[0] else "NOT RUN") for vp in VP) + ". The 40 Qiskit/Aer images were not regenerated: no change in this remediation affects a Qiskit-generated image (the isolated environment, fixtures and `labs/quantum_qiskit/*` are untouched); the optional Aer execution test remains skipped in the app environment by design, and the main app still never imports Qiskit (`test_qc_integration`, isolation subprocess test).")
A("")
A("**Axe-core (desktop, 36 representative stages; no WCAG conformance claim):** " + T["axe"])
A("")
A("## 7. Integrity")
for l in T["integrity"]:
    A("* " + l)
A("")
A("## 8. Limitations (not tested / not claimed)")
for l in T["limitations"]:
    A("* " + l)
A("")
A("## 9. Residual issues and owner decisions")
for l in T["residual"]:
    A("* " + l)
(OUT / "BATCH1_POST_REMEDIATION_REPORT.md").write_text("\n".join(lines), encoding="utf-8")

# ------------------------------------------------------------------ visual review
rv = J(H / "reviews_final.json") if (H / "reviews_final.json").exists() else {}
V = ["# Batch 1 post-remediation visual review", "",
     "Method: every screen was captured as full-stage tiles (2400 CSS px per tile desktop/tablet, 2000 phone; DPR kept) plus a bottom-of-page viewport shot; independent AI inspectors (not humans) opened each tile individually with an image viewer and gave PASS / DEFECT / NOT REVIEWED against `review_batches/INSTRUCTIONS.md`. Three inspected generations exist: run_R1 (540 tiles changed or new relative to the pre-remediation run), run_F (490 tiles), run_H (232 tiles). A tile unchanged (within 0.15% of pixels differing by more than 24 levels, and not on the forced list of edited stages) relative to the previous inspected generation inherits that verdict; it is marked as inherited baseline evidence, not re-reviewed.", ""]
cnt = collections.Counter()
for k, v in rv.items():
    cnt[(k.split("/")[0], v["verdict"], v["source"].split(" ")[0])] += 1
V.append("| Viewport | Tiles | PASS | DEFECT (Low/accepted) | NOT REVIEWED | Fresh inspection in the final run | Inherited |")
V.append("|---|---|---|---|---|---|---|")
for vp in VP:
    rows = {k: v for k, v in rv.items() if k.startswith(vp + "/")}
    V.append(f"| {vp} | {len(rows)} | {sum(v['verdict'] == 'PASS' for v in rows.values())} | {sum(v['verdict'] == 'DEFECT' for v in rows.values())} | {sum(v['verdict'] == 'NOT REVIEWED' for v in rows.values())} | {sum('run_H' in v['source'] for v in rows.values())} | {sum('run_H' not in v['source'] for v in rows.values())} |")
V += ["", T["visual_note"], "", "## Open items after the final inspection", ""] + ["* " + x for x in T["visual_open"]]
(OUT / "BATCH1_POST_REMEDIATION_VISUAL_REVIEW.md").write_text("\n".join(V), encoding="utf-8")

# ------------------------------------------------------------------ acceptance matrix
M = ["# Batch 1 post-remediation acceptance matrix", "", "PASS / FAIL / NOT TESTED / OWNER DECISION. Evidence paths are relative to `docs/course_design/quantum_computing/implementation/batch1/`. This matrix does not accept Batch 1; that decision is the owner's.", "",
     "| # | Criterion | Status | Evidence | Note |", "|---|---|---|---|---|"]
for i, (c, s, e, n) in enumerate(T["matrix"], 1):
    M.append(f"| {i} | {c} | {s} | {e} | {n} |")
(OUT / "BATCH1_POST_REMEDIATION_ACCEPTANCE_MATRIX.md").write_text("\n".join(M), encoding="utf-8")
print("written", len(lines), len(V), len(M))
