"""Arc 15 lab component `cc15_audio_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc15_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc15_panels as P
from components.cognitive_computing.cc15_arc import ARC

VIEWS = {
    "framing": P.v_framing,
    "rms": P.v_rms,
    "zcr": P.v_zcr,
    "fft_peak": P.v_fft_peak,
    "spectrogram": P.v_spectrogram,
    "events_audio": P.v_events_audio,
    "not_asr": P.v_not_asr,
    "audio_card": P.v_audio_card,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
