"""Arc 15 stage panels: sensing instruments (event-stream cleaner, anomaly baseline, forecaster, text-evidence aligner, image pipeline, audio analyser, fusion and budget search). Each
instrument runs on a PRACTICE signal that differs from the gate's own data (a different stream, series, panel image and audio clip), with every parameter adjustable; all numbers come from
`cc15_model` (NumPy only). Costs are ESTIMATES and likelihood ratios are DECLARED teaching values - both are labelled wherever shown."""

from __future__ import annotations

import math

import numpy as np
import streamlit as st

from components.cognitive_computing import cc15_model as M
from components.cognitive_computing.cc916_figs import bars, heat, lines, scatter
from components.cognitive_computing.cc916_runtime import table

PBASE = [3.0, 3.1, 2.9, 3.0, 3.2, 3.1, 3.0, 2.9, 3.1, 3.0, 7.5, 7.8, 3.0, 3.1, 2.9]
PRACTICE_RAW = [(f"p{k:02d}", k, None if k == 9 else PBASE[k]) for k in (0, 1, 2, 3, 5, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14)]
PRACTICE_RAW.insert(6, ("p03", 3, PBASE[3]))
PRACTICE_RAW.insert(12, ("p10", 10, PBASE[10]))


def stream_cleaned(max_jump=None):
    d, dropped = M.dedupe(PRACTICE_RAW)
    s, inv = M.sort_by_ts(d)
    v, filled = M.fill_missing(s, max_jump=max_jump)
    return d, dropped, s, inv, v, filled


# ================================================================ Mission 1 ====================================================================
def v_snapshot_window(ctx) -> None:
    now = ctx.slider("now", "Now (second)", 5, 19, 19, 1)
    w = ctx.slider("w", "Trailing window length (s)", 1, 10, 5, 1)
    series = M.BASE
    win = series[max(0, now - w + 1): now + 1]
    ctx.chart(lines({"true series": (list(range(20)), series)}, "Vibration series (the shaded part of the story is the window)", "second", "vibration", markers=[(now, series[now], "now")]), "ser")
    st.markdown(f"Snapshot at t={now}: **{series[now]}**; mean of the last {w} seconds: **{sum(win) / len(win):.2f}**.")


def v_schema(ctx) -> None:
    rec = st.text_input("Event record (id, timestamp, value)", "e01, 1, 2.1", key=ctx.k("rec"))
    ctx._seen("rec", rec)
    try:
        parts = [p.strip() for p in rec.split(",")]
        eid, ts, val = parts[0], int(parts[1]), (None if parts[2].lower() in ("null", "none", "") else float(parts[2]))
        M.validate_event((eid, ts, val))
        st.success("valid event")
    except (ValueError, IndexError) as e:
        st.warning(f"invalid: {e}")


def v_volume(ctx) -> None:
    sensors = ctx.slider("sensors", "Sensors", 1, 200, 50, 1)
    hz = ctx.slider("hz", "Readings per second per sensor", 1, 100, 10, 1)
    size = ctx.slider("size", "Bytes per event", 8, 64, 24, 1)
    bps = sensors * hz * size
    st.markdown(f"{sensors} x {hz} x {size} = **{bps:,} B/s** = {bps * 3600 / 1e6:.1f} MB per hour = {bps * 86400 / 1e9:.2f} GB per day.")


def v_window_calc(ctx) -> None:
    v_snapshot_window(ctx)


def v_order(ctx) -> None:
    raw = PRACTICE_RAW
    d, dropped = M.dedupe(raw)
    st.markdown(f"Practice stream: {len(raw)} raw events; after removing repeated ids {len(d)}; inversions in arrival order {M.inversions(raw)}.")
    table([{"arrival": i, "id": e[0], "timestamp": e[1], "value": e[2]} for i, e in enumerate(raw)])


def v_raw_facts(ctx) -> None:
    raw = PRACTICE_RAW
    ids = {e[0] for e in raw}
    table([{"measure": "raw events", "value": len(raw)}, {"measure": "distinct ids", "value": len(ids)}, {"measure": "duplicates", "value": len(raw) - len(ids)},
           {"measure": "missing values", "value": sum(1 for e in raw if e[2] is None)}, {"measure": "arrival inversions", "value": M.inversions(raw)}])


def v_bounds(ctx) -> None:
    n = st.number_input("Events in a simulated stream", value=250, step=1, key=ctx.k("n"))
    ctx._seen("n", int(n))
    st.markdown("accepted" if 0 < n <= M.MAX_EVENTS else f"refused: a simulated stream holds at most {M.MAX_EVENTS} events")
    s = st.number_input("Image side", value=70, step=1, key=ctx.k("s"))
    st.markdown("accepted" if 0 < s <= M.MAX_IMAGE else f"refused: images are limited to {M.MAX_IMAGE}x{M.MAX_IMAGE}")


def v_stream_card(ctx) -> None:
    st.markdown("The stream card records the event schema id, the window size and the bounds; it stores no events.")


# ================================================================ Mission 2: cleaning =============================================================
def v_predict_problems(ctx) -> None:
    st.markdown("Raw practice stream (arrival order):")
    table([{"arrival": i, "id": e[0], "ts": e[1], "value": e[2]} for i, e in enumerate(PRACTICE_RAW)])
    ctx.multiselect("probs", "Problems you can see", ["duplicate events", "out-of-order arrival", "missing values", "outliers", "wrong units"])


def v_dedupe(ctx) -> None:
    d, dropped = M.dedupe(PRACTICE_RAW)
    st.markdown(f"{len(PRACTICE_RAW)} raw → {len(d)} distinct; repeated ids dropped (first kept): {[e[0] for e in dropped]}.")


def v_reorder(ctx) -> None:
    d, _ = M.dedupe(PRACTICE_RAW)
    s, inv = M.sort_by_ts(d)
    moved = sum(1 for a, b in zip(d, s) if a != b)
    st.markdown(f"Inversions before sorting (practice stream): {M.inversions(d)}; after sorting by (timestamp, id): {M.inversions(s)}; events that changed position: {moved}.")


def v_fill(ctx) -> None:
    d, dropped, s, inv, v, filled = stream_cleaned()
    st.markdown(f"Missing values filled by interpolation (gap ≤ 2, both neighbours present): positions {filled}.")
    table([{"t": e[1], "raw": e[2], "cleaned": round(x, 3) if x is not None else None} for e, x in zip(s, v) if e[2] is None or e[1] in (8, 9, 10)])


def v_fill_guard(ctx) -> None:
    mj = ctx.slider("mj", "Largest allowed jump between the neighbours of a gap", 0.0, 10.0, 2.0, 0.5)
    d, dropped, s, inv, v, filled = stream_cleaned(max_jump=mj)
    st.markdown(f"With policy FP1 (jump ≤ {mj}) positions filled: {filled}; still missing: {[i for i, x in enumerate(v) if x is None]}.")


def v_tumbling(ctx) -> None:
    size = ctx.slider("size", "Window size (s)", 2, 8, 5, 1)
    d, dropped, s, inv, v, filled = stream_cleaned(max_jump=2.0)
    w = M.tumbling(v, size)
    ctx.chart(bars([f"w{i + 1}" for i in range(len(w))], w, f"Tumbling {size}-second window means (practice stream)", "mean"), "tw")


def v_audit(ctx) -> None:
    d, dropped, s, inv, v, filled = stream_cleaned(max_jump=2.0)
    table([{"step": "events in", "n": len(PRACTICE_RAW)}, {"step": "dropped as duplicates", "n": len(dropped)}, {"step": "positions moved by sorting", "n": sum(1 for a, b in zip(d, s) if a != b)},
           {"step": "values filled", "n": len(filled)}, {"step": "values left NA", "n": sum(1 for x in v if x is None)}, {"step": "events out", "n": len(v)}])


def v_clean_card(ctx) -> None:
    st.markdown("The clean card names the policies: de-duplication DD1 (repeated id, first kept), ordering (timestamp then id), fill FP1, audit on. It stores ids only.")


# ================================================================ Mission 3: anomalies =============================================================
def anomaly_inputs(ctx):
    d, dropped, s, inv, v, filled = stream_cleaned(max_jump=2.0)
    w = ctx.slider("w", "Trailing window w", 3, 8, 6, 1)
    thr = ctx.slider("thr", "Threshold |z| >", 1.0, 8.0, 3.5, 0.5)
    return v, w, thr


def v_hand_z(ctx) -> None:
    v, w, thr = anomaly_inputs(ctx)
    t = ctx.slider("t", "Index t", w, len(v) - 1, min(10, len(v) - 1), 1)
    win = [x for x in v[t - w:t]]
    if None in win or v[t] is None:
        st.warning("the window or value has a missing reading - no score")
        return
    med = M.median(win)
    mad = max(M.median([abs(x - med) for x in win]), 0.05)
    st.markdown(f"window {win} → median {med:.3f}; absolute deviations → MAD {mad:.3f}; z = 0.6745 x ({v[t]} − {med:.3f}) / {mad:.3f} = **{0.6745 * (v[t] - med) / mad:.2f}**")


def v_flags(ctx) -> None:
    v, w, thr = anomaly_inputs(ctx)
    fl, zs = M.robust_flags(v, w, thr)
    ctx.chart(lines({"cleaned practice stream": (list(range(len(v))), [x if x is not None else float("nan") for x in v])}, "Anomaly overlay (flagged points listed below)", "t", "value",
                    markers=[(i, v[i], f"z={zs[i]:.1f}") for i, f in enumerate(fl) if f]), "ov")
    st.markdown(f"Flagged indices: **{[i for i, f in enumerate(fl) if f]}**")


def v_mean_sigma(ctx) -> None:
    v, w, thr = anomaly_inputs(ctx)
    st.markdown(f"Robust (median/MAD) flags: {[i for i, f in enumerate(M.robust_flags(v, w, thr)[0]) if f]}; mean ± 3σ flags: {[i for i, f in enumerate(M.mean_sigma_flags(v, w)) if f]}.")
    st.caption("A spike inflates the standard deviation of the next windows, so mean ± 3σ misses the points that follow it.")


def v_window_sweep(ctx) -> None:
    d, *_rest, v, filled = stream_cleaned(max_jump=2.0)
    table([{"w": w, "flags": str([i for i, f in enumerate(M.robust_flags(v, w)[0]) if f])} for w in (4, 6, 8)])


def v_threshold(ctx) -> None:
    mild = [2.0, 2.1, 1.9, 2.0, 2.2, 2.1, 2.3, 2.0]
    table([{"threshold": t, "flags": str([i for i, f in enumerate(M.robust_flags(mild, 6, t)[0]) if f])} for t in (2.5, 3.5, 5.0)])
    st.caption("A mild anomaly appears only at a low threshold; a low threshold also raises false alarms.")


def v_drift(ctx) -> None:
    rise = ctx.slider("rise", "Total slow rise over 20 s", 0.0, 3.0, 0.95, 0.05)
    ramp = [round(2.0 + rise / 19 * t, 4) for t in range(20)]
    fl, zs = M.robust_flags(ramp)
    st.markdown(f"Flags: {[i for i, f in enumerate(fl) if f] or 'none'}; constant z ≈ {zs[10]:.3f}.")
    st.caption("A trailing median follows a slow drift, so the score stays constant: the detector is blind to drift.")


def v_accounting(ctx) -> None:
    d, *_rest, v, filled = stream_cleaned(max_jump=2.0)
    truth = {10, 11}
    rows = []
    for name, flags in (("robust w6", M.robust_flags(v, 6)[0]), ("mean±3σ", M.mean_sigma_flags(v)), ("robust w4", M.robust_flags(v, 4)[0]), ("robust w8", M.robust_flags(v, 8)[0])):
        idx = {i for i, f in enumerate(flags) if f}
        rows.append({"detector": name, "TP": len(idx & truth), "FP": len(idx - truth), "FN": len(truth - idx)})
    table(rows)
    st.caption("Practice truth: the two points of the spike (indices 10 and 11).")


def v_anomaly_card(ctx) -> None:
    st.markdown("The anomaly card records the method (median/MAD), the window, the threshold and its known blind spot (slow drift).")


# ================================================================ Mission 4: forecasting ============================================================
PSERIES = [round(15 + 0.2 * t + 0.4 * math.sin(t * 0.7), 4) for t in range(40)]


def v_split(ctx) -> None:
    tr = ctx.slider("tr", "Training length", 10, 34, 28, 1)
    ctx.chart(lines({"training": (list(range(tr)), PSERIES[:tr]), "validation+test": (list(range(tr, 40)), PSERIES[tr:])}, "Chronological split of the practice series", "t", "temperature"), "sp")
    st.caption("The split is by time, never random: validation and test come after the training segment.")


def v_naive(ctx) -> None:
    st.markdown(f"Practice series, one-step-ahead MAE on t = 28..33: naive **{M.forecast_mae(PSERIES, 'naive', 28, 34):.4f}**, ma3 {M.forecast_mae(PSERIES, 'ma3', 28, 34):.4f}, linear {M.forecast_mae(PSERIES, 'lin', 28, 34):.4f}.")


def v_trend(ctx) -> None:
    a, b = M.ols_fit(list(range(28)), PSERIES[:28])
    st.markdown(f"OLS on the first 28 points: y = {a:.4f} + {b:.4f} t.")
    ctx.chart(lines({"series": (list(range(40)), PSERIES), "fitted line": (list(range(40)), [a + b * t for t in range(40)])}, "Linear trend fitted on the training segment only", "t", "value"), "tr")


def v_horizons(ctx) -> None:
    h = ctx.radio("h", "Horizon", ["one step", "six steps"])
    if h == "one step":
        rows = [{"model": m, "validation MAE": M.forecast_mae(PSERIES, m, 28, 34), "test MAE": M.forecast_mae(PSERIES, m, 34, 40)} for m in ("naive", "ma3", "lin")]
    else:
        rows = [{"model": m, "validation MAE": M.six_step_mae(PSERIES, m, 27, 28, 34), "test MAE": M.six_step_mae(PSERIES, m, 33, 34, 40)} for m in ("naive", "lin")]
    table(rows)


v_adopt = v_horizons


def v_ma3(ctx) -> None:
    v_horizons(ctx)


def v_leakage(ctx) -> None:
    leak, honest = M.interpolation_leak(PSERIES)
    st.markdown(f"Practice series, t = 29..38: predicting y(t) from the mean of y(t−1) and y(t+1) gives MAE **{leak:.4f}**; the honest naive predictor gives **{honest:.4f}**. The first uses the future.")
    st.caption("A good score from a procedure that peeks at the future is not a forecast.")


def v_forecast_card(ctx) -> None:
    st.markdown("The forecast card names the model, the horizon, the split and the adoption rule (adopt only if the validation MAE beats the naive MAE at the same horizon).")


# ================================================================ Mission 5/8: fusion ===============================================================
def v_text_records(ctx) -> None:
    note = st.text_input("Report text", "Operator Rao reported a vibration spike at 13 seconds.", key=ctx.k("note"))
    ctx._seen("note", note)
    import re
    t = re.findall(r"(\d+) seconds", note)
    p = re.findall(r"\b(?:[Oo]perator|[Tt]echnician)\s+([A-Z][a-z]+)\b", note)
    st.markdown(f"time(s): {t or 'none'}; person(s): {p or 'none'}; mentions 'spike': {'spike' in note.lower()}")


def v_align(ctx) -> None:
    tol = ctx.slider("tol", "Tolerance (s)", 0, 3, 0, 1)
    lo, hi = 13 - tol, 15 + tol
    table([{"note": n, "time": t, "inside window": "yes" if lo <= t <= hi else "no"} for n, t in (("note 1", 13), ("note 2", 12), ("note 3", 30))])
    st.caption(f"Practice window [{lo}, {hi}] around the anomaly [13, 15].")


def v_provenance(ctx) -> None:
    st.markdown("Each evidence item records source, origin and `derived_from`. Items derived from another are *dependent* (or *duplicate*) and are not counted as extra evidence.")


def v_double_count(ctx) -> None:
    lr_s = ctx.slider("lrs", "Stream likelihood ratio", 1.0, 8.0, 3.0, 0.5)
    lr_t = ctx.slider("lrt", "Text likelihood ratio", 1.0, 8.0, 2.0, 0.5)
    prior = ctx.slider("prior", "Prior", 0.01, 0.5, 0.05, 0.01)
    naive, once = M.fuse(prior, [lr_s, lr_t]), M.fuse(prior, [lr_s])
    st.markdown(f"counting the dependent note: odds {naive[0]:.4f} → p = **{naive[1]:.4f}**; counting its origin once: odds {once[0]:.4f} → p = **{once[1]:.4f}**.")


def v_tolerance(ctx) -> None:
    tol = ctx.radio("tol", "Tolerance", [0, 1, 2], horizontal=True)
    reports = [12, 16, 18]
    st.markdown(f"Practice reports at {reports} against the window [13, 15] with tolerance {tol}: {sum(1 for r in reports if 13 - tol <= r <= 15 + tol)} match(es).")


def v_absence(ctx) -> None:
    mode = ctx.radio("m", "Absent note is treated as", ["not observed (LR 1)", "negative (LR 0.5)"])
    p = M.fuse(0.10, [3.0] if mode.startswith("not") else [3.0, 0.5])
    st.markdown(f"(practice case: prior 0.10, stream LR 3) p = **{p[1]:.4f}**. Absence means 'not observed': its likelihood ratio is 1.")


def v_conflict(ctx) -> None:
    pol = ctx.radio("pol", "Policy for a note that contradicts the stream", ["average", "ignore note", "flag and exclude pair"])
    st.markdown(f"Policy: {pol}. Exclusion leaves the prior (p = {M.fuse(0.05, [])[1]:.2f}) and records a `conflict` flag.")


def v_text_card(ctx) -> None:
    st.markdown("The text-sensor card fixes the tolerance, requires provenance, counts an item once per origin and names the conflict policy CF1.")


EVIDENCE = {"stream": 4.0, "text": 2.5, "image": 3.0, "audio": 2.0}


def v_ledger_open(ctx) -> None:
    table([{"item": "stream anomaly", "origin": "vib-7", "time": "13-15 s", "derived from": "-", "LR": 4.0}, {"item": "operator note", "origin": "operator Rao", "time": "13 s", "derived from": "stream (dashboard)", "LR": 2.5},
           {"item": "lamp B lit", "origin": "panel camera", "time": "13.5 s", "derived from": "-", "LR": 3.0}, {"item": "3 kHz alarm tone", "origin": "corridor microphone", "time": "13.55 s", "derived from": "-", "LR": 2.0}])
    st.caption("Likelihood ratios are DECLARED teaching values, not measurements.")


def v_clock(ctx) -> None:
    tol = ctx.slider("tol", "Tolerance (s)", 0, 3, 1, 1)
    st.markdown(f"Anomaly window [13, 15] widened by ±{tol} s = [{13 - tol}, {15 + tol}]. The audio event start is the clip offset (13.0 s) plus the frame start time.")
    frames = ctx.slider("fr", "Frame index of an event start", 0, 97, 55, 1)
    st.markdown(f"Frame {frames} starts at {frames * 0.01:.2f} s into the clip → {13.0 + frames * 0.01:.2f} s on the stream clock.")


def v_fuse_all(ctx) -> None:
    inc = {k: ctx.checkbox(k, k, k != "text") for k in EVIDENCE}
    lrs = [v for k, v in EVIDENCE.items() if inc[k] and k != "text"]
    if inc["text"]:
        count = ctx.radio("cnt", "Count the dependent note", ["once per origin", "every item"])
        if count == "every item":
            lrs.append(EVIDENCE["text"])
    o, p = M.fuse(0.05, lrs)
    st.markdown(f"odds {o:.4f} → p = **{p:.4f}**")


def v_decide(ctx) -> None:
    thr = ctx.slider("thr", "Decision threshold", 0.3, 0.9, 0.6, 0.05)
    rows = [{"counting": n, "p": M.fuse(0.05, l)[1], "decision": "alert" if M.fuse(0.05, l)[1] >= thr else "monitor"} for n, l in (("once per origin", [4.0, 3.0, 2.0]), ("every item", [4.0, 2.5, 3.0, 2.0]))]
    table(rows)


def v_missing_module(ctx) -> None:
    inc = {k: ctx.checkbox(k, f"{k} module online", True) for k in ("stream", "image", "audio")}
    p = M.fuse(0.05, [EVIDENCE[k] for k in inc if inc[k]])
    st.markdown(f"Absent modules count as LR 1 (not negative): p = **{p[1]:.4f}**")


def v_budget_search(ctx) -> None:
    b = ctx.slider("b", "Budget (ms per 1 s window, estimated)", 0, 100, 40, 5)
    best = M.best_subset(b)
    table([{"module": k, "estimated cost ms": c, "LR (declared)": lr} for k, (c, lr) in M.MODULES.items()])
    st.markdown(f"Best subset within {b} ms: **{best[1] or 'none'}** (estimated {best[2]} ms, gain {best[3]:.4f}).")


def v_pareto(ctx) -> None:
    pts = M.subset_points()
    front = M.pareto_front()
    ctx.chart(scatter([p[0] for p in pts], [p[1] for p in pts], ["+".join(p[2]) or "none" for p in pts], "Cost against gain for all 16 subsets (estimated cost)", "estimated cost (ms)", "gain (sum of ln LR)"), "par")
    table([{"cost ms (est.)": c, "gain": g, "subset": "+".join(s) or "none"} for c, g, s in front])


def v_commit(ctx) -> None:
    jr = ctx.api.state.get_journal()
    best = M.best_subset(40)
    st.markdown(f"Preview (recomputed): fused p {M.fuse(0.05, [4.0, 3.0, 2.0])[1]:.4f}, decision rule threshold 0.6, edge budget 40 ms (estimated) → {', '.join(best[1])}.")
    table(ctx.api.base.check_rows(jr))
    if ctx.api.journal.gate_passed(jr, "m8_commit"):
        ctx.api.base.artifact_panel(ctx.iid, "cc15_sensing_analytics_labbook.json")


# ================================================================ Mission 6: images =================================================================
def practice_image(ctx):
    lit = set(ctx.multiselect("lit", "Lamps lit", ["A", "B", "C"], ["A", "C"]))
    art = ctx.select("art", "Artifact", ["none", "glint at (6,1)", "occluded lamp A"])
    arts = () if art == "none" else (("glint", (6, 1)),) if art.startswith("glint") else (("occlude", [(2, 3), (3, 3), (3, 2), (3, 1), (1, 3), (1, 1)]),)
    return M.make_image(lit, arts), lit


def v_predict_regions(ctx) -> None:
    img = M.make_image({"A", "B"})
    st.markdown("Pixel values of a 12x12 panel image (rows 0-11, columns 0-11):")
    table([{f"c{c}": int(img[r, c]) for c in range(12)} for r in range(12)])
    ctx.number("est", "Your estimate of the number of bright regions", 0, 6, 2, 1)


def v_pixels(ctx) -> None:
    img, lit = practice_image(ctx)
    r = ctx.slider("r", "Row", 0, 11, 2, 1)
    c = ctx.slider("c", "Column", 0, 11, 2, 1)
    st.markdown(f"Pixel ({r},{c}) = **{int(img[r, c])}**; image minimum {int(img.min())}, maximum {int(img.max())}.")
    ctx.chart(heat(img.tolist(), list(range(12)), list(range(12)), "Pixel values", "column", "row", fmt=".0f", height=380), "img")


def v_threshold_img(ctx) -> None:
    img, lit = practice_image(ctx)
    thr = ctx.slider("thr", "Threshold", 0, 255, 128, 1)
    st.markdown(f"Foreground pixels (≥ {thr}): **{int((img >= thr).sum())}** of 144.")
    st.code("\n".join("".join("#" if v >= thr else "." for v in row) for row in img), language="text")


def v_components_img(ctx) -> None:
    img, lit = practice_image(ctx)
    thr = ctx.slider("thr", "Threshold", 0, 255, 128, 1)
    comps = M.components(img >= thr)
    st.markdown(f"**{len(comps)}** 4-connected region(s); areas {[len(c) for c in comps]}; their sum equals the foreground count {int((img >= thr).sum())}.")


def v_region_features(ctx) -> None:
    img, lit = practice_image(ctx)
    table([{"area": r["area"], "centroid": tuple(round(x, 2) for x in r["centroid"]), "bbox (r0,c0,r1,c1)": r["bbox"], "kept": r["kept"]} for r in M.regions(img)])
    st.markdown(f"Lamp states: {M.lamp_states(img)}")


def v_artifacts(ctx) -> None:
    img, lit = practice_image(ctx)
    ma = ctx.slider("ma", "Minimum area", 1, 9, 4, 1)
    table([{"area": r["area"], "centroid": tuple(round(x, 2) for x in r["centroid"]), "kept": r["area"] >= ma} for r in M.regions(img, 128, ma)])
    st.markdown(f"Lamp states with minimum area {ma}: {M.lamp_states(img, 128, ma)}; truth lit: {sorted(lit)}")


def v_eval_img(ctx) -> None:
    st.markdown("Settings are tuned on I1 and I2; evaluation uses images the settings never saw. Practice on your own panels below, then evaluate the unseen set in the gate.")
    img, lit = practice_image(ctx)
    st.markdown(f"Prediction {M.lamp_states(img)} against truth lit {sorted(lit)}.")


def v_image_card(ctx) -> None:
    st.markdown("The image card fixes the threshold, minimum area, connectivity, matching radius, the evaluation counts and the known limitations (occlusion, synthetic images).")


# ================================================================ Mission 7: audio ==================================================================
def practice_clip(ctx):
    f0 = ctx.select("f0", "Beep frequency (Hz)", [500, 1000, 1500, 2000], index=2)
    n = np.arange(M.FS) / M.FS
    x = 0.05 * np.sin(2 * math.pi * 50 * n)
    for a, b in ((0.20, 0.35), (0.60, 0.70)):
        x = x + ((n >= a) & (n < b)) * 0.6 * np.sin(2 * math.pi * f0 * n)
    return x


def v_framing(ctx) -> None:
    size = ctx.select("size", "Frame size", [100, 200, 400], index=1)
    hop = ctx.slider("hop", "Hop (samples)", 40, 200, 80, 20)
    n = M.FS
    frames = (n - size) // hop + 1
    st.markdown(f"{n} samples, frame {size}, hop {hop}: ⌊({n}−{size})/{hop}⌋+1 = **{frames}** frames; rFFT bins {size // 2 + 1} spaced {M.FS / size:.0f} Hz apart.")


def v_rms(ctx) -> None:
    x = practice_clip(ctx)
    fe = M.frame_features(x)
    i = ctx.slider("i", "Frame", 0, len(fe) - 1, 30, 1)
    ctx.chart(lines({"RMS per frame": (list(range(len(fe))), [f["rms"] for f in fe])}, "RMS energy of the practice clip", "frame", "RMS"), "rms")
    st.markdown(f"Frame {i}: RMS **{fe[i]['rms']:.4f}**")


def v_zcr(ctx) -> None:
    x = practice_clip(ctx)
    fe = M.frame_features(x)
    i = ctx.slider("i", "Frame", 0, len(fe) - 1, 30, 1)
    st.markdown(f"Frame {i}: {fe[i]['zc']} zero crossings (rate {fe[i]['zcr']:.4f}).")


def v_fft_peak(ctx) -> None:
    x = practice_clip(ctx)
    fe = M.frame_features(x)
    i = ctx.slider("i", "Frame", 0, len(fe) - 1, 30, 1)
    st.markdown(f"Frame {i}: spectral peak at bin {fe[i]['peak_bin']} = **{fe[i]['peak_hz']:.0f} Hz** (bins are {M.FS / 200:.0f} Hz apart).")


def v_spectrogram(ctx) -> None:
    x = practice_clip(ctx)
    sp = M.spectrogram(x)
    st.markdown(f"Spectrogram shape: {sp.shape[0]} frames x {sp.shape[1]} bins.")
    f = ctx.slider("f", "Frame to probe", 0, sp.shape[0] - 1, 30, 1)
    b = ctx.slider("b", "Bin", 0, sp.shape[1] - 1, 10, 1)
    st.markdown(f"magnitude at (frame {f}, bin {b} = {b * 40} Hz): **{sp[f, b]:.3f}**; strongest bin of the frame: {int(np.argmax(sp[f]))}")


def v_events_audio(ctx) -> None:
    x = practice_clip(ctx)
    thr = ctx.slider("thr", "RMS threshold", 0.05, 0.6, 0.2, 0.05)
    ev = M.detect_events(M.frame_features(x), thr)
    table([{"frames": f"{e[0]['i']}-{e[-1]['i']}", "seconds": f"{e[0]['start'] / M.FS:.2f}-{(e[-1]['start'] + 200) / M.FS:.3f}", "class": M.classify_event(e)} for e in ev] or [{"frames": "none", "seconds": "", "class": ""}])


def v_not_asr(ctx) -> None:
    st.markdown("This pipeline measures loudness, finds the dominant frequency and times events. It does **not** recognise words: a transcript, when shown, is a *provided annotation*.")
    st.text_input("Provided annotation (read-only label)", "bearing noise at pump seven", disabled=True, key=ctx.k("ann"))


def v_audio_card(ctx) -> None:
    st.markdown("The audio card fixes the frame, hop, RMS threshold and minimum event length and states the limits (synthetic clip, 10 ms timing, not speech recognition).")
