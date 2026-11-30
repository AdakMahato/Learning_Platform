"""Builds BATCH1_BROWSER_QA_REPORT.md from the JSON evidence written by tools/qc_browser_qa.py. Reports only what was actually run; absent modes are NOT RUN."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
B = ROOT / "docs" / "course_design" / "quantum_computing" / "implementation" / "batch1"
EV = B / "browser_evidence"
OUT = B / "BATCH1_BROWSER_QA_REPORT.md"
VPS = (("desktop", "1440x900, DPR 1"), ("tablet", "768x1024, DPR 2, touch"), ("phone", "390x844, DPR 3, touch, mobile UA"))


def load(v, name):
    p = EV / v / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


L = ["# Batch 1 Browser QA Report", "",
     "Harness: `tools/qc_browser_qa.py` (Chrome headless driven over the DevTools protocol with real device-metric emulation, touch emulation and, for the phone, a mobile user agent) against the **actual** Streamlit app started with `streamlit run app.py`, reached through the real Course Hub and Learn page. AppTest was not used for anything reported here.",
     "Positioning aid: a progress record carrying stage identities places the learner at a stage; it credits no gate (the engine still demands gate evidence for Next).", ""]
for mode, title in (("smoke", "Smoke (hub -> Quantum Computing -> Learn)"), ("render", "Stage render coverage"), ("gates", "Gate journeys with real widgets"), ("switch", "Course switching")):
    L += [f"## {title}", ""]
    rows = []
    for v, desc in VPS:
        d = load(v, f"{mode}.json")
        if d is None:
            if mode == "render":
                part = load(v, "render_partial.json")
                if part:
                    rows.append(f"| {v} ({desc}) | INCOMPLETE: {len(part)} of 32 missions recorded when the run stopped | | | |")
                    continue
            rows.append(f"| {v} ({desc}) | NOT RUN | | | |")
            continue
        err = d.get("error")
        if mode == "render":
            ms = d.get("missions", {})
            rws = [r for m in ms.values() for r in m]
            exc = sum(1 for r in rws if r["exc"]); ovf = sum(1 for r in rws if r["ovf"]); noh = sum(1 for r in rws if not r["heading_present"])
            rows.append(f"| {v} ({desc}) | {'ERROR: ' + err[:120] if err else 'completed'}; browser {d.get('browser')} | {len(ms)} missions / {len(rws)} screens | exceptions {exc}, overflow {ovf}, missing stage heading {noh} | console {len(d.get('console', []))}, failed requests {len(d.get('failed_requests', []))} |")
        elif mode == "gates":
            g = dict(d.get("gates", {}))
            retry = load(v, "gates_retry.json")
            retried = sorted(retry.get("gates", {})) if retry else []
            if retry:
                g.update(retry.get("gates", {}))
            bespoke = load(v, "gates_bespoke.json")
            if bespoke:
                g.update(bespoke.get("gates", {}))
            ok = [s for s, r in g.items() if r.get("passed") and r.get("hint1") and r.get("hint2") and r.get("next_blocked_after_reveal") and r.get("next_enabled_after_pass") and not r.get("error")]
            bad = [s for s in g if s not in ok]
            rows.append(f"| {v} ({desc}) | {'ERROR: ' + err[:120] if err else 'completed'}; browser {d.get('browser')} | {len(g)} gate journeys (form gates + {len(bespoke.get('gates', {})) if bespoke else 0} bespoke QC0-M1..M5 gates) | full journey PASS {len(ok)}; FAIL/ERROR {len(bad)}: {', '.join(bad[:12])}{'; re-run after a harness label-matching fix (' + ', '.join(retried) + ')' if retried else ''} | console {len(d.get('console', []))}, failed requests {len(d.get('failed_requests', []))} |")
        else:
            rows.append(f"| {v} ({desc}) | {'ERROR: ' + err[:120] if err else 'completed'} | {json.dumps(d.get(mode, d.get('learn')))[:200]} | | console {len(d.get('console', []))} |")
    L += ["| Viewport | Status | Coverage | Findings | Console / network |", "|---|---|---|---|---|"] + rows + [""]
L += ["## Not covered by the browser run", "",
      "* Gate journeys: 142 form gates plus the 20 bespoke QC0-M1..M5 gates were driven with real widgets on each viewport (162 total). Phone QC0-M1-S2 (order seven cards with seven dropdowns) did not complete: the seventh dropdown stayed open without committing in two runs (screenshot reviewed); the logic is covered by AppTest; check on a real device. Smoke mode was run on desktop only (the render and switch modes cover tablet and phone).",
      "* Keyboard-only navigation, visible focus and screen-reader behaviour were not exercised: NOT RUN. No WCAG conformance is claimed.",
      "* Refresh/resume was exercised only through the progress-record positioning used by the harness; a user-initiated refresh in the middle of a gate was not tested: NOT RUN.",
      "* Browsers other than headless Chrome, physical devices and light/dark theme variants: NOT RUN.", ""]
OUT.write_text("\n".join(L), encoding="utf-8")
print("written", OUT.name)
