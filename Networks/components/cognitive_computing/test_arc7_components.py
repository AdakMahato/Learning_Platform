"""Arc 7 component tests: figure data twins against the engine and oracle, every one of the 64 views rendering through the real registry, the gate contract on all 63 gates (right, wrong,
partial, malformed and boundary answers; no answer in prompts, labels or first-state pages), real interactions (changing a control changes the computed result), the mission content and
debriefs, and full learner-flow playthroughs of all eight missions through the Mission Engine. Pure-engine correctness lives in test_arc7_models.py / test_arc7_reference.py."""

from __future__ import annotations

import ast
import copy
import json
import math
import pathlib
import re

import pytest
import yaml

from components.cognitive_computing import cc7_figures as F
from components.cognitive_computing import cc7_gates as G
from components.cognitive_computing import cc7_journal as J
from components.cognitive_computing import cc7_model as M
from components.cognitive_computing import cc7_reference as R
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing import test_arc7_support as kit
from components.cognitive_computing.cclab_gates import OK
from core import persistence as persist

PKG = pathlib.Path(__file__).resolve().parent
MISSIONS = PKG.parents[1] / "courses" / "cognitive_computing" / "missions"
IDS = [f"CC7-M{i}" for i in range(1, 9)]
TITLES = ["Threshold Watch", "The Leaky-Bucket Lab", "The First Spike on the Wire", "Pause, Reset, Recover", "The Rate-Code Arcade", "Timing Is the Message", "Find the Preferred Signal", "Pulse Forensics"]
TYPES = ["story", "lab", "lab", "lab", "investigation", "investigation", "investigation", "capstone"]
LABS = kit.LABS


@pytest.fixture(autouse=True)
def _prep():
    kit.SHARED_BACKEND.reset()
    kit.register()
    yield


def _specs(at):
    return [json.loads(e.proto.spec) for e in at.get("plotly_chart")]


def _page_text(at) -> str:
    """Everything a learner can read on the first state: markdown, captions, latex, tables, metrics, messages and the text/name fields of every chart."""
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [lx.value for lx in at.latex] + [m.value for m in at.metric] + [w.value for w in at.warning] + [i.value for i in at.info]
    parts += [str(d.value.to_string()) for d in at.dataframe]
    for spec in _specs(at):
        parts.append(json.dumps(spec["layout"].get("title", {})))
        parts += [a.get("text", "") for a in spec["layout"].get("annotations", [])]
        for tr in spec["data"]:
            parts.append(str(tr.get("name", "")))
            t = tr.get("text")
            parts += [str(x) for x in t] if isinstance(t, list) else [str(t or "")]
    return "\n".join(parts)


# --- the stage map ------------------------------------------------------------------------------------------------------------------------------------------
def test_the_stage_map_is_the_single_source_for_all_64_stages_and_63_gates():
    assert len(G.STAGES) == 64 and len(G.GATES) == 63 and len(set(g for *_x, g in G.STAGES if g)) == 63
    assert [s for s, *_x in G.STAGES] == [f"CC7-M{m}-S{s}" for m in range(1, 9) for s in range(1, 9)]
    assert [sid for sid, _c, _m, _v, g in G.STAGES if g is None] == ["CC7-M1-S1"]
    mods = {c: __import__(f"components.cognitive_computing.{c}", fromlist=["x"]) for c in LABS}
    seen = set()
    for sid, comp, mode, view, gid in G.STAGES:
        assert (mode, view) in mods[comp]._VIEWS and mode in mods[comp].MODES, sid
        assert (comp, mode, view) not in seen
        seen.add((comp, mode, view))
        assert gid is None or G.GATES[gid].mission == sid.rsplit("-S", 1)[0]
    assert sum(len(m._VIEWS) for m in mods.values()) == 64


# --- figure data twins ----------------------------------------------------------------------------------------------------------------------------------------
def test_trace_twin_matches_the_engine_and_hover_is_suppressed_when_asked():
    run = G.const_run(1.0, 20, refractory=3)
    d = F.trace_data(run, 0.6)
    assert d["steps"] == list(range(1, 21)) and d["v"] == M.membrane(run) and d["spikes"] == run["spikes"] == [9]
    assert d["pre"] == [pytest.approx(0.6126, abs=5e-5)] and d["refractory"] == [10, 11, 12] and d["counter"][8:12] == [3, 2, 1, 0]
    assert F.trace_data(run, 0.6, upto=5)["steps"] == [1, 2, 3, 4, 5] and F.trace_data(run, 0.6, upto=5)["spikes"] == []
    fig = F.trace_figure(run, 0.6, hover=False)
    assert all(t.hoverinfo == "skip" for t in fig.data) and F.trace_figure(run, 0.6, hover=True).data[0].hoverinfo is None
    assert [t.name for t in fig.data] == ["stored voltage v_t", "voltage that crossed (before reset)", "spike event", "refractory step (held)"]
    assert len(F.trace_figure(run, 0.6, show_events=False).data) == 2
    assert F.counter_figure(run).data[0].y == tuple(d["counter"])


def test_multi_raster_isi_and_current_twins():
    md = F.multi_data({"a": [0.1, 0.2], "b": [0.3]}, 0.6, {"a": [2]})
    assert md["series"] == {"a": [0.1, 0.2], "b": [0.3]} and md["threshold"] == 0.6 and md["spikes"] == {"a": [2]}
    trains = {"x": [9, 18, 27], "y": []}
    rd = F.raster_data(trains, 40, window=(9, 27), onset=5)
    assert rd["counts"] == {"x": 3, "y": 0} and rd["lanes"] == ["x", "y"] and rd["window"] == (9, 27) and rd["onset"] == 5
    fig = F.raster_figure(trains, 40, window=(9, 27), onset=5)
    assert len(fig.data) == 2 and len(fig.layout.shapes) >= 2
    assert F.isi_data([9, 9, 9]) == {"index": [1, 2, 3], "isi": [9, 9, 9]} and F.isi_figure([]).layout.annotations[0].text.startswith("no intervals")
    cd = F.current_data(G.PIECE)
    assert cd["steps"] == list(range(1, 13)) and cd["current"] == G.PIECE


def test_tuning_codebook_confusion_curve_and_bar_twins():
    rows = G.default_rows()
    td = F.tuning_data(rows, 0.4)
    assert td["s"] == [r["s"] for r in rows] and td["count"] == [r["n"] for r in rows] and td["rate"] == [r["n"] / 100 for r in rows] and td["highlight"] == 0.4 and td["steps"] == 100
    ex = F.tuning_figure(rows, extra={"shifted": G.default_rows(center=0.5)})
    assert len(ex.data) == 2 and all(t.hoverinfo == "skip" for t in F.tuning_figure(rows, hover=False).data)
    book = G.codebook()
    cb = F.codebook_data(book, {"A": G.QUERY_A})
    assert cb["book"]["near"] == list(book["near"]) and cb["queries"] == {"A": [2.0, 9.0]} and len(F.codebook_figure(book, {"A": G.QUERY_A}).data) == 5
    conf = M.evaluate("heldout", G.DEC_CFG, 13)["confusion"]
    cm = F.confusion_data(conf)
    assert cm["rows"] == list(S.FAMILIES) and cm["cols"][-1] == "silent" and sum(map(sum, cm["z"])) == 8
    cv = F.curve_data({"r": ([1, 2], [0.1, 0.2])})
    assert cv == {"r": {"x": [1, 2], "y": [0.1, 0.2]}} and F.bars_data({"a": 1.0, "b": 2.0})["values"] == [1.0, 2.0]
    assert F.bars_figure({"a": 1.0}, "t", "y", hover=False).data[0].hoverinfo == "skip"


def test_chart_text_is_never_below_12px():
    src = (PKG / "cc7_figures.py").read_text(encoding="utf-8")
    literal = [int(s) for s in re.findall(r"(?:font|textfont)=dict\(size=(\d+)", src)] + [int(s) for s in re.findall(r"(?:annotation_)?font_size=(\d+)", src)]
    assert all(s >= 12 for s in literal), literal
    assert F.FONT >= 12 and len(re.findall(r"size=FONT", src)) >= 5


# --- universal gate contract ----------------------------------------------------------------------------------------------------------------------------------
def _cards() -> dict[str, dict]:
    out, jr = {}, J.default_journal()
    for gid in G.GATES:
        out[gid] = copy.deepcopy(jr)
        jr, res = J.record_gate(jr, gid, kit.sheet(gid, jr))
        assert res["passed"], gid
    return out


CARDS = _cards()


def _wrong_variants(gid: str):
    """Every single-field corruption of the correct sheet that the field's own definition must reject."""
    card = CARDS[gid]
    good = kit.sheet(gid, card)
    for f in G.gate_fields(G.GATES[gid], card):
        bad = copy.deepcopy(good)
        v = good.get(f.id)
        if f.kind == "number":
            if f.tol > 1 or (f.answer and f.tol > 0.4 * abs(f.answer) and f.tol >= 2.0):
                bad[f.id] = (f.answer + f.tol) * 3 + 1
            else:
                bad[f.id] = v + max(25 * f.tol, 0.5)
        elif f.kind == "single":
            acc = f.answer if isinstance(f.answer, (set, frozenset)) else {f.answer}
            others = [o for o, _l in f.options if o not in acc]
            if not others:
                continue
            bad[f.id] = others[0]
        elif f.kind == "multi":
            bad[f.id] = list(sorted(set(v))[1:]) if len(set(v)) > 1 else [o for o, _l in f.options if o not in set(v)][:1]
        elif f.kind == "rows":
            r0, opts = next(iter(v)), [o for o, _l in f.options]
            bad[f.id] = {**v, r0: next(o for o in opts if o != v[r0])}
        yield f.id, bad


FREE_CHOICE = ("m8_hypothesis",)                                                                  # recorded predictions: every option is accepted, an unanswered field is not


@pytest.mark.parametrize("gid", list(G.GATES))
def test_every_gate_passes_its_key_and_rejects_empty_partial_malformed_and_wrong_answers(gid):
    card, good = CARDS[gid], kit.sheet(gid, CARDS[gid])
    assert G.check_gate(gid, good, card)["passed"]
    empty = G.check_gate(gid, {}, card)
    assert not empty["passed"] and not empty["answered"] and not G.check_gate(gid, None, card)["passed"]
    fields = G.gate_fields(G.GATES[gid], card)
    for f in fields:
        part = {k: v for k, v in good.items() if k != f.id}
        r = G.check_gate(gid, part, card)
        assert not r["passed"] and r["fields"][f.id]["state"] != OK, (gid, f.id)
    bad_any = False
    for fid, bad in _wrong_variants(gid):
        r = G.check_gate(gid, bad, card)
        assert not r["passed"], (gid, fid)
        bad_any = True
    assert bad_any or gid in FREE_CHOICE or gid == "m8_raster", gid
    for f in fields:
        for junk in ("abc", [], {}, None, float("nan"), "", ["zz"], {"zz": 1}, True):
            r = G.check_gate(gid, {**good, f.id: junk}, card)
            if gid in FREE_CHOICE or (gid == "m8_raster" and f.id == "case"):
                continue
            assert not r["passed"] or (f.kind == "number" and f.tol > 1), (gid, f.id, junk)


@pytest.mark.parametrize("gid,fid", [("m2_carry", "v3"), ("m3_count", "rate"), ("m4_recover", "v_first"), ("m2_leak", "alpha_a"), ("m7_nearest", "dist_a"), ("m5_window", "r_first"), ("m7_noisy", "mean"),
                                     ("m1_marker", "v_cross"), ("m5_trials", "mean"), ("m3_emit", "v_pre")])
def test_numeric_tolerance_boundaries(gid, fid):
    card, good = CARDS[gid], kit.sheet(gid, CARDS[gid])
    f = next(x for x in G.gate_fields(G.GATES[gid], card) if x.id == fid)
    assert G.check_gate(gid, {**good, fid: good[fid] + 0.99 * f.tol}, card)["passed"] and G.check_gate(gid, {**good, fid: good[fid] - 0.99 * f.tol}, card)["passed"]
    assert not G.check_gate(gid, {**good, fid: good[fid] + 1.2 * f.tol + 1e-6}, card)["passed"] and not G.check_gate(gid, {**good, fid: good[fid] - 1.2 * f.tol - 1e-6}, card)["passed"]


def _sig_numbers(gid: str) -> set[str]:
    """The strings a learner could read the numeric keys off with (only keys with at least three significant decimals; simple values like 0.5 are not secrets)."""
    out = set()
    for f in G.gate_fields(G.GATES[gid], CARDS[gid]):
        if f.kind == "number" and f.tol <= 1 and round(f.answer, 4) != round(f.answer, 2):
            for n in (4, 3):
                out.add(f"{abs(f.answer):.{n}f}".rstrip("0").rstrip("."))
    return {s for s in out if len(s) >= 5}


@pytest.mark.parametrize("gid", list(G.GATES))
def test_prompts_labels_options_hints_and_wrong_answer_messages_never_contain_the_key(gid):
    gate = G.GATES[gid]
    secrets = _sig_numbers(gid)
    texts = [gate.prompt, gate.title, *gate.hints]
    for f in G.gate_fields(gate, CARDS[gid]):
        texts += [f.label, f.wrong, *[l for _v, l in f.options], *[l for _r, l in f.rows], *[str(m) for m in f.feedback.values()]]
        if f.kind == "number":
            texts.append(str(f.number_feedback(0.0, {}) if f.number_feedback else ""))
    blob = "\n".join(texts)
    assert not any(s in blob for s in secrets), (gid, [s for s in secrets if s in blob])
    for fid, bad in _wrong_variants(gid):
        msgs = " ".join(r.get("message", "") for r in G.check_gate(gid, bad, CARDS[gid])["fields"].values())
        assert not any(s in msgs for s in secrets), (gid, fid)


def test_every_gate_key_agrees_with_the_independent_oracle():
    ind = kit.independent()
    for gid, vals in ind.items():
        card = CARDS[gid]
        for f in G.gate_fields(G.GATES[gid], card):
            if f.id in vals:
                assert f.answer == pytest.approx(vals[f.id], abs=1e-9) or abs(f.answer - vals[f.id]) <= f.tol / 100, (gid, f.id, f.answer, vals[f.id])


def test_the_sweep_and_forensics_settings_drive_the_keys():
    base = J.default_journal()
    a, _ = J.record_gate(base, "m7_sweep", {"lo": 0.45, "hi": 0.8, "n": 6.0, "only": "tested"})
    assert G.sweep_cfg(a) == {"lo": 0.45, "hi": 0.8, "n": 6} and len(G.cap_rows(a)) == 6 and [r["s"] for r in G.cap_rows(a)][0] == 0.45
    pk = {f.id: f.answer for f in G.gate_fields(G.GATES["m7_peak"], a)}
    assert pk["peak"] == "0.45" and pk["edge"] == "yes"                                                  # the peak of a sweep that starts at 0.45 sits at its edge
    d, _ = J.record_gate(base, "m7_sweep", {"lo": 0.0, "hi": 0.3, "n": 4.0, "only": "tested"})
    assert {f.id: f.answer for f in G.gate_fields(G.GATES["m7_peak"], d)}["edge"] == "yes"
    ex = {f.id: f.answer for f in G.gate_fields(G.GATES["m7_extrapolate"], a)}["range"]
    assert ex == {"q1": "out", "q2": "out", "q3": "out"} and {f.id: f.answer for f in G.gate_fields(G.GATES["m7_extrapolate"], base)}["range"]["q1"] == "in"
    jr = kit.build_complete_journal()
    assert G.forensics_cfg(jr) == {"case": 3, "isi_thr": 13} and G.held_eval(jr)["correct"] == 8 and G.fail_scale(jr) == 0.7
    for thr, correct in ((7, 7), (8, 8), (20, 8), (21, 7)):
        j2 = copy.deepcopy(jr)
        j2["gate_evidence"]["m8_calibrate"]["answers"]["isi_thr"] = float(thr)
        assert G.held_eval(j2)["correct"] == correct, thr
    assert [r["correct"] for r in G.stress_rows(jr)] == [8, 8, 8, 1, 0] and [r["silent"] for r in G.stress_rows(jr)] == [0, 0, 0, 4, 5]
    for case in range(1, 9):
        fam, spec = S.CASES["heldout"][case - 1]
        sheet = {"case": str(case), "count": float(len(kit._case_spikes(fam, spec)))}
        assert G.check_gate("m8_raster", sheet, jr)["passed"]
        assert not G.check_gate("m8_raster", {**sheet, "count": sheet["count"] + 1}, jr)["passed"]


def test_the_calibration_gate_accepts_exactly_the_calibration_valid_thresholds():
    jr = kit.build_complete_journal()
    for thr in range(S.ISI_RANGE[0], S.ISI_RANGE[1] + 1):
        ok = G.check_gate("m8_calibrate", {"isi_thr": float(thr), "data": "cal"}, jr)["passed"]
        assert ok == (7 <= thr <= 19), thr
    assert not G.check_gate("m8_calibrate", {"isi_thr": 12.5, "data": "cal"}, jr)["passed"] and not G.check_gate("m8_calibrate", {"isi_thr": 13, "data": "held"}, jr)["passed"]
    lo, hi = M.calibration_interval(G.DEC_CFG)
    assert (lo, hi) == (7, 20) and all(M.evaluate("calibration", G.DEC_CFG, t)["correct"] == 8 for t in range(lo, hi))


def test_the_sweep_gate_enforces_ranges_width_and_whole_numbers():
    ok = {"lo": 0.0, "hi": 0.8, "n": 9.0, "only": "tested"}
    assert G.check_gate("m7_sweep", ok)["passed"]
    for bad in ({**ok, "n": 2.0}, {**ok, "n": 13.0}, {**ok, "n": 8.5}, {**ok, "lo": 0.6}, {**ok, "hi": 0.2}, {**ok, "lo": 0.5, "hi": 0.6}, {**ok, "lo": 0.4, "hi": 0.55}, {**ok, "only": "all"}):
        assert not G.check_gate("m7_sweep", bad)["passed"], bad
    assert G.check_gate("m7_sweep", {**ok, "lo": 0.5, "hi": 0.7})["passed"] and any("0.2" in m.get("message", "") for m in G.check_gate("m7_sweep", {**ok, "lo": 0.5, "hi": 0.6})["fields"].values())


def test_gate_facts_come_from_the_engine():
    k = G.K()
    assert k.spikes == [9, 18, 27, 36] and k.first == 9 and k.v_cross == pytest.approx(0.6126, abs=5e-5) and k.v_next == pytest.approx(0.1) and k.v10_noreset == pytest.approx(0.6513, abs=5e-5)
    assert G.first_mismatch() == 9 and len(G.audit_table()) == 12 and G.audit_table()[8] == {"step": 9, "expected v_t": 0.0, "engine v_t": 0.6126}
    assert G.codebook()["near"] == (2.0, 6.5) and G.codebook()["far"] == (2.0, 21.0) and G.codebook()["brief"] == (1.0, 0.0) and M.nearest_code(G.QUERY_A, G.codebook())[0] == "near" and M.nearest_code(G.QUERY_B, G.codebook())[0] == "sustained"
    claims = G.claim_options(kit.build_complete_journal())
    assert "8 of 8" in claims["good"] and "0.7" in claims["good"] and set(claims) == {"good", "bio", "all", "perfect"}


# --- mission content -----------------------------------------------------------------------------------------------------------------------------------------
def _load(mid: str) -> dict:
    return yaml.safe_load((MISSIONS / f"{mid}.yaml").read_text(encoding="utf-8"))


def test_eight_missions_with_nine_stages_each_and_the_documented_shape():
    total = gated = 0
    for n, mid in enumerate(IDS):
        d = _load(mid)
        assert d["id"] == mid and d["title"] == TITLES[n] and d["type"] == TYPES[n] and d["experience_index_in_arc"] == n + 1 and d["experience_count_in_arc"] == 8 and d["experience_number"] == f"7.{n + 1}"
        assert d["arc"].startswith("Arc 7 — Every Spike Tells a Story") and "spike codes" in d["arc"] and d["objectives"] and d["short_description"]
        stages = [s for s in d["stages"] if not s.get("added_in")]                      # lab-bench stages inserted later are checked in test_arc7_registry
        assert len(stages) == 9 and [s["type"] for s in stages] == ["visualization"] * 8 + ["completion"]
        for k, s in enumerate(stages[:8], start=1):
            assert s["design_id"] == f"{mid}-S{k}" and s["require_completion"] is True and s["component"] in LABS and s["config"]["intro"] and s["title"]
        total += len(stages)
        gated += sum(1 for sid, *_r, g in G.STAGES if sid.startswith(mid) and g)
    assert total == 72 and gated == 63


def test_stage_titles_follow_the_approved_design_tables():
    design = (PKG.parents[1] / "docs" / "course_design" / "cognitive_computing" / "arc7_cognitive_computing_design.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| `(CC7-M\d-S\d)` \| \*\*(.+?)\*\* \|", design, re.M))
    assert len(rows) == 64
    for mid in IDS:
        for s in _load(mid)["stages"][:8]:
            assert s["title"] == rows[s["design_id"]], s["design_id"]
    assert re.findall(r"^### Mission \d — (.+?) \(`CC7-M\d`\)", design, re.M) == TITLES


def test_yaml_stages_name_exactly_the_view_each_stage_map_row_names():
    for mid in IDS:
        for s, (sid, comp, mode, view, _g) in zip(_load(mid)["stages"][:8], [r for r in G.STAGES if r[0].startswith(mid)]):
            assert (s["design_id"], s["component"], s["config"]["mode"], s["config"]["view"]) == (sid, comp, mode, view) and set(s["config"]) == {"mode", "view", "intro"}


def test_mission_files_never_carry_gate_ids_or_biological_and_energy_claims():
    for mid in IDS:
        text = (MISSIONS / f"{mid}.yaml").read_text(encoding="utf-8")
        gids = {g for *_x, g in G.STAGES if g and g.startswith(f"m{mid[-1]}_")}
        assert not any(re.search(rf"\b{g}\b", text) for g in gids), mid
        low = text.lower()
        assert "proves that real neurons" not in low and "neurons do use" not in low and "saves energy" not in low and "92%" not in low


def test_each_debrief_has_a_calculated_result_an_interpretation_and_a_limitation_matching_the_engine():
    k = G.K()
    expect = {1: [f"step {k.first}", f"{k.v_cross:.4f}", f"{k.v10_noreset:.4f}"], 2: ["0.271", "0.9048"], 3: ["9, 18, 27, 36", "v ≥ threshold"], 4: ["6, 6, 5, 4"], 5: ["2/30", "3/30"], 6: ["0.875", "10 for I = 0.9"],
              7: ["s = 0.4", "0.14"], 8: ["8 of 8", "0.7"]}
    for n, mid in enumerate(IDS, start=1):
        content = _load(mid)["stages"][-1]["content"]
        assert all(label in content for label in ("✓ Calculated:", "✓ Interpretation:", "✓ Limitation:")), mid
        for needle in expect[n]:
            assert needle in content, (mid, needle)


# --- rendering every view ----------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("stage", G.STAGES, ids=[s[0] for s in G.STAGES])
def test_every_view_renders_in_its_first_state_without_error_and_never_shows_the_key(stage):
    sid, comp, mode, view, gid = stage
    at = kit.new_component(comp, {"mode": mode, "view": view, "instance_id": "t"}, durable=False)
    assert not at.exception, [e.message for e in at.exception]
    assert not at.error and at.session_state["_complete"] is False
    assert at.get("plotly_chart") or at.dataframe or at.markdown, sid
    if gid:
        assert at.button(key="t__check")
    secrets = _sig_numbers(gid) if gid else set()
    text = _page_text(at)
    assert not any(s in text for s in secrets), (sid, [s for s in secrets if s in text])


def test_an_unknown_view_is_reported_with_the_expected_choices():
    for comp in LABS:
        at = kit.new_component(comp, {"mode": "nope", "view": "nada", "instance_id": "t"}, durable=False)
        assert any("Unknown" in e.value and comp in e.value for e in at.error)


def test_the_opener_is_ungated_and_completes_only_after_enough_distinct_currents_are_inspected():
    cfg = {"mode": "watch", "view": "opener", "instance_id": "o"}
    at = kit.new_component("cc7_membrane_lab", cfg, durable=False)
    assert not at.button and at.session_state["_complete"] is False
    for i in (0.5, 1.1):                                                                        # with the default (0.8) that is three distinct currents
        at.slider(key="o__w_i").set_value(i).run()
    assert at.session_state["_complete"] is False
    at.slider(key="o__w_i").set_value(1.3).run()
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND.writes == []


def test_exploring_a_gate_stage_never_completes_it():
    for comp, mode, view, key, values in (("cc7_membrane_lab", "watch", "threshold", "w_th", [0.4, 0.5, 0.8, 0.9]), ("cc7_event_lab", "events", "first", "w_th", [0.4, 0.6, 0.7, 0.8]),
                                          ("cc7_code_lab", "rate", "sweep", "w_amp", [0.6, 0.9, 1.2, 1.8]), ("cc7_decode_lab", "tuning", "gain", "w_gain", [0.6, 0.8, 1.2])):
        at = kit.new_component(comp, {"mode": mode, "view": view, "instance_id": "e"}, durable=True)
        for v in values:
            (at.select_slider if comp == "cc7_decode_lab" else at.slider)(key=f"e__{key}").set_value(v).run()
        assert at.session_state["_complete"] is False and kit.SHARED_BACKEND.writes == []


# --- real interactions: changing a control changes the computation -------------------------------------------------------------------------------------------
def _hlines(at):
    return [s["y0"] for s in _specs(at)[0]["layout"]["shapes"] if s.get("type") == "line" and s["x0"] != s["x1"]]


def test_the_threshold_slider_moves_the_threshold_line():
    at = kit.new_component("cc7_membrane_lab", {"mode": "watch", "view": "threshold", "instance_id": "h"}, durable=False)
    assert 0.7 in _hlines(at)
    at.slider(key="h__w_th").set_value(0.5).run()
    assert 0.5 in _hlines(at) and 0.7 not in _hlines(at)


def test_the_time_cursor_reveals_events_only_when_it_passes_them():
    at = kit.new_component("cc7_membrane_lab", {"mode": "watch", "view": "marker", "instance_id": "m"}, durable=False)
    names = lambda: {t["name"]: t for t in _specs(at)[0]["data"]}                                            # noqa: E731
    assert "spike event" not in names() and names()["stored voltage v_t"]["x"] == [1, 2, 3, 4, 5]
    at.slider(key="m__w_t").set_value(12).run()
    assert names()["spike event"]["x"] == [9] and names()["stored voltage v_t"]["x"] == list(range(1, 13))


def test_the_refractory_choice_marks_the_paused_steps_from_the_engine():
    at = kit.new_component("cc7_event_lab", {"mode": "pause", "view": "why", "instance_id": "p"}, durable=False)
    paused = lambda: next((t["x"] for t in _specs(at)[0]["data"] if t["name"].startswith("refractory")), [])      # noqa: E731
    assert paused() == []
    at.radio(key="p__w_r").set_value(2).run()
    sp = R.ref_lif([1] * 40, "0.9", "0.6", 2)[0]
    assert paused() == [t for s in sp for t in (s + 1, s + 2) if t <= 40]
    at.radio(key="p__w_r").set_value(4).run()
    sp = R.ref_lif([1] * 40, "0.9", "0.6", 4)[0]
    assert paused() == [t for s in sp for t in range(s + 1, s + 5) if t <= 40]


def test_the_pulse_gap_decides_whether_a_second_spike_appears():
    at = kit.new_component("cc7_event_lab", {"mode": "pause", "view": "paired", "instance_id": "g"}, durable=False)
    spikes = lambda: next((t["x"] for t in _specs(at)[1]["data"] if t["name"] == "spike event"), [])         # noqa: E731
    for gap, expected in ((2, [6]), (4, [6]), (5, [6, 11]), (6, [6, 12])):
        at.slider(key="g__w_gap").set_value(gap).run()
        assert spikes() == expected == R.ref_lif(R.ref_pulses((5, 5 + gap), steps=30), "0.9", "0.6", 3)[0], gap


def test_the_peak_cursor_moves_the_highlight_to_the_chosen_stimulus():
    at = kit.new_component("cc7_decode_lab", {"mode": "tuning", "view": "peak", "instance_id": "k"}, durable=False)
    vlines = lambda: [s["x0"] for s in _specs(at)[0]["layout"]["shapes"] if s.get("type") == "line"]          # noqa: E731
    assert 0.0 in vlines()
    at.select_slider(key="k__w_pick").set_value(0.4).run()
    assert 0.4 in vlines() and 0.0 not in vlines()


def test_the_gain_and_centre_controls_overlay_a_changed_curve_with_the_engine_values():
    at = kit.new_component("cc7_decode_lab", {"mode": "tuning", "view": "gain", "instance_id": "q"}, durable=False)
    ys = lambda: [t["y"] for t in _specs(at)[0]["data"] if "y" in t]                                             # noqa: E731
    at.select_slider(key="q__w_centre").set_value(0.5).run()
    changed = _specs(at)[0]["data"][1]
    assert changed["y"] == pytest.approx([r["n"] / 100 for r in G.default_rows(center=0.5)]) and len(ys()) == 2
    at.select_slider(key="q__w_centre").set_value(0.4).run()
    at.select_slider(key="q__w_gain").set_value(0.6).run()
    assert _specs(at)[0]["data"][1]["y"] == pytest.approx([r["n"] / 100 for r in G.default_rows(gain=0.6)])


def test_the_stress_scale_redraws_the_eight_recordings_with_the_engine_spikes():
    at = kit.new_component("cc7_decode_lab", {"mode": "forensics", "view": "stress", "instance_id": "z"}, durable=False)
    total = lambda: sum(len(t.get("x", [])) for t in _specs(at)[0]["data"])                                       # noqa: E731
    want = lambda sc: sum(M.case_run(f, sp, G.DEC_CFG, sc)["run"]["n"] for f, sp in S.CASES["heldout"])         # noqa: E731
    assert total() == want(1.0)
    at.select_slider(key="z__w_scale").set_value(0.6).run()
    assert total() == want(0.6) < want(1.0)


def test_the_sweep_sliders_drive_the_recorded_range_and_the_measure_grid_follows_it():
    at = kit.new_component("cc7_decode_lab", {"mode": "tuning", "view": "sweep", "instance_id": "w"}, durable=True)
    kit.fill_gate(at, "w", "m7_sweep", {"lo": 0.2, "hi": 0.8, "n": 5, "only": "tested"})
    assert at.session_state["_complete"] is True and at.session_state["cc7_labbook_store"]["gate_evidence"]["m7_sweep"]["answers"]["lo"] == 0.2
    fresh = kit.new_component("cc7_decode_lab", {"mode": "tuning", "view": "measure", "instance_id": "x"}, durable=True)
    assert len(_specs(fresh)[0]["data"]) == 5
    narrow = kit.new_component("cc7_decode_lab", {"mode": "tuning", "view": "sweep", "instance_id": "v"}, durable=False)
    narrow.slider(key="v__lo").set_value(0.5).run()
    narrow.slider(key="v__hi").set_value(0.6).run()
    assert any("0.2" in w.value for w in narrow.warning)


def test_the_calibration_slider_reports_calibration_only_accuracy():
    at = kit.new_component("cc7_decode_lab", {"mode": "forensics", "view": "calibrate", "instance_id": "c"}, durable=False)
    cap = lambda: " ".join(c.value for c in at.caption)                                                            # noqa: E731
    assert "separates 4 of 4" in cap()
    at.slider(key="c__isi_thr").set_value(3).run()
    assert "separates 2 of 4" in cap() and "Held-out recordings are not shown" in cap()


def test_the_raster_view_draws_the_chosen_recording_and_checks_the_count():
    at = kit.new_component("cc7_decode_lab", {"mode": "forensics", "view": "raster", "instance_id": "r"}, durable=True)
    fam, spec = S.CASES["heldout"][4]
    at.radio(key="r__case").set_value("5").run()
    assert _specs(at)[0]["data"][0]["x"] == M.case_run(fam, spec, G.DEC_CFG)["run"]["spikes"]
    at.number_input(key="r__count").set_value(5.0).run()
    at.button(key="r__check").click().run()
    assert not at.session_state["_complete"] and at.warning
    at.number_input(key="r__count").set_value(float(len(kit._case_spikes(fam, spec)))).run()
    at.button(key="r__check").click().run()
    assert at.session_state["_complete"] is True


# --- the full learner flow through the Mission Engine -------------------------------------------------------------------------------------------------------
def _seed_prior_evidence(upto: str) -> None:
    persist.save_course_artifact(kit.SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, kit.build_complete_journal(upto))


@pytest.mark.parametrize("mid", IDS)
def test_each_mission_is_playable_end_to_end_through_the_real_mission_engine(mid):
    if mid == "CC7-M8":
        _seed_prior_evidence("m8_hypothesis")
    at = kit.new_mission(mid, durable=True)
    from components.cognitive_computing import test_ccbench_support as bench
    from core.mission_loader import load_mission
    played = bench.play_mission_with_bench(kit, at, mid)
    total = len(load_mission("cognitive_computing", mid).stages)
    assert len(played) == total and kit.stage_index(at, mid) == total - 1 and not at.exception
    jr = at.session_state["cc7_labbook_store"]
    assert all(J.gate_passed(jr, g) for *_x, g in G.STAGES if g and g.startswith(f"m{mid[-1]}_"))
    if mid == "CC7-M8":
        assert jr["current_stage"] == J.STAGE_FINAL and all(J.arc_checks(jr).values())


def test_the_mission_engine_blocks_next_until_the_gate_validates_and_then_allows_it():
    at = kit.new_mission("CC7-M3", durable=False)
    assert kit.next_is_disabled(at, "CC7-M3")
    kit.fill_gate(at, "CC7-M3_0", "m3_first", {"first_a": 1.0, "first_b": 2.0})
    assert kit.next_is_disabled(at, "CC7-M3") and at.warning
    kit.fill_gate(at, "CC7-M3_0", "m3_first", kit.sheet("m3_first"))
    assert not kit.next_is_disabled(at, "CC7-M3")


def test_the_capstone_commit_stage_shows_the_checks_the_export_and_the_import_staging_ui():
    _seed_prior_evidence("m8_hypothesis")
    at = kit.new_mission("CC7-M8", durable=True)
    for _ in range(7):
        kit.solve_current_stage(at, "CC7-M8")
        kit.click_next(at, "CC7-M8")
    assert not at.exception
    kit.solve_current_stage(at, "CC7-M8")
    text = " ".join(m.value for m in at.markdown)
    assert "Pulse forensics dossier" in text and "Export / import this arc's labbook" in text and any("arc7_spike_signal_baseline" in s.value for s in at.success)
    assert "calibration cases only" in text and at.session_state["cc7_labbook_store"]["current_stage"] == J.STAGE_FINAL


# --- module hygiene ---------------------------------------------------------------------------------------------------------------------------------------------
def test_arc7_modules_use_no_dynamic_code_and_the_pure_ones_import_neither_streamlit_nor_plotly():
    banned_calls = {"eval", "exec", "compile", "__import__", "system", "popen", "Popen", "check_output"}
    for f in list(PKG.glob("cc7_*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ""
                assert name not in banned_calls, (f.name, name)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mods = {a.name for a in node.names} | ({node.module} if isinstance(node, ast.ImportFrom) and node.module else set())
                assert not {"subprocess", "pickle", "marshal", "os"} & mods, (f.name, mods)
                assert not any(m.startswith(("components.machine_learning", "components.computer_networks", "components.computer_architecture", "components.theory_of_computation", "components.compiler_construction")) for m in mods)
    for name in ("cc7_model", "cc7_scenarios", "cc7_reference", "cc7_gates", "cc7_journal"):
        tree = ast.parse((PKG / f"{name}.py").read_text(encoding="utf-8"))
        imps = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not {"streamlit", "plotly"} & imps, name


def test_arc7_depends_on_earlier_arcs_only_through_the_frozen_generic_gate_primitives():
    allowed = {"aster_gates", "aster_testkit"}
    for f in PKG.glob("cc7_*.py"):
        assert set(re.findall(r"cognitive_computing(?:\.| import )((?:aster|cc[1-6])_?\w*)", f.read_text(encoding="utf-8"))) <= allowed, f.name
