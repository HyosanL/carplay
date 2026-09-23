# Home-screen simulator

```
python -m zkfw unpack "references/User Configurated Version(UI).img" build/tree
python -m sim.server build/tree          # -> http://127.0.0.1:8777/
```

Edit any PNG under `build/tree/ui/` and the browser updates within ~1 s.

The top bar is read from `main.ftu`. The tab row is the **configured** menu
(`sim/menu.py`) — page 1 `My BMW · Navigation · Connected Drive · Dash Board`,
page 2 `Media · EQ · Style · Settings` — because the device builds that menu at
runtime from the modder's editor config, not from `main.ftu` (whose button
captions don't match what the screen shows).

Controls: mode (day / night-dim), page, selected tile, language.

`python -m sim.render build/tree out.png` writes a headless PNG snapshot
(`sim.render.render(tree, out, page=, selected=, mode=, submenu=)`).
