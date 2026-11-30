"""Generic, course-aware concept registry.

This module owns the generic behavior around a course's concept model -
loading a course's concept data by course ID, and querying/searching/
validating it - never the concept data itself. A course's actual
concepts/categories are pure data living under that course's own
directory (e.g. courses/computer_networks/concepts.py); this module
knows how to find and load that data for any course ID, without
hardcoding any specific course.

Learn's "Concepts Covered" popover, the Concepts page, and Sandbox
cards all resolve against a course's concept data via the functions
below - none of them maintain a second, independent copy of concept
detail, and none of them need to know how or where that data is
actually stored.

`osi_layers` is a field a course's own concept entries may or may not
use (Computer Networks uses it; a course with no OSI-layer notion
simply won't set it) - this module makes no assumption that every
course's concepts have it, and get_concepts_by_osi_layer() naturally
returns an empty list for a course whose concepts don't set it.
"""

from __future__ import annotations

import importlib
from types import ModuleType
from typing import Any


class ConceptRegistryError(Exception):
    """Base class for concept-registry loading errors."""


class ConceptRegistryNotFoundError(ConceptRegistryError):
    """Raised when a course has no concept data module to load."""


def _load_course_concept_module(course_id: str) -> ModuleType:
    """Import and return `courses.<course_id>.concepts`.

    The course ID resolves directly to a Python module path under the
    existing `courses/` package directory - no per-course if/elif
    branching and no course names hardcoded here, so adding a new
    course's concept data never requires touching this module.
    """
    module_name = f"courses.{course_id}.concepts"
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        raise ConceptRegistryNotFoundError(
            f"Course '{course_id}' has no concept data module "
            f"(expected '{module_name}')."
        ) from exc


def get_concept_registry(course) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, str], ...]]:
    """Return (concepts, categories) for `course`.

    A course's concept module may omit CONCEPTS/CATEGORIES entirely
    (an empty tuple is used in that case) rather than this function
    crashing - a course that hasn't defined concept data yet still
    renders correctly everywhere else in the platform. Likewise, a
    course with no concepts.py module AT ALL yet (e.g. a brand-new
    course whose content hasn't been built) is treated the same way -
    empty tuples, not an error - since "this course has no concept
    data yet" is exactly the same situation as an empty mission_order:
    a real, expected state for a course still being built, not a bug.
    """
    try:
        module = _load_course_concept_module(course.id)
    except ConceptRegistryNotFoundError:
        return (), ()
    concepts = getattr(module, "CONCEPTS", ())
    categories = getattr(module, "CATEGORIES", ())
    return concepts, categories


def get_concepts(course) -> tuple[dict[str, Any], ...]:
    """Return `course`'s concept inventory."""
    return get_concept_registry(course)[0]


def get_categories(course) -> tuple[dict[str, str], ...]:
    """Return `course`'s concept categories."""
    return get_concept_registry(course)[1]


def get_concept_titles(course) -> dict[str, str]:
    """Concept id -> display name, for quick lookup."""
    return {c["id"]: c["name"] for c in get_concepts(course)}


def find_concept_by_name(course, name: str) -> dict[str, Any] | None:
    """Resolve a free-text concept string (as used in a mission's own
    `concepts:` list, or a Sandbox card's `concepts` tags) against
    `course`'s registry - matching on the concept's name or any of its
    aliases, case-insensitively and tolerant of partial phrasing.
    Returns None if nothing in the registry corresponds yet, so callers
    can gracefully fall back to plain, unlinked text rather than a
    broken link.
    """
    concepts = get_concepts(course)
    needle = name.strip().lower()
    for concept in concepts:
        candidates = [concept["name"].lower()] + [a.lower() for a in concept.get("aliases", [])]
        if needle in candidates:
            return concept
    # Fall back to substring containment in either direction, for
    # looser matches like "TCP" matching within "TCP sequence numbers".
    for concept in concepts:
        candidates = [concept["name"].lower()] + [a.lower() for a in concept.get("aliases", [])]
        if any(needle in c or c in needle for c in candidates if len(needle) > 2 and len(c) > 2):
            return concept
    return None


def resolve_activity_concepts(course, concept_texts: list[str]) -> list[dict[str, Any]]:
    """Resolve a mission's raw `concepts:` text list against `course`'s
    concept registry, returning only entries with a real Concept-page
    destination - in first-matched order, deduplicated by concept id.

    Text that doesn't resolve to any registered concept is silently
    dropped rather than surfaced as a learner-facing entry with no real
    destination (a plain label, or a link that goes nowhere) - the
    single place every "Concepts Covered"-style display (Learn's
    popover, the completion screen, the NEXT preview) goes through, so
    they can never disagree about what counts as a valid concept
    reference.
    """
    resolved: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for text in concept_texts:
        match = find_concept_by_name(course, text)
        if match is None or match["id"] in seen_ids:
            continue
        seen_ids.add(match["id"])
        resolved.append(match)
    return resolved


def get_concept(course, concept_id: str) -> dict[str, Any] | None:
    return next((c for c in get_concepts(course) if c["id"] == concept_id), None)


def search_concepts(course, query: str) -> list[dict[str, Any]]:
    """Search across name, aliases, description, and category - the
    single real search function every concept-search UI should call,
    rather than reimplementing matching logic per page."""
    needle = query.strip().lower()
    if not needle:
        return []
    results = []
    for concept in get_concepts(course):
        haystack = " ".join([
            concept["name"], " ".join(concept.get("aliases", [])),
            concept.get("short_description", ""), concept.get("category", ""),
        ]).lower()
        if needle in haystack:
            results.append(concept)
    return results


def get_concepts_by_category(course, category_id: str) -> list[dict[str, Any]]:
    return [c for c in get_concepts(course) if c["category"] == category_id]


def get_concepts_by_osi_layer(course, layer_number: int) -> list[dict[str, Any]]:
    return [c for c in get_concepts(course) if layer_number in c.get("osi_layers", [])]


def validate_registry(course) -> dict[str, Any]:
    """The actual audit function: confirm every activity_id and Sandbox
    tool_id referenced anywhere in `course`'s concepts genuinely
    exists, every concept_id is unique, and every related_concept id
    actually resolves - never assumed, always checked against real
    data."""
    from core.learning_path import get_learning_path
    from components.visualization_registry import SANDBOX_CATALOG

    concepts, categories = get_concept_registry(course)

    real_activity_ids = {a.id for a in get_learning_path(course)}
    real_sandbox_ids = {e["id"] for e in SANDBOX_CATALOG}
    real_concept_ids = {c["id"] for c in concepts}
    real_category_ids = {c["id"] for c in categories}

    issues: list[str] = []
    seen_ids: set[str] = set()
    for concept in concepts:
        cid = concept["id"]
        if cid in seen_ids:
            issues.append(f"Duplicate concept_id: '{cid}'")
        seen_ids.add(cid)
        if not concept.get("name"):
            issues.append(f"{cid}: missing a name")
        if not concept.get("short_description"):
            issues.append(f"{cid}: missing a short_description")
        if concept.get("category") not in real_category_ids:
            issues.append(f"{cid}: invalid category '{concept.get('category')}'")
        for aid in concept.get("activities", []):
            if aid not in real_activity_ids:
                issues.append(f"{cid}: references non-existent activity_id '{aid}'")
        for sid in concept.get("sandbox_tools", []):
            if sid not in real_sandbox_ids:
                issues.append(f"{cid}: references non-existent sandbox tool_id '{sid}'")
        for rid in concept.get("related", []):
            if rid not in real_concept_ids:
                issues.append(f"{cid}: references non-existent related concept_id '{rid}'")
        for layer in concept.get("osi_layers", []):
            if not isinstance(layer, int) or not (1 <= layer <= 7):
                issues.append(f"{cid}: invalid OSI layer '{layer}'")
        # Optional fields: validated for correct shape when present, but
        # never required - missing optional metadata must not crash the
        # application, per this Workshop's own explicit requirement.
        difficulty = concept.get("difficulty")
        if difficulty is not None and difficulty not in ("🟢", "🟡", "🔴"):
            issues.append(f"{cid}: invalid difficulty '{difficulty}'")
        key_ideas = concept.get("key_ideas")
        if key_ideas is not None and (not isinstance(key_ideas, list) or not (1 <= len(key_ideas) <= 7)):
            issues.append(f"{cid}: key_ideas should be a list of 1-7 items when present")

    return {"valid": len(issues) == 0, "issues": issues}
