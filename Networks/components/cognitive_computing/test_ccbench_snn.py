"""CLO3 spiking-classifier laboratory (CC7-M7-B1 "Encode the Pulses", CC7-M7-B2 "Train and Judge the Spiking Classifier").

The deterministic fixture and split against an independent plain-Python oracle and against the lab script's own generator; the LIF engine against closed forms; the held-out metrics against the oracle; the strict
result contract against a corpus of malformed and malicious files (and a second, short implementation of the acceptance rules); the gates (static and result-dependent), the rendered stages, the lab bench record
(persistence, reload, export / import, forged completion), progress migration for a learner who had finished CC7-M7, isolation of the app from NengoDL / TensorFlow, and - when the optional environment is
available (set CC_NENGODL_PYTHON to its python executable) - a real run of the script with a repeatability check."""

from __future__ import annotations

import ast
import copy
import importlib.util
import json
import math
import os
import pathlib
import subprocess
import sys

import pytest

from components.cognitive_computing import ccbench_reference as R
from components.cognitive_computing import ccbench_snn as S
from components.cognitive_computing import ccbench_snn_contract as C
from components.cognitive_computing import test_ccbench_support as kit
from components.cognitive_computing.cclab_gates import MISSING, OK
from components.cognitive_computing.ccbench_arc import ARC
from components.cognitive_computing.ccbench_keys import KEYS
from core import progress_schema as ps
from core.mission_loader import load_mission

G1 = "Spiking classifier and tuning (NengoDL G1)"
from core.stage_layout import layout_of

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
SCRIPT = ROOT / "labs" / "nengodl" / "snn_temporal_order.py"
REFERENCE = ROOT / "labs" / "nengodl" / "reference" / "snn_temporal_order_reference.json"
J, G = ARC.journal, ARC.gates
ECFG = {"stage": "CC7-M7-B1", "view": "encode", "instance_id": "t_e"}
TCFG = {"stage": "CC7-M7-B2", "view": "train", "instance_id": "t_s"}
PINNED_SHA = "edb80e8283f20131c507be9d0d073ce090df58ebaa1c1458fbd77b54d7b1b814"


@pytest.fixture(autouse=True)
def _fresh_storage():
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    SHARED_BACKEND.reset()
    yield


def _script():
    spec = importlib.util.spec_from_file_location("snn_temporal_order_script", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)                                 # imports only the standard library at module level
    return mod


def ref() -> dict:
    return json.loads(REFERENCE.read_text(encoding="utf-8"))


def mutant(fn) -> str:
    obj = copy.deepcopy(ref())
    fn(obj)
    return json.dumps(obj)


def evidence(obj: dict | None = None) -> list[str]:
    res = C.validate_result(json.dumps(obj or ref()))
    assert res["ok"], res["errors"]
    return C.to_evidence(res["data"])


def data_of(obj: dict | None = None) -> dict:
    back = C.from_evidence(evidence(obj))
    assert back["ok"], back["errors"]
    return back["data"]


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success] + [e.value for e in at.error]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    return "\n".join(parts)


# ================================================================ the task: fixture, split, oracle =======================================================================
def test_the_fixture_is_deterministic_and_equal_in_the_app_the_script_and_the_oracle():
    cases = S.make_cases(3)
    assert S.fixture_sha256(cases) == PINNED_SHA == R.snn_sha256(R.snn_cases(3))
    assert [tuple(c[k] for k in ("id", "label", "v_on", "t_on", "v_amp", "t_amp")) for c in cases] == R.snn_cases(3)
    script = _script()
    assert script.make_cases(3) == cases and script.fixture_sha256(script.make_cases(3)) == PINNED_SHA and script.split_ids() == S.split_ids()
    assert S.make_cases(3) == S.make_cases(3) and S.fixture_sha256(S.make_cases(4)) != PINNED_SHA
    for seed in range(0, 12):
        assert S.fixture_sha256(S.make_cases(seed)) == R.snn_sha256(R.snn_cases(seed))


def test_the_split_is_fixed_by_index_disjoint_balanced_and_independent_of_the_seed():
    train, test = S.split_ids()
    assert test == R.snn_test_ids() and len(train) == 72 and len(test) == 24
    assert not set(train) & set(test) and sorted(train + test) == list(range(96))
    labels = {c["id"]: c["label"] for c in S.make_cases(3)}
    assert sorted(labels[i] for i in test).count(1) == 12 and [labels[i] for i in train].count(1) == 36
    assert S.split_ids() == (train, test) and S.test_labels(3) == {i: labels[i] for i in test}
    assert all(i % 8 in (1, 2) for i in test) and all(i % 8 not in (1, 2) for i in train)


def test_both_classes_deliver_the_same_two_pulses_so_only_the_order_differs():
    for c in S.make_cases(3):
        first = (c["v_on"], c["v_amp"]) if c["label"] == 0 else (c["t_on"], c["t_amp"])
        second = (c["t_on"], c["t_amp"]) if c["label"] == 0 else (c["v_on"], c["v_amp"])
        assert 11 <= first[0] <= 19 and 51 <= second[0] <= 59 and 90 <= first[1] <= 110 and 90 <= second[1] <= 110
        assert first[0] + S.PULSE <= second[0]
    cents = S.centroids(3.0, "rate")
    assert abs(cents[0][0] - cents[1][0]) < 0.5 and abs(cents[0][1] - cents[1][1]) < 0.5            # spike counts do not depend on the class


def test_the_lif_engine_matches_closed_forms_and_the_oracle():
    for J_ in (1.01, 1.1, 1.2, 1.5, 2.0, 2.5, 3.0, 5.0):
        n = R.lif_first_spike_closed_form(J_)
        assert S.first_spike_step(J_) == n
        sim = S.lif_run([J_] * 200)
        assert sim["spikes"][0] == n - 1                                           # step index n - 1 is the n-th step
        for k in range(1, n):
            assert sim["v"][k - 1] == pytest.approx(R.lif_voltage_closed_form(J_, k), abs=1e-12) == pytest.approx(S.v_after(J_, k), abs=1e-12)
        assert S.v_after(J_, n) > 1.0 >= S.v_after(J_, n - 1)
    assert S.first_spike_step(1.0) is None and S.first_spike_step(0.5) is None and S.lif_run([1.0] * 300)["spikes"] == []      # threshold is strict: J = 1 never fires
    assert S.v_after(1.5, 10) == pytest.approx(0.5902040104, abs=1e-9) and R.lif_first_spike_closed_form(2.0) == 14 and S.first_spike_step(1.5) == 22


def test_the_lif_neuron_resets_rests_and_never_goes_negative():
    sim = S.lif_run([4.0] * 100)
    sp = sim["spikes"]
    assert len(sp) >= 5 and all(b - a >= 3 for a, b in zip(sp, sp[1:]))                 # refractory period: no two spikes closer than the rest time allows
    assert sim["v"][sp[0] + 1] < 0.5 * 1.0 or sim["v"][sp[0] + 1] < 1.0                  # after a spike the value starts again from rest
    assert all(v >= 0.0 for v in S.lif_run([-3.0, 0.0, 2.0, -5.0] * 20)["v"])


def test_the_codes_the_hand_set_classifier_and_the_numbers_the_gate_keys_are_built_from():
    assert S.train_accuracy(3.0, "rate")["correct"] == 39 and 72 - 39 == KEYS["snn_encode"]["fields"][3]["key"] == 33
    assert S.train_accuracy(3.0, "latency")["correct"] == 72 and S.features(0, 3.0, "latency") == (-41.0,) and KEYS["snn_encode"]["fields"][4]["key"] == -41.0
    for code in S.CODES:
        r = S.train_accuracy(1.0, code)
        assert r["silent"] == 72 and r["correct"] == 36                                  # no spikes: nothing encoded, ties go to class 0
    for g in (0.5, 1.0, 2.0, 3.0, 4.0):
        assert S.train_accuracy(g, "rate")["n"] == 72 and S.train_accuracy(g, "latency")["correct"] >= S.train_accuracy(g, "rate")["correct"] - 5
    with pytest.raises(ValueError):
        S.features(0, 3.0, "bursts")
    e = S.encode_case(0, 3.0)
    assert (e["spikes_v"][0], e["spikes_t"][0]) == (21, 62)


def test_centroids_and_accuracy_use_the_training_cases_only():
    train = S.split_ids()[0]
    for code in S.CODES:
        cents = S.centroids(3.0, code)
        for lab in (0, 1):
            rows = [S.features(i, 3.0, code) for i in train if S.case(i)["label"] == lab]
            assert cents[lab] == pytest.approx(tuple(sum(r[k] for r in rows) / len(rows) for k in range(len(rows[0]))), abs=1e-12)
    tree = ast.parse((PKG / "ccbench_snn.py").read_text(encoding="utf-8"))
    for name in ("centroids", "train_accuracy"):
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        src = ast.unparse(fn)
        assert "split_ids()[0]" in src and "split_ids()[1]" not in src and "test" not in src.lower().replace("test_", "")


def test_held_out_metrics_match_the_oracle_and_the_wilson_interval_is_exact():
    labels = {c["id"]: c["label"] for c in S.make_cases(3)}
    d = data_of()
    for k in (0, 1):
        c = d["configs"][k]
        s = S.summarise(c["preds"], c["margins"], labels)
        assert s["confusion"] == R.snn_confusion((labels[i], p) for i, p in c["preds"].items()) and s["n"] == 24
        assert s["correct"] == s["confusion"][0][0] + s["confusion"][1][1] and s["balanced_accuracy"] == pytest.approx((s["recall"][0] + s["recall"][1]) / 2)
    for k in range(0, 25):
        assert S.wilson(k, 24)[0] == pytest.approx(R.wilson_lower(k, 24), abs=1e-12) if 0 < k < 24 else True
    assert S.wilson(24, 24) == (pytest.approx(0.8620194, abs=1e-6), 1.0) and S.wilson(18, 24)[0] == pytest.approx(0.5510017, abs=1e-6)
    with pytest.raises(ValueError):
        S.wilson(25, 24)
    with pytest.raises(ValueError):
        S.wilson(0, 0)


# ================================================================ the result contract ====================================================================================
def test_the_reference_result_is_accepted_and_is_a_genuine_run_record():
    r = ref()
    assert C.validate_result(json.dumps(r))["ok"] and r["execution_mode"] == "reference_run" and r["seed"] == 3 and r["fixture_sha256"] == PINNED_SHA
    assert r["versions"] == {"python": r["versions"]["python"], "numpy": "1.23.5", "nengo": "3.2.0", "nengo_dl": "3.6.0", "tensorflow": "2.10.1"} and r["versions"]["python"].startswith("3.10.")
    assert 0 < r["run"]["seconds"] < 120 and "CPU only" in r["run"]["host"] and [c["name"] for c in r["configs"]] == ["A", "B"]
    assert len(json.dumps(r, separators=(",", ":"))) < 6_000                                                 # compact: nothing but numbers and short strings
    reqs = (ROOT / "labs" / "nengodl" / "requirements-nengodl.txt").read_text(encoding="utf-8")
    for pkg, key in (("numpy", "numpy"), ("nengo", "nengo"), ("nengo-dl", "nengo_dl"), ("tensorflow", "tensorflow")):
        assert f"{pkg}=={r['versions'][key]}" in reqs                                                         # the install spec names the versions the reference was produced with


def test_evidence_lines_are_short_complete_and_validate_again_on_load():
    lines = evidence()
    assert 4 <= len(lines) <= 20 and all(len(x) <= 200 for x in lines) and lines[0].startswith("SNN1|reference_run|s3|py3.10.")
    back = C.from_evidence(lines)
    assert back["ok"] and back["data"]["configs"][0]["preds"] == C.validate_result(json.dumps(ref()))["data"]["configs"][0]["preds"]
    assert all(abs(back["data"]["configs"][k]["margins"][i] - ref()["configs"][k]["predictions"][n]["margin"]) <= 0.005 for k in (0, 1) for n, i in enumerate(S.split_ids()[1]))


# (name, mutation, text that must appear in the refusal, covered by the short oracle too)
def _set(path, value):
    def fn(o):
        cur = o
        for p in path[:-1]:
            cur = cur[p]
        cur[path[-1]] = value
    return fn


def _swap_rows(o):
    r = o["configs"][0]["predictions"]
    r[0], r[1] = r[1], r[0]


def _dup_id(o):
    o["configs"][0]["predictions"][1]["id"] = o["configs"][0]["predictions"][0]["id"]


def _flip_pred_only(o):
    row = o["configs"][0]["predictions"][0]
    row["pred"] = 1 - row["pred"]


def _drop_key(path_to, key):
    def fn(o):
        cur = o
        for p in path_to:
            cur = cur[p]
        del cur[key]
    return fn


MUTANTS = [
    ("wrong lab", _set(["lab_id"], "cc7_other_lab"), "different lab", True), ("schema v2", _set(["schema"], "ccbench.snn.v2"), "schema", True),
    ("task id", _set(["task_id"], "other"), "task_id", True), ("extra top key", _set(["code"], "import os"), "unknown key", True), ("missing top key", _drop_key([], "run"), "missing key", True),
    ("bad mode", _set(["execution_mode"], "remote"), "execution_mode", True), ("seed bool", _set(["seed"], True), "whole number", True), ("seed range", _set(["seed"], 1000), "between", True),
    ("other seed", _set(["seed"], 5), "fixture_sha256", True), ("nengo version", _set(["versions", "nengo"], "4.0.0"), "approved environment", True),
    ("tf version", _set(["versions", "tensorflow"], "2.12.0"), "approved environment", True), ("python version", _set(["versions", "python"], "3.12.1"), "approved environment", True),
    ("extra version key", _set(["versions", "torch"], "2.0"), "unknown key", True), ("split", _set(["split", "test_n"], 30), "split", True),
    ("seconds bool", _set(["run", "seconds"], True), "number", False), ("seconds zero", _set(["run", "seconds"], 0), "between", False), ("one config", lambda o: o["configs"].pop(), "exactly two", True),
    ("extra config key", _set(["configs", 0, "source"], "x"), "unknown key", False), ("missing config key", _drop_key(["configs", 0], "loss"), "missing key", False),
    ("neurons bool", _set(["configs", 0, "neurons_per_channel"], True), "whole number", False), ("neurons zero", _set(["configs", 0, "neurons_per_channel"], 0), "between", False),
    ("epochs high", _set(["configs", 0, "epochs"], 13), "between", False), ("lr text", _set(["configs", 0, "learning_rate"], "0.02"), "number", False),
    ("loss length", lambda o: o["configs"][0]["loss"].pop(), "one value per epoch", False), ("loss negative", _set(["configs", 0, "loss", 0], -1.0), "between", False),
    ("impossible train accuracy", _set(["configs", 0, "train_accuracy"], 0.5033), "whole number of cases", False), ("23 predictions", lambda o: o["configs"][0]["predictions"].pop(), "exactly 24", True),
    ("duplicate id", _dup_id, "exactly once", True), ("training id", _set(["configs", 0, "predictions", 0, "id"], 0), "exactly once", True), ("order", _swap_rows, "id order", True),
    ("pred bool", _set(["configs", 0, "predictions", 0, "pred"], True), "whole number", True), ("pred 2", _set(["configs", 0, "predictions", 0, "pred"], 2), "between", True),
    ("margin text", _set(["configs", 0, "predictions", 0, "margin"], "high"), "number", True), ("margin huge", _set(["configs", 0, "predictions", 0, "margin"], 1e9), "between", False),
    ("pred vs margin", _flip_pred_only, "does not match the sign", True), ("confusion", _set(["configs", 0, "confusion"], [[12, 0], [3, 9]]), "disagrees with the predictions", True),
    ("test_correct", _set(["configs", 0, "test_correct"], 20), "predictions give", True), ("test_correct bool", _set(["configs", 0, "test_correct"], True), "whole number", False),
    ("same names", _set(["configs", 1, "name"], "A"), "different names", False), ("name with space", _set(["configs", 0, "name"], "A B"), "letters or digits", False),
    ("host control char", _set(["run", "host"], "x\u0007y"), "printable", False), ("negative spikes", _set(["configs", 0, "mean_test_spikes"], -1.0), "between", False),
]


@pytest.mark.parametrize("name,fn,needle,oracle", MUTANTS, ids=[m[0] for m in MUTANTS])
def test_each_malformed_or_malicious_result_is_refused_with_a_specific_reason(name, fn, needle, oracle):
    res = C.validate_result(mutant(fn))
    assert not res["ok"] and res["data"] is None and any(needle in e for e in res["errors"]), (name, res["errors"])
    if oracle:
        obj = copy.deepcopy(ref())
        fn(obj)
        assert R.reference_result_ok(obj) is False                                                     # the short independent implementation refuses it too


def test_the_valid_reference_is_accepted_by_both_implementations():
    assert C.validate_result(json.dumps(ref()))["ok"] and R.reference_result_ok(ref())
    assert C.validate_result(ref())["ok"]                                                              # an already-parsed object is accepted too


def test_raw_text_attacks_are_refused():
    good = REFERENCE.read_text(encoding="utf-8")
    for raw, needle in ((good.replace('"seed":3', '"seed":NaN'), "not allowed"), (good.replace('"seconds":', '"seconds":Infinity,"x":', 1), "not allowed"), ("not json at all", "not valid JSON"), ("", "not valid JSON"),
                        ("[]", "must be an object"), ('{"schema": "a", "schema": "b"}', "twice"), (good + " " * 50_000, "too large"), ("[" * 30_000, "not valid JSON"), ("[" * 100_000, "too large"), (b"\xff\xfe\x00", "not valid JSON"),
                        (good.replace("{", '{"a":1,"a":2,', 1), "twice"), ("null", "must be an object"), ("123", "must be an object")):
        res = C.validate_result(raw)
        assert not res["ok"] and any(needle in e for e in res["errors"]), (raw[:40], res["errors"])


def test_stored_evidence_that_was_edited_or_forged_is_rejected_on_load():
    lines = evidence()
    bad = {
        "header version": [lines[0].replace("ne3.2.0", "ne4.0.0")] + lines[1:], "header mode": [lines[0].replace("reference_run", "remote")] + lines[1:], "dropped line": lines[:-1],
        "extra lines": lines + ["X|junk"] * 14, "too long": [lines[0] + "x" * 250] + lines[1:], "not strings": [1, 2, 3, 4, 5, 6, 7], "empty": [], "none": None,
        "short bits": [lines[0], lines[1][:-1]] + lines[2:], "margin count": [lines[0], lines[1], lines[2], lines[3].rsplit(",", 1)[0]] + lines[4:], "foreign loss line": [lines[0], lines[1], lines[5]] + [lines[3]] + lines[4:],
        "margin sign": [lines[0], lines[1], lines[2], lines[3].replace(lines[3].split("|")[2].split(",")[0], "-9.99", 1)] + lines[4:], "huge margin": [lines[0], lines[1], lines[2], lines[3].replace("0.73", "999.00", 1)] + lines[4:],
        "bad seed": [lines[0].replace("|s3|", "|s5000|")] + lines[1:], "same names": [lines[0], lines[1], lines[2], lines[3], lines[4].replace("|B|", "|A|"), lines[5].replace("|B|", "|A|"), lines[6].replace("|B|", "|A|")],
    }
    for name, ev in bad.items():
        assert not C.from_evidence(ev)["ok"], name
    assert C.from_evidence(lines)["ok"]


def test_the_answer_keys_depend_on_the_learners_own_predictions():
    base = C.answer_keys(data_of())
    assert base["correct_first"] == base["correct_second"] == 24.0 and base["missed_class1_first"] == 0.0 and base["wilson_low_second"] == pytest.approx(R.wilson_lower(24, 24), abs=1e-9) and base["margin_better"] == "second"

    def worse(o):                                                                            # configuration A now mislabels three seal-leak cases (true class 1)
        n = 0
        for row in o["configs"][0]["predictions"]:
            if row["id"] % 2 == 1 and n < 3:
                row["pred"], row["margin"], n = 0, -0.5, n + 1
        labels = {c["id"]: c["label"] for c in S.make_cases(3)}
        grid = R.snn_confusion((labels[r["id"]], r["pred"]) for r in o["configs"][0]["predictions"])
        o["configs"][0]["confusion"], o["configs"][0]["test_correct"] = grid, grid[0][0] + grid[1][1]
    k = C.answer_keys(data_of(json.loads(mutant(worse))))
    assert k["correct_first"] == 21.0 and k["missed_class1_first"] == 3.0 and k["correct_second"] == 24.0
    equal = json.loads(mutant(lambda o: o["configs"][1].update({"predictions": [dict(r) for r in o["configs"][0]["predictions"]]}) or o["configs"][1].update({"confusion": o["configs"][0]["confusion"], "test_correct": o["configs"][0]["test_correct"]})))
    assert C.margin_better(data_of(equal)) == "equal"


# ================================================================ gates ==================================================================================================
def test_the_encoding_gate_accepts_the_key_and_rejects_every_wrong_missing_and_malformed_value():
    good = kit.sheet("snn_encode")
    assert G.check("snn_encode", good, J.default_journal())["passed"]
    wrong = {"v_10": 0.59 + 0.02, "n_15": 21.0, "n_20": 13.0, "rate_errors": 39.0, "latency_case0": 41.0}
    for fid, bad in wrong.items():
        res = G.check("snn_encode", {**good, fid: bad}, J.default_journal())
        assert not res["passed"] and res["fields"][fid]["state"] != OK and all(res["fields"][o]["state"] == OK for o in good if o != fid), fid
    why = next(f for f in ARC.content["gates"]["snn_encode"]["fields"] if f["id"] == "why")["options"]
    assert not G.check("snn_encode", {**good, "why": why[1]}, J.default_journal())["passed"]
    for fid in good:
        assert not G.check("snn_encode", {k: v for k, v in good.items() if k != fid}, J.default_journal())["passed"]
        for junk in ("abc", "", None, [], "1/0"):
            assert not G.check("snn_encode", {**good, fid: junk}, J.default_journal())["passed"], (fid, junk)
    assert G.check("snn_encode", {**good, "v_10": "0.5902", "latency_case0": "-82/2"}, J.default_journal())["passed"]


def _good_snn(lines=None, data=None) -> dict:
    return {"evidence": lines or evidence(), **kit.snn_sheet(data or data_of())}


def test_the_result_gate_passes_with_answers_recomputed_from_the_evidence_and_nothing_else():
    good = _good_snn()
    assert G.check("snn_evaluate", good, J.default_journal())["passed"] is False                        # requires the encoding gate first
    jr, res = J.record_gate(J.default_journal(), "snn_encode", kit.sheet("snn_encode"))
    assert res["passed"]
    res = G.check("snn_evaluate", good, jr)
    assert res["passed"], res
    for fid in [f for f in good if f != "evidence"]:
        gone = {k: v for k, v in good.items() if k != fid}
        r2 = G.check("snn_evaluate", gone, jr)
        assert not r2["passed"] and r2["fields"][fid]["state"] == MISSING, fid
    wrong = {"correct_first": 20.0, "correct_second": 23.0, "missed_class1_first": 2.0, "wilson_low_second": 0.5, "spike_ratio": 1.0, "margin_better": "They are equal within 0.05",
             "limit": "A perfect held-out score proves the network will work on a real station", "trained": ["The synapse time constants"]}
    for fid, bad in wrong.items():
        r3 = G.check("snn_evaluate", {**good, fid: bad}, jr)
        assert not r3["passed"] and r3["fields"][fid]["state"] != OK, fid
    assert not G.check("snn_evaluate", {**good, "trained": good["trained"] + ["The synapse time constants"]}, jr)["passed"]
    assert G.check("snn_evaluate", {**good, "wilson_low_second": 0.862, "spike_ratio": 4.5}, jr)["passed"]


def test_without_valid_evidence_no_answer_can_pass_and_a_different_result_changes_the_answers():
    jr, _ = J.record_gate(J.default_journal(), "snn_encode", kit.sheet("snn_encode"))
    good = _good_snn()
    for ev in (None, [], ["junk"] * 7, evidence()[:-1]):
        res = G.check("snn_evaluate", {**good, "evidence": ev}, jr)
        assert not res["passed"] and all(r["state"] in (MISSING,) for fid, r in res["fields"].items() if fid != "evidence")
    other = json.loads(mutant(lambda o: o["configs"][0].update({"mean_test_spikes": 5.0})))
    changed = _good_snn(data=data_of(other), lines=evidence(other))
    assert changed["spike_ratio"] != good["spike_ratio"] and G.check("snn_evaluate", changed, jr)["passed"] and not G.check("snn_evaluate", {**changed, "spike_ratio": good["spike_ratio"]}, jr)["passed"]
    silent = json.loads(mutant(lambda o: o["configs"][0].update({"mean_test_spikes": 0.0})))
    res = G.check("snn_evaluate", _good_snn(lines=evidence(silent), data=data_of(silent)), jr)
    assert not res["passed"] and "undefined" in res["fields"]["spike_ratio"]["message"]


def test_a_forged_evidence_line_cannot_buy_credit_in_the_record():
    jr, _ = J.record_gate(J.default_journal(), "snn_encode", kit.sheet("snn_encode"))
    jr, res = J.record_gate(jr, "snn_evaluate", _good_snn())
    assert res["passed"] and J.core_checks(jr)[G1] is False                      # the G1 check is not awarded until the tuning evidence exists
    jr, res = J.record_gate(jr, "snn_tune", kit.nengo_answers("snn_tune"))
    assert res["passed"] and J.core_checks(jr)[G1] is True
    forged = json.loads(J.export_json(jr))
    forged["gate_evidence"]["snn_evaluate"]["answers"]["evidence"][0] = forged["gate_evidence"]["snn_evaluate"]["answers"]["evidence"][0].replace("ne3.2.0", "ne9.9.9")
    out = J.parse_import(json.dumps(forged))
    assert out["ok"] and out["artifact"]["completion_evidence"][G1] is False and out["artifact"]["snn_record"] is None
    flipped = json.loads(J.export_json(jr))
    ev = flipped["gate_evidence"]["snn_evaluate"]["answers"]["evidence"]
    ev[1] = ev[1][:-24] + "0" * 24                                                      # edit the predictions after the answers were given: the keys move, the old answers no longer match
    out = J.parse_import(json.dumps(flipped))
    assert out["ok"] and out["artifact"]["completion_evidence"][G1] is False


def test_the_record_names_the_credit_honestly_and_keeps_the_other_nengodl_labs_unbuilt():
    jr, _ = J.record_gate(J.default_journal(), "snn_encode", kit.sheet("snn_encode"))
    jr, res = J.record_gate(jr, "snn_evaluate", _good_snn())
    rec = jr["snn_record"]
    assert res["passed"] and rec["execution_mode"] == "reference_run" and "interpretation credit" in rec["credit"] and "not credit for running NengoDL" in rec["credit"]
    assert rec["configs"][1]["heldout_of"] == 24 and rec["configs"][0]["confusion"] == [[12, 0], [0, 12]] and "wide uncertainty" in rec["limitation"]
    local = json.loads(mutant(_set(["execution_mode"], "local_nengodl")))
    jr2, _ = J.record_gate(J.default_journal(), "snn_encode", kit.sheet("snn_encode"))
    jr2, r2 = J.record_gate(jr2, "snn_evaluate", _good_snn(lines=evidence(local), data=data_of(local)))
    assert r2["passed"] and "self-reported, not verified" in jr2["snn_record"]["credit"] and jr2["snn_record"]["execution_mode"] == "local_nengodl"
    assert jr["completion_evidence"][G1] is False                                   # no tuning evidence yet
    jr, rt = J.record_gate(jr, "snn_tune", kit.nengo_answers("snn_tune"))
    ev = jr["completion_evidence"]
    assert rt["passed"] and ev[G1] is True and ev["NengoDL laboratories G2 to G4"] is False and ev["Pruning"] is False
    assert jr["current_stage"] == "ccbench_in_progress"
    back = J.parse_import(J.export_json(jr))
    assert back["ok"] and back["artifact"] == jr


# ================================================================ the rendered stages ====================================================================================
def test_the_encoding_controls_drive_the_spikes_the_codes_and_the_training_accuracy():
    at = kit.new_component("ccbench_snn_lab", ECFG)
    assert not at.exception and "36 of 72" in _text(at) and "never exceed the threshold" in _text(at)          # silent at gain 1.0
    at.slider(key="t_e__w_gain").set_value(3.0).run()
    assert not at.exception and "39 of 72" in _text(at) and "never exceed" not in _text(at)
    frames = [d.value for d in at.dataframe]
    case = next(f for f in frames if "V first-spike step" in f.columns)
    e = S.encode_case(0, 3.0)
    assert int(case.iloc[0]["V first-spike step"]) == e["spikes_v"][0] == 21 and int(case.iloc[0]["T first-spike step"]) == 62
    at.radio(key="t_e__w_code").set_value("Latency code: first-spike step of V minus that of T").run()
    assert "72 of 72" in _text(at)
    at.slider(key="t_e__w_case").set_value(5).run()
    case = next(d.value for d in at.dataframe if "V first-spike step" in d.value.columns)
    assert int(case.iloc[0]["case id"]) == S.split_ids()[0][5] and case.iloc[0]["true class"].startswith(str(S.case(S.split_ids()[0][5])["label"]))
    assert len(at.get("plotly_chart")) == 2


def test_the_worked_lif_trace_follows_the_chosen_current():
    at = kit.new_component("ccbench_snn_lab", ECFG)
    at.selectbox(key="t_e__w_trace_j").set_value(1.5).run()
    assert not at.exception and "n = 22" in _text(at) and "0.951229" in _text(at)
    tbl = next(d.value for d in at.dataframe if "v_n = J (1 - a^n)" in d.value.columns)
    assert tbl.iloc[9]["v_n = J (1 - a^n)"] == pytest.approx(0.5902040104, abs=1e-9)
    at.selectbox(key="t_e__w_trace_j").set_value(2.0).run()
    assert "n = 14" in _text(at)


def test_the_encoding_page_shows_no_answer_before_the_gate_and_never_touches_the_held_out_cases():
    at = kit.new_component("ccbench_snn_lab", ECFG)
    text = _text(at)
    for token in ("0.5902", "n = 22", "n = 14", "-41", "33 of 72"):
        assert token not in text, token
    assert "held-out cases are never used on this page" in text or "never used on this page" in text
    why = next(f for f in ARC.content["gates"]["snn_encode"]["fields"] if f["id"] == "why")["options"][0]
    assert why not in text and ARC.content["gates"]["snn_encode"]["worked"][:50] not in text


def test_wrong_then_corrected_then_passed_for_the_encoding_stage_with_the_worked_solution_only_after():
    at = kit.new_component("ccbench_snn_lab", ECFG)
    good = kit.sheet("snn_encode")
    kit.fill_gate(at, "t_e", "snn_encode", {**good, "n_15": 21.0})
    assert not at.exception and not any("Validated" in s.value for s in at.success)
    assert "Steps until the first spike at a constant current of 1.5" in _text(at) and not at.session_state["ccbench_labbook_store"]["gate_evidence"]
    assert ARC.content["gates"]["snn_encode"]["worked"][:40] not in _text(at)
    kit.fill_gate(at, "t_e", "snn_encode", good)
    assert any("Validated" in s.value for s in at.success) and any("Worked solution" in e.label for e in at.expander)


def test_the_training_page_starts_empty_validates_pasted_text_and_refuses_bad_files_with_reasons():
    at = kit.new_component("ccbench_snn_lab", TCFG)
    assert not at.exception and "No result accepted yet" in _text(at) and not at.get("plotly_chart")
    at.text_area(key="t_s__w_paste").set_value("not json").run()
    assert not at.exception and any("not accepted" in e.value for e in at.error) and "not valid JSON" in _text(at)
    bad = mutant(_set(["configs", 0, "confusion"], [[12, 0], [3, 9]]))
    at.text_area(key="t_s__w_paste").set_value(bad).run()
    assert "disagrees with the predictions" in " ".join(m.value for m in at.markdown) and not at.get("plotly_chart")
    kit.fill_gate(at, "t_s", "snn_evaluate", kit.snn_sheet(data_of()))
    assert not any("Validated" in s.value for s in at.success)                                          # no accepted result, so nothing to pass with


def test_an_own_run_is_analysed_labelled_self_reported_and_changes_with_the_file():
    own = mutant(_set(["execution_mode"], "local_nengodl"))
    at = kit.new_component("ccbench_snn_lab", TCFG)
    at.text_area(key="t_s__w_paste").set_value(own).run()
    t = _text(at)
    assert not at.exception and "run reported by you (self-reported)" in t and "cannot verify" in t and len(at.get("plotly_chart")) == 4
    table = next(d.value for d in at.dataframe if "held-out right (of 24)" in d.value.columns)
    assert list(table["held-out right (of 24)"]) == [24, 24] and list(table["neurons per channel"]) == [4, 16]

    def break_a(o):
        n = 0
        for row in o["configs"][0]["predictions"]:
            if row["id"] % 2 == 1 and n < 3:
                row["pred"], row["margin"], n = 0, -0.5, n + 1
        labels = {c["id"]: c["label"] for c in S.make_cases(3)}
        grid = R.snn_confusion((labels[r["id"]], r["pred"]) for r in o["configs"][0]["predictions"])
        o["configs"][0]["confusion"], o["configs"][0]["test_correct"] = grid, grid[0][0] + grid[1][1]
        o["execution_mode"] = "local_nengodl"
    at.text_area(key="t_s__w_paste").set_value(mutant(break_a)).run()
    table = next(d.value for d in at.dataframe if "held-out right (of 24)" in d.value.columns)
    assert list(table["held-out right (of 24)"]) == [21, 24]


def test_an_uploaded_file_is_validated_the_same_way():
    at = kit.new_component("ccbench_snn_lab", TCFG)
    at.file_uploader(key="t_s__w_upload").upload("snn_result.json", mutant(_set(["execution_mode"], "local_nengodl")).encode("utf-8"), "application/json")
    at.run()
    assert not at.exception and "run reported by you" in _text(at) and "Source: uploaded file" in _text(at)
    at2 = kit.new_component("ccbench_snn_lab", TCFG)
    at2.file_uploader(key="t_s__w_upload").upload("evil.json", b'{"lab_id": "x"}', "application/json")
    at2.run()
    assert any("not accepted" in e.value for e in at2.error) and not at2.get("plotly_chart")


def test_the_reference_pathway_is_labelled_as_analysis_only():
    at = kit.new_component("ccbench_snn_lab", TCFG)
    at.radio(key="t_s__w_source").set_value(kit.REFERENCE_CHOICE).run()
    t = _text(at)
    assert not at.exception and "maintainer reference result (analysis only)" in t and len(at.get("plotly_chart")) == 4
    assert "interpretation credit, not credit for running NengoDL" in kit.REFERENCE_CHOICE and kit.REFERENCE_CHOICE in at.radio(key="t_s__w_source").options


def test_judge_stage_wrong_then_corrected_then_passed_persists_and_resumes_from_stored_evidence():
    at = kit.new_component("ccbench_snn_lab", TCFG, durable=True)
    at.radio(key="t_s__w_source").set_value(kit.REFERENCE_CHOICE).run()
    # the encoding gate is a prerequisite of the judge gate
    jr, _ = J.record_gate(J.default_journal(), "snn_encode", kit.sheet("snn_encode"))
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    from core import persistence as persist
    persist.save_course_artifact(SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, jr)
    at = kit.new_component("ccbench_snn_lab", TCFG, durable=True)
    at.radio(key="t_s__w_source").set_value(kit.REFERENCE_CHOICE).run()
    good = kit.snn_sheet(data_of())
    kit.fill_gate(at, "t_s", "snn_evaluate", {**good, "correct_second": 22.0})
    assert not at.exception and not any("Validated" in s.value for s in at.success)
    assert "Held-out cases configuration B classifies correctly (of 24)" in _text(at) and "22" not in " ".join(e.value for e in at.error)
    kit.fill_gate(at, "t_s", "snn_evaluate", good)
    assert any("Validated" in s.value for s in at.success) and any("Worked solution" in e.label for e in at.expander)
    assert at.session_state["ccbench_labbook_store"]["completion_evidence"][G1] is False and "snn_evaluate" in at.session_state["ccbench_labbook_store"]["gate_evidence"]
    again = kit.new_component("ccbench_snn_lab", TCFG, durable=True)                                     # rebuilt session: the stored evidence, not a file, drives the page
    assert not again.exception and any("Validated" in s.value for s in again.success) and "Showing the accepted result stored when you passed this stage" in _text(again) and len(again.get("plotly_chart")) == 4


# ================================================================ migration ===============================================================================================
def test_cc7_m7_layout_and_the_learner_who_finished_it_before_the_stages_existed():
    ms = load_mission("cognitive_computing", "CC7-M7")
    lay = layout_of(ms.stages)
    assert lay["added"] == [8, 9, 10] and lay["completion"] == 11 and len(ms.stages) == 12 and lay["ids"][:8] == [f"CC7-M7-S{k}" for k in range(1, 9)] and lay["ids"][8:11] == ["CC7-M7-B1", "CC7-M7-B2", "CC7-M7-B3"]
    for s in ms.stages[8:10]:
        assert s["added_in"] == "lab-bench" and s["component"] == "ccbench_snn_lab" and s["require_completion"] is True and s["config"]["stage"] == s["design_id"]
    legacy = {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing", "progress": {"activities": {"CC7-M7": {"stage_index": 8, "completed_stages": list(range(9)), "responses": {}}}}}
    out = ps.remap_payload(legacy, {"CC7-M7": lay})["progress"]["activities"]["CC7-M7"]
    assert out["completed_stages"] == list(range(8)) and out["stage_index"] == 8 and not ({8, 9, 10, 11} & set(out["completed_stages"]))


def test_the_mission_engine_shows_the_notice_and_completion_returns_only_after_all_three_stages_pass():
    from components.cognitive_computing import aster_testkit as tk
    at = tk.new_mission("CC7-M7", durable=True)
    states = at.session_state["mission_states"]
    states["CC7-M7"] = {"stage_index": 8, "responses": {}, "completed_stages": set(range(8))}
    at.run()
    assert not at.exception and "New required lab stage" in " ".join(i.value for i in at.info) and "Encode the Pulses" in " ".join(i.value for i in at.info)
    kit.solve_bench_stage(at, "CC7-M7_8", load_mission("cognitive_computing", "CC7-M7").stages[8])
    assert not at.exception
    from components.cognitive_computing import test_arc7_support as kit7
    kit7.click_next(at, "CC7-M7")
    assert tk.stage_index(at, "CC7-M7") == 9 and 11 not in states["CC7-M7"]["completed_stages"]
    kit.solve_bench_stage(at, "CC7-M7_9", load_mission("cognitive_computing", "CC7-M7").stages[9])
    assert not at.exception
    kit7.click_next(at, "CC7-M7")
    assert tk.stage_index(at, "CC7-M7") == 10 and 11 not in states["CC7-M7"]["completed_stages"]
    kit.solve_bench_stage(at, "CC7-M7_10", load_mission("cognitive_computing", "CC7-M7").stages[10])
    assert not at.exception
    kit7.click_next(at, "CC7-M7")
    assert tk.stage_index(at, "CC7-M7") == 11 and 11 in states["CC7-M7"]["completed_stages"]


# ================================================================ isolation and the script ===============================================================================
def test_the_app_never_imports_nengodl_or_tensorflow():
    code = ("import sys; import components.visualization_registry as r; "
            "import components.cognitive_computing.ccbench_snn_lab, components.cognitive_computing.ccbench_snn_contract, components.cognitive_computing.ccbench_arc; "
            "bad = [m for m in ('nengo', 'nengo_dl', 'tensorflow', 'keras', 'torch') if m in sys.modules]; print('IMPORTED:' + ','.join(bad))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert "IMPORTED:" in out.stdout and out.stdout.strip().endswith("IMPORTED:"), (out.stdout[-300:], out.stderr[-300:])
    for name in ("ccbench_snn", "ccbench_snn_contract", "ccbench_snn_lab", "ccbench_arc"):
        tree = ast.parse((PKG / f"{name}.py").read_text(encoding="utf-8"))
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not mods & {"nengo", "nengo_dl", "tensorflow", "keras", "torch", "subprocess", "pickle", "socket", "urllib", "requests"}, (name, mods)


def test_the_lab_script_imports_the_heavy_libraries_only_inside_run_and_does_nothing_dangerous():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    top = {a.name.split(".")[0] for n in tree.body if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom)}
    assert top <= {"__future__", "argparse", "hashlib", "json", "math", "platform", "random", "sys", "time"}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                assert f.id not in {"eval", "exec", "compile", "__import__"}
            elif isinstance(f, ast.Attribute):
                platform_call = isinstance(f.value, ast.Name) and f.value.id == "platform"      # platform.system() only names the operating system
                assert f.attr not in {"popen", "loads", "load"} and (f.attr != "system" or platform_call)             # (`sim.compile` is Keras's method, not the builtin)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            assert not ({a.name.split(".")[0] for a in getattr(n, "names", [])} | {(getattr(n, "module", "") or "").split(".")[0]}) & {"subprocess", "socket", "urllib", "requests", "os", "pickle"}
    src = SCRIPT.read_text(encoding="utf-8")
    assert "import nengo_dl" in src and "def run(" in src and src.index("import nengo_dl") > src.index("def run(")


def test_the_script_fixture_dump_runs_without_nengodl_and_equals_the_apps_fixture():
    out = subprocess.run([sys.executable, str(SCRIPT), "--dump-fixture"], capture_output=True, text=True, timeout=120)
    got = json.loads(out.stdout)
    assert out.returncode == 0 and got["fixture_sha256"] == PINNED_SHA and got["test_ids"] == S.split_ids()[1] and got["train_n"] == 72
    bad = subprocess.run([sys.executable, str(SCRIPT), "--epochs", "99", "--dump-fixture"], capture_output=True, text=True, timeout=120)
    assert bad.returncode != 0 and "epochs must be" in bad.stderr


NENGODL_PY = os.environ.get("CC_NENGODL_PYTHON", "")


@pytest.mark.skipif(not NENGODL_PY or not pathlib.Path(NENGODL_PY).exists(), reason="dependency-gated: set CC_NENGODL_PYTHON to the optional Python 3.10 NengoDL environment's python executable")
def test_real_nengodl_run_produces_a_valid_repeatable_result(tmp_path):
    """Runs the script for real in the isolated environment (about ten seconds each): schema-valid output, approved versions, a measured run time, training that helps, and a second run that agrees
    within a tolerance (TensorFlow is not bit-for-bit deterministic across runs)."""
    outs = []
    for n in (1, 2):
        path = tmp_path / f"r{n}.json"
        run = subprocess.run([NENGODL_PY, str(SCRIPT), "--out", str(path)], capture_output=True, text=True, timeout=600)
        assert run.returncode == 0, run.stderr[-800:]
        res = C.validate_result(path.read_text(encoding="utf-8"))
        assert res["ok"], res["errors"]
        outs.append(res["data"])
    for k in (0, 1):
        a, b = outs[0]["configs"][k], outs[1]["configs"][k]
        assert a["train"] > a["untrained"] and a["loss"][-1] < a["loss"][0] and a["epochs"] == 8
        agree = sum(a["preds"][i] == b["preds"][i] for i in S.split_ids()[1])
        assert agree >= 22, (k, agree)                                                         # repeatable within tolerance
        labels = {c["id"]: c["label"] for c in S.make_cases(3)}
        assert S.summarise(a["preds"], a["margins"], labels)["accuracy"] >= 0.75
    assert outs[0]["mode"] == "local_nengodl" and 0 < outs[0]["seconds"] < 300 and outs[0]["versions"]["nengo_dl"] == "3.6.0"
    dump = subprocess.run([NENGODL_PY, str(SCRIPT), "--dump-fixture"], capture_output=True, text=True, timeout=120)
    assert json.loads(dump.stdout)["fixture_sha256"] == PINNED_SHA                              # Python 3.10 and 3.11 generate the same task
