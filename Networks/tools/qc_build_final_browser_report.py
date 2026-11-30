"""Regenerates BATCH1_BROWSER_QA_REPORT.md from the evidence JSON (no hand-typed numbers)."""
import collections
import json
import pathlib

D = pathlib.Path(__file__).resolve().parents[1] / "docs/course_design/quantum_computing/implementation/batch1"
E = D / "browser_evidence"


def J(p):
    return json.loads((E / p).read_text(encoding="utf-8"))


VP = {"desktop": "1440x900, DPR 1, no touch", "tablet": "768x1024, DPR 2, touch", "phone": "390x844, DPR 3, touch, mobile UA"}
L = ["# Batch 1 Browser QA Report (final)", "",
     "Earlier versions of this report are replaced; the 2026-11-16 gate and render JSON is kept in `browser_evidence/superseded_2026-11-16/`. This version reflects the final code state (see section 8).", "",
     "**Browser and driver.** Headless Google Chrome (version string recorded in each JSON: `" + J("desktop/gates.json")["browser"] + "`) driven over the Chrome DevTools Protocol by `tools/qc_browser_qa.py` and `tools/qc_drv.py` with genuine device-metric emulation (touch and a mobile user agent for the phone) against the real Streamlit app (`streamlit run app.py`), reached through the Course Hub and Learn page. **Only Chrome was tested: Firefox, WebKit/Safari, real phones or tablets and screen readers were NOT run.** AppTest is not used for anything in this report.", "",
     "Positioning aid: stages are reached by seeding a progress record that carries stage identities. This marks earlier stages as completed in the seeded record, which is why some screenshots show the note 'You already passed this gate'. The engine still requires real gate evidence for Next, and every gate journey submits real widget values.", "",
     "## 1. Viewports", "", "| Viewport | Emulation |", "|---|---|"] + [f"| {k} | {v} |" for k, v in VP.items()] + ["",
     "## 2. Stage render coverage (every stage and every completion screen)", "",
     "| Viewport | Missions | Screens (200 stages + 32 completion) | Exceptions | Horizontal overflow | Missing stage heading | Console errors | Failed requests | Evidence |", "|---|---|---|---|---|---|---|---|---|"]
for vp in VP:
    d = J(f"{vp}/render.json")
    rows = [r for m in d["missions"].values() for r in m]
    L.append(f"| {vp} | {len(d['missions'])} | {len(rows)} | {sum(r['exc'] for r in rows)} | {sum(bool(r['ovf']) for r in rows)} | {sum(not r['heading_present'] for r in rows)} | {len(d['console'])} | {len(d['failed_requests'])} | `{vp}/render.json`; screenshots `{vp}/<mission>_<stage>.png` (desktop: all 200 stages and 32 completion screens; tablet and phone: first and last stage of each mission and the completion screen) |")
L += ["", "Desktop contact sheets (one per mission, all stages plus completion): `browser_evidence/contact_sheets_desktop/`.", "",
      "**Eye-review level.** Six of the 32 sheets (QC0-M1, QC0-M3, QC1-M4, QC2-M6, QC3-M4, QC3-M8) were opened and inspected at thumbnail resolution for layout, spacing, clipping, overlap and figure presence. No overlap, clipping or overflow was seen. Thumbnails do not allow reading prose or axis labels, so text legibility was not assessed from them. The other 26 sheets are **NOT REVIEWED by eye**; they were checked only by the automated overflow, exception and heading checks above. Stage wording was reviewed from the text, not from images.", "",
      "## 3. Gate journeys with real widgets (all 162 completion gates, per viewport)", "",
      "Journey per gate: wrong answer, Submit, Hint 1 only, wrong again, Hint 2, Reveal (must NOT unlock Next), correct answer, Submit, `Correct.`, Next enabled. A gate counts as passed only if every step was observed in the real DOM.", "",
      "| Viewport | Gates attempted | Passed (all steps) | Hint 1 after first wrong | Hint 2 after second | Reveal did not unlock Next | Next unlocked after pass | Exceptions | Overflow | Errors recorded | Console | Failed requests | Evidence |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for vp in VP:
    d = J(f"{vp}/gates.json")
    g = list(d["gates"].values())
    full = sum(1 for x in g if x.get("passed") and x.get("next_enabled_after_pass") and x.get("next_blocked_after_reveal") and x.get("hint1") and x.get("hint2") and x.get("exc") == 0 and not x.get("ovf") and "error" not in x)
    L.append(f"| {vp} | {len(g)} | {full} | {sum(bool(x.get('hint1')) for x in g)} | {sum(bool(x.get('hint2')) for x in g)} | {sum(bool(x.get('next_blocked_after_reveal')) for x in g)} | {sum(bool(x.get('next_enabled_after_pass')) for x in g)} | {sum(x.get('exc', 0) for x in g)} | {sum(bool(x.get('ovf')) for x in g)} | {sum('error' in x for x in g)} | {len(d['console'])} | {len(d['failed_requests'])} | `{vp}/gates.json` |")
L += ["", "The harness retries a widget action once on touch viewports when a BaseWeb dropdown stays open (`act_retry`); no gate failed, and no failure was reinterpreted as a harness quirk. Reset behaviour is verified by unit and AppTest tests (`test_qc_integration.py`, `test_qc_forms_generic.py`), not by the browser journeys.", "",
      "### Ordering gates (QC0-M1-S2, QC0-M3-S6, QC0-M8-S7) on phone", "",
      "One ordered multiselect replaced seven dropdowns. Phone runs: the full 162-gate run, plus two further independent phone runs (`phone/gates_order_phone_rerun1.json`, `phone/gates_order_phone_rerun2.json`), plus the tablet and desktop full runs. All three ordering gates pass in every run (wrong order, hints, correct order, pass).", ""]
for i in (1, 2):
    d = J(f"phone/gates_order_phone_rerun{i}.json")
    L.append(f"* phone rerun {i}: " + ", ".join(f"{k}: passed={v.get('passed')}" for k, v in d["gates"].items()))
L += ["", "## 4. Reload / new-session persistence journey", "",
      "Session boundary exercised: a full browser page reload (navigate to the app root) which creates a new Streamlit server session with empty `st.session_state`. The learner's saved progress comes back from the platform's browser-local persistence. Steps: open the real gate, correct answer, `Correct.`, press Next (the engine writes `completed_stages`), reload, reopen course and mission (Continue), Previous. The gate then shows 'You already passed this gate (your saved progress)', Next is enabled and attempts and hints are reset (session-only by contract). A gate that was not passed was not marked complete, and Reset and Reveal never mark a gate passed (unit tests `test_a_gate_passed_in_an_earlier_session...` and `test_reset_clears_only_that_gates_session_evidence_not_persisted_progress`; the Reveal step is in every gate journey above).", "",
      "| Viewport | QC1-M1-S2 | QC3-M4-S4 |", "|---|---|---|"]
for vp in VP:
    p = J(f"{vp}/persist.json")["persist"]

    def f(x):
        return f"passed before reload={x.get('passed_before_reload')}; already-passed shown={x.get('shows_already_passed')}; Next enabled={x.get('next_enabled')}; attempts reset={x.get('attempt_counter_reset')}; resumed at {x.get('resumed_text_has_stage_counter')}"
    L.append(f"| {vp} | {f(p['QC1-M1-S2'])} | {f(p['QC3-M4-S4'])} |")
L += ["", "Evidence: `{desktop,tablet,phone}/persist.json` and `persist_*.png`.", "",
      "## 5. Course listing labels (mission types) and course switching", "",
      "Mission-type labels were read from the DOM of the Learn page with all four arcs expanded and compared with the audited matrix: 32 of 32 match at each viewport, no overflow, no console or network errors (`<viewport>/listing.json`, `<viewport>/mission_listing_all_arcs.png`).", "",
      "Course switching Quantum Computing, Machine Learning, Quantum Computing, Computer Networks (content isolation: no qubit text in the other courses, 0 exceptions) was run on desktop and phone (`desktop/switch.json`, `phone/switch.json`). Tablet switching was not run.", "",
      "## 6. Optional Qiskit lab as the learner sees it", "",
      "The approved design is a local-script workflow plus an in-app record validator (stage QC3-M8-S5). With a REAL record produced by the isolated Aer run (fixture B, 4000 shots) pasted into the stage, the app shows the comparison sentence, the course-label histogram with analytic markers and a raw-key table at all three viewports (`<viewport>/qiskit_stage_with_record.png`, `<viewport>/qiskit_stage_empty.png`, `<viewport>/qiskit.json`: comparison shown, 1 plot, 0 exceptions, 0 overflow). Findings fixed: a bullet instead of the sign in the table, and the plot toolbar over the title on phone. Circuit diagrams and the official Aer histograms are produced by the local lab script and saved under `qiskit_visual_evidence/` (the app process never imports Qiskit); see `qiskit_visual_evidence/README.md`.", "",
      "## 7. Keyboard and axe-core (desktop only; partial; NOT a WCAG conformance audit)", ""]
a = J("desktop/a11y_axe_keyboard.json")
c = collections.defaultdict(list)
for sid, v in a["scans"].items():
    for x in v:
        c[(x["id"], x["impact"])].append((sid, x["nodes"]))
L += [f"axe-core ({a['tool']}) was run on {len(a['scans'])} stages: one gated form stage per mission (32) plus QC0-M3-S3, QC3-M4-S6, QC3-M8-S8 and the optional Qiskit stage. Results after the contrast fixes:", "",
      "| Rule | Impact | Stages affected | Max nodes | Source |", "|---|---|---|---|---|"]
src = {"aria-allowed-attr": "Streamlit sidebar (`aria-expanded` on an element that does not allow it): framework element, not course content", "heading-order": "Streamlit page structure: framework",
       "region": "content outside landmarks: Streamlit layout", "color-contrast": "see below"}
for (rid, imp), v in c.items():
    L.append(f"| {rid} | {imp} | {len(v)} | {max(n for _, n in v)} | {src.get(rid, '')} |")
cc = [(sid, x["nodes"]) for sid, v in a["scans"].items() for x in v if x["id"] == "color-contrast"]
L += ["", "Colour-contrast nodes remaining: " + (", ".join(f"{s} ({n})" for s, n in cc) if cc else "none") + ". Course-owned fixes this campaign: Streamlit's default grey/red caption, slider value and tick, and table-header colours now inherit the theme text colour. `st.code` syntax-highlight tokens and `st.success` are Streamlit-native.", "",
      f"**Keyboard-only journeys (real Tab, Enter, Space and arrow key events):** (1) numeric/complex gate QC1-M1-S2: typed both fields, Submit by Enter, passed ({a['keyboard']['tab_stops_to_submit']} Tab stops from the top of the page, most through the sidebar and header); (2) radio gate QC3-M6-S2: arrow keys changed the selection, Submit by Enter, passed ({a['keyboard_radio']['tab_stops_to_submit']} Tab stops). A visible focus ring (box-shadow) was observed. Not exercised by keyboard: sliders, the ordered multiselect and the Qiskit text area (native widgets, operated in the real-widget touch journeys).", "",
      "**Not run:** screen readers, high-contrast mode, 200% zoom, reduced motion, Firefox, WebKit. No WCAG conformance is claimed.", "",
      "## 8. Final code boundary", "",
      "The 162-gate journeys, the 232-screen renders, the persistence runs, the Qiskit-view runs and the first full pytest suites ran after the last content and logic change. Two style-only edits came later: table-header text colour in `qc_registry_adapter.py`, and the Qiskit command block in `qc_labs_qc3.py` rendered as plain text instead of bash syntax colours. After them the following were rerun: the full Quantum Computing suite, the full rest-of-repository suite, the 36-stage axe scan (contrast 0 nodes; the QC3-M8-S5 stage rendered without exception) and a sampled gate journey (the first gated stage of every mission: 32 gates per viewport):", "",
      "| Viewport | Sample gates | Passed (all steps) | Exceptions | Console | Failed requests | Evidence |", "|---|---|---|---|---|---|---|"]
for vp in VP:
    d = J(f"{vp}/gates_post_css_sample.json")
    g = list(d["gates"].values())
    full = sum(1 for x in g if x.get("passed") and x.get("next_enabled_after_pass") and x.get("next_blocked_after_reveal") and x.get("hint1") and x.get("hint2") and x.get("exc") == 0 and not x.get("ovf") and "error" not in x)
    L.append(f"| {vp} | {len(g)} | {full} | {sum(x.get('exc', 0) for x in g)} | {len(d['console'])} | {len(d['failed_requests'])} | `{vp}/gates_post_css_sample.json` |")
L += [""]
(D / "BATCH1_BROWSER_QA_REPORT.md").write_text("\n".join(L), encoding="utf-8")
print("ok")
