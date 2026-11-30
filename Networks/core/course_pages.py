"""Optional per-course page adapters (core/course_pages.py), applied under owner-approved exception E1.

A course may provide `courses/<course_id>/page_adapters.py` defining `render_concepts(course)` and/or `render_sandbox(course)`. The generic Concepts and Sandbox pages call
`course_page_adapter(course, page)` first; when it returns a callable that course owns the page, otherwise (every other course) the generic page renders exactly as before.
No course id appears here; no registry, loader, progress or storage contract is touched."""

from __future__ import annotations

import importlib


def course_page_adapter(course, page: str):
    """Return the course's renderer for `page` ("concepts" or "sandbox"), or None when the course has no adapter module or no such function."""
    try:
        module = importlib.import_module(f"courses.{course.id}.page_adapters")
    except ModuleNotFoundError as exc:
        if exc.name == f"courses.{course.id}.page_adapters":
            return None
        raise
    return getattr(module, f"render_{page}", None)
