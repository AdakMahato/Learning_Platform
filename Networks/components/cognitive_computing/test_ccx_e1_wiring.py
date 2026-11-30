"""Exception E1 wiring tests: the REAL pages/concepts.py, pages/sandbox.py and core/course_pages.py (not copies). Adapter-present (Cognitive Computing) and adapter-absent (the other five courses) behaviour,
the resolver's narrow module-not-found rule, course switching, and the invariants that must not move (generic registry contract, global sandbox catalogue, protected hashes, other courses' output)."""

from __future__ import annotations

import hashlib
import pathlib
import subprocess
import sys

import pytest
from streamlit.testing.v1 import AppTest

from core import course_pages
from core.course_loader import discover_courses, load_course

ROOT = pathlib.Path(__file__).resolve().parents[2]
KINDS = ("title", "header", "subheader", "markdown", "caption", "info", "warning", "error", "button", "text_input", "selectbox", "metric")


def run_page(page: str, course_id: str) -> AppTest:
    at = AppTest.from_file(str(ROOT / "pages" / f"{page}.py"), default_timeout=120)
    at.session_state["_active_course_id"] = course_id
    return at.run()


def dump(at: AppTest) -> list[tuple[str, str]]:
    out = []
    for k in KINDS:
        for e in at.get(k):
            out.append((k, str((getattr(e, "label", None), getattr(e, "value", None)) if k in ("button", "metric") else getattr(e, "value", None))))
    return out


# --- the resolver ------------------------------------------------------------------------------------------------------------------------------------
def test_resolver_returns_the_cognitive_computing_renderers_and_none_for_every_other_course():
    for c in discover_courses():
        for page in ("concepts", "sandbox"):
            adapter = course_pages.course_page_adapter(c, page)
            assert (adapter is not None) == (c.id == "cognitive_computing"), (c.id, page)
    cc = load_course("cognitive_computing")
    assert course_pages.course_page_adapter(cc, "concepts").__module__ == "courses.cognitive_computing.page_adapters"
    assert course_pages.course_page_adapter(cc, "progress") is None                    # a page the adapter module does not define


def _fake_course_package(tmp_path, monkeypatch, name: str, body: str | None):
    import courses
    root = tmp_path / "courses_ns"
    (root / name).mkdir(parents=True)
    if body is not None:
        (root / name / "page_adapters.py").write_text(body, encoding="utf-8")
    monkeypatch.setattr(courses, "__path__", list(courses.__path__) + [str(root)])
    for m in [k for k in sys.modules if k.startswith(f"courses.{name}")]:
        monkeypatch.delitem(sys.modules, m)
    return type("C", (), {"id": name})()


def test_a_missing_adapter_module_means_no_adapter_but_a_broken_dependency_inside_one_is_not_swallowed(tmp_path, monkeypatch):
    absent = _fake_course_package(tmp_path, monkeypatch, "zz_e1_absent", None)
    assert course_pages.course_page_adapter(absent, "concepts") is None
    ok = _fake_course_package(tmp_path, monkeypatch, "zz_e1_ok", "def render_concepts(course):\n    return 'x'\n")
    assert course_pages.course_page_adapter(ok, "concepts")(ok) == "x" and course_pages.course_page_adapter(ok, "sandbox") is None
    broken = _fake_course_package(tmp_path, monkeypatch, "zz_e1_broken", "import a_dependency_that_does_not_exist_zz\ndef render_concepts(course):\n    pass\n")
    with pytest.raises(ModuleNotFoundError) as e:
        course_pages.course_page_adapter(broken, "concepts")
    assert e.value.name == "a_dependency_that_does_not_exist_zz"                       # surfaced, not mistaken for 'no adapter'


def test_the_hook_is_exactly_the_approved_seven_inserted_lines_in_each_page_and_nothing_else():
    for page in ("concepts", "sandbox"):
        out = subprocess.run(["git", "diff", "--numstat", "--", f"pages/{page}.py"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        assert out[:2] == ["7", "0"], (page, out)                                                    # 7 insertions, 0 deletions
        text = (ROOT / "pages" / f"{page}.py").read_text(encoding="utf-8")
        assert text.count("course_page_adapter(") == 1 and text.count("st.stop()") >= 1 and f'course_page_adapter(get_active_course(), "{page}")' in text
    staged = (ROOT / "docs" / "course_audit" / "cognitive_computing" / "proposed_exception_E1" / "core_course_pages.py").read_text(encoding="utf-8")
    live = (ROOT / "core" / "course_pages.py").read_text(encoding="utf-8")
    assert live.split('"""', 2)[2] == staged.split('"""', 2)[2]                                      # the module body equals the staged, approved body (only the first docstring line differs)


# --- the real pages ----------------------------------------------------------------------------------------------------------------------------------
def test_cognitive_computing_real_pages_show_the_atlas_and_the_seven_tool_catalogue():
    c = run_page("concepts", "cognitive_computing")
    assert not c.exception and len([b for b in c.button if b.key and b.key.startswith("ccx_open_")]) == 47 and not [b for b in c.button if b.label == "Open →"]
    assert c.title[0].value.endswith("Cognitive Computing Concepts")
    s = run_page("sandbox", "cognitive_computing")
    assert not s.exception and len([b for b in s.button if b.key and b.key.startswith("ccx_sb_open_")]) == 7 and "ccx_sb_open_cc1_feedforward_playground" in [b.key for b in s.button]


def test_the_other_five_courses_render_identically_with_and_without_the_hook(monkeypatch):
    others = [c.id for c in discover_courses() if c.id != "cognitive_computing"]
    assert len(others) == 6                                                                       # five original courses + quantum_computing (registered 2026-11-15)
    live = {(c, p): dump(run_page(p, c)) for c in others for p in ("concepts", "sandbox")}
    monkeypatch.setattr(course_pages, "course_page_adapter", lambda course, page: None)             # simulate the pre-E1 pages for the same session
    for (c, p), before in live.items():
        again = run_page(p, c)
        assert dump(again) == before, (c, p)
        assert not [e for e in again.button if e.key and e.key.startswith("ccx_")], (c, p)
    cc = run_page("concepts", "cognitive_computing")                                               # with the resolver disabled Cognitive Computing falls back to the original 16-entry glossary
    assert len([b for b in cc.button if b.label == "Open →"]) == 16 and len(run_page("sandbox", "cognitive_computing").button) == 1


def test_course_switching_in_one_session_routes_each_course_to_its_own_page_and_leaks_no_state():
    at = AppTest.from_file(str(ROOT / "pages" / "concepts.py"), default_timeout=120)
    seq = ["cognitive_computing", "machine_learning", "cognitive_computing", "computer_networks", "cognitive_computing", "theory_of_computation"]
    for cid in seq:
        at.session_state["_active_course_id"] = cid
        at.run()
        assert not at.exception, cid
        ccx = [b for b in at.button if b.key and b.key.startswith("ccx_open_")]
        assert (len(ccx) == 47) == (cid == "cognitive_computing"), (cid, len(ccx))
        if cid == "cognitive_computing":
            at.text_input(key="ccx_q").set_value("spike").run()                                    # state set in the Cognitive Computing page ...
            assert len([b for b in at.button if b.key and b.key.startswith("ccx_open_")]) == 3
            at.text_input(key="ccx_q").set_value("").run()
        else:
            assert at.session_state["concepts_viewing_id"] is None                                  # ... never reaches another course's generic page state


def test_generic_registry_contract_catalogue_and_protected_hashes_are_unchanged():
    from components import visualization_registry as reg
    from core.concept_registry import get_concept_registry
    cc = load_course("cognitive_computing")
    concepts, cats = get_concept_registry(cc)
    assert len(concepts) == 16 and len(cats) == 4 and all(a.startswith("CC1-") for c in concepts for a in c["activities"])
    assert [e["id"] for e in reg.SANDBOX_CATALOG if e["course_id"] == "cognitive_computing"] == ["cc1_feedforward_playground"]
    assert [(c["id"], [x["id"] for x in c["entries"]]) for c in reg.get_sandbox_categories(cc)] == [("cognitive_neural_lab", ["cc1_feedforward_playground"])]
    cc_dir = ROOT / "courses" / "cognitive_computing"
    assert hashlib.sha256((cc_dir / "concepts.py").read_bytes()).hexdigest() == "9be56075edf9063398f1fe1f493aa1b5231f6a4c3dfdbbab27364c2cd6ac2ffa" and not (cc_dir / "concepts").exists()
    assert hashlib.sha256((ROOT / "core" / "concept_registry.py").read_bytes()).hexdigest() == "48e4833c05973c53b48147fc927403ef9e10b01e094bc1ec06994efe04dcb485"
    assert hashlib.sha256((ROOT / "core" / "navigation.py").read_bytes()).hexdigest() == "16e438ae936544824892117b180bccfbb54fdcdab5b046993804a3d0fe802e93"
    assert hashlib.sha256((ROOT / "requirements.txt").read_bytes()).hexdigest() == "6057fad0718692d040cb6cbf18c61c09e81f81885222a9d9623cc10b1a6bfbdd"


def test_wired_pages_write_no_progress_or_foreign_state_and_import_no_heavy_stack():
    pre = "st.session_state['mission_states'] = {'CC7-M7': {'stage_index': 3, 'completed_stages': [0, 1, 2]}}\n"
    cases = (("concepts", lambda at: (at.text_input(key="ccx_q").set_value("hopfield").run(), at.button(key="ccx_open_hopfield_memory").click().run())),
             ("sandbox", lambda at: (at.button(key="ccx_sb_open_cc_sb_lif_neuron").click().run(), at.slider(key="ccx_sb_lif_current").set_value(2.0).run())))
    for page, act in cases:
        code = (f"import sys\nsys.path.insert(0, r'{ROOT}')\nimport streamlit as st\nfrom core.course_context import set_active_course\nfrom core.course_loader import load_course\n"
                f"set_active_course(load_course('cognitive_computing'))\n{pre}exec(open(r'{ROOT / 'pages' / (page + '.py')}', encoding='utf-8').read())\n")
        at = AppTest.from_string(code, default_timeout=120).run()
        before = {k: repr(v) for k, v in at.session_state.filtered_state.items() if not k.startswith(("ccx_", "$$", "_", "FormSubmitter"))}
        act(at)
        after = {k: repr(v) for k, v in at.session_state.filtered_state.items() if not k.startswith(("ccx_", "$$", "_", "FormSubmitter"))}
        assert not at.exception and before == after and "completed_stages': [0, 1, 2]" in after["mission_states"], page
    code = ("import sys; sys.path.insert(0, r'%s')\nimport core.course_pages, courses.cognitive_computing.page_adapters as p\nfrom components.cognitive_computing import ccx_concepts_page, ccx_sandbox_page\n"
            "bad = [m for m in sys.modules if m.split('.')[0] in ('nengo', 'nengo_dl', 'tensorflow', 'keras', 'torch')]\nassert not bad, bad\nprint('clean')" % ROOT)
    assert "clean" in subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT).stdout
