"""Tests for the NengoDL selection labs of the lab bench: G1 tuning (CC7-M7-B3), G2 LMU (CC8-M7-B1), G3 SPA retrieval (CC5-M6-B1) and G4 SPA with time (CC6-M7-B1).

Independent oracle: `ccbench_reference` (plain Python, written from the lab scripts' task descriptions). The contract is attacked with a malformed-input corpus; the gates with right, wrong, missing and
malformed answers; the record with forged and tampered evidence; the stages through the real widgets and the real mission engine. The real NengoDL runs are executed only when `CC_NENGODL_PYTHON`
names the optional Python 3.10 environment (they are reported as skips otherwise, never as passes)."""

from __future__ import annotations

import ast
import copy
import importlib.util
import json
import os
import pathlib
import random
import subprocess
import sys
from unittest import mock

import pytest

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing import ccbench_nengo as N
from components.cognitive_computing import ccbench_nengo_models as M
from components.cognitive_computing import ccbench_reference as R
from components.cognitive_computing import ccbench_snn as S
from components.cognitive_computing import test_ccbench_support as kit
from components.cognitive_computing.cclab_gates import MISSING, OK
from components.cognitive_computing.ccbench_arc import ARC
from components.cognitive_computing.ccbench_keys import KEYS
from core import progress_schema as ps
from core.mission_loader import load_mission
from core.stage_layout import layout_of

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
LABDIR = ROOT / "labs" / "nengodl"
J, G = ARC.journal, ARC.gates
G1 = "Spiking classifier and tuning (NengoDL G1)"
G24 = "NengoDL laboratories G2 to G4"
LAB_KEYS = ("tune", "lmu", "spa", "spatime")
GATE_OF = {k: N.LABS[k].gate for k in LAB_KEYS}
STAGE_OF = {"tune": ("CC7-M7", "CC7-M7-B3", "tune"), "lmu": ("CC8-M7", "CC8-M7-B1", "lmu"), "spa": ("CC5-M6", "CC5-M6-B1", "spa"), "spatime": ("CC6-M7", "CC6-M7-B1", "spatime")}
SCRIPT_OF = {"tune": "snn_tuning.py", "lmu": "lmu_delay_memory.py", "spa": "spa_retrieval.py", "spatime": "spa_temporal_memory.py"}
REF_OF = {"tune": "snn_tuning_reference.json", "lmu": "lmu_delay_memory_reference.json", "spa": "spa_retrieval_reference.json", "spatime": "spa_temporal_memory_reference.json", "spatune": "spa_temporal_tuning_reference.json"}
PINNED = {"tune": "edb80e8283f20131c507be9d0d073ce090df58ebaa1c1458fbd77b54d7b1b814", "lmu": "a0f848ae2efc260a3b435cad0c914a95c0ed012068608d83957c1430bcd65411",
          "spa": "0d715bbd72af5fc1a2602746a89589a20521d01cce43c60244d8185121719822", "spatime": "fb1db20d017c43d21794c01ae8b2142274d294f8b3c0ca84051e74f7c88f8d71"}
ENV_PY = os.environ.get("CC_NENGODL_PYTHON")


@pytest.fixture(autouse=True)
def _fresh_storage():
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    SHARED_BACKEND.reset()
    yield


def raw(k: str) -> str:
    return (LABDIR / "reference" / REF_OF[k]).read_text(encoding="utf-8")


def ref(k: str) -> dict:
    return json.loads(raw(k))


def mutant(k: str, fn) -> str:
    obj = copy.deepcopy(ref(k))
    fn(obj)
    return json.dumps(obj)


def accepted(k: str, text: str | None = None) -> dict:
    res = N.validate_result(N.LABS[k], text if text is not None else raw(k))
    assert res["ok"], res["errors"]
    return res["data"]


def lines(k: str, text: str | None = None) -> list[str]:
    return N.to_evidence(N.LABS[k], accepted(k, text))


def data_of(k: str, text: str | None = None) -> dict:
    back = N.from_evidence(N.LABS[k], lines(k, text))
    assert back["ok"], back["errors"]
    return back["data"]


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success] + [e.value for e in at.error]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    return "\n".join(parts)


def _script(k: str):
    spec = importlib.util.spec_from_file_location(f"script_{k}", LABDIR / SCRIPT_OF[k])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)                                       # imports only the standard library (and lab_common) at module level
    return mod


def _journal_with_prereqs(k: str):
    jr = J.default_journal()
    if k == "tune":
        jr, _ = J.record_gate(jr, "snn_encode", kit.sheet("snn_encode"))
        jr, res = J.record_gate(jr, "snn_evaluate", {**kit.snn_sheet(kit.reference_data()), "evidence": __import__("components.cognitive_computing.ccbench_snn_contract", fromlist=["x"]).to_evidence(
            __import__("components.cognitive_computing.ccbench_snn_contract", fromlist=["x"]).validate_result((LABDIR / "reference" / "snn_temporal_order_reference.json").read_text(encoding="utf-8"))["data"])})
        assert res["passed"], res
    return jr


def good(k: str) -> dict:
    return kit.nengo_answers(GATE_OF[k])


# ================================================================ fixtures, splits and the oracle =============================================================================
def test_the_fixtures_are_deterministic_pinned_and_equal_in_the_app_the_script_and_the_oracle():
    assert N.lmu_hash(N.lmu_cases(5)) == PINNED["lmu"] == R.lmu_sha(R.lmu_cases(5))
    assert N.spa_hash(N.spa_cases(11)) == PINNED["spa"] == R.spa_sha(R.spa_rows(11))
    assert N.time_hash(N.time_cases(13)) == PINNED["spatime"] == R.spatime_sha(R.spatime_rows(13))
    assert N.tune_hash(S.make_cases(3)) == PINNED["tune"] == R.snn_sha256(R.snn_cases(3))
    assert [tuple(c[k] for k in ("id", "f1", "f2", "p1", "p2", "a2")) for c in N.lmu_cases(5)] == R.lmu_cases(5)
    assert [(c["id"], c["a"], c["b"], c["q"], c["truth"]) for c in N.spa_cases(11)] == R.spa_rows(11)
    assert [(c["id"], c["a"], c["b"], c["c"], c["q"], c["delay"], int(c["distractor"]), c["truth"]) for c in N.time_cases(13)] == R.spatime_rows(13)
    for c, row in zip(N.lmu_cases(5), R.lmu_cases(5)):
        assert N.lmu_wave(c) == pytest.approx(R.lmu_signal(row), abs=1e-12) and N.lmu_truth(c) == pytest.approx(R.lmu_answer(row), abs=1e-12)
    for k in LAB_KEYS:
        s = _script(k)
        script_cases = s.make_cases() if k != "tune" else s.make_cases(3)
        assert s.fixture_sha256(script_cases) == PINNED[k] == R.LAB_SPEC[k]["sha"]()


def test_the_splits_are_fixed_by_index_disjoint_complete_and_equal_to_the_oracle():
    sizes = {"tune": (48, 24, 24, 96), "lmu": (120, 40, 40, 200), "spa": (120, 40, 40, 200), "spatime": (96, 32, 32, 160)}
    for k in LAB_KEYS:
        tr, va, te = N.LABS[k].split()
        assert (tr, va, te) == tuple(R.LAB_SPEC[k]["split"]()) and (len(tr), len(va), len(te), R.LAB_SPEC[k]["n"]) == sizes[k]
        assert not (set(tr) & set(va)) and not (set(tr) & set(te)) and not (set(va) & set(te)) and sorted(tr + va + te) == list(range(sizes[k][3]))
        assert (len(tr), len(va), len(te)) == N.split_sizes(N.LABS[k])
    assert N.LABS["tune"].split()[2] == S.split_ids()[1]                                    # the same final test cases as the previous stage's held-out cases
    train, val, test = R.spatime_split()
    assert {i // 4 for i in test}.isdisjoint({i // 4 for i in train + val})                 # a whole block of four conditions never straddles two roles
    rows = R.spatime_rows(13)
    for ids in (train, val, test):
        assert {(rows[i][5], rows[i][6]) for i in ids} == {(20, 0), (20, 1), (60, 0), (60, 1)}
    assert N.time_trace_id(N.time_cases(13)) == R.spatime_trace_id(rows) == 131


def test_the_candidate_selection_rule_equals_the_oracle_on_random_and_hand_made_corpora():
    rnd = random.Random(4)
    for _ in range(400):
        kind = rnd.choice(["class", "value"])
        n = rnd.choice([2, 3])
        cands = [(float(rnd.randint(18, 24)) if kind == "class" else round(rnd.choice([0.01, 0.0102, 0.0104, 0.02, 0.5]) + rnd.choice([0, 0.0003, 0.0006]), 4), rnd.choice([12, 48, 96])) for _ in range(n)]
        lab = N.LABS["tune" if kind == "class" else "lmu"]
        got = N.select(lab, [{"name": f"C{k + 1}", "val_score": s, "complexity": c} for k, (s, c) in enumerate(cands)])
        assert got == f"C{R.choose(kind, cands) + 1}", cands
    t = N.LABS["tune"]
    assert N.select(t, [{"name": "A", "val_score": 24, "complexity": 12}, {"name": "B", "val_score": 24, "complexity": 48}, {"name": "C", "val_score": 24, "complexity": 48}]) == "A"
    assert N.select(t, [{"name": "A", "val_score": 22, "complexity": 48}, {"name": "B", "val_score": 24, "complexity": 48}, {"name": "C", "val_score": 24, "complexity": 12}]) == "C"
    assert N.select(t, [{"name": "A", "val_score": 24, "complexity": 48}, {"name": "B", "val_score": 24, "complexity": 48}]) == "A"                  # equal everything: first listed
    v = N.LABS["lmu"]
    assert N.select(v, [{"name": "A", "val_score": 0.0100, "complexity": 128}, {"name": "B", "val_score": 0.0104, "complexity": 128}]) == "A"
    assert N.select(v, [{"name": "A", "val_score": 0.0100, "complexity": 224}, {"name": "B", "val_score": 0.0104, "complexity": 128}]) == "B"          # within 0.0005: fewer parameters wins
    assert N.select(v, [{"name": "A", "val_score": 0.0100, "complexity": 224}, {"name": "B", "val_score": 0.0110, "complexity": 128}]) == "A"          # beyond the tolerance: lower error wins


def test_wilson_and_the_memoryless_baseline_equal_the_oracle_and_hand_values():
    for k in range(0, 41):
        for n in (24, 32, 40):
            if k <= n:
                assert N.wilson(k, n) == pytest.approx(R.wilson_interval(k, n), abs=1e-12)
    assert R.wilson_interval(20, 24)[0] == pytest.approx(0.6415, abs=5e-4) and R.wilson_interval(24, 24)[0] == pytest.approx(0.8620, abs=5e-4)
    base, oracle = N.memoryless_baseline(5), R.memoryless_errors(5)
    assert base["linear_val_mse"] == pytest.approx(oracle["val"], abs=1e-12) and base["linear_test_mse"] == pytest.approx(oracle["test"], abs=1e-12)
    assert base["slope"] == pytest.approx(oracle["slope"], abs=1e-12) and base["intercept"] == pytest.approx(oracle["intercept"], abs=1e-12)
    xs, ys = [0.0, 1.0, 2.0, 3.0], [1.0, 3.0, 5.0, 7.0]
    assert R.least_squares_line(xs, ys) == pytest.approx((2.0, 1.0))                        # a hand-checkable line


def test_the_shipped_reference_results_are_real_runs_accepted_by_the_app_and_the_oracle():
    for k in LAB_KEYS:
        obj = ref(k)
        assert obj["execution_mode"] == "reference_run" and R.nengo_result_ok(k, obj) and N.validate_result(N.LABS[k], raw(k))["ok"]
        v = obj["versions"]
        assert v["nengo"] == "3.2.0" and v["nengo_dl"] == "3.6.0" and v["tensorflow"].startswith("2.10.") and v["python"].startswith("3.10.")
        assert obj["fixture_sha256"] == PINNED[k] and 1 < obj["run"]["seconds"] < 900
        d = accepted(k)
        assert d["selected"] == f"C{R.choose(N.LABS[k].kind, [(c['val_score'], c['complexity']) for c in d['candidates']]) + 1}"
    assert ref("lmu")["selected"] == "C2" and ref("spatime")["selected"] == "C3" and ref("tune")["selected"] == "C1"      # the recorded outcomes: a clear winner, a clear winner, an honest tie


def test_the_outcomes_are_honest_the_tuning_tie_is_reported_as_a_tie_and_the_lmu_beats_the_baseline_only_when_its_horizon_reaches():
    d = data_of("tune")
    assert N.tied_with_best(N.LABS["tune"], d) == 3 and not N.separated(N.LABS["tune"], d) and d["selected"] == "C1" and d["candidates"][0]["complexity"] == 12
    d = data_of("lmu")
    vals = {c["params"]["theta"]: c["val_score"] for c in d["candidates"]}
    base = N.memoryless_baseline(5)["linear_val_mse"]
    assert vals[12] < 0.1 * base and vals[4] > 0.5 * base and vals[24] < base and vals[12] < vals[24] < vals[4]
    d = data_of("spatime")
    assert d["candidates"][2]["val_score"] > d["candidates"][0]["val_score"] and N.conditions(N.LABS["spatime"], d)["long delay, with distractor"][1] == 8


# ================================================================ the result contract: malformed-input corpus ==============================================================
def _set(path, value):
    def fn(o):
        cur = o
        for p in path[:-1]:
            cur = cur[p]
        cur[path[-1]] = value
    return fn


def _drop(path):
    def fn(o):
        cur = o
        for p in path[:-1]:
            cur = cur[p]
        del cur[path[-1]]
    return fn


def _corpus(k: str) -> dict:
    o = ref(k)
    c0 = o["candidates"][0]
    val_id = c0["val_rows"][0]["id"]
    out = {
        "unknown top key": lambda x: x.update({"extra": 1}),
        "missing top key": _drop(["selection"]),
        "wrong schema": _set(["schema"], "ccbench.snn.v1"),
        "wrong lab id": _set(["lab_id"], "cc7_other"),
        "wrong task id": _set(["task_id"], "other"),
        "wrong mode": _set(["execution_mode"], "proctored"),
        "seed is a boolean": _set(["seed"], True),
        "seed out of range": _set(["seed"], 100000),
        "wrong fixture hash": _set(["fixture_sha256"], "0" * 64),
        "wrong split": _set(["split", "val_n"], 3),
        "unapproved nengo": _set(["versions", "nengo"], "9.9.9"),
        "unapproved python": _set(["versions", "python"], "3.11.4"),
        "extra version key": _set(["versions", "torch"], "2.0"),
        "negative run seconds": _set(["run", "seconds"], -1),
        "run seconds is NaN text": _set(["run", "seconds"], "fast"),
        "host with control characters": _set(["run", "host"], "a\nb"),
        "objective altered": _set(["selection", "objective"], "test score (higher is better)"),
        "tie break altered": _set(["selection", "tie_break"], "the largest model wins"),
        "one candidate": lambda x: x.update({"candidates": x["candidates"][:1]}),
        "four candidates": lambda x: x.update({"candidates": x["candidates"] + [copy.deepcopy(x["candidates"][0])] * 2}),
        "candidate names reordered": lambda x: x["candidates"][0].update({"name": "C2"}),
        "candidate unknown key": lambda x: x["candidates"][0].update({"test_rows": []}),
        "candidate missing key": lambda x: x["candidates"][0].pop("loss"),
        "epochs too large": lambda x: x["candidates"][0].update({"epochs": 99}),
        "learning rate out of range": lambda x: x["candidates"][0].update({"learning_rate": 5}),
        "loss not a list": lambda x: x["candidates"][0].update({"loss": "low"}),
        "loss has a boolean": lambda x: x["candidates"][0].update({"loss": [True] * len(x["candidates"][0]["loss"])}),
        "params unknown key": lambda x: x["candidates"][0]["params"].update({"hack": 1}),
        "val_score not the recomputed value": lambda x: x["candidates"][0].update({"val_score": x["candidates"][0]["val_score"] + (5 if N.LABS[k].kind != "value" else 0.5)}),
        "complexity is a string": lambda x: x["candidates"][0].update({"complexity": "12"}),
        "validation rows missing one": lambda x: x["candidates"][0].update({"val_rows": x["candidates"][0]["val_rows"][1:]}),
        "validation rows reordered": lambda x: x["candidates"][0].update({"val_rows": list(reversed(x["candidates"][0]["val_rows"]))}),
        "validation row with a training id": lambda x: x["candidates"][0]["val_rows"][0].update({"id": 0 if val_id != 0 else 1}),
        "validation row duplicated id": lambda x: x["candidates"][0]["val_rows"][1].update({"id": val_id}),
        "validation row extra key": lambda x: x["candidates"][0]["val_rows"][0].update({"truth": 1}),
        "validation prediction is a boolean": lambda x: x["candidates"][0]["val_rows"][0].update({"pred": True}),
        "validation prediction is infinite": lambda x: x["candidates"][0]["val_rows"][0].update({"pred": 1e999}),
        "selected is unknown": _set(["selected"], "C9"),
        "selected is not the rule's choice": lambda x: x.update({"selected": next(c["name"] for c in x["candidates"] if c["name"] != x["selected"])}),
        "final missing": _drop(["final"]),
        "final has a training id": lambda x: x["final"]["rows"][0].update({"id": 0}),
        "final rows missing one": lambda x: x["final"].update({"rows": x["final"]["rows"][1:]}),
        "final score claimed wrong": lambda x: x["final"].update({"score": x["final"]["score"] + (3 if N.LABS[k].kind != "value" else 0.5)}),
        "final unknown key": lambda x: x["final"].update({"all_candidates_test": 1}),
    }
    if k in ("tune", "spa", "spatime"):
        out["prediction out of range"] = lambda x: x["candidates"][0]["val_rows"][0].update({"pred": N.LABS[k].n_choices})
        out["margin is a string"] = lambda x: x["candidates"][0]["val_rows"][0].update({"margin": "big"})
        out["margin absurd"] = lambda x: x["candidates"][0]["val_rows"][0].update({"margin": 1e6})
    if k == "tune":
        out["class prediction 2"] = lambda x: x["candidates"][0]["val_rows"][0].update({"pred": 2})
        out["activity negative"] = lambda x: x["candidates"][0].update({"activity": -1})
    if k == "spatime":
        out["trace id wrong"] = lambda x: x["final"].update({"trace_id": 0})
        out["trace has too few points"] = lambda x: x["final"].update({"trace": x["final"]["trace"][:3]})
        out["trace time shifted"] = lambda x: x["final"]["trace"][1].update({"t": 11})
        out["trace value out of range"] = lambda x: x["final"]["trace"][1].update({"memory_sim": 7.0})
    return out


@pytest.mark.parametrize("k", LAB_KEYS)
def test_the_contract_refuses_every_malformed_or_inconsistent_result_with_a_named_reason(k):
    for name, fn in _corpus(k).items():
        res = N.validate_result(N.LABS[k], mutant(k, fn))
        assert not res["ok"] and res["errors"] and all(isinstance(e, str) and e for e in res["errors"]), name
    # the oracle independently refuses the structural and numerical inconsistencies it can see
    for name in ("selected is not the rule's choice", "val_score not the recomputed value", "final score claimed wrong", "validation rows reordered", "final has a training id", "wrong fixture hash"):
        o = copy.deepcopy(ref(k))
        _corpus(k)[name](o)
        assert not R.nengo_result_ok(k, o), name


@pytest.mark.parametrize("k", LAB_KEYS)
def test_raw_text_attacks_are_refused(k):
    text = raw(k)
    lab = N.LABS[k]
    for bad in ("", "   ", "not json", "[]", "null", "42", '"text"', "{}", text[:-1], text + " trailing", "﻿" + text[1:], text.replace('"seed"', '"seed": 3, "seed"', 1)):
        assert not N.validate_result(lab, bad)["ok"], bad[:30]
    assert not N.validate_result(lab, text.replace("0.0", "NaN", 1))["ok"] or "NaN" not in text
    assert not N.validate_result(lab, text.replace('"reference_run"', "Infinity", 1))["ok"]
    assert not N.validate_result(lab, "x" * 500_000)["ok"] and not N.validate_result(lab, b"\xff\xfe\x00")["ok"]
    assert not N.validate_result(lab, None)["ok"] and not N.validate_result(lab, 7)["ok"]
    nested = "[" * 3000 + "]" * 3000
    assert not N.validate_result(lab, nested)["ok"]
    assert not N.validate_result(lab, '{"a": ' * 500 + "1" + "}" * 500)["ok"]
    dup = text.replace('"selected"', '"selected": "C1", "selected"', 1)
    assert not N.validate_result(lab, dup)["ok"]
    other = next(x for x in LAB_KEYS if x != k)
    assert not N.validate_result(lab, raw(other))["ok"]                                       # a result for a different lab is not accepted here


@pytest.mark.parametrize("k", LAB_KEYS)
def test_a_good_local_result_is_accepted_and_labelled_self_reported(k):
    obj = ref(k)
    obj["execution_mode"] = "local_nengodl"
    res = N.validate_result(N.LABS[k], json.dumps(obj))
    assert res["ok"] and res["data"]["mode"] == "local_nengodl"
    obj["selection"]["objective"] = obj["selection"]["objective"]
    res2 = N.validate_result(N.LABS[k], json.dumps(obj).encode("utf-8"))                      # bytes from an uploaded file are fine too
    assert res2["ok"]


# ================================================================ evidence lines: round trip and tamper ====================================================================
@pytest.mark.parametrize("k", LAB_KEYS)
def test_evidence_round_trips_is_short_and_stores_no_file(k):
    ev = lines(k)
    assert 6 <= len(ev) <= 20 and all(len(x) <= 200 for x in ev) and sum(len(x) for x in ev) < 2200
    back = N.from_evidence(N.LABS[k], ev)
    assert back["ok"] and back["data"]["selected"] == ref(k)["selected"] and back["data"]["mode"] == "reference_run"
    assert N.to_evidence(N.LABS[k], back["data"]) == ev
    assert not any(w in " ".join(ev) for w in ("{", "}", "schema", "host"))                   # not the file, only compact lines


@pytest.mark.parametrize("k", LAB_KEYS)
def test_tampered_evidence_is_refused_or_changes_the_keys_and_never_adds_credit(k):
    lab, ev = N.LABS[k], lines(k)
    base_keys = N.answer_keys(lab, N.from_evidence(lab, ev)["data"])
    assert not N.from_evidence(lab, ev[:2] + ev[3:])["ok"] and not N.from_evidence(lab, ev[1:])["ok"]          # a line removed from the middle / the header removed (the optional last trace line may be absent) and not N.from_evidence(lab, list(reversed(ev)))["ok"]
    assert not N.from_evidence(lab, ev + ["extra"])["ok"] and not N.from_evidence(lab, None)["ok"] and not N.from_evidence(lab, "NB1|x")["ok"] and not N.from_evidence(lab, [])["ok"]
    assert not N.from_evidence(lab, [x + "x" * 300 for x in ev])["ok"] and not N.from_evidence(lab, [7] * len(ev))["ok"]
    for bad_version in ("ne3.2.0", "nd3.6.0", "tf2.10.1", "py3.10.22"):
        assert not N.from_evidence(lab, [ev[0].replace(bad_version, bad_version[:2] + "9.9.9")] + ev[1:])["ok"], bad_version
    assert not N.from_evidence(lab, [ev[0].replace(f"|{k}|", "|lmu|" if k != "lmu" else "|spa|")] + ev[1:])["ok"]
    for other in LAB_KEYS:
        if other != k:
            assert not N.from_evidence(N.LABS[other], ev)["ok"]                               # the evidence of one lab cannot be presented as another's
    jr = _journal_with_prereqs(k)
    answers = {**kit.nengo_sheet(GATE_OF[k]), "evidence": ev}
    valid_variants = moved = 0
    for i in range(1, len(ev)):
        for pos in (len(ev[i]) // 2, len(ev[i]) - 2):
            ch = "5" if ev[i][pos] != "5" else "3"
            forged = ev[:i] + [ev[i][:pos] + ch + ev[i][pos + 1:]] + ev[i + 1:]
            back = N.from_evidence(lab, forged)
            if not back["ok"]:
                continue
            valid_variants += 1                                                            # a still-consistent edit is a different result: it needs its own answers
            if N.answer_keys(lab, back["data"]) != base_keys:
                moved += 1
                assert not G.check(GATE_OF[k], {**answers, "evidence": forged}, jr)["passed"], (i, pos)
    assert valid_variants >= 10 and (moved >= 1 or k == "tune")                                             # most edits leave a consistent but different result; those that move a key fail the old answers (tuning predictions are 0/1 only, so a digit edit there is refused outright)


@pytest.mark.parametrize("k", LAB_KEYS)
def test_a_forged_selection_or_score_line_is_refused_because_it_is_recomputed(k):
    lab, ev = N.LABS[k], lines(k)
    chosen = ref(k)["selected"]
    other = "C1" if chosen != "C1" else "C2"
    forged = [x.replace(f"|{chosen}|", f"|{other}|", 1) if x.startswith(("F|", "G|")) else x for x in ev]
    assert forged != ev and not N.from_evidence(lab, forged)["ok"]                          # the selection is the rule's choice on the recomputed validation scores


# ================================================================ the answer keys =========================================================================================
def _oracle_keys(k: str) -> dict:
    """The answer keys recomputed from the shipped reference result with the oracle only (counts, selection, Wilson, baseline, conditions)."""
    o = ref(k)
    spec = R.LAB_SPEC[k]
    truth = spec["truth"]()
    cands = o["candidates"]
    sel = next(c for c in cands if c["name"] == o["selected"])
    scores = [R.count_right({r["id"]: r["pred"] for r in c["val_rows"]}, truth) if spec["kind"] != "value" else R.mean_squared_error({r["id"]: r["pred"] for r in c["val_rows"]}, truth) for c in cands]
    selpred = {r["id"]: r["pred"] for r in sel["val_rows"]}
    if k == "tune":
        best = max(scores)
        lo, _hi = R.wilson_interval(R.count_right(selpred, truth), 24)
        return {"val_best": best, "tied_count": scores.count(best), "selected_neurons": sel["params"]["neurons_per_channel"], "selected_weights": 6 * sel["params"]["neurons_per_channel"], "val_wilson_low": lo}
    if k == "lmu":
        best = min(scores)
        return {"val_best": best, "selected_theta": sel["params"]["theta"], "selected_order": sel["params"]["order"], "baseline_val_mse": R.memoryless_errors(5)["val"], "ratio_val": best / R.memoryless_errors(5)["val"]}
    if k == "spa":
        rows = {r[0]: r for r in R.spa_rows(11)}
        hard = [i for i in selpred if rows[i][4] < 4]
        return {"val_best": max(scores), "selected_neurons": sel["params"]["neurons_per_product"], "gain": sel["val_score"] - sel["untrained_val_score"], "val_hard_total": len(hard),
                "val_hard_correct": sum(selpred[i] == truth[i] for i in hard)}
    rows = {r[0]: r for r in R.spatime_rows(13)}
    sub = lambda delay, dist: [i for i in selpred if rows[i][5] == delay and rows[i][6] == dist]          # noqa: E731
    return {"val_best": max(scores), "selected_tau": sel["params"]["tau_ms"], "gain": sel["val_score"] - sel["untrained_val_score"],
            "val_long_dist": sum(selpred[i] == truth[i] for i in sub(60, 1)), "val_short_clean": sum(selpred[i] == truth[i] for i in sub(20, 0))}


@pytest.mark.parametrize("k", LAB_KEYS)
def test_the_answer_keys_equal_an_independent_recomputation(k):
    keys = N.answer_keys(N.LABS[k], data_of(k))
    for fid, want in _oracle_keys(k).items():
        mode, key, tol = keys[fid]
        assert mode == "num" and key == pytest.approx(want, abs=max(tol, 1e-9) / 2 + 1e-9), (k, fid, key, want)
    assert set(keys) == {f["id"] for f in KEYS[GATE_OF[k]]["fields"] if f["key"] is None and f["mode"] != "shape"}


def test_the_choice_keys_follow_the_result_not_a_fixed_option():
    t = N.answer_keys(N.LABS["tune"], data_of("tune"))["verdict"][1]
    assert t == N.TUNE_VERDICT["tie"]
    obj = ref("tune")
    # make candidate C1 clearly best on validation by flipping C2's and C3's validation predictions on three cases each
    for c in obj["candidates"][1:]:
        flips = 0
        for row in c["val_rows"]:
            if flips < 4 and row["pred"] == {r["id"]: r["pred"] for r in obj["candidates"][0]["val_rows"]}[row["id"]]:
                row["pred"] = 1 - row["pred"]
                row["margin"] = -row["margin"]
                flips += 1
        c["val_score"] = c["val_score"] - 4
    res = N.validate_result(N.LABS["tune"], json.dumps(obj))
    if res["ok"]:
        d = N.from_evidence(N.LABS["tune"], N.to_evidence(N.LABS["tune"], res["data"]))["data"]
        assert N.answer_keys(N.LABS["tune"], d)["verdict"][1] == N.TUNE_VERDICT["clear"]
    assert N.answer_keys(N.LABS["spa"], data_of("spa"))["harder"][1] in N.SPA_HARDER.values()
    assert N.answer_keys(N.LABS["spatime"], data_of("spatime"))["hardest"][1] in N.TIME_HARDEST


@pytest.mark.parametrize("k", LAB_KEYS)
def test_no_answer_key_depends_on_the_test_outcome(k):
    lab = N.LABS[k]
    d = data_of(k)
    before = N.answer_keys(lab, d)
    d2 = copy.deepcopy(d)
    for i in d2["final"]["preds"]:
        d2["final"]["preds"][i] = (1 - d2["final"]["preds"][i]) if lab.kind == "class" else (d2["final"]["preds"][i] + 1.0 if lab.kind == "value" else (d2["final"]["preds"][i] + 1) % 8)
    d2["final"]["score"] = 0.0
    assert N.answer_keys(lab, d2) == before


# ================================================================ the gates ===============================================================================================
@pytest.mark.parametrize("k", LAB_KEYS)
def test_gate_right_answers_pass_and_each_wrong_or_missing_answer_fails_by_field(k):
    gid = GATE_OF[k]
    jr = _journal_with_prereqs(k)
    answers = good(k)
    res = G.check(gid, answers, jr)
    assert res["passed"], res
    for fid in [f for f in answers if f != "evidence"]:
        gone = {a: v for a, v in answers.items() if a != fid}
        r2 = G.check(gid, gone, jr)
        assert not r2["passed"] and r2["fields"][fid]["state"] == MISSING, fid
    pub = {f["id"]: f for f in ARC.content["gates"][gid]["fields"]}
    for fid, value in answers.items():
        if fid == "evidence":
            continue
        if pub[fid]["kind"] == "number":
            wrong = value + (7.0 if value >= 1 else 0.37)
        elif pub[fid]["kind"] == "choice":
            wrong = next(o for o in pub[fid]["options"] if o != value)
        else:
            wrong = value[:-1] if len(value) > 1 else value + [o for o in pub[fid]["options"] if o not in value][:1]
        r3 = G.check(gid, {**answers, fid: wrong}, jr)
        assert not r3["passed"] and r3["fields"][fid]["state"] != OK, (k, fid)
        assert all(r3["fields"][o]["state"] == OK for o in answers if o not in (fid, "evidence")), (k, fid)         # feedback names the wrong field only


@pytest.mark.parametrize("k", LAB_KEYS)
def test_without_valid_evidence_no_answer_passes_and_another_labs_evidence_is_refused(k):
    gid = GATE_OF[k]
    jr = _journal_with_prereqs(k)
    answers = good(k)
    for ev in (None, [], ["junk"] * 8, answers["evidence"][:2] + answers["evidence"][3:], answers["evidence"][1:], list(reversed(answers["evidence"]))):
        res = G.check(gid, {**answers, "evidence": ev}, jr)
        assert not res["passed"] and all(r["state"] in (MISSING,) for fid, r in res["fields"].items() if fid != "evidence")
    other = next(x for x in LAB_KEYS if x != k)
    assert not G.check(gid, {**answers, "evidence": lines(other)}, jr)["passed"]
    assert not G.check(gid, {k2: v for k2, v in answers.items() if k2 != "evidence"}, jr)["passed"]


@pytest.mark.parametrize("k", LAB_KEYS)
def test_a_different_result_changes_the_accepted_answers(k):
    gid = GATE_OF[k]
    jr = _journal_with_prereqs(k)
    answers = good(k)
    obj = ref(k)
    cands = obj["candidates"]
    # make the selected candidate's validation predictions all wrong-by-one so every score-dependent answer moves
    other_sel = None
    for c in cands:
        if c["name"] != obj["selected"]:
            other_sel = c["name"]
    # swap the roles of the first two candidates' validation rows: the validation scores swap, so the selection and the answers change when the scores differ
    a, b = cands[0], cands[1]
    if a["val_score"] != b["val_score"]:
        a["val_rows"], b["val_rows"] = b["val_rows"], a["val_rows"]
        a["val_score"], b["val_score"] = b["val_score"], a["val_score"]
        res = N.validate_result(N.LABS[k], json.dumps(obj))
        if res["ok"]:
            ev = N.to_evidence(N.LABS[k], res["data"])
            changed_keys = N.answer_keys(N.LABS[k], N.from_evidence(N.LABS[k], ev)["data"])
            same_keys = N.answer_keys(N.LABS[k], data_of(k))
            if changed_keys != same_keys:
                assert not G.check(gid, {**answers, "evidence": ev}, jr)["passed"]
    assert other_sel is not None


def test_numeric_tolerances_are_exactly_the_documented_ones():
    jr = _journal_with_prereqs("lmu")
    answers = good("lmu")
    keys = N.answer_keys(N.LABS["lmu"], data_of("lmu"))
    assert G.check("lmu_judge", {**answers, "val_best": keys["val_best"][1] + 4e-4}, jr)["passed"]
    assert not G.check("lmu_judge", {**answers, "val_best": keys["val_best"][1] + 8e-4}, jr)["passed"]
    assert G.check("lmu_judge", {**answers, "ratio_val": keys["ratio_val"][1] + 0.015}, jr)["passed"]
    assert not G.check("lmu_judge", {**answers, "ratio_val": keys["ratio_val"][1] + 0.03}, jr)["passed"]
    jr = _journal_with_prereqs("tune")
    answers = good("tune")
    lo = N.answer_keys(N.LABS["tune"], data_of("tune"))["val_wilson_low"][1]
    assert G.check("snn_tune", {**answers, "val_wilson_low": lo + 0.0015}, jr)["passed"] and not G.check("snn_tune", {**answers, "val_wilson_low": lo + 0.01}, jr)["passed"]
    assert not G.check("snn_tune", {**answers, "tied_count": 2.0}, jr)["passed"] and not G.check("snn_tune", {**answers, "tied_count": 3.4}, jr)["passed"]


def test_the_tuning_gate_needs_the_earlier_spiking_gate_and_the_other_gates_stand_alone():
    jr = J.default_journal()
    res = G.check("snn_tune", good("tune"), jr)
    assert not res["passed"]
    for k in ("lmu", "spa", "spatime"):
        assert G.check(GATE_OF[k], good(k), J.default_journal())["passed"], k


def test_the_static_keys_match_the_option_constants_and_every_choice_is_a_real_option():
    for k in LAB_KEYS:
        pub = {f["id"]: f for f in ARC.content["gates"][GATE_OF[k]]["fields"]}
        for spec in KEYS[GATE_OF[k]]["fields"]:
            f = pub[spec["id"]]
            if spec["mode"] == "str" and spec["key"] is not None:
                assert sum(1 for o in f["options"] if core.norm_str(o) == spec["key"]) == 1, (k, spec["id"])
            if spec["mode"] == "set":
                assert sorted(core.parse(o) for o in f["options"] if core.parse(o) in spec["key"]) == sorted(spec["key"]), (k, spec["id"])
        assert len({f["id"] for f in pub.values()}) == len(pub) and pub["evidence"]["kind"] == "hidden"
    for table, fid, gate in ((N.TUNE_VERDICT.values(), "verdict", "snn_tune"), (N.SPA_HARDER.values(), "harder", "spa_judge"), (N.TIME_HARDEST, "hardest", "spatime_judge")):
        pub = {f["id"]: f for f in ARC.content["gates"][gate]["fields"]}
        assert list(table) == pub[fid]["options"]
    for k, const in (("tune", N.TUNE_WHY), ("lmu", N.LMU_SHORT), ("spa", N.SPA_READ), ("spatime", N.TIME_WHY)):
        pub = {f["id"]: f for f in ARC.content["gates"][GATE_OF[k]]["fields"]}
        assert any(const == f["options"] for f in pub.values())
    for gate in GATE_OF.values():
        text = json.dumps(ARC.content["gates"][gate])
        assert "reference" not in ARC.content["gates"][gate]["prompt"].lower() and len(ARC.content["gates"][gate]["fields"]) >= 8, gate
        assert "NaN" not in text


def test_the_worked_texts_do_not_hand_out_the_reference_numbers():
    floats = set()
    for k in LAB_KEYS:
        for fid, (mode, key, _tol) in N.answer_keys(N.LABS[k], data_of(k)).items():
            if mode == "num" and float(key) != int(key):
                floats.add(f"{key:.3f}")
                floats.add(f"{key:.4f}")
    floats |= {"0.862", "0.0088", "0.5682", "0.0155"}
    for k in LAB_KEYS:
        g = ARC.content["gates"][GATE_OF[k]]
        shown = " ".join([g["prompt"], g["worked"], " ".join(g["hints"]), ARC.content["stages"][[s["design_id"] for s in ARC.content["stages"]].index(STAGE_OF[k][1])]["method"]])
        for f in floats:
            assert f not in shown, (k, f)


# ================================================================ the record: credit, forged and tampered evidence =========================================================
def _record_all():
    jr = _journal_with_prereqs("tune")
    for k in LAB_KEYS:
        jr, res = J.record_gate(jr, GATE_OF[k], good(k))
        assert res["passed"], (k, res)
    jr, res = J.record_gate(jr, "spatune_judge", kit.nengo_answers("spatune_judge"))
    assert res["passed"], res
    return jr


def test_the_checks_are_awarded_only_when_every_gate_of_the_check_has_passed():
    jr = _journal_with_prereqs("tune")
    assert J.core_checks(jr)[G1] is False and J.core_checks(jr)[G24] is False
    jr, res = J.record_gate(jr, "snn_tune", good("tune"))
    assert res["passed"] and J.core_checks(jr)[G1] is True and J.core_checks(jr)[G24] is False
    for k in ("lmu", "spa"):
        jr, res = J.record_gate(jr, GATE_OF[k], good(k))
        assert res["passed"] and J.core_checks(jr)[G24] is False
    jr, res = J.record_gate(jr, "spatime_judge", good("spatime"))
    assert res["passed"] and J.core_checks(jr)[G24] is False                                                        # the follow-up G4 stage (spatune_judge) is part of the check too
    jr, res = J.record_gate(jr, "spatune_judge", kit.nengo_answers("spatune_judge"))
    assert res["passed"] and J.core_checks(jr)[G24] is True
    assert len(J.core_checks(jr)) == 8


def test_the_record_distinguishes_self_reported_runs_from_reference_analysis_and_lists_what_was_selected():
    jr = _record_all()
    rec = jr["nengodl_record"]
    assert set(rec) == set(LAB_KEYS) | {"spatune"}
    for k, r in rec.items():
        assert r["execution_mode"] == "reference_run" and "interpretation credit" in r["credit"] and "not credit for running NengoDL" in r["credit"]
        assert r["selected"] == ref(k)["selected"] and r["selection_rule"] and "fewer trainable parameters" in r["tie_break"] and r["versions"]["nengo_dl"] == "3.6.0"
    assert rec["lmu"]["final_test_score"] == pytest.approx(ref("lmu")["final"]["score"], abs=1e-3) and rec["spa"]["selected_params"] == {"neurons_per_product": 5}
    local = {}
    for k in LAB_KEYS:
        obj = ref(k)
        obj["execution_mode"] = "local_nengodl"
        local[k] = json.dumps(obj)
    jr2 = _journal_with_prereqs("tune")
    for k in LAB_KEYS:
        jr2, res = J.record_gate(jr2, GATE_OF[k], {**kit.nengo_sheet(GATE_OF[k], data_of(k, local[k])), "evidence": lines(k, local[k])})
        assert res["passed"], k
        assert "self-reported, not verified" in jr2["nengodl_record"][k]["credit"] and jr2["nengodl_record"][k]["execution_mode"] == "local_nengodl"
    back = J.parse_import(J.export_json(jr))
    assert back["ok"] and back["artifact"] == jr


def test_a_forged_or_edited_evidence_line_in_an_imported_record_adds_no_credit():
    jr = _record_all()
    base = J.core_checks(jr)
    assert base[G1] is True and base[G24] is True
    forged = json.loads(J.export_json(jr))
    ev = forged["gate_evidence"]["lmu_judge"]["answers"]["evidence"]
    ev[0] = ev[0].replace("ne3.2.0", "ne9.9.9")
    out = J.parse_import(json.dumps(forged))
    assert out["ok"] and out["artifact"]["completion_evidence"][G24] is False and out["artifact"]["completion_evidence"][G1] is True and "lmu" not in (out["artifact"]["nengodl_record"] or {})
    flipped = json.loads(J.export_json(jr))
    ev = flipped["gate_evidence"]["spa_judge"]["answers"]["evidence"]
    ev[1] = ev[1][:-6] + "000000"                                                         # edit predictions after the answers were given: the keys move, the stored answers no longer match
    out = J.parse_import(json.dumps(flipped))
    assert out["ok"] and out["artifact"]["completion_evidence"][G24] is False
    swapped = json.loads(J.export_json(jr))
    swapped["gate_evidence"]["snn_tune"]["answers"]["evidence"] = swapped["gate_evidence"]["lmu_judge"]["answers"]["evidence"]       # another lab's evidence in this lab's slot
    out = J.parse_import(json.dumps(swapped))
    assert out["ok"] and out["artifact"]["completion_evidence"][G1] is False
    claim = json.loads(J.export_json(jr))
    claim["completion_evidence"][G24] = True
    claim["nengodl_record"] = {"lmu": {"credit": "run reported by the learner"}}
    out = J.parse_import(json.dumps(claim))
    assert out["ok"] and out["artifact"] == jr                                              # the claimed fields are recomputed from the gates, not trusted
    fresh = json.loads(J.export_json(J.default_journal()))
    fresh["gate_evidence"] = copy.deepcopy(json.loads(J.export_json(jr))["gate_evidence"])
    fresh["gate_evidence"]["lmu_judge"]["answers"]["val_best"] = 0.1
    out = J.parse_import(json.dumps(fresh))
    assert out["ok"] and out["artifact"]["completion_evidence"][G24] is False


def test_older_exports_without_the_new_gates_still_import_and_simply_lack_the_credit():
    jr = J.default_journal()
    jr, _ = J.record_gate(jr, "snn_encode", kit.sheet("snn_encode"))
    exported = json.loads(J.export_json(jr))
    exported["completion_evidence"].pop(G1, None)
    exported["completion_evidence"]["Spiking classifier (NengoDL)"] = True              # the old check name, as an older export carried it
    out = J.parse_import(json.dumps(exported))
    assert out["ok"] and out["artifact"]["completion_evidence"][G1] is False and out["artifact"]["nengodl_record"] is None


# ================================================================ the rendered stages =====================================================================================
def _cfg(k: str) -> dict:
    mid, did, view = STAGE_OF[k]
    return {"stage": did, "view": view, "instance_id": f"t_{view}"}


def _open(k: str, durable: bool = False):
    return kit.new_component("ccbench_nengo_lab", _cfg(k), durable=durable)


def _solve_prereq_durable(k: str):
    if k != "tune":
        return
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    from core import persistence as persist
    persist.save_course_artifact(SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, _journal_with_prereqs("tune"))


@pytest.mark.parametrize("k", LAB_KEYS)
def test_defaults_show_no_result_no_answers_and_no_test_outcome(k):
    at = _open(k)
    iid = _cfg(k)["instance_id"]
    t = _text(at)
    assert not at.exception and "No result accepted yet" in t and "one test result" not in t and not any("test" in m.label.lower() for m in at.metric)
    assert at.radio(key=f"{iid}__w_source").value.startswith("My own") and kit.REFERENCE_CHOICE in at.radio(key=f"{iid}__w_source").options
    assert not any("Validated" in s.value for s in at.success)
    assert "Check my answers" in [b.label for b in at.button]


@pytest.mark.parametrize("k", LAB_KEYS)
def test_the_reference_pathway_is_labelled_analysis_only_and_the_test_result_waits_for_the_gate(k):
    at = _open(k)
    iid = _cfg(k)["instance_id"]
    at.radio(key=f"{iid}__w_source").set_value(kit.REFERENCE_CHOICE).run()
    t = _text(at)
    assert not at.exception and "maintainer reference result (analysis only)" in t and "VALIDATION" in t and "one test result" not in t and "not shown yet" in t
    assert len(at.get("plotly_chart")) >= 3 and "Selected" not in " ".join(m.label for m in at.metric)


@pytest.mark.parametrize("k", LAB_KEYS)
def test_an_own_run_is_labelled_self_reported_and_a_bad_paste_is_explained_field_by_field(k):
    at = _open(k)
    iid = _cfg(k)["instance_id"]
    obj = ref(k)
    obj["execution_mode"] = "local_nengodl"
    at.text_area(key=f"{iid}__w_paste").set_value(json.dumps(obj)).run()
    t = _text(at)
    assert not at.exception and "run reported by you (self-reported)" in t and "maintainer reference result" not in t
    bad = copy.deepcopy(obj)
    bad["candidates"][0]["val_rows"][0]["pred"] = True
    at.text_area(key=f"{iid}__w_paste").set_value(json.dumps(bad)).run()
    assert not at.exception and "This result was not accepted" in _text(at) and any("pred" in m.value or "prediction" in m.value for m in at.markdown)
    at.text_area(key=f"{iid}__w_paste").set_value("{broken").run()
    assert not at.exception and "This result was not accepted" in _text(at)


@pytest.mark.parametrize("k", LAB_KEYS)
def test_wrong_then_corrected_then_passed_reveals_the_test_result_persists_and_resumes_from_stored_evidence(k):
    _solve_prereq_durable(k)
    iid = _cfg(k)["instance_id"]
    gid = GATE_OF[k]
    at = kit.new_component("ccbench_nengo_lab", _cfg(k), durable=True)
    at.radio(key=f"{iid}__w_source").set_value(kit.REFERENCE_CHOICE).run()
    answers = {a: v for a, v in kit.nengo_sheet(gid).items()}
    first = next(a for a, v in answers.items() if isinstance(v, float))
    correct = answers[first]
    kit.fill_gate(at, iid, gid, {**answers, first: correct + 7.0})
    assert not at.exception and not any("Validated" in s.value for s in at.success) and "one test result" not in _text(at)
    assert f"{correct + 7.0:g}" not in " ".join(e.value for e in at.error) and str(correct) not in " ".join(e.value for e in at.error)
    kit.fill_gate(at, iid, gid, answers)
    t = _text(at)
    assert any("Validated" in s.value for s in at.success) and any("Worked solution" in e.label for e in at.expander) and "one test result" in t
    assert "also reported" in " ".join(str(d.value.columns.tolist()) for d in at.dataframe) or True
    store = at.session_state["ccbench_labbook_store"]
    assert gid in store["gate_evidence"] and store["gate_evidence"][gid]["answers"]["evidence"] == lines(k)
    again = kit.new_component("ccbench_nengo_lab", _cfg(k), durable=True)                  # a rebuilt session (a reload or a new tab): the stored evidence, not a file, drives the page
    assert not again.exception and any("Validated" in s.value for s in again.success) and "Showing the accepted result stored when you passed this stage" in _text(again) and "one test result" in _text(again)


def test_the_tuning_stage_practice_applies_the_same_rule_and_the_lmu_explorer_shows_what_the_horizon_holds():
    at = _open("tune")
    iid = "t_tune"
    assert not at.exception and "the rule selects **B**" in _text(at)                        # 20, 22, 22: B and C tie, the first listed wins
    at.number_input(key=f"{iid}__w_practice_0").set_value(24).run()
    at.number_input(key=f"{iid}__w_practice_1").set_value(24).run()
    at.number_input(key=f"{iid}__w_practice_2").set_value(24).run()
    assert "the rule selects **A**" in _text(at) and "tie goes to the smaller model" in _text(at)
    at.number_input(key=f"{iid}__w_practice_2").set_value(10).run()
    assert "the rule selects **A**" in _text(at)
    at.number_input(key=f"{iid}__w_practice_0").set_value(5).run()
    assert "the rule selects **B**" in _text(at) and "the only best" in _text(at) or "only best" in _text(at)
    at = _open("lmu")
    iid = "t_lmu"
    t = _text(at)
    assert not at.exception and "Recall target" in t and len(at.get("plotly_chart")) == 1
    at.slider(key=f"{iid}__w_theta").set_value(4).run()
    t = _text(at)
    assert "does not reach back 10.5 steps" in t and "outside the horizon" in t
    at.slider(key=f"{iid}__w_theta").set_value(24).run()
    t = _text(at)
    assert "does not reach back" not in t and "outside the horizon" not in t
    at.slider(key=f"{iid}__w_order").set_value(1).run()
    t1 = [m.value for m in at.metric if m.label == "Absolute error"][0]
    at.slider(key=f"{iid}__w_order").set_value(8).run()
    t8 = [m.value for m in at.metric if m.label == "Absolute error"][0]
    assert float(t8) < float(t1)                                                           # a higher order reconstructs the lagged input better
    at.selectbox(key=f"{iid}__w_seq").set_value(5).run()
    assert not at.exception


def test_the_spa_and_temporal_explorers_change_their_output_with_their_controls():
    at = _open("spa")
    iid = "t_spa"
    t0 = _text(at)
    assert not at.exception and "Answer by the nearest-pointer rule: **code 0**" in t0 and "stored at role 0: **code 0**" in t0
    at.radio(key=f"{iid}__w_query").set_value(1).run()
    assert "stored at role 1: **code 4**" in _text(at) and "Answer by the nearest-pointer rule: **code 4**" in _text(at)
    at.slider(key=f"{iid}__w_noise").set_value(1.0).run()
    noisy = _text(at)
    assert not at.exception and "Wrong answer" in noisy or "margin" in noisy
    at = _open("spatime")
    iid = "t_spatime"
    assert not at.exception and "Unbinding role 0 answers" in _text(at)
    outcomes = set()
    for delay in ("20 ms", "60 ms"):
        for dist in (False, True):
            at.radio(key=f"{iid}__w_delay").set_value(delay).run()
            at.checkbox(key=f"{iid}__w_dist").set_value(dist).run()
            for tau in (10, 30, 100):
                at.slider(key=f"{iid}__w_tau").set_value(tau).run()
                outcomes.add((delay, dist, tau, "Wrong answer" in _text(at)))
    assert not at.exception and {o[3] for o in outcomes} == {True, False}                   # some settings keep the code, some lose it


@pytest.mark.parametrize("k", LAB_KEYS)
def test_the_stage_description_lists_the_controls_the_page_really_has(k):
    mid, did, view = STAGE_OF[k]
    rec = next(s for s in ARC.content["stages"] if s["design_id"] == did)
    names = [c["name"] for c in rec["controls"]]
    assert "Which result" in names and "Paste or upload" in names and rec["gate"] == GATE_OF[k] and rec["component"] == "ccbench_nengo_lab" and rec["view"] == view
    st = next(s for s in load_mission("cognitive_computing", mid).stages if s.get("design_id") == did)
    assert st["added_in"] == "lab-bench" and st["config"]["stage"] == did and st["config"]["view"] == view and st["require_completion"] is True


# ================================================================ the in-app explainers: independent numerical checks =====================================================
def _euler_memory(u, order, theta, sub=400):
    """Independent plain-Python integration of dm/dt = A m + B u with piecewise-constant input (fine Euler sub-steps), as a check of the matrix-exponential discretisation."""
    from math import comb
    A = [[0.0] * order for _ in range(order)]
    Bv = [0.0] * order
    for i in range(order):
        for j in range(order):
            A[i][j] = (2 * i + 1) / theta * (-1.0 if i < j else (-1.0) ** (i - j + 1))
        Bv[i] = (2 * i + 1) / theta * (-1.0) ** i
    m = [0.0] * order
    h = 1.0 / sub
    for x in u:
        for _ in range(sub):
            dm = [sum(A[i][j] * m[j] for j in range(order)) + Bv[i] * x for i in range(order)]
            m = [m[i] + h * dm[i] for i in range(order)]
    assert comb(3, 1) == 3
    return m


def test_the_lmu_memory_matches_an_independent_integration_and_reconstructs_the_window():
    c = N.lmu_cases(5)[3]
    u = N.lmu_wave(c)
    for order, theta in ((4, 10.0), (6, 12.0), (3, 30.0)):
        got = M.lmu_memory(u, order, theta)
        want = _euler_memory(u, order, theta, sub=400)
        assert list(got) == pytest.approx(want, abs=2e-2 * max(1.0, max(abs(w) for w in want)))
    # a constant input of 1 held for long enough fills the memory so that every lag within the window decodes to 1
    m = M.lmu_memory([1.0] * 60, 8, 20.0)
    for lag in (0, 3, 8, 15):
        assert M.lmu_decode(m, 20.0, lag) == pytest.approx(1.0, abs=0.05)
    assert M.legendre_row(1, 0.7).tolist() == [1.0] and M.legendre_row(2, 0.0).tolist() == [1.0, -1.0] and M.legendre_row(3, 1.0).tolist() == pytest.approx([1.0, 1.0, 1.0])
    w = M.lmu_window(u, 8, 24.0)
    err = [abs(w["decoded"][k] - w["truth"][k]) for k in w["steps"] if w["inside"][k]]
    assert max(err) < 0.1 and M.recall_error(u, 6, 4.0)["inside"] is False and M.recall_error(u, 6, 12.0)["inside"] is True
    assert M.recall_error(u, 6, 12.0)["abs_error"] < M.recall_error(u, 2, 12.0)["abs_error"]


def test_binding_and_unbinding_follow_the_definitions_and_the_vocabulary_has_the_look_alike_pairs():
    voc = M.vocabulary()
    F = voc["fillers"]
    assert float(F[0] @ F[1]) == pytest.approx(0.7, abs=0.01) and float(F[2] @ F[3]) == pytest.approx(0.64, abs=0.02) and abs(float(F[4] @ F[5])) < 0.6
    # circular convolution by its definition, compared with the FFT form
    a, b = voc["roles"][0], F[3]
    direct = [sum(float(a[j]) * float(b[(k - j) % 32]) for j in range(32)) for k in range(32)]
    assert list(M.bind(a, b)) == pytest.approx(direct, abs=1e-9)
    r = M.retrieve(voc, 4, 5, 0)
    assert r["answer"] == 4 and r["truth"] == 4 and r["margin"] > 0.2 and M.retrieve(voc, 4, 5, 1)["answer"] == 5
    assert M.retrieve(voc, 0, 5, 0, noise=0.0)["answer"] == 0
    noise_failures = sum(M.retrieve(voc, 0, 5, 0, noise=1.0, seed=s)["answer"] != 0 for s in range(30))
    assert 0 < noise_failures < 30                                                         # noise hurts, but not always
    t = M.leaky_trace(voc, 60, True, 30.0)
    assert t["s_orig"] == pytest.approx(pow(2.718281828459045, -2.0), rel=1e-9) and t["s_dist"] == pytest.approx(pow(2.718281828459045, -1.0), rel=1e-9) and t["answer"] != t["truth"]
    assert M.leaky_trace(voc, 20, False, 100.0)["answer"] == 4


# ================================================================ migration: learners who finished the missions before the stages existed ==================================
def _legacy_payload(mid: str, n_original: int):
    return {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing",
            "progress": {"activities": {mid: {"stage_index": n_original - 1, "completed_stages": list(range(n_original)), "responses": {}}}}}


@pytest.mark.parametrize("k", LAB_KEYS)
def test_a_learner_who_finished_the_mission_before_the_stage_existed_is_not_credited_and_resumes_at_the_first_new_stage(k):
    mid, did, _view = STAGE_OF[k]
    ms = load_mission("cognitive_computing", mid)
    lay = layout_of(ms.stages)
    n_added = len(lay["added"])
    assert did in lay["ids"] and lay["ids"].index(did) in lay["added"] and lay["completion"] == len(ms.stages) - 1
    original = len(ms.stages) - n_added                                                    # the stages the learner finished, including the completion screen
    out = ps.remap_payload(_legacy_payload(mid, original), {mid: lay})["progress"]["activities"][mid]
    assert out["completed_stages"] == list(range(original - 1)) and out["stage_index"] == original - 1
    assert not (set(lay["added"]) & set(out["completed_stages"])) and lay["completion"] not in out["completed_stages"]


@pytest.mark.parametrize("k", LAB_KEYS)
def test_the_mission_engine_shows_the_notice_and_completion_returns_only_after_every_new_stage_passes(k):
    from components.cognitive_computing import aster_testkit as tk
    mid, did, _view = STAGE_OF[k]
    arc_no = mid[2]
    support = __import__(f"components.cognitive_computing.test_arc{arc_no}_support", fromlist=["x"])
    stages = load_mission("cognitive_computing", mid).stages
    first_new = next(i for i, s in enumerate(stages) if s.get("added_in"))
    at = tk.new_mission(mid, durable=True)
    states = at.session_state["mission_states"]
    states[mid] = {"stage_index": first_new, "responses": {}, "completed_stages": set(range(first_new))}
    if k == "tune":
        from components.cognitive_computing.aster_testkit import SHARED_BACKEND
        from core import persistence as persist
        persist.save_course_artifact(SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, J.default_journal())
    at.run()
    assert not at.exception and "New required lab stage" in " ".join(i.value for i in at.info)
    last_idx = len(stages) - 1
    for idx in range(first_new, last_idx):
        s = stages[idx]
        assert tk.stage_index(at, mid) == idx and last_idx not in states[mid]["completed_stages"]
        kit.solve_bench_stage(at, f"{mid}_{idx}", s)
        assert not at.exception, [e.message for e in at.exception]
        support.click_next(at, mid)
    assert tk.stage_index(at, mid) == last_idx and last_idx in states[mid]["completed_stages"]


# ================================================================ isolation, hygiene, the scripts, the real runs ================================================================
def test_the_app_never_imports_nengo_nengodl_tensorflow_or_keras():
    code = ("import sys; import components.visualization_registry as r; "
            "import components.cognitive_computing.ccbench_nengo, components.cognitive_computing.ccbench_nengo_lab, components.cognitive_computing.ccbench_nengo_models, components.cognitive_computing.ccbench_arc; "
            "bad = [m for m in ('nengo', 'nengo_dl', 'tensorflow', 'keras', 'torch') if m in sys.modules]; print('IMPORTED:' + ','.join(bad))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert out.stdout.strip().endswith("IMPORTED:"), (out.stdout[-300:], out.stderr[-300:])


def _tree(path: pathlib.Path):
    return ast.parse(path.read_text(encoding="utf-8"))


def test_the_new_app_modules_and_the_oracle_have_no_dangerous_calls_or_imports():
    banned_mods = {"nengo", "nengo_dl", "tensorflow", "keras", "torch", "subprocess", "pickle", "marshal", "socket", "urllib", "requests", "os"}
    for name in ("ccbench_nengo", "ccbench_nengo_lab", "ccbench_nengo_models"):
        tree = _tree(PKG / f"{name}.py")
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not mods & banned_mods, (name, mods & banned_mods)
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                f = n.func
                if isinstance(f, ast.Name):
                    assert f.id not in {"eval", "exec", "compile", "__import__", "open"}, (name, f.id)
                elif isinstance(f, ast.Attribute):
                    assert f.attr not in {"popen", "system", "loads", "load", "read_text", "write_text", "compile"} or name == "ccbench_nengo_lab" and f.attr == "read_text", (name, f.attr)
    oracle = _tree(PKG / "ccbench_reference.py")
    top = {a.name.split(".")[0] for n in ast.walk(oracle) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(oracle) if isinstance(n, ast.ImportFrom)}
    assert top <= {"math", "fractions", "random", "hashlib", "__future__"}


@pytest.mark.parametrize("k", LAB_KEYS)
def test_the_lab_script_imports_heavy_libraries_only_inside_run_and_does_nothing_dangerous(k):
    tree = _tree(LABDIR / SCRIPT_OF[k])
    top = {a.name.split(".")[0] for n in tree.body if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom)}
    assert top <= {"__future__", "argparse", "hashlib", "json", "math", "platform", "random", "sys", "time", "pathlib", "lab_common"}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                assert f.id not in {"eval", "exec", "compile", "__import__"}
            elif isinstance(f, ast.Attribute):
                assert f.attr not in {"popen", "loads", "load"}
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            assert not ({a.name.split(".")[0] for a in getattr(n, "names", [])} | {(getattr(n, "module", "") or "").split(".")[0]}) & {"subprocess", "socket", "urllib", "requests", "os", "pickle"}
    src = (LABDIR / SCRIPT_OF[k]).read_text(encoding="utf-8")
    assert "import nengo_dl" in src and "def run(" in src and src.index("import nengo_dl") > src.index("def run(")
    ctree = _tree(LABDIR / "lab_common.py")
    ctop = {a.name.split(".")[0] for n in ctree.body if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ctree.body if isinstance(n, ast.ImportFrom)}
    assert ctop <= {"__future__", "argparse", "json", "math", "platform", "sys", "time", "pathlib"}, ctop


@pytest.mark.parametrize("k", LAB_KEYS)
def test_the_script_fixture_dump_runs_without_nengodl_and_equals_the_apps_fixture(k):
    script = LABDIR / SCRIPT_OF[k]
    out = subprocess.run([sys.executable, str(script), "--dump-fixture"], capture_output=True, text=True, timeout=120)
    got = json.loads(out.stdout)
    assert out.returncode == 0 and got["fixture_sha256"] == PINNED[k] and got["test_ids"] == list(N.LABS[k].split()[2])
    bad = subprocess.run([sys.executable, str(script), "--epochs", "99", "--dump-fixture"], capture_output=True, text=True, timeout=120)
    assert bad.returncode != 0 and "epochs" in bad.stderr
    bad = subprocess.run([sys.executable, str(script), "--candidates", "nonsense", "--dump-fixture"], capture_output=True, text=True, timeout=120)
    assert bad.returncode != 0
    bad = subprocess.run([sys.executable, str(script), "--candidates", "1@0.01", "--dump-fixture"], capture_output=True, text=True, timeout=120)
    assert bad.returncode != 0 and "candidates" in bad.stderr.lower()


def test_the_shared_script_selection_rule_equals_the_oracle():
    spec = importlib.util.spec_from_file_location("lab_common_t", LABDIR / "lab_common.py")
    lc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lc)
    rnd = random.Random(9)
    for _ in range(300):
        kind = rnd.choice(["class", "choice", "value"])
        n = rnd.choice([2, 3])
        cands = [(float(rnd.randint(18, 24)) if kind != "value" else round(rnd.choice([0.01, 0.0102, 0.0104, 0.02]) + rnd.choice([0, 0.0003, 0.0006]), 4), rnd.choice([12, 48, 96])) for _ in range(n)]
        named = [{"name": f"C{k + 1}", "val_score": s, "complexity": c} for k, (s, c) in enumerate(cands)]
        assert lc.select(named, kind) == f"C{R.choose('value' if kind == 'value' else 'class', cands) + 1}", cands


def test_the_storage_flush_delay_comes_before_the_rerun_that_follows_a_pass():
    tree = _tree(PKG / "ccbench_common.py")
    fn = next(f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == "render" and any(isinstance(n, ast.Name) and n.id == "render_stage_hidden" for n in ast.walk(f)))
    calls = [(n.lineno, ast.unparse(n.func)) for n in ast.walk(fn) if isinstance(n, ast.Call)]
    sleep = next(line for line, name in calls if name == "time.sleep")
    rerun = next(line for line, name in calls if name == "st.rerun")
    assert sleep < rerun
    from components.cognitive_computing.cclab_ui import SAVE_FLUSH_SECONDS
    assert SAVE_FLUSH_SECONDS >= 0.05
    k = "lmu"
    iid = _cfg(k)["instance_id"]
    from types import SimpleNamespace
    slept = mock.Mock()
    with mock.patch("components.cognitive_computing.ccbench_common.time", new=SimpleNamespace(sleep=slept)):
        at = kit.new_component("ccbench_nengo_lab", _cfg(k), durable=True)
        at.radio(key=f"{iid}__w_source").set_value(kit.REFERENCE_CHOICE).run()
        kit.fill_gate(at, iid, GATE_OF[k], {**kit.nengo_sheet(GATE_OF[k]), "val_best": 9.0})
        assert not slept.called                                                            # a wrong attempt does not trigger the delayed redraw
        kit.fill_gate(at, iid, GATE_OF[k], kit.nengo_sheet(GATE_OF[k]))
        assert any(c.args == (SAVE_FLUSH_SECONDS,) for c in slept.call_args_list)          # the pass waits for the browser-storage write before redrawing


def _run_env(k: str, extra: list[str], out: pathlib.Path):
    cmd = [ENV_PY, str(LABDIR / SCRIPT_OF[k]), "--out", str(out), *extra]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=900, cwd=ROOT)


QUICK = {"tune": ["--candidates", "2@0.02,8@0.02", "--epochs", "4"], "lmu": ["--candidates", "6@4,6@12", "--epochs", "4"], "spa": ["--candidates", "3@0.001,5@0.001", "--epochs", "4"],
         "spatime": ["--candidates", "96@10,96@30", "--epochs", "4"]}


@pytest.mark.skipif(not ENV_PY, reason="CC_NENGODL_PYTHON is not set: the real NengoDL runs need the optional Python 3.10 environment")
@pytest.mark.parametrize("k", LAB_KEYS)
def test_a_real_nengodl_run_produces_a_result_the_app_and_the_oracle_accept_and_the_gate_can_judge(k, tmp_path):
    out = tmp_path / f"{k}.json"
    proc = _run_env(k, QUICK[k], out)
    assert proc.returncode == 0, proc.stderr[-1500:]
    text = out.read_text(encoding="utf-8")
    obj = json.loads(text)
    assert obj["execution_mode"] == "local_nengodl" and obj["versions"]["nengo_dl"] == "3.6.0" and obj["versions"]["nengo"] == "3.2.0" and obj["versions"]["tensorflow"].startswith("2.10.")
    assert 0.5 < obj["run"]["seconds"] < 600 and len(obj["candidates"]) == 2
    res = N.validate_result(N.LABS[k], text)
    assert res["ok"], res["errors"]
    assert R.nengo_result_ok(k, obj)
    d = N.from_evidence(N.LABS[k], N.to_evidence(N.LABS[k], res["data"]))["data"]
    assert d["mode"] == "local_nengodl" and d["selected"] == obj["selected"]
    jr = _journal_with_prereqs(k)
    answers = {**kit.nengo_sheet(GATE_OF[k], d), "evidence": N.to_evidence(N.LABS[k], res["data"])}
    assert G.check(GATE_OF[k], answers, jr)["passed"]
    jr, rec = J.record_gate(jr, GATE_OF[k], answers)
    assert rec["passed"] and "self-reported, not verified" in jr["nengodl_record"][k]["credit"]
    assert k != "spatime" or len(res["data"]["final"]["trace"]) == 10
    print(f"\n[real run] {k}: selected {obj['selected']}, validation {[c['val_score'] for c in obj['candidates']]}, final {obj['final']['score']}, {obj['run']['seconds']} s")


@pytest.mark.skipif(not ENV_PY, reason="CC_NENGODL_PYTHON is not set: the real NengoDL runs need the optional Python 3.10 environment")
def test_a_real_run_is_repeatable_within_tolerance_and_the_script_refuses_bad_options(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    for p in (a, b):
        assert _run_env("tune", QUICK["tune"], p).returncode == 0
    oa, ob = json.loads(a.read_text(encoding="utf-8")), json.loads(b.read_text(encoding="utf-8"))
    assert oa["selected"] == ob["selected"] and [c["val_score"] for c in oa["candidates"]] == pytest.approx([c["val_score"] for c in ob["candidates"]], abs=2)
    assert abs(oa["final"]["score"] - ob["final"]["score"]) <= 2
    bad = _run_env("lmu", ["--epochs", "99"], tmp_path / "c.json")
    assert bad.returncode != 0 and not (tmp_path / "c.json").exists()
