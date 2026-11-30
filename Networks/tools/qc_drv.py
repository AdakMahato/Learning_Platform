import re, time, json, pathlib
from qc_cdp import Browser, MOBILE_UA

BASE = "http://localhost:8519/"
EVID = pathlib.Path(r"D:\Streamlit\Networks\docs\course_design\quantum_computing\implementation\batch1\browser_evidence")

JS_HELPERS = r"""
window.sleep=ms=>new Promise(r=>setTimeout(r,ms));
window.waitFor=async(fn,ms=20000)=>{const t=Date.now();while(Date.now()-t<ms){let v=false;try{v=fn()}catch(e){};if(v)return true;await sleep(250);}return false};
window.idle=async(ms=30000)=>{await sleep(250);await waitFor(()=>document.querySelector('[data-testid="stApp"]')?.getAttribute('data-test-script-state')!=='running',ms);await sleep(250);};
window.ckey=k=>'st-key-'+k.replace(/[^A-Za-z0-9_-]/g,'-');
window.box=(sel,i=0)=>{const e=[...document.querySelectorAll(sel)][i];if(!e)return null;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height/2,w:r.width,h:r.height}};
"""


def sanitize(k):
    return re.sub(r"[^A-Za-z0-9_-]", "-", k)


class Drv(Browser):
    def setup(self):
        self.eval(JS_HELPERS)

    def idle(self, ms=30000):
        self.eval(f"idle({ms})", timeout=ms // 1000 + 10)

    def load(self, url=None):
        self.goto(url or BASE, wait=1.0)
        self.eval(JS_HELPERS)
        self.eval("waitFor(()=>document.querySelector('[data-testid=\"stApp\"]'),20000)")
        self.idle()

    def click_xy(self, bx):
        self.mouse_click(bx["x"], bx["y"])

    def click_js(self, sel, i=0):
        self.eval(f"waitFor(()=>!!document.querySelector({json.dumps(sel)}),20000)", timeout=30)   # a stage may still be rendering after a rerun
        bx = self.eval(f"box({json.dumps(sel)},{i})")
        if not bx:
            raise RuntimeError("no element " + sel)
        self.click_xy(bx)
        return bx

    def click_text(self, tag_sel, pattern, idx=0, exact=False):
        js = f"""(()=>{{const els=[...document.querySelectorAll({json.dumps(tag_sel)})].filter(e=>{('e.innerText.trim()===' + json.dumps(pattern)) if exact else ('new RegExp(' + json.dumps(pattern) + ').test(e.innerText||"")')});const e=els[{idx}];if(!e)return null;e.scrollIntoView({{block:'center'}});const r=e.getBoundingClientRect();return {{x:r.left+r.width/2,y:r.top+r.height/2,n:els.length}}}})()"""
        bx = self.eval(js)
        if not bx:
            return None
        self.click_xy(bx)
        return bx

    def text(self):
        return self.eval("document.body.innerText")

    # --- navigation in the real UI
    def open_course(self, idx=0):
        self.load()
        self.eval("waitFor(()=>[...document.querySelectorAll('button')].filter(b=>/Start Learning/.test(b.innerText)).length>=6,40000)", timeout=60)
        self.click_text("button", "Start Learning", idx)
        self.eval("waitFor(()=>document.querySelector('[data-testid=\"stSidebar\"]')&&/Home/.test(document.body.innerText),20000)")
        self.idle()

    def learn(self):
        if self.eval("(()=>{const a=document.querySelector('[data-testid=stSidebar] a[href*=missions]');return !a||a.getBoundingClientRect().right<=0})()"):
            self.click_js('[data-testid=stExpandSidebarButton]')   # narrow viewport: the sidebar starts collapsed
            time.sleep(1.0)
        self.click_js('[data-testid=stSidebar] a[href*="missions"]')
        self.eval("waitFor(()=>document.querySelectorAll('summary').length>=17,60000)", timeout=80)
        self.idle()

    def open_mission(self, arc, idx):
        self.eval(f"""(async()=>{{const s=[...document.querySelectorAll('summary')].find(x=>new RegExp('Arc {arc} —').test(x.innerText)); const det=s.closest('details'); if(!det.open) s.click(); await sleep(1200);}})()""")
        bx = self.eval(f"""(()=>{{const s=[...document.querySelectorAll('summary')].find(x=>new RegExp('Arc {arc} —').test(x.innerText)); const det=s.closest('details'); const bs=[...det.querySelectorAll('button')].filter(x=>/Start|Continue|Review/.test(x.innerText)); const e=bs[{idx}]; e.scrollIntoView({{block:'center'}}); const r=e.getBoundingClientRect(); return {{x:r.left+r.width/2,y:r.top+r.height/2}}}})()""")
        self.click_xy(bx)
        self.eval("waitFor(()=>/Stage \\d+ of \\d+/.test(document.body.innerText),30000)", timeout=45)
        self.idle()

    def back_to_learn(self):
        self.click_text("button", "Back to Learn")
        self.eval("waitFor(()=>document.querySelectorAll('summary').length>=17,60000)", timeout=80)
        self.idle()

    def stage_info(self):
        return self.eval("""(()=>{const t=document.body.innerText;const nx=[...document.querySelectorAll('button')].find(b=>/Next/.test(b.innerText));return {stage:(t.match(/Stage \\d+ of \\d+/)||[''])[0],next:nx?(nx.disabled?'disabled':'enabled'):'none',exc:/Traceback|could not be drawn|Unknown Arc/.test(t)||!!document.querySelector('[data-testid="stException"]'),ovfX:document.scrollingElement.scrollWidth>innerWidth+1}})()""")

    # --- widget actions by key
    def _container(self, key):
        return "." + sanitize("st-key-" + key)

    def act(self, a):
        cls, key, m, v = a["cls"], a["key"], a["m"], a["v"]
        sel = self._container(key)
        self.eval(f"waitFor(()=>document.querySelector({json.dumps(sel)}),15000)")
        if not self.eval(f"!!document.querySelector({json.dumps(sel)})"):
            raise RuntimeError(f"widget {key} not found")
        if cls == "Button" and key.endswith("_next"):
            before = self.eval("(document.body.innerText.match(/Stage \d+ of \d+/)||[''])[0]")
            for _t in range(4):
                self.click_js(sel + " button")
                ok = self.eval(f"waitFor(()=>((document.body.innerText.match(/Stage \d+ of \d+/)||[''])[0])!=={json.dumps(before)},6000)", timeout=15)
                if ok:
                    break
        elif cls == "Button":
            self.click_js(sel + " button")
        elif cls == "Radio":
            self.click_js_label(sel, str(a.get("lab") or v))
        elif cls == "Checkbox" or cls == "Toggle":
            cur = self.eval(f"(()=>{{const i=document.querySelector({json.dumps(sel)}+' input[type=checkbox]');return i?i.checked:null}})()")
            if cur is None or bool(cur) != bool(v):
                self.eval(f"(()=>{{const i=document.querySelector({json.dumps(sel)}+' input[type=checkbox]');i.scrollIntoView({{block:'center'}});i.focus()}})()")
                self.key(" ", "Space", 32)
                time.sleep(0.4)
        elif cls in ("NumberInput", "TextInput", "TextArea"):
            self.click_js(sel + (" textarea" if cls == "TextArea" else " input"))
            self.key("a", "KeyA", 65, mods=2)
            self.key("Backspace", "Backspace", 8)
            txt = ("%.10g" % v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)
            self.insert_text(txt)
            self.key("Enter", "Enter", 13) if cls != "TextArea" else self.key("Enter", "Enter", 13, mods=2)
        elif cls == "Selectbox":
            self.pick(sel, [a.get("lab") or v])
        elif cls == "Multiselect":
            self.pick(sel, list(a.get("lab") or v), multi=True)
        elif cls == "Order":
            self.order(key, list(a.get("lab") or v))
        elif cls in ("Slider", "SelectSlider"):
            self.slide(sel, a["idx"] if (cls == "SelectSlider" and a.get("idx") is not None) else v)
        else:
            raise RuntimeError("unhandled " + cls)
        self.idle()

    def order(self, key, labels):
        """Ordering control by pointer: Remove any earlier arrangement (select first placed card, press Remove), then for each label choose it in the next-card group and press Place."""
        sel_c, nxt_c = self._container(key + "_sel"), self._container(key + "_next")
        for _ in range(12):
            if not self.eval(f"!!document.querySelector({json.dumps(sel_c)})"):
                break
            self.click_js(sel_c + " label[data-testid=stRadioOption]")
            time.sleep(0.6); self.idle()
            self.click_js(self._container(key + "_remove") + " button")
            time.sleep(0.6); self.idle()
        for lab in labels:
            self.eval(f"waitFor(()=>document.querySelector({json.dumps(nxt_c)}),10000)")
            self.click_js_label(nxt_c, lab)
            time.sleep(0.5); self.idle()
            self.click_js(self._container(key + "_place") + " button")
            time.sleep(0.5); self.idle()

    def click_js_label(self, sel, text):
        js = f"""(()=>{{const c=document.querySelector({json.dumps(sel)});const L=[...c.querySelectorAll('label[data-testid=stRadioOption]')].filter(l=>(l.innerText||'').replace(/\\s+/g,' ').trim()===({json.dumps(text)}).replace(/\\s+/g,' ').trim());const e=L[0]||[...c.querySelectorAll('label[data-testid=stRadioOption]')].find(l=>(l.innerText||'').replace(/\\s+/g,' ').includes(({json.dumps(text)}).replace(/\\s+/g,' ').trim().slice(0,40)));if(!e)return null;e.scrollIntoView({{block:'center'}});const r=e.getBoundingClientRect();return {{x:r.left+Math.min(20,r.width/2),y:r.top+r.height/2}}}})()"""
        bx = self.eval(js)
        if not bx:
            raise RuntimeError(f"radio option not found: {text[:50]}")
        self.click_xy(bx)

    def pick(self, sel, values, multi=False):
        """Selectbox / multiselect: clear (multi), then for each value open the list, type the value to filter it (lists are virtualised and scroll), click the exactly matching option."""
        q = json.dumps(sel)
        if multi:
            cl = self.eval(f"(()=>{{const c=document.querySelector({q});const e=[...c.querySelectorAll('[aria-label],[title]')].find(x=>/clear/i.test((x.getAttribute('aria-label')||'')+(x.getAttribute('title')||'')));if(!e)return null;e.scrollIntoView({{block:'center'}});const r=e.getBoundingClientRect();return {{x:r.left+r.width/2,y:r.top+r.height/2}}}})()")
            if cl:
                self.click_xy(cl)
                time.sleep(0.5)
        want = lambda t: re.sub(r"\s+", " ", str(t)).strip()
        for val in values:
            ok = False
            for attempt in range(3):
                self.eval("waitFor(()=>document.querySelectorAll('[role=option]').length===0,3000)")
                if not self.eval("document.querySelectorAll('[role=option]').length>0"):
                    self.click_js(sel + ' input[role=combobox]')   # a list left open after a pick must not be toggled shut
                time.sleep(0.4)
                if not self.eval(f"!!document.querySelector({json.dumps(sel + ' input[role=combobox]')}).readOnly"):
                    if not multi:
                        self.key("a", "KeyA", 65, mods=2); self.key("Backspace", "Backspace", 8)     # (not for a multiselect: Backspace would drop its last chip) a selectbox keeps its current value as input text: clear it before filtering
                    self.insert_text(want(val))   # touch viewports make the combobox read-only: pick from the unfiltered list instead
                time.sleep(0.6)
                js = f"""(()=>{{const t={json.dumps(want(val))};const lis=[...document.querySelectorAll('[role=option]')];const n=s=>(s||'').replace(/\\s+/g,' ').trim();const e=lis.find(l=>n(l.innerText)===t)||lis.find(l=>n(l.innerText).startsWith(t));if(!e)return null;e.scrollIntoView({{block:'nearest'}});const r=e.getBoundingClientRect();return {{x:r.left+r.width/2,y:r.top+r.height/2}}}})()"""
                bx = self.eval(js)
                import os
                if os.environ.get('PICKDBG'): print('DBG', val, attempt, bx, self.eval("[document.querySelectorAll('[role=option]').length, document.activeElement.tagName, document.querySelector(%s).getAttribute('aria-expanded')]" % json.dumps(sel+' input[role=combobox]')))
                if bx:
                    self.click_xy(bx)
                    time.sleep(1.2)   # let the popover finish closing before the next value reopens it
                    if not multi:
                        ok = True
                        break
                    txt = self.eval(f"document.querySelector({q}).innerText.replace(/\\s+/g,' ')")
                    if want(val) in txt:
                        ok = True
                        break
                else:
                    self.key("Escape", "Escape", 27)
                    time.sleep(0.3)
            if not ok:
                av = self.eval("[...document.querySelectorAll('[role=option]')].map(l=>l.innerText.replace(/\\s+/g,' ').trim()).slice(0,8)")
                raise RuntimeError(f"option not selectable: {want(val)[:50]} among {av}")
        if multi:
            self.key("Escape", "Escape", 27)
            txt = self.eval(f"document.querySelector({q}).innerText.replace(/\\s+/g,' ')")
            missing = [str(v) for v in values if want(v) not in txt]
            if missing:
                raise RuntimeError(f"multiselect lacks {missing}; shows: {txt[:160]}")

    def slide(self, sel, target, options=None):
        """Real pointer + keyboard on the native <input type=range>: click at the proportional x, then correct with ArrowLeft/ArrowRight until the value matches."""
        if isinstance(target, (list, tuple)):
            q = json.dumps(sel + " input[type=range]")
            for i, tv in enumerate(target):
                self.eval(f"(()=>{{const e=[...document.querySelectorAll({q})][{i}];e.scrollIntoView({{block:'center'}});e.focus();}})()")
                self.key("Home", "Home", 36)
                time.sleep(0.2)
                step = self.eval(f"+[...document.querySelectorAll({q})][{i}].step||1")
                mn = self.eval(f"+[...document.querySelectorAll({q})][{i}].min")
                for _ in range(int(round((float(tv) - mn) / step))):
                    self.key("ArrowRight", "ArrowRight", 39)
                time.sleep(0.2)
            return
        if options is not None:
            vals = [str(o) for o in options]
            tv = float(vals.index(str(target))) if str(target) in vals else float(target)
        else:
            tv = float(target)
        q = json.dumps(sel + " input[type=range]")
        info = self.eval(f"""(()=>{{const e=document.querySelector({q});if(!e)return null;e.scrollIntoView({{block:'center'}});const tr=(e.closest('[role=group]')||e.parentElement).firstElementChild;const r=tr.getBoundingClientRect();return {{x:r.left,y:r.top+r.height/2,w:r.width,min:+e.min,max:+e.max,step:+e.step||1,v:+e.value}}}})()""")
        if not info:
            raise RuntimeError("slider not found " + sel)
        if abs(info["v"] - tv) < 1e-9:
            return
        frac = (tv - info["min"]) / ((info["max"] - info["min"]) or 1)
        self.mouse_click(info["x"] + 8 + frac * (info["w"] - 16), info["y"])
        time.sleep(0.3)
        if tv >= info['max']:
            self.key('End', 'End', 35)
        elif tv <= info['min']:
            self.key('Home', 'Home', 36)
        time.sleep(0.2)
        for _ in range(80):
            cur = self.eval(f"+document.querySelector({q}).value")
            if abs(cur - tv) < info["step"] / 2:
                break
            code, vk = ("ArrowRight", 39) if cur < tv else ("ArrowLeft", 37)
            self.key(code, code, vk)
            time.sleep(0.12)


def _reload_and_back(self):
    """A real page reload (new Streamlit session, course context lost): reopen the course and the Learn page."""
    self.send("Page.reload")
    time.sleep(1.5)
    self.load(self.eval("location.href").split("?")[0].rsplit("/", 1)[0] + "/")
    self.open_course()
    self.learn()


Drv.back_to_learn_if_needed = _reload_and_back
