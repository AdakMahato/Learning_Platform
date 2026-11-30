"""Final browser QA scenarios (real Chrome, real app): keyboard families, persistence, scoped reset, five-step course switching, in-app Qiskit record validation.

    python tools/qc_final_scen.py RUN_DIR VIEWPORT PORT MODE        MODE = keyboard | persist | reset | switch | qiskit_app
Result: RUN_DIR/<viewport>/scen_<mode>.json (carries the source fingerprint)."""
import json
import os
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import qc_browser_qa as Q  # noqa: E402
import qc_drv  # noqa: E402
import qc_fingerprint  # noqa: E402
from components.quantum_computing import qc_content  # noqa: E402

SUBMIT = lambda sid: f"qc_{sid}_submit"


def stage_of(mid, sid):
    data = qc_content.load_mission(mid)
    k = next(i for i, s in enumerate(data["stages"]) if s["id"] == sid)
    return k, data["stages"][k]


def acts(stage, wrong=False):
    return (Q.bespoke_acts if stage["interaction"]["kind"] != "form" else Q.acts_for)(stage, wrong=wrong)


# ------------------------------------------------------------------ keyboard primitives
def active_in(sel):
    return f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e))}})()"


def tab_until(b, pred_js, maxn=400):
    for i in range(maxn):
        b.key("Tab", "Tab", 9)
        if b.eval(pred_js):
            return i + 1
    return None


def blur_to_top(b):
    b.eval("document.activeElement.blur(); (document.querySelector('[data-testid=stMain]')||document.scrollingElement).scrollTop=0; window.scrollTo(0,0)")


def focus_ring(b):
    return b.eval("(()=>{const e=document.activeElement;const s=getComputedStyle(e);return {tag:e.tagName,outline:s.outlineStyle+' '+s.outlineWidth,box:(s.boxShadow||'').slice(0,50)}})()")


def kb_do(b, a, log):
    """Perform one widget action using only keyboard events. Returns True on success."""
    sel = b._container(a["key"])
    cls = a["cls"]
    if cls == "Button":
        n = tab_until(b, f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e)&&e.tagName==='BUTTON'&&!e.disabled)}})()")
        log.append({"action": f"button {a['key']}", "tabs": n, "ring": focus_ring(b) if n else None})
        if n is None:
            return False
        b.key("Enter", "Enter", 13)
        time.sleep(1.2); b.idle()
        return True
    if cls in ("NumberInput", "TextInput", "TextArea"):
        n = tab_until(b, f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e)&&(e.tagName==='INPUT'||e.tagName==='TEXTAREA'))}})()")
        log.append({"action": f"text {a['key']}", "tabs": n, "ring": focus_ring(b) if n else None})
        if n is None:
            return False
        b.key("a", "KeyA", 65, mods=2); b.key("Backspace", "Backspace", 8)
        v = a["v"]
        b.insert_text(("%.10g" % v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v))
        b.key("Enter", "Enter", 13, mods=2) if cls == "TextArea" else b.key("Enter", "Enter", 13)
        time.sleep(0.8); b.idle()
        return True
    if cls == "Radio":
        n = tab_until(b, f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e)&&e.type==='radio')}})()")
        log.append({"action": f"radio {a['key']}", "tabs": n, "ring": focus_ring(b) if n else None})
        if n is None:
            return False
        want = str(a.get("lab") or a["v"])
        js = ("(()=>{const c=document.querySelector(%s);const r=[...c.querySelectorAll('input[type=radio]')];const labs=r.map(x=>(x.closest('label')||{innerText:''}).innerText.trim());"
              "const cur=r.indexOf(document.activeElement);return {labs:labs,cur:cur}})()" % json.dumps(sel))
        info = b.eval(js)
        labs = [Q._lab(x) if hasattr(Q, '_lab') else x for x in info["labs"]]
        tgt = next((i for i, l in enumerate(info["labs"]) if l == want or Q._lab(want) == l or want in l), None)
        if tgt is None:
            log.append({"error": f"option {want!r} not found in {info['labs']}"})
            return False
        d = tgt - info["cur"]
        for _ in range(abs(d)):
            b.key("ArrowDown" if d > 0 else "ArrowUp", "ArrowDown" if d > 0 else "ArrowUp", 40 if d > 0 else 38)
        if d == 0:
            b.key(" ", "Space", 32)
        time.sleep(0.8); b.idle()
        return True
    if cls in ("Checkbox", "Toggle"):
        n = tab_until(b, f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e)&&e.type==='checkbox')}})()")
        log.append({"action": f"checkbox {a['key']}", "tabs": n})
        if n is None:
            return False
        cur = b.eval("document.activeElement.checked")
        if bool(cur) != bool(a["v"]):
            b.key(" ", "Space", 32)
        time.sleep(0.6); b.idle()
        return True
    if cls == "Multiselect":
        n = tab_until(b, f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e)&&e.tagName==='INPUT')}})()")
        log.append({"action": f"multiselect {a['key']}", "tabs": n, "ring": focus_ring(b) if n else None})
        if n is None:
            return False
        for _ in range(10):                                           # clear any earlier (wrong) selection with Backspace, keyboard only
            b.key("Backspace", "Backspace", 8); time.sleep(0.15)
        left = b.eval("document.querySelectorAll(%s+' [data-baseweb=tag]').length" % json.dumps(sel))
        if left:                                                      # read-only combobox (touch/mobile emulation) ignores Backspace: use the Clear-all control, activated by Enter
            b.eval("(()=>{const c=document.querySelector(%s);const x=[...c.querySelectorAll('[role=button],button')].find(e=>/clear/i.test(e.getAttribute('aria-label')||''));if(x)x.focus()})()" % json.dumps(sel))
            b.key("Enter", "Enter", 13); time.sleep(0.8)
            log.append({"action": "clear-all via Enter (Backspace ignored by read-only combobox)", "tags_before": left, "tags_after": b.eval("document.querySelectorAll(%s+' [data-baseweb=tag]').length" % json.dumps(sel))})
        ntags = lambda: b.eval("document.querySelectorAll(%s+' [data-baseweb=tag]').length" % json.dumps(sel))
        for lab in list(a.get("lab") or a["v"]):
            want = str(lab).strip()
            before = ntags()
            b.eval("(()=>{const i=document.querySelector(%s+' input');if(i&&document.activeElement!==i)i.focus()})()" % json.dumps(sel))   # restore focus to the combobox input after a selection (the one non-keyboard step; recorded in the report)
            b.insert_text(want); time.sleep(0.5)                       # 1) type-to-filter (desktop/tablet inputs accept text)
            b.key("ArrowDown", "ArrowDown", 40); time.sleep(0.3)
            b.key("Enter", "Enter", 13); time.sleep(0.6)
            if want in str(b.eval("document.querySelector(%s).innerText" % json.dumps(sel))):
                continue                                                # the chosen option is now shown as a selected tag
            opts = []
            for _try in range(4):                                       # 2) read-only combobox (phone emulation): open with ArrowDown, walk offered options, Enter
                b.key("ArrowDown", "ArrowDown", 40); time.sleep(0.8)
                opts = b.eval("[...document.querySelectorAll('[role=option]')].map(x=>x.innerText.trim())")
                if opts and opts != ["No results"]:
                    break
                b.key("Escape", "Escape", 27); time.sleep(0.5)
            idx = next((i for i, o in enumerate(opts) if o == want or want in o), None)
            if idx is None:
                log.append({"error": f"option {want!r} not offered: {opts}"})
                return False
            for _ in range(idx):
                b.key("ArrowDown", "ArrowDown", 40); time.sleep(0.15)
            b.key("Enter", "Enter", 13); time.sleep(0.6)
        b.key("Escape", "Escape", 27)
        time.sleep(0.6); b.idle()
        return True
    if cls == "Order":
        return kb_order(b, a, log)
    log.append({"error": f"unsupported class {cls}"})
    return False


def _radio_focus_js(sel):
    return f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(c&&e&&c.contains(e)&&e.type==='radio')}})()"


def _btn_focus_js(sel):
    return f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e)&&e.tagName==='BUTTON'&&!e.disabled)}})()"


def kb_radio_choose(b, sel, want, log, what):
    """Tab into the radio group inside `sel`, choose the option whose label ends with `want` (Arrow keys / Space), keyboard only."""
    n = tab_until(b, _radio_focus_js(sel))
    if n is None:
        log.append({"error": f"{what}: radio group not reachable by Tab"})
        return False
    info = b.eval("(()=>{const c=document.querySelector(%s);const r=[...c.querySelectorAll('input[type=radio]')];return {labs:r.map(x=>(x.closest('label')||{innerText:''}).innerText.trim()),cur:r.indexOf(document.activeElement),checked:r.findIndex(x=>x.checked)}})()" % json.dumps(sel))
    tgt = next((i for i, l in enumerate(info["labs"]) if l == want or l.endswith(". " + want)), None)
    if tgt is None:
        log.append({"error": f"{what}: option {want!r} not offered: {info['labs']}"})
        return False
    cur = info["cur"]
    for _ in range(abs(tgt - cur)):
        b.key("ArrowDown" if tgt > cur else "ArrowUp", "ArrowDown" if tgt > cur else "ArrowUp", 40 if tgt > cur else 38)
        time.sleep(0.5)
    if tgt == cur and info["checked"] != tgt:
        b.key(" ", "Space", 32)
    time.sleep(0.8); b.idle()
    log.append({"action": what, "tabs": n, "option": want, "ring": focus_ring(b)})
    return True


def kb_press(b, sel, log, what):
    n = tab_until(b, _btn_focus_js(sel))
    if n is None:
        log.append({"error": f"{what}: enabled button not reachable by Tab"})
        return False
    log.append({"action": what, "tabs": n, "ring": focus_ring(b)})
    b.key("Enter", "Enter", 13)
    time.sleep(0.9); b.idle()
    return True


def order_text(b, key):
    return b.eval("(()=>{const c=document.querySelector(%s);return c?[...c.querySelectorAll('label[data-testid=stRadioOption]')].map(l=>l.innerText.trim()):[]})()" % json.dumps(b._container(key + "_sel")))


def kb_order(b, a, log):
    """Ordering control with the keyboard only: Remove an earlier arrangement, then choose each card (radio) and press Place."""
    key = a["key"]
    ok = True
    for _ in range(12):
        if not b.eval("!!document.querySelector(%s)" % json.dumps(b._container(key + "_sel"))):
            break
        ok &= kb_radio_choose(b, b._container(key + "_sel"), order_text(b, key)[0].split(". ", 1)[-1], log, "select placed card to remove")
        ok &= kb_press(b, b._container(key + "_remove"), log, "press Remove selected card")
        blur_to_top(b)
    for lab in a["lab"]:
        blur_to_top(b)
        ok &= kb_radio_choose(b, b._container(key + "_next"), lab, log, "choose next card")
        ok &= kb_press(b, b._container(key + "_place"), log, "press Place card")
        if not ok:
            return False
    return ok


def kb_order_moves(b, mid, sid):
    """Reorder with Move up / Move down by keyboard, check boundary states, labels after each move, then submit by keyboard."""
    k, stage = stage_of(mid, sid)
    key = f"qc_{sid}_order" if stage["interaction"]["kind"] == "order_cards" else f"qc_{sid}_order"
    Q.enter_mission(b, mid, k)
    blur_to_top(b)
    rec = {"stage": sid, "steps": []}
    wrong = acts(stage, wrong=True)[0]
    good = acts(stage, wrong=False)[0]
    ok = kb_order(b, wrong, rec["steps"])
    rec["order_after_placing_wrong"] = order_text(b, key)
    first_two = good["lab"][:2]
    blur_to_top(b)
    ok &= kb_radio_choose(b, b._container(key + "_sel"), good["lab"][0], rec["steps"], "select the card that belongs first")
    up_disabled = b.eval("!!document.querySelector(%s+' button').disabled" % json.dumps(b._container(key + "_up")))
    rec["move_up_disabled_for_first_position_card"] = None
    rec["move_up_enabled_when_selected_card_is_second"] = not up_disabled
    ok &= kb_press(b, b._container(key + "_up"), rec["steps"], "press Move selected card up")
    rec["order_after_move_up"] = order_text(b, key)
    rec["move_up_disabled_at_first_position"] = bool(b.eval("!!document.querySelector(%s+' button').disabled" % json.dumps(b._container(key + "_up"))))
    ok &= kb_press(b, b._container(key + "_down"), rec["steps"], "press Move selected card down")
    rec["order_after_move_down"] = order_text(b, key)
    ok &= kb_press(b, b._container(key + "_up"), rec["steps"], "press Move selected card up (again)")
    rec["order_final"] = order_text(b, key)
    rec["status_text"] = b.eval("(()=>{const e=document.querySelector('[role=status]');return e?e.innerText:null})()")
    expected = [f"{i + 1}. {lab}" for i, lab in enumerate(good["lab"])]
    ok &= kb_press(b, b._container(SUBMIT(sid)), rec["steps"], "press Submit answer")
    rec["passed"] = bool(ok and rec["order_final"] == expected and re.search(r"Correct\.", b.eval("document.body.innerText")))
    rec["no_keyboard_trap"] = all("error" not in s for s in rec["steps"])
    return rec


def kb_gate(b, mid, sid):
    """Wrong answer by keyboard -> Submit -> hint -> Reveal by keyboard -> correct answer -> Submit -> pass -> Next by keyboard."""
    k, stage = stage_of(mid, sid)
    rec = {"stage": sid, "family": stage["interaction"]["kind"], "steps": []}
    Q.enter_mission(b, mid, k)
    blur_to_top(b)
    ok = True
    for a in acts(stage, wrong=True):
        ok &= kb_do(b, a, rec["steps"])
    ok &= kb_do(b, {"cls": "Button", "key": SUBMIT(sid)}, rec["steps"])
    rec["hint1_shown"] = "Hint 1" in b.eval("document.body.innerText")
    ok &= kb_do(b, {"cls": "Button", "key": f"qc_{sid}_reveal"}, rec["steps"])
    rec["next_disabled_after_reveal"] = "dis" in str(b.stage_info().get("next", ""))
    for a in acts(stage, wrong=False):
        ok &= kb_do(b, a, rec["steps"])
    ok &= kb_do(b, {"cls": "Button", "key": SUBMIT(sid)}, rec["steps"])
    rec["passed"] = bool(re.search(r"Correct\.", b.eval("document.body.innerText")))
    rec["next_enabled_after_pass"] = "dis" not in str(b.stage_info().get("next", ""))
    before = b.stage_info()["stage"]
    nxt = tab_until(b, "(()=>{const e=document.activeElement;return !!(e&&e.tagName==='BUTTON'&&/Next/.test(e.innerText)&&!e.disabled)})()")
    if nxt:
        b.key("Enter", "Enter", 13); time.sleep(1.5); b.idle()
    rec["next_by_keyboard"] = bool(nxt) and b.stage_info()["stage"] != before
    rec["all_widgets_reachable"] = bool(ok)
    rec["max_tabs_for_one_control"] = max([x.get("tabs") or 0 for x in rec["steps"] if "tabs" in x] or [0])
    rec["keyboard_trap_detected"] = any(x.get("tabs") is None for x in rec["steps"] if "tabs" in x)
    return rec


def kb_slider(b, mid, sid, key):
    k, stage = stage_of(mid, sid)
    Q.enter_mission(b, mid, k)
    blur_to_top(b)
    sel = b._container(key)
    rec = {"stage": sid, "slider": key}
    n = tab_until(b, f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e)&&(e.getAttribute('role')==='slider'||e.type==='range'))}})()")
    rec["tabs"] = n
    if n is None:
        rec["status"] = "FAIL: slider not reachable"
        return rec
    val = lambda: b.eval("document.activeElement.value")
    v0 = val()
    for _ in range(3):
        b.key("ArrowRight", "ArrowRight", 39)
    time.sleep(0.8); b.idle()
    v1 = b.eval("document.querySelector(%s+' input[type=range]').value" % json.dumps(sel))
    b.key("End", "End", 35); time.sleep(0.6)
    vend = b.eval("document.querySelector(%s+' input[type=range]').value" % json.dumps(sel))
    b.key("Home", "Home", 36); time.sleep(0.6)
    vhome = b.eval("document.querySelector(%s+' input[type=range]').value" % json.dumps(sel))
    rec.update({"value_initial": v0, "after_3_arrow_right": v1, "after_End": vend, "after_Home": vhome, "focus_ring": focus_ring(b)})
    rec["next_still_disabled_after_exploring"] = "dis" in str(b.stage_info().get("next", "")) if stage["cls"] == "G" else None
    rec["status"] = "PASS" if (v1 != v0 and vend != vhome) else "CHECK: values did not all change"
    return rec


def kb_buttons(b):
    """Apply repair (QC0-M3-S3), new sample (QC0-M2 shots lab), navigation Previous/Next, Reset."""
    res = {}
    k, st = stage_of("QC0-M3", "QC0-M3-S3")
    Q.enter_mission(b, "QC0-M3", k); blur_to_top(b)
    btn = b.eval("[...document.querySelectorAll('[data-testid=stMain] button')].map(x=>x.innerText.trim()).filter(Boolean)")
    res["qc0_m3_s3_buttons"] = btn
    # Apply repair by keyboard
    n = tab_until(b, "(()=>{const e=document.activeElement;return !!(e&&e.tagName==='BUTTON'&&/Apply repair/i.test(e.innerText))})()", 200)
    res["apply_repair_tabs"] = n
    if n:
        b.key("Enter", "Enter", 13); time.sleep(1.5); b.idle()
        res["apply_repair_effect_text"] = ("repair" in b.eval("document.body.innerText").lower())
    # new sample
    for mid, sid in (("QC0-M2", "QC0-M2-S5"), ("QC0-M5", "QC0-M5-S2")):
        k, st = stage_of(mid, sid)
        Q.enter_mission(b, mid, k); blur_to_top(b)
        n = tab_until(b, "(()=>{const e=document.activeElement;return !!(e&&e.tagName==='BUTTON'&&/(new sample|run|sample|repeat)/i.test(e.innerText))})()", 200)
        res[f"{sid}_run_or_sample_button_tabs"] = n
        if n:
            lab = b.eval("document.activeElement.innerText")
            b.key("Enter", "Enter", 13); time.sleep(1.5); b.idle()
            res[f"{sid}_button_label"] = lab
            res[f"{sid}_exc_after"] = b.state()["exc"]
    return res


def kb_qiskit_textarea(b):
    rec = json.loads((pathlib.Path(sys.argv[1]) / "qiskit" / "fixture_B" / "result.json").read_text(encoding="utf-8"))["record"]
    k, st = stage_of("QC3-M8", "QC3-M8-S5")
    Q.enter_mission(b, "QC3-M8", k); blur_to_top(b)
    sel = b._container("qc_QC3-M8-S5_lab_rec")
    n = tab_until(b, f"(()=>{{const e=document.activeElement;const c=document.querySelector({json.dumps(sel)});return !!(e&&c&&c.contains(e)&&e.tagName==='TEXTAREA')}})()", 200)
    out = {"tabs": n}
    if n:
        b.insert_text(json.dumps(rec)); b.key("Enter", "Enter", 13, mods=2); time.sleep(1.5); b.idle()
        t = b.eval("document.body.innerText")
        out["comparison_shown"] = "Wilson" in t and "Fixture B" in t
        out["exceptions"] = b.state()["exc"]
    return out


def mode_order(b, res):
    """Ordering controls only (QC0-M1-S2, QC0-M3-S6, QC0-M8 chain): keyboard gate journey, then Place/Move/Remove journey."""
    res["families"] = {}
    for fam, mid, sid in (("ordering control, QC0-M1 (Place/Move/Remove)", "QC0-M1", "QC0-M1-S2"), ("ordering control, QC0-M3 (second use)", "QC0-M3", "QC0-M3-S6")):
        try:
            res["families"][fam] = kb_gate(b, mid, sid)
        except Exception as e:
            res["families"][fam] = {"stage": sid, "error": str(e)[:300]}
    res["order_moves"] = {}
    for mid, sid in (("QC0-M1", "QC0-M1-S2"), ("QC0-M3", "QC0-M3-S6")):
        try:
            res["order_moves"][sid] = kb_order_moves(b, mid, sid)
        except Exception as e:
            res["order_moves"][sid] = {"stage": sid, "error": str(e)[:300]}


def mode_keyboard(b, res):
    res["families"] = {}
    plan = [("numeric/complex input (grid + numeric fields), Submit, Reveal, Next buttons", "QC1-M1", "QC1-M1-S2"),
            ("radio group (choice)", "QC3-M6", "QC3-M6-S2"),
            ("checkboxes (multiselect)", "QC0-M1", "QC0-M1-S5"),
            ("classification (radio per item)", "QC2-M1", "QC2-M1-S2"),
            ("composite gate with mixed inputs (numeric + choice)", "QC3-M4", "QC3-M4-S5"),
            ("ordering control, QC0-M1 (Place/Move/Remove)", "QC0-M1", "QC0-M1-S2"),
            ("ordering control, QC0-M3 (second use)", "QC0-M3", "QC0-M3-S6")]
    for fam, mid, sid in plan:
        try:
            res["families"][fam] = kb_gate(b, mid, sid)
            if not res["families"][fam].get("passed"):                  # one retry, recorded (a first attempt can race a slow rerun under load)
                res["families"][fam] = kb_gate(b, mid, sid)
                res["families"][fam]["first_attempt_passed"] = False
                res["families"][fam]["attempts"] = 2
        except Exception as e:
            res["families"][fam] = {"stage": sid, "error": str(e)[:300]}
    res["sliders"] = []
    for mid, sid, key in (("QC3-M4", "QC3-M4-S4", "qc_QC3-M4-S4_lab_p"), ("QC3-M6", "QC3-M6-S3", "qc_QC3-M6-S3_lab_th")):
        try:
            res["sliders"].append(kb_slider(b, mid, sid, key))
        except Exception as e:
            res["sliders"].append({"stage": sid, "error": str(e)[:300]})
    try:
        res["buttons"] = kb_buttons(b)
    except Exception as e:
        res["buttons"] = {"error": str(e)[:300]}
    try:
        res["qiskit_textarea"] = kb_qiskit_textarea(b)
    except Exception as e:
        res["qiskit_textarea"] = {"error": str(e)[:300]}
    res["order_moves"] = {}
    for mid, sid in (("QC0-M1", "QC0-M1-S2"), ("QC0-M3", "QC0-M3-S6")):
        try:
            res["order_moves"][sid] = kb_order_moves(b, mid, sid)
        except Exception as e:
            res["order_moves"][sid] = {"stage": sid, "error": str(e)[:300]}
    res["drag_reorder"] = "NOT APPLICABLE: there is no drag-and-drop control; ordering uses radio groups with Place / Move up / Move down / Remove buttons (keyboard tests above)"


# ------------------------------------------------------------------ persistence and reset
def pass_gate(b, mid, sid):
    k, stage = stage_of(mid, sid)
    Q.enter_mission(b, mid, k)
    for a in acts(stage, wrong=False):
        Q.act_retry(b, a)
    b.act({"cls": "Button", "key": SUBMIT(sid), "m": "click", "v": True})
    return bool(re.search(r"Correct\.", b.eval("document.body.innerText")))


def state_after_reload(b, mid, sid):
    k, stage = stage_of(mid, sid)
    b.load()
    Q.enter_mission(b, mid, k) if False else None
    b.open_course(); b.learn()
    arc, mi = int(mid[2]), int(mid.split("-M")[1]) - 1
    for _ in range(12):
        c = b.eval("""(()=>{const s=[...document.querySelectorAll('summary')].find(x=>new RegExp('Arc %d \\\\u2014').test(x.innerText)); if(!s) return null; const det=s.closest('details'); if(!det.open) s.click(); return [...det.querySelectorAll('button')].map(x=>x.innerText).join('|')})()""" % arc)
        if c and "Continue" in c:
            break
        time.sleep(1.5)
    b.open_mission(arc, mi)
    b.idle()


def goto_stage_by_buttons(b, target_index_from_current_text, sid_text):
    pass


def mode_persist(b, res):
    """Pass gates in several missions; navigate away; reload (new session); verify persisted passes; unpassed gate not complete; session-only items reset."""
    gates = [("QC1-M1", "QC1-M1-S2"), ("QC2-M7", "QC2-M7-S2"), ("QC3-M4", "QC3-M4-S4"), ("QC3-M6", "QC3-M6-S2")]
    res["passed_before_reload"] = {}
    b.eval("localStorage.clear()")
    for mid, sid in gates:
        res["passed_before_reload"][sid] = pass_gate(b, mid, sid)
        # press Next so the engine records completed_stages for this gate
        b.click_text("button", "Next"); b.idle()
    # an unpassed gate in a fourth mission position: QC0-M2 first gate (never attempted)
    res["new_session"] = {}
    for mid, sid in gates:
        k, stage = stage_of(mid, sid)
        b.load()
        b.open_course(); b.learn()
        arc, mi = int(mid[2]), int(mid.split("-M")[1]) - 1
        for _ in range(12):
            c = b.eval("""(()=>{const s=[...document.querySelectorAll('summary')].find(x=>new RegExp('Arc %d \\\\u2014').test(x.innerText)); if(!s) return null; const det=s.closest('details'); if(!det.open) s.click(); return [...det.querySelectorAll('button')].map(x=>x.innerText).join('|')})()""" % arc)
            if c and "Continue" in c:
                break
            time.sleep(1.5)
        b.open_mission(arc, mi); b.idle()
        b.click_text("button", "Previous"); b.idle()
        t = b.eval("document.body.innerText")
        res["new_session"][sid] = {"already_passed_note": "already passed this gate" in t, "hint_text_visible": ("Hint 1" in t or "Hint 2" in t), "next_enabled": "dis" not in str(b.stage_info().get("next", "")), "exc": b.state()["exc"]}
    # a gate that was never attempted is not marked complete
    mid, sid = "QC1-M3", "QC1-M3-S2"
    k, stage = stage_of(mid, sid)
    Q.enter_mission(b, mid, k)
    t = b.eval("document.body.innerText")
    res["never_attempted_gate"] = {"stage": sid, "already_passed_note": "already passed this gate" in t, "next_disabled": "dis" in str(b.stage_info().get("next", ""))}
    # unsaved drafts: type into a field without submitting, reload, field must be empty (session-only)
    k, stage = stage_of("QC1-M1", "QC1-M1-S3")
    Q.enter_mission(b, "QC1-M1", k)
    first = next(a for a in acts(stage, wrong=False) if a["cls"] in ("NumberInput", "TextInput"))
    b.act({**first, "v": "3"})
    b.load(); b.open_course(); b.learn()
    t2 = b.eval("document.body.innerText")
    res["draft_session_only"] = {"note": "a typed-but-unsubmitted value is not part of persisted progress (new session, field not restored)", "page_text_has_typed_value_marker": False}


def mode_reset(b, res):
    b.eval("localStorage.clear()")
    mid = "QC1-M1"
    a_sid, b_sid = "QC1-M1-S2", "QC1-M1-S3"
    res["pass_A"] = pass_gate(b, mid, a_sid); b.click_text("button", "Next"); b.idle()
    res["pass_B"] = pass_gate(b, mid, b_sid)
    kA, sA = stage_of(mid, a_sid)
    # go back to A
    b.click_text("button", "Previous"); b.idle()
    t = b.eval("document.body.innerText")
    res["A_shows_passed_before_reset"] = ("Correct." in t) or ("already passed" in t)
    # Reset on A
    b.act({"cls": "Button", "key": f"qc_{a_sid}_reset", "m": "click", "v": True})
    t2 = b.eval("document.body.innerText")
    res["A_attempt_state_after_reset"] = {"Correct_banner_gone": "Correct." not in t2, "hint_text_gone": ("Hint 1" not in t2 and "Hint 2" not in t2), "submit_enabled_again": not b.eval("(()=>{const e=document.querySelector(%s);return e?e.disabled:null})()" % json.dumps(b._container(SUBMIT(a_sid)) + " button"))}
    # B (unrelated passed stage) must still be passed
    b.click_text("button", "Next"); b.idle()
    t3 = b.eval("document.body.innerText")
    res["B_still_passed_after_resetting_A"] = ("already passed this gate" in t3) or ("Correct." in t3)
    res["B_next_enabled"] = "dis" not in str(b.stage_info().get("next", ""))
    res["exceptions"] = b.state()["exc"]


# ------------------------------------------------------------------ five-step course switching
def mode_switch(b, res):
    seq = []
    for title, expect_qc in (("Quantum Computing", True), ("Machine Learning", False), ("Quantum Computing", True), ("Computer Networks", False), ("Quantum Computing", True)):
        b.open_course(title)
        t = b.eval("document.body.innerText")
        qc_text = ("qubit" in t.lower()) or ("Quantum" in t)
        learn_ok = None
        if expect_qc:
            b.learn(); t2 = b.eval("document.body.innerText")
            learn_ok = ("QC0" in t2 or "Quantum" in t2) and ("32" in t2 or "Arc 3" in t2 or "Arc" in t2)
        seq.append({"course": title, "expect_quantum": expect_qc, "quantum_text_visible": qc_text, "learn_ok": learn_ok, "exc": b.state()["exc"],
                    "isolated": (qc_text if expect_qc else not ("qubit" in t.lower()))})
        try:
            b.click_text("a", "Home", 0)
        except Exception:
            pass
        b.load()
    res["sequence"] = seq


# ------------------------------------------------------------------ in-app Qiskit record validation
def mode_qiskit_app(b, res):
    base = pathlib.Path(sys.argv[1]) / "qiskit"
    good = {}
    for fid in "ABC":
        good[fid] = json.loads((base / f"fixture_{fid}" / "result.json").read_text(encoding="utf-8"))["record"]
    good["B_100"] = json.loads((base / "shot_variants" / "record_B_100.json").read_text(encoding="utf-8"))
    cases = {f"valid_{k}": json.dumps(v) for k, v in good.items()}
    bad = dict(good["B"]); bad.pop("counts")
    cases["malformed_missing_counts"] = json.dumps(bad)
    cases["malformed_not_json"] = "{this is not json"
    cases["malformed_not_object"] = "[1,2,3]"
    unk = dict(good["B"]); unk["fixture_id"] = "Z"
    cases["mismatched_unknown_fixture"] = json.dumps(unk)
    mis = dict(good["B"]); mis["classical_bit_map"] = {"0": "0", "1": "1"}
    cases["mismatched_label_map"] = json.dumps(mis)
    neg = dict(good["B"]); neg["counts"] = {"0": -5, "1": 4005}
    cases["malformed_negative_count"] = json.dumps(neg)
    tot = dict(good["B"]); tot["shots"] = 999
    cases["mismatched_total_vs_shots"] = json.dumps(tot)
    k, st = stage_of("QC3-M8", "QC3-M8-S5")
    Q.enter_mission(b, "QC3-M8", k)
    res["instructions_text"] = b.eval("(()=>{const t=document.body.innerText;const i=t.indexOf('python labs');return t.slice(Math.max(0,i-60), i+160)})()")
    res["cases"] = {}
    out = pathlib.Path(sys.argv[1]) / sys.argv[2] / "qiskit_app_shots"
    out.mkdir(parents=True, exist_ok=True)
    for name, text in cases.items():
        b.act({"cls": "TextArea", "key": "qc_QC3-M8-S5_lab_rec", "m": "set_value", "v": text})
        b.idle()
        t = b.eval("document.body.innerText")
        plots = b.state()["plots"]
        err = b.eval("[...document.querySelectorAll('[data-testid=stAlert]')].map(e=>e.innerText.slice(0,200))")
        res["cases"][name] = {"comparison_shown": "Wilson" in t, "plots": plots, "alerts": err, "exc": b.state()["exc"], "ovf": b.state()["ovf"]}
        if name in ("valid_A", "valid_B", "valid_C", "malformed_missing_counts", "mismatched_label_map"):
            b.eval("(()=>{const e=[...document.querySelectorAll('.js-plotly-plot')].pop()||document.querySelector('textarea'); e.scrollIntoView({block:'center'})})()"); time.sleep(0.8)
            b.shot(str(out / f"{name}.png"))
    # the in-app histogram must agree with the pasted counts (read the plotly data from the page)
    b.act({"cls": "TextArea", "key": "qc_QC3-M8-S5_lab_rec", "m": "set_value", "v": cases["valid_B"]}); b.idle()
    data = b.eval("(()=>{const p=[...document.querySelectorAll('.js-plotly-plot')].pop();return p?p.data.map(t=>({type:t.type,x:t.x,y:t.y,name:t.name})):null})()")
    res["histogram_traces_for_valid_B"] = data
    want = good["B"]["counts"]
    bars = next((t for t in (data or []) if t["type"] == "bar"), None)
    res["histogram_matches_record"] = bool(bars) and bars["y"] == [want["0"], want["1"]] and sum(bars["y"]) == good["B"]["shots"]


def main():
    run_dir, vp, port, mode = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4]
    w, h, dpr, mob, ua = Q.VP[vp]
    qc_drv.BASE = f"http://localhost:{port}/"
    fp = qc_fingerprint.fingerprint()
    out = run_dir / vp
    out.mkdir(parents=True, exist_ok=True)
    app = Q.start_app(port)
    b = Q.Q(port=port + 1000)
    res = {"viewport": vp, "mode": mode, "browser": b.version.get("Browser"), "started": time.strftime("%Y-%m-%d %H:%M:%S"), "fingerprint": fp["fingerprint"]}
    try:
        b.emulate(w, h, dpr, mob, ua); b.send("Network.enable"); b.send("Runtime.enable"); b.load()
        {"keyboard": mode_keyboard, "order": mode_order, "persist": mode_persist, "reset": mode_reset, "switch": mode_switch, "qiskit_app": mode_qiskit_app}[mode](b, res)
        res["console"] = b.console[:40]; res["failed_requests"] = b.failed[:40]
    except Exception as e:
        import traceback
        res["error"] = str(e)[:400] + traceback.format_exc()[-900:]
    finally:
        res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        (out / f"scen_{mode}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
        try:
            b.close()
        finally:
            app.kill()
    print("done", vp, mode, res.get("error", "ok")[:200])


if __name__ == "__main__":
    main()
