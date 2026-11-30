"""Arc 8 component tests: figure data twins against the engine and oracle, every one of the 64 views rendering through the real registry, the gate contract on all 63 gates (right, wrong,
partial, malformed and boundary answers; no answer in prompts, labels or first-state page text), real interactions (changing a control changes the computed result), the diagnostic sandbox,
the mission content and debriefs, and full learner-flow playthroughs of all eight missions through the Mission Engine. Pure-engine correctness lives in test_arc8_models.py / _reference.py."""

from __future__ import annotations

import ast
import copy
import json
import math
import pathlib
import re

import pytest
import yaml

from components.cognitive_computing import cc8_figures as F
from components.cognitive_computing import cc8_gates as G
from components.cognitive_computing import cc8_journal as J
from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_reference as R
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing import test_arc8_support as kit
from components.cognitive_computing.cclab_gates import OK
from core import persistence as persist

PKG = pathlib.Path(__file__).resolve().parent
MISSIONS = PKG.parents[1] / "courses" / "cognitive_computing" / "missions"
IDS = [f"CC8-M{i}" for i in range(1, 9)]
TITLES = ["How Much Past Fits?", "Turn Time into State", "The Legendre Lens", "Build the Recurrence", "Replay the Recent Past", "Fast Versus Fine", "Memory Under Stress", "The Window-Defence Dossier"]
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
    """Everything a learner can read on the first state: markdown, captions, latex, tables, metrics, messages and the text/name fields of every chart (hover data is not page text)."""
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [lx.value for lx in at.latex] + [m.value for m in at.metric] + [w.value for w in at.warning] + [i.value for i in at.info]
    parts += [s.value for s in at.success]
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
    assert [s for s, *_x in G.STAGES] == [f"CC8-M{m}-S{s}" for m in range(1, 9) for s in range(1, 9)]
    assert [sid for sid, _c, _m, _v, g in G.STAGES if g is None] == ["CC8-M1-S1"]
    mods = {c: __import__(f"components.cognitive_computing.{c}", fromlist=["x"]) for c in LABS}
    seen = set()
    for sid, comp, mode, view, gid in G.STAGES:
        assert (mode, view) in mods[comp]._VIEWS and mode in mods[comp].MODES, sid
        assert (comp, mode, view) not in seen
        seen.add((comp, mode, view))
        assert gid is None or G.GATES[gid].mission == sid.rsplit("-S", 1)[0]
    assert sum(len(m._VIEWS) for m in mods.values()) == 64


# --- figure data twins ----------------------------------------------------------------------------------------------------------------------------------------
def test_signal_window_and_sample_twins():
    d = F.signal_data("pulse", 3.0, 1.0, 0.05, {"pulse starts": 2.0})
    assert d["window"] == (2.0, 3.0) and d["t"][0] == 0.01 and d["t"][-1] == 5.0 and len(d["t"]) == 500 and d["u"][199] == pytest.approx(S.signal("pulse", 2.0)) and len(d["samples_t"]) == 100 and d["cues"] == {"pulse starts": 2.0}
    fig = F.signal_figure("pulse", 3.0, 1.0, 0.05, {"pulse starts": 2.0})
    assert [t.name for t in fig.data][:2] == ["signal u(t)", "samples (Δt = 0.05 s)"] and len(fig.layout.shapes) == 2 and all(t.hoverinfo == "skip" for t in F.signal_figure("pulse", hover=False).data)
    assert F.signal_data("pulse")["window"] is None


def test_basis_matrix_state_and_recon_twins_match_the_engine():
    bd = F.basis_data((0, 1, 2), 0.25)
    assert bd["P"][1][50] == pytest.approx(0.0) and bd["P"][2][0] == 1.0 and bd["mark"]["values"] == {0: 1.0, 1: -0.5, 2: -0.125} and len(bd["r"]) == 101
    assert len(F.basis_figure((0, 1), 0.5).data) == 3 and all(t.hoverinfo == "skip" for t in F.basis_figure((0, 1), 0.5, hover=False).data)
    md = F.matrix_data(3)
    assert md["A"] == R.ref_a(3) and md["B"] == R.ref_b(3)
    shown, hidden = F.matrix_figure(3, mark=(1, 2)).data[0], F.matrix_figure(3, values=False).data[0]
    assert shown.text[2][0] == "-5" and hidden.text[2][0] == "" and len(F.matrix_figure(3, mark=(1, 2)).layout.shapes) == 1
    states = M.lmu_states([1.0, 0.5, 0.2], 1.0, 0.05, 2)
    sd = F.state_data(states, 0.05)
    assert sd["t"] == [0.05, 0.1, 0.15] and sd["m"][0] == [s[0] for s in states] and len(F.state_figure(states, 0.05, mark=0.1).data) == 2
    e = G.E("two_tone", 1.0, 0.01, 3)
    rd = F.recon_data(e, 3.0)
    assert rd["lags"][0] == 0.0 and rd["lags"][-1] == 1.0 and rd["estimate"][10] == pytest.approx(M.reconstruct(G.state_at(e, 3.0), 0.5)) and rd["truth"][10] == pytest.approx(S.signal("two_tone", 2.5))
    assert [t.name for t in F.recon_figure(e, 3.0, buffer=True).data] == ["actual u(t − τ)", "exact ring buffer", "state estimate (d = 3)"] and len(F.recon_figure(e, 3.0, show_truth=False, show_estimate=False).data) == 0


def test_error_heat_tradeoff_norm_curve_and_bar_twins():
    e = G.E("two_tone", 1.0, 0.01, 4)
    ed = F.errlag_data(e)
    assert ed["mae"] == e["by_lag"] and ed["overall"] == e["mae"] and len(F.errlag_figure(e, mark=0.5).layout.shapes) == 1
    hd = F.heat_data(e)
    assert len(hd["times"]) == 81 and len(hd["lags"]) == 21 and hd["z"][0][0] == e["errors"][0][0] and F.heat_figure(e).data[0].colorbar.title.text == "|error|"
    td = F.tradeoff_data([1, 2], [0.5, 0.4], [2, 6])
    assert td == {"x": [1, 2], "mae": [0.5, 0.4], "cost": [2, 6]} and len(F.tradeoff_figure([1, 2], [0.5, 0.4], [2, 6], "d").data) == 2
    r = M.diagnostic_run(1.0, 0.2, 6, 80)
    nd = F.norm_data(r["norms"], S.DIAG_BOUND)
    assert nd["step"] == list(range(1, 13)) and nd["norm"] == r["norms"] and F.norm_figure(r["norms"]).layout.yaxis.type == "log"
    assert F.curve_data({"a": ([1], [2])}) == {"a": {"x": [1], "y": [2]}} and F.bars_data({"a": 1.0})["values"] == [1.0]
    assert F.bars_figure({"a": 1.0}, "t", "y", hover=True).data[0].text is None and F.bars_figure({"a": 1.0}, "t", "y", labels=True).data[0].text == ("1",)


def test_chart_text_is_never_below_12px():
    src = (PKG / "cc8_figures.py").read_text(encoding="utf-8")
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
            if f.id in ("theta", "dt") and gid == "m8_params":
                continue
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


FREE_CHOICE = ("m7_case",)                                                                      # recorded predictions: every option is accepted, an unanswered field is not
RECORDED_CHOICE_FIELDS = {("m8_hypothesis", "bench"), ("m8_hypothesis", "claim"), ("m7_case", "stress")}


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
    for fid, bad in _wrong_variants(gid):
        r = G.check_gate(gid, bad, card)
        if (gid, fid) in RECORDED_CHOICE_FIELDS:
            continue
        assert not r["passed"], (gid, fid)
    for f in fields:
        for junk in ("abc", [], {}, None, float("nan"), "", ["zz"], {"zz": 1}, True):
            r = G.check_gate(gid, {**good, f.id: junk}, card)
            if (gid, f.id) in RECORDED_CHOICE_FIELDS and junk in ("abc", ["zz"], {"zz": 1}, True) is False:
                continue
            if (gid, f.id) in RECORDED_CHOICE_FIELDS or (gid == "m8_params" and f.id in ("theta", "dt")):
                continue
            assert not r["passed"] or (f.kind == "number" and f.tol > 1), (gid, f.id, junk)


@pytest.mark.parametrize("gid,fid", [("m2_carry", "m3"), ("m4_guard", "ind"), ("m5_rule", "total"), ("m6_dimension", "e2"), ("m7_missing", "hold"), ("m7_oversized", "ind"), ("m8_reconstruct", "mae"), ("m6_step", "coarse"),
                                     ("m3_audit", "exp"), ("m5_errlag", "e0")])
def test_numeric_tolerance_boundaries(gid, fid):
    card, good = CARDS[gid], kit.sheet(gid, CARDS[gid])
    f = next(x for x in G.gate_fields(G.GATES[gid], card) if x.id == fid)
    assert G.check_gate(gid, {**good, fid: good[fid] + 0.99 * f.tol}, card)["passed"] and G.check_gate(gid, {**good, fid: good[fid] - 0.99 * f.tol}, card)["passed"]
    assert not G.check_gate(gid, {**good, fid: good[fid] + 1.2 * f.tol + 1e-6}, card)["passed"] and not G.check_gate(gid, {**good, fid: good[fid] - 1.2 * f.tol - 1e-6}, card)["passed"]


def _sig_numbers(gid: str) -> set[str]:
    """The strings a learner could read a COMPUTED numeric key off with (keys with at least three significant decimals; simple values like 0.5 are not secrets)."""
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
    assert len(ind) >= 38
    for gid, vals in ind.items():
        card = CARDS[gid]
        for f in G.gate_fields(G.GATES[gid], card):
            if f.id in vals:
                assert abs(f.answer - vals[f.id]) <= f.tol / 50 + 1e-12, (gid, f.id, f.answer, vals[f.id])


def test_the_capstone_follows_the_learners_settings_and_the_claim_text_comes_from_the_run():
    base = J.default_journal()
    a, _ = J.record_gate(base, "m8_hypothesis", {"bench": "fast_wave", "claim": "large"})
    b, _ = J.record_gate(a, "m8_params", {"theta": 2.0, "dt": 0.025, "unit": "s"})
    c, _ = J.record_gate(b, "m8_dimension", {"d": 6.0, "why": "cap"})
    assert G.cap_cfg(a)["bench"] == "fast_wave" and G.cap_cfg(b)["theta"] == 2.0 and G.cap_cfg(c) == {"bench": "fast_wave", "theta": 2.0, "dt": 0.025, "d": 6}
    assert G.cap_exp(c)["mae"] != G.cap_exp(a)["mae"] and len(G.gate_fields(G.GATES["m8_run"], c)) == 2 and len(G.gate_fields(G.GATES["m8_run"], J.default_journal())) == 2
    d1, _ = J.record_gate(a, "m8_dimension", {"d": 1.0, "why": "cap"})
    assert len(G.gate_fields(G.GATES["m8_run"], d1)) == 1                                              # a one-dimensional state has only m0
    jr = kit.build_complete_journal()
    assert G.cap_cfg(jr) == {"bench": "mixed", "theta": 1.0, "dt": 0.01, "d": 4} and "d = 4" in G.claim_options(jr)["good"] and "mixed" in G.claim_options(jr)["good"] and "101" in G.claim_options(jr)["good"]
    other = copy.deepcopy(jr)
    other["gate_evidence"]["m8_dimension"]["answers"]["d"] = 6.0
    other, _ = J.normalize(other)
    assert G.claim_options(other)["good"] != G.claim_options(jr)["good"] and "d = 6" in G.claim_options(other)["good"]


def test_the_trade_off_facts_come_from_the_engine():
    maes = {d: G.E("two_tone", 1.0, 0.01, d)["mae"] for d in range(1, 7)}
    assert min(maes, key=lambda k: maes[k]) == 5 and G.cheapest_d("trend_wave") == 3 and G.cheapest_d("pulse") == 6
    assert G.write_claims()["good"].count("MAE") == 1 and G.thirds(G.E("two_tone", 1.0, 0.01, 4))["edge"] > G.thirds(G.E("two_tone", 1.0, 0.01, 4))["near"]
    r = G.gap_runs()
    assert r["mask"]["excluded"] == 210 and r["mask"]["mae"] < r["hold"]["mae"] and G.diag_fixture()["first_exceed"] == 12 and G.diag_fixture()["committable"] is False
    assert G.audit_table()[3]["observed"] == -G.audit_table()[3]["expected P_i(0.3)"]
    assert [round(x, 4) for x in G.K().worked] == [0.05, 0.0975, 0.1426]


def test_the_settings_gate_accepts_exactly_the_supported_pairs_below_the_cap():
    ok = bad = 0
    for th in S.THETA_CHOICES:
        for dt in S.DT_CHOICES:
            res = G.check_gate("m8_params", {"theta": th, "dt": dt, "unit": "s"})
            assert res["passed"] == (dt / th <= 0.05 + 1e-12), (th, dt)
            ok += res["passed"]
            bad += not res["passed"]
    assert ok >= 20 and bad >= 2
    msgs = " ".join(r.get("message", "") for r in G.check_gate("m8_params", {"theta": 0.5, "dt": 0.05, "unit": "s"})["fields"].values())
    assert "cap" in msgs and "0.1" in msgs
    assert "Choose" in " ".join(r.get("message", "") for r in G.check_gate("m8_params", {"theta": 0.7, "dt": 0.01, "unit": "s"})["fields"].values())


# --- mission content -----------------------------------------------------------------------------------------------------------------------------------------
def _load(mid: str) -> dict:
    return yaml.safe_load((MISSIONS / f"{mid}.yaml").read_text(encoding="utf-8"))


def test_eight_missions_with_nine_stages_each_and_the_documented_shape():
    total = gated = 0
    for n, mid in enumerate(IDS):
        d = _load(mid)
        assert d["id"] == mid and d["title"] == TITLES[n] and d["type"] == TYPES[n] and d["experience_index_in_arc"] == n + 1 and d["experience_count_in_arc"] == 8 and d["experience_number"] == f"8.{n + 1}"
        assert d["arc"].startswith("Arc 8 — The Time-Window Machine") and "Legendre" in d["arc"] and d["objectives"] and d["short_description"]
        stages = [s for s in d["stages"] if not s.get("added_in")]                      # lab-bench stages inserted later are checked in test_arc8_registry
        assert len(stages) == 9 and [s["type"] for s in stages] == ["visualization"] * 8 + ["completion"]
        for k, s in enumerate(stages[:8], start=1):
            assert s["design_id"] == f"{mid}-S{k}" and s["require_completion"] is True and s["component"] in LABS and s["config"]["intro"] and s["title"]
        total += len(stages)
        gated += sum(1 for sid, *_r, g in G.STAGES if sid.startswith(mid) and g)
    assert total == 72 and gated == 63


def test_stage_titles_follow_the_approved_design_tables():
    design = (PKG.parents[1] / "docs" / "course_design" / "cognitive_computing" / "arc8_cognitive_computing_design.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| `(CC8-M\d-S\d)` \| \*\*(.+?)\*\* \|", design, re.M))
    assert len(rows) == 64
    for mid in IDS:
        for s in _load(mid)["stages"][:8]:
            assert s["title"] == rows[s["design_id"]], s["design_id"]
    assert re.findall(r"^### Mission \d — (.+?) \(`CC8-M\d`\)", design, re.M) == TITLES


def test_yaml_stages_name_exactly_the_view_each_stage_map_row_names():
    for mid in IDS:
        for s, (sid, comp, mode, view, _g) in zip(_load(mid)["stages"][:8], [r for r in G.STAGES if r[0].startswith(mid)]):
            assert (s["design_id"], s["component"], s["config"]["mode"], s["config"]["view"]) == (sid, comp, mode, view) and set(s["config"]) == {"mode", "view", "intro"}


def test_mission_files_never_carry_gate_ids_or_exactness_claims():
    for mid in IDS:
        text = (MISSIONS / f"{mid}.yaml").read_text(encoding="utf-8")
        gids = {g for *_x, g in G.STAGES if g and g.startswith(f"m{mid[-1]}_")}
        assert not any(re.search(rf"\b{g}\b", text) for g in gids), mid
        low = text.lower()
        assert "recovers history exactly" not in low and "perfect reconstruction" not in low and "published performance" not in low.replace("any published performance", "") and "92%" not in low


def test_each_debrief_has_a_calculated_result_an_interpretation_and_a_limitation_matching_the_engine():
    e = G.E("mixed", 1.0, 0.01, 4)
    expect = {1: ["41 values", "6.83"], 2: ["0.0975", "0.1426", "0.1855", "0.1833"], 3: ["−0.125", "(1, 0, 0"], 4: ["-5", "0.505", "0.9028"], 5: ["0.4701", f"{G.E('two_tone', 1.0, 0.01, 4)['mae']:.4f}"],
              6: ["0.378", "0.045", "best d in this run is 5"], 7: ["0.256", "0.190", "step 12"], 8: [f"{e['mae']:.3f}", "101"]}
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


def test_the_opener_is_ungated_and_completes_only_after_enough_distinct_windows_are_inspected():
    cfg = {"mode": "window", "view": "opener", "instance_id": "o"}
    at = kit.new_component("cc8_window_lab", cfg, durable=False)
    assert not at.button and at.session_state["_complete"] is False
    for th in (0.5, 2.0):                                                                        # with the default (1.0) that is three distinct windows
        at.slider(key="o__w_theta").set_value(th).run()
    assert at.session_state["_complete"] is False
    at.slider(key="o__w_theta").set_value(3.0).run()
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND.writes == []


def test_exploring_a_gate_stage_never_completes_it():
    for comp, mode, view, key, values in (("cc8_window_lab", "window", "theta", "w_theta", [0.5, 1.0, 1.5, 2.0]), ("cc8_basis_lab", "basis", "linear", "w_r", [0.1, 0.4, 0.8, 1.0]), ("cc8_basis_lab", "recurrence", "bu", "w_u", [-0.5, 0.0, 0.5, 1.0]),
                                          ("cc8_stress_lab", "stress", "noise", "w_sigma", [0.0, 0.1, 0.2, 0.3])):
        at = kit.new_component(comp, {"mode": mode, "view": view, "instance_id": "e"}, durable=True)
        for v in values:
            at.slider(key=f"e__{key}").set_value(v).run()
        assert at.session_state["_complete"] is False and kit.SHARED_BACKEND.writes == []


# --- real interactions: changing a control changes the computation -------------------------------------------------------------------------------------------
def _shapes_x(at, idx=0):
    return sorted(s["x0"] for s in _specs(at)[idx]["layout"]["shapes"] if s.get("type") in ("line", "rect"))


def test_the_window_slider_moves_the_shaded_window_edge():
    at = kit.new_component("cc8_window_lab", {"mode": "window", "view": "theta", "instance_id": "w"}, durable=False)
    assert 2.0 in _shapes_x(at)                                                            # now = 3.0 and theta = 1.0 -> the window starts at 2.0
    at.slider(key="w__w_theta").set_value(2.0).run()
    assert 1.0 in _shapes_x(at) and 2.0 not in _shapes_x(at)


def test_the_basis_marker_follows_r_and_the_orders_follow_the_selection():
    at = kit.new_component("cc8_basis_lab", {"mode": "basis", "view": "zoo", "instance_id": "z"}, durable=False)
    assert [t["name"] for t in _specs(at)[0]["data"]][:3] == ["P0", "P1", "P2"] and 0.5 in _shapes_x(at)
    at.slider(key="z__w_r").set_value(0.25).run()
    assert 0.25 in _shapes_x(at) and 0.5 not in _shapes_x(at)
    at.multiselect(key="z__w_orders").set_value([1]).run()
    assert [t["name"] for t in _specs(at)[0]["data"]][:1] == ["P1"]


def test_the_stability_guard_dials_report_the_main_path_verdict_from_the_engine():
    at = kit.new_component("cc8_basis_lab", {"mode": "recurrence", "view": "guard", "instance_id": "g"}, durable=False)
    assert at.success and "accepted" in at.success[0].value                                  # theta = 1.0, dt = 0.05 -> rho = 0.05
    at.select_slider(key="g__w_theta").set_value(0.5).run()
    assert at.warning and "above the supported cap" in at.warning[0].value


def test_the_diagnostic_sandbox_halts_at_the_bound_flags_itself_and_follows_the_dials():
    at = kit.new_component("cc8_stress_lab", {"mode": "stress", "view": "oversized", "instance_id": "o"}, durable=True)
    assert any("DIAGNOSTIC ONLY" in w.value for w in at.warning)
    xs = lambda: _specs(at)[0]["data"][0]["x"]                                               # noqa: E731
    assert len(xs()) == 12
    at.select_slider(key="o__w_dt").set_value(0.05).run()
    assert len(xs()) == 80 and any("within the main-path cap" in m.value for m in at.markdown)
    at.select_slider(key="o__w_dt").set_value(0.5).run()
    assert len(xs()) == M.diagnostic_run(1.0, 0.5, 6, 80)["halted_at"] and any("above the main-path cap" in m.value for m in at.markdown)
    assert kit.SHARED_BACKEND.writes == []


def test_the_missing_data_view_plots_the_three_policies_from_the_engine():
    at = kit.new_component("cc8_stress_lab", {"mode": "stress", "view": "missing", "instance_id": "m"}, durable=False)
    bars = _specs(at)[1]["data"][0]
    r = G.gap_runs()
    assert bars["y"] == pytest.approx([r["hold"]["mae"], r["zero"]["mae"], r["mask"]["mae"]]) and len(bars["x"]) == 3


def test_the_noise_slider_changes_both_errors_and_the_clean_target_stays_lower():
    at = kit.new_component("cc8_stress_lab", {"mode": "stress", "view": "noise", "instance_id": "n"}, durable=False)
    ys = lambda: _specs(at)[0]["data"][0]["y"]                                               # noqa: E731
    assert ys() == pytest.approx([G.E("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "truth")["mae"], G.E("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "record")["mae"]])
    at.slider(key="n__w_sigma").set_value(0.3).run()
    assert ys() == pytest.approx([G.E("two_tone", 1.0, 0.01, 4, 0.3, None, "hold", "truth")["mae"], G.E("two_tone", 1.0, 0.01, 4, 0.3, None, "hold", "record")["mae"]]) and ys()[0] < ys()[1]


def test_the_trade_off_views_plot_measured_errors_not_hand_typed_ones():
    at = kit.new_component("cc8_replay_lab", {"mode": "tradeoff", "view": "dimension", "instance_id": "d"}, durable=False)
    spec = _specs(at)[0]
    mae = [t for t in spec["data"] if t.get("name") == "MAE (left axis)"][0]
    assert mae["y"] == pytest.approx([G.E("two_tone", 1.0, 0.01, d)["mae"] for d in range(1, 7)])
    at = kit.new_component("cc8_replay_lab", {"mode": "tradeoff", "view": "step", "instance_id": "s"}, durable=False)
    mae = [t for t in _specs(at)[0]["data"] if t.get("name") == "MAE (left axis)"][0]
    assert mae["y"] == pytest.approx([G.E("two_tone", 1.0, x, 4)["mae"] for x in (0.05, 0.025, 0.0125, 0.01, 0.005)]) and mae["y"][0] > mae["y"][-1]


def test_the_representation_toggle_switches_between_the_state_and_the_exact_buffer():
    at = kit.new_component("cc8_replay_lab", {"mode": "replay", "view": "buffer", "instance_id": "b"}, durable=False)
    names = lambda: [t["name"] for t in _specs(at)[0]["data"]]                               # noqa: E731
    assert names() == ["actual u(t − τ)", "state estimate (d = 4)"]
    at.radio(key="b__w_rep").set_value("exact ring buffer").run()
    assert names() == ["actual u(t − τ)", "exact ring buffer"]


def test_the_capstone_sliders_drive_the_recorded_configuration_and_unsafe_dials_are_refused():
    at = kit.new_component("cc8_stress_lab", {"mode": "dossier", "view": "params", "instance_id": "p"}, durable=True)
    at.select_slider(key="p__theta").set_value(0.5).run()
    at.select_slider(key="p__dt").set_value(0.05).run()
    assert any("refused" in w.value for w in at.warning)
    at.button(key="p__check").click().run()
    assert at.session_state["_complete"] is False and kit.SHARED_BACKEND.writes == [] and at.warning
    at.select_slider(key="p__dt").set_value(0.025).run()
    at.radio(key="p__unit").set_value("s").run()
    at.button(key="p__check").click().run()
    assert at.session_state["_complete"] is True and at.session_state["cc8_labbook_store"]["gate_evidence"]["m8_params"]["answers"]["dt"] == 0.025


def test_the_dossier_state_view_draws_one_trace_per_dimension_of_the_learners_configuration():
    jr = kit.build_complete_journal("m8_run")
    two = copy.deepcopy(jr)
    two["gate_evidence"]["m8_dimension"]["answers"]["d"] = 2.0
    two, _ = J.normalize(two)
    persist.save_course_artifact(kit.SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, two)
    at = kit.new_component("cc8_stress_lab", {"mode": "dossier", "view": "run", "instance_id": "r"}, durable=True)
    assert len(_specs(at)[0]["data"]) == 2 and [t["name"] for t in _specs(at)[0]["data"]] == ["m0", "m1"]


# --- the full learner flow through the Mission Engine -------------------------------------------------------------------------------------------------------
def _seed_prior_evidence(upto: str) -> None:
    persist.save_course_artifact(kit.SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, kit.build_complete_journal(upto))


@pytest.mark.parametrize("mid", IDS)
def test_each_mission_is_playable_end_to_end_through_the_real_mission_engine(mid):
    if mid == "CC8-M8":
        _seed_prior_evidence("m8_hypothesis")
    at = kit.new_mission(mid, durable=True)
    from components.cognitive_computing import test_ccbench_support as bench
    from core.mission_loader import load_mission
    played = bench.play_mission_with_bench(kit, at, mid)
    total = len(load_mission("cognitive_computing", mid).stages)
    assert len(played) == total and kit.stage_index(at, mid) == total - 1 and not at.exception
    jr = at.session_state["cc8_labbook_store"]
    assert all(J.gate_passed(jr, g) for *_x, g in G.STAGES if g and g.startswith(f"m{mid[-1]}_"))
    if mid == "CC8-M8":
        assert jr["current_stage"] == J.STAGE_FINAL and all(J.arc_checks(jr).values())


def test_the_mission_engine_blocks_next_until_the_gate_validates_and_then_allows_it():
    at = kit.new_mission("CC8-M3", durable=False)
    assert kit.next_is_disabled(at, "CC8-M3")
    kit.fill_gate(at, "CC8-M3_0", "m3_zoo", {"p1": 0.1, "p2": 0.2, "const": "p1"})
    assert kit.next_is_disabled(at, "CC8-M3") and at.warning
    kit.fill_gate(at, "CC8-M3_0", "m3_zoo", kit.sheet("m3_zoo"))
    assert not kit.next_is_disabled(at, "CC8-M3")


def test_the_capstone_commit_stage_shows_the_checks_the_export_and_the_import_staging_ui():
    _seed_prior_evidence("m8_hypothesis")
    at = kit.new_mission("CC8-M8", durable=True)
    for _ in range(7):
        kit.solve_current_stage(at, "CC8-M8")
        kit.click_next(at, "CC8-M8")
    assert not at.exception
    kit.solve_current_stage(at, "CC8-M8")
    text = " ".join(m.value for m in at.markdown)
    assert "Time-window report" in text and "Export / import this arc's labbook" in text and any("arc8_time_window_baseline" in s.value for s in at.success)
    assert "never stored" in text and at.session_state["cc8_labbook_store"]["current_stage"] == J.STAGE_FINAL


# --- module hygiene ---------------------------------------------------------------------------------------------------------------------------------------------
def test_arc8_modules_use_no_dynamic_code_and_the_pure_ones_import_neither_streamlit_nor_plotly():
    banned_calls = {"eval", "exec", "compile", "__import__", "system", "popen", "Popen", "check_output"}
    for f in list(PKG.glob("cc8_*.py")):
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
    for name in ("cc8_model", "cc8_scenarios", "cc8_reference", "cc8_gates", "cc8_journal"):
        tree = ast.parse((PKG / f"{name}.py").read_text(encoding="utf-8"))
        imps = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not {"streamlit", "plotly"} & imps, name


def test_arc8_depends_on_earlier_arcs_only_through_the_frozen_generic_gate_primitives():
    allowed = {"aster_gates", "aster_testkit"}
    for f in PKG.glob("cc8_*.py"):
        assert set(re.findall(r"cognitive_computing(?:\.| import )((?:aster|cc[1-7])_?\w*)", f.read_text(encoding="utf-8"))) <= allowed, f.name


# --- a long chart title must wrap instead of being cut off in a narrow chart -----------------------------------------------------------------------------------
def test_a_long_chart_title_wraps_and_the_top_margin_grows_with_the_line_count():
    short = F._layout(F.go.Figure(), "Short title")
    long_ = F._layout(F.go.Figure(), "Retained history (shaded) and expired history (unshaded)")
    lines = long_.layout.title.text.split("<br>")
    assert short.layout.title.text == "Short title" and short.layout.margin.t == 48
    assert len(lines) == 2 and all(len(ln) <= F.TITLE_WRAP for ln in lines) and " ".join(lines) == "Retained history (shaded) and expired history (unshaded)"
    assert long_.layout.margin.t == 48 + F.TITLE_LINE_PX and long_.layout.height == short.layout.height + F.TITLE_LINE_PX


def test_every_chart_title_the_opener_draws_fits_the_wrap_width():
    at = kit.new_component("cc8_window_lab", {"mode": "window", "view": "opener", "instance_id": "w"}, durable=False)
    assert not at.exception
    titles = [json.loads(e.proto.spec)["layout"]["title"]["text"] for e in at.get("plotly_chart")]
    assert titles and all(len(ln) <= F.TITLE_WRAP for t in titles for ln in t.split("<br>"))
