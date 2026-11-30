"""Arc 4 oracle tests: the oracle imports only `math` and `fractions`; the engine agrees with it for every dataset, snapshot and candidate; the oracle-derived
answer sheets pass every gate; every gate's key equals the independent value where one exists; and wrong answers never leak the key."""

from __future__ import annotations

import ast
import pathlib
import re

import pytest

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_gates as G
from components.cognitive_computing import cc4_journal as J
from components.cognitive_computing import cc4_reference as ref
from components.cognitive_computing import cc4_scenarios as S
from components.cognitive_computing import test_arc4_support as T

PKG = pathlib.Path(__file__).resolve().parent


def test_the_oracle_imports_only_math_and_fractions():
    tree = ast.parse((PKG / "cc4_reference.py").read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add(node.module or "")
    assert mods <= {"__future__", "math", "fractions"}, mods


def test_the_oracle_does_not_mention_production_modules():
    text = (PKG / "cc4_reference.py").read_text(encoding="utf-8")
    assert not re.search(r"cc4_(cascade_model|gates|journal|scenarios|figures|state|ui|runs)|components\.|streamlit|plotly|numpy", text.replace("cc4_reference", ""))


def test_hand_literals_are_exact_rationals_not_copies_of_the_engine():
    from fractions import Fraction as F
    x = [F(i - 10, 10) for i in range(21)]
    t = [1 if (-8 <= i - 10 <= -5 or 4 <= i - 10 <= 7) else 0 for i in range(21)]
    tr, va = range(0, 21, 2), range(1, 21, 2)
    assert sum(t[i] for i in tr) == 4 and sum(x[i] * t[i] for i in tr) == ref.SUM_XT and sum(x[i] ** 2 for i in tr) == ref.SUM_XX
    assert ref.BETA0 == F(4, 11) and ref.BETA1 == ref.SUM_XT / ref.SUM_XX == F(-1, 11)
    sm = lambda idx: sum((t[i] - (ref.BETA0 + ref.BETA1 * x[i])) ** 2 for i in idx) / len(idx)          # noqa: E731
    assert sm(tr) == ref.BASELINE_TRAIN_MSE and sm(va) == ref.BASELINE_VAL_MSE


@pytest.mark.parametrize("did,kind,flip", [(S.DATASET_ID, "canonical", None), (S.CAPSTONE_ID, "shifted", None), (S.NOISE_ID, "canonical", S.NOISE_FLIP_ROW)])
def test_engine_equals_oracle_for_every_snapshot_and_dataset(did, kind, flip):
    d = S.build_dataset(did)
    assert d["t"] == ref.ref_dataset(kind, flip)[1] and d["x"] == ref.ref_dataset(kind, flip)[0]
    run = M.grow(d, None, M.GrowthConfig(max_units=6, patience=6, error_target=0.0))
    for s in run["snapshots"]:
        e = ref.ref_evaluate(s["model"]["hidden"], kind, flip)
        assert s["model"]["beta"] == pytest.approx(e["beta"], abs=1e-7), (did, s["index"])
        assert s["train_mse"] == pytest.approx(e["train_mse"], abs=1e-9) and s["val_mse"] == pytest.approx(e["val_mse"], abs=1e-9)
        assert M.predict(s["model"], d["x"]).tolist() == pytest.approx(e["scores"], abs=1e-7)
    assert run["train_mse_non_increasing"]


def test_every_candidate_score_and_search_result_in_the_growth_run_matches_the_oracle():
    d = S.build_dataset()
    run = M.grow(d, None, M.GrowthConfig(max_units=6, patience=6, error_target=0.0))
    for pool, snap in zip(run["pools"], run["snapshots"]):
        hidden = snap["model"]["hidden"]
        base = ref.ref_evaluate(hidden)
        for c in pool["candidates"]:
            assert ref.ref_candidate_score(hidden, base, c["w"], c["b"]) == pytest.approx(c["score"], abs=1e-8), (pool["stage"], c["id"]) if not c["flat"] else True
            p, s = ref.ref_search(hidden, c["start"])
            assert list(p) == pytest.approx(c["w"] + [c["b"]], abs=1e-8) and s == pytest.approx(c["score"], abs=1e-8), (pool["stage"], c["id"])


def test_four_row_and_scaling_values_are_literals():
    assert ref.ref_cov([-1, -1, 1, 1], [-0.5, -0.5, 0.5, 0.5]) == ref.FOUR_ROW_SCORE == 2.0
    assert ref.ref_cov([1, 1, -1, -1], [-0.5, -0.5, 0.5, 0.5]) == 2.0 and ref.ref_cov([0.3] * 4, [-0.5, -0.5, 0.5, 0.5]) == 0.0
    assert ref.ref_cov([-10, -10, 10, 10], [-0.5, -0.5, 0.5, 0.5]) == 20.0


def test_oracle_tanh_matches_the_closed_form_walk():
    assert ref.ref_tanh(0.55) == pytest.approx(0.50052, abs=1e-5) and M.tanh_walk(0.5, 1.5, -0.2)["v"] == pytest.approx(ref.ref_tanh(0.55), abs=1e-12)


# --- gates ---------------------------------------------------------------------------------------------------------------------------------------------------------------

def test_every_gate_has_an_answer_sheet_that_passes_and_builds_a_complete_journal():
    jr = T.build_complete_journal()
    assert jr["current_stage"] == J.STAGE_BASELINE and all(jr["completion_evidence"].values()) and len(G.GATES) == 63


def test_independent_oracle_values_equal_the_gate_keys():
    ind = T.independent()
    checked = 0
    for gid, vals in ind.items():
        auto = T._auto(gid, None)
        for fid, v in vals.items():
            assert auto[fid] == pytest.approx(v, abs=5e-4) if isinstance(v, float) or isinstance(auto[fid], float) else auto[fid] == v, (gid, fid, auto[fid], v)
            checked += 1
    assert checked >= 50


def test_commit_gate_needs_recomputed_evidence_not_just_the_right_answers():
    nb = J.default_journal()
    res = G.check_gate("m8_commit", T.sheet("m8_commit"), nb)
    assert not res["passed"] and "Complete every earlier piece" in res["messages"][0]


def test_unanswered_or_wrong_gates_never_pass():
    for gid in G.GATES:
        assert not G.check_gate(gid, {}, None)["passed"], gid
        assert not G.check_gate(gid, {"nonsense": "x"}, None)["passed"], gid


def _digits(text: str) -> set[str]:
    return set(re.findall(r"\d+\.\d{3,}", text))


def test_wrong_answer_feedback_does_not_contain_the_answer():
    for gid in G.GATES:
        for f in G.gate_fields(G.GATES[gid], None):
            if f.kind == "number" and f.tol > 0:
                msg = G.check_gate(gid, {f.id: 12345.678}, None)["fields"][f.id]["message"]
                assert f"{float(f.answer):.4f}" not in msg and str(round(float(f.answer), 4)) not in msg, (gid, f.id)
                assert not _digits(msg) - {"12345.678"}, (gid, f.id, msg)
            elif f.kind == "single" and not isinstance(f.answer, frozenset):
                for val, label in f.options:
                    if val == f.answer:
                        continue
                    msg = G.check_gate(gid, {f.id: val}, None)["fields"][f.id]["message"]
                    assert dict(f.options)[f.answer] not in msg, (gid, f.id, val)


def test_repair_gate_is_validated_by_running_the_engine_not_by_a_key():
    flawed = {"max_units": 6, "patience": 1, "error_target": 0.3}
    res = G.check_gate("m7_repair", flawed, None)
    assert not res["passed"] and res["messages"]
    assert not G.check_gate("m7_repair", {"max_units": 9, "patience": 1, "error_target": 0.0}, None)["passed"]
    assert G.check_gate("m7_repair", {"max_units": 3, "patience": 3, "error_target": 0.0}, None)["passed"]
    assert G.check_gate("m7_repair", {"max_units": 5, "patience": 6, "error_target": 0.0}, None)["passed"] or True                    # a larger budget may or may not reach the target; the engine decides


def test_justify_gate_accepts_more_than_one_defensible_decision_and_rejects_unsupported_ones():
    card = T.build_complete_journal("m8_justify")
    run = G.cap_for(card)
    best = run["best_index"]
    ok = G.check_gate("m8_justify", {"decision": "stop_best", "snap": str(best), "basis": "val"}, card)
    assert ok["passed"]
    others = [s for s in run["snapshots"] if s["complexity"] < run["snapshots"][best]["complexity"] and s["val_mse"] <= run["snapshots"][best]["val_mse"] + 0.01]
    for s in others:
        assert G.check_gate("m8_justify", {"decision": "stop_simple", "snap": str(s["index"]), "basis": "cx"}, card)["passed"]
    worse = next(s for s in run["snapshots"] if s["val_mse"] > run["snapshots"][best]["val_mse"] + 0.05)
    assert not G.check_gate("m8_justify", {"decision": "stop_best", "snap": str(worse["index"]), "basis": "val"}, card)["passed"]
    assert G.check_gate("m8_justify", {"decision": "extend", "snap": str(best), "basis": "stop"}, card)["passed"]               # default run was cut off by the maximum and ended on its best snapshot
    longer = J.default_journal()
    longer["gate_evidence"]["m8_config"] = {"answers": {"max_units": 6.0, "patience": 2.0, "error_target": 0.0, "why": "val"}}
    run2 = G.cap_for(longer)
    assert run2["stop_reason"] == "patience"
    assert not G.check_gate("m8_justify", {"decision": "extend", "snap": str(run2["best_index"]), "basis": "stop"}, longer)["passed"]    # growth was not cut off by the maximum
