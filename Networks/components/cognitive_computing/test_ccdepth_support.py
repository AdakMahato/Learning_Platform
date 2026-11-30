"""Test support for the depth stages (named test_*_support so the hygiene scans treat it as test support): answer sheets derived from the server-side keys and AppTest drivers that set the real
widgets of a depth stage. Nothing here is imported by the learner-facing app."""

from __future__ import annotations

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing.aster_testkit import new_component  # noqa: F401  (re-exported for the tests)
from components.cognitive_computing.ccdepth_keys import KEYS


def content() -> dict:
    from components.cognitive_computing.ccdepth_arc import ARC
    return ARC.content


def public_field(gate_id: str, field_id: str) -> dict:
    return next(f for f in content()["gates"][gate_id]["fields"] if f["id"] == field_id)


def sheet(gate_id: str) -> dict:
    """The accepted answers of one gate in the form the widgets take: numbers as floats, choices as their display text, rows as {row id: display text}, multi as a list of display texts."""
    out: dict = {}
    for spec in KEYS[gate_id]["fields"]:
        f = public_field(gate_id, spec["id"])
        if spec["mode"] == "num":
            out[spec["id"]] = float(spec["key"])
        elif spec["mode"] == "str":
            out[spec["id"]] = next(o for o in f["options"] if core.norm_str(o) == spec["key"])
        elif spec["mode"] == "set":
            out[spec["id"]] = [o for o in f["options"] if core.norm_str(o) in spec["key"]]
        elif spec["mode"] == "map":
            out[spec["id"]] = {rid: next(o for o in f["options"] if core.norm_str(o) == core.norm_str(spec["key"][rid])) for rid, _ in f["rows"]}
    return out


def fill_gate(at, iid: str, gate_id: str, answers: dict, submit: bool = True):
    for fid, value in answers.items():
        f = public_field(gate_id, fid)
        key = f"{iid}__{fid}"
        if f["kind"] == "number":
            at.number_input(key=key).set_value(float(value))
        elif f["kind"] == "choice":
            at.radio(key=key).set_value(value)
        elif f["kind"] == "multi":
            at.multiselect(key=key).set_value(list(value))
        elif f["kind"] == "rows":
            for rid, opt in value.items():
                at.selectbox(key=f"{key}__{rid}").set_value(opt)
    at.run()
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def wrong_sheet(gate_id: str) -> dict:
    """An answer sheet in which exactly one field (the first choice, else the first number) is wrong."""
    good = sheet(gate_id)
    for spec in KEYS[gate_id]["fields"]:
        f = public_field(gate_id, spec["id"])
        if f["kind"] == "choice":
            bad = next(o for o in f["options"] if core.norm_str(o) != spec["key"])
            return {**good, spec["id"]: bad}
    for spec in KEYS[gate_id]["fields"]:
        if spec["mode"] == "num":
            return {**good, spec["id"]: float(spec["key"]) + 1000.0}
    raise AssertionError(gate_id)


def full_journal(skip: tuple[str, ...] = ()):
    """A journal in which every gate except the commit gate (and `skip`) has been passed from the accepted answers."""
    from components.cognitive_computing.ccdepth_arc import ARC, COMMIT
    jr = ARC.journal.default_journal()
    for gid in ARC.gates.gates:
        if gid == COMMIT or gid in skip:
            continue
        jr, res = ARC.journal.record_gate(jr, gid, sheet(gid))
        assert res["passed"], (gid, res)
    return jr


def solve_depth_stage(at, iid: str, stage: dict) -> None:
    """Solve a mission-YAML depth stage through its real widgets (the commit stage is given a record in which every other gate has been passed)."""
    gid = content()["stages"][[s["design_id"] for s in content()["stages"]].index(stage["design_id"])]["gate"]
    if gid == "depth_commit":
        at.session_state["ccdepth_labbook_store"] = full_journal()
        at.run()
    fill_gate(at, iid, gid, sheet(gid))
