"""Test-support code for Arc 1 (never imported by the learner-facing app): AppTest drivers that perform the genuine interaction each Arc 1
stage asks for, using real widget events, plus hand-derived gate sheets from the independent oracle. Reuses the generic AppTest helpers of
the Arc 0 test kit (mission/component runners, Next-button helpers) without modifying it."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc1_ffn_card as C
from components.cognitive_computing import cc1_ffn_gates as G
from components.cognitive_computing import cc1_ffn_reference as ref
from components.cognitive_computing.aster_testkit import (  # noqa: F401  (re-exported for the tests)
    SHARED_BACKEND, click_next, goto, new_component, new_mission, next_is_disabled, stage_index)
from core.mission_loader import load_mission

def build_complete_card() -> dict:
    """Drive the pure card API through the whole arc with the hand-written sheets (one valid recorded experiment)."""
    card = C.default_card()
    card, err = C.record_experiment(card, "W1[1,1]", 1.6, ["FFN-P1", "FFN-P4"], "increase")
    assert err is None
    for gid in G.GATES:
        card, res = C.record_gate(card, gid, ref.GATE_SHEETS[gid])
        assert res["passed"], (gid, res)
    return card


_RECORD_KINDS = {"observation": "single", "first_layer": "single"}


def field_kind(gate_id: str, fid: str) -> str:
    gate = G.GATES[gate_id]
    for f in gate.fields:
        if f.id == fid:
            return f.kind
    return _RECORD_KINDS[fid]


def fill_gate(at: AppTest, iid: str, gate_id: str, answers: dict, submit: bool = True) -> AppTest:
    for fid, value in answers.items():
        kind = field_kind(gate_id, fid)
        key = f"{iid}__{fid}"
        if kind == "single":
            at.radio(key=key).set_value(value)
        elif kind == "multi":
            at.multiselect(key=key).set_value(list(value))
        elif kind == "number":
            at.number_input(key=key).set_value(float(value))
    at.run()
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def _sheet(gate_id: str) -> dict:
    return ref.GATE_SHEETS[gate_id]


def _slide(at: AppTest, key: str, *values) -> None:
    for v in values:
        at.slider(key=key).set_value(v).run()


def _solve_neuron(at: AppTest, iid: str, mode: str, view: str) -> None:
    if (mode, view) == ("single_neuron", "predict"):
        at.radio(key=f"{iid}__pred").set_value("it depends on the other terms too").run()
        at.toggle(key=f"{iid}__reveal").set_value(True).run()
    elif (mode, view) == ("single_neuron", "features"):
        for f in ("x1", "x2"):
            at.selectbox(key=f"{iid}__feature").set_value(f).run()
    elif (mode, view) == ("single_neuron", "wires"):
        for t in ("x1", "x2", "bias"):
            at.radio(key=f"{iid}__term").set_value(t).run()
    elif (mode, view) == ("single_neuron", "build_sum"):
        at.select_slider(key=f"{iid}__step").set_value("5 · apply the activation").run()
    elif (mode, view) == ("single_neuron", "hand"):
        fill_gate(at, iid, "m1_hand", _sheet("m1_hand"))
    elif (mode, view) == ("single_neuron", "change_input"):
        at.radio(key=f"{iid}__pred").set_value("rise").run()
        _slide(at, f"{iid}__x1", 0.5, 0.9, 1.0)
    elif (mode, view) == ("single_neuron", "check"):
        fill_gate(at, iid, "m1_check", _sheet("m1_check"))
    elif (mode, view) == ("bias_explorer", "side_by_side"):
        for b in (-1.0, 0.0):
            at.select_slider(key=f"{iid}__b2").set_value(b).run()
    elif (mode, view) == ("bias_explorer", "slider"):
        _slide(at, f"{iid}__b", -1.0, 0.0, 1.0)
    elif (mode, view) == ("bias_explorer", "line"):
        _slide(at, f"{iid}__b", -1.0, 0.5)
    elif (mode, view) == ("bias_explorer", "algebra"):
        at.select_slider(key=f"{iid}__alg").set_value("Insert b = −0.4").run()
    elif (mode, view) in (("bias_explorer", "calc"), ("bias_explorer", "shift"), ("bias_explorer", "diag")):
        gid = {"calc": "m2_calc", "shift": "m2_shift", "diag": "m2_diag"}[view]
        fill_gate(at, iid, gid, _sheet(gid))
    elif (mode, view) == ("activation_switchboard", "same_z"):
        at.radio(key=f"{iid}__pred").set_value("all different").run()
        _slide(at, f"{iid}__z", 0.0, 2.0)
    elif (mode, view) == ("activation_switchboard", "relu"):
        _slide(at, f"{iid}__z", -1.0, 0.0, 1.0)
    elif (mode, view) == ("activation_switchboard", "sigmoid"):
        _slide(at, f"{iid}__z", -1.0, 0.5)
    elif (mode, view) == ("activation_switchboard", "tanh_identity"):
        for fn in ("identity", "tanh"):
            at.radio(key=f"{iid}__fn").set_value(fn).run()
    else:
        gid = {"compare": "m3_compare", "roles": "m3_roles", "score": "m3_score", "reason": "m3_reason"}[view]
        fill_gate(at, iid, gid, _sheet(gid))


def _solve_network(at: AppTest, iid: str, mode: str, view: str) -> None:
    gates_by_view = {("architecture_inspector", "scaling"): "m4_scale", ("architecture_inspector", "flow"): "m4_order",
                     ("architecture_inspector", "shape_gate"): "m4_shapes", ("forward_pass", "h1"): "m5_h1", ("forward_pass", "h2"): "m5_h2",
                     ("forward_pass", "relu"): "m5_relu", ("forward_pass", "logit"): "m5_logit", ("forward_pass", "sigmoid"): "m5_sigmoid",
                     ("forward_pass", "read"): "m5_read", ("forward_pass", "second"): "m5_p2", ("forward_pass", "independent"): "m5_indep",
                     ("parameter_playground", "surprise"): "m6_surprise", ("parameter_playground", "record"): "m6_record"}
    if (mode, view) in gates_by_view:
        gid = gates_by_view[(mode, view)]
        fill_gate(at, iid, gid, _sheet(gid))
    elif (mode, view) == ("architecture_inspector", "layers"):
        at.select_slider(key=f"{iid}__reveal").set_value("add the output layer").run()
    elif (mode, view) in (("architecture_inspector", "vector"), ("architecture_inspector", "hidden")):
        for p in ("FFN-P2", "FFN-P3"):
            at.selectbox(key=f"{iid}__pt").set_value(p).run()
    elif (mode, view) == ("architecture_inspector", "matrix"):
        for c in ("W1[1,1]", "W1[1,2]", "W1[2,2]"):
            at.radio(key=f"{iid}__cell").set_value(c).run()
    elif (mode, view) == ("architecture_inspector", "shapes"):
        at.selectbox(key=f"{iid}__r2").set_value(3).run()          # 2x2 times 3x1 is invalid; the default pair is valid
    elif (mode, view) == ("forward_pass", "load"):
        for g in ("W⁽¹⁾ and b⁽¹⁾ (hidden layer)", "everything"):
            at.radio(key=f"{iid}__grp").set_value(g).run()
    elif (mode, view) == ("parameter_playground", "microscope"):
        for g in ("Fixed: the canonical network and the baseline P1 result", "Controlled: the input point and one parameter at a time"):
            at.radio(key=f"{iid}__grp").set_value(g).run()
    elif (mode, view) == ("parameter_playground", "input"):
        at.radio(key=f"{iid}__pred").set_value("a little").run()
        _slide(at, f"{iid}__x1", 0.3, 0.6, 0.9)
    elif (mode, view) == ("parameter_playground", "weight"):
        _slide(at, f"{iid}__val_W1[1,1]", 1.6, 0.4)
    elif (mode, view) == ("parameter_playground", "bias_act"):
        _slide(at, f"{iid}__val_b1[1]", -0.3)
        at.selectbox(key=f"{iid}__act").set_value("identity").run()
    elif (mode, view) == ("parameter_playground", "surface"):
        _slide(at, f"{iid}__val_W1[1,1]", 1.6, 0.4)
    elif (mode, view) == ("parameter_playground", "experiment"):
        _slide(at, f"{iid}__val_W1[1,1]", 1.6)
        at.radio(key=f"{iid}__pred").set_value("increase").run()
        at.button(key=f"{iid}__record").click().run()
    else:
        raise AssertionError((mode, view))


def _solve_xor(at: AppTest, iid: str, mode: str, view: str) -> None:
    if (mode, view) == ("linear_separation", "line"):
        for w in (0.5, 1.5, 2.0, 0.0):
            _slide(at, f"{iid}__w1", w)
    elif (mode, view) == ("linear_separation", "zero_locus"):
        for r in ("00", "01", "11"):
            at.radio(key=f"{iid}__row").set_value(r).run()
    elif (mode, view) == ("linear_separation", "counterexample"):
        fill_gate(at, iid, "m7_counter", _sheet("m7_counter"))
    elif (mode, view) == ("linear_separation", "proof"):
        fill_gate(at, iid, "m7_proof", _sheet("m7_proof"))
    elif (mode, view) == ("xor_network", "hidden"):
        for r in ("00", "01", "11"):
            at.radio(key=f"{iid}__row").set_value(r).run()
    elif (mode, view) == ("xor_network", "execute"):
        fill_gate(at, iid, "m7_exec", _sheet("m7_exec"))
    elif (mode, view) == ("xor_network", "compare"):
        for w in ("One linear threshold unit (your line)", "Two-hidden-unit ReLU network"):
            at.radio(key=f"{iid}__which").set_value(w).run()
    elif (mode, view) == ("xor_network", "transfer"):
        fill_gate(at, iid, "m7_transfer", _sheet("m7_transfer"))
    else:
        raise AssertionError((mode, view))


_HANDOVER = {"architecture": "m8_arch", "predict_run": "m8_predict", "numeric": "m8_numeric", "perturb": "m8_perturb", "claims": "m8_claims",
             "limits": "m8_limits", "save": "m8_save", "dossier": "m8_dossier"}


def solve_stage(at: AppTest, iid: str, component: str, cfg: dict) -> None:
    mode, view = cfg.get("mode"), cfg.get("view")
    if component == "cc1_neuron_lab":
        _solve_neuron(at, iid, mode, view)
    elif component == "cc1_network_lab":
        _solve_network(at, iid, mode, view)
    elif component == "cc1_xor_lab":
        _solve_xor(at, iid, mode, view)
    elif component == "cc1_handover_lab":
        gid = _HANDOVER[view]
        fill_gate(at, iid, gid, _sheet(gid))
    else:
        raise AssertionError(component)


def solve_current_stage(at: AppTest, mid: str) -> dict:
    idx = stage_index(at, mid)
    stage = load_mission("cognitive_computing", mid).stages[idx]
    if stage["type"] == "visualization":
        solve_stage(at, f"{mid}_{idx}", stage["component"], stage.get("config", {}))
    return stage


def play_mission(at: AppTest, mid: str, observe=None) -> list[dict]:
    """Play every stage of a mission through the real Mission Engine, pressing Next only when the engine enables it."""
    stages = load_mission("cognitive_computing", mid).stages
    played = []
    for idx, stage in enumerate(stages):
        assert stage_index(at, mid) == idx, (mid, idx, stage_index(at, mid))
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if stage["type"] == "completion":
            played.append(stage)
            break
        if observe:
            observe(at, mid, idx, stage)
        solve_current_stage(at, mid)
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        click_next(at, mid)
        played.append(stage)
    return played
