"""Regression tests for learner-facing polish found in the browser QA pass (Arc 0 capstone None-leak, Arc 4 chart legibility)."""

from __future__ import annotations

import re

from components.cognitive_computing import aster_testkit as kit0


def test_arc0_capstone_blueprint_view_never_shows_raw_none_for_an_empty_blueprint():
    at = kit0.new_mission("CC0-M8")
    kit0.click_next(at, "CC0-M8")
    text = " ".join(e.value for grp in (at.markdown, at.caption) for e in grp)
    assert "ΔT" in text and "not yet recorded" in text
    assert not re.search(r"\bNone\b", text)


def test_arc4_figure_module_declares_no_chart_text_below_12px():
    from pathlib import Path
    src = Path(__file__).with_name("cc4_figures.py").read_text(encoding="utf-8")
    sizes = [int(m) for m in re.findall(r"(?:annotation_font_size=|update_annotations\(font_size=|(?:text)?font=dict\(size=)(\d+)", src)]
    assert sizes and min(sizes) >= 12, sorted(set(sizes))


def test_arc4_residual_prediction_stage_does_not_reveal_a_residual_before_the_learner_asks():
    from components.cognitive_computing import test_arc4_support as kit4
    at = kit4.new_mission("CC4-M2", durable=True)
    assert not any("residual e =" in c.value for c in at.caption)
    sl = at.select_slider[0]
    sl.set_value(sl.options[3]).run()
    assert any("residual e =" in c.value for c in at.caption)
