"""Sandbox page.

A card-based launcher for every reusable component in the platform, plus
a dedicated, focused environment for whichever one the student opens.

    Sandbox Home (catalog, grouped by category)
          v
    student clicks "Open" on a card
          v
    Dedicated Component Environment (back button + context + the
    component itself, rendered through the same public render() API
    every mission uses)
          v
    "Back to Sandbox" returns to the catalog

This module owns none of the components' rendering or simulation logic -
every card ultimately calls components.visualization_registry.render_visualization()
with that catalog entry's own config, exactly the way a mission stage
does. This page is only responsible for listing, launching, and providing
sandbox-specific framing (never a required sequence, unlike missions).

The one exception is "Packet Inspector," which isn't itself registered in
the visualization registry (it's a lower-level utility other components
build on, not a standalone teaching component) - it gets its own small
dedicated launcher function below instead of going through
render_visualization().
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import packet_inspector
from components.visualization_registry import classify_tool_type, get_sandbox_categories, get_sandbox_entry, render_visualization
from core.course_context import get_active_course


def _render_packet_inspector_environment() -> None:
    """Dedicated environment for the one catalog entry that isn't a
    registered visualization - a sample packet plus a manual field-edit
    control, so the Inspector itself can be explored freely.
    """
    if "sandbox_demo_packet" not in st.session_state:
        st.session_state["sandbox_demo_packet"] = packet_inspector.build_sample_arp_request(
            sender_ip="192.168.1.42", sender_mac="AA:BB:CC:00:00:01", target_ip="192.168.1.1",
        )
    demo_packet = st.session_state["sandbox_demo_packet"]

    packet_inspector.render(demo_packet, key_prefix="sandbox_demo_packet")

    st.markdown("###### 🛠️ Try it yourself")
    st.caption("Manually populate a field below and watch the Inspector update live.")
    new_target_mac = st.text_input(
        "Set ARP target_mac", value="", placeholder="AA:BB:CC:DD:EE:FF", key="sandbox_demo_target_mac_input",
    )
    apply_col, reset_col = st.columns(2)
    with apply_col:
        if st.button("Apply field update", key="sandbox_demo_apply_field") and new_target_mac.strip():
            demo_packet.set_field(
                layer="ARP", field="target_mac", value=new_target_mac.strip(),
                source="ARP Reply (manual demo)",
                explanation="Learned from the ARP reply's sender MAC field.",
            )
            demo_packet.set_field(
                layer="Ethernet", field="destination_mac", value=new_target_mac.strip(),
                source="ARP Reply (manual demo)",
            )
            st.rerun()
    with reset_col:
        if st.button("Reset packet", key="sandbox_demo_reset_packet"):
            del st.session_state["sandbox_demo_packet"]
            st.rerun()


def _render_environment(entry: dict[str, Any]) -> None:
    """Render the dedicated environment for one catalog entry: a context
    header, then the component itself with room to actually work.
    """
    if st.button("← Back to Sandbox", key="sandbox_back_button"):
        st.session_state["sandbox_viewing_entry_id"] = None
        st.rerun()

    st.title(f"{entry['icon']} {entry['title']}")
    st.caption(entry["description"])
    st.info(
        "This is a sandbox - there's no required sequence here. Explore freely, and use the "
        "controls however you like."
    )
    if entry.get("how_to_use"):
        with st.expander("💡 How to use this"):
            st.markdown(entry["how_to_use"])

    st.divider()

    if entry["component_id"] == "packet_inspector":
        _render_packet_inspector_environment()
        return

    config = {**entry.get("config", {}), "instance_id": f"sandbox_{entry['id']}"}
    if entry.get("section"):
        config["section"] = entry["section"]
    render_visualization(entry["component_id"], config)


def _render_catalog_entry_row(entry: dict[str, Any]) -> None:
    """One compact Sandbox card: title, tool-type badge, a single-line
    description, and an Open button - no walls of always-visible text."""
    with st.container(border=True):
        col1, col2 = st.columns([4, 1])
        with col1:
            st.markdown(f"**{entry['icon']} {entry['title']}**")
            st.caption(f"{classify_tool_type(entry)} · {entry['level']}")
            st.caption(entry["description"])
        with col2:
            if st.button("Open →", key=f"sandbox_open_{entry['id']}"):
                st.session_state["sandbox_viewing_entry_id"] = entry["id"]
                st.rerun()


def _matches_search(entry: dict[str, Any], query: str) -> bool:
    haystack = " ".join([entry["title"], entry["description"], " ".join(entry["concepts"]), entry["level"]]).lower()
    return query in haystack


def _render_catalog(course) -> None:
    categories = get_sandbox_categories(course)

    if not categories:
        # A course with no Sandbox entries yet (e.g. a brand-new course) -
        # a real, expected state, not an error, mirrored on the Concepts
        # page's own empty state for the same situation.
        st.title("🧪 Sandbox")
        st.caption("Explore interactive tools and experiments for this course.")
        st.info("No Sandbox tools are available yet for this course.")
        return

    st.title(f"🧪 {course.title} Sandbox")
    st.caption(
        f"Explore {course.title} freely. Unlike missions, the Sandbox has no required "
        "sequence - choose any experiment and investigate it at your own pace."
    )
    st.caption(
        "💾 Your learning progress (completed missions, workshops, and labs) is saved automatically "
        "to this browser. Individual experiments here are not saved between visits - only your "
        "overall course progress is."
    )

    total_tools = sum(len(c["entries"]) for c in categories)

    search_col, level_col = st.columns([3, 1])
    with search_col:
        query = st.text_input(f"🔎 Search {total_tools} Sandbox tools...", key="sandbox_search_query")
    with level_col:
        level_filter = st.selectbox("Level", ["All levels", "Beginner", "Intermediate", "Advanced"], key="sandbox_level_filter")

    query = query.strip().lower()
    level = None if level_filter == "All levels" else level_filter

    if query or level:
        results = []
        for category in categories:
            for entry in category["entries"]:
                if query and not _matches_search(entry, query):
                    continue
                if level and entry["level"] != level:
                    continue
                results.append(entry)
        st.markdown(f"**{len(results)} tool{'s' if len(results) != 1 else ''} found**" if results else "**No tools match your search.**")
        for entry in results:
            _render_catalog_entry_row(entry)
        return

    for category in categories:
        with st.expander(f"{category['icon']} {category['label']}  —  {len(category['entries'])} tool{'s' if len(category['entries']) != 1 else ''}"):
            for entry in category["entries"]:
                _render_catalog_entry_row(entry)


from core.course_pages import course_page_adapter

_adapter = course_page_adapter(get_active_course(), "sandbox")
if _adapter is not None:                      # this course owns the page (see courses/<id>/page_adapters.py); every other course falls through
    _adapter(get_active_course())
    st.stop()

st.session_state.setdefault("sandbox_viewing_entry_id", None)

_course = get_active_course()

_viewing_id = st.session_state["sandbox_viewing_entry_id"]
if _viewing_id is None:
    _render_catalog(_course)
else:
    _entry = get_sandbox_entry(_course, _viewing_id)
    if _entry is None:
        st.session_state["sandbox_viewing_entry_id"] = None
        st.rerun()
    else:
        _render_environment(_entry)