"""Generic browsable term/device gallery.

A single, config-driven component for "pick an item, see what it is" - used
across the platform for anything that's fundamentally a browsable list of
named things with a quick definition and a detailed explanation: device
info cards, a device comparison table, and a searchable glossary are all
the same underlying interaction, just with different terms and a different
layout mode. Building three separate components for these would duplicate
the same list-and-detail logic three times; this module holds it once.

No NetworkX/Plotly involvement - this is a plain data browser, not a graph.
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def render(config: dict[str, Any] | None = None) -> None:
    """Render a browsable list of terms.

    config:
        instance_id: namespaces widget state (default "default").
        mode: "cards" (default) - a grid of selectable cards with an
            expandable detailed explanation; "table" - a compact
            side-by-side comparison table across a few chosen fields;
            "glossary" - an alphabetical, searchable list.
        terms: list of term dicts. Each supports:
            id (str, required), icon (str), name (str, required),
            tagline (str) - one-line quick definition,
            role (str) - primary role / what it's for,
            scope (str) - typical scope (e.g. "Local network"),
            layer (str) - typical network layer, where meaningful,
            addressing (str) - what addressing/data it works with,
            example (str) - a real-world example,
            details (str) - the detailed "Learn more" explanation,
            related (list[str]) - names of related terms, shown as text.
            Only "id" and "name" are required; every other field is
            optional and simply omitted from display if absent.
        table_fields: for mode="table", the ordered list of term dict keys
            to show as comparison columns (default: role, scope, layer,
            addressing).
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "cards")
    terms: list[dict[str, Any]] = config.get("terms", [])

    if not terms:
        st.info("Nothing to browse yet.")
        return

    if mode == "table":
        _render_table(terms, config.get("table_fields", ["role", "scope", "layer", "addressing"]))
    elif mode == "glossary":
        _render_glossary(instance_id, terms)
    else:
        _render_cards(instance_id, terms)


def _render_cards(instance_id: str, terms: list[dict[str, Any]]) -> None:
    columns = st.columns(3)
    for index, term in enumerate(terms):
        with columns[index % 3]:
            with st.container(border=True):
                icon = term.get("icon", "")
                st.markdown(f"### {icon} {term['name']}")
                if term.get("tagline"):
                    st.caption(term["tagline"])
                if st.button("Select", key=f"termcard_{instance_id}_{term['id']}_select"):
                    st.session_state[f"termcard_{instance_id}_selected"] = term["id"]
                    st.rerun()

    selected_id = st.session_state.get(f"termcard_{instance_id}_selected")
    if not selected_id:
        st.caption("Select a card above to see the details.")
        return

    selected = next((t for t in terms if t["id"] == selected_id), None)
    if selected is None:
        return

    st.divider()
    _render_term_detail(selected)


def _render_term_detail(term: dict[str, Any]) -> None:
    icon = term.get("icon", "")
    st.markdown(f"## {icon} {term['name']}")
    if term.get("tagline"):
        st.markdown(f"*{term['tagline']}*")

    fact_rows = [
        ("Primary role", term.get("role")),
        ("Typical scope", term.get("scope")),
        ("Typical layer", term.get("layer")),
        ("Addressing / data", term.get("addressing")),
        ("Real-world example", term.get("example")),
    ]
    fact_rows = [(label, value) for label, value in fact_rows if value]
    if fact_rows:
        st.table({"Field": [label for label, _ in fact_rows], "Value": [value for _, value in fact_rows]})

    if term.get("details"):
        with st.expander(f"Learn more about {term['name']}"):
            st.markdown(term["details"])

    if term.get("related"):
        st.caption("Related: " + ", ".join(term["related"]))


def _render_table(terms: list[dict[str, Any]], table_fields: list[str]) -> None:
    field_labels = {
        "role": "Primary role", "scope": "Scope", "layer": "Typical layer",
        "addressing": "Addressing", "example": "Example",
    }
    columns: dict[str, list[str]] = {"Device": [f"{t.get('icon', '')} {t['name']}" for t in terms]}
    for field_name in table_fields:
        label = field_labels.get(field_name, field_name.title())
        columns[label] = [str(t.get(field_name, "—")) for t in terms]
    st.table(columns)


def _render_glossary(instance_id: str, terms: list[dict[str, Any]]) -> None:
    search = st.text_input("Search the glossary", key=f"glossary_{instance_id}_search")
    sorted_terms = sorted(terms, key=lambda t: t["name"].lower())
    if search:
        needle = search.lower()
        sorted_terms = [
            t for t in sorted_terms
            if needle in t["name"].lower() or needle in t.get("tagline", "").lower()
        ]
        if not sorted_terms:
            st.caption(f"No terms match '{search}'.")
            return

    for term in sorted_terms:
        icon = term.get("icon", "")
        with st.expander(f"{icon} {term['name']}" + (f" — {term['tagline']}" if term.get("tagline") else "")):
            if term.get("details"):
                st.markdown(term["details"])
            if term.get("related"):
                st.caption("Related: " + ", ".join(term["related"]))