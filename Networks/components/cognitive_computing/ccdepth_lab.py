"""Depth stages component `ccdepth_lab`: one registered component, one view per added stage (the `view` value of the stage in its mission YAML).

The page (briefing, panel, calculator, control notes, evidence gate) comes from the shared Arc 9-16 stage renderer; each view is a `panel(ctx)` in its own `ccdepth_*_lab` module and draws only
the engine's computed results. Held-out material is drawn only after the stage's gate has passed (`ctx.api.state.is_gate_instance_complete(ctx.iid)`)."""

from __future__ import annotations

import importlib
import time
from typing import Any

import streamlit as st

from components.cognitive_computing import cc916_runtime as RT
from components.cognitive_computing.cclab_ui import SAVE_FLUSH_SECONDS
from components.cognitive_computing.ccdepth_arc import ARC

# view -> module that defines `panel(ctx)`; imported lazily so a page only loads the engine it shows
VIEWS = {"dsep": "ccdepth_bayes_lab", "analogy": "ccdepth_analogy_lab", "voc": "ccdepth_meta_lab", "nlg": "ccdepth_nlg_lab", "fiction": "ccdepth_fiction_lab",
         "agent": "ccdepth_agent_lab", "stream": "ccdepth_stream_lab", "image": "ccdepth_image_lab", "estimate": "ccdepth_qa_lab", "integrate": "ccdepth_integrate_lab"}


def _panel(view: str | None):
    mod = VIEWS.get(view or "")
    if mod is None:
        return None
    return importlib.import_module(f"components.cognitive_computing.{mod}").panel


def passed(ctx) -> bool:
    """True once this stage's gate has been passed (the point after which held-out material may be shown)."""
    return ctx.api.state.is_gate_instance_complete(ctx.iid)


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    iid = config.get("instance_id", "default")
    before = ARC.state.is_gate_instance_complete(iid)
    RT._render_stage(ARC, config, _panel(config.get("view")), None)
    if not before and ARC.state.is_gate_instance_complete(iid):
        time.sleep(SAVE_FLUSH_SECONDS)
        st.rerun()
