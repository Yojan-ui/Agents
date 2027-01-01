#!/usr/bin/env python3
"""Open a page in a real browser, photograph it at several widths and measure what a visitor would suffer from.

  page_look.py http://localhost:3000/pricing          a running page
  page_look.py dist/index.html --sizes 360,1440       a file (served from its folder)
  page_look.py <page> --size 1280x720                 one image at an exact size, for posters and thumbnails

Saves pictures to look at, and prints errors, sideways scroll, contrast, small text, small buttons, missing labels, hidden keyboard
focus, loading and layout shift, and how many fonts, sizes and colours the page really uses. Needs Chrome, Edge, Brave or Chromium.
Standard library only. Exit code 1 when there are errors.
"""
import argparse
import base64
import functools
import glob
import http.server
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

APPS = ["Google Chrome", "Chromium", "Brave Browser", "Microsoft Edge", "Google Chrome Canary"]
NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "brave-browser", "microsoft-edge", "chrome"]


def browser():
    for p in ([os.environ.get("CHROME_PATH", "")] + ["%s/Applications/%s.app/Contents/MacOS/%s" % (h, a, a) for a in APPS for h in ("", os.path.expanduser("~"))]
              + [shutil.which(n) or "" for n in NAMES]
              + [os.path.join(os.environ.get(v, "-"), "Google/Chrome/Application/chrome.exe") for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
              + sorted(glob.glob(os.path.expanduser("~/Library/Caches/ms-playwright/chromium-*/chrome-mac*/*.app/Contents/MacOS/*")), reverse=True)
              + sorted(glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome")), reverse=True)
              + ["/opt/pw-browsers/chromium"]):
        if p and os.path.isfile(p):
            return p
    return None


class Tab:
    """The few lines of the DevTools protocol that this script needs."""

    def __init__(self, url):
        u = urllib.parse.urlparse(url)
        self.s = socket.create_connection((u.hostname, u.port), timeout=30)
        self.s.sendall(("GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
                        "Sec-WebSocket-Version: 13\r\n\r\n" % (u.path, u.hostname, u.port, base64.b64encode(os.urandom(16)).decode())).encode())
        self.buf, self.n, self.events, self.session = b"", 0, [], None
        while b"\r\n\r\n" not in self.buf:
            self.buf += self.s.recv(4096)
        self.buf = self.buf.split(b"\r\n\r\n", 1)[1]

    def need(self, n):
        while len(self.buf) < n:
            part = self.s.recv(1 << 16)
            if not part:
                raise OSError("the browser closed the connection")
            self.buf += part
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def read(self):
        data = b""
        while True:
            a, b = self.need(2)
            size = b & 127
            size = struct.unpack(">H", self.need(2))[0] if size == 126 else struct.unpack(">Q", self.need(8))[0] if size == 127 else size
            data += self.need(size)
            if a & 128:
                return json.loads(data) if a & 15 in (0, 1) or data[:1] == b"{" else {}

    def call(self, method, **params):
        self.n += 1
        msg = {"id": self.n, "method": method, "params": params}
        if self.session:
            msg["sessionId"] = self.session
        raw, mask = json.dumps(msg).encode(), os.urandom(4)
        size = len(raw)
        head = b"\x81" + (bytes([128 | size]) if size < 126 else bytes([254]) + struct.pack(">H", size) if size < 65536 else bytes([255]) + struct.pack(">Q", size))
        self.s.sendall(head + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(raw)))
        want = self.n
        while True:
            got = self.read()
            if got.get("id") == want:
                if "error" in got:
                    raise RuntimeError("%s: %s" % (method, got["error"].get("message")))
                return got["result"]
            if got:
                self.events.append(got)

    def js(self, code):
        r = self.call("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", "script failed")[:300])
        return r["result"].get("value")


WATCH = """window.__look={lcp:0,cls:0,worst:''};try{
new PerformanceObserver(l=>{for(const e of l.getEntries())__look.lcp=Math.round(e.startTime)}).observe({type:'largest-contentful-paint',buffered:true});
new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput){__look.cls+=e.value;const n=e.sources&&e.sources[0]&&e.sources[0].node;
if(n&&n.tagName)__look.worst=n.tagName.toLowerCase()+(n.className&&n.className.split?'.'+n.className.split(' ')[0]:'')}}).observe({type:'layout-shift',buffered:true})}catch(e){}"""

MEASURE = r"""(()=>{
const out={over:[],contrast:[],unmeasured:0,small:[],tap:[],label:[],alt:[],broken:[],clip:[],fonts:{},sizes:{},colors:{},h1:0,skip:[],lang:!!document.documentElement.lang,
 title:document.title,words:0,meta:!!document.querySelector('meta[name=viewport]')};
const W=document.documentElement.clientWidth;
const name=e=>{let s=e.tagName.toLowerCase();if(e.id)s+='#'+e.id;else if(typeof e.className==='string'&&e.className.trim())s+='.'+e.className.trim().split(/\s+/)[0];
 const t=(e.innerText||e.value||'').trim().replace(/\s+/g,' ').slice(0,30);return t?s+' "'+t+'"':s};
const canvas=document.createElement('canvas').getContext('2d',{willReadFrequently:true});canvas.canvas.width=canvas.canvas.height=1;
const rgba=c=>{canvas.clearRect(0,0,1,1);canvas.fillStyle='#000';canvas.fillStyle=c;canvas.fillRect(0,0,1,1);const d=canvas.getImageData(0,0,1,1).data;return[d[0],d[1],d[2],d[3]/255]};
const over=(a,b)=>[0,1,2].map(i=>a[i]*a[3]+b[i]*(1-a[3])).concat(1);
const lum=c=>{const f=c.slice(0,3).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return .2126*f[0]+.7152*f[1]+.0722*f[2]};
const shown=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>1&&r.height>1&&s.visibility!=='hidden'&&s.display!=='none'&&+s.opacity>.05&&!e.closest('[aria-hidden=true]')};
const offscreen=e=>{for(let p=e.parentElement;p&&p!==document.body;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o!=='visible')return true}return false};
const ground=e=>{const stack=[];for(let p=e;p;p=p.parentElement){const s=getComputedStyle(p);if(s.backgroundImage!=='none'||s.backdropFilter&&s.backdropFilter!=='none'||s.mixBlendMode!=='normal')return null;
 const c=rgba(s.backgroundColor);if(c[3]>0)stack.push(c);if(c[3]===1)break}
 let b=[255,255,255,1];if(!stack.length||stack[stack.length-1][3]<1){if(matchMedia('(prefers-color-scheme: dark)').matches&&getComputedStyle(document.documentElement).colorScheme.includes('dark'))b=[18,18,18,1]}
 for(const c of stack.reverse())b=over(c,b);return b};
const seen=new Set();
const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;
while(n=walk.nextNode()){const t=n.nodeValue.trim();if(!t)continue;const e=n.parentElement;if(!e||/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/.test(e.tagName)||!shown(e))continue;
 const s=getComputedStyle(e),px=parseFloat(s.fontSize);out.words+=t.split(/\s+/).length;
 const f=s.fontFamily.split(',')[0].replace(/["']/g,'');out.fonts[f]=(out.fonts[f]||0)+t.length;out.sizes[px]=(out.sizes[px]||0)+1;out.colors[s.color]=(out.colors[s.color]||0)+1;
 if(px<12&&t.length>2)out.small.push(name(e)+' '+px+'px');
 if(seen.has(e))continue;seen.add(e);
 if(e.closest('[disabled],[aria-disabled=true]'))continue;
 const b=ground(e);if(!b){out.unmeasured++;continue}
 const c=over(rgba(s.color),b),x=lum(c),y=lum(b),r=(Math.max(x,y)+.05)/(Math.min(x,y)+.05),big=px>=24||px>=18.66&&+s.fontWeight>=700;
 if(r<(big?3:4.5)-.005)out.contrast.push([+r.toFixed(2),name(e)])}
const all=[...document.querySelectorAll('body *')];
if(document.documentElement.scrollWidth>W+1)for(const e of all){const r=e.getBoundingClientRect();if(r.right>W+1&&r.width>0&&shown(e)&&!offscreen(e)&&![...e.children].some(c=>c.getBoundingClientRect().right>W+1))out.over.push(name(e)+' ends at '+Math.round(r.right)+'px')}
for(const e of all){const s=getComputedStyle(e);if(/hidden|clip/.test(s.overflowX)&&e.scrollWidth>e.clientWidth+2&&e.clientWidth>20&&[...e.childNodes].some(c=>c.nodeType===3&&c.nodeValue.trim())&&shown(e))out.clip.push(name(e))}
for(const e of document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,[role=button],[tabindex="0"]')){if(!shown(e))continue;const r=e.getBoundingClientRect();
 const inline=e.tagName==='A'&&getComputedStyle(e).display==='inline'&&e.parentElement&&e.parentElement.innerText.trim().length>e.innerText.trim().length+10;
 if(!inline&&(r.width<24||r.height<24))out.tap.push(name(e)+' '+Math.round(r.width)+'x'+Math.round(r.height));
 const has=(e.getAttribute('aria-label')||e.getAttribute('aria-labelledby')||e.title||(e.labels&&e.labels.length)||(/^(A|BUTTON)$/.test(e.tagName)||e.getAttribute('role')==='button')&&((e.innerText||'').trim()||e.querySelector('img[alt]:not([alt=""]),svg title,svg[aria-label]'))||/^(submit|button|reset|image)$/.test(e.type||'')&&(e.value||e.alt));
 if(!has)out.label.push(name(e)+(e.placeholder?' (a placeholder is not a label)':''))}
for(const i of document.images){if(!i.hasAttribute('alt'))out.alt.push((i.getAttribute('src')||'').slice(-40));if(i.complete&&!i.naturalWidth&&i.getAttribute('src'))out.broken.push(i.getAttribute('src').slice(-50))}
let last=0;for(const h of document.querySelectorAll('h1,h2,h3,h4,h5,h6')){if(!shown(h))continue;const l=+h.tagName[1];if(l===1)out.h1++;if(last&&l>last+1)out.skip.push('h'+last+' to h'+l+' at '+name(h));last=l}
out.height=document.documentElement.scrollHeight;out.look=window.__look;return out})()"""

SNAP = """(()=>{const k=['outlineStyle','outlineWidth','outlineColor','boxShadow','borderColor','backgroundColor','color','textDecorationLine','transform'];
const f=e=>{const s=getComputedStyle(e);return k.map(x=>s[x]).join('|')+(e.parentElement?getComputedStyle(e.parentElement).boxShadow+getComputedStyle(e.parentElement).outlineStyle+getComputedStyle(e.parentElement).borderColor:'')};
window.__f=f;window.__s=new Map([...document.querySelectorAll('a[href],button,input,select,textarea,summary,[tabindex]')].map(e=>[e,f(e)]))})()"""
FOCUS = """(()=>{const e=document.activeElement;if(!e||e===document.body)return null;const t=(e.innerText||e.placeholder||e.getAttribute('aria-label')||'').trim().slice(0,30);
const r=e.getBoundingClientRect();return{name:e.tagName.toLowerCase()+(t?' "'+t+'"':''),visible:!__s.has(e)||__s.get(e)!==__f(e),off:r.width<1||r.bottom<0||r.right<0}})()"""


def look(tab, url, width, height, full, out, a, exact=False):
    tab.events.clear()
    phone = width < 600 and not exact
    tab.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=a.scale or (2 if phone or exact else 1), mobile=phone)
    tab.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark" if a.dark else "light"}])
    tab.call("Page.navigate", url="about:blank")
    tab.events.clear()
    nav = tab.call("Page.navigate", url=url)
    if nav.get("errorText"):
        raise RuntimeError("could not open %s: %s" % (url, nav["errorText"]))
    end = time.time() + 20
    while time.time() < end and tab.js("document.readyState") != "complete":
        time.sleep(0.1)
    time.sleep(a.wait)
    tab.js("document.fonts.ready.then(()=>1)")
    stem = os.path.join(out, ("%dx%d" % (width, height) if exact else str(width)) + ("-dark" if a.dark else ""))
    files = [save(tab, stem + ".png", None)]
    got = tab.js(MEASURE)
    if full and got["height"] > height * 1.2:
        # scroll once so that content revealed on scroll is in the long picture
        tab.js("(async()=>{for(let y=0;y<document.documentElement.scrollHeight;y+=innerHeight*.8){scrollTo(0,y);await new Promise(r=>setTimeout(r,120))}scrollTo(0,0);await new Promise(r=>setTimeout(r,250))})()")
        tall = min(got["height"], 9000)
        files.append(save(tab, stem + "-full.jpg", {"x": 0, "y": 0, "width": width, "height": tall, "scale": min(1, 4500 / tall)}))
    lost = []
    if width >= 1000 and not exact:
        tab.js(SNAP)
        names = []
        for _ in range(25):
            for kind in ("keyDown", "keyUp"):
                tab.call("Input.dispatchKeyEvent", type=kind, key="Tab", code="Tab", windowsVirtualKeyCode=9)
            f = tab.js(FOCUS)
            if not f or f["name"] in names[:1] and len(names) > 2:
                break
            names.append(f["name"])
            if not f["visible"] and not f["off"]:
                lost.append(f["name"])
    errors = []
    for e in tab.events:
        p = e.get("params", {})
        if e.get("method") == "Runtime.exceptionThrown":
            d = p["exceptionDetails"]
            errors.append("script error: " + (d.get("exception", {}).get("description") or d.get("text", ""))[:160].replace("\n", " "))
        elif e.get("method") == "Runtime.consoleAPICalled" and p.get("type") == "error":
            errors.append("console error: " + " ".join(str(x.get("value", x.get("description", ""))) for x in p.get("args", []))[:160].replace("\n", " "))
        elif e.get("method") == "Network.responseReceived" and p["response"]["status"] >= 400 and not p["response"]["url"].endswith("/favicon.ico"):
            errors.append("%d for %s" % (p["response"]["status"], p["response"]["url"][:120]))
        elif e.get("method") == "Network.loadingFailed" and not p.get("canceled"):
            errors.append("a %s failed to load: %s" % (p.get("type", "file").lower(), p.get("errorText")))
    return got, files, lost, list(dict.fromkeys(errors))


def save(tab, path, clip):
    extra = {"clip": clip, "captureBeyondViewport": True} if clip else {}
    kind = {"format": "jpeg", "quality": 72} if path.endswith(".jpg") else {"format": "png"}
    with open(path, "wb") as f:
        f.write(base64.b64decode(tab.call("Page.captureScreenshot", **kind, **extra)["data"]))
    return path


def several(items, n=5):
    items = list(dict.fromkeys(items))
    return "; ".join(items[:n]) + (" and %d more" % (len(items) - n) if len(items) > n else "")


def report(width, got, lost, errors):
    bad, warn = list(errors), []
    add = lambda box, items, text: box.append("%s: %s" % (text, several(items))) if items else None
    add(bad, got["over"], "scrolls sideways")
    add(bad, ["%s:1 %s" % tuple(x) for x in sorted(got["contrast"])], "contrast too low on %d texts" % len(got["contrast"]))
    add(bad, got["label"], "controls without a name")
    add(bad, got["broken"], "pictures that do not load")
    add(bad, lost, "no visible keyboard focus")
    add(bad, got["alt"], "pictures without alt")
    if width < 600:
        add(bad, got["tap"], "smaller than 24px to tap")
        if not got["meta"]:
            bad.append("no viewport meta tag, so phones shrink the page")
    add(warn, got["small"], "text under 12px")
    add(warn, got["clip"], "text cut off")
    add(warn, got["skip"], "heading levels skipped")
    if got["h1"] != 1:
        warn.append("%d visible h1" % got["h1"])
    if not got["lang"]:
        bad.append("no lang on <html>")
    if not got["title"]:
        bad.append("no <title>")
    perf = got.get("look") or {}
    if perf.get("cls", 0) > 0.1:
        bad.append("layout shifts by %.2f, want 0.1 or less, worst at %s" % (perf["cls"], perf.get("worst") or "?"))
    if got["unmeasured"]:
        warn.append("%d texts lie on pictures or gradients, so judge their contrast by eye" % got["unmeasured"])
    return bad, warn


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page")
    ap.add_argument("--sizes", default="360,1440", help="widths in pixels")
    ap.add_argument("--size", help="exact size such as 1280x720, one picture, no page checks")
    ap.add_argument("--out", help="folder for the pictures (default: a new temporary folder)")
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--wait", type=float, default=1.0, help="seconds to let the page settle")
    ap.add_argument("--scale", type=float, default=0, help="pixels per CSS pixel")
    ap.add_argument("--no-full", action="store_true", help="only the first screen")
    a = ap.parse_args(argv)
    exe = browser()
    if not exe:
        print("No Chrome, Edge, Brave or Chromium found. Set CHROME_PATH, or say that the page was not seen in a browser.")
        return 2
    out = a.out or tempfile.mkdtemp(prefix="page-look-")
    os.makedirs(out, exist_ok=True)
    url, server = a.page, None
    if not re.match(r"https?://", url):
        path = os.path.abspath(url)
        if os.path.isdir(path):
            path = os.path.join(path, "index.html")
        if not os.path.exists(path):
            print("no such file: " + path)
            return 2

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *x):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=os.path.dirname(path)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = "http://127.0.0.1:%d/%s" % (server.server_port, urllib.parse.quote(os.path.basename(path)))
    home = tempfile.mkdtemp(prefix="page-look-profile-")
    proc = subprocess.Popen([exe, "--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + home, "--no-first-run", "--hide-scrollbars",
                             "--disable-extensions", "--mute-audio", "--disable-background-networking", "--disable-component-update"] + (["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []) + ["about:blank"],
                            stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
    failed, tab, drain = 0, None, None
    try:
        ws = None
        for line in proc.stderr:
            m = re.search(r"DevTools listening on (ws://\S+)", line)
            if m:
                ws = m.group(1)
                break
        if not ws:
            print("the browser did not start")
            return 2
        drain = threading.Thread(target=proc.stderr.read, daemon=True)
        drain.start()
        tab = Tab(ws)
        target = tab.call("Target.createTarget", url="about:blank")["targetId"]
        tab.session = tab.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        for d in ("Page", "Runtime", "Network"):
            tab.call(d + ".enable")
        tab.call("Page.addScriptToEvaluateOnNewDocument", source=WATCH)
        if a.size:
            w, h = (int(x) for x in a.size.lower().split("x"))
            got, files, _, errors = look(tab, url, w, h, False, out, a, exact=True)
            print("%s\n%d words, fonts: %s" % (files[0], got["words"], ", ".join(got["fonts"]) or "none"))
            low = ["%s:1 %s" % tuple(x) for x in sorted(got["contrast"])]
            for e in errors + (["contrast too low: " + several(low)] if low else []):
                print("ERROR " + e)
            return 1 if errors or low else 0
        for w in (int(x) for x in a.sizes.split(",")):
            got, files, lost, errors = look(tab, url, w, 780 if w < 600 else 1024 if w < 1000 else 900, not a.no_full, out, a)
            bad, warn = report(w, got, lost, errors)
            failed += len(bad)
            perf = got.get("look") or {}
            print("== %dpx  %s" % (w, "  ".join(files)))
            print("   largest paint %s ms on this computer, layout shift %.3f, %d words, page %d px tall" % (perf.get("lcp"), perf.get("cls", 0), got["words"], got["height"]))
            top = sorted(got["fonts"], key=got["fonts"].get, reverse=True)
            print("   uses %d fonts (%s), %d text sizes, %d text colours" % (len(top), ", ".join(top[:4]), len(got["sizes"]), len(got["colors"])))
            for b in bad:
                print("   ERROR " + b)
            for b in warn:
                print("   look: " + b)
        print("Now open the pictures. The numbers find faults, and only looking finds a dull or confusing page.")
    except (OSError, RuntimeError, KeyError) as e:
        print("stopped: %s" % e)
        return 2
    finally:
        if tab:
            tab.s.close()
        proc.kill()
        proc.wait()
        if drain:
            drain.join(3)
        proc.stderr.close()
        if server:
            server.shutdown()
            server.server_close()
        shutil.rmtree(home, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
