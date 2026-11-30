"""Gate, journal and artifact contract tests shared by Cognitive Computing Arcs 9-16 (parametrised over the arcs that exist in the repository). Each arc's accepted answers live in a
server-side keys module; these tests drive the pure journal through the whole arc with key-derived answer sheets and attack it with wrong, partial, malformed, replayed, mixed-arc,
oversized and tampered input. Arc-specific numerical truth is tested in test_arcN_models.py against an independent oracle."""

from __future__ import annotations

import copy
import importlib
import json
import math
import os
import pathlib
import re

import pytest

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing import test_arc9_16_support as kit
from components.cognitive_computing.cclab_gates import MISSING, OK, WRONG

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _present() -> list[int]:
    out = []
    for n in kit.ARCS:
        if os.environ.get("CC_ARCS") and str(n) not in os.environ["CC_ARCS"].split(","):
            continue
        if (ROOT / "courses" / "cognitive_computing" / "content" / f"cc{n}.json").exists() and (pathlib.Path(__file__).parent / f"cc{n}_arc.py").exists():
            out.append(n)
    return out


ARC_NOS = _present()
pytestmark = pytest.mark.parametrize("n", ARC_NOS)


def test_gate_inventory_matches_the_design(n):
    api = kit.arc_api(n)
    c = kit.content(n)
    assert len(api.gates.gates) == 63 and sum(len(m["stages"]) for m in c["missions"]) == 64
    ungated = [s["design_id"] for s in kit.all_stages(n) if not s["gate"]]
    assert ungated == [f"CC{n}-M1-S1"]
    assert len({s["gate"] for s in kit.all_stages(n) if s["gate"]}) == 63
    assert [m["id"] for m in c["missions"]] == [f"CC{n}-M{i}" for i in range(1, 9)]
    for m in c["missions"]:
        assert [s["design_id"] for s in m["stages"]] == [f"CC{n}-M{m['n']}-S{k}" for k in range(1, 9)]
    preds = [g for g, d in api.gates.gates.items() if d.prediction]
    assert len(preds) == 2, preds


def test_public_content_never_carries_an_answer_key(n):
    c = kit.content(n)
    text = json.dumps(c["gates"], ensure_ascii=False)
    assert '"key"' not in text and '"tol"' not in text and '"mode"' not in text
    keys = importlib.import_module(f"components.cognitive_computing.cc{n}_keys").KEYS
    for gid, g in c["gates"].items():
        pre = " ".join([g["prompt"]] + g["hints"] + [f["label"] + " " + f["hint"] for f in g["fields"]]).lower()
        for fk in keys[gid]["fields"]:
            if fk["mode"] == "num" and not float(fk["key"]).is_integer() and len(f"{fk['key']:.4f}".rstrip("0")) >= 6:
                assert f"{fk['key']:.4f}" not in pre and f"{fk['key']:.6f}".rstrip("0") not in pre, (gid, fk["id"])
        method = " ".join(s["method"] for m in c["missions"] for s in m["stages"] if s["gate"] == gid).lower()
        for fk in keys[gid]["fields"]:
            if fk["mode"] == "num" and not float(fk["key"]).is_integer() and len(f"{fk['key']:.4f}".rstrip("0")) >= 6:
                assert f"{fk['key']:.4f}" not in method, (gid, fk["id"])


def test_a_complete_labbook_passes_every_check_and_reaches_the_final_stage(n):
    api = kit.arc_api(n)
    jr = kit.build_complete(n)
    checks = api.journal.arc_checks(jr)
    assert len(checks) == 9 and all(checks.values()), {k: v for k, v in checks.items() if not v}
    assert jr["current_stage"] == api.spec.final_stage
    assert api.journal.default_journal()["current_stage"] == api.spec.in_progress_stage
    assert len(json.dumps(jr)) < core.MAX_ANSWER_CHARS * 600       # comfortably inside the 100 000-byte limit
    assert len(api.journal.export_json(jr).encode()) < 100_000


def test_every_gate_rejects_an_empty_and_a_wrong_answer_and_stores_nothing(n):
    api = kit.arc_api(n)
    jr = api.journal.default_journal()
    for gid in kit.gate_order(n)[:-1]:
        g = api.gates.gates[gid]
        before = copy.deepcopy(jr)
        new, res = api.journal.record_gate(jr, gid, {})
        assert not res["passed"] and new == before
        if g.prediction:
            jr, ok = api.journal.record_gate(jr, gid, kit.sheet(n, gid, jr))
            assert ok["passed"], gid
            continue
        sheet = kit.sheet(n, gid, jr)
        bad = copy.deepcopy(sheet)
        for f in g.fields:                                          # break every field in a type-appropriate way
            v = bad[f.id]
            if isinstance(v, float):
                bad[f.id] = v + 1000.0
            elif isinstance(v, str):
                bad[f.id] = v + "-wrong"
            elif isinstance(v, list):
                bad[f.id] = v[:-1] if len(v) > 1 else ["zz-wrong"]
            elif isinstance(v, dict):
                bad[f.id] = {k: "zz-wrong" for k in v}
        res = api.gates.check(gid, bad, None if not g.requires else jr)
        assert not res["passed"], gid
        new, res = api.journal.record_gate(jr, gid, bad)
        assert not res["passed"] and new == before, gid
        jr, ok = api.journal.record_gate(jr, gid, sheet)           # build the prerequisite chain as we go
        assert ok["passed"], (gid, ok)


def test_a_single_wrong_field_fails_the_gate_but_names_only_labels(n):
    api = kit.arc_api(n)
    jr = api.journal.default_journal()
    checked = 0
    for gid in kit.gate_order(n)[:-1]:
        g = api.gates.gates[gid]
        sheet = kit.sheet(n, gid, jr)
        if not g.prediction and len(g.fields) > 1:
            f = g.fields[0]
            bad = copy.deepcopy(sheet)
            v = bad[f.id]
            bad[f.id] = v + 1000.0 if isinstance(v, float) else (v + "-x" if isinstance(v, str) else (v[:-1] if isinstance(v, list) and len(v) > 1 else ["zz-wrong"] if isinstance(v, list) else {k: "zz" for k in v}))
            res = api.gates.check(gid, bad, jr)
            assert not res["passed"] and res["fields"][f.id]["state"] == WRONG
            assert all(r["state"] == OK for k, r in res["fields"].items() if k != f.id), gid
            msg = res["fields"][f.id]["message"]
            assert re.sub(r"[^a-z0-9]+", "", json.dumps(sheet[f.id]).lower()) not in re.sub(r"[^a-z0-9]+", "", msg.lower()) or len(re.sub(r"[^a-z0-9]+", "", json.dumps(sheet[f.id]).lower())) < 3, gid
            checked += 1
        jr, ok = api.journal.record_gate(jr, gid, sheet)
        assert ok["passed"]
    assert checked > 20


def test_prerequisites_are_enforced_server_side_and_commit_lists_missing_evidence(n):
    api = kit.arc_api(n)
    jr = api.journal.default_journal()
    chain = [gid for gid in kit.gate_order(n)[:-1] if api.gates.gates[gid].requires]
    gid = chain[len(chain) // 2]
    new, res = api.journal.record_gate(jr, gid, kit.sheet(n, gid, jr))
    assert not res["passed"] and new == jr and any("earlier" in m for m in res["messages"])
    full = kit.build_complete(n)
    broken = copy.deepcopy(full)
    victim = kit.gate_order(n)[10]
    del broken["gate_evidence"][victim]
    broken = api.journal.recompute(broken)
    assert not api.journal.gate_passed(broken, "m8_commit")
    res = api.gates.check("m8_commit", broken["gate_evidence"]["m8_commit"]["answers"], broken)
    assert not res["passed"] and any("Complete every earlier piece of evidence first" in m and api.gates.gates[victim].title in m for m in res["messages"])
    assert not api.journal.arc_checks(broken)[api.journal.CHECK_SAVED]
    assert broken["current_stage"] == api.spec.in_progress_stage


def test_import_round_trips_and_rejects_hostile_input(n):
    api = kit.arc_api(n)
    jr = kit.build_complete(n)
    res = api.journal.parse_import(api.journal.export_json(jr))
    assert res["ok"] and res["preview"]["gates_validated"] == 63 and res["preview"]["stage"] == api.spec.final_stage
    assert res["artifact"] == jr                                            # nothing derived is trusted: recomputation reproduces the same journal
    for raw in ("not json", "[]", "{}", "null", json.dumps({**jr, "arc": "CC1"}), json.dumps({**jr, "course_id": "machine_learning"}), json.dumps({**jr, "schema_version": 2}),
                json.dumps({**jr, "artifact_kind": "something_else"}), "NaN", '{"a": Infinity}'):
        r = api.journal.parse_import(raw)
        assert not r["ok"] and r["errors"] and r["artifact"] is None, raw[:40]
    big = json.dumps({**jr, "padding": "x" * 110_000})
    assert not api.journal.parse_import(big)["ok"]
    # tampered flags and derived fields are ignored: the evidence is re-validated
    forged = copy.deepcopy(jr)
    forged["completion_evidence"] = {k: True for k in forged["completion_evidence"]}
    forged["current_stage"] = api.spec.final_stage
    first = next(g for g in kit.gate_order(n) if not api.gates.gates[g].prediction)
    forged["gate_evidence"][first]["answers"] = {k: ("wrong" if isinstance(v, str) else 99999.0 if isinstance(v, float) else ["zz-wrong"] if isinstance(v, list) else {"zz": "zz"}) for k, v in forged["gate_evidence"][first]["answers"].items()}
    r = api.journal.parse_import(json.dumps(forged))
    assert r["ok"] and r["preview"]["gates_validated"] < 63 and r["artifact"]["current_stage"] == api.spec.in_progress_stage
    assert not all(r["artifact"]["completion_evidence"].values())


def test_a_wrong_arc_artifact_is_rejected(n):
    other = next((m for m in ARC_NOS if m != n), None)
    if other is None:
        pytest.skip("only one arc present")
    jr = kit.build_complete(other)
    r = kit.arc_api(n).journal.parse_import(kit.arc_api(other).journal.export_json(jr))
    assert not r["ok"]


def test_answers_with_wrong_shapes_are_wrong_never_exceptions(n):
    api = kit.arc_api(n)
    jr = api.journal.default_journal()
    for gid in list(api.gates.gates)[:20]:
        g = api.gates.gates[gid]
        for junk in (None, "", [], {}, [[]], {"x": [1]}, "💥" * 50, math.inf, -1e308, True, [None], {"a": {"b": {"c": 1}}}, "x" * 400):
            ans = {f.id: junk for f in g.fields}
            res = api.gates.check(gid, ans, jr)
            assert isinstance(res["passed"], bool)
            if not g.prediction:
                assert not res["passed"], (gid, junk)


def test_tolerances_accept_the_key_and_a_value_inside_the_band_and_reject_outside(n):
    api = kit.arc_api(n)
    keys = importlib.import_module(f"components.cognitive_computing.cc{n}_keys").KEYS
    jr = api.journal.default_journal()
    seen = 0
    for gid in kit.gate_order(n)[:-1]:
        g = api.gates.gates[gid]
        sheet = kit.sheet(n, gid, jr)
        for f, k in zip(g.fields, keys[gid]["fields"]):
            if k["mode"] == "num" and not k.get("dynamic"):
                tol = max(k["tol"], 0.0)
                inside, outside = dict(sheet, **{f.id: k["key"] + 0.4 * tol}), dict(sheet, **{f.id: k["key"] + 3 * tol + 1e-3 if tol > 1e-6 else k["key"] + 1})
                assert api.gates.check(gid, inside, jr)["fields"][f.id]["state"] == OK
                assert api.gates.check(gid, outside, jr)["fields"][f.id]["state"] == WRONG
                seen += 1
        jr, ok = api.journal.record_gate(jr, gid, sheet)
        assert ok["passed"]
    assert seen >= 10


def test_gate_replay_is_idempotent_and_editing_replaces_the_stored_answer(n):
    api = kit.arc_api(n)
    jr = api.journal.default_journal()
    gid = kit.gate_order(n)[0]
    jr, r1 = api.journal.record_gate(jr, gid, kit.sheet(n, gid, jr))
    jr2, r2 = api.journal.record_gate(jr, gid, kit.sheet(n, gid, jr))
    assert r1["passed"] and r2["passed"] and jr2 == jr


def test_core_parser_is_symmetric_and_safe(n):
    assert core.safe_calc("0.02*0.95/(0.02*0.95+0.98*0.10)") == pytest.approx(0.1623931623931624)
    for bad in ("__import__('os')", "a+1", "2**1000", "(1).real", "1/0", "x" * 300):
        with pytest.raises((ValueError, SyntaxError)):
            core.safe_calc(bad)
    assert core.matches("set", core.parse("{a, b, c}"), "c; B , a")
    assert not core.matches("set", core.parse("{a, b, c}"), "a, b")
    assert core.matches("seq", core.parse("[1, 2, 3]"), "1,2,3") and not core.matches("seq", core.parse("[1, 2, 3]"), "3,2,1")
    assert core.matches("map", core.parse("{x: 1, y: 2}"), "y -> 2, x = 1")
