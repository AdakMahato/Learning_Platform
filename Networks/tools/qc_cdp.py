"""Minimal Chrome DevTools Protocol driver (websockets + requests only; nothing installed). Launches a browser with a disposable profile and real device-metrics emulation."""
import asyncio, base64, json, os, shutil, subprocess, tempfile, time
import requests, websockets

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
MOBILE_UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36"


class Browser:
    def __init__(self, exe=None, port=9333, headless=True):
        exe = exe or os.environ.get('CC_BROWSER_EXE', CHROME)
        self.profile = tempfile.mkdtemp(prefix="acc_profile_")
        args = [exe, f"--user-data-dir={self.profile}", f"--remote-debugging-port={port}", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                "--disable-background-networking", "--remote-allow-origins=*", "about:blank"]
        if headless:
            args.insert(1, "--headless=new")
        self.proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.port = port
        for _ in range(60):
            try:
                self.version = requests.get(f"http://127.0.0.1:{port}/json/version", timeout=1).json()
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("browser did not start")
        tgt = requests.put(f"http://127.0.0.1:{port}/json/new?about:blank", timeout=5).json()
        self.loop = asyncio.new_event_loop()
        self.ws = self.loop.run_until_complete(websockets.connect(tgt["webSocketDebuggerUrl"], max_size=None))
        self._id = 0
        self.console = []
        self.failed = []
        self.send("Page.enable"); self.send("Runtime.enable"); self.send("Network.enable"); self.send("Log.enable")

    def send(self, method, params=None, timeout=60):
        return self.loop.run_until_complete(self._send(method, params or {}, timeout))

    async def _send(self, method, params, timeout):
        self._id += 1
        mid = self._id
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        end = time.time() + timeout
        while True:
            raw = await asyncio.wait_for(self.ws.recv(), timeout=max(0.1, end - time.time()))
            msg = json.loads(raw)
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            self._event(msg)

    def _event(self, msg):
        m = msg.get("method")
        if m == "Runtime.consoleAPICalled" and msg["params"].get("type") in ("error", "warning", "assert"):
            self.console.append((msg["params"]["type"], " ".join(str(a.get("value", a.get("description", ""))) for a in msg["params"].get("args", []))[:300]))
        elif m == "Runtime.exceptionThrown":
            self.console.append(("exception", msg["params"]["exceptionDetails"].get("text", "")[:300]))
        elif m == "Network.loadingFailed":
            self.failed.append(msg["params"].get("errorText", "") + " " + str(msg["params"].get("requestId")))

    def pump(self, seconds=0.3):
        async def _p():
            end = time.time() + seconds
            while time.time() < end:
                try:
                    raw = await asyncio.wait_for(self.ws.recv(), timeout=max(0.05, end - time.time()))
                    self._event(json.loads(raw))
                except asyncio.TimeoutError:
                    break
        self.loop.run_until_complete(_p())

    def emulate(self, w, h, dpr=1, mobile=False, ua=None):
        self.send("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": dpr, "mobile": mobile})
        self.send("Emulation.setTouchEmulationEnabled", {"enabled": mobile})
        if ua:
            self.send("Emulation.setUserAgentOverride", {"userAgent": ua})

    def goto(self, url, wait=1.5):
        self.send("Page.navigate", {"url": url}); time.sleep(wait); self.pump(0.5)

    def eval(self, js, timeout=60):
        r = self.send("Runtime.evaluate", {"expression": js, "awaitPromise": True, "returnByValue": True}, timeout)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", str(r["exceptionDetails"]))[:400])
        return r["result"].get("value")

    def metrics(self):
        return self.eval("({iw:innerWidth,ih:innerHeight,dpr:devicePixelRatio,ua:navigator.userAgent,touch:navigator.maxTouchPoints,sw:document.scrollingElement.scrollWidth})")

    def shot(self, path):
        r = self.send("Page.captureScreenshot", {"format": "png"})
        open(path, "wb").write(base64.b64decode(r["data"]))

    def mouse_click(self, x, y):
        for t in ("mousePressed", "mouseReleased"):
            self.send("Input.dispatchMouseEvent", {"type": t, "x": x, "y": y, "button": "left", "clickCount": 1})

    def key(self, key, code=None, vk=None, mods=0):
        for t in ("keyDown", "keyUp"):
            p = {"type": t, "key": key, "modifiers": mods}
            if key == "Enter" and t == "keyDown": p["text"] = chr(13)      # a real Enter keypress carries its character (buttons activate on it)
            if code: p["code"] = code
            if vk: p["windowsVirtualKeyCode"] = vk
            self.send("Input.dispatchKeyEvent", p)

    def insert_text(self, text):
        self.send("Input.insertText", {"text": text})

    def close(self):
        try:
            self.send("Browser.close", timeout=5)
        except Exception:
            pass
        try:
            self.proc.kill()
        except Exception:
            pass
        time.sleep(1)
        shutil.rmtree(self.profile, ignore_errors=True)
