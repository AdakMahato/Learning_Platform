"""Depth stages assembly: the arc-style API (gates, record, state, UI) for the assessed stages added to existing missions of Arcs 9-11, 14, 15 and 16 to deepen thin topics.

Same recipe as the lab bench (`ccbench_arc`): the shared design gate set, journal, state and stage renderer of the Arc 9-16 runtime, with its own artifact key `cc_depth_labbook`, so no
Arc 0-16 labbook, the lab bench record or any gate contract is touched. The record has eight evidence checks (one per topic family) and a commit gate (`depth_commit`, the integration stage).
Every key is computed from a deterministic engine; no key reads anything the learner typed except through the engine, and a held-out result is never part of a key."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing.cc916_runtime import _wrap_derive
from components.cognitive_computing.cclab_journal import ArcSpec, make_journal
from components.cognitive_computing.cclab_state import make_state
from components.cognitive_computing.cclab_ui import make_ui as _make_base_ui
from components.cognitive_computing.ccdepth_keys import KEYS

CONTENT_ID = "depth"
COMMIT = "depth_commit"
FINAL_STAGE = "depth_complete"
IN_PROGRESS = "ccdepth_in_progress"
ADDED_TAG = "depth-gap"
DERIVED = ("scenario", "depth_record")
NOTE = ("Synthetic teaching data and deterministic code: nothing here is a real station, a real model, a production data platform or the IBM Watson service. "
        "Every simplified model is labelled as one where it is used.")


def _load_content() -> dict:
    if CONTENT_ID not in core._CONTENT:
        path = core.CONTENT_DIR / f"{CONTENT_ID}.json"
        core._CONTENT[CONTENT_ID] = json.loads(path.read_text(encoding="utf-8"))
    return core._CONTENT[CONTENT_ID]


def _derive(jr: dict, P, A) -> dict:
    """The committed record: one recomputed row per passed gate (what the learner established, from the engines - never from a stored flag)."""
    from components.cognitive_computing import ccdepth_record as REC
    rows = REC.rows(P)
    return {"scenario": {"canonical_id": "Aster depth stages (synthetic)", "note": NOTE},
            "depth_record": ({"topics": rows, "limitation": REC.LIMITATION} if P(COMMIT) else None)}


def make_depth():
    content = _load_content()
    base = core.build_gateset(CONTENT_ID, KEYS)
    gates = core.DesignGateSet(base.arc, base.gates, base._titles, base.dynamic)
    groups = {i: tuple(c["gates"]) for i, c in enumerate(content["checks"])}
    check_names = tuple(c["name"] for c in content["checks"])
    pred = tuple((gid, g.fields[0].id) for gid, g in gates.gates.items() if g.prediction)
    spec = ArcSpec(arc="DEPTH", key=content["artifact_key"], gates=gates, groups=groups, check_names=check_names, commit_gate=COMMIT, in_progress_stage=IN_PROGRESS, final_stage=FINAL_STAGE,
                   saved_check="A valid, saved depth record", derived_keys=DERIVED + ("predictions",), derive=_wrap_derive(_derive, spec_pred=pred, n="depth"), prediction_gates=pred)
    journal = make_journal(spec)
    state = make_state(journal, "ccdepth", {})
    ui = _make_base_ui(gates, journal, state, NOTE, COMMIT)
    stage_index = {s["design_id"]: s for s in content["stages"]}
    api = SimpleNamespace(n="depth", content=content, gates=gates, journal=journal, state=state, base=ui, spec=spec, note=NOTE, stage_index=stage_index)
    api.is_complete = lambda iid: state.is_explored(iid) or state.is_gate_instance_complete(iid)
    return api


ARC = make_depth()
