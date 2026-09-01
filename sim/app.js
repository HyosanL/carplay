const stage = document.getElementById("stage");
let layout = null, tr = {}, assetHash = "";

const state = { mode: "day", proj: "proje", market: "global", tab: "", lang: "en_US" };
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
// alignment int -> flex. Bits (best-effort): 1=left 2=right 4=hcenter 8=top 16=bottom 32=vcenter.
function flexAlign(a) {
  const h = a & 4 ? "center" : a & 2 ? "flex-end" : a & 1 ? "flex-start" : "center";
  const v = a & 32 ? "center" : a & 16 ? "flex-end" : a & 8 ? "flex-start" : "flex-end";
  return { justifyContent: h, alignItems: v };
}

// The layout marks nearly everything visible:false; libzkgui shows things at runtime.
// We re-create the home screen: the background window, the top bar, and one of the four
// bwm tab carousels chosen by the CarPlay/market controls.
function bwmBase() {
  return "bwm" + (state.market === "china" ? "China" : "") +
    (state.proj === "noproje" ? "NoProje" : "");
}
function forceShown() {
  return new Set(["HomeBgWindow", "headWindow", bwmBase() + "ScrollWindow", bwmBase() + "Window"]);
}

function collectButtons(node, out) {
  for (const [k, v] of Object.entries(node)) {
    if (k.startsWith("button__") && v && typeof v === "object") out.push(v);
    if (v && typeof v === "object") collectButtons(v, out);
  }
}

function renderNode(node, parentEl, key, force) {
  const shown = force;
  if (node.visible === false && !shown.has(node.caption)) return;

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
  if (pic) el.style.backgroundImage = `url(/ui/${String(pic).replace(/^\//, "")})`;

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
  parentEl.appendChild(el);
  for (const [k, v] of Object.entries(node)) {
    if (v && typeof v === "object" && /__\d+$/.test(k)) renderNode(v, el, k, shown);
  }
}

function paint() {
  if (!layout) return;
  stage.innerHTML = "";
  stage.classList.toggle("night", state.mode === "night");
  const force = forceShown();
  const wantScroll = bwmBase() + "ScrollWindow";

  for (const [k, v] of Object.entries(layout)) {
    if (!v || typeof v !== "object" || !/__\d+$/.test(k)) continue;
    if (v.caption === "HomeBgWindow") { renderNode(v, stage, k, force); continue; }
    if (/^scrollwindow__/.test(k)) {
      if (v.caption === wantScroll) renderNode(v, stage, k, force);
      continue;
    }
    // slidewindows, MenuWindow, linkTipsWindow, homeMenuListView belong to other screens
  }
  fitStage();
  document.getElementById("status").textContent =
    `${bwmBase()} · ${Object.keys(layout).length} top nodes · assets ${assetHash.slice(0, 6)}`;
}

function populateTabs() {
  const sel = document.getElementById("tab");
  const btns = [];
  collectButtons(layout, btns);
  const caps = [...new Set(btns.map((b) => b.caption).filter(Boolean))].sort();
  const prev = state.tab;
  sel.innerHTML = '<option value="">(none)</option>' +
    caps.map((c) => `<option${c === prev ? " selected" : ""}>${c}</option>`).join("");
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
      layout = lay;
      assetHash = h;
      if (layChanged) populateTabs();
      paint();
    }
  } catch {
    document.getElementById("status").textContent = "server offline";
  }
  setTimeout(poll, 1000);
}

document.getElementById("lang").innerHTML =
  ["en_US", "ko_KR", "zh_CN"].map((l) => `<option>${l}</option>`).join("");
loadTranslations().then(poll);
