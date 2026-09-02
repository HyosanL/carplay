# Install & recovery

Two deliverables. Flash the app image first, verify the device boots, then the
canbus firmware. Both are **untested on hardware** — every step below has a
USB-recoverable fallback.

Regenerate either from `build/tree` with the toolkit; `build/` is git-ignored.

---

## 1. `build/UI-carswap-screenoff.img` — app image

**Contains**
- Home "My BMW" tab art replaced with your white F20 tiles, "4 Series Gran Coupé"
  caption removed; `home_icon_carlife` tiles restored to stock.
- **Long-press the ⌂ (home) icon ~0.7 s → screen off** (LCD backlight off).
  **Tap anywhere on the monitor → wakes**; that first tap is swallowed, tap again
  to use the screen. iDrive buttons do **not** wake it (the reduced scope you chose).

**Flash** — normal USB-stick app-image update. App images have **no version check**
and downgrade freely.

**Recovery** — if the GUI fails to start (e.g. the kernel refuses the RWX code
segment, or the touch hook misbehaves), re-flash any known-good app image:
- your current `references/User Configurated Version(UI).img`
- stock `references/Original Version 260309.img`
- OTA `http://szhj-ota.oss-cn-hongkong.aliyuncs.com/t113-hp/T113-01-02-20260309-01.img`

**Rebuild without the screen-off patch:**
```
cp build/libzkgui.so.orig build/tree/lib/libzkgui.so
python -m zkfw pack build/tree build/UI-carswap.img
```

---

## 2. `build/can_tk668_bmw_0x32E.mce` — canbus co-processor firmware

**Effect** — day/night now follows K-CAN **`0x32E` byte 0** (rain-light-sensor
ambient: `0` = dark … `~16` = bright): `≤ 2` → night, `≥ 4` → day, `3` → hold.
The headlight switch no longer affects the screen. Reacts to real ambient light
instantly — no more staying dimmed ~2 min after a tunnel.

**⚠ Version gate — check before flashing.** This is the **2024-11** base with the
version field left at `0x14`. Canbus firmware must be `>=` the version the running
app image demands, or the updater refuses it. If it refuses, report the required
version / the error and the patcher rebuilds with it bumped
(`mods/patch_canbus.py`, `VERSION`).

**Flash** — canbus firmware update (USB or the in-app updater), **only after** the
app image is confirmed working and the version gate allows it.

**Recovery** — re-flash the **stock** `can_tk668_bmw.mce` from
`references/old version 20241107BM113.zip`.

**Tuning** — the `2` / `4` thresholds are a first guess. Road-test; if it switches
too early/late, rebuild with different values in `mods/patch_canbus.py`
(`NIGHT_MAX`, `DAY_MIN`).

---

## What changed, byte level

| file | patched | detail |
|---|---|---|
| `lib/libzkgui.so` (in the img) | 2 ARM hooks + a 224 B RWX segment | `mainActivity::onTouchEvent` @0x1ee878 and `::onTimer` @0x1fad48 → code cave @0x6808e4; state = the LCD backlight |
| `can_tk668_bmw_0x32E.mce` | 49 bytes | hook @0x08000852 → cave @0x0800ba0c (0x32E threshold + hysteresis); NOP @0x080008c0 (kills the 0x202 arm); checksum @0x74 recomputed |

Backups: `build/libzkgui.so.orig` (untouched libzkgui); stock `can_tk668_bmw.mce`
lives in the old-version zip.
