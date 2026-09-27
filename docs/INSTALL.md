# Install & recovery

> **Approved-design revision 2:** [F20 LCI ID6 v2 release](id6-approved-v2.md).
> The previous first-pass ID6 visual design has been superseded. Diagnostic behavior is unchanged.

> **Newest app build:** [OTA ID6 F20 diagnostic release](id6-ota-release-20260923.md).
> It is based on app `T113-01-02-20260910-01`, not the earlier 2603 diagnostic image.
> No CAN firmware flash is required to install this app diagnostic build.

> **Current status, 2026-09-23:** see [the re-investigation and diagnostic image](canbus-investigation-2026-09-23.md).
> The seller-confirmed stock CAN file also stalled at 0%. Neither a recency gate nor a
> specific compatibility mismatch is proven. Old instructions below to bump dates/versions
> or rely on stock CAN re-flash as guaranteed recovery are historical, not the current recommendation.
> Use real `mksquashfs` for app images, not `zkfw pack`.
> The existing `build/UI-carswap-screenoff.img` still calls `resetUserTimer` and is stale;
> use the newly verified diagnostic artifact linked above for this investigation.

The older procedures below are historical. Do not flash CAN firmware merely because
an app update succeeded. These modifications are **untested on hardware**; retain
the original firmware and verify the device-specific recovery procedure before installation.
USB recovery is not guaranteed for every failure.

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

> **2026-09-20 fix** — the enum-fixed build still did nothing on the device. Cause:
> the cave armed its timer with `resetUserTimer` (`BaseApp::resetTimer`), which **no
> code in `libzkgui.so` ever calls** and which isn't known to create a timer that was
> never registered — so the 700 ms timer never fired. The old tests stubbed
> `resetTimer` and asserted it was called, so they encoded the same assumption. The
> cave now uses `registerUserTimer` / `unregisterUserTimer`, exactly what
> `carActivity::onTouchEvent` does (DOWN registers id 0x19, UP unregisters).
> **Where it works:** only on the **home screen**. Each activity registers its own
> global touch listener in `onResume` and drops it in `onPause`, so long-pressing the
> ⌂ button on Settings (or any other page) does nothing by design — don't use it as a
> test. Still unverified on hardware: that `BrightnessHelper::backlightOff` really
> blanks this panel (nothing in `libzkgui.so` calls it, so there is no precedent).

> **Diag build (`python mods/patch_screenoff.py --diag`).** Instrumentation only, for finding
> out *why* a flash did nothing. Each stage appends a line to `/tmp/so.log` (`arm` = long-press
> started, `fire` = timer fired, `off` = `backlightOff` returned, `wake`), and factory code
> **2582** becomes a USB runner: for every *mounted* stick/SD it copies the logs, writes
> `t113_diag.txt`, copies any small stored `*.mce`, and runs `<stick>/run.sh` (output to
> `run.out`). It runs in the background (~30 s). Full description and example scripts:
> [`usb-runner.md`](usb-runner.md). Use: 2580 → OK (starts logcat) → reproduce (long-press the
> home corner) → 2582 → OK → wait ~30 s → remove the stick. Rebuild without `--diag` for the
> release image.

**Recovery** (either image) — if the GUI fails to start, re-flash any known-good
app image:
- your current `references/User Configurated Version(UI).img`
- stock `references/Original Version 260309.img`
- OTA `http://szhj-ota.oss-cn-hongkong.aliyuncs.com/t113-hp/T113-01-02-20260309-01.img`

### Diagnostic-only image based on the known 2603 UI

`artifacts/UI-2603-ID6-log-diagnostic.img` starts from the user's working
`User Configurated Version(UI).img`. It changes only the 2580/2582 command strings
inside `libzkgui.so`: 2580 reports whether `logcat` is installed, and 2582 searches
all mounted USB/SD locations and writes `t113_diag.txt`. It does not include the
screen-off patch or the OTA/community menu port. The image is exactly the same size
as the supplied working baseline (21,307,964 bytes). After flashing, press 2580 → OK,
reproduce the Bluetooth/CarPlay failure, then press 2582 → OK and wait up to 30 s.
Look for `t113_diag.txt` at the USB root. The current 2603 rootfs lacks `logcat`, so
the report will say so and still collect system diagnostics.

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

> **2026-09-20 device result — the `.mce` route is blocked on this unit, and it is not the file.**
> The seller confirms **no canbus firmware after 2024-11**, so `20241107BM113`'s
> `can_tk668_bmw.mce` *is* the current one (nothing newer to ask for). The **stock** file also
> sits at 0% on the device, so neither our patch nor the file contents are the cause: the chip
> never starts pulling frames. What we know from the RE:
> * The SoC's "Canbus" readout is a type-`0xde` reply (`frame[0xb]==4`) printed as raw `%c`
>   bytes -- the app adds nothing. The stock can_tk668 app builds `can-bm-NN-241031-001`
>   (0x08002138), and the unit **did** show `can-bm-00-241031-001` after the 2024-11 update.
>   Since then it reads **`can-bm-00-bm113-hd44`** -- same reply format and length, different
>   suffix, and no file here contains `hd44` / `bm113`. So the chip is now running a
>   **different CAN build** (or a bootloader answering in the same format); origin unknown --
>   the OTA `ota_version.xml` only lists the *app* (`T113-01-02-20260309-01`).
> * The SoC **ignores a refusal**: for `de {10 04 xx}` it acts only on `xx == 0` (accept);
>   `xx != 0` returns silently, and with no reply it retries every 5 s. So "0% forever, no
>   error" looks identical for *refused* and *no answer*.
> * Consequence: our patch is built on the 2410 file, which is no longer what the chip runs,
>   so the `.mce` route is shelved until we know what `bm113-hd44` is.
> User answers (2026-09-20): iDrive knob, door display and reverse-camera trigger **still work**
> (so the CAN chip is running a healthy application, not stuck in a bootloader); `hd44` was
> first seen **before** the first stalled upload attempt (so our attempts did not cause it); the
> App line shows the 2603 build (matches the base our images are patched against).
> Best lead: the chip *reports* `can-bm-00-bm113-hd44`, so that firmware exists -- ask the seller
> for the `.mce` matching that exact readout (their "nothing after 2024-11" is contradicted by it).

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
