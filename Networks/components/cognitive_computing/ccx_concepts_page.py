"""The Cognitive Computing Concepts page (course-owned renderer). Search, filters, an arc-ordered concept list with honest depth labels, and a detail view with definition, mechanism, example, a computed worked example, a visual,
limitations, a misconception, connections and a link to the matching Sandbox tool. All widget keys start with `ccx_`; nothing here writes mission progress, labbooks or any other course state."""

from __future__ import annotations

import streamlit as st

from components.cognitive_computing import ccx_atlas as A
from components.cognitive_computing import ccx_figures as F

KEY_OPEN, KEY_Q, KEY_FAMILY, KEY_ARC, KEY_DEPTH = "ccx_open", "ccx_q", "ccx_family", "ccx_arc", "ccx_depth"
ALL = "All"
PARAM = "ccx_concept"


def _switch(page_const: str) -> None:
    try:
        from components import layout
        st.switch_page(getattr(layout, page_const))
    except Exception:                                      # outside the real navigation (tests, preview harness): the state is set, the learner is told where to go
        st.info("Open the " + ("Sandbox" if "SANDBOX" in page_const else "Learn") + " page from the sidebar to continue.")


def _open(concept_id: str | None) -> None:
    st.session_state[KEY_OPEN] = concept_id
    try:
        if concept_id:
            st.query_params[PARAM] = concept_id
        elif PARAM in st.query_params:
            del st.query_params[PARAM]
    except Exception:
        pass


def _reset_filters() -> None:
    st.session_state[KEY_Q] = ""; st.session_state[KEY_FAMILY] = ALL; st.session_state[KEY_ARC] = ALL; st.session_state[KEY_DEPTH] = ALL


def _depth_badge(e: dict) -> str:
    return {"core": "Core", "extension": "Extension", "partial": "Partial at teaching scale"}.get(e.get("depth"), "Depth not set")


def _first_sentence(text: str) -> str:
    cut = text.find(". ")
    return text if cut < 0 else text[: cut + 1]


def _arcs_text(e: dict) -> str:
    return "Arc " + ", ".join(str(a) for a in sorted(e.get("arcs") or [])) if e.get("arcs") else "Arc not set"


def _render_figure(spec: dict | None, worked: dict | None) -> None:
    if not spec:
        return
    if spec["kind"] == "model":
        for fig, alt in F.model_figures(spec["model"]):
            st.plotly_chart(fig, width="stretch", key=f"ccx_fig_{spec['model']}_{abs(hash(alt)) % 10**6}")
            st.caption("In words: " + alt)
        return
    if spec["kind"] == "worked":
        chart = (worked or {}).get("chart")
        if chart:
            st.plotly_chart(F.figure_from_spec(chart), width="stretch", key=f"ccx_fig_{abs(hash(chart['title'])) % 10**6}")
            st.caption("In words: " + F.alt_text(chart))
        return
    st.plotly_chart(F.figure_from_spec(spec), width="stretch", key=f"ccx_fig_{abs(hash(spec['title'])) % 10**6}")
    st.caption("In words: " + F.alt_text(spec))


def _render_detail(e: dict, by_id: dict, titles: dict) -> None:
    if st.button("← All concepts", key="ccx_back"):
        _open(None); st.rerun()
    st.header(e.get("title", "Untitled entry"))
    st.caption(f"{_arcs_text(e)} · {A.DEPTH_LABEL.get(e.get('depth'), 'Depth not set')}" + (" · from the Arc 1 glossary" if e.get("source") == "glossary" else ""))
    if e.get("partial_note"):
        st.warning("Scope: " + e["partial_note"])
    st.markdown("##### What it is")
    st.write(e.get("what", ""))
    if e.get("why"):
        st.markdown("##### Why it matters")
        st.write(e["why"])
    if e.get("how"):
        st.markdown("##### How it works" if e.get("source") == "atlas" else "##### Key ideas")
        for item in e["how"]:
            st.markdown(f"- {item}")
    if e.get("example"):
        st.markdown("##### A concrete example")
        st.write(e["example"])
    try:
        worked = A.worked_example(e) if e.get("worked") else None
    except Exception as exc:
        worked = None
        st.warning(f"The worked example for this entry could not be built ({type(exc).__name__}).")
    if worked:
        st.markdown("##### Worked example, step by step")
        st.caption(worked["title"] + " — " + "; ".join(worked["given"]))
        for i, step in enumerate(worked["steps"], start=1):
            st.markdown(f"{i}. {step}")
    if e.get("visual"):
        st.markdown("##### Picture")
        _render_figure(e["visual"], worked)
    if e.get("limits"):
        st.markdown("##### Assumptions and limits")
        for item in e["limits"]:
            st.markdown(f"- {item}")
    if e.get("misconception"):
        st.markdown("##### A common mistake")
        st.info(e["misconception"])
    st.markdown("##### Connections")
    if e.get("prereqs"):
        st.markdown("**Builds on:** " + ", ".join(by_id[p]["title"] for p in e["prereqs"] if p in by_id))
    rel = [r for r in e.get("related", []) if r in by_id]
    if rel:
        st.markdown("**Related concepts**")
        cols = st.columns(min(len(rel), 3))
        for i, r in enumerate(rel):
            if cols[i % len(cols)].button(by_id[r]["title"], key=f"ccx_rel_{e['id']}_{r}"):
                _open(r); st.rerun()
    if e.get("missions"):
        st.markdown("**Where you meet it in the course**")
        for m in e["missions"]:
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"{m} — {titles.get(m, m)}")
            if c2.button("Open mission", key=f"ccx_m_{e['id']}_{m}"):
                st.session_state["requested_mission_id"] = m
                _switch("MISSIONS_PAGE_PATH")
    tool = e.get("sandbox")
    if tool and tool in A.SANDBOX_TOOLS:
        st.markdown("##### Try it")
        st.write(f"Experiment with this idea in the Sandbox: {A.SANDBOX_TOOLS[tool]}.")
        if st.button("Open " + A.SANDBOX_TOOLS[tool], key=f"ccx_try_{e['id']}"):
            st.session_state["ccx_sb_open"] = tool
            _switch("SANDBOX_PAGE_PATH")
    elif tool and e.get("source") == "glossary":
        st.markdown("##### Try it")
        st.write("Experiment with this idea in the Sandbox: Feedforward Network Playground (Arc 1).")


def render_concepts(course) -> None:
    entries = A.all_entries()
    issues = A.validate(entries)
    by_id = {e["id"]: e for e in entries}
    st.session_state.setdefault(KEY_OPEN, None); st.session_state.setdefault(KEY_Q, "")
    for k in (KEY_FAMILY, KEY_ARC, KEY_DEPTH):
        st.session_state.setdefault(k, ALL)
    if st.session_state[KEY_OPEN] is None:
        want = st.query_params.get(PARAM)
        if want in by_id:
            st.session_state[KEY_OPEN] = want
    st.title("📚 Cognitive Computing Concepts")
    if issues:
        st.error("The concept data has problems and some entries may be incomplete: " + "; ".join(issues[:3]) + (f" (and {len(issues) - 3} more)" if len(issues) > 3 else ""))
    titles = A.mission_title_map()
    opened = st.session_state[KEY_OPEN]
    if opened is not None:
        if opened in by_id:
            _render_detail(by_id[opened], by_id, titles)
            return
        _open(None)
    n_atlas = sum(e.get("source") == "atlas" for e in entries); n_part = sum(e.get("depth") == "partial" for e in entries)
    st.caption(f"{len(entries)} concepts: {len(entries) - n_atlas} from the Arc 1 glossary and {n_atlas} from the course atlas for Arcs 0 and 2-16. {n_part} are marked Partial at teaching scale. "
               "Concepts the course teaches that are not yet written up are listed in the project's concept coverage plan, so this page does not cover every topic.")
    q = st.text_input("Search concepts (title, alias or explanation)", key=KEY_Q, placeholder="for example: learning rate, spike, Bayes")
    fam_opts = [ALL] + [f["label"] for f in A.families()]
    c1, c2, c3 = st.columns(3)
    fam_label = c1.selectbox("Topic family", fam_opts, key=KEY_FAMILY)
    arc_label = c2.selectbox("Arc", [ALL] + [f"Arc {i}" for i in range(17)], key=KEY_ARC)
    depth_label = c3.selectbox("Depth", [ALL, "Core", "Extension", "Partial at teaching scale"], key=KEY_DEPTH)
    fam_id = next((f["id"] for f in A.families() if f["label"] == fam_label), None)
    arc = int(arc_label.split()[1]) if arc_label != ALL else None
    depth = {"Core": "core", "Extension": "extension", "Partial at teaching scale": "partial"}.get(depth_label)
    results = A.filter_entries(entries, family=fam_id, arc=arc, depth=depth, query=q)
    st.markdown(f"**{len(results)} concept{'s' if len(results) != 1 else ''}**")
    if not results:
        st.info("No concepts match. Remove a filter or shorten the search, or press the button to clear everything.")
        st.button("Clear search and filters", key="ccx_clear", on_click=_reset_filters)
        return
    st.button("Clear search and filters", key="ccx_clear", on_click=_reset_filters)
    last = None
    for e in results:
        fam = next((f["label"] for f in A.families() if f["id"] == e.get("family")), str(e.get("family", "Other")))
        if fam != last and not (q or fam_id or arc is not None or depth):
            st.markdown(f"##### {fam}"); last = fam
        c1, c2 = st.columns([3, 2])
        with c1:
            st.markdown(f"**{e['title']}**  \n{_arcs_text(e)} · {_depth_badge(e)}")
            st.caption(_first_sentence(e.get("what", "")))
        if c2.button("Open " + str(e.get("title", e.get("id"))), key=f"ccx_open_{e['id']}"):
            _open(e["id"]); st.rerun()
