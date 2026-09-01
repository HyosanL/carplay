# Home-screen simulator

```
python -m zkfw unpack "references/User Configurated Version(UI).img" build/tree
python -m sim.server build/tree          # -> http://127.0.0.1:8777/
```

Edit any PNG under `build/tree/ui/` and the browser updates within ~1 s.

Controls: day / night (dim overlay), CarPlay connected / not, market, selected tab,
language. Renders `main.ftu` at 1920×720 only. Unknown node kinds are skipped.
