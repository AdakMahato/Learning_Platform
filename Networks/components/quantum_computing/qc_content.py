"""Loads and validates UCS619 course content (YAML in courses/quantum_computing/content/). No Streamlit."""

from __future__ import annotations

import pathlib
from typing import Any

import yaml

from components.quantum_computing.qc_gate import GRADERS, GateSpecError

CONTENT_DIR = pathlib.Path(__file__).resolve().parents[2] / "courses" / "quantum_computing" / "content"
CLASSES = ("G", "F", "O", "H")


class ContentError(ValueError):
    """Course content is malformed (message names mission, stage id and expectation)."""


def load_mission(mission_id: str) -> dict[str, Any]:
    arc, m = mission_id.lower().split("-")
    path = CONTENT_DIR / f"{arc}_{m}.yaml"
    if not path.is_file():
        raise ContentError(f"mission {mission_id}: content file {path.name} not found")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    validate_mission(data, mission_id)
    return data


def available_missions() -> list[str]:
    return sorted(f"{p.stem.split('_')[0].upper()}-{p.stem.split('_')[1].upper()}" for p in CONTENT_DIR.glob("qc?_m?.yaml"))


def _interaction_options(it: dict) -> set[str]:
    k = it.get("kind")
    if k == "order_cards":
        return set(it.get("cards", {}))
    if k == "evidence_card":
        return set(it.get("options", {}))
    if k == "classify_cards":
        return set(it.get("items", {}))
    if k == "state_match":
        return set(it.get("choices", {}))
    return set()


def validate_mission(data: dict, mission_id: str) -> None:
    if data.get("mission", {}).get("id") != mission_id:
        raise ContentError(f"mission {mission_id}: file declares mission id {data.get('mission', {}).get('id')!r}")
    seen = set()
    for s in data.get("stages", []):
        sid = s.get("id", "?")
        if not str(sid).startswith(mission_id + "-S") or sid in seen:
            raise ContentError(f"{sid}: stage id not under {mission_id} or duplicated")
        seen.add(sid)
        if s.get("cls") not in CLASSES:
            raise ContentError(f"{sid}: class must be one of {CLASSES}")
        if not s.get("teaching", "").strip() or not s.get("title", "").strip():
            raise ContentError(f"{sid}: empty teaching/title (placeholder stages are not allowed)")
        it = s.get("interaction")
        if s["cls"] != "H" and not it:
            raise ContentError(f"{sid}: stage has no interaction")
        gate = s.get("gate")
        if (s["cls"] == "G") != bool(gate):
            raise ContentError(f"{sid}: class {s['cls']} but gate {'present' if gate else 'absent'}")
        if gate:
            if gate.get("kind") not in GRADERS:
                raise GateSpecError(f"{sid}: unknown grader kind {gate.get('kind')!r}")
            if len(gate.get("hints", ())) < 2 or not gate.get("reveal"):
                raise ContentError(f"{sid}: gate needs Hint 1, Hint 2 and a worked-solution reveal")
            if it.get("kind") == "form":
                names = [b["name"] for b in it.get("blocks", []) if b["type"] != "probe"]
                want = list(gate["parts"]) if gate["kind"] == "composite" else names[:1]
                if sorted(names) != sorted(want):
                    raise ContentError(f"{sid}: form blocks {sorted(names)} do not match gate parts {sorted(want)}")
                for pn, ps in (gate["parts"].items() if gate["kind"] == "composite" else []):
                    blk = next(b for b in it["blocks"] if b["name"] == pn)
                    exp = {"numeric": "numeric", "complex": "numeric", "grid": "numeric", "choice": "choice", "multiselect": "multiselect", "classify": "classify", "order": "order", "rubric": "rubric"}[blk["type"]]
                    if ps.get("kind") != exp:
                        raise ContentError(f"{sid}: part {pn} is a {blk['type']} block but its grader is {ps.get('kind')!r}")
            opts = _interaction_options(it)
            key = gate.get("key") or gate.get("correct")
            ids = set(key if gate["kind"] in ("order",) else (key if isinstance(key, dict) else gate.get("correct", []))) | set(gate.get("decoy", ()))
            if opts and ids and not ids <= opts:
                raise ContentError(f"{sid}: gate references ids {sorted(ids - opts)} that the interaction does not offer")
            if gate["kind"] == "classify" and it.get("kind") != "form":
                cats = set(it.get("categories", {}))
                if not set(gate["key"].values()) <= cats:
                    raise ContentError(f"{sid}: classify key uses categories not offered")


def stage_by_id(data: dict, stage_id: str) -> dict:
    for s in data["stages"]:
        if s["id"] == stage_id:
            return s
    raise ContentError(f"stage {stage_id} not found")
