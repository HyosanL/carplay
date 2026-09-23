"""Headless PNG snapshot of the home screen — same layout rules as sim/app.js.

The top bar comes from main.ftu (headWindow); the tab row is the configured menu
(sim/menu.py), not the raw .ftu button order.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from zkfw import ftu

from . import menu

_STAGE = (1920, 720)
_NODE_RE = re.compile(r"__\d+$")


def _load_font(size: int):
    for name in ("DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(tree: str | Path, out_png: str | Path, *, mode: str = "day",
           lang: str = "en_US", page: str = "1", selected: int | None = None,
           submenu: str | None = None) -> Path:
    tree = Path(tree)
    ui = tree / "ui"
    layout = ftu.decode(ui / "main.ftu").data
    tr_path = tree / "tr" / f"{lang}.json"
    tr = json.loads(tr_path.read_text(encoding="utf-8")) if tr_path.is_file() else {}

    stage = Image.new("RGBA", _STAGE, (0, 0, 0, 255))
    draw = ImageDraw.Draw(stage)

    def asset(rel: str):
        fp = ui / rel.lstrip("/")
        return Image.open(fp).convert("RGBA") if fp.is_file() else None

    def text(v):
        if not isinstance(v, str):
            return ""
        return tr.get(v[1:], v) if v.startswith("@") else v

    # --- top bar from main.ftu headWindow (force it visible; its children keep their flags) ---
    def node(n: dict, ox: int, oy: int, force: set) -> None:
        if n.get("visible") is False and n.get("caption") not in force:
            return
        pos = n.get("position", {})
        x, y = ox + pos.get("left", 0), oy + pos.get("top", 0)
        w, h = pos.get("width", 0), pos.get("height", 0)
        pic = n.get("backgroundPic") or (n.get("picTab") or {}).get("pic0")
        if pic and w and h:
            im = asset(pic)
            if im:
                stage.alpha_composite(im.resize((w, h)), (x, y))
        t = text(n.get("text"))
        if t and w:
            col = (n.get("colorTab") or {}).get("color0", 0xFFFFFF)
            draw.text((x + 10, y + h / 2 - 12), t, font=_load_font(n.get("fontSize", 22)),
                      fill=((col >> 16) & 255, (col >> 8) & 255, col & 255, 255))
        for k, v in n.items():
            if isinstance(v, dict) and _NODE_RE.search(k):
                node(v, x, y, force)

    for k, v in layout.items():
        if isinstance(v, dict) and v.get("caption") == "HomeBgWindow":
            for kk, vv in v.items():
                if isinstance(vv, dict) and vv.get("caption") == "headWindow":
                    node(vv, 0, 0, {"headWindow"})

    # --- tab row: the configured menu ---
    tiles = menu.SUBMENUS[submenu] if submenu else [(lbl, art) for lbl, art, _ in menu.page(page)]
    for i, entry in enumerate(tiles):
        label, art = entry[0], entry[1]
        variant = "s" if selected == i else "n"
        im = asset(f"HomePage/{art}_{variant}.png") or asset(f"HomePage/{art}.png")
        x = menu.TILE_X0 + i * menu.TILE_PITCH
        if im:
            stage.alpha_composite(im.resize((menu.TILE_W, menu.TILE_H)), (x, menu.TILE_Y))
        draw.text((x + 24, menu.TILE_Y + 20), label, font=_load_font(30), fill=(235, 235, 235, 255))

    if mode == "night":
        stage.alpha_composite(Image.new("RGBA", _STAGE, (0, 0, 0, 140)))

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    stage.convert("RGB").save(out_png)
    return out_png


if __name__ == "__main__":
    import sys

    render(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "home.png")
