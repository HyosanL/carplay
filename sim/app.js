// The home-screen menu is configured at runtime by the device (the modder's phone
// editor), not stored in main.ftu. This mirrors the user's editor screenshot.
const PAGES = {
  "1": [
    ["My BMW", "home_icon_carinfo"],
    ["Navigation", "home_icon_zlink"],
    ["Connected Drive", "home_icon_carlife"],
    ["Dash Board", "home_icon_dashboard"],
  ],
  "2": [
    ["Media", "carlife"],
    ["EQ", "home_sound"],
    ["Style", "home_bg"],
    ["Settings", "home_icon_dvr"],
  ],
};
const SUBMENUS = {
  navigation: [["Android Auto", "home_icon_androidauto"], ["Carplay", "home_icon_wiredcarplay"], ["Back", "home_icon_hicar"]],
  connecteddrive: [["Bluetooth", "home_icon_bluetooth"], ["Miracast", "home_icon_miracast"], ["Airplay", "home_icon_airplay"], ["Back", "home_icon_hicar"]],
  media: [["Music", "za_home_icon_music"], ["Video", "home_icon_hidvideo"], ["Back", "home_icon_hicar"]],
};
const TILE_X0 = 177, TILE_PITCH = 430, TILE_Y = 120, TILE_W = 425, TILE_H = 580;

const stage = document.getElementById("stage");
let layout = null, tr = {}, assetHash = "";
const state = { mode: "day", page: "1", selected: -1, lang: "en_US" };

for (const id of ["mode", "page", "lang"]) {
  const el = document.getElementById(id);
  if (!el) continue;
  el.addEventListener("change", (e) => {
    state[id] = e.target.value;
    if (id === "lang") loadTranslations().then(paint);
    else paint();
  });
}
document.getElementById("tab").addEventListener("change", (e) => {
  state.selected = Number(e.target.value);
  paint();
});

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
  return typeof n === "number" ? "#" + (n & 0xffffff).toString(16).padStart(6, "0") : "#fff";
}

// Render the top bar straight from main.ftu's headWindow (force it visible).
function renderFtuNode(node, parent, key, force) {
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
    s.style.fontSize = (node.fontSize || 22) + "px";
    s.style.color = colour(node.colorTab && node.colorTab.color0);
    s.style.alignSelf = "center";
    el.appendChild(s);
  }
  parent.appendChild(el);
  for (const [k, v] of Object.entries(node)) {
    if (v && typeof v === "object" && /__\d+$/.test(k)) renderFtuNode(v, el, k, force);
  }
}

function tile(label, art, selected, x) {
  const el = document.createElement("div");
  el.className = "node tile";
  Object.assign(el.style, { left: x + "px", top: TILE_Y + "px", width: TILE_W + "px", height: TILE_H + "px" });
  const v = selected ? "s" : "n";
  el.style.backgroundImage = `url(/ui/HomePage/${art}_${v}.png), url(/ui/HomePage/${art}.png)`;
  const s = document.createElement("span");
  s.className = "label";
  s.textContent = label;
  s.style.cssText = "position:absolute;left:24px;top:18px;font-size:30px;color:#ececec";
  el.appendChild(s);
  stage.appendChild(el);
}

function paint() {
  if (!layout) return;
  stage.innerHTML = "";
  stage.classList.toggle("night", state.mode === "night");

  for (const [k, v] of Object.entries(layout)) {
    if (v && typeof v === "object" && v.caption === "HomeBgWindow") {
      for (const [kk, vv] of Object.entries(v)) {
        if (vv && typeof vv === "object" && vv.caption === "headWindow") {
          renderFtuNode(vv, stage, kk, new Set(["headWindow"]));
        }
      }
    }
  }

  const tiles = PAGES[state.page] || PAGES["1"];
  tiles.forEach(([label, art], i) => tile(label, art, state.selected === i, TILE_X0 + i * TILE_PITCH));

  fitStage();
  document.getElementById("status").textContent =
    `page ${state.page} · assets ${assetHash.slice(0, 6)}`;
}

function populateTabs() {
  const sel = document.getElementById("tab");
  const tiles = PAGES[state.page] || PAGES["1"];
  sel.innerHTML = '<option value="-1">(none)</option>' +
    tiles.map(([l], i) => `<option value="${i}">${l}</option>`).join("");
}

async function loadTranslations() {
  try { tr = await (await fetch(`/api/translations?lang=${state.lang}`)).json(); }
  catch { tr = {}; }
}

async function poll() {
  try {
    const [lay, man] = await Promise.all([
      fetch("/api/layout").then((r) => r.json()),
      fetch("/api/assets-manifest").then((r) => r.json()),
    ]);
    const h = JSON.stringify(man);
    if (JSON.stringify(lay) !== JSON.stringify(layout) || h !== assetHash) {
      layout = lay;
      assetHash = h;
      populateTabs();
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
