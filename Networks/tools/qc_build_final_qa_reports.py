"""Builds BATCH1_BROWSER_QA_REPORT.md, BATCH1_VISUAL_SCREEN_INSPECTION.md and BATCH1_QISKIT_VISUAL_INSPECTION.md from the final-run evidence (run C = final source fingerprint, run B = earlier inspected run, run D = 3-stage addendum)."""
import collections
import json
import pathlib
import re

HOME = pathlib.Path.home() / "qclogs"
ROOT = pathlib.Path(__file__).resolve().parents[1]
B1 = ROOT / "docs/course_design/quantum_computing/implementation/batch1"
RC = ROOT / (HOME / "current_run_C.txt").read_text().strip()
RB = ROOT / (HOME / "current_run_B.txt").read_text().strip()
RD = ROOT / (HOME / "current_run_D.txt").read_text().strip()
FP = lambda r: json.loads((r / "source_fingerprint.json").read_text(encoding="utf-8"))["fingerprint"]
VP = {"desktop": "1440x900, DPR 1, pointer/keyboard", "tablet": "768x1024, DPR 2, touch", "phone": "390x844, DPR 3, touch, mobile UA"}
J = lambda p: json.loads(p.read_text(encoding="utf-8"))
fpC, fpB, fpD = FP(RC)[:12], FP(RB)[:12], FP(RD)[:12]
chrome = J(RC / "desktop" / "render.json")["browser"]
rel = lambda p: p.relative_to(B1).as_posix()

# ---------------------------------------------------------------- per-screen inspection
rev = J(RC / "reviews_final.json")
L = ["# Batch 1 Visual Screen Inspection (every screen, every viewport)", "",
     f"Final source fingerprint (run C): `{fpC}`. Method: every screen was captured as a full-stage tall image at the real viewport and DPR, split into tiles of at most 2400 CSS px (desktop, tablet) or 2000 CSS px (phone) so that each tile can be opened at full resolution; independent AI inspectors (fresh context each, same model family as the implementer, **not human reviewers**) opened EVERY tile individually with an image viewer and recorded PASS / DEFECT / NOT REVIEWED against the checklist in `review_batches/INSTRUCTIONS.md` (layout, clipping, formulas and glyphs, chart titles/axes/legends/equal scales/register labels, numeric twin agreement, controls, colour-independence, prompt/lab/chart consistency).",
     "",
     "**Two inspected runs.** Run B (`" + fpB + "`) was inspected tile by tile for all three viewports (933 tiles). It found the defects fixed afterwards (toolbar over titles, clipped tables, fractional ticks, overprinting phasor labels, repr leaks and others). Run C (`" + fpC + "`, the final code) was then captured again; each run-C tile was compared pixel-wise with run B: **tiles that changed or had not been inspected were inspected again individually in run C (521 tiles); tiles that are pixel-identical to a run-B tile (411) inherit that tile's individual run-B inspection** (the pixels are the same, so the inspection still describes them). A later 3-stage addendum (run D, `" + fpD + "`: QC1-M3-S4, QC1-M5-S3, QC1-M5-S6 after lab-text corrections) was inspected individually on desktop only (3 tiles); the same three stages on tablet and phone were captured but NOT individually inspected, and keep their run-C layout verdicts.", ""]
tot = collections.Counter()
for vp in VP:
    c = collections.Counter(v["verdict"] for k, v in rev.items() if k.startswith(vp + "/"))
    src = collections.Counter(v["source"] for k, v in rev.items() if k.startswith(vp + "/"))
    n = sum(c.values())
    tot.update(c)
    L.append(f"* **{vp} ({VP[vp]}):** {n} tiles = 232 stage/completion screens; PASS {c['PASS']}, DEFECT {c['DEFECT']}, NOT REVIEWED {c.get('NOT REVIEWED', 0)}; {src['run_C inspection']} inspected in run C, {src['inherited from run_B (pixel-identical)']} inherited from run B.")
L += ["", f"Totals across viewports: PASS {tot['PASS']}, DEFECT {tot['DEFECT']}, NOT REVIEWED {tot.get('NOT REVIEWED', 0)} (of {sum(tot.values())} tiles).", "",
      "**Coverage limits (honest).** (1) Verdicts are by AI inspectors; no human looked at every image. (2) A few very tall screens exceed the tile height and the lowest controls (Submit/Next) were not in any tile (inspectors reported this for QC3-M8-S6, QC3-M8-S8, QC2-M8-S5, QC2-M8-S7, QC0-M2-S4, QC0-M3-S3 on tablet and QC1-M4-S2); those controls are exercised by the 486 real-widget gate journeys instead. (3) Many tiles show the left sidebar icon column slightly clipped; every inspector classed it as a capture artefact of the viewport-resize used to take tall captures (the same pages are clean in the live-viewport screenshots) and it was not counted. (4) Several screens show the note 'You already passed this gate' or hand-off counts like '0 of N' because the harness seeds progress to position the learner; the hand-off table now reads persisted progress (fixed) but a seeded run still shows only what was seeded. (5) A DEFECT verdict is kept for Low items that were left open (listed below), so the DEFECT counts are not zero.", "",
      "## Defects found and fixed during this campaign (from run-A/B inspection)",
      "Chart toolbar overprinting titles on tablet/phone (toolbar removed, titles wrapped); tables clipped on narrow screens (horizontal scroll, wrapped cells); fractional ticks -0.5/0.5/1.5 on two-outcome charts (categorical axes); non-equal plot scale on small-amplitude phasor figures (plot area shrunk instead of axis stretched); overprinting/clipped in-plot phasor labels (legend entries instead); QC0-M2-S4 chart missing; QC0-M6-S3 empty-looking chart; Python list/tuple text in lab output; raw `e^{...}` text; hand-off tables showing `0 of N` after reload; real-plane legends showing complex numbers; lab sqrt text missing its argument; QC1-M5-S6 lab defaulting to a vector that confirmed the learner's wrong claim; authoring note 'Conceptual classification; no gate initially.' shown to learners; placeholder text clipped on narrow fields; long Qiskit command clipped; legend overlapping the axis title on the angle curve.", "",
      "## Defects left OPEN (Low or design-level; each appears as a DEFECT verdict on its tile)",
      "* **Answer values visible before the learner answers** on many assessed gates (lab default equals the graded instance; QC1-M3/M4/M5/M6/M7, QC2-M3/M4/M6/M7/M8, QC3-M3/M4 and others): a content/design decision, not a rendering fault; documented as the transcription-leak pattern.",
      "* **Lab example differs from the task** (for example QC1-M7-S6, QC2-M4-S3/S4/S6, QC2-M5-S6, QC3-M3-S6, QC3-M7-S5, QC3-M8-S7 fixture selector): mitigated by a visible note under every assessed-gate lab ('The lab above is for exploring...'), not removed.",
      "* ASCII notation (`<u|v>`, `sqrt`, `P^dagger`) instead of typeset mathematics (course-wide choice); duplicated explanatory sentences on a few stages (QC0-M6-S2/S6, QC1-M3-S5 fixed, QC2-M6-S6); real/imaginary entry pairs without placeholder text; zero-based versus one-based entry indices in QC1-M8-S5 and QC2-M8-S5 (stated in the prompt for QC2); crowded four-control rows on tablet in QC0-M4; budget-meter legend order reversed against the stack (QC0-M3-S3); QC3-M1-S1 shows two similar radio questions with one pre-selected.", "",
      "## Per-tile record", "", "Every tile with its verdict and note is in `reviews_final.json` (run C) and the verbatim inspector reports in `review_batches/*_result.md` of run B and run C. Verdict counts per mission:", "",
      "| Mission | desktop PASS/DEFECT | tablet PASS/DEFECT | phone PASS/DEFECT |", "|---|---|---|---|"]
for a in range(4):
    for m in range(1, 9):
        mid = f"QC{a}-M{m}"
        cells = []
        for vp in VP:
            c = collections.Counter(v["verdict"] for k, v in rev.items() if k.startswith(vp + "/") and f"/{mid}_" in k)
            cells.append(f"{c['PASS']}/{c['DEFECT']}")
        L.append(f"| {mid} | " + " | ".join(cells) + " |")
(B1 / "BATCH1_VISUAL_SCREEN_INSPECTION.md").write_text("\n".join(L), encoding="utf-8")

# ---------------------------------------------------------------- Qiskit
q = RC / "qiskit"
idx = J(q / "index.json")
meta = idx["metadata"]
insp = (HOME / "review" / "qiskit_image_inspection.md").read_text(encoding="utf-8")
rows = [l for l in insp.splitlines() if l.startswith("| ") and ".png" in l]
nP = sum(1 for l in rows if l.rstrip().endswith("| PASS |"))
Q = ["# Batch 1 Qiskit / Aer Visual Inspection", "",
     f"Run: `{rel(q)}` (generated with `labs/quantum_qiskit/make_visual_evidence.py <dir> --shots 4000 --seed 7` in the isolated environment `C:\\Users\\Manish Joshi\\qlab`). Versions: Python 3.11.15 (venv), qiskit {meta['qiskit_version']}, qiskit-aer {meta['aer_version']}, matplotlib {meta['matplotlib_version']}, numpy {meta['numpy_version']}; backend `{meta['backend']}`, simulator method `{meta['simulator_method']}`; local simulation only (no account, token, cloud backend or QPU). `requirements.txt` of the app is untouched. Seeds: simulator {meta['simulator_seed']}, transpiler {meta['transpiler_seed']} (register-order rows: 3 / 1).", "",
     "## Fixtures and cases executed (all designed fixtures plus supplementary cases)",
     "The approved QC3-M8 design fixes exactly three fixtures: A (Z basis), B (X basis via H then Z, bit 0 -> '+', bit 1 -> '-'), C (rotated theta = pi/2, Ry(-pi/2) then Z). All three were run at 100, 1000 and 4000 shots. Supplementary, beyond the design: rotated-basis circuits for theta = pi/3, pi/2, 2pi/3; every 2-qubit (4) and 3-qubit (8) computational basis state; (|01>+|10>)/sqrt2; |0>(x)|1>(x)|+>.", "",
     "| Case | Raw Aer counts | Analytic P | Observed freq | Deviation | Wilson 95% | Theory inside | Record valid |", "|---|---|---|---|---|---|---|---|"]
for fid in "ABC":
    d = J(q / f"fixture_{fid}" / "result.json")
    c = d["comparison"]
    Q.append(f"| fixture {fid}, 4000 shots | {d['raw_counts']} | {c['p0_theory']:.6f} | {c['frequency']:.4f} | {c['frequency'] - c['p0_theory']:+.4f} | [{c['wilson'][0]:.4f}, {c['wilson'][1]:.4f}] | {c['theory_inside_interval']} | {not d['validator_problems']} |")
for v in J(q / "shot_variants" / "result.json")["variants"]:
    Q.append(f"| fixture {v['fixture']}, {v['shots']} shots | {v['record']['counts']} | {v['p0_theory']:.6f} | {v['frequency']:.4f} | {v['deviation']:+.4f} | [{v['wilson'][0]:.4f}, {v['wilson'][1]:.4f}] | {v['theory_inside_interval']} | {not v['validator_problems']} |")
for r in J(q / "rotated_supplementary" / "result.json")["cases"]:
    Q.append(f"| rotated theta = {r['theta'].replace('_', '/')} | {r['counts']} | {r['p0_analytic']:.6f} | {r['frequency']:.4f} | {r['deviation']:+.4f} | [{r['wilson'][0]:.4f}, {r['wilson'][1]:.4f}] | {r['theory_inside_interval']} | n/a (supplementary) |")
bo = J(q / "bit_order" / "result.json")["rows"]
Q += ["", f"Register-order cases: {len(bo)} rows, {sum(r['ok'] for r in bo)} OK. For every basis state the single raw Qiskit key equals the course label |q(n-1)..q0> (q0 rightmost); no hidden reversal. Details in `bit_order/result.json`.", "",
      "Counts of Qiskit and the course-owned SplitMix64 sampler are not required to match (different generators); both are compared with the analytic probability, and fixtures A and B have identical distributions (P(0) = 0.75), hence identical counts for the same Aer seed.", "",
      f"## Images: {len(rows)} generated and opened individually", "",
      f"Every PNG ({len(list(q.rglob('*.png')))} files: Qiskit `QuantumCircuit.draw('mpl')` circuit diagrams drawn from the executed circuit objects, plus histograms plotted from the exact Aer counts) was opened individually at full resolution by an independent AI inspector (same model family as the implementer; not a human). Result: {nP} PASS of {len(rows)} rows; the inspector re-derived every analytic probability and compared plotted counts with `result.json`. I personally re-opened 3 of the images (rotated theta=pi/3 histogram, 3-qubit |011> circuit, fixture C at 100 shots) and all agreed with the inspector. The image-by-image manifest (file, context, pixel size, findings, verdict) is `qiskit/image_inspection_manifest.md` and the table below.", ""]
(q / "image_inspection_manifest.md").write_text(insp, encoding="utf-8")
Q += ["## Image-by-image manifest (verbatim from the inspector)", ""] + [l for l in insp.splitlines() if l.startswith("|")] + ["",
      "## Inspector observations (none counted as a defect)", "* Multi-qubit diagrams draw q0 on top (Qiskit's default) while course labels put q0 rightmost; a caption or `reverse_bits=True` would help. * Official `plot_histogram` figures show 0/1 keys without legend or analytic marker by design and are not the course figure. * Bit-order JSON does not store `circuit_text`; the circuits were checked against the recipe. * Transpiled circuits are redundant with the as-built ones.", "",
      "## Learner route", "The approved design is a local script plus an in-app record validator (QC3-M8-S5). `labs/quantum_qiskit/run_fixture.py --fixture B --shots 2000 --seed 7 [--draw DIR] > record.json` produces the record (and, with `--draw`, the circuit and histogram images). In the real app at desktop, tablet and phone the pasted record is validated and plotted: valid records for fixtures A, B, C and B at 100 shots were accepted (comparison sentence, course-label histogram with analytic markers, raw-key table); malformed records were rejected with an error message: missing `counts`, invalid JSON, non-object JSON, unknown fixture id, mismatched label map, negative count, and total not equal to shots. The in-app histogram bars equal the pasted counts (checked against the Plotly data in the page). See `BATCH1_BROWSER_QA_REPORT.md`.", "",
      "## Isolation", "With the SDK absent and with the isolated site-packages importable, the app and every course module import without loading any `qiskit*` module (`qiskit_visual_evidence/app_isolation_check.txt`; subprocess test). The in-app Qiskit stage with the SDK absent shows 'Qiskit lab environment not configured' and does not block the course.", "",
      "## Visual defects found and fixed earlier", "Table `-` rendered as a bullet; plot toolbar over the title on phone; legend over the count annotation; command block clipped (now wraps). All fixed and re-inspected."]
(B1 / "BATCH1_QISKIT_VISUAL_INSPECTION.md").write_text("\n".join(Q), encoding="utf-8")
print("written; tiles", dict(tot), "qiskit rows", len(rows), nP)
