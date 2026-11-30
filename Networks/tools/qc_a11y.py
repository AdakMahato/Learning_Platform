"""Accessibility/keyboard checks (partial, NOT a conformance audit): axe-core 4.10.2 scans of representative stages and a keyboard-only gate journey.
    python tools/qc_a11y.py PORT        (viewport: desktop 1440x900)
axe-core is injected into the page from a local copy (tools/_axe.min.js, fetched from cdnjs). Streamlit's own widgets contribute many findings; they are reported, not hidden."""
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import qc_browser_qa as Q  # noqa: E402
import qc_drv  # noqa: E402
from components.quantum_computing import qc_content  # noqa: E402

port = int(sys.argv[1])
w, h, dpr, mob, ua = Q.VP["desktop"]
out = Q.EVID / "desktop"
qc_drv.BASE = f"http://localhost:{port}/"
AXE = (ROOT / "tools" / "_axe.min.js").read_text(encoding="utf-8")
STAGES = []
for _a in range(4):                       # one gated form stage per mission (32) + the original representative stages
    for _m in range(1, 9):
        _mid = f"QC{_a}-M{_m}"
        _g = next(s_["id"] for s_ in qc_content.load_mission(_mid)["stages"] if s_["cls"] == "G")
        STAGES.append((_mid, _g))
for _x in (("QC0-M3", "QC0-M3-S3"), ("QC3-M4", "QC3-M4-S6"), ("QC3-M8", "QC3-M8-S8"), ("QC3-M8", "QC3-M8-S5")):
    if _x not in STAGES:
        STAGES.append(_x)
import os
if os.environ.get("QC_A11Y_ONLY") == "kb":
    STAGES = []
res = {"tool": "axe-core 4.10.2", "viewport": "desktop 1440x900", "scans": {}, "keyboard": {}}
app = Q.start_app(port)
b = Q.Q(port=port + 1000)


def scan(label):
    b.eval("if(!window.axe){" + AXE.replace("\\", "\\\\").replace("`", "\\`") + "}") if False else None
    if not b.eval("!!window.axe"):
        b.send("Runtime.evaluate", {"expression": AXE})
    r = b.eval("axe.run(document,{resultTypes:['violations']}).then(r=>r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.length,help:v.help,targets:v.nodes.slice(0,3).map(n=>n.target.join(' ')+' :: '+(n.failureSummary||'').slice(0,160))})))", timeout=120)
    res["scans"][label] = r


try:
    b.emulate(w, h, dpr, mob, ua); b.send("Network.enable"); b.send("Runtime.enable"); b.load()
    for mid, sid in STAGES:
        ids = [s["id"] for s in qc_content.load_mission(mid)["stages"]]
        Q.enter_mission(b, mid, ids.index(sid))
        b.idle(); scan(sid)
    # keyboard-only journey on QC1-M1-S2 (two numeric fields): Tab to the first field, type, Tab on, Space/Enter on Submit
    Q.enter_mission(b, "QC1-M1", 1)
    b.eval("document.activeElement.blur(); window.scrollTo(0,0)")
    seq = []
    for i in range(260):
        b.key("Tab", "Tab", 9)
        d = b.eval("(()=>{const e=document.activeElement;return {tag:e.tagName,label:(e.getAttribute('aria-label')||e.innerText||'').slice(0,40),type:e.type||'',cls:(e.closest('[class*=st-key-qc_]')||{}).className||''}})()")
        seq.append(d)
        if "z_re" in d["cls"] and not res["keyboard"].get("typed_re"):
            b.insert_text("1"); res["keyboard"]["typed_re"] = True
        elif "z_im" in d["cls"] and not res["keyboard"].get("typed_im"):
            b.insert_text("7"); res["keyboard"]["typed_im"] = True
        elif d["tag"] == "BUTTON" and "Submit" in d["label"] and res["keyboard"].get("typed_im"):
            b.key("Enter", "Enter", 13); time.sleep(1.5); b.idle()
            res["keyboard"]["submitted_by_keyboard"] = True
            res["keyboard"]["passed"] = "Correct." in b.eval("document.body.innerText")
            break
    res["keyboard"]["tab_stops_to_submit"] = len(seq)
    # keyboard-only journey 2: a radio (choice) gate, QC3-M6-S2 (correct option 'adj' = first option). Tab to the radio group, ArrowDown/Up as needed, Tab to Submit, Enter.
    ids2 = [s_["id"] for s_ in qc_content.load_mission("QC3-M6")["stages"]]
    Q.enter_mission(b, "QC3-M6", ids2.index("QC3-M6-S2"))
    b.eval("document.activeElement.blur(); window.scrollTo(0,0)")
    k2 = {"radio_focused": False}
    seq2 = []
    for i in range(260):
        b.key("Tab", "Tab", 9)
        d = b.eval("(()=>{const e=document.activeElement;return {tag:e.tagName,role:e.getAttribute('role')||'',itype:e.type||'',label:(e.getAttribute('aria-label')||e.innerText||'').slice(0,40),cls:(e.closest('[class*=st-key-qc_]')||{}).className||'',checked:e.checked===true||e.getAttribute('aria-checked')==='true'}})()")
        seq2.append(d)
        if (d["role"] == "radio" or d["itype"] == "radio") and "QC3-M6-S2_tr" in d["cls"] and not k2["radio_focused"]:
            k2["radio_focused"] = True
            b.key("ArrowDown", "ArrowDown", 40); b.key("ArrowUp", "ArrowUp", 38)             # move away and back: proves the arrow keys change the selection
            b.key(" ", "Space", 32)
            k2["selection_after_keys"] = b.eval("[...document.querySelectorAll('input[type=radio]')].map(x=>x.checked)")
            k2["active_after_keys"] = b.eval("(()=>{const e=document.activeElement;return e.tagName+'|'+e.type+'|'+e.checked+'|'+((e.closest('label')||{}).innerText||'').slice(0,40)})()")
            k2["submit_disabled_after_keys"] = b.eval("(()=>{const bt=[...document.querySelectorAll('button')].find(x=>/Submit/.test(x.innerText));return bt?bt.disabled:null})()")
        elif d["tag"] == "BUTTON" and "Submit" in d["label"] and k2["radio_focused"]:
            b.key("Enter", "Enter", 13); time.sleep(1.5); b.idle()
            k2["submitted_by_keyboard"] = True
            k2["passed"] = "Correct." in b.eval("document.body.innerText")
            break
    k2["tab_stops_to_submit"] = len(seq2)
    k2["sample"] = [f"{d_['tag']}|{d_['role']}|{d_['label'][:20]}|{d_['cls'][:40]}" for d_ in seq2[:40]]
    res["keyboard_radio"] = k2
    res["keyboard"]["focus_visible_sample"] = b.eval("(()=>{const e=document.activeElement;const s=getComputedStyle(e);return {outline:s.outlineStyle+' '+s.outlineWidth,box:s.boxShadow.slice(0,60)}})()")
except Exception as e:
    import traceback
    res["error"] = str(e)[:300] + traceback.format_exc()[-500:]
finally:
    b.close(); app.kill()
(out / "a11y_axe_keyboard.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
print("done", res.get("error", "ok")[:200], res.get("keyboard"))
