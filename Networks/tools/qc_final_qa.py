"""Final browser QA harness (UCS619 Batch 1). Real Streamlit app, real Chrome over CDP, genuine device emulation.

    python tools/qc_final_qa.py RUN_DIR VIEWPORT PORT MODE [MISSION,...]

MODE render : every stage + completion screen of the missions; full-stage tall capture split into tiles (full resolution, DPR kept), DOM checks, axe (desktop)
     MODE nav    : mission/stage navigation, direct links, reload, back/forward
Results: RUN_DIR/<viewport>/<mode>.json ; images RUN_DIR/<viewport>/screens/<mission>_<stage>_t<n>.png
Every result file carries the source fingerprint (tools/qc_fingerprint.py)."""
import base64
import json
import os
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import qc_browser_qa as Q  # noqa: E402
import qc_drv  # noqa: E402
import qc_fingerprint  # noqa: E402
from components.quantum_computing import qc_content  # noqa: E402

TILE = {"desktop": 2400, "tablet": 2400, "phone": 2000}            # css px per tile height
AXE = (ROOT / "tools" / "_axe.min.js").read_text(encoding="utf-8")
CHECK_JS = r"""(()=>{
 const w=innerWidth, txt=document.body.innerText;
 const main=document.querySelector('[data-testid=stMain]')||document.scrollingElement;
 const off=[...document.querySelectorAll('[data-testid=stMain] *')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&(r.right>w+1.5||r.left<-1.5)&&getComputedStyle(e).position!=='fixed'});
 const plots=[...document.querySelectorAll('.js-plotly-plot')];
 const emptyMd=[...document.querySelectorAll('[data-testid=stMarkdownContainer]')].filter(e=>e.innerText.trim()==='' && !e.querySelector('img,svg,table')).length;
 const unlabeled=[...document.querySelectorAll('[data-testid=stMain] input:not([type=hidden]), [data-testid=stMain] textarea')].filter(e=>!(e.getAttribute('aria-label')||(e.labels&&e.labels.length)||e.getAttribute('aria-labelledby'))).length;
 return {exc:document.querySelectorAll('[data-testid=stException]').length, ovf:document.scrollingElement.scrollWidth>innerWidth+1, mainSW:main.scrollWidth, mainCW:main.clientWidth,
  offscreen_nodes:off.length, offscreen_sample:off.slice(0,3).map(e=>e.tagName+'.'+String(e.className).slice(0,40)),
  plots:plots.length, plots_rendered:plots.filter(p=>p.querySelector('.main-svg')).length, katex_err:document.querySelectorAll('.katex-error').length,
  bad_glyphs:(txt.match(/[�]|\[object|undefined|NaN/g)||[]).length, empty_markdown:emptyMd, unlabeled_inputs:unlabeled,
  inputs:document.querySelectorAll('[data-testid=stMain] input,[data-testid=stMain] textarea,[data-testid=stMain] [role=radio],[data-testid=stMain] [role=slider]').length,
  buttons:document.querySelectorAll('[data-testid=stMain] button').length, text_len:txt.length,
  scrollH:Math.ceil(main.scrollHeight), imgs_broken:[...document.images].filter(i=>i.complete&&i.naturalWidth===0).length,
  stage:(txt.match(/Stage \d+ of \d+/)||[''])[0], heading:(document.querySelector('[data-testid=stMain] h1,[data-testid=stMain] h2,[data-testid=stMain] h3')||{innerText:''}).innerText.slice(0,80), body:txt.slice(0,6000)};})()"""


class FQ(Q.Q):
    def full_capture(self, out_prefix, vp):
        """Tall full-stage capture: viewport height temporarily set to the content height, screenshot split into tiles (clip), then the viewport is restored."""
        w, h, dpr, mob, ua = Q.VP[vp]
        self.eval("document.querySelector('[data-testid=stMain]')&&(document.querySelector('[data-testid=stMain]').scrollTop=0)")
        H = int(self.eval("(()=>{const m=document.querySelector('[data-testid=stMain]')||document.scrollingElement;return Math.ceil(m.scrollHeight)})()"))
        H = max(H, h)
        self.send("Emulation.setDeviceMetricsOverride", {"width": w, "height": H, "deviceScaleFactor": dpr, "mobile": mob})
        time.sleep(1.6)
        H2 = int(self.eval("(()=>{const m=document.querySelector('[data-testid=stMain]')||document.scrollingElement;return Math.ceil(m.scrollHeight)})()"))
        H2 = max(H2, H)
        if H2 != H:
            self.send("Emulation.setDeviceMetricsOverride", {"width": w, "height": H2, "deviceScaleFactor": dpr, "mobile": mob}); time.sleep(0.5)
        tile = TILE[vp]
        n = max(1, -(-H2 // tile))
        files = []
        for i in range(n):
            y = i * tile
            hh = min(tile, H2 - y)
            r = self.send("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True, "clip": {"x": 0, "y": y, "width": w, "height": hh, "scale": 1}})
            f = f"{out_prefix}_t{i + 1}.png"
            open(f, "wb").write(base64.b64decode(r["data"]))
            files.append(pathlib.Path(f).name)
        self.send("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": dpr, "mobile": mob})
        time.sleep(1.0)
        self.eval("(()=>{const m=document.querySelector('[data-testid=stMain]')||document.scrollingElement;m.scrollTop=m.scrollHeight})()")      # evidence of the LOWEST controls: a normal viewport screenshot scrolled to the bottom
        time.sleep(0.8)
        rb = self.send("Page.captureScreenshot", {"format": "png"})
        fb = f"{out_prefix}_bottom.png"
        open(fb, "wb").write(base64.b64decode(rb["data"]))
        self.eval("(()=>{const m=document.querySelector('[data-testid=stMain]')||document.scrollingElement;m.scrollTop=0})()")
        return {"css_height": H2, "tiles": files, "tile_css": tile, "px_width": int(w * dpr), "dpr": dpr, "bottom_shot": pathlib.Path(fb).name}


def axe_run(b):
    if not b.eval("!!window.axe"):
        b.send("Runtime.evaluate", {"expression": AXE})
    return b.eval("axe.run(document,{resultTypes:['violations']}).then(r=>r.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.length,targets:v.nodes.slice(0,2).map(n=>n.target.join(' ').slice(0,120))})))", timeout=120)


def render(b, out, vp, missions, fp):
    scr = out / "screens"
    scr.mkdir(parents=True, exist_ok=True)
    res = {}
    with_axe = vp == "desktop" and not os.environ.get("QC_NO_AXE")
    for mid in missions:
        data = qc_content.load_mission(mid)
        stages = data["stages"]
        ids = [s["id"] for s in stages]
        title = data["mission"]["title"] if isinstance(data["mission"], dict) and "title" in data["mission"] else ""
        rows = {}

        def grab(sid, label):
            time.sleep(0.5)
            b.idle()
            want = "complete" if sid == "completion" else sid
            for _ in range(20):                                   # the screen must actually be the expected one before it is captured
                ok = b.eval("document.body.innerText.toLowerCase().includes(%s)" % json.dumps(want.lower()))
                if ok:
                    break
                time.sleep(1.0)
            b.idle()
            chk = b.eval(CHECK_JS)
            body = chk.pop("body")
            chk["stage_id_in_text"] = (sid in body) if sid != "completion" else ("complete" in body.lower())
            chk["mission_id_in_text"] = mid in body
            cap = b.full_capture(str(scr / f"{mid}_{sid}"), vp)
            rec = {"stage_id": sid, "label": label, "check": chk, "capture": cap, "fingerprint": fp["fingerprint"]}
            if with_axe:
                try:
                    rec["axe"] = axe_run(b)
                except Exception as e:  # recorded, not hidden
                    rec["axe_error"] = str(e)[:200]
            rows[sid] = rec

        Q.enter_mission(b, mid, len(ids))
        grab("completion", "completion screen")
        Q.enter_mission(b, mid, len(ids) - 1)
        for k in range(len(ids) - 1, -1, -1):
            grab(ids[k], stages[k]["title"])
            if k > 0:
                b.click_text("button", "Previous")
                b.eval("sleep(700)")
        res[mid] = rows
        (out / "render_partial.json").write_text(json.dumps(res, default=str), encoding="utf-8")
    return res


def nav(b, out, vp, fp):
    """Direct link, reload, back/forward for a mission page; previous/next stage progression is exercised by render and the gate journeys."""
    res = {}
    mid, idx = "QC1-M3", 2
    Q.enter_mission(b, mid, idx)
    b.idle()
    url = b.eval("location.href")
    res["url_in_mission"] = url
    s0 = b.state()["stage"]
    b.click_text("button", "Previous"); b.idle(); s1 = b.state()["stage"]
    res["stage_before"] = s0; res["stage_after_previous"] = s1
    b.eval("history.back()"); time.sleep(2); b.idle()
    res["after_back_url"] = b.eval("location.href")
    res["after_back_body_has_learn"] = "Learn" in b.eval("document.body.innerText")
    b.eval("history.forward()"); time.sleep(2); b.idle()
    res["after_forward_url"] = b.eval("location.href")
    res["after_forward_exc"] = b.state()["exc"]
    b.load(); b.idle()
    res["after_reload_url"] = b.eval("location.href")
    res["after_reload_exc"] = b.state()["exc"]
    res["after_reload_text_sample"] = b.eval("document.body.innerText.slice(0,160)")
    b.load(url); b.idle()
    res["direct_link_reload_text_sample"] = b.eval("document.body.innerText.slice(0,160)")
    res["direct_link_exc"] = b.state()["exc"]
    return res


def main():
    run_dir, vp, port, mode = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4]
    missions = sys.argv[5].split(",") if len(sys.argv) > 5 else Q.MISSIONS
    w, h, dpr, mob, ua = Q.VP[vp]
    out = run_dir / vp
    out.mkdir(parents=True, exist_ok=True)
    qc_drv.BASE = f"http://localhost:{port}/"
    fp = qc_fingerprint.fingerprint()
    app = Q.start_app(port)
    b = FQ(port=port + 1000)
    res = {"viewport": vp, "mode": mode, "browser": b.version.get("Browser"), "started": time.strftime("%Y-%m-%d %H:%M:%S"), "fingerprint": fp["fingerprint"], "fingerprint_files": fp["files"],
           "emulation": {"w": w, "h": h, "dpr": dpr, "mobile": mob, "ua": ua}}
    try:
        b.emulate(w, h, dpr, mob, ua)
        b.send("Network.enable"); b.send("Runtime.enable"); b.load()
        res["metrics"] = b.metrics()
        if mode == "render":
            res["missions"] = render(b, out, vp, missions, fp)
        elif mode == "nav":
            res["nav"] = nav(b, out, vp, fp)
        res["console"] = b.console[:60]
        res["failed_requests"] = b.failed[:60]
    except Exception as e:
        import traceback
        res["error"] = str(e)[:400] + traceback.format_exc()[-800:]
        try:
            b.shot(str(out / f"error_{mode}.png"))
        except Exception:
            pass
    finally:
        res["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        (out / f"{mode}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
        try:
            b.close()
        finally:
            app.kill()
    print("done", vp, mode, res.get("error", "ok")[:150])


if __name__ == "__main__":
    main()
