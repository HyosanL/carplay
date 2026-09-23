// Interactive mock of the ZKSW home-screen navigation model.
// Not the real firmware (that's ARM libzkgui.so) — this reproduces the menu
// structure + the new "long-press ⌂ = screen off / tap = wake" gesture so the
// packed img's UI can be clicked through in a browser.

const PAGES = {
  "1": [
    ["My BMW", "home_icon_carinfo", { app: "My BMW" }],
    ["Navigation", "home_icon_zlink", { submenu: "navigation" }],
    ["Connected Drive", "home_icon_carlife", { submenu: "connecteddrive" }],
    ["Dash Board", "home_icon_dashboard", { app: "Dash Board" }],
  ],
  "2": [
    ["Media", "carlife", { submenu: "media" }],
    ["EQ", "home_sound", { app: "Equaliser" }],
    ["Style", "home_bg", { app: "Style" }],
    ["Settings", "home_icon_dvr", { app: "Settings" }],
  ],
};
const SUBMENUS = {
  navigation: [["Android Auto", "home_icon_androidauto", { app: "Android Auto" }],
               ["Carplay", "home_icon_wiredcarplay", { app: "CarPlay" }],
               ["Back", "home_icon_hicar", { back: true }]],
  connecteddrive: [["Bluetooth", "home_icon_bluetooth", { app: "Bluetooth" }],
                   ["Miracast", "home_icon_miracast", { app: "Miracast" }],
                   ["Airplay", "home_icon_airplay", { app: "AirPlay" }],
                   ["Back", "home_icon_hicar", { back: true }]],
  media: [["Music", "za_home_icon_music", { app: "Music" }],
          ["Video", "home_icon_hidvideo", { app: "Video" }],
          ["Back", "home_icon_hicar", { back: true }]],
};
const SUB_TITLE = { navigation: "Navigation", connecteddrive: "Connected Drive", media: "Media" };
const TILE_X0 = 177, TILE_PITCH = 430, TILE_Y = 120, TILE_W = 425, TILE_H = 580;
const HOME_HIT = { x: 0, y: 0, w: 160, h: 100 };
const BACK_HIT = { x: 1760, y: 4, w: 160, h: 96 };
const LONG_MS = 700;

const stage = document.getElementById("stage");
let layout = null, tr = {}, assetHash = "";
// view: {screen:'home'|'submenu'|'app'|'off', page, sub, appName, prev}
const state = { mode: "day", lang: "en_US", view: { screen: "home", page: "1" }, off: false };

document.getElementById("mode").addEventListener("change", (e) => { state.mode = e.target.value; paint(); });
document.getElementById("lang").addEventListener("change", (e) => { state.lang = e.target.value; loadTranslations().then(paint); });
document.getElementById("homebtn").addEventListener("click", () => goHome());

function fitStage() {
  const wrap = document.getElementById("stagewrap");
  const s = Math.min((wrap.clientWidth - 32) / 1920, (wrap.clientHeight - 32) / 720, 1);
  stage.style.transform = `scale(${s})`;
  wrap.style.minHeight = 720 * s + 32 + "px";
}
addEventListener("resize", fitStage);

function txt(v) { return typeof v === "string" ? (v.startsWith("@") ? (tr[v.slice(1)] ?? v) : v) : ""; }
function colour(n) { return typeof n === "number" ? "#" + (n & 0xffffff).toString(16).padStart(6, "0") : "#fff"; }

// ---------- navigation ----------
function goHome() { state.view = { screen: "home", page: "1" }; state.off = false; paint(); }
function setPage(p) { if (state.view.screen === "home") { state.view.page = p; paint(); } }
function openTile(meta) {
  const v = state.view;
  if (meta.back) { goHome(); return; }
  if (meta.submenu) { state.view = { screen: "submenu", sub: meta.submenu, prev: v }; }
  else if (meta.app) { state.view = { screen: "app", appName: meta.app, prev: v }; }
  paint();
}
function goBack() {
  if (state.view.prev) state.view = state.view.prev;
  else state.view = { screen: "home", page: "1" };
  paint();
}
function screenOff() { state.off = true; paint(); }
function wake() { state.off = false; paint(); }

// ---------- rendering ----------
function renderFtuNode(node, parent, force) {
  if (node.visible === false && !force.has(node.caption)) return;
  const el = document.createElement("div");
  el.className = "node";
  const p = node.position || {};
  Object.assign(el.style, { left: (p.left || 0) + "px", top: (p.top || 0) + "px", width: (p.width || 0) + "px", height: (p.height || 0) + "px" });
  const pic = node.backgroundPic || (node.picTab && node.picTab.pic0);
  if (pic) el.style.backgroundImage = `url(/ui/${String(pic).replace(/^\//, "")})`;
  const label = txt(node.text);
  if (label) {
    const s = document.createElement("span");
    s.className = "label";
    s.textContent = label;
    s.style.cssText = `font-size:${node.fontSize || 22}px;color:${colour(node.colorTab && node.colorTab.color0)};align-self:center`;
    el.appendChild(s);
  }
  parent.appendChild(el);
  for (const [k, v] of Object.entries(node))
    if (v && typeof v === "object" && /__\d+$/.test(k)) renderFtuNode(v, el, force);
}

function topBar() {
  for (const [, v] of Object.entries(layout || {})) {
    if (v && typeof v === "object" && v.caption === "HomeBgWindow")
      for (const [, vv] of Object.entries(v))
        if (vv && typeof vv === "object" && vv.caption === "headWindow")
          renderFtuNode(vv, stage, new Set(["headWindow"]));
  }
}

function hit(cls, r, onTap, onLong) {
  const el = document.createElement("div");
  el.className = "hit " + cls;
  Object.assign(el.style, { left: r.x + "px", top: r.y + "px", width: r.w + "px", height: r.h + "px" });
  let t = null, longFired = false;
  const down = () => { longFired = false; if (onLong) t = setTimeout(() => { longFired = true; onLong(); }, LONG_MS); };
  const up = () => { if (t) clearTimeout(t); t = null; if (!longFired && onTap) onTap(); };
  el.addEventListener("pointerdown", (e) => { e.preventDefault(); down(); });
  el.addEventListener("pointerup", (e) => { e.preventDefault(); up(); });
  el.addEventListener("pointerleave", () => { if (t) clearTimeout(t); t = null; });
  stage.appendChild(el);
}

function tileEl(label, art, sel, x, onTap) {
  const el = document.createElement("div");
  el.className = "node tile clickable";
  Object.assign(el.style, { left: x + "px", top: TILE_Y + "px", width: TILE_W + "px", height: TILE_H + "px" });
  el.style.backgroundImage = `url(/ui/HomePage/${art}_${sel ? "s" : "n"}.png), url(/ui/HomePage/${art}.png)`;
  const s = document.createElement("span");
  s.className = "label";
  s.textContent = label;
  s.style.cssText = `position:absolute;left:24px;top:18px;font-size:30px;color:${sel ? "#ffffff" : "#ececec"}`;
  el.appendChild(s);
  el.addEventListener("click", onTap);
  stage.appendChild(el);
}

function pageDots(page) {
  const wrap = document.createElement("div");
  wrap.className = "dots";
  ["1", "2"].forEach((p) => {
    const d = document.createElement("span");
    d.className = "dot" + (p === page ? " on" : "");
    d.addEventListener("click", () => setPage(p));
    wrap.appendChild(d);
  });
  stage.appendChild(wrap);
  for (const [c, p] of [["arrow left", "1"], ["arrow right", "2"]]) {
    const a = document.createElement("div");
    a.className = c;
    a.textContent = c.includes("left") ? "‹" : "›";
    a.addEventListener("click", () => setPage(p));
    stage.appendChild(a);
  }
}

function appScreen(title) {
  const d = document.createElement("div");
  d.className = "appscreen";
  d.innerHTML = `<div class="apptitle">${title}</div><div class="appsub">(mock screen — real UI is rendered by libzkgui on device)</div>`;
  stage.appendChild(d);
}

function paint() {
  if (!layout) return;
  stage.innerHTML = "";
  stage.classList.toggle("night", state.mode === "night");

  if (state.off) {
    const b = document.createElement("div");
    b.className = "blackout";
    b.addEventListener("pointerdown", (e) => { e.preventDefault(); wake(); });
    stage.appendChild(b);
    fitStage();
    document.getElementById("status").textContent = "screen off — tap to wake";
    return;
  }

  topBar();
  const v = state.view;

  if (v.screen === "home") {
    PAGES[v.page].forEach(([label, art, meta], i) =>
      tileEl(label, art, false, TILE_X0 + i * TILE_PITCH, () => openTile(meta)));
    pageDots(v.page);
  } else if (v.screen === "submenu") {
    const items = SUBMENUS[v.sub];
    const n = items.length;
    const x0 = (1920 - (n * TILE_W + (n - 1) * 20)) / 2;
    items.forEach(([label, art, meta], i) =>
      tileEl(label, art, false, x0 + i * (TILE_W + 20), () => openTile(meta)));
    const h = document.createElement("div");
    h.className = "crumb";
    h.textContent = SUB_TITLE[v.sub] || v.sub;
    stage.appendChild(h);
  } else if (v.screen === "app") {
    appScreen(v.appName);
  }

  // interactive top-bar hit zones (over the ftu art)
  hit("home", HOME_HIT, () => goHome(), () => screenOff());
  hit("back", BACK_HIT, () => goBack(), null);

  fitStage();
  document.getElementById("status").textContent =
    `${v.screen}${v.screen === "home" ? " p" + v.page : ""} · assets ${assetHash.slice(0, 6)}`;
}

async function loadTranslations() {
  try { tr = await (await fetch(`/api/translations?lang=${state.lang}`)).json(); } catch { tr = {}; }
}
async function poll() {
  try {
    const [lay, man] = await Promise.all([
      fetch("/api/layout").then((r) => r.json()),
      fetch("/api/assets-manifest").then((r) => r.json()),
    ]);
    const h = JSON.stringify(man);
    if (JSON.stringify(lay) !== JSON.stringify(layout) || h !== assetHash) {
      layout = lay; assetHash = h; paint();
    }
  } catch { document.getElementById("status").textContent = "server offline"; }
  setTimeout(poll, 1000);
}

document.getElementById("lang").innerHTML = ["en_US", "ko_KR", "zh_CN"].map((l) => `<option>${l}</option>`).join("");
loadTranslations().then(poll);
