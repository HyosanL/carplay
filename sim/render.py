"""Headless PNG snapshot of the home screen — same layout rules as sim/app.js.

Useful when you can't run the live server, and for before/after previews of a mod.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from zkfw import ftu

_STAGE = (1920, 720)
_NODE_RE = re.compile(r"__\d+$")


def _bwm_base(proj: str, market: str) -> str:
    return "bwm" + ("China" if market == "china" else "") + ("NoProje" if proj == "noproje" else "")


def _load_font(size: int):
    for name in ("DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(tree: str | Path, out_png: str | Path, *, mode: str = "day",
           proj: str = "proje", market: str = "global", lang: str = "en_US",
           selected_tab: str | None = None) -> Path:
    tree = Path(tree)
    layout = ftu.decode(tree / "ui" / "main.ftu").data
    tr_path = tree / "tr" / f"{lang}.json"
    tr = json.loads(tr_path.read_text(encoding="utf-8")) if tr_path.is_file() else {}
    ui = tree / "ui"

    stage = Image.new("RGBA", _STAGE, (0, 0, 0, 255))
    draw = ImageDraw.Draw(stage)
    base = _bwm_base(proj, market)
    force = {"HomeBgWindow", "headWindow", base + "ScrollWindow", base + "Window"}

    def asset(p: str):
        fp = ui / p.lstrip("/")
        return Image.open(fp).convert("RGBA") if fp.is_file() else None

    def text(v):
        if not isinstance(v, str):
            return ""
        return tr.get(v[1:], v) if v.startswith("@") else v

    def node(n: dict, ox: int, oy: int) -> None:
        if n.get("visible") is False and n.get("caption") not in force:
            return
        pos = n.get("position", {})
        x, y = ox + pos.get("left", 0), oy + pos.get("top", 0)
        w, h = pos.get("width", 0), pos.get("height", 0)
        pic = n.get("backgroundPic")
        pt = n.get("picTab") or {}
        if pt.get("pic0"):
            selected = n.get("caption") and n.get("caption") == selected_tab
            pic = (pt.get("pic1") or pt["pic0"]) if selected else pt["pic0"]
        if pic and w and h:
            im = asset(pic)
            if im:
                stage.alpha_composite(im.resize((w, h)), (x, y))
        t = text(n.get("text"))
        if t and w:
            col = (n.get("colorTab") or {}).get("color0", 0xFFFFFF)
            draw.text((x + 12, y + h - 44), t, font=_load_font(n.get("fontSize", 24)),
                      fill=((col >> 16) & 255, (col >> 8) & 255, col & 255, 255))
        for k, v in n.items():
            if isinstance(v, dict) and _NODE_RE.search(k):
                node(v, x, y)

    for k, v in layout.items():
        if not isinstance(v, dict) or not _NODE_RE.search(k):
            continue
        if v.get("caption") == "HomeBgWindow" or v.get("caption") == base + "ScrollWindow":
            node(v, 0, 0)

    if mode == "night":
        dim = Image.new("RGBA", _STAGE, (0, 0, 0, 140))
        stage.alpha_composite(dim)

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    stage.convert("RGB").save(out_png)
    return out_png


if __name__ == "__main__":
    import sys

    render(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "home.png")
