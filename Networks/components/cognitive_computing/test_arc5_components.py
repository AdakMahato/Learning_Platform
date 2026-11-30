"""Arc 5 component tests: figure data twins against the engine and oracle, every one of the 64 views rendering through the real registry, the gate contract on all 63 gates (right, wrong,
partial, malformed and boundary answers; no answer in prompts, labels or first-state pages), real interactions (changing a control changes the computed result), the mission content
and debriefs, and full learner-flow playthroughs of all eight missions through the Mission Engine. Pure-engine correctness lives in test_arc5_models.py / test_arc5_reference.py."""

from __future__ import annotations

import ast
import copy
import json
import math
import pathlib
import re

import pytest
import yaml

from components.cognitive_computing import cc5_figures as F
from components.cognitive_computing import cc5_gates as G
from components.cognitive_computing import cc5_journal as J
from components.cognitive_computing import cc5_model as M
from components.cognitive_computing import cc5_reference as R
from components.cognitive_computing import cc5_scenarios as S
from components.cognitive_computing import test_arc5_support as kit
from components.cognitive_computing.cclab_gates import OK
from core.mission_loader import load_mission
from core import persistence as persist

PKG = pathlib.Path(__file__).resolve().parent
MISSIONS = PKG.parents[1] / "courses" / "cognitive_computing" / "missions"
IDS = [f"CC5-M{i}" for i in range(1, 9)]
TITLES = ["Error Radar", "The Slope of a Mistake", "Chain of Responsibility", "One Careful Step", "Send the Signal Backward", "The Training-Room Detective", "Three Bad Teachers", "The Repair Docket"]
TYPES = ["story", "investigation", "lab", "lab", "lab", "investigation", "investigation", "capstone"]
LABS = ("cc5_error_lab", "cc5_chain_lab", "cc5_trail_lab", "cc5_repair_lab")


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
    assert [s for s, *_x in G.STAGES] == [f"CC5-M{m}-S{s}" for m in range(1, 9) for s in range(1, 9)]
    ungated = [sid for sid, _c, _m, _v, g in G.STAGES if g is None]
    assert ungated == ["CC5-M1-S1"]                                                           # the one ungated opener
    mods = {c: __import__(f"components.cognitive_computing.{c}", fromlist=["x"]) for c in LABS}
    seen = set()
    for sid, comp, mode, view, gid in G.STAGES:
        assert (mode, view) in mods[comp]._VIEWS and mode in mods[comp].MODES, sid
        assert (comp, mode, view) not in seen                                                  # each view is used by exactly one stage
        seen.add((comp, mode, view))
        assert gid is None or G.GATES[gid].mission == sid.rsplit("-S", 1)[0]
    assert sum(len(m._VIEWS) for m in mods.values()) == 64


# --- figure data twins ----------------------------------------------------------------------------------------------------------------------------------------
def test_lollipop_and_loss_bar_twins_match_the_definitions():
    k = G.K()
    pred = [0.4 + 0.2 * x for x in k.D["x"]]
    d = F.lollipop_data(k.D, pred, "r2")
    assert d["selected"] == "r2" and d["rows"][2]["e"] == pytest.approx(R.ref_rows()[2][1] * -1 + 0.3) and d["rows"][2]["loss"] == pytest.approx(0.5 * 0.13 ** 2)
    fig = F.lollipop_figure(k.D, pred, "r2")
    assert [t.name for t in fig.data if t.mode == "markers"] == ["target t (training)", "target t (validation)", "prediction ŷ"]
    assert F.lollipop_data(k.D, pred, None, reveal_loss=False)["rows"][0]["loss"] is None
    b = F.lossbars_data(list(k.rows.values()), ["r0", "r4", "r8"])
    assert b["mean"] == pytest.approx(sum(b["losses"]) / 3) and b["losses"] == pytest.approx([0.5 * 0.38 ** 2, 0.5 * 0.18 ** 2, 0.5 * 0.02 ** 2])


def test_shape_curve_contour_and_precision_twins_match_the_engine():
    s = F.shape_data(0.4)
    assert s["marker"] == {"e": 0.4, "squared": pytest.approx(0.08), "absolute": 0.4} and len(s["e"]) == 41
    k = G.K()
    c = F.curve_data(0.5, k.xtr, k.ttr, probes=(0.6,))
    assert c["points"][0]["grad"] == pytest.approx(R.ref_linear_gradient(0.6, 0.5, k.xtr, k.ttr)[0]) and c["points"][0]["loss"] == pytest.approx(R.ref_linear_loss(0.6, 0.5, k.xtr, k.ttr))
    ct = F.contour_data(k.xtr, k.ttr, grad_at=(0.6, 0.9))
    assert ct["arrow"]["grad"] == pytest.approx(R.ref_linear_gradient(0.6, 0.9, k.xtr, k.ttr)) and ct["loss"][0][0] == pytest.approx(R.ref_linear_loss(-1.0, -0.5, k.xtr, k.ttr))
    p = G._precision()
    d = F.precision_data(p)
    assert d["h"] == sorted(p["errors"]) and all(v > 0 for v in d["central"])
    assert {h: p["errors"][h]["central"] for h in p["errors"]}[p["best"]] == min(v["central"] for v in p["errors"].values())


def test_graph_activation_branch_and_flow_twins():
    b = G.K().bp
    vals = {"x": 1.5, "z": b["z"], "h": b["h"], "yhat": b["yhat"], "L": b["loss"]}
    d = F.graph_data(vals, {("z", "h"): b["tanh_prime"]}, {"W": b["d_W"]}, "W")
    assert d["values"]["z"] == pytest.approx(0.85) and d["local"][("z", "h")] == pytest.approx(R.ref_backprop_fixture()["tanh_prime"]) and d["backward"]["W"] == pytest.approx(R.ref_backprop_fixture()["d_W"])
    fig = F.graph_figure(vals, {("z", "h"): b["tanh_prime"]}, {"W": b["d_W"]}, "W")
    assert sum(1 for t in fig.data if t.mode == "markers+text") == 9
    a = F.activation_data(2.5)
    assert a["at"]["tanh_prime"] == pytest.approx(1 - math.tanh(2.5) ** 2) and a["at"]["sigmoid_prime"] == pytest.approx(math.exp(-2.5) / (1 + math.exp(-2.5)) ** 2) and a["tanh_prime"][30] == pytest.approx(1 - math.tanh(a["z"][30]) ** 2)
    assert "∂s/∂u = 2 + (-0.5) = 1.5" in json.dumps(F.branch_figure(1.5, 2.0, -0.5, True).to_dict(), ensure_ascii=False) and "∂s/∂u" not in json.dumps(F.branch_figure(1.5, 2.0, -0.5, False).to_dict(), ensure_ascii=False)
    fl = F.flow_data(G._EDGES, "e2")
    assert [e["id"] for e in fl["edges"] if e["invalid"]] == ["e2"] and len(F.flow_figure("e2").layout.annotations) == 8


def test_sandbox_clip_heat_curves_fit_residual_magnitude_and_arrow_twins():
    sb = F.sandbox_data(S.RATE_SET, 6)
    for eta in S.RATE_SET:
        assert sb["runs"][eta] == pytest.approx([R.ref_error_after(k, eta) for k in range(7)]) and sb["factors"][eta] == pytest.approx(R.ref_contraction(eta))
    assert all(tr.hoverinfo == "skip" for tr in F.sandbox_figure((0.1,), 4).data) and "×" not in F.sandbox_figure((0.1,), 4).data[0].name and "×" in F.sandbox_figure((0.1,), 4, show_factor=True).data[0].name
    c = F.clip_data((3.0, 4.0), 2.0)
    assert c["norm"] == pytest.approx(5.0) and c["clipped"] == pytest.approx((1.2, 1.6)) and len(F.clip_figure((3.0, 4.0), 2.0, show_clipped=False).data) == 2 and len(F.clip_figure((3.0, 4.0), 2.0).data) == 3
    b = G.bp2()
    h = F.heat_data(b["g"])
    assert h["names"] == ["W0", "b0", "V0", "c"] and h["values"] == pytest.approx([b["d_W"], b["d_bh"], b["d_V"], b["d_c"]])
    r = G.run_for("memoriser")
    cd = F.curves_data({"B": r}, 10)
    assert cd["runs"]["B"]["best"] == r["best_epoch"] and cd["runs"]["B"]["val"][r["best_epoch"]] == min(cd["runs"]["B"]["val"][1:]) and cd["marker"] == 10
    fd = F.fit_data(G.K().N, {"net": r["params_by_epoch"][-1], "line": (0.2, 0.4)})
    assert len(fd["x"]) == 41 and fd["curves"]["line"][0] == pytest.approx(0.2 * -1 + 0.4) and fd["curves"]["net"][0] == pytest.approx(M.predict(r["params_by_epoch"][-1], [-1.0])[0])
    rb = F.residual_bars_data(G.K().D, {"m": [0.5] * 9})
    assert rb["series"]["m"][0] == pytest.approx(0.5 - G.K().D["t"][0])
    mg = F.magnitude_data(M.gradient_magnitudes(M.sat_params(), 1.0, 0.1))
    assert mg["values"][1] < 1e-5 < mg["values"][0]
    ar = F.arrows_data(b["g"], M.corrupt_gradient(b["g"]))
    assert ar["observed"] == pytest.approx([-v for v in ar["exact"]])


def test_chart_text_is_never_below_12px():
    src = (PKG / "cc5_figures.py").read_text(encoding="utf-8")
    literal = [int(s) for s in re.findall(r"(?:font|textfont)=dict\(size=(\d+)", src)] + [int(s) for s in re.findall(r"(?:annotation_)?font_size=(\d+)", src)]
    assert all(s >= 12 for s in literal), literal                                               # any literal text size is at least 12
    assert F.FONT >= 12 and len(re.findall(r"size=FONT", src)) >= 10                            # and the rest use the module's named floor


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
            if f.tol > 0.4 * (f.answer if f.answer else 1) and f.tol > 1:                      # a bounded free choice: only out-of-range is wrong
                bad[f.id] = (f.answer + f.tol) * 3
            else:
                bad[f.id] = v + max(25 * f.tol, 0.5)
        elif f.kind == "single":
            acc = f.answer if isinstance(f.answer, (set, frozenset)) else {f.answer}
            others = [o for o, _l in f.options if o not in acc]
            if not others:
                continue                                                                       # an any-choice commitment has no wrong option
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
    for f in fields:                                                                           # a multi-field gate needs every field
        part = {k: v for k, v in good.items() if k != f.id}
        r = G.check_gate(gid, part, card)
        assert not r["passed"] and r["fields"][f.id]["state"] != OK, (gid, f.id)
    bad_any = False
    for fid, bad in _wrong_variants(gid):
        r = G.check_gate(gid, bad, card)
        assert not r["passed"] and r["fields"][fid]["state"] != OK, (gid, fid)
        bad_any = True
    assert bad_any or gid in ("m8_hypothesis",), gid
    for f in fields:                                                                           # malformed values never crash and never pass
        for junk in ("abc", [], {}, None, float("nan"), "", ["zz"], {"zz": 1}, True):
            r = G.check_gate(gid, {**good, f.id: junk}, card)
            if f.id in ("claim",) and gid == "m8_hypothesis":
                continue
            assert not r["passed"] or f.kind == "number" and f.tol > 1, (gid, f.id, junk)


@pytest.mark.parametrize("gid,fid", [("m4_worked", "loss2"), ("m4_worked", "w2"), ("m3_hidden", "dL_dW"), ("m1_batch", "mean"), ("m5_outdelta", "d_V"), ("m2_gradmap", "gw"), ("m4_tiny", "factor")])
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
    for fid, bad in _wrong_variants(gid):                                                      # the live feedback for a wrong answer never names the key either
        msgs = " ".join(r.get("message", "") for r in G.check_gate(gid, bad, CARDS[gid])["fields"].values())
        assert not any(s in msgs for s in secrets), (gid, fid)


def test_gates_without_a_stored_card_still_have_defined_keys_and_the_capstone_follows_the_learners_settings():
    for gid in G.GATES:
        for f in G.gate_fields(G.GATES[gid], None):
            assert f.kind in ("single", "multi", "number", "rows") and f.label
    base = J.default_journal()
    a, _ = J.record_gate(base, "m8_model", {"width": 2.0, "tradeoff": "cap"})
    b, _ = J.record_gate(base, "m8_model", {"width": 7.0, "tradeoff": "cap"})
    ka = {f.id: f.answer for f in G.gate_fields(G.GATES["m8_checkpoint"], a)}
    kb = {f.id: f.answer for f in G.gate_fields(G.GATES["m8_checkpoint"], b)}
    assert ka != kb and ka["epoch"] == G.cap_for(a)["best_epoch"] and G.cap_cfg(a)["width"] == 2 and G.cap_cfg(b)["width"] == 7
    assert G.G.check("m8_compare", {"base_val": 0, "net_val": 0, "verdict": "better"}, a)["passed"] is False


def test_the_capstone_verdict_is_computed_from_the_run_and_the_baseline_on_the_same_split():
    jr = kit.build_complete_journal()
    cmp_ = jr["baseline_comparison"]
    assert G.verdict_for(jr) == cmp_["verdict"] and cmp_["baseline"]["val_loss"] == pytest.approx(G.cap_baseline()["val_loss"], abs=2e-6)
    xs, ts = M.split_xy(G.K().N, "train")
    xv, tv = M.split_xy(G.K().N, "val")
    import numpy as np
    w, b = np.polyfit(xs, ts, 1)
    assert cmp_["baseline"]["w"] == pytest.approx(w, abs=1e-5) and cmp_["baseline"]["val_loss"] == pytest.approx(R.ref_linear_loss(w, b, xv, tv), abs=1e-5)
    best = G.cap_for(jr)["best_epoch"]
    assert cmp_["network_val_loss"] == pytest.approx(G.cap_for(jr)["history"][best]["val_loss"], abs=1e-6)


# --- mission content -----------------------------------------------------------------------------------------------------------------------------------------
def _load(mid: str) -> dict:
    return yaml.safe_load((MISSIONS / f"{mid}.yaml").read_text(encoding="utf-8"))


def test_eight_missions_with_nine_stages_each_and_the_documented_shape():
    total = gated = 0
    for n, mid in enumerate(IDS):
        d = _load(mid)
        assert d["id"] == mid and d["title"] == TITLES[n] and d["type"] == TYPES[n] and d["experience_index_in_arc"] == n + 1 and d["experience_count_in_arc"] == 8 and d["experience_number"] == f"5.{n + 1}"
        assert d["arc"].startswith("Arc 5 — Follow the Error Trail") and "backpropagation" in d["arc"] and d["objectives"] and d["short_description"]
        stages = [s for s in d["stages"] if not s.get("added_in")]                      # lab-bench stages inserted later are checked in test_arc5_registry
        assert len(stages) == 9 and [s["type"] for s in stages] == ["visualization"] * 8 + ["completion"]
        for k, s in enumerate(stages[:8], start=1):
            assert s["design_id"] == f"{mid}-S{k}" and s["require_completion"] is True and s["component"] in LABS and s["config"]["intro"] and s["title"]
        total += len(stages)
        gated += sum(1 for sid, *_r, g in G.STAGES if sid.startswith(mid) and g)
    assert total == 72 and gated == 63


def test_stage_titles_follow_the_approved_design_tables():
    design = (PKG.parents[1] / "docs" / "course_design" / "cognitive_computing" / "arc5_cognitive_computing_design.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| `(CC5-M\d-S\d)` \| \*\*(.+?)\*\* \|", design, re.M))
    assert len(rows) == 64
    for mid in IDS:
        for s in _load(mid)["stages"][:8]:
            assert s["title"] == rows[s["design_id"]], s["design_id"]


def test_yaml_stages_name_exactly_the_view_each_stage_map_row_names():
    for mid in IDS:
        for s, (sid, comp, mode, view, _g) in zip(_load(mid)["stages"][:8], [r for r in G.STAGES if r[0].startswith(mid)]):
            assert (s["design_id"], s["component"], s["config"]["mode"], s["config"]["view"]) == (sid, comp, mode, view)
            assert set(s["config"]) == {"mode", "view", "intro"}                               # a stage config never carries a gate key or a number to match


def test_mission_files_never_carry_gate_ids_or_answer_values():
    for mid in IDS:
        text = (MISSIONS / f"{mid}.yaml").read_text(encoding="utf-8")
        gids = {g for *_x, g in G.STAGES if g and g.startswith(f"m{mid[-1]}_")}
        assert not any(re.search(rf"\b{g}\b", text) for g in gids), mid
    assert "0.7529" not in "".join((MISSIONS / f"{m}.yaml").read_text(encoding="utf-8").split("Calculated")[0] for m in IDS[:3])


def test_each_debrief_has_a_calculated_result_an_interpretation_and_a_limitation_matching_the_engine():
    expect = {1: ["+0.13", "0.08"], 2: ["0.5", f"{G._g(0.6)[0]:+.2f}"], 3: [f"{G.K().bp['d_W']:.4f}"], 4: ["0.3", "0.15", "0.03125", "−3"], 5: [f"{G.bp2()['delta']:+.4f}", f"{G.bp2()['loss_new']:.5f}"],
              6: [str(G.run_for("memoriser")["best_epoch"])], 7: ["6 steps", f"{M.contraction_factor(0.35):+.2f}"], 8: [f"{G.cap_baseline()['val_loss']:.5f}"]}
    for n, mid in enumerate(IDS, start=1):
        content = _load(mid)["stages"][-1]["content"]
        assert all(label in content for label in ("✓ Calculated:", "✓ Interpretation:", "✓ Limitation:")), mid
        for needle in expect[n]:
            assert needle in content, (mid, needle)


def test_the_complete_set_of_mission_text_never_makes_a_probability_or_safety_claim():
    for mid in IDS:
        text = _load(mid)
        blob = json.dumps(text, ensure_ascii=False).lower()
        assert "92%" not in blob and "safe to deploy" not in blob and "probability of being right" not in blob


# --- rendering every view ------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("stage", G.STAGES, ids=[s[0] for s in G.STAGES])
def test_every_view_renders_in_its_first_state_without_error_and_with_a_chart_or_table(stage):
    sid, comp, mode, view, gid = stage
    at = kit.new_component(comp, {"mode": mode, "view": view, "instance_id": "t"}, durable=False)
    assert not at.exception, [e.message for e in at.exception]
    assert not at.error and at.session_state["_complete"] is False
    assert at.get("plotly_chart") or at.dataframe or at.markdown, sid
    assert len(at.markdown) >= 1
    if gid:                                                                                    # a gate view always offers its check button and never auto-completes
        assert at.button(key="t__check")
    secrets = _sig_numbers(gid) if gid else set()
    text = _page_text(at)
    assert not any(s in text for s in secrets), (sid, [s for s in secrets if s in text])


def test_an_unknown_view_is_reported_with_the_expected_choices():
    for comp in LABS:
        at = kit.new_component(comp, {"mode": "nope", "view": "nada", "instance_id": "t"}, durable=False)
        assert any("Unknown" in e.value and comp in e.value for e in at.error)


def test_the_opener_is_ungated_and_completes_only_after_enough_distinct_rows_are_inspected():
    cfg = {"mode": "error", "view": "opener", "instance_id": "o"}
    at = kit.new_component(cfg and "cc5_error_lab", cfg, durable=False)
    assert not at.button and at.session_state["_complete"] is False
    for rid in ("r0", "r2", "r4"):
        at.select_slider(key="o__row").set_value(rid).run()
    assert at.session_state["_complete"] is False
    at.select_slider(key="o__row").set_value("r6").run()
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND.writes == []         # exploration never reaches durable storage


def test_exploring_a_gate_stage_never_completes_it():
    for comp, mode, view, widget in (("cc5_chain_lab", "step", "rule", ("slider", "g", [-0.5, 0.5, 1.0, 1.5])), ("cc5_chain_lab", "step", "momentum", ("slider", "mu", [0.1, 0.3, 0.5, 0.7])),
                                      ("cc5_chain_lab", "chain", "hidden", ("slider", "wx", [-1.0, 0.0, 1.0, 2.0]))):
        at = kit.new_component(comp, {"mode": mode, "view": view, "instance_id": "e"}, durable=True)
        for v in widget[2]:
            getattr(at, widget[0])(key=f"e__{widget[1]}").set_value(v).run()
        assert at.session_state["_complete"] is False and kit.SHARED_BACKEND.writes == []


# --- real interactions: changing a control changes the computation -------------------------------------------------------------------------------------------
def test_the_loss_curve_slider_changes_the_plotted_secant():
    at = kit.new_component("cc5_error_lab", {"mode": "slope", "view": "secant", "instance_id": "s"}, durable=False)
    before = _specs(at)[0]["data"]
    at.slider(key="s__c").set_value(0.9).run()
    assert _specs(at)[0]["data"] != before
    ys = [t for t in _specs(at)[0]["data"] if str(t.get("name", "")).startswith("secant")][0]["y"]
    assert ys == pytest.approx([G._L(0.2), G._L(0.9)])


def test_the_probe_distance_changes_which_secant_is_drawn():
    at = kit.new_component("cc5_error_lab", {"mode": "slope", "view": "tangent", "instance_id": "t"}, durable=False)
    sec = lambda: [t for t in _specs(at)[0]["data"] if str(t.get("name", "")).startswith("secant")][0]["x"]          # noqa: E731
    assert sec() == pytest.approx([0.6, 1.0])
    at.select_slider(key="t__h").set_value(0.02).run()
    assert sec() == pytest.approx([0.6, 0.62])


def test_the_learning_rate_comparison_redraws_with_real_error_sequences():
    at = kit.new_component("cc5_chain_lab", {"mode": "step", "view": "tiny", "instance_id": "r"}, durable=False)
    runs = lambda: {t["name"]: t["y"] for t in _specs(at)[0]["data"] if t["name"].startswith("η")}                  # noqa: E731
    assert runs()["η = 0.1"] == pytest.approx([R.ref_error_after(k, 0.1) for k in range(13)]) and runs()["η = 0.01"] == pytest.approx([R.ref_error_after(k, 0.01) for k in range(13)])
    at.select_slider(key="r__eta").set_value(0.2).run()
    assert "η = 0.2" in runs() and runs()["η = 0.2"][1] == pytest.approx(0.0, abs=1e-12)


def test_width_and_epoch_controls_retrain_the_network_and_change_the_curves():
    at = kit.new_component("cc5_trail_lab", {"mode": "training", "view": "overfit", "instance_id": "w"}, durable=False)
    final = lambda: [t["y"][-1] for t in _specs(at)[0]["data"]]                                                      # noqa: E731
    first = final()
    at.select_slider(key="w__w").set_value(1).run()
    assert final() != first
    at.select_slider(key="w__w").set_value(8).run()
    at.select_slider(key="w__ep").set_value(25).run()
    assert len(_specs(at)[0]["data"][0]["x"]) == 26


def _train_val_final(lam: float) -> float:
    return M.train(S.build_dataset(S.NOISY_ID), {"width": 8, "lr": 0.2, "epochs": 400, "seed": S.SEED_DEFAULT, "l2": lam})["history"][-1]["val_loss"]


def test_the_penalty_slider_changes_the_run_it_displays():
    at = kit.new_component("cc5_trail_lab", {"mode": "training", "view": "regularise", "instance_id": "p"}, durable=False)
    last = lambda: _specs(at)[0]["data"][1]["y"][-1]                                                                 # noqa: E731
    v0 = last()
    at.select_slider(key="p__lam").set_value(0.01).run()
    assert last() < v0 and last() == pytest.approx(_train_val_final(0.01), rel=1e-9)


def test_the_setting_tester_refuses_out_of_range_values_with_a_safe_message():
    at = kit.new_component("cc5_trail_lab", {"mode": "failures", "view": "nan", "instance_id": "n"}, durable=False)
    assert not at.warning
    at.number_input(key="n__lr").set_value(0.5).run()
    assert not at.exception and any("refused" in w.value and "learning rate" in w.value for w in at.warning) and not any("Traceback" in w.value for w in at.warning)
    at.number_input(key="n__w").set_value(0.0).run()
    assert sum("refused" in w.value for w in at.warning) == 2


def test_the_capstone_sliders_drive_the_recorded_configuration_and_the_preview():
    at = kit.new_component("cc5_repair_lab", {"mode": "capstone", "view": "model", "instance_id": "m"}, durable=True)
    at.slider(key="m__width").set_value(6).run()
    assert any("19 parameters" in m.value for m in at.markdown)
    kit.fill_gate(at, "m", "m8_model", {"width": 6, "tradeoff": "cap"})
    assert at.session_state["cc5_labbook_store"]["gate_evidence"]["m8_model"]["answers"]["width"] == 6.0 and at.session_state["_complete"] is True


# --- the full learner flow through the Mission Engine ------------------------------------------------------------------------------------------------------
def _seed_prior_evidence(upto: str) -> None:
    persist.save_course_artifact(kit.SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, kit.build_complete_journal(upto))


def _play_with_additions(at, mid):
    """kit.play_mission, except that a lab-bench stage (`added_in`) is solved by the bench support instead of this arc's gate sheets."""
    from components.cognitive_computing import test_ccbench_support as bench

    stages = load_mission("cognitive_computing", mid).stages
    played = []
    for idx, stage in enumerate(stages):
        assert kit.stage_index(at, mid) == idx, (mid, idx, kit.stage_index(at, mid))
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if stage["type"] == "completion":
            played.append(stage)
            break
        if stage.get("added_in"):
            bench.solve_bench_stage(at, f"{mid}_{idx}", stage)
        else:
            kit.solve_current_stage(at, mid)
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        kit.click_next(at, mid)
        played.append(stage)
    return played


@pytest.mark.parametrize("mid", IDS)
def test_each_mission_is_playable_end_to_end_through_the_real_mission_engine(mid):
    if mid == "CC5-M8":
        _seed_prior_evidence("m8_hypothesis")
    at = kit.new_mission(mid, durable=True)
    played = _play_with_additions(at, mid)
    total = len(load_mission("cognitive_computing", mid).stages)
    assert len(played) == total and kit.stage_index(at, mid) == total - 1 and not at.exception
    jr = at.session_state["cc5_labbook_store"]
    gates_done = [g for *_x, g in G.STAGES if g and g.startswith(f"m{mid[-1]}_")]
    assert all(J.gate_passed(jr, g) for g in gates_done)
    if mid == "CC5-M8":
        assert jr["current_stage"] == J.STAGE_FINAL and all(J.arc_checks(jr).values())


def test_the_mission_engine_blocks_next_until_the_gate_validates_and_then_allows_it():
    at = kit.new_mission("CC5-M4", durable=False)
    assert kit.next_is_disabled(at, "CC5-M4")
    kit.fill_gate(at, "CC5-M4_0", "m4_rule", {"dir": "down", "w_new": 0.0})
    assert kit.next_is_disabled(at, "CC5-M4") and any("not" in w.value.lower() or "subtract" in w.value.lower() for w in at.warning)
    kit.fill_gate(at, "CC5-M4_0", "m4_rule", kit.sheet("m4_rule"))
    assert not kit.next_is_disabled(at, "CC5-M4")


def test_the_capstone_commit_stage_shows_the_checks_the_export_and_the_import_staging_ui():
    _seed_prior_evidence("m8_hypothesis")
    at = kit.new_mission("CC5-M8", durable=True)
    for _ in range(7):
        kit.solve_current_stage(at, "CC5-M8")
        kit.click_next(at, "CC5-M8")
    assert not at.exception
    kit.solve_current_stage(at, "CC5-M8")
    text = " ".join(m.value for m in at.markdown)
    assert "Repair dossier" in text and "Export / import this arc's labbook" in text and any("arc5_error_trail_baseline" in s.value for s in at.success)
    assert at.session_state["cc5_labbook_store"]["current_stage"] == J.STAGE_FINAL


# --- module hygiene ---------------------------------------------------------------------------------------------------------------------------------------------
def test_arc5_modules_use_no_dynamic_code_and_the_pure_ones_import_neither_streamlit_nor_plotly():
    banned_calls = {"eval", "exec", "compile", "__import__", "system", "popen", "Popen", "check_output"}
    files = [f for f in PKG.glob("cc5_*.py")] + [PKG / "cclab_gates.py", PKG / "cclab_journal.py", PKG / "cclab_state.py", PKG / "cclab_ui.py"]
    for f in files:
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
    for name in ("cc5_model", "cc5_scenarios", "cc5_reference", "cc5_gates", "cc5_journal", "cclab_gates", "cclab_journal"):
        tree = ast.parse((PKG / f"{name}.py").read_text(encoding="utf-8"))
        imps = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not {"streamlit", "plotly"} & imps, name


def test_arc5_depends_on_earlier_arcs_only_through_the_frozen_generic_gate_primitives():
    allowed = {"aster_gates", "aster_testkit"}
    for f in PKG.glob("cc5_*.py"):
        used = set(re.findall(r"cognitive_computing(?:\.| import )((?:aster|cc[1-4])_?\w*)", f.read_text(encoding="utf-8")))
        assert used <= allowed, (f.name, used)
    for f in (PKG / "cclab_gates.py", PKG / "cclab_journal.py", PKG / "cclab_state.py", PKG / "cclab_ui.py"):
        assert set(re.findall(r"cognitive_computing(?:\.| import )((?:aster|cc[1-4])_?\w*)", f.read_text(encoding="utf-8"))) <= allowed
