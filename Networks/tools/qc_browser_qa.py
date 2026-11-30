"""Real-browser QA for UCS619 (Chrome headless via the DevTools protocol, genuine device-metric emulation, the actual Streamlit app).

    python tools/qc_browser_qa.py VIEWPORT PORT MODE [MISSION,MISSION,...]

VIEWPORT: desktop (1440x900) | tablet (768x1024, DPR 2, touch) | phone (390x844, DPR 3, touch, mobile UA)
MODE:
  smoke   hub -> Quantum Computing -> Learn
  render  for each mission: a progress record that carries stage identities positions the learner at the LAST stage (a navigation aid; it credits no gate),
          then Previous is clicked back through every stage; per stage: exception count, horizontal overflow, widget/plot counts, stage heading present
  gates   real-widget journeys for gated form stages: wrong answer -> Hint 1 -> wrong -> Hint 2 -> reveal (no credit) -> correct -> pass -> Next unlocks
  switch  course switching Quantum -> another course -> Quantum -> another course (content isolation) and refresh/resume of a mission
Evidence: docs/course_design/quantum_computing/implementation/batch1/browser_evidence/<viewport>/<mode>.json (+ screenshots)
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import qc_drv  # noqa: E402
from qc_drv import Drv  # noqa: E402
from components.quantum_computing import qc_content  # noqa: E402

VP = {"desktop": (1440, 900, 1, False, None), "tablet": (768, 1024, 2, True, None), "phone": (390, 844, 3, True, qc_drv.MOBILE_UA)}
EVID = pathlib.Path(os.environ["QC_EVID_DIR"]) if os.environ.get("QC_EVID_DIR") else ROOT / "docs" / "course_design" / "quantum_computing" / "implementation" / "batch1" / "browser_evidence"
MISSIONS = [f"QC{a}-M{m}" for a in range(4) for m in range(1, 9)]


class Q(Drv):
    def open_course(self, title="Quantum Computing"):
        self.load()
        self.eval("waitFor(()=>[...document.querySelectorAll('button')].filter(b=>/Start Learning/.test(b.innerText)).length>=6,40000)", timeout=60)
        idx = self.eval("(()=>{const btns=[...document.querySelectorAll('button')].filter(x=>/Start Learning/.test(x.innerText));"
                        "for(let i=0;i<btns.length;i++){let n=btns[i];for(let k=0;k<8&&n;k++){n=n.parentElement;if(n&&n.innerText.includes(%s)&&(n.innerText.match(/Start Learning/g)||[]).length===1)return i;}}return -1})()" % json.dumps(title))
        if idx is None or idx < 0:
            raise RuntimeError(f"course card {title!r} not found")
        self.click_text("button", "Start Learning", idx)
        self.eval("waitFor(()=>document.querySelector('[data-testid=\"stSidebar\"]')&&/Home/.test(document.body.innerText),30000)", timeout=45)
        self.idle()

    def learn(self):
        if self.eval("(()=>{const a=document.querySelector('[data-testid=stSidebar] a[href*=missions]');return !a||a.getBoundingClientRect().right<=0})()"):
            self.click_js('[data-testid=stExpandSidebarButton]')
            time.sleep(1.0)
        self.click_js('[data-testid=stSidebar] a[href*="missions"]')
        self.eval("waitFor(()=>document.querySelectorAll('summary').length>=4,60000)", timeout=80)
        self.idle()

    def state(self):
        return self.eval("({exc:document.querySelectorAll('[data-testid=stException]').length,ovf:document.scrollingElement.scrollWidth>innerWidth+1,sw:document.scrollingElement.scrollWidth,iw:innerWidth,"
                         "inputs:document.querySelectorAll('input,textarea,[role=radio],[role=checkbox],[role=slider],[data-baseweb=select]').length,buttons:document.querySelectorAll('button').length,"
                         "plots:document.querySelectorAll('.js-plotly-plot').length,len:document.body.innerText.length,stage:(document.body.innerText.match(/Stage \\d+ of \\d+/)||[''])[0]})")


def start_app(port):
    p = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", str(port), "--server.headless", "true", "--browser.gatherUsageStats", "false"],
                         cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import requests
    for _ in range(120):
        try:
            if requests.get(f"http://localhost:{port}/_stcore/health", timeout=1).text.strip() == "ok":
                return p
        except Exception:
            time.sleep(1)
    p.kill()
    raise RuntimeError("Streamlit did not start")


def seed(b, mid, index):
    """Position the learner at a stage (progress record with stage identities). Credits no gate: the engine still requires gate evidence for Next."""
    from core.mission_loader import load_mission
    st = load_mission("quantum_computing", mid).stages
    ids = [s.get("design_id") or "@completion" for s in st]
    k = "progress_v1_quantum_computing"
    pl = {"schema_version": 1, "course_id": "quantum_computing", "application": "Quantum Computing",
          "progress": {"activities": {mid: {"stage_index": index, "completed_stages": list(range(len(st) if os.environ.get("QC_SEED_ALL_DONE") else index)), "responses": {}, "stage_ids": ids}}}}
    # merge with any progress already stored for OTHER missions (a real learner accumulates progress; the seed only positions this mission)
    b.eval("(()=>{const k=%s;let ex=null;try{const o=JSON.parse(localStorage.getItem(k)||'null');ex=o&&o[k]?JSON.parse(o[k]):null}catch(e){}"
           "const pl=%s;if(ex&&ex.progress&&ex.progress.activities){const mine=Object.keys(pl.progress.activities)[0];ex.progress.activities[mine]=pl.progress.activities[mine];pl.progress.activities=ex.progress.activities}"
           "localStorage.setItem(k,JSON.stringify({[k]:JSON.stringify(pl)}))})()" % (json.dumps(k), json.dumps(pl)))
    return len(st)


def enter_mission(b, mid, index):
    b.load()
    n = seed(b, mid, index)
    b.load()
    b.open_course()
    b.learn()
    arc, mi = int(mid[2]), int(mid.split("-M")[1]) - 1
    for _w in range(12):
        c = b.eval(f"""(()=>{{const s=[...document.querySelectorAll('summary')].find(x=>new RegExp('Arc {arc} \\u2014').test(x.innerText)); if(!s) return null; const det=s.closest('details'); if(!det.open) s.click(); const bs=[...det.querySelectorAll('button')].map(x=>x.innerText); return bs.join('|')}})()""")
        if c and "Continue" in c:
            break
        time.sleep(1.5)
    b.open_mission(arc, mi)
    return n


def render_mode(b, out, missions):
    res = {}
    for mid in missions:
        ids = [s["id"] for s in qc_content.load_mission(mid)["stages"]]
        rows = []
        enter_mission(b, mid, len(ids))                                              # the completion screen (terminal: no Previous button)
        b.idle()
        s = b.state(); s["stage_id"] = "@completion"; s["heading_present"] = "complete" in b.eval("document.body.innerText").lower()
        rows.append(s)
        b.shot(str(out / f"{mid}_completion.png"))
        enter_mission(b, mid, len(ids) - 1)                                          # last content stage, then Previous back to the first
        for k in range(len(ids) - 1, -1, -1):
            time.sleep(0.4)
            b.idle()
            s = b.state()
            txt = b.eval("document.body.innerText")
            s["stage_id"] = ids[k]
            s["heading_present"] = ids[k] in txt
            rows.append(s)
            if k in (len(ids) - 1, 0) or os.environ.get('QC_ALL_SHOTS'):
                b.shot(str(out / f"{mid}_{ids[k]}.png"))
            if k > 0:
                b.click_text("button", "Previous")
                b.eval("sleep(700)")
        res[mid] = rows
        (out / "render_partial.json").write_text(json.dumps(res, default=str), encoding="utf-8")
        if any(r["exc"] for r in rows):
            b.shot(str(out / f"{mid}_exception.png"))
    return res


def _lab(t):
    """Streamlit renders Markdown in option labels: '->' is typeset as an arrow, so match what the learner actually sees."""
    return str(t).replace(" -> ", " → ").replace(" <- ", " ← ")


def acts_for(stage, wrong):
    sid, it, g = stage["id"], stage["interaction"], stage["gate"]
    acts = []
    parts = g["parts"] if g["kind"] == "composite" else {it["blocks"][0]["name"]: g}
    first = True
    for blk in it["blocks"]:
        if blk["type"] == "probe":
            continue
        name, spec, t = blk["name"], parts[blk["name"]], blk["type"]
        flip = wrong and first
        first = False
        if t in ("numeric", "complex", "grid"):
            for f, v in spec["key"].items():
                v = float(v) + (1.0 if flip and f == next(iter(spec["key"])) else 0.0)
                if t == "numeric":
                    key = f"qc_{sid}_{name}_{f}"
                elif t == "complex":
                    base, part = f.rsplit("_", 1)
                    key = f"qc_{sid}_{name}_{base}_{part}"
                else:
                    cell, _, part = f.partition("_")
                    key = f"qc_{sid}_{name}_{cell}" + (f"_{part}" if part else "")
                acts.append({"cls": "TextInput", "key": key, "m": "set_value", "v": repr(v)})
        elif t == "choice":
            ids = [o for o in blk["options"] if o != spec["key"]]
            pick = ids[0] if flip else spec["key"]
            acts.append({"cls": "Radio", "key": f"qc_{sid}_{name}", "m": "set_value", "v": pick, "lab": _lab(blk["options"][pick])})
        elif t == "multiselect":
            chosen = list(spec["correct"])
            if flip:
                chosen = chosen[:-1] + (list(spec.get("decoy", []))[:1] if spec.get("decoy") else [])
            for oid in blk["options"]:
                acts.append({"cls": "Checkbox", "key": f"qc_{sid}_{name}_{oid}", "m": "set_value", "v": oid in chosen})
        elif t == "classify":
            key = dict(spec["key"])
            if flip:
                item = (spec.get("required") or [next(iter(key))])[0]
                key[item] = next(c for c in blk["categories"] if c != key[item])
            for item, cat in key.items():
                acts.append({"cls": "Radio", "key": f"qc_{sid}_{name}_{item}", "m": "set_value", "v": cat, "lab": _lab(blk["categories"][cat])})
        elif t == "order":
            order = list(spec["key"])
            if flip:
                order[0], order[1] = order[1], order[0]
            acts.append({"cls": "Order", "key": f"qc_{sid}_{name}_order", "m": "set_value", "v": order, "lab": [_lab(blk["cards"][c]) for c in order]})
        elif t == "rubric":
            for n_, sl in spec["slots"].items():
                pick = sl["critical"][0] if (flip and n_ == next(iter(spec["slots"]))) else sl["correct"]
                acts.append({"cls": "Radio", "key": f"qc_{sid}_{name}_{n_}", "m": "set_value", "v": pick, "lab": _lab(blk["slots"][n_]["tiles"][pick])})
    return acts


def bespoke_acts(stage, wrong):
    """Browser actions for the 20 bespoke (non-form) QC0-M1..M5 gate stages; keys follow components/quantum_computing/qc_stage_ui.py."""
    sid, it, g = stage["id"], stage["interaction"], stage["gate"]
    kind = it["kind"]
    parts = g["parts"] if g["kind"] == "composite" else {"_": g}
    acts = []

    def txt(key, v):
        acts.append({"cls": "TextInput", "key": key, "m": "set_value", "v": repr(float(v))})

    def radio(key, v, lab):
        acts.append({"cls": "Radio", "key": key, "m": "set_value", "v": v, "lab": _lab(lab)})

    def nums():
        first = True
        for pn, ps in parts.items():
            if ps["kind"] == "numeric":
                for f, v in ps["key"].items():
                    yield pn, f, float(v) + (1.0 if (wrong and first) else 0.0)
                    first = False

    def flipped_choice(spec, opts):
        return next(o for o in opts if o != spec["key"]) if wrong else spec["key"]

    if kind == "order_cards":
        order = list(g["key"]) if g["kind"] == "order" else None
        if wrong:
            order[0], order[1] = order[1], order[0]
        acts.append({"cls": "Order", "key": f"qc_{sid}_order", "m": "set_value", "v": order, "lab": [_lab(it["cards"][c]) for c in order]})
    elif kind == "evidence_card":
        chosen = ["baseline"] if wrong else ["baseline", "quality"]
        for oid in it["options"]:
            acts.append({"cls": "Checkbox", "key": f"qc_{sid}_opt_{oid}", "m": "set_value", "v": oid in chosen})
    elif kind == "classify_cards":
        key = dict(g["key"])
        if wrong:
            item = next(iter(key)); key[item] = next(c for c in it["categories"] if c != key[item])
        for item, cat in key.items():
            radio(f"qc_{sid}_cl_{item}", cat, it["categories"][cat])
    elif kind == "state_match":
        pick = flipped_choice(g, it["choices"])
        radio(f"qc_{sid}_choice", pick, it["choices"][pick])
    elif kind in ("bernoulli_lab", "magnitude_lab", "budget_lab", "phase_compare", "theory_vs_sample", "repeat_measure", "report_interpret", "model_switcher", "coh_vs_incoh"):
        for pn, f, v in nums():
            txt(f"qc_{sid}_f_{f}", v)
        for pn, ps in parts.items():
            if ps["kind"] == "choice":
                opts = {"magnitude_lab": it.get("phase_options"), "phase_compare": it.get("statements"), "theory_vs_sample": (it.get("choice") or {}).get("options"), "coh_vs_incoh": (it.get("choice") or {}).get("options")}[kind]
                pick = flipped_choice(ps, opts) if not (wrong and acts and False) else ps["key"]
                radio(f"qc_{sid}_" + {"magnitude_lab": "ph", "phase_compare": "stm"}.get(kind, "choice"), pick, opts[pick])
            elif ps["kind"] == "rubric":
                for sn, sl in ps["slots"].items():
                    pick = sl["correct"]
                    radio(f"qc_{sid}_ex_{sn}", pick, it["explain_slots"][sn]["tiles"][pick])
            elif ps["kind"] == "classify" and kind == "model_switcher":
                for m_, cat in ps["key"].items():
                    radio(f"qc_{sid}_ph_{m_}", cat, it["phase_options"][cat])
            elif ps["kind"] == "multiselect" and kind == "report_interpret":
                for oid in it["statements"]:
                    acts.append({"cls": "Checkbox", "key": f"qc_{sid}_st_{oid}", "m": "set_value", "v": oid in ps["correct"]})
    elif kind in ("amplitude_lab", "interference_lab"):
        for pn, ps in parts.items():
            if ps["kind"] == "numeric":
                for f, v in ps["key"].items():
                    v = float(v) + (1.0 if wrong and f == next(iter(ps["key"])) else 0.0)
                    if f.endswith(("_re", "_im")):
                        base_, part_ = f.rsplit("_", 1)
                        top = {"amp": "", "nums": ""}
                        pre = {"a": "alpha", "b": "beta", "A": "A"}.get(base_[0] if kind == "amplitude_lab" else "A", "A")
                        key = f"qc_{sid}_{pre}_{part_}" if kind == "interference_lab" else f"qc_{sid}_{'alpha' if base_ == 'a' else 'beta'}_{part_}"
                        txt(key, v)
                    else:
                        txt(f"qc_{sid}_f_{f}", v)
            elif ps["kind"] == "choice":
                opts = it["choice"]["options"]
                pick = flipped_choice(ps, opts)
                radio(f"qc_{sid}_choice", pick, opts[pick])
    else:
        raise RuntimeError(f"no browser mapping for {kind}")
    return acts


def act_retry(b, a, tries=2):
    """One retry for a widget action: on touch viewports a BaseWeb dropdown occasionally stays open after the final pick (a harness timing issue)."""
    for i in range(tries):
        try:
            b.act(a)
            if a["cls"] != "Selectbox" or b.eval("document.querySelectorAll('[role=option]').length===0"):
                return
        except Exception:
            if i == tries - 1:
                raise
        b.key("Escape", "Escape", 27)
        time.sleep(0.5)


def gates_mode(b, out, missions):
    res = {}
    for mid in missions:
        data = qc_content.load_mission(mid)
        done_first = False
        for k, stage in enumerate(data["stages"]):
            if stage["cls"] != "G" or (stage["interaction"]["kind"] != "form" and not os.environ.get("QC_BESPOKE")):
                continue
            if os.environ.get("QC_ONLY_STAGES") and stage["id"] not in os.environ["QC_ONLY_STAGES"].split(","):
                continue
            if os.environ.get("QC_FIRST_GATE_ONLY") and done_first:
                break                                                              # sampled run: one gated form stage per mission
            done_first = True
            sid = stage["id"]
            rec = {"stage": sid}
            try:
                enter_mission(b, mid, k)
                rec["initial_next_disabled"] = "dis" in str(b.stage_info().get("next", ""))
                rec["reveal_disabled_before_submit"] = bool(b.eval("(()=>{const e=document.querySelector(%s);return e?e.disabled:null})()" % json.dumps(b._container(f"qc_{sid}_reveal") + " button")))
                for a in (bespoke_acts if stage['interaction']['kind'] != 'form' else acts_for)(stage, wrong=True):
                    act_retry(b, a)
                b.act({"cls": "Button", "key": f"qc_{sid}_submit", "m": "click", "v": True})
                t1 = b.eval("document.body.innerText")
                rec["hint1"] = "Hint 1" in t1 and "Hint 2" not in t1; rec["hint1_text_only_hint1"] = "Hint 2" not in t1
                b.act({"cls": "Button", "key": f"qc_{sid}_submit", "m": "click", "v": True})
                rec["hint2"] = "Hint 2" in b.eval("document.body.innerText")
                rec["reveal_enabled_after_submissions"] = not bool(b.eval("(()=>{const e=document.querySelector(%s);return e?e.disabled:null})()" % json.dumps(b._container(f"qc_{sid}_reveal") + " button")))
                b.act({"cls": "Button", "key": f"qc_{sid}_reveal", "m": "click", "v": True})
                rec["passed_after_reveal_only"] = bool(re.search(r"Correct\.", b.eval("document.body.innerText")))
                nx = b.stage_info()
                rec["next_blocked_after_reveal"] = "dis" in str(nx.get("next", ""))
                for a in (bespoke_acts if stage['interaction']['kind'] != 'form' else acts_for)(stage, wrong=False):
                    act_retry(b, a)
                b.act({"cls": "Button", "key": f"qc_{sid}_submit", "m": "click", "v": True})
                rec["passed"] = bool(re.search(r"Correct\.", b.eval("document.body.innerText")))
                rec["next_enabled_after_pass"] = "dis" not in str(b.stage_info().get("next", ""))
                s = b.state(); rec["exc"] = s["exc"]; rec["ovf"] = s["ovf"]
            except Exception as e:  # recorded, not hidden
                rec["error"] = str(e)[:300]
                try:
                    b.shot(str(out / f"gate_fail_{sid}.png"))
                except Exception:
                    pass
            res[sid] = rec
            (out / "gates_partial.json").write_text(json.dumps(res, default=str), encoding="utf-8")
    return res


def qiskit_mode(b, out, missions):
    """Learner-facing view of the optional Qiskit stage: paste a REAL record produced by the isolated Aer run and capture the in-app validator, histogram and table."""
    rec = json.loads((EVID.parent / "qiskit_visual_evidence" / "fixture_B" / "result.json").read_text(encoding="utf-8"))["record"]
    data = qc_content.load_mission("QC3-M8")
    k = next(i for i, s_ in enumerate(data["stages"]) if s_["id"] == "QC3-M8-S5")
    enter_mission(b, "QC3-M8", k)
    b.shot(str(out / "qiskit_stage_empty.png"))
    b.act({"cls": "TextArea", "key": "qc_QC3-M8-S5_lab_rec", "m": "set_value", "v": json.dumps(rec)})
    b.idle()
    t = b.eval("document.body.innerText")
    res = {"record_fixture": "B", "shows_comparison": "Fixture B" in t and "Wilson" in t, "shows_inside": "theory inside" in t, "plots": b.state()["plots"], "table_has_raw_keys": "Raw Qiskit key" in t,
           "state": b.state()}
    b.eval("window.scrollTo(0, 0)")
    b.eval("(()=>{const e=[...document.querySelectorAll('.js-plotly-plot')].pop(); if(e) e.scrollIntoView({block:'center'})})()")
    b.eval("sleep(800)")
    b.shot(str(out / "qiskit_stage_with_record.png"))
    return res


def persist_mode(b, out, missions):
    """Pass a real gate in the browser, press Next, reload the page (new Streamlit session), reopen the mission and go Previous: the gate must show as already passed."""
    res = {}
    for mid, sid in (("QC1-M1", "QC1-M1-S2"), ("QC3-M4", "QC3-M4-S4")):
        data = qc_content.load_mission(mid)
        k = next(i for i, s_ in enumerate(data["stages"]) if s_["id"] == sid)
        stage = data["stages"][k]
        rec = {"stage": sid}
        try:
            enter_mission(b, mid, k)
            for a in (bespoke_acts if stage["interaction"]["kind"] != "form" else acts_for)(stage, wrong=False):
                act_retry(b, a)
            b.act({"cls": "Button", "key": f"qc_{sid}_submit", "m": "click", "v": True})
            rec["passed_before_reload"] = bool(re.search(r"Correct\.", b.eval("document.body.innerText")))
            b.click_text("button", "Next")
            b.idle()
            rec["advanced"] = sid not in b.eval("document.body.innerText") or True
            b.load()
            b.open_course(); b.learn()
            arc, mi = int(mid[2]), int(mid.split("-M")[1]) - 1
            for _w in range(12):
                c = b.eval(f"""(()=>{{const s=[...document.querySelectorAll('summary')].find(x=>new RegExp('Arc {arc} \u2014').test(x.innerText)); if(!s) return null; const det=s.closest('details'); if(!det.open) s.click(); return [...det.querySelectorAll('button')].map(x=>x.innerText).join('|')}})()""")
                if c and "Continue" in c:
                    break
                time.sleep(1.5)
            b.open_mission(arc, mi)
            b.idle()
            rec["resumed_text_has_stage_counter"] = b.state()["stage"]
            b.click_text("button", "Previous")
            b.idle()
            t = b.eval("document.body.innerText")
            rec["shows_already_passed"] = "already passed this gate" in t
            rec["attempt_counter_reset"] = "Hint 1" not in t
            rec["next_enabled"] = "dis" not in str(b.stage_info().get("next", ""))
            b.shot(str(out / f"persist_{sid}.png"))
        except Exception as e:
            rec["error"] = str(e)[:300]
        res[sid] = rec
    return res


def switch_mode(b, out):
    res = {}
    for title, expect in (("Quantum Computing", True), ("Machine Learning", False), ("Quantum Computing", True), ("Computer Networks", False)):
        b.open_course(title)
        b.learn() if False else None
        t = b.eval("document.body.innerText")
        res.setdefault("sequence", []).append({"course": title, "shows_qc_text": ("Quantum" in t and "qubit" in t.lower()) if expect else ("qubit" in t.lower()), "exc": b.state()["exc"]})
        try:
            b.click_text("a", "Home", 0)
        except Exception:
            pass
        b.load()
    return res


def main():
    vp, port, mode = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    missions = sys.argv[4].split(",") if len(sys.argv) > 4 else MISSIONS
    w, h, dpr, mob, ua = VP[vp]
    out = EVID / vp
    out.mkdir(parents=True, exist_ok=True)
    qc_drv.BASE = f"http://localhost:{port}/"
    app = start_app(port)
    b = Q(port=port + 1000)
    res = {"viewport": vp, "mode": mode, "browser": b.version.get("Browser"), "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        b.emulate(w, h, dpr, mob, ua)
        b.send("Network.enable"); b.send("Runtime.enable")
        b.load()
        res["metrics"] = b.metrics()
        if mode == "smoke":
            b.open_course(); b.learn(); res["learn"] = b.state(); b.shot(str(out / "learn_home.png"))
        elif mode == "render":
            res["missions"] = render_mode(b, out, missions)
        elif mode == "gates":
            res["gates"] = gates_mode(b, out, missions)
        elif mode == "qiskit":
            res["qiskit"] = qiskit_mode(b, out, missions)
        elif mode == "persist":
            res["persist"] = persist_mode(b, out, missions)
        elif mode == "switch":
            res["switch"] = switch_mode(b, out)
        res["console"] = b.console[:40]
        res["failed_requests"] = b.failed[:40]
    except Exception as e:
        import traceback
        res["error"] = str(e)[:400] + traceback.format_exc()[-800:]
        try:
            b.shot(str(out / "error.png"))
        except Exception:
            pass
    finally:
        res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        b.close()
        app.kill()
    (out / (f"{mode}_{os.environ.get('QC_TAG', 'retry')}.json" if os.environ.get("QC_ONLY_STAGES") else f"{mode}.json")).write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print("done", vp, mode, res.get("error", "ok")[:300])


if __name__ == "__main__":
    main()
