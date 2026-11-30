"""Cognitive Computing page adapters: the entry points a generic course-page hook would call (see docs/course_audit/cognitive_computing/CONCEPTS_SANDBOX_COMPLETION_PLAN.md, section 4).
`render_concepts(course)` and `render_sandbox(course)` own the whole page for this course. Until that hook is approved and applied, nothing in the application imports this module; it is exercised by AppTest and a preview harness only."""

from __future__ import annotations


def render_concepts(course) -> None:
    from components.cognitive_computing.ccx_concepts_page import render_concepts as _render
    _render(course)


def render_sandbox(course) -> None:
    from components.cognitive_computing.ccx_sandbox_page import render_sandbox as _render
    _render(course)
