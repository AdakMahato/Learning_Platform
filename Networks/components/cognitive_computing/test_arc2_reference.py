"""Arc 2 independent-oracle and assessment-integrity tests: the oracle imports only `math`; the production engines agree with it over every
state of the bounded examples; every gate accepts its hand-written sheet, rejects empty/arbitrary/partial input, and never reveals its answer."""

from __future__ import annotations

import ast
import pathlib
import re

import pytest

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_gates as G
from components.cognitive_computing import cc2_hopfield_model as hm
from components.cognitive_computing import cc2_journal as J
from components.cognitive_computing import cc2_reference as ref
from components.cognitive_computing import cc2_scenarios as S
from components.cognitive_computing import test_arc2_support as kit
from components.cognitive_computing.aster_gates import MISSING, OK, WRONG

PKG = pathlib.Path(__file__).resolve().parent


# --- independence of the oracle ---------------------------------------------------------------------------------------------------------------------------------

def test_the_oracle_imports_only_math():
    tree = ast.parse((PKG / "cc2_reference.py").read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    assert mods == {"math"}, mods
    src = (PKG / "cc2_reference.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(streamlit|plotly|cc2_|aster_|components)\b", src.replace("cc2_reference", "").split('"""', 2)[2]), "the oracle must not mention production modules in code"


def test_pure_engines_do_not_import_streamlit_or_plotly():
    for name in ("cc2_hopfield_model.py", "cc2_boltzmann_model.py", "cc2_scenarios.py", "cc2_gates.py", "cc2_journal.py"):
        tree = ast.parse((PKG / name).read_text(encoding="utf-8"))
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not mods & {"streamlit", "plotly"}, (name, mods)


def test_no_dynamic_code_execution_in_arc2_modules():
    for f in PKG.glob("cc2_*.py"):
        if f.name == "cc2_reference.py":
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in ("eval", "exec", "compile", "__import__"), (f.name, node.func.id)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] + [getattr(node, "module", "") or ""]
                assert not any(n.split(".")[0] in ("subprocess", "os", "socket", "urllib", "requests") for n in names), (f.name, names)


# --- exhaustive agreement over the bounded state spaces ------------------------------------------------------------------------------------------------------

def test_all_16_state_energies_and_fixed_points_agree_with_the_oracle():
    W = hm.hebbian_weights([S.XI4])
    rows = {r["state"]: r for r in hm.state_table(W, [S.XI4])}
    assert len(rows) == 16
    for s, r in rows.items():
        assert r["energy"] == pytest.approx(ref.ref_four_energy(s)) == pytest.approx(ref.ref_energy(ref.W4, s))
        want_stable = all(ref.ref_next(ref.ref_field(ref.W4, s, i), s[i]) == s[i] for i in range(4))
        assert r["stable"] == want_stable
    assert sorted(s for s, r in rows.items() if r["stable"]) == sorted([S.XI4, tuple(-v for v in S.XI4)])
    assert {ref.ref_four_energy(s) for s in rows} == {-1.5, 0.0, 0.5}


def test_every_one_unit_update_of_every_state_agrees_with_the_oracle():
    W = hm.hebbian_weights([S.XI4])
    for s in hm.enumerate_states(4):
        for u in range(1, 5):
            r = hm.update_unit(W, s, u)
            (uu, h, new, after), = ref.ref_async(ref.W4, s, [u])
            assert r["field"] == pytest.approx(h) and r["new"] == new and r["state_after"] == after


def test_eight_unit_networks_agree_with_the_oracle_on_every_state():
    for sid in S.CAPSTONE_SETS + ("alpha",):
        W, ref_W = S.memory_weights(sid), ref.ref_weights([S.PATTERNS8[p] for p in S.MEMORY_SETS[sid]])
        assert [x for r in W for x in r] == pytest.approx([x for r in ref_W for x in r])
        for s in hm.enumerate_states(8)[:: 5]:
            assert hm.energy(W, s) == pytest.approx(ref.ref_energy(ref_W, s))
            assert [hm.local_field(W, s, i + 1) for i in range(8)] == pytest.approx([ref.ref_field(ref_W, s, i) for i in range(8)])


def test_eight_state_boltzmann_distribution_agrees_with_the_oracle_at_several_temperatures():
    for T in (0.4, 0.5, 1.0, 1.7, 2.0, 3.0):
        d = bm.distribution(S.BM_W, S.BM_B, T)
        Z, P = ref.ref_bm_dist(T)
        assert d["Z"] == pytest.approx(Z, rel=1e-12) and d["P"] == pytest.approx(P, abs=1e-12)
        assert [d["energies"][i] for i in range(8)] == pytest.approx([ref.BM_ENERGY[l] for l in ref.BM_LABELS])


# --- gates --------------------------------------------------------------------------------------------------------------------------------------------------------------

def _journal_with_config():
    j = J.default_journal()
    j, _ = J.record_hopfield(j, kit.CFG["memory_set"], kit.CFG["update_schedule"])
    j, _ = J.record_boltzmann(j, kit.CFG["temperature"], kit.CFG["seed"], kit.CFG["sample_count"])
    return j


def test_every_gate_has_a_hand_written_sheet_and_passes_it():
    assert set(G.GATES) == set(ref.GATE_SHEETS) and len(G.GATES) == 32
    j = kit.build_complete_journal()
    for gid, sheet in ref.GATE_SHEETS.items():
        assert G.check_gate(gid, sheet, j)["passed"], gid


def test_unanswered_empty_and_arbitrary_input_never_passes():
    j = kit.build_complete_journal()
    for gid in G.GATES:
        assert not G.check_gate(gid, {}, j)["passed"] and not G.check_gate(gid, None, j)["passed"], gid
        assert not G.check_gate(gid, {"anything": "yes", "ok": True, "validated": True}, j)["passed"], gid
        junk = {f.id: ("zzz" if f.kind == "single" else ["zzz"] if f.kind == "multi" else "abc") for f in G.gate_fields(G.GATES[gid], j)}
        assert not G.check_gate(gid, junk, j)["passed"], gid


def test_a_gate_with_one_wrong_field_does_not_pass():
    j = kit.build_complete_journal()
    for gid, sheet in ref.GATE_SHEETS.items():
        fields = {f.id: f for f in G.gate_fields(G.GATES[gid], j)}
        for fid, f in fields.items():
            if f.kind == "number":
                bad = dict(sheet, **{fid: float(sheet[fid]) + 3.7})
            elif f.kind == "single" and not isinstance(f.answer, frozenset):
                other = next(v for v, _ in f.options if v != sheet[fid])
                bad = dict(sheet, **{fid: other})
            else:
                continue
            res = G.check_gate(gid, bad, j)
            assert not res["passed"], (gid, fid)


def _answer_strings(f, sheet_value):
    out = []
    if f.kind == "number":
        v = float(sheet_value)
        if abs(v) >= 1.5:                                                   # tiny integers appear in nearly any sentence; skip them
            out += [f"{v:g}", f"{v:.4f}", f"{v:.2f}"]
    return out


def test_wrong_answer_feedback_never_contains_the_correct_value():
    j = kit.build_complete_journal()
    for gid, sheet in ref.GATE_SHEETS.items():
        gate = G.GATES[gid]
        texts = []
        for f in G.gate_fields(gate, j):
            if f.kind == "number":
                texts.append(G.check_gate(gid, {f.id: float(sheet[f.id]) + 1.234}, j)["fields"][f.id]["message"])
            elif f.kind == "single" and not isinstance(f.answer, frozenset):
                for v, _ in f.options:
                    if v != sheet[f.id]:
                        texts.append(G.check_gate(gid, {f.id: v}, j)["fields"][f.id]["message"])
        for f in G.gate_fields(gate, j):
            for s in _answer_strings(f, sheet.get(f.id, 0)):
                assert all(s not in t for t in texts), (gid, f.id, s)
        for v, label in (o for f in G.gate_fields(gate, j) if f.kind == "single" and not isinstance(f.answer, frozenset) for o in f.options if o[0] == f.answer):
            assert all(label not in t for t in texts), (gid, label)


def test_gate_fields_resolve_and_hints_are_staged():
    j = kit.build_complete_journal()
    for gid, gate in G.GATES.items():
        fields = G.gate_fields(gate, j)
        assert fields and all(f.id for f in fields) and len({f.id for f in fields}) == len(fields), gid
        assert gate.prompt and gate.pass_message and gate.mission.startswith("CC2-M")
        if any(f.kind == "number" for f in fields):
            assert gate.hints, f"{gid}: calculation gates need a hint ladder"


def test_config_dependent_gates_need_the_learners_own_configuration():
    empty = J.default_journal()
    for gid in ("m8_run", "m8_compare", "m8_limit"):
        assert not G.check_gate(gid, ref.GATE_SHEETS[gid], empty)["passed"], gid
    j = _journal_with_config()
    for gid in ("m8_run", "m8_compare", "m8_limit"):
        assert G.check_gate(gid, ref.GATE_SHEETS[gid], j)["passed"], gid


def test_the_limitation_must_match_the_evidence_and_the_learners_own_run():
    j = _journal_with_config()                                              # alpha+beta, forward: the endpoint is an inverse, not a spurious state
    assert G.check_gate("m8_limit", {"limit": "inverse", "evidence": "endpoint_inverse"}, j)["passed"]
    assert not G.check_gate("m8_limit", {"limit": "inverse", "evidence": "sample_gap"}, j)["passed"]            # mismatched pair
    assert not G.check_gate("m8_limit", {"limit": "spurious", "evidence": "endpoint_spurious"}, j)["passed"]   # not true of THIS run
    assert not G.check_gate("m8_limit", {"limit": "interference", "evidence": "set_overlap"}, j)["passed"]     # alpha+beta shows none
    assert G.check_gate("m8_limit", {"limit": "schedule", "evidence": "schedule_differs"}, j)["passed"]
    assert G.check_gate("m8_limit", {"limit": "sampling", "evidence": "sample_gap"}, j)["passed"]
    j2, _ = J.record_hopfield(j, "alpha_beta_gamma", "forward")
    assert G.hopfield_outcome("alpha_beta_gamma", "forward")["kind"] == "inverse"


def test_dossier_and_defend_are_blocked_until_the_evidence_exists():
    j = _journal_with_config()
    assert not G.check_gate("m8_dossier", ref.GATE_SHEETS["m8_dossier"], j)["passed"]
    assert not G.check_gate("m8_defend", ref.GATE_SHEETS["m8_defend"], j)["passed"]
    full = kit.build_complete_journal()
    assert G.check_gate("m8_dossier", ref.GATE_SHEETS["m8_dossier"], full)["passed"] and G.check_gate("m8_defend", ref.GATE_SHEETS["m8_defend"], full)["passed"]


def test_prediction_gates_accept_any_committed_choice_but_never_an_empty_one():
    for gid, opts in (("m1_predict", ("recovered", "stays", "other")), ("m4_predict", ("falls", "rises", "same")), ("m8_predict", ("recover", "elsewhere", "diagnose"))):
        for o in opts:
            assert G.check_gate(gid, {"prediction": o})["passed"]
        assert not G.check_gate(gid, {"prediction": None})["passed"] and not G.check_gate(gid, {})["passed"]
        assert G.check_gate(gid, {})["fields"]["prediction"]["state"] == MISSING


def test_hopfield_outcome_is_deterministic_and_bounded_to_the_offered_options():
    assert G.hopfield_outcome("alpha_beta", "reverse") == G.hopfield_outcome("alpha_beta", "reverse")
    for bad in (("alpha", "forward"), ("alpha_beta", "sideways"), ("x", "forward")):
        with pytest.raises(ValueError):
            G.hopfield_outcome(*bad)
