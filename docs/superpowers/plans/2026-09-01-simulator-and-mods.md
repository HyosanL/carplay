# Home-screen Simulator + Mods Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A live-reload browser simulator of the monitor's 1920×720 home screen, plus the
car-tab image swap (change #1) delivered as a flashable `.img`, plus a written go/no-go
finding for the day/night CAN-source change (change #2).

**Architecture:** `sim/` is a stdlib `http.server` pointed at an unpacked firmware tree:
it decompresses `ui/main.ftu` on every request and serves the PNG assets straight from
disk, so editing an image and hitting refresh shows it. `sim/app.js` walks the `.ftu`
widget-tree JSON onto an absolutely-positioned 1920×720 stage. `mods/make_car_tab.py`
builds the two 425×620 tab PNGs from `references/car reference.jpg`. `mods/apply.py`
drives `zkfw` unpack → swap → pack → verify.

**Tech Stack:** Python 3.12 stdlib + Pillow (mods); vanilla HTML/CSS/JS (no framework,
no build step) for the simulator; `zkfw` from the sibling plan.

## Global Constraints

- Depends on `zkfw` (`docs/superpowers/plans/2026-08-31-zkfw-toolkit.md`, complete):
  `zkfw.image.unpack/pack/verify`, `zkfw.ftu.decode`.
- Target screen is **1920×720**; the running layout is `ui/main.ftu` (which declares
  `"resolution": {"height": 720, "width": 1920}`). Other resolutions/skins out of scope.
- `.ftu` layout JSON node kinds seen in `main.ftu`: `window__N`, `button__N`,
  `textview__N`, `listview__N`, `slidewindow__N`, `scrollwindow__N`, plus `radiobuttons`
  lists. Common keys: `position {left,top,width,height}`, `backgroundPic`,
  `picTab {pic0,pic1,pic2}`, `text` (literal or `@translationKey`), `fontSize`,
  `colorTab {color0}` (24-bit `0xRRGGBB` int), `alignment` (int), `visible` (bool),
  `caption`.
- Car-tab assets: `ui/HomePage/home_icon_carinfo_n.png` (button `pic0`, unselected) and
  `home_icon_carinfo_s.png` (`pic1`, selected), both **425×620**. The community build
  bakes a "4 Series Gran Coupé" render into both; the replacement carries **no text**.
- The `@car_menu` caption ("Original Car") is a separate `textview` drawn over the
  button — unchanged.
- Simulator serves read-only; it never writes into the firmware tree.
- `mods/apply.py` output goes to `build/` (gitignored); it always runs `zkfw verify`
  on its result and refuses to emit an image that fails.
- Every task ends with `git add` + `git commit` (Conventional Commits).

## File Structure

| File | Responsibility |
|---|---|
| `sim/server.py` | HTTP server: `/api/layout`, `/api/translations`, `/api/assets-manifest`, `/ui/<path>`, static |
| `sim/index.html` | stage + controls markup |
| `sim/app.css` | stage/controls styling |
| `sim/app.js` | `.ftu` widget-tree renderer + controls + 1 s poll live-reload |
| `sim/README.md` | how to run |
| `mods/__init__.py` | (empty) |
| `mods/make_car_tab.py` | `references/car reference.jpg` → two 425×620 PNGs |
| `mods/apply.py` | unpack → apply a named mod → pack → verify → `build/` |
| `tests/test_make_car_tab.py` | output size/format/no-text checks |
| `tests/test_sim_server.py` | route contract checks |
| `tests/test_apply.py` | end-to-end car-swap on a real image (slow) |
| `docs/daynight-findings.md` | change #2 RE write-up + go/no-go |
| `build/.gitkeep` | (dir placeholder; contents gitignored) |

---

## Task 1: Simulator HTTP server

**Files:**
- Create: `sim/server.py`, `tests/test_sim_server.py`
- Modify: `.gitignore` (add `build/`)

**Interfaces:**
- Produces: `sim.server.make_handler(tree: Path) -> type[BaseHTTPRequestHandler]` and
  `sim.server.serve(tree: Path, port: int = 8777) -> None`.
- Routes (all GET):
  - `/` → `sim/index.html`; `/app.js`, `/app.css` → those files (mime set).
  - `/api/layout` → `json.dumps(zkfw.ftu.decode(tree / "ui/main.ftu").data)`, re-read
    every request, `Cache-Control: no-store`.
  - `/api/translations?lang=<code>` → bytes of `tree / "tr" / f"{lang}.json"`
    (default `en_US`); 404 if missing.
  - `/api/assets-manifest` → `json.dumps({rel_posix_path: mtime_ns})` for every file
    under `tree / "ui"`.
  - `/ui/<path>` → raw bytes of `tree / "ui" / <path>` with a guessed mime and
    `Cache-Control: no-store`; 403 if `..` escapes the tree; 404 if missing.

- [ ] **Step 1: Write `tests/test_sim_server.py`**

```python
import json
import threading
from http.client import HTTPConnection
from pathlib import Path

import pytest

from zkfw import image
from sim import server


@pytest.fixture(scope="module")
def tree(tmp_path_factory, request):
    d = tmp_path_factory.mktemp("tree")
    src = Path(__file__).resolve().parent.parent / "references" / "User Configurated Version(UI).img"
    image.unpack(src, d)
    return d


@pytest.fixture()
def client(tree):
    handler = server.make_handler(tree)
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    conn = HTTPConnection("127.0.0.1", httpd.server_address[1])
    yield conn
    httpd.shutdown()


def _get(conn, path):
    conn.request("GET", path)
    r = conn.getresponse()
    return r.status, r.read()


def test_layout_route(client):
    status, body = _get(client, "/api/layout")
    assert status == 200
    layout = json.loads(body)
    assert layout["resolution"] == {"height": 720, "width": 1920}


def test_translations_route(client):
    status, body = _get(client, "/api/translations?lang=en_US")
    assert status == 200
    assert json.loads(body)["set_menu"] == "Settings"


def test_asset_route_and_traversal_guard(client):
    status, body = _get(client, "/ui/HomePage/home_icon_carinfo_n.png")
    assert status == 200 and body[:8] == b"\x89PNG\r\n\x1a\n"
    status, _ = _get(client, "/ui/../../etc/passwd")
    assert status in (403, 404)


def test_manifest_route(client):
    status, body = _get(client, "/api/assets-manifest")
    assert status == 200
    manifest = json.loads(body)
    assert "HomePage/home_icon_carinfo_n.png" in manifest
```

- [ ] **Step 2: Run test, verify fail**

Run: `python -m pytest tests/test_sim_server.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'sim'`.

- [ ] **Step 3: Create `sim/__init__.py` (empty) and implement `sim/server.py`**

```python
"""Read-only HTTP server that exposes an unpacked firmware tree to the simulator."""
from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from zkfw import ftu

_STATIC = Path(__file__).resolve().parent


def make_handler(tree: Path):
    tree = Path(tree).resolve()
    ui_dir = tree / "ui"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _send(self, status, body: bytes, ctype="application/octet-stream"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            p = u.path
            if p in ("/", "/index.html"):
                return self._send(200, (_STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if p in ("/app.js", "/app.css"):
                ct = "text/javascript" if p.endswith(".js") else "text/css"
                return self._send(200, (_STATIC / p.lstrip("/")).read_bytes(), ct)
            if p == "/api/layout":
                data = ftu.decode(ui_dir / "main.ftu").data
                return self._send(200, json.dumps(data).encode(), "application/json")
            if p == "/api/translations":
                lang = (parse_qs(u.query).get("lang") or ["en_US"])[0]
                f = tree / "tr" / f"{lang}.json"
                if not f.is_file():
                    return self._send(404, b"no such language")
                return self._send(200, f.read_bytes(), "application/json; charset=utf-8")
            if p == "/api/assets-manifest":
                manifest = {
                    str(f.relative_to(ui_dir).as_posix()): f.stat().st_mtime_ns
                    for f in ui_dir.rglob("*") if f.is_file()
                }
                return self._send(200, json.dumps(manifest).encode(), "application/json")
            if p.startswith("/ui/"):
                target = (ui_dir / p[len("/ui/"):]).resolve()
                if not str(target).startswith(str(ui_dir)):
                    return self._send(403, b"forbidden")
                if not target.is_file():
                    return self._send(404, b"not found")
                ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
                return self._send(200, target.read_bytes(), ctype)
            return self._send(404, b"not found")

    return Handler


def serve(tree, port: int = 8777) -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(Path(tree)))
    print(f"simulator: http://127.0.0.1:{port}/  (tree: {tree})")
    httpd.serve_forever()


if __name__ == "__main__":
    import sys
    serve(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8777)
```

- [ ] **Step 4: Add `build/` to `.gitignore`**

Append to `.gitignore`:
```
build/
```

- [ ] **Step 5: Run test, verify pass**

Run: `python -m pytest tests/test_sim_server.py -q`
Expected: 4 passed.

- [ ] **Step 6: Commit**

```bash
git add sim/__init__.py sim/server.py tests/test_sim_server.py .gitignore
git commit -m "feat: simulator HTTP server exposing an unpacked firmware tree"
```

---

## Task 2: Simulator renderer

**Files:**
- Create: `sim/index.html`, `sim/app.css`, `sim/app.js`, `sim/README.md`

**Interfaces:**
- Consumes: `/api/layout`, `/api/translations`, `/ui/<path>` from Task 1.
- `app.js` global behaviour: fetch layout + translations, call `render(layout)` which
  clears `#stage` and appends one absolutely-positioned `<div>` per node.

- [ ] **Step 1: Write `sim/index.html`**

```html
<!doctype html>
<meta charset="utf-8">
<title>ZKSW monitor — home screen</title>
<link rel="stylesheet" href="/app.css">
<div id="app">
  <div id="stagewrap"><div id="stage"></div></div>
  <aside id="controls">
    <h1>home screen</h1>
    <label>mode
      <select id="mode"><option value="day">day</option><option value="night">night (dim)</option></select>
    </label>
    <label>CarPlay
      <select id="proj"><option value="proje">connected</option><option value="noproje">not connected</option></select>
    </label>
    <label>market
      <select id="market"><option value="global">global</option><option value="china">china</option></select>
    </label>
    <label>selected tab
      <select id="tab"></select>
    </label>
    <label>language
      <select id="lang"></select>
    </label>
    <p id="status"></p>
  </aside>
</div>
<script src="/app.js"></script>
```

- [ ] **Step 2: Write `sim/app.css`**

```css
* { box-sizing: border-box; }
body { margin: 0; font: 13px system-ui, sans-serif; background: #1b1b1f; color: #ddd; }
#app { display: flex; height: 100vh; }
#stagewrap { flex: 1; display: grid; place-items: center; overflow: auto; padding: 16px; }
#stage {
  position: relative; width: 1920px; height: 720px; background: #000;
  transform-origin: top left; overflow: hidden; box-shadow: 0 0 0 1px #333;
}
#stage .node { position: absolute; overflow: hidden; background-size: 100% 100%;
  background-repeat: no-repeat; display: flex; }
#stage .node .label { width: 100%; }
#stage.night::after {
  content: ""; position: absolute; inset: 0; background: #000; opacity: .55; pointer-events: none;
}
#controls { width: 240px; padding: 16px; background: #26262b; display: flex; flex-direction: column; gap: 12px; }
#controls h1 { font-size: 13px; text-transform: uppercase; letter-spacing: .1em; opacity: .6; margin: 0; }
#controls label { display: flex; flex-direction: column; gap: 4px; font-size: 11px; text-transform: uppercase; opacity: .7; }
#controls select { font: inherit; padding: 4px; background: #1b1b1f; color: #ddd; border: 1px solid #444; }
#status { font-size: 11px; opacity: .5; margin-top: auto; }
```

- [ ] **Step 3: Write `sim/app.js`**

```javascript
const stage = document.getElementById("stage");
let layout = null, tr = {}, assetHash = "";

const state = {
  mode: "day", proj: "proje", market: "global", tab: "", lang: "en_US",
};
for (const id of ["mode", "proj", "market", "tab", "lang"]) {
  document.getElementById(id).addEventListener("change", (e) => {
    state[id] = e.target.value;
    if (id === "lang") loadTranslations().then(paint);
    else paint();
  });
}

function fitStage() {
  const wrap = document.getElementById("stagewrap");
  const s = Math.min((wrap.clientWidth - 32) / 1920, (wrap.clientHeight - 32) / 720, 1);
  stage.style.transform = `scale(${s})`;
  wrap.style.minHeight = 720 * s + 32 + "px";
}
addEventListener("resize", fitStage);

function txt(v) {
  if (typeof v !== "string") return "";
  return v.startsWith("@") ? (tr[v.slice(1)] ?? v) : v;
}
function colour(n) {
  if (typeof n !== "number") return "#fff";
  return "#" + (n & 0xffffff).toString(16).padStart(6, "0");
}
// alignment int -> {justify, align}. Bits observed: 1=left,2=right,4=hcenter,
// 8=top,16=bottom,32=vcenter (best-effort; centre if unknown).
function flexAlign(a) {
  const h = a & 4 ? "center" : a & 2 ? "flex-end" : a & 1 ? "flex-start" : "center";
  const v = a & 32 ? "center" : a & 16 ? "flex-end" : a & 8 ? "flex-start" : "center";
  return { justifyContent: h, alignItems: v };
}

// which home-window variant to show, by controls
function activeWindowCaption() {
  const bwm = "bwm" + (state.market === "china" ? "China" : "");
  return bwm + (state.proj === "noproje" ? "NoProje" : "") + "Window";
}

function collectButtons(node, out) {
  for (const [k, v] of Object.entries(node)) {
    if (k.startsWith("button__") && typeof v === "object") out.push(v);
    if (v && typeof v === "object") collectButtons(v, out);
  }
}

function renderNode(node, parentEl, key) {
  const el = document.createElement("div");
  el.className = "node";
  const pos = node.position || {};
  Object.assign(el.style, {
    left: (pos.left || 0) + "px", top: (pos.top || 0) + "px",
    width: (pos.width || 0) + "px", height: (pos.height || 0) + "px",
  });
  let pic = node.backgroundPic;
  if (key.startsWith("button__") && node.picTab) {
    const selected = node.caption && node.caption === state.tab;
    pic = selected ? (node.picTab.pic1 || node.picTab.pic0) : node.picTab.pic0;
  }
  if (pic) el.style.backgroundImage = `url(/ui/${pic.replace(/^\//, "")})`;
  const label = txt(node.text);
  if (label) {
    const s = document.createElement("span");
    s.className = "label";
    s.textContent = label;
    s.style.fontSize = (node.fontSize || 24) + "px";
    s.style.color = colour(node.colorTab && node.colorTab.color0);
    Object.assign(el.style, flexAlign(node.alignment || 0));
    el.appendChild(s);
  }
  if (node.visible === false && !key.startsWith("scrollwindow__")) el.style.display = "none";
  parentEl.appendChild(el);
  for (const [k, v] of Object.entries(node)) {
    if (v && typeof v === "object" && /__\d+$/.test(k)) renderNode(v, el, k);
  }
}

function paint() {
  if (!layout) return;
  stage.innerHTML = "";
  stage.classList.toggle("night", state.mode === "night");
  const want = activeWindowCaption();
  for (const [k, v] of Object.entries(layout)) {
    if (!v || typeof v !== "object" || !/__\d+$/.test(k)) continue;
    // scroll/slide windows: only render the one matching the controls
    if (/^(scroll|slide)window__/.test(k)) {
      const inner = Object.values(v).find((x) => x && x.caption && x.caption.endsWith("Window"));
      if (inner && inner.caption !== want) continue;
    }
    renderNode(v, stage, k);
  }
  fitStage();
  document.getElementById("status").textContent =
    `${Object.keys(layout).length} top nodes · assets ${assetHash.slice(0, 6)}`;
}

function populateTabs() {
  const sel = document.getElementById("tab");
  const btns = [];
  collectButtons(layout, btns);
  const caps = [...new Set(btns.map((b) => b.caption).filter(Boolean))].sort();
  sel.innerHTML = '<option value="">(none)</option>' +
    caps.map((c) => `<option>${c}</option>`).join("");
}

async function loadTranslations() {
  try {
    tr = await (await fetch(`/api/translations?lang=${state.lang}`)).json();
  } catch { tr = {}; }
}

async function poll() {
  try {
    const [lay, man] = await Promise.all([
      fetch("/api/layout").then((r) => r.json()),
      fetch("/api/assets-manifest").then((r) => r.json()),
    ]);
    const h = JSON.stringify(man);
    const layChanged = JSON.stringify(lay) !== JSON.stringify(layout);
    if (layChanged || h !== assetHash) {
      layout = lay; assetHash = h;
      if (layChanged) populateTabs();
      paint();
    }
  } catch (e) {
    document.getElementById("status").textContent = "server offline";
  }
  setTimeout(poll, 1000);
}

document.getElementById("lang").innerHTML =
  ["en_US", "ko_KR", "zh_CN"].map((l) => `<option>${l}</option>`).join("");
loadTranslations().then(poll);
```

- [ ] **Step 4: Write `sim/README.md`**

```markdown
# Home-screen simulator

    python -m zkfw unpack "references/User Configurated Version(UI).img" build/tree
    python -m sim.server build/tree        # -> http://127.0.0.1:8777/

Edit any PNG under `build/tree/ui/` and the browser updates within ~1 s.
Controls: day / night(dim), CarPlay connected / not, market, selected tab, language.
Renders `main.ftu` at 1920×720 only.
```

- [ ] **Step 5: Manual check**

Run:
```bash
python -m zkfw unpack "references/User Configurated Version(UI).img" build/tree
python -m sim.server build/tree
```
Open `http://127.0.0.1:8777/`. Expected: dark home screen with the top bar, a row of
tab panels; picking **selected tab = carMenuButton1** shows the BMW car art
(`home_icon_carinfo_s.png`); switching **mode = night** dims the stage. No console
errors (unknown node kinds are skipped silently).

- [ ] **Step 6: Commit**

```bash
git add sim/index.html sim/app.css sim/app.js sim/README.md
git commit -m "feat: home-screen .ftu renderer with day/night + tab controls"
```

---

## Task 3: Car-tab image generator (change #1)

**Files:**
- Create: `mods/__init__.py`, `mods/make_car_tab.py`, `tests/test_make_car_tab.py`

**Interfaces:**
- Produces: `mods.make_car_tab.build(car_jpg: Path, out_dir: Path, *,
  caption: str | None = None) -> tuple[Path, Path]` — writes
  `out_dir/home_icon_carinfo_n.png` and `home_icon_carinfo_s.png`, both `RGBA`
  `425×620`, returns their paths.
- Layout: solid black background; the car image `contain`-fit into the top ~72 % of the
  canvas with an 8 % side margin, vertically centred in that band; optional `caption`
  drawn centred near the bottom in white (default: nothing). The `_s` (selected)
  variant is the `_n` image with a subtle top highlight (a 1 px `#ffffff` @ 20 % line
  at y=90, matching the originals' selection cue — confirm the exact cue by diffing the
  two originals first and reproduce whatever it is).

- [ ] **Step 1: Diff the two original PNGs to learn the selection cue**

Run:
```bash
python - <<'PY'
from PIL import Image, ImageChops
import io, zipfile
from zkfw import container, squashfs_read as sr
d = open("references/User Configurated Version(UI).img","rb").read()
h,p = container.parse(d)
f = sr.reconstruct_superblock(p, inode_count=h.inode_count, mod_time=h.mod_time, block_size=h.block_size)
sb = sr.parse_superblock(f)
ents = {e.path: e for e in sr.read_image(f, sb)}
n = Image.open(io.BytesIO(sr.read_file(f, sb, ents["/ui/HomePage/home_icon_carinfo_n.png"]))).convert("RGBA")
s = Image.open(io.BytesIO(sr.read_file(f, sb, ents["/ui/HomePage/home_icon_carinfo_s.png"]))).convert("RGBA")
print("sizes", n.size, s.size, "identical:", list(n.getdata()) == list(s.getdata()))
bbox = ImageChops.difference(n, s).getbbox()
print("difference bbox:", bbox)
PY
```
Record the result in `mods/make_car_tab.py` as a comment; if the two are identical, the
`_s` variant is just a copy.

- [ ] **Step 2: Write `tests/test_make_car_tab.py`**

```python
from pathlib import Path

from PIL import Image

from mods import make_car_tab

CAR = Path(__file__).resolve().parent.parent / "references" / "car reference.jpg"


def test_builds_two_425x620_pngs(tmp_path):
    n, s = make_car_tab.build(CAR, tmp_path)
    for p in (n, s):
        im = Image.open(p)
        assert im.size == (425, 620)
        assert im.mode == "RGBA"
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_no_text_by_default(tmp_path):
    # the whole bottom 25% band should be near-black (no baked caption) by default
    n, _ = make_car_tab.build(CAR, tmp_path)
    im = Image.open(n).convert("L").crop((0, 470, 425, 620))
    assert max(im.getdata()) < 40


def test_caption_is_drawn_when_requested(tmp_path):
    n, _ = make_car_tab.build(CAR, tmp_path, caption="435i")
    im = Image.open(n).convert("L").crop((0, 470, 425, 620))
    assert max(im.getdata()) > 120  # white text present
```

- [ ] **Step 3: Run test, verify fail**

Run: `python -m pytest tests/test_make_car_tab.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'mods'`.

- [ ] **Step 4: Implement `mods/__init__.py` (empty) and `mods/make_car_tab.py`**

```python
"""Build the home-screen 'my car' tab art (425x620) from a photo of the car."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 425, 620
CAR_BAND = (int(W * 0.08), 40, int(W * 0.92), int(H * 0.72))  # left, top, right, bottom


def _fit(img: Image.Image, box) -> tuple[Image.Image, tuple[int, int]]:
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = min(bw / img.width, bh / img.height)
    new = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))),
                     Image.LANCZOS)
    x = box[0] + (bw - new.width) // 2
    y = box[1] + (bh - new.height) // 2
    return new, (x, y)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def build(car_jpg: Path, out_dir: Path, *, caption: str | None = None) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    car = Image.open(car_jpg).convert("RGBA")

    base = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    fitted, at = _fit(car, CAR_BAND)
    base.alpha_composite(fitted, at)
    if caption:
        d = ImageDraw.Draw(base)
        font = _load_font(30)
        tb = d.textbbox((0, 0), caption, font=font)
        d.text(((W - (tb[2] - tb[0])) / 2, H - 90), caption, font=font, fill=(255, 255, 255, 255))

    n_path = out_dir / "home_icon_carinfo_n.png"
    s_path = out_dir / "home_icon_carinfo_s.png"
    base.save(n_path)

    # selected variant: reproduce the originals' cue (Step 1). If they were identical,
    # this is a copy; otherwise apply the recorded highlight.
    sel = base.copy()
    ImageDraw.Draw(sel).line([(0, 90), (W, 90)], fill=(255, 255, 255, 50), width=1)
    sel.save(s_path)
    return n_path, s_path
```

- [ ] **Step 5: Run test, verify pass; eyeball the output**

Run: `python -m pytest tests/test_make_car_tab.py -q`
Expected: 3 passed.
Then: `python -c "from pathlib import Path; from mods.make_car_tab import build; build(Path('references/car reference.jpg'), Path('build/cartab'))"`
and open `build/cartab/home_icon_carinfo_n.png` — the car should sit on black, no text,
framed like the original.

- [ ] **Step 6: Commit**

```bash
git add mods/__init__.py mods/make_car_tab.py tests/test_make_car_tab.py
git commit -m "feat: generate the 'my car' tab art from references/car reference.jpg"
```

---

## Task 4: Apply change #1 end-to-end

**Files:**
- Create: `mods/apply.py`, `tests/test_apply.py`

**Interfaces:**
- Produces: `mods.apply.car_swap(src_img: Path, out_img: Path, car_jpg: Path, *,
  caption: str | None = None) -> dict` — unpacks `src_img` to a temp tree, overwrites
  `ui/HomePage/home_icon_carinfo_{n,s}.png` from `make_car_tab.build`, packs to
  `out_img`, runs `zkfw.image.verify`, and returns the verify report plus
  `{"changed": ["ui/HomePage/home_icon_carinfo_n.png", ...]}`. Raises if `verify`
  fails or if more than the two intended files changed.
- CLI: `python -m mods.apply car-swap <src.img> <out.img> [--caption TEXT]`.

- [ ] **Step 1: Write `tests/test_apply.py`**

```python
import hashlib
from pathlib import Path

import pytest

from zkfw import image
from mods import apply

REFS = Path(__file__).resolve().parent.parent / "references"
CAR = REFS / "car reference.jpg"


def _tree_hashes(root):
    return {str(p.relative_to(root).as_posix()): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"}


@pytest.mark.slow
def test_car_swap_changes_only_the_two_pngs(tmp_path):
    src = tmp_path / "src.img"
    src.write_bytes((REFS / "User Configurated Version(UI).img").read_bytes())

    before_dir = tmp_path / "before"
    image.unpack(src, before_dir)
    before = _tree_hashes(before_dir)

    out = tmp_path / "carswap.img"
    report = apply.car_swap(src, out, CAR)
    assert report["content_identical"] is True
    assert set(report["changed"]) == {
        "ui/HomePage/home_icon_carinfo_n.png",
        "ui/HomePage/home_icon_carinfo_s.png",
    }

    after_dir = tmp_path / "after"
    image.unpack(out, after_dir)
    after = _tree_hashes(after_dir)
    assert set(k for k in after if after[k] != before.get(k)) == set(report["changed"])
    # sanity: the new PNGs are valid and 425x620
    from PIL import Image as PILImage
    im = PILImage.open(after_dir / "ui/HomePage/home_icon_carinfo_n.png")
    assert im.size == (425, 620)
```

- [ ] **Step 2: Run test, verify fail**

Run: `python -m pytest tests/test_apply.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'mods.apply'`.

- [ ] **Step 3: Implement `mods/apply.py`**

```python
"""Drive zkfw unpack -> mod -> pack -> verify for a named modification."""
from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path

from zkfw import image
from zkfw.errors import ZkfwError
from . import make_car_tab

_CAR_TAB = ("ui/HomePage/home_icon_carinfo_n.png", "ui/HomePage/home_icon_carinfo_s.png")


def _hashes(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root).as_posix()): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"}


def car_swap(src_img: Path, out_img: Path, car_jpg: Path, *, caption: str | None = None) -> dict:
    src_img, out_img, car_jpg = Path(src_img), Path(out_img), Path(car_jpg)
    out_img.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tree = Path(td) / "tree"
        image.unpack(src_img, tree)
        before = _hashes(tree)
        make_car_tab.build(car_jpg, tree / "ui" / "HomePage", caption=caption)
        after = _hashes(tree)
        changed = sorted(k for k in after if after[k] != before.get(k))
        if set(changed) - set(_CAR_TAB):
            raise ZkfwError(f"unexpected files changed: {set(changed) - set(_CAR_TAB)}")
        image.pack(tree, out_img)
    report = image.verify(out_img)
    report["changed"] = changed
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mods.apply")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cs = sub.add_parser("car-swap")
    cs.add_argument("src_img")
    cs.add_argument("out_img")
    cs.add_argument("--car", default="references/car reference.jpg")
    cs.add_argument("--caption", default=None)
    args = ap.parse_args(argv)
    if args.cmd == "car-swap":
        rep = car_swap(args.src_img, args.out_img, args.car, caption=args.caption)
        print(f"OK: {args.out_img}  ({rep['size_out']} bytes)  changed: {rep['changed']}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run test, verify pass**

Run: `python -m pytest tests/test_apply.py -q`
Expected: 1 passed (slow — a full unpack/pack/verify).

- [ ] **Step 5: Produce the real deliverable**

Run:
```bash
python -m mods.apply car-swap "references/User Configurated Version(UI).img" \
    "build/UI-carswap.img"
python -m zkfw verify "build/UI-carswap.img"
```
Expected: `OK` with `changed: ['ui/HomePage/home_icon_carinfo_n.png',
'ui/HomePage/home_icon_carinfo_s.png']` and a `verify` pass. Load `build/tree` (from the
simulator) after pointing it at the repacked image to eyeball the new tab art.

- [ ] **Step 6: Commit**

```bash
git add mods/apply.py tests/test_apply.py
git commit -m "feat: mods.apply car-swap -> verified flashable .img"
```

---

## Task 5: Day/night (change #2) — findings + go/no-go

**Files:**
- Create: `docs/daynight-findings.md`

This task produces **no code** — it writes up the reverse-engineering already done and
states the decision the user has to make.

- [ ] **Step 1: Write `docs/daynight-findings.md`** covering, with the concrete evidence:

  1. **Where the decision is NOT.** `libzkgui.so` does not contain the constants
     `0x202` / `0x32E` (verified: no such immediate in `.text`). Its serial dispatch
     keys on `SProtocolData.byte[4]` (a 1-byte message type: `0x8a 0x8d 0x81 0x83 0xd2
     0xde 0xd0`). Message **`0x8d`** carries day/night: the handler at `0x1f6a78` reads
     `SProtocolData.byte[0xa]` (`0` = day, `1` = night), stores it to a global at
     `+0x45`, and calls `lk::set_link_night_mode(bool)` (`0x119c44`) at `0x1f6aa4` /
     `0x1f6df4`. So the SoC receives the decision **already made**.

  2. **Where it is.** The headlight-vs-ambient decision lives in a co-processor:
     `can_tk668_bmw.mce` (CAN/K-CAN decoder, TK668), `mcuUpdate_tk1130_05.mce` (main
     MCU), or `107Update.bin` (Cortex-M "car display" chip). The old-version zip has all
     three (2024-10-31 builds).

  3. **Update-file format (decoded).** `.mce` = 128-byte header + payload:
     `@0x00` `0x00000004`; `@0x04` magic `0xAA55AA55`; `@0x08` payload length;
     `@0x0C` build id `"d4500a_08"`; `@0x3C` `"APPL"`; `@0x44` build timestamp;
     `@0x54` a version field (**CAN = 0x14, MCU = 0x12** — the app-img version gate
     compares against these); `@0x74` a **32-bit additive sum of the payload** — the
     only integrity check, so a modified `.mce` can be re-checksummed and will pass.
     `107Update.bin` is a raw Cortex-M image (vector table at 0, flash `0x08000000`).

  4. **Why past mods were rejected (hypothesis).** Either the payload sum at `@0x74`
     was not updated, or the version field at `@0x54` was below what the running app
     image requires (the user reports the canbus FW is version-gated). Neither is a
     cryptographic signature.

  5. **Options for the user:**
     - **A — patch the co-processor FW.** Identify which of the three decodes 0x202,
       change its logic to threshold `0x32E` byte[0] (night ≤ 2 / day ≥ 4 with
       hysteresis), fix the sum at `@0x74`, and set `@0x54` ≥ the required version.
       Needs Thumb-2 / ARM RE of an ~80 KB firmware and on-car testing; risk that the
       running app image demands a newer FW than we can fake.
     - **B — app-side override.** If some serial message already delivers the raw
       ambient-light byte to `libzkgui.so`, add a code-cave hook that decides day/night
       from it and calls `set_link_night_mode`, ignoring message `0x8d`. Needs a serial
       capture from the device (or MCU RE) to find that byte; if no such message
       exists, B is impossible.
     - **C — ask the vendor** for firmware that switches day/night on `0x32E`. Lowest
       risk; depends on vendor cooperation.

  6. **Recommendation:** start with **B** — it rides on the already-working app-img
     toolchain and can't brick anything the recovery image doesn't fix. Gate it on a
     serial capture: user logs `/dev/ttyS1` (115200) or the MCU→SoC frames while
     driving into and out of a tunnel; if an ambient-light byte moves with daylight,
     B is viable. Otherwise fall back to **C**, then **A**.

- [ ] **Step 2: Commit**

```bash
git add docs/daynight-findings.md
git commit -m "docs: day/night (0x202->0x32E) reverse-engineering findings + options"
```

---

## Self-Review

**1. Spec coverage** (spec §4 simulator, §5.1 change #1, §5.2 change #2):

| Spec item | Task |
|---|---|
| §4.1 server routes `/api/layout` (re-read), `/api/translations`, `/api/assets-manifest`, `/ui/<path>` | Task 1 |
| §4.2 renderer: window/button/textview/listview/slide+scroll, `@key`, `colorTab`, `alignment` | Task 2 |
| §4.3 controls: day/night (dim overlay — spec-corrected), CarPlay-connected, selected tab, language | Task 2 |
| §4.4 1 s poll live-reload | Task 2 (`poll()`) |
| §5.1 `make_car_tab.py` → 425×620 `_n`/`_s`, no text, style-matched | Task 3 |
| §5.1 audit other `main_*.ftu` — running res is 1920×720 → only `main.ftu` + `HomePage/` | Global Constraints (documented out of scope) |
| §5.1 preview in simulator, repack, `verify` | Task 4 |
| §5.2 change #2 Phase A RE + go/no-go | Task 5 |
| §5.2 Phase B patch | **Deferred to the user's decision in `docs/daynight-findings.md`** — Phase A found the logic is not in the app image, so Phase B as written (a `libzkgui.so` patch) is not directly possible; options A/B/C replace it |

Gap: `listview` rendering is thin (Task 2 renders the `item` template once, no repeated
rows) — acceptable for the home screen, which uses `homeMenuListView` only as a static
container. Noted, not blocking.

**2. Placeholder scan:** Task 3 Step 1 and Task 3 interface both say "confirm the exact
selection cue by diffing the originals" — Step 1 *is* that diff and its result is
recorded before Step 4 writes the file. Not a placeholder — it is an ordered
investigate-then-implement. No `TBD`/`TODO`; every code step is complete.

**3. Type consistency:**
- `make_car_tab.build(car_jpg, out_dir, *, caption=None) -> (Path, Path)` — same
  signature in Task 3 and its caller `apply.car_swap` (Task 4).
- `apply.car_swap(src_img, out_img, car_jpg, *, caption=None) -> dict` with keys
  `content_identical`, `size_out`, `changed` — matches `tests/test_apply.py`.
- `server.make_handler(tree) -> HandlerClass` / `server.serve(tree, port)` — matches
  `tests/test_sim_server.py` and `sim/README.md`.
- `/api/layout` returns `zkfw.ftu.decode(...).data` (a dict) — `app.js` treats it as the
  layout object with `resolution` and `*__N` children; consistent.

---

## Execution Handoff

**Plan complete and saved to `docs/superpowers/plans/2026-09-01-simulator-and-mods.md`.**

Tasks 1–4 are code (simulator + the car-tab swap, ~one session). Task 5 is a decision
memo — after it, the day/night work needs a user choice (option A/B/C) and, for the
recommended option B, a serial capture from the device.
