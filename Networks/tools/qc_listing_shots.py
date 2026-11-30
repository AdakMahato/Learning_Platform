"""Screenshots of the Quantum Computing mission listings (all four arcs expanded) at desktop/tablet/phone, plus the labels read from the DOM.
    python tools/qc_listing_shots.py VIEWPORT PORT"""
import base64
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import qc_browser_qa as Q  # noqa: E402
import qc_drv  # noqa: E402

vp, port = sys.argv[1], int(sys.argv[2])
w, h, dpr, mob, ua = Q.VP[vp]
out = Q.EVID / vp
out.mkdir(parents=True, exist_ok=True)
qc_drv.BASE = f"http://localhost:{port}/"
app = Q.start_app(port)
b = Q.Q(port=port + 1000)
res = {"viewport": vp}
try:
    b.emulate(w, h, dpr, mob, ua); b.send("Network.enable"); b.send("Runtime.enable"); b.load()
    b.open_course(); b.learn()
    b.eval("(async()=>{for(const s of [...document.querySelectorAll('summary')]){const d=s.closest('details');if(d&&!d.open){s.click();await sleep(700);}}})()", timeout=60)
    b.idle()
    res["labels"] = b.eval("[...document.querySelectorAll('code')].map(e=>e.innerText.trim()).filter(t=>/STORY|LAB|WORKSHOP|PUZZLE|INVESTIGATION|CAPSTONE/.test(t))")
    res["overflow"] = b.eval("document.scrollingElement.scrollWidth>innerWidth+1")
    r = b.send("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True})
    (out / "mission_listing_all_arcs.png").write_bytes(base64.b64decode(r["data"]))
    res["console"] = b.console[:10]; res["failed_requests"] = b.failed[:10]
except Exception as e:
    res["error"] = str(e)[:300]
finally:
    b.close(); app.kill()
(out / "listing.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
print("done", vp, len(res.get("labels", [])), res.get("error", "ok"))
