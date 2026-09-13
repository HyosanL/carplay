# Install & recovery

Flash an app image first, verify the device boots, then the canbus firmware.
Everything here is **untested on hardware** — every step has a USB-recoverable
fallback.

Regenerate any of these from `build/tree` with the toolkit; `build/` is git-ignored.

> **2026-09-07 — the recurring "업그레이드 패키지 형식 오류" is solved.** The `.img`
> payload carries an **MD5 seal** in its first 16 bytes; `zkfw pack` was copying
> the vendor's stale seal instead of recomputing it, so the device rejected every
> rebuild. `zkfw pack`/`wrap` now seal correctly and every `zkfw` read re-runs the
> device's CRC + MD5 gate. Full write-up:
> [`img-seal-and-repack.md`](img-seal-and-repack.md). The images below are already
> rebuilt. The `.mce` "won't upload" is a **separate** version-gate issue — same
> doc, last section.

---

## 1. App image — pick one

Both are byte-identical except `/lib/libzkgui.so`. Same flash method: normal
USB-stick app-image update. App images have **no version check** and downgrade
freely.

### 1a. `build/UI-carswap.img` — tiles only (low risk)

**Contains** — only two changed files: `ui/HomePage/home_icon_carinfo_n.png` and
`_s.png` (your white F20 tiles, "4 Series Gran Coupé" caption removed). Nothing
else — `home_icon_carlife` is stock, `libzkgui.so` is the untouched community
binary. This is the same kind of change (PNG swap, no binary patching) as a plain
tile swap.

> If a **previous `libzkgui.so` edit was rejected as a corrupt update**, flash
> this one — it has zero ELF surgery. Both this and 1b were rebuilt after the
> MD5-seal fix; if either is still rejected, see the bottom note.

### 1b. `build/UI-carswap-screenoff.img` — tiles + screen-off

**Also contains** — `libzkgui.so` patched so that **long-pressing the top-left
corner of the home screen (x < 160, y < 100) ~0.7 s turns the screen off** (LCD
backlight off). Nothing is drawn there — on the home screen the ⌂ button lives
in the hidden top bar, so the layout is untouched. **Touching the monitor wakes
it**; that whole touch (down → up) is swallowed so no tile gets pressed. iDrive
buttons do **not** wake it. Sliding out of the corner or lifting early cancels.
The patch converts the ELF's `PT_GNU_STACK` slot to an RWX `PT_LOAD` and appends
a small code cave — this is the kind of change a strict updater might reject.

> **2026-09-13 fix** — the first screen-off build never fired: the cave used
> DOWN=0, but FlyThings' `MotionEvent` is NONE=0 DOWN=1 UP=2 MOVE=3 CANCEL=4.
> The caves are now run in Unicorn by `tests/test_screenoff_patch.py`
> (long-press, cancel, timer, full wake sequence) before any flash.

**Recovery** (either image) — if the GUI fails to start, re-flash any known-good
app image:
- your current `references/User Configurated Version(UI).img`
- stock `references/Original Version 260309.img`
- OTA `http://szhj-ota.oss-cn-hongkong.aliyuncs.com/t113-hp/T113-01-02-20260309-01.img`

**Rebuild:**
```
# 1a — tiles only
cp build/libzkgui.so.orig build/tree/lib/libzkgui.so
python -m zkfw pack build/tree build/UI-carswap.img
python mods/patch_screenoff.py            # put the patched .so back in the tree

# 1b — tiles + screen-off (tree already carries the patched .so)
python -m zkfw pack build/tree build/UI-carswap-screenoff.img
```

**If even 1a is rejected as corrupt** — the MD5 seal is now correct (that was the
old rejection), so a fresh failure means the device kernel won't *mount* `zkfw`'s
hand-rolled SquashFS. Repack with real `mksquashfs` in the Ubuntu VM and wrap it
with `python -m zkfw wrap out.sqfs out.img` — full recipe in
[`img-seal-and-repack.md`](img-seal-and-repack.md).

---

## 2. canbus co-processor firmware — two variants to try

**Effect** — day/night now follows K-CAN **`0x32E` byte 0** (rain-light-sensor
ambient: `0` = dark … `~16` = bright): `≤ 2` → night, `≥ 4` → day, `3` → hold.
The headlight switch no longer affects the screen. Reacts to real ambient light
instantly — no more staying dimmed ~2 min after a tunnel.

**Filename matters.** The updater scans `/mnt/{extsd,usb1,usbotg}[/temp]/` for the
**exact name `can_tk668_bmw.mce`** (libzkgui `.rodata` @0x2cc09c). The old
`can_tk668_bmw_0x32E.mce` was never found — that was the "won't upload at all".
Both variants below sit under the correct name in their own folder; copy one to
the USB stick as-is.

| file | header vs stock | when |
|---|---|---|
| `build/mce-origdate/can_tk668_bmw.mce` | only `@0x74` checksum + the 49 patch bytes — nothing else | **try this first.** If the filename was the only blocker, this flashes. |
| `build/mce-newdate/can_tk668_bmw.mce` | above **+** `@0x34` build stamp `202410310947` → `202604040947` | if `origdate` is refused as too old / a downgrade |

`.mce` has **no MD5 seal and no filesystem** — it's raw STM32 firmware behind an
`04 00 00 00 / 55aa55aa` header whose only integrity field is `@0x74 =
sum(payload)` (recomputed). So it can't fail for the `.img`'s reasons. If *both*
variants are refused, the co-processor bootloader is checking the firmware itself
→ we need the vendor's current `can_tk668_bmw.mce` to re-patch. The integer
version `@0x44` is left at `20`; `mcu_update_error2` ("software-hardware version
mismatch") is a board check, not recency.

**Flash** — canbus firmware update (USB or in-app), **only after** the app image
is confirmed working. Note the panel versions (System/App/Mcu/Car/Canbus) first.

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
| `can_tk668_bmw.mce` (both variants) | 49 payload bytes + header | hook @0x08000852 → cave @0x0800ba0c (0x32E threshold + hysteresis); NOP @0x080008c0 (kills the 0x202 arm); checksum @0x74 recomputed. `mce-newdate` also: build stamp @0x34 → `202604040947` |

Backups: `build/libzkgui.so.orig` (untouched libzkgui); stock `can_tk668_bmw.mce`
lives in the old-version zip.
