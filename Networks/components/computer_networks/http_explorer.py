"""Educational HTTP request/response explorer.

A stateful, step-by-step walkthrough of a browser's HTTP request and a
server's response, built entirely on top of existing pieces:

    Mission / Sandbox / Concepts
          v
    HTTP walkthrough (this module) - owns step + chosen-path state only
          v
    Packet (components.packet_inspector) - message field state, not owned here
          v
    Packet Inspector - the only Streamlit-aware field rendering
          v
    components.guidance_panel - the only Streamlit-aware instructional framing

This module never renders packet fields or instructional panels itself; it
drives packet_inspector.Packet/render() and guidance_panel's functions
through their public APIs, and only owns what's genuinely HTTP-specific:
the current step and which example path the student has chosen to try.

This is a deliberately simplified educational abstraction of HTTP, not a
real server:
- Only a small, fixed set of example resources exist (see _RESOURCES).
- No real network request is made; "the server" is just this lookup table.
- Cookies, sessions, authentication, and WebSockets are out of scope here.

Reusable well beyond Mission 2: the hostname/path/status scenarios are
plain config-driven data, not hard-coded to one specific mission scenario.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, packet_inspector

STEPS: tuple[str, ...] = ("intro", "request_built", "response_received")

# A tiny fixed "server" - maps a path to what it should return. Not a real
# HTTP server; just enough to teach 200/301/404 through real interaction
# instead of only description.
_RESOURCES: dict[str, dict[str, Any]] = {
    "/index.html": {"status": "200 OK", "content_type": "text/html", "body": "<h1>Welcome</h1>"},
    "/about.html": {"status": "200 OK", "content_type": "text/html", "body": "<h1>About us</h1>"},
    "/products": {"status": "200 OK", "content_type": "text/html", "body": "<h1>Products</h1>"},
    "/old": {"status": "301 Moved Permanently", "content_type": None, "body": None, "location": "/new"},
    "/new": {"status": "200 OK", "content_type": "text/html", "body": "<h1>New page</h1>"},
    "/missing.html": {"status": "404 Not Found", "content_type": "text/html", "body": "<h1>Not found</h1>"},
    "/error": {"status": "500 Internal Server Error", "content_type": "text/html", "body": "<h1>Something went wrong</h1>"},
}

DEFAULT_HOST = "example.com"
DEFAULT_PATH = "/index.html"

_STATUS_MEANING: dict[str, str] = {
    "200 OK": "The resource exists and here it is.",
    "301 Moved Permanently": "The resource has moved somewhere else - permanently. Look at the Location header for where.",
    "404 Not Found": "The server exists and responded, but this specific resource doesn't.",
    "500 Internal Server Error": "The server encountered a problem trying to fulfill the request.",
}

_HEADER_EXPLANATIONS: dict[str, str] = {
    "Host": "Tells the server which website you mean - one server can host many different domains.",
    "User-Agent": "Identifies what kind of browser or program is making the request.",
    "Content-Type": "Tells the receiver what kind of data the body contains (e.g. HTML, an image, JSON).",
    "Content-Length": "How many bytes the body contains, so the receiver knows when the message ends.",
    "Location": "Used with a redirect status to tell the browser where the resource actually is now.",
}


# --- Simulation state (pure logic, no Streamlit) --------------------------


def _get_state(instance_id: str, path: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("http_explorer_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"step": "intro", "path": path, "redirect_followed": False}
    return all_instances[instance_id]


def _step_index(step: str) -> int:
    return STEPS.index(step)


def _can_advance(sim: dict[str, Any]) -> bool:
    return _step_index(sim["step"]) < len(STEPS) - 1


def _can_go_back(sim: dict[str, Any]) -> bool:
    return _step_index(sim["step"]) > 0


def _advance(sim: dict[str, Any]) -> None:
    index = _step_index(sim["step"])
    if index + 1 < len(STEPS):
        sim["step"] = STEPS[index + 1]


def _go_back(sim: dict[str, Any]) -> None:
    index = _step_index(sim["step"])
    if index > 0:
        sim["step"] = STEPS[index - 1]


def is_complete(instance_id: str) -> bool:
    """Whether the student walked all the way to seeing a response. Used
    by the Mission Engine to gate stage progression.
    """
    sim = st.session_state.get("http_explorer_instances", {}).get(instance_id)
    return bool(sim and sim["step"] == STEPS[-1])


def _resolve(path: str) -> dict[str, Any]:
    return _RESOURCES.get(path, _RESOURCES["/missing.html"])


# --- Packet building (delegates display to packet_inspector) --------------


def _build_request_packet(host: str, path: str, query: str = "") -> packet_inspector.Packet:
    request_target = f"{path}{query}" if query else path
    packet = packet_inspector.Packet(label=f"HTTP Request: GET {request_target}")
    packet.set_field("HTTP", "method", "GET", source="Browser",
                      explanation="GET asks the server to retrieve a resource, without sending a body of its own.")
    packet.set_field("HTTP", "path", request_target, source="Browser")
    packet.set_field("HTTP", "version", "HTTP/1.1", source="Browser")
    packet.set_field("HTTP", "host_header", host, source="Browser",
                      explanation=_HEADER_EXPLANATIONS["Host"])
    packet.set_field("HTTP", "user_agent_header", "(this browser)", source="Browser",
                      explanation=_HEADER_EXPLANATIONS["User-Agent"])
    return packet


def _build_response_packet(path: str) -> packet_inspector.Packet:
    resource = _resolve(path)
    packet = packet_inspector.Packet(label=f"HTTP Response: {resource['status']}")
    packet.set_field("HTTP", "status", resource["status"], source="Server",
                      explanation=_STATUS_MEANING.get(resource["status"], ""))
    if resource.get("content_type"):
        packet.set_field("HTTP", "content_type_header", resource["content_type"], source="Server",
                          explanation=_HEADER_EXPLANATIONS["Content-Type"])
    if resource.get("body"):
        packet.set_field("HTTP", "content_length_header", str(len(resource["body"])), source="Server",
                          explanation=_HEADER_EXPLANATIONS["Content-Length"])
        packet.set_field("HTTP", "body", resource["body"], source="Server")
    if resource.get("location"):
        packet.set_field("HTTP", "location_header", resource["location"], source="Server",
                          explanation=_HEADER_EXPLANATIONS["Location"])
    return packet


# --- Rendering --------------------------------------------------------


def render(config: dict[str, Any] | None = None) -> None:
    """Render the interactive HTTP request/response walkthrough.

    config:
        instance_id: namespaces state (default "default").
        host: hostname shown in the Host header (default DEFAULT_HOST).
        path: the resource path requested (default DEFAULT_PATH) - lets a
            caller keep this consistent with a path already shown
            elsewhere (e.g. a mission's own URL-breakdown stage).
        query: query string shown alongside the path in the request line
            (default "") - display-only; resource resolution is keyed on
            path alone.
    """
    config = config or {}
    instance_id = config.get("instance_id", "default")
    host = config.get("host", DEFAULT_HOST)
    query = config.get("query", "")
    sim = _get_state(instance_id, config.get("path", DEFAULT_PATH))
    step = sim["step"]

    st.markdown("#### 🌐 HTTP Request & Response")
    st.caption(f"How a browser asks **{host}** for a resource, and what it gets back.")

    if step == "intro":
        guidance_panel.render_task_intro(
            "Your browser has found the server. Let's build the request it sends, and see what comes back.",
            why="HTTP (Hypertext Transfer Protocol) is the application-layer protocol browsers and web "
                "servers use to talk to each other, using a request/response model: the browser asks, the "
                "server answers.",
        )
        with st.expander("📖 Learn more: what is HTTP?"):
            st.markdown(
                "HTTP is a **client/server** protocol: the browser (client) sends a **request**, and the "
                "web server sends back a **response** - always in that order, one request per response. "
                "It's also **stateless**: by default, the server doesn't remember anything about previous "
                "requests when handling a new one (features like logins build on top of HTTP to work "
                "around this, but that's beyond this mission)."
            )

    st.divider()

    if step == "intro":
        _render_controls(instance_id, sim)
        return

    if step == "request_built":
        request_target = f"{sim['path']}{query}" if query else sim["path"]
        guidance_panel.render_task_intro(
            f"Inspect the request your browser just built for `{request_target}`.",
            why="Every field here tells the server something it needs to answer correctly.",
            look_for="The Host header - it's how one server can host many different websites.",
        )
        packet_inspector.render(_build_request_packet(host, sim["path"], query), key_prefix=f"{instance_id}_http_req")
        with st.expander("📖 Learn more: headers"):
            st.markdown(
                "A **header** is metadata that gives additional information about an HTTP message - "
                "information *about* the message, not the actual content being asked for or sent. "
                "The request above includes a `Host` header (which website) and a `User-Agent` header "
                "(what kind of browser). Real requests can include many more."
            )
        guidance_panel.render_next_step("Advance to see the server's response.")

    elif step == "response_received":
        resource = _resolve(sim["path"])
        guidance_panel.render_task_intro(
            "The server received your request. Inspect what it sent back.",
            why="The response tells the browser whether the resource exists, and if so, what it is.",
            look_for="The status code, and whether there's a body.",
        )
        packet_inspector.render(_build_response_packet(sim["path"]), key_prefix=f"{instance_id}_http_resp")
        st.info(f"**{resource['status']}** — {_STATUS_MEANING.get(resource['status'], '')}")
        with st.expander("📖 Learn more: status codes and the body"):
            st.markdown(
                "A **status code** is a three-digit number summarizing the result: `200 OK` (it worked), "
                "`301`/`302` (moved, follow the new location), `404 Not Found` (no such resource), "
                "`500 Internal Server Error` (the server itself broke). The **body** contains the main "
                "content being transmitted, when the message has one - a redirect response, for example, "
                "typically has no body at all, since there's nothing to show."
            )

    st.divider()
    _render_controls(instance_id, sim)

    if is_complete(instance_id):
        st.divider()
        _render_experiments(instance_id, sim)


def _render_controls(instance_id: str, sim: dict[str, Any]) -> None:
    key = f"http_{instance_id}"
    prev_col, next_col, reset_col = st.columns(3)
    with prev_col:
        if st.button("← Previous Step", key=f"{key}_prev", disabled=not _can_go_back(sim)):
            _go_back(sim)
            st.rerun()
    with next_col:
        if st.button("Next Step →", key=f"{key}_next", disabled=not _can_advance(sim)):
            _advance(sim)
            st.rerun()
    with reset_col:
        if st.button("↺ Reset", key=f"{key}_reset"):
            sim["step"] = "intro"
            sim["path"] = DEFAULT_PATH
            sim["redirect_followed"] = False
            st.rerun()


# --- Guided experiments -----------------------------------------------


def _render_experiments(instance_id: str, sim: dict[str, Any]) -> None:
    st.markdown("##### 🧪 Guided experiments")
    st.caption("Try requesting different resources and see how the response changes.")

    with st.expander("Experiment 1: Request a different page"):
        choice = st.radio(
            "Pick a path to request:", ["/index.html", "/about.html"],
            key=f"http_{instance_id}_exp1",
        )
        packet_inspector.render(_build_request_packet(DEFAULT_HOST, choice), key_prefix=f"{instance_id}_exp1_req")
        packet_inspector.render(_build_response_packet(choice), key_prefix=f"{instance_id}_exp1_resp")
        st.info("Only the path changed - and that changed exactly which resource came back.")

    with st.expander("Experiment 2: Request something that doesn't exist"):
        st.markdown("**Predict:** what do you think happens if you request `/missing.html`?")
        if st.button("▶ Try it: request /missing.html", key=f"http_{instance_id}_exp2_run"):
            st.session_state[f"http_{instance_id}_exp2_ran"] = True
        if st.session_state.get(f"http_{instance_id}_exp2_ran"):
            packet_inspector.render(_build_response_packet("/missing.html"), key_prefix=f"{instance_id}_exp2_resp")
            st.warning(
                "**404 Not Found** - the server exists and responded, it just doesn't have anything at "
                "that specific path. This is different from the connection itself failing."
            )

    with st.expander("Experiment 3: Follow a redirect"):
        st.markdown("Request `/old` and watch what the browser actually does.")
        if st.button("▶ Try it: request /old", key=f"http_{instance_id}_exp3_run"):
            st.session_state[f"http_{instance_id}_exp3_ran"] = True
        if st.session_state.get(f"http_{instance_id}_exp3_ran"):
            first_response = _resolve("/old")
            packet_inspector.render(_build_response_packet("/old"), key_prefix=f"{instance_id}_exp3_resp1")
            st.warning(
                f"**{first_response['status']}** - the resource moved. The `Location` header says "
                f"`{first_response['location']}`, so the browser automatically makes a **second** request "
                "to that new path:"
            )
            packet_inspector.render(_build_response_packet(first_response["location"]), key_prefix=f"{instance_id}_exp3_resp2")
            st.success(
                "That's why a redirect involves two full request/response exchanges, not one - the "
                "browser has to ask again at the new location before it gets the actual content."
            )