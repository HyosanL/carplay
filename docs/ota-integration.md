# OTA-latest (embedded build 20260910) vs 2603 — differences and integration status

Source: `references/firmwares/update2607latestOTA.img` — SHA-256 identical to the user's
`T113-01-02-20260309-01.img` (20,689,468 B). Its embedded app identifies itself as
`T113-01-02-20260910-01` (985 files). Compared against the 2603 build
our images are patched on (`T113-01-02-20260304-01`, 958 files). The July `update2607.img`
(`20260709-01`) sits in between. See also [`firmware-history.md`](firmware-history.md).

## 1. What is different (2603 → OTA-latest: +33 −6 ~162 files)

**UI / layout (vendor redesign)**
* every `main*.ftu` changed: a new **"transmit" tile** (`home_icon_transmit_n/s.png`, label key
  `@bt_transmit`) is made visible in all four tile groups, and the Airplay/Miracast tiles swap
  ids (20019 ↔ 20020);
* 38 `ui/HomePage` tile images redrawn; `settings*`, `car*`, `dash*`, `calling*`, `btOutgoing*`,
  `backcarwindow*`, `factory*`, `linkhelp*`, `lylinkview*` layouts changed;
* new small-screen layouts `*_1600_600_small.ftu`; `dash_bg.png` → `dash_bg_china/english.png`;
  new `ui/setting/track_select*.png`, `ui/link/incom_remind.png`, `ring.pcm`,
  `ui/FactoryConfig_{AD,BZ,lx}113_05.xml`.
* **unchanged**: `home_icon_carinfo_*` (the "my car" tile), `etc/EasyUI.cfg`, HomeButton geometry.

**App features (from `libzkgui.so` strings / translation keys)**
* a **Diagnosis** window (`DiagnosisButton`, cancel), a **reset-to-factory confirmation**
  (`resetFactoryButton` / `resetConfirButton` / `resetCancelButton`, `reset_remind`);
* a **screen-rotation** setting (`rotation_select`, takes effect after restart), a Miracast
  display switch, CarLife / HiCar connection-help texts, `carDisplayRadioGroup`;
* screen-timing parameter logging, a `diban_version_now != 46` board check message;
* English typos fixed ("Connnect" → "Connect").
* `mainActivity::onTouchEvent` grew 144 → 440 bytes: the vendor now arms a **15-second
  press timer (id 100)** on DOWN and cancels it on UP / >4 px move. `onUI_Timer` has no case for
  id 100 (falls to the default), so it does nothing yet. Our 0.7 s screen-off hook does not
  collide with it (different id, and it passes DOWN through in the normal state).

**Libraries / binaries**
* `lylinkapp` replaces `lylinkapp_ab` / `lylinkapp_cn`; `gocsdk`, `liblylinkly.so`,
  `blink_bak1` removed; new `libwfd1.so`, `bin/fbviewer`; `libwfd.so` 124 K → 306 K
  (Miracast/WFD); `libcrypto` 1.5 MB → 971 KB; `libhicar`, `libnearby`, `libhievent`,
  `liblylinkhi`, `bin/blink` updated.

**Co-processor / CAN — confirmed absent.** The OTA-latest image carries **no CAN / MCU / 107
firmware**. Checked: header (572 B) + payload = the whole file, no slack, device CRC/MD5 gate
passes; no file named `*.mce` / `*.bin` / `*.hex` / `*.fw`; across all 986 files no `.mce`
header (`04 00 00 00 55 AA 55 AA`), no model tag (`d4500a`, `APPL`), no Cortex-M vector table
(in the 68 ELF files' data included), no data after any of the 745 PNGs' `IEND`; and no `hd44` /
`bm113` / `can-bm`. `libzkgui.so` only holds 24 USB/SD lookup paths and 5 OTA URLs *from which a
`.mce` would be read*, and the CAN-update strings are unchanged from 2603. So the OTA app is not
a "matching pair" for the unit's `can-bm-00-bm113-hd44` firmware as far as the binary shows.
Same result as for the 2412, 2603 and 2607 images (`firmware-history.md`): only the 2411 zip
ever shipped co-processor firmware.

## 2. Integration status

| what we carry | on OTA-latest |
|---|---|
| screen-off patch (`mods/patch_screenoff.py`) | **done**, tested on both builds |
| diag build / USB runner (`--diag`) | **done**, same tests |
| the user's carinfo tiles (`home_icon_carinfo_n/s.png`) | **done** (same 425×620 slot as before) |
| community "User Configurated" UI | **done** — layout merge + 61 images + the menu logic re-created for this build (below) |

`python mods/build_ota_tree.py` writes `build/tree-ota` (vendor + 3 files);
`python mods/build_ota_tree.py --community` writes `build/tree-ota-ui` (63 files differ from the
vendor: `libzkgui.so`, `ui/main.ftu`, 61 images); add `--diag` for the USB-runner build.

**Screen-off patch on the new binary.** All addresses are resolved from the ELF by symbol /
import name (`mods/elf32.py`) instead of being hard-coded; the resolver reproduces the
hand-derived 2603 addresses exactly and the 2603 output is byte-identical to before. Handled on
OTA: `mainActivity::onTouchEvent` starts with `push {r4,r5,r6,r7,lr}` (the displaced instruction
is copied from the original bytes) and its `.bss` is larger, so the cave goes after the last
`PT_LOAD` (0x6c3908) instead of 0x680000. Still **unverified on hardware** (same as on 2603):
that `BrightnessHelper::backlightOff` blanks this panel.

### The community UI on OTA
`references/ext_ui` = original 2603 plus 63 changed files: ~59 images, `ui/main.ftu`, and
`lib/libzkgui.so` (942 bytes in 12 ranges). On the OTA build:

* **images** (61): copied from the community tree (they are drawn for the 425×620 tile slot of the
  `slidewindow`s, which the vendor did not touch). Ten of them (`carlife_*`, `home_icon_airplay_*`,
  `home_icon_androidauto_*`, `home_icon_carlife_*`, `home_icon_wiredcarplay_*`) were also redrawn
  by the vendor at 410×580 for its own scroll-window buttons; the community art wins, so those
  vendor buttons, if shown, would get 425×620 art.
* **`main.ftu`**: three-way merge (`mods/ftu_merge.py`) of original 2603 / community / vendor on the
  decoded layout. 7 genuine conflicts, all in the tile lists of `slidewindow__76` / `__78` (the
  vendor swapped Airplay/Miracast, the community re-wrote those lists): the community list
  wins. Every other vendor change (new "transmit" tile, id swaps, ...) is kept; no dangling image
  reference is introduced (the vendor's own file already points at 8 images it does not ship).
* **menu logic** (`mods/menu_anchors.py`, `mods/menu_port.py`): the community's bytes cannot be
  copied to a rebuilt binary, so the same behaviour is re-created from a specification. Anchors
  are found by structure (four tile-click jump tables, the page-state switch and the iDrive
  `cmp/beq` chain, the three iDrive "press" bodies, the Media / Video / BT-settings / Settings
  open-helpers) and the new routines are re-assembled against this build's own widget offsets
  (they moved, e.g. `appNoProjeSlideWindow` 0x70 → 0x64), register roles (the chain register is
  `r5` on 2603, `r4` on OTA) and helper functions. 27 words of the original code are re-wired and
  a 796-byte block is added to the shared cave.
  * The chain has one more entry on OTA (k = 8, the new transmit tile); the community layout has
    no such tile, so it keeps the vendor behaviour.

**Verification (emulator, no hardware).** `tests/test_menu_port.py` runs the real community
`libzkgui.so`, "pristine 2603 + our port" and "OTA + our port" in an ARM emulator on the same
scenarios — every tile of the four handlers × phone-link states, every iDrive item × six
sub-page visibility states, the three press bodies — and compares the traces (widgets shown /
hidden by id, radio selection, activities opened, which original body or label is reached, page
state). 2603 + port is **identical** to the community build; OTA + port has the same wiring (the
vendor's own case bodies legitimately differ and are not compared). The unpatched 2603 differs
from the community build in 30 of 48 scenarios, so the tests do detect a missing port. This does
**not** replace a look on the device: layout, art scaling and the real touch / iDrive feel are
only visible there.

## 3. Build and flash the OTA-based image

```
# Windows, d:\carplay
python mods/build_ota_tree.py --community --diag build/tree-ota-ui-diag  # + USB runner
python mods/optimize_pngs.py build/tree-ota-ui-diag --baseline build/base_ota
rm -rf /c/Shared/tree_ota_ui_diag
cp -r build/tree-ota-ui-diag /c/Shared/tree_ota_ui_diag

# VM (PuTTY)
bash ~/Shared/vm_build.sh tree_ota_ui_diag out_ota_ui_diag.sqfs

# Windows, d:\carplay
python -m zkfw wrap C:/Shared/out_ota_ui_diag.sqfs build/UI-ota-community-diag.img --max-bytes 20689468
```
Recovery is the same as for every image: re-flash any known-good app image
(`references/firmwares/update2603.img`, the user's current image, or the vendor OTA image).

**What to check on the device:** the home page tiles (page 1 / page 2), tapping each tile
(Media, Video, Bluetooth settings, Settings, Android Auto, CarPlay), the Navigation / Connected
Drive sub-pages and "Back", the iDrive knob moving through tiles and sub-pages, the top-left
long-press screen-off, and the Canbus line of the version panel.
