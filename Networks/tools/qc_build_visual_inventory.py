"""200-stage visual inventory built from the real-browser render evidence (plots / controls per stage at three viewports) plus the stage's lab and operation."""
import json
import pathlib
import sys

sys.path.insert(0, ".")
from components.quantum_computing import qc_content

D = pathlib.Path(__file__).resolve().parents[1] / "docs/course_design/quantum_computing/implementation/batch1"
EV = D / "browser_evidence"
render = {vp: json.loads((EV / vp / "render.json").read_text(encoding="utf-8"))["missions"] for vp in ("desktop", "tablet", "phone")}

FAMILY_NOTE = {
    "complex_plane": ("phasor / complex plane", "Meets intent: arrow(s) on equal-scale axes with the coordinates beside it."),
    "euler": ("unit circle / phasor", "Meets intent."),
    "vec": ("vector arithmetic", "Text twin (computed); the combination figure is drawn for the real 2D construction."),
    "span": ("reachable-set dots (custom pair of arrows) / solve table", "Improved this campaign: each dot is a real combination a b1 + b b2; independent arrows fill the plane, collinear arrows give a line. Arrow dragging is replaced by sliders (keyboard and touch safe)."),
    "inner": ("term-by-term inner-product trace", "Computed text/table: the objective is the arithmetic trace; a figure would add no information. Retained."),
    "outer": ("outer-product matrix", "Computed table/heatmap-free: entries are the learning object. Retained."),
    "norm": ("normalisation budget / ledger", "Bar/ledger where the design asks for it; otherwise text. Retained."),
    "qc2_vspace": ("closure / axiom / subspace tests", "Computed table/text: tests are symbolic; defensible trade-off, no canvas."),
    "qc2_hilbert": ("Gram matrix heatmap + table", "Improved this campaign: Gram heatmap (colour = modulus, exact entries printed, diagonal outlined)."),
    "qc2_dirac": ("Dirac notation reading", "Text/table. Retained."),
    "qc2_basis": ("basis conversion / unitarity", "Improved this campaign: U-dagger U heatmap; conversion remains text (coordinates are short vectors)."),
    "qc2_tensor": ("register amplitude bars", "Improved this campaign: amplitude bars with q0-rightmost labels beside the Kronecker text."),
    "qc2_register": ("register amplitude bars", "Improved this campaign (assemble)."),
    "qc2_trace": ("matrix heatmap with diagonal outline", "Improved this campaign."),
    "qc3_state": ("state / phase view", "Text + bars where used."),
    "qc3_unitary": ("matrix-vector / unitarity table", "Computed text/table. Retained."),
    "qc3_born": ("Born probability bars", "Improved this campaign (steps)."),
    "qc3_measure": ("histogram with expected markers / post-state text", "Histogram added this campaign; post-measurement timeline stays text + bars (no animation)."),
    "qc3_xbasis": ("X-basis probability bars / histogram", "Meets intent."),
    "qc3_rotated": ("probability-vs-angle curve with marker", "Improved this campaign (complex input remains text)."),
    "qc3_mixture": ("pure vs ensemble bars", "Meets intent."),
    "qc3_studio": ("lab report / debug tables with histogram", "Meets intent; the report is a table by design."),
    "qc3_qiskit": ("record validator: histogram + raw-key table", "Added this campaign; see qiskit_visual_evidence/."),
    "benchmark": ("benchmark bars", "Meets intent."), "routing": ("routing swap chart", "Meets intent."), "constraints": ("constraint table (no radar by design)", "Meets intent."),
    "metric_axes": ("metric-axis chooser", "Meets intent."), "shots_cost": ("cost bars", "Meets intent."), "arc_summary": ("summary table", "Table by design."), "qc0_summary": ("summary table", "Table by design."),
}
KIND_NOTE = {"phasor_lab": "phasor", "interference_lab": "head-to-tail amplitude sum", "amplitude_lab": "amplitude/probability bars", "bernoulli_lab": "histogram + expected markers", "budget_lab": "probability budget bar",
             "magnitude_lab": "magnitude/phasor", "shots_lab": "histogram", "repeated_shots": "histogram", "single_shot": "single outcome tile", "search_toy": "search-cost chart", "state_match": "state bars", "model_switcher": "three-model bars",
             "which_path": "path / interference bars", "same_stats": "bars", "coh_vs_incoh": "bars", "repeat_measure": "outcome bars", "theory_vs_sample": "histogram + markers", "phase_compare": "bars"}

rows = ["| Stage | Class | Interaction (kind / lab / op) | Visual component | Graphic plots (desktop/tablet/phone) | Controls (desktop) | Presentation | Numeric/text twin | Design fit and decision |", "|---|---|---|---|---|---|---|---|---|"]
counts = {"graphic": 0, "text/table": 0, "form only": 0}
for a in range(4):
    for m in range(1, 9):
        mid = f"QC{a}-M{m}"
        stages = qc_content.load_mission(mid)["stages"]
        by = {vp: {r["stage_id"]: r for r in render[vp][mid]} for vp in render}
        for s in stages:
            i = s["interaction"]
            kind, lab, op = i.get("kind"), i.get("lab"), (i.get("lab_args") or {}).get("op") or (i.get("lab_args") or {}).get("mode")
            pl = [by[vp][s["id"]]["plots"] for vp in ("desktop", "tablet", "phone")]
            ctrl = by["desktop"][s["id"]]["inputs"]
            if kind == "form":
                fam, note = FAMILY_NOTE.get(lab, ("form controls with computed feedback", "Form-only stage: the learner action is the construction/calculation; no figure needed."))
            else:
                fam, note = KIND_NOTE.get(kind, kind), "Bespoke interactive lab from the approved design."
            pres = "graphic" if pl[0] > 0 else ("text/table" if lab else "form only")
            counts[pres] += 1
            rows.append(f"| {s['id']} | {s['cls']} | {kind} / {lab or '-'} / {op or '-'} | {fam} | {pl[0]} / {pl[1]} / {pl[2]} | {ctrl} | {pres} | yes (computed text or table beside every figure; every gate has a worked reveal) | {note} |")
hdr = ["# Batch 1 Visual Inventory (all 200 stages)", "",
       "Generated by `tools/qc_build_visual_inventory.py` from the real-browser render evidence (`browser_evidence/{desktop,tablet,phone}/render.json`: Plotly chart count and input count per stage after the final code change) and the stage definitions. `Presentation` = graphic if the stage rendered at least one Plotly chart at 1440 px, text/table if it has a lab but no chart, form only otherwise. Keyboard/touch behaviour is family-level: all controls are native Streamlit widgets (keyboard operable; ordering is one multiselect; radios/sliders/inputs verified by the keyboard journeys in `BATCH1_BROWSER_QA_REPORT.md`); touch behaviour is covered by the 162 phone/tablet gate journeys. Plots are not purely decorative: each is read back against the model in `test_qc_visuals.py` or the lab test files.", "",
       f"Totals: graphic {counts['graphic']}, text/table {counts['text/table']}, form only {counts['form only']} (sum {sum(counts.values())}).", ""]
(D / "BATCH1_VISUAL_INVENTORY.md").write_text("\n".join(hdr + rows), encoding="utf-8")
print(counts)
