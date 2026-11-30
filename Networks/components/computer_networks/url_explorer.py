"""Educational URL / web address explorer.

An interactive breakdown of a web address into its parts (scheme,
hostname, path, query), built entirely on top of existing pieces:

    Mission / Sandbox / Concepts
          v
    URL explorer (this module) - owns which part is selected only
          v
    components.guidance_panel - the only Streamlit-aware instructional framing

This module renders no packet fields and duplicates no networking model -
it's a plain data breakdown of a string, plus guided commentary. Where a
part connects to something already taught (hostname -> DNS, from Mission
1), this module only *references* that concept; it doesn't re-teach or
re-embed the DNS Explorer itself, to avoid duplicating that lesson.

Reusable well beyond Mission 2: the URL being explored is entirely
config-driven, not hard-coded to one specific mission scenario.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import streamlit as st

from components import guidance_panel

DEFAULT_URL = "https://www.example.com/products?id=42"

PART_ORDER: tuple[str, ...] = ("scheme", "hostname", "path", "query")

PART_LABELS: dict[str, str] = {
    "scheme": "Scheme",
    "hostname": "Hostname",
    "path": "Path",
    "query": "Query",
}

PART_QUICK: dict[str, str] = {
    "scheme": "Which protocol the browser should use to talk to the server.",
    "hostname": "Which server, by name, the browser should talk to.",
    "path": "Which specific resource on that server is being requested.",
    "query": "Extra parameters passed along with the request.",
}

PART_DETAILED: dict[str, str] = {
    "scheme": (
        "The **scheme** (here, `https://`) tells the browser which protocol to use to fetch "
        "this resource. `http://` and `https://` are the two you'll see constantly - HTTPS is "
        "the secure version of HTTP. **Why HTTPS matters**: it means the connection will be "
        "protected, which this mission covers in detail a bit later, in the TLS/HTTPS section. "
        "For now, just recognize the scheme as \"which protocol to use.\""
    ),
    "hostname": (
        "The **hostname** (here, `www.example.com`) identifies *which server* the browser is "
        "asking for. As you learned in Mission 1, a hostname isn't itself an address a network "
        "can route to - it has to be turned into an IP address first, via **DNS**. The browser "
        "will do exactly that lookup before it can actually connect to anything."
    ),
    "path": (
        "The **path** (here, `/products`) identifies which specific **resource** on that server "
        "is being requested. A web resource is something the server can provide to the client - "
        "an HTML document, an image, a stylesheet, or other content. Different paths on the same "
        "hostname are typically different resources: `/products` and `/about` are two separate "
        "things the same server can provide."
    ),
    "query": (
        "The **query string** (here, `?id=42`) passes extra parameters along with the request - "
        "additional information for the server beyond just \"which resource.\" Here, `id=42` "
        "might tell the server which specific product to show. Query strings are written as "
        "`key=value` pairs after a `?`, and can chain more than one with `&` (e.g. `?id=42&sort=price`)."
    ),
}


def _parse(url: str) -> dict[str, str]:
    """Split a URL into the four parts this explorer teaches.

    Uses Python's own urllib for correctness, then re-presents the pieces
    with the exact display strings (including punctuation like `://` and
    `?`) this component's teaching content expects.
    """
    parsed = urlsplit(url)
    scheme = f"{parsed.scheme}://" if parsed.scheme else ""
    hostname = parsed.netloc
    path = parsed.path or "/"
    query = f"?{parsed.query}" if parsed.query else ""
    return {"scheme": scheme, "hostname": hostname, "path": path, "query": query}


def _get_state(instance_id: str, url: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("url_explorer_instances", {})
    state = all_instances.get(instance_id)
    if state is None or state["url"] != url:
        state = {"url": url, "selected_part": None}
        all_instances[instance_id] = state
    return state


def is_complete(instance_id: str) -> bool:
    """Whether the student has looked at every part of the URL at least
    once. Used by the Mission Engine to gate stage progression.
    """
    state = st.session_state.get("url_explorer_instances", {}).get(instance_id)
    if not state:
        return False
    return set(state.get("viewed_parts", set())) >= set(PART_ORDER)


def render(config: dict[str, Any] | None = None) -> None:
    """Render the interactive URL breakdown.

    config:
        instance_id: namespaces state (default "default").
        url: the URL to break down (default DEFAULT_URL).
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    url = config.get("url", DEFAULT_URL)

    state = _get_state(instance_id, url)
    state.setdefault("viewed_parts", set())
    parts = _parse(url)

    st.markdown("#### 🔗 URL / Web Address Explorer")

    if state["selected_part"] is None:
        guidance_panel.render_task_intro(
            f"You want to visit a website. The browser needs a web address telling it "
            f"what to access - let's take apart this one:\n\n`{url}`",
            why="Every part of a URL tells the browser something different about what you're asking for.",
            look_for="Select a highlighted part below to see what it means.",
        )

    st.divider()
    _render_url_breakdown(instance_id, state, parts)

    if state["selected_part"]:
        part = state["selected_part"]
        st.divider()
        guidance_panel.render_observation(f"You selected **{PART_LABELS[part]}**: `{parts[part]}`")
        guidance_panel.render_explanation(PART_QUICK[part])
        with st.expander("📖 Learn more"):
            st.markdown(PART_DETAILED[part])

    if is_complete(instance_id):
        st.divider()
        _render_summary(parts)
        st.divider()
        _render_experiment(instance_id)


def _render_url_breakdown(instance_id: str, state: dict[str, Any], parts: dict[str, str]) -> None:
    columns = st.columns(len(PART_ORDER))
    for column, part in zip(columns, PART_ORDER):
        with column:
            value = parts[part] or "(none)"
            if st.button(f"{PART_LABELS[part]}\n\n`{value}`", key=f"url_{instance_id}_{part}_select"):
                state["selected_part"] = part
                state["viewed_parts"].add(part)
                st.rerun()


def _render_summary(parts: dict[str, str]) -> None:
    st.markdown("##### Full breakdown")
    st.code(
        f"{parts['scheme']}{parts['hostname']}{parts['path']}{parts['query']}",
        language=None,
    )
    st.table({
        "Part": [PART_LABELS[p] for p in PART_ORDER],
        "Value": [parts[p] or "(none)" for p in PART_ORDER],
        "Answers": [PART_QUICK[p] for p in PART_ORDER],
    })


_EXPERIMENT_URLS: dict[str, str] = {
    "https://example.com": "No path, no query - just the hostname. The browser requests the server's default resource.",
    "https://example.com/about": "A path was added - the browser now asks for a specific resource, `/about`, instead of the default.",
    "https://example.com/products?id=42": "A query string was added on top of the path - extra parameters travel alongside which resource is being requested.",
}


def _render_experiment(instance_id: str) -> None:
    st.markdown("##### 🧪 Guided experiment: what changed?")
    st.caption("Compare a few real URLs and see exactly which part is doing the work.")

    choice = st.radio(
        "Pick a URL to inspect:", list(_EXPERIMENT_URLS.keys()),
        key=f"url_{instance_id}_experiment_choice",
    )
    parts = _parse(choice)
    st.code(choice, language=None)
    st.info(_EXPERIMENT_URLS[choice])
    st.table({
        "Part": [PART_LABELS[p] for p in PART_ORDER],
        "Value": [parts[p] or "(none)" for p in PART_ORDER],
    })