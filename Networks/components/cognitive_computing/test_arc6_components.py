"""Arc 6 component tests: figure data twins against the engine and oracle, every one of the 64 views rendering through the real registry, the gate contract on all 63 gates (right, wrong,
partial, malformed and boundary answers; no answer in prompts, labels or first-state pages), real interactions (changing a control changes the computed result), the mission content and
debriefs, and full learner-flow playthroughs of all eight missions through the Mission Engine. Pure-engine correctness lives in test_arc6_models.py / test_arc6_reference.py."""

from __future__ import annotations

import ast
import copy
import json
import math
import pathlib
import re

import pytest
import yaml

from components.cognitive_computing import cc6_figures as F
from components.cognitive_computing import cc6_gates as G
from components.cognitive_computing import cc6_journal as J
from components.cognitive_computing import cc6_model as M
from components.cognitive_computing import cc6_reference as R
from components.cognitive_computing import cc6_scenarios as S
from components.cognitive_computing import test_arc6_support as kit
from components.cognitive_computing.cclab_gates import OK
from core import persistence as persist

PKG = pathlib.Path(__file__).resolve().parent
MISSIONS = PKG.parents[1] / "courses" / "cognitive_computing" / "missions"
IDS = [f"CC6-M{i}" for i in range(1, 9)]
TITLES = ["The Message That Fades", "Roll Out the Tape", "The Gradient Hiking Trail", "The Memory Gatehouse", "A Smaller Set of Gates", "The Long-Delay Trial", "Where Memory Breaks", "The Missing Beacon Case"]
TYPES = ["story", "investigation", "lab", "lab", "lab", "investigation", "investigation", "capstone"]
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
    assert [s for s, *_x in G.STAGES] == [f"CC6-M{m}-S{s}" for m in range(1, 9) for s in range(1, 9)]
    assert [sid for sid, _c, _m, _v, g in G.STAGES if g is None] == ["CC6-M1-S1"]
    mods = {c: __import__(f"components.cognitive_computing.{c}", fromlist=["x"]) for c in LABS}
    seen = set()
    for sid, comp, mode, view, gid in G.STAGES:
        assert (mode, view) in mods[comp]._VIEWS and mode in mods[comp].MODES, sid
        assert (comp, mode, view) not in seen
        seen.add((comp, mode, view))
        assert gid is None or G.GATES[gid].mission == sid.rsplit("-S", 1)[0]
    assert sum(len(m._VIEWS) for m in mods.values()) == 64


# --- figure data twins ----------------------------------------------------------------------------------------------------------------------------------------
def test_timeline_ladder_trace_and_curve_twins_match_the_engine():
    seq = S.build_sequences(6)["val"][1]
    d = F.timeline_data(seq, 4, 0.31)
    assert d["steps"] == list(range(7)) and d["cue"] == -1.0 and d["target"] == -1.0 and d["readout"] == 4 and d["y"] == 0.31 and F.timeline_data(seq)["readout"] == 6
    fig = F.timeline_figure(seq, 6, 0.2)
    assert [t.name for t in fig.data] == ["distractors", "cue", "target at readout", "model readout"]
    rows = list(G._ladder())
    ld = F.ladder_data(rows, 8, 4)
    assert ld["delay"] == list(range(1, 11)) and ld["val_recall"] == [r["val_recall"] for r in rows] and ld["chance"] == 0.5 and ld["selected"] == 8 and ld["supported"] == 4
    tr = F.trace_data({"a": [0.1, 0.2], "b": [0.3, 0.4, 0.5]})
    assert tr["steps"] == [0, 1, 2] and tr["series"]["b"] == [0.3, 0.4, 0.5]
    assert all(t.hoverinfo == "skip" for t in F.trace_figure({"a": [0.1, 0.2]}, hover=False).data) and F.trace_figure({"a": [0.1, 0.2]}).data[0].hoverinfo is None
    run = G._run(4)
    cd = F.curves_data(run)
    assert cd["epoch"] == list(range(151)) and cd["val_recall"][-1] == run["history"][-1]["val_recall"] and cd["train_loss"][0] > cd["train_loss"][-1]
    assert [t.name for t in F.curves_figure(run).data] == ["training loss", "validation loss", "training recall", "validation recall"]


def test_carry_and_unrolled_twins_match_the_engine_states():
    p = M.final_params(G._run(4))
    seqs = S.build_sequences(4)["val"][:2]
    cd = F.carry_data(p, seqs)
    f0 = M.forward(p, seqs[0]["x"])
    f1_reset, f1_carry = M.forward(p, seqs[1]["x"]), M.forward(p, seqs[1]["x"], f0["h"][-1])
    assert cd["reset"][0] == pytest.approx([float(h[0]) for h in f0["h"]]) and cd["reset"][1] == pytest.approx([float(h[0]) for h in f1_reset["h"]]) and cd["carry"][1] == pytest.approx([float(h[0]) for h in f1_carry["h"]])
    assert cd["carry"][1] != cd["reset"][1] and len(F.carry_figure(p, seqs).layout.shapes) >= 1
    k = G.K()
    u = F.unrolled_data(k.f, list(k.delta))
    assert u["h"] == pytest.approx(k.h) and u["a"] == pytest.approx(k.a) and u["y"] == k.y and u["delta"] == list(k.delta)
    labels = [t.text for t in F.unrolled_figure(k.f, list(k.delta)).data if t.mode == "markers+text"]
    assert any("δ" in s for s in labels[0]) and not any("δ" in s for s in F.unrolled_figure(k.f, None).data[0].text)
    assert not any("0." in s for s in F.unrolled_figure(k.f, None, show_values=False).data[0].text)          # hidden values stay hidden


def test_horizon_path_saturation_audit_and_clip_twins():
    hz = F.horizon_data([1e-4, 1e-3, 1e-2, 1e-1], 2)
    assert hz["kept"] == [False, False, True, True] and hz["window"] == 2 and F.horizon_data([1.0, 2.0])["kept"] == [True, True]
    pd = F.path_data((0.4, 1.6), 6)
    assert pd["series"][0.4] == pytest.approx([0.4 ** k for k in range(7)]) and pd["series"][1.6][-1] == pytest.approx(1.6 ** 6) and all(t.hoverinfo == "skip" for t in F.path_figure((0.4,), 6).data)
    sd = F.saturation_data(2.0)
    assert sd["at"]["tanh_prime"] == pytest.approx(1 - math.tanh(2.0) ** 2) and sd["prime"][sd["z"].index(0.0)] == 1.0 and F.saturation_data(0.0)["at"]["h"] == 0.0
    ad = F.audit_data(-0.7, -0.7, {"A": -0.7, "B": 0.7})
    assert ad["observed"] == {"A": -0.7, "B": 0.7} and len(F.audit_figure(-0.7, -0.7, {"A": -0.7, "B": 0.7}).data[0].x) == 4 and len(F.audit_figure(-0.7, -0.7, {"A": -0.7, "B": 0.7}, reveal=False).data[0].x) == 2
    c = F.clip_data((6.0, 8.0), 5.0)
    assert c["norm"] == pytest.approx(10.0) and c["clipped"] == pytest.approx((3.0, 4.0)) and len(F.clip_figure((6.0, 8.0), 5.0, show_clipped=False).data) == 2 and len(F.clip_figure((6.0, 8.0), 5.0).data) == 3


def test_ledger_schedule_cell_inventory_confusion_and_board_twins():
    rows = M.lstm_run(S.GATE_SEQ, S.PROFILES["keeper"])
    ld = F.ledger_data(rows, ("f", "i", "g", "o", "c", "h"))
    assert ld["steps"] == list(range(6)) and ld["z"][0] == pytest.approx([rows[0][c] for c in ("f", "i", "g", "o", "c", "h")]) and len(F.ledger_figure(rows, ("f", "c")).data[0].x) == 2
    sd = F.schedule_data(S.PROFILES["keeper"])
    assert sd["gates"] == ["f", "i", "o"] and sd["z"][1][0] == pytest.approx(R.sigmoid(2.0)) and sd["z"][1][1] == pytest.approx(R.sigmoid(-3.0))
    ch = F.cellhidden_data(rows)
    assert ch["c"] == pytest.approx([r["c"] for r in rows]) and ch["write"] == pytest.approx([r["write"] for r in rows])
    inv = F.inventory_data(3)
    assert inv["cells"] == ["elman", "gru", "lstm"] and inv["params"] == [R.ref_inventory(3)[k] for k in inv["cells"]]
    conf = F.confusion_data({"tp": 3, "fn": 1, "tn": 3, "fp": 1})
    assert conf["z"] == [[3, 1], [1, 3]] and F.board_data({"x": 0.5, "y": 1.0})["values"] == [0.5, 1.0]
    assert F.contribution_figure(0.45, 0.24).data[0].text is not None and F.contribution_figure(0.45, 0.24, show_values=False).data[0].text is None
    assert len(F.mixture_figure(0.8, 0.64, 0.3).data) == 2 and all(t.hoverinfo == "skip" for t in F.mixture_figure(0.8, 0.64, 0.3).data)


def test_chart_text_is_never_below_12px():
    src = (PKG / "cc6_figures.py").read_text(encoding="utf-8")
    literal = [int(s) for s in re.findall(r"(?:font|textfont)=dict\(size=(\d+)", src)] + [int(s) for s in re.findall(r"(?:annotation_)?font_size=(\d+)", src)]
    assert all(s >= 12 for s in literal), literal
    assert F.FONT >= 12 and len(re.findall(r"size=FONT", src)) >= 10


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
        assert not r["passed"] and r["fields"][fid]["state"] != OK, (gid, fid)
        bad_any = True
    assert bad_any or gid in ("m8_hypothesis",), gid
    for f in fields:
        for junk in ("abc", [], {}, None, float("nan"), "", ["zz"], {"zz": 1}, True):
            r = G.check_gate(gid, {**good, f.id: junk}, card)
            if gid == "m8_hypothesis":
                continue
            assert not r["passed"] or (f.kind == "number" and f.tol > 1), (gid, f.id, junk)


@pytest.mark.parametrize("gid,fid", [("m2_forward", "h1"), ("m2_accumulate", "total"), ("m3_product", "p4"), ("m4_cell", "c"), ("m5_update", "h"), ("m5_inventory", "ratio"), ("m3_clip", "norm"), ("m6_horizon", "log_ratio")])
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


def test_the_capstone_follows_the_learners_settings_and_the_verdict_comes_from_the_run():
    base = J.default_journal()
    a, _ = J.record_gate(base, "m8_delay", {"delay": 3.0, "align": "delay"})
    b, _ = J.record_gate(base, "m8_delay", {"delay": 9.0, "align": "delay"})
    assert G.cap_cfg(a)["delay"] == 3 and G.cap_cfg(b)["delay"] == 9 and G.cap_run(a)["delay"] == 3 and G.cap_run(b)["delay"] == 9
    assert {f.id: f.answer for f in G.gate_fields(G.GATES["m8_baseline"], a)} == {f.id: f.answer for f in G.gate_fields(G.GATES["m8_baseline"], b)}      # balanced cues: chance is 0.5 at any delay
    jr = kit.build_complete_journal()
    assert G.verdict_for(jr) == "clear" and jr["training_record"]["final_val_recall"] == G.cap_run(jr)["history"][-1]["val_recall"] == 1.0
    long = copy.deepcopy(jr)
    long["gate_evidence"]["m8_delay"]["answers"]["delay"] = 9.0
    long, _ = J.normalize(long)
    assert G.verdict_for(long) in ("weak", "none") and G.CLAIM_TEXT[G.verdict_for(long)] != G.CLAIM_TEXT["clear"]


def test_profile_behaviours_come_from_the_engine_and_the_ladder_boundary_is_consistent():
    assert {n: G.profile_behaviour(n) for n in S.PROFILES} == {"forgetful": "forgets", "keeper": "clean", "open_all": "polluted"}
    assert G.first_fail() == 5 and G.supported_max() == 4 and G.ladder_row(4)["val_recall"] == 1.0 and G.ladder_row(8)["val_recall"] <= 0.75
    for n in S.PROFILES:
        st = G.profile_stats(n)
        assert st["ratio"] == pytest.approx(st["cT"] / st["c0"])
    assert abs(G.hand_contrast(1)) > 5 * abs(G.hand_contrast(6))


# --- mission content -----------------------------------------------------------------------------------------------------------------------------------------
def _load(mid: str) -> dict:
    return yaml.safe_load((MISSIONS / f"{mid}.yaml").read_text(encoding="utf-8"))


def test_eight_missions_with_nine_stages_each_and_the_documented_shape():
    total = gated = 0
    for n, mid in enumerate(IDS):
        d = _load(mid)
        assert d["id"] == mid and d["title"] == TITLES[n] and d["type"] == TYPES[n] and d["experience_index_in_arc"] == n + 1 and d["experience_count_in_arc"] == 8 and d["experience_number"] == f"6.{n + 1}"
        assert d["arc"].startswith("Arc 6 — Don't Drop the Thread") and "gated sequence memory" in d["arc"] and d["objectives"] and d["short_description"]
        stages = [s for s in d["stages"] if not s.get("added_in")]                      # lab-bench stages inserted later are checked in test_arc6_registry
        assert len(stages) == 9 and [s["type"] for s in stages] == ["visualization"] * 8 + ["completion"]
        for k, s in enumerate(stages[:8], start=1):
            assert s["design_id"] == f"{mid}-S{k}" and s["require_completion"] is True and s["component"] in LABS and s["config"]["intro"] and s["title"]
        total += len(stages)
        gated += sum(1 for sid, *_r, g in G.STAGES if sid.startswith(mid) and g)
    assert total == 72 and gated == 63


def test_stage_titles_follow_the_approved_design_tables():
    design = (PKG.parents[1] / "docs" / "course_design" / "cognitive_computing" / "arc6_cognitive_computing_design.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| `(CC6-M\d-S\d)` \| \*\*(.+?)\*\* \|", design, re.M))
    assert len(rows) == 64
    for mid in IDS:
        for s in _load(mid)["stages"][:8]:
            assert s["title"] == rows[s["design_id"]], s["design_id"]


def test_yaml_stages_name_exactly_the_view_each_stage_map_row_names():
    for mid in IDS:
        for s, (sid, comp, mode, view, _g) in zip(_load(mid)["stages"][:8], [r for r in G.STAGES if r[0].startswith(mid)]):
            assert (s["design_id"], s["component"], s["config"]["mode"], s["config"]["view"]) == (sid, comp, mode, view) and set(s["config"]) == {"mode", "view", "intro"}


def test_mission_files_never_carry_gate_ids_or_a_claim_that_gated_cells_are_trained():
    for mid in IDS:
        text = (MISSIONS / f"{mid}.yaml").read_text(encoding="utf-8")
        gids = {g for *_x, g in G.STAGES if g and g.startswith(f"m{mid[-1]}_")}
        assert not any(re.search(rf"\b{g}\b", text) for g in gids), mid
        low = text.lower()
        assert "trained lstm" not in low and "trained gru" not in low and "92%" not in low


def test_each_debrief_has_a_calculated_result_an_interpretation_and_a_limitation_matching_the_engine():
    k = G.K()
    expect = {1: [f"{G.hand_contrast(1):.4f}", f"{G.hand_contrast(6):.4f}"], 2: [f"{k.h[1]:.4f}", f"{k.y:.4f}", f"{k.b['grads']['Wh'][0][0]:+.4f}"], 3: ["0.0256", "(3, 4)"], 4: ["0.69", f"{G.lstm_fx()['h']:.4f}"],
              5: [f"{G.gru_fx()['h']:.4f}", "12 parameters"], 6: [f"delay {G.first_fail()}", "chance 0.5"], 7: ["1.0 to 0.5"], 8: ["recall"]}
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


def test_the_opener_is_ungated_and_completes_only_after_enough_distinct_delays_are_inspected():
    cfg = {"mode": "cue", "view": "opener", "instance_id": "o"}
    at = kit.new_component("cc6_cue_lab", cfg, durable=False)
    assert not at.button and at.session_state["_complete"] is False
    for d in (1, 5):                                                                            # with the default (3) that is three distinct delays
        at.slider(key="o__delay").set_value(d).run()
    assert at.session_state["_complete"] is False
    at.slider(key="o__delay").set_value(9).run()
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND.writes == []


def test_exploring_a_gate_stage_never_completes_it():
    for comp, mode, view, key, values in (("cc6_bptt_lab", "trail", "saturation", "z", [-2.0, -1.0, 1.0, 2.0]), ("cc6_gate_lab", "lstm", "forget", "f", [0.1, 0.2, 0.3, 0.4]), ("cc6_bptt_lab", "trail", "explode", "a", [0.6, 0.8, 1.0, 1.4])):
        at = kit.new_component(comp, {"mode": mode, "view": view, "instance_id": "e"}, durable=True)
        for v in values:
            at.slider(key=f"e__{key}").set_value(v).run()
        assert at.session_state["_complete"] is False and kit.SHARED_BACKEND.writes == []


# --- real interactions: changing a control changes the computation -------------------------------------------------------------------------------------------
def test_the_delay_slider_redraws_the_hidden_state_traces_with_the_engine_values():
    at = kit.new_component("cc6_cue_lab", {"mode": "cue", "view": "delay", "instance_id": "d"}, durable=False)
    ys = lambda: {t["name"]: t["y"] for t in _specs(at)[0]["data"]}                                           # noqa: E731
    assert len(ys()["cue +1"]) == 7
    plus, _minus = G._pair(6)
    assert ys()["cue +1"] == pytest.approx([float(h[0]) for h in M.forward(G.HAND, plus)["h"]])
    at.slider(key="d__d").set_value(2).run()
    assert len(ys()["cue +1"]) == 3 and ys()["cue +1"] == pytest.approx([float(h[0]) for h in M.forward(G.HAND, plus[:3])["h"]])


def test_the_scrub_slider_moves_the_marker_to_the_chosen_step():
    at = kit.new_component("cc6_cue_lab", {"mode": "cue", "view": "state", "instance_id": "s"}, durable=False)
    xs = lambda: [s["x0"] for s in _specs(at)[0]["layout"]["shapes"] if s.get("type") == "line"]              # noqa: E731
    assert 3 in xs()
    at.slider(key="s__t").set_value(5).run()
    assert 5 in xs() and 3 not in xs()


def test_the_truncation_window_changes_which_steps_are_kept():
    at = kit.new_component("cc6_bptt_lab", {"mode": "trail", "view": "truncate", "instance_id": "w"}, durable=False)
    pat = lambda: _specs(at)[0]["data"][0]["marker"]["pattern"]["shape"]                                       # noqa: E731
    assert pat() == ["/", "", ""]
    at.slider(key="w__w").set_value(3).run()
    assert pat() == ["", "", ""]
    at.slider(key="w__w").set_value(1).run()
    assert pat() == ["/", "/", ""]


def test_the_clip_threshold_moves_the_threshold_circle():
    at = kit.new_component("cc6_bptt_lab", {"mode": "trail", "view": "clip", "instance_id": "c"}, durable=False)
    radius = lambda: max(_specs(at)[0]["data"][-1]["x"])                                                       # noqa: E731
    assert radius() == pytest.approx(5.0)
    at.slider(key="c__thr").set_value(8.0).run()
    assert radius() == pytest.approx(8.0)


def test_the_inventory_hidden_size_slider_changes_the_counts_shown():
    at = kit.new_component("cc6_gate_lab", {"mode": "lstm", "view": "caveats", "instance_id": "i"}, durable=False)
    params = lambda: _specs(at)[0]["data"][0]["y"]                                                             # noqa: E731
    assert params() == [R.ref_inventory(2)[k] for k in ("elman", "gru", "lstm")]
    at.select_slider(key="i__h").set_value(5).run()
    assert params() == [R.ref_inventory(5)[k] for k in ("elman", "gru", "lstm")]


def test_the_repair_view_retrains_with_the_chosen_hidden_size():
    at = kit.new_component("cc6_trial_lab", {"mode": "breaks", "view": "repair", "instance_id": "r"}, durable=False)
    final = lambda: _specs(at)[0]["data"][3]["y"][-1]                                                          # noqa: E731
    assert final() == G._run(8)["history"][-1]["val_recall"]
    at.select_slider(key="r__h").set_value(2).run()
    assert final() == G._run(8, 2)["history"][-1]["val_recall"] and final() > G._run(8)["history"][-1]["val_recall"]


def test_the_capstone_controls_drive_the_recorded_configuration():
    at = kit.new_component("cc6_trial_lab", {"mode": "capstone", "view": "delay", "instance_id": "m"}, durable=True)
    at.slider(key="m__delay").set_value(7).run()
    assert "Delay 7" in json.dumps(_specs(at)[0]["layout"]["title"], ensure_ascii=False)
    kit.fill_gate(at, "m", "m8_delay", {"delay": 7, "align": "delay"})
    assert at.session_state["cc6_labbook_store"]["gate_evidence"]["m8_delay"]["answers"]["delay"] == 7.0 and at.session_state["_complete"] is True


# --- the full learner flow through the Mission Engine -------------------------------------------------------------------------------------------------------
def _seed_prior_evidence(upto: str) -> None:
    persist.save_course_artifact(kit.SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, kit.build_complete_journal(upto))


@pytest.mark.parametrize("mid", IDS)
def test_each_mission_is_playable_end_to_end_through_the_real_mission_engine(mid):
    if mid == "CC6-M8":
        _seed_prior_evidence("m8_hypothesis")
    at = kit.new_mission(mid, durable=True)
    from components.cognitive_computing import test_ccbench_support as bench
    from core.mission_loader import load_mission
    played = bench.play_mission_with_bench(kit, at, mid)
    total = len(load_mission("cognitive_computing", mid).stages)
    assert len(played) == total and kit.stage_index(at, mid) == total - 1 and not at.exception
    jr = at.session_state["cc6_labbook_store"]
    assert all(J.gate_passed(jr, g) for *_x, g in G.STAGES if g and g.startswith(f"m{mid[-1]}_"))
    if mid == "CC6-M8":
        assert jr["current_stage"] == J.STAGE_FINAL and all(J.arc_checks(jr).values())


def test_the_mission_engine_blocks_next_until_the_gate_validates_and_then_allows_it():
    at = kit.new_mission("CC6-M3", durable=False)
    assert kit.next_is_disabled(at, "CC6-M3")
    kit.fill_gate(at, "CC6-M3_0", "m3_local", {"factor": 0.1, "meaning": "all"})
    assert kit.next_is_disabled(at, "CC6-M3") and at.warning
    kit.fill_gate(at, "CC6-M3_0", "m3_local", kit.sheet("m3_local"))
    assert not kit.next_is_disabled(at, "CC6-M3")


def test_the_capstone_commit_stage_shows_the_checks_the_export_and_the_import_staging_ui():
    _seed_prior_evidence("m8_hypothesis")
    at = kit.new_mission("CC6-M8", durable=True)
    for _ in range(7):
        kit.solve_current_stage(at, "CC6-M8")
        kit.click_next(at, "CC6-M8")
    assert not at.exception
    kit.solve_current_stage(at, "CC6-M8")
    text = " ".join(m.value for m in at.markdown)
    assert "Recall dossier" in text and "Export / import this arc's labbook" in text and any("arc6_sequence_memory_baseline" in s.value for s in at.success)
    assert "hand-set" in text and at.session_state["cc6_labbook_store"]["current_stage"] == J.STAGE_FINAL


# --- module hygiene ---------------------------------------------------------------------------------------------------------------------------------------------
def test_arc6_modules_use_no_dynamic_code_and_the_pure_ones_import_neither_streamlit_nor_plotly():
    banned_calls = {"eval", "exec", "compile", "__import__", "system", "popen", "Popen", "check_output"}
    for f in list(PKG.glob("cc6_*.py")):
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
    for name in ("cc6_model", "cc6_scenarios", "cc6_reference", "cc6_gates", "cc6_journal"):
        tree = ast.parse((PKG / f"{name}.py").read_text(encoding="utf-8"))
        imps = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not {"streamlit", "plotly"} & imps, name


def test_arc6_depends_on_earlier_arcs_only_through_the_frozen_generic_gate_primitives():
    allowed = {"aster_gates", "aster_testkit"}
    for f in PKG.glob("cc6_*.py"):
        assert set(re.findall(r"cognitive_computing(?:\.| import )((?:aster|cc[1-5])_?\w*)", f.read_text(encoding="utf-8"))) <= allowed, f.name


# --- the reset/carry policy control must change what is shown, not only a caption ------------------------------------------------------------------------------
def test_the_boundary_policy_readout_comes_from_the_engine_and_differs_where_state_really_carries():
    p = M.final_params(G._run(4))
    seqs = S.build_sequences(4)["val"][:3]
    f0 = M.forward(p, seqs[0]["x"])
    reset, carry = F.carry_readout(p, seqs, "reset to 0"), F.carry_readout(p, seqs, "carry over")
    assert reset["start_state"] == 0.0 and reset["leaks"] is False
    assert reset["first_state"] == pytest.approx(float(M.forward(p, seqs[1]["x"])["h"][0][0]))
    assert carry["start_state"] == pytest.approx(float(f0["h"][-1][0])) and carry["start_state"] != 0.0 and carry["leaks"] is True
    assert carry["first_state"] == pytest.approx(float(M.forward(p, seqs[1]["x"], f0["h"][-1])["h"][0][0])) and carry["first_state"] != reset["first_state"]
    with pytest.raises(ValueError):
        F.carry_readout(p, seqs, "forget")
    with pytest.raises(ValueError):
        F.carry_readout(p, seqs[:1], "carry over")


def test_before_any_history_the_two_policies_agree_on_the_first_sequence_and_the_figure_still_draws_both():
    p = M.final_params(G._run(4))
    seqs = S.build_sequences(4)["val"][:2]
    d = F.carry_data(p, seqs)
    assert d["reset"][0] == pytest.approx(d["carry"][0])                                                      # nothing precedes sequence 1, so the policies legitimately coincide
    assert d["reset"][1] != pytest.approx(d["carry"][1])
    for pol in F.POLICIES:
        fig = F.carry_figure(p, seqs, policy=pol)
        assert len(fig.data) == 4 and {t.name for t in fig.data if t.name} == {"reset" + (" (selected)" if pol == "reset to 0" else ""), "carry" + (" (selected)" if pol == "carry over" else "")}
        chosen = "reset" if pol == "reset to 0" else "carry"
        assert all(t.opacity == 1.0 and t.line.width == 4 for t in fig.data if t.y is not None and (t.name or "").startswith(chosen))
        assert all(t.opacity == 0.3 and t.line.width == 2 for t in fig.data if (t.name or "x").startswith(("carry" if chosen == "reset" else "reset")))
    assert [t.name for t in F.carry_figure(p, seqs).data if t.name] == ["reset", "carry"]                         # the default (no policy) is unchanged


@pytest.mark.parametrize("comp,cfg", [("cc6_trial_lab", {"mode": "breaks", "view": "reset"}), ("cc6_cue_lab", {"mode": "cue", "view": "reset"})])
def test_switching_the_policy_radio_changes_the_emphasised_trace_and_the_state_readout(comp, cfg):
    at = kit.new_component(comp, {**cfg, "instance_id": "r"}, durable=False)
    assert not at.exception
    names = lambda: [t.get("name") for t in _specs(at)[0]["data"] if t.get("name")]                           # noqa: E731
    cap = lambda: " ".join(c.value for c in at.caption)                                                      # noqa: E731
    assert "reset (selected)" in names() and "carry" in names() and "h = +0.0000" in cap()
    if comp == "cc6_trial_lab":
        assert "Each example starts clean" in cap()
    at.radio(key="r__pol").set_value("carry over").run()
    assert not at.exception
    assert "carry (selected)" in names() and "reset" in names() and "h = +0.0000" not in cap()
    if comp == "cc6_trial_lab":
        assert "leaks into this one" in cap()
    at.radio(key="r__pol").set_value("reset to 0").run()
    assert "reset (selected)" in names() and "h = +0.0000" in cap()                                           # back to the first state, deterministically
