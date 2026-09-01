# ZKSW CarPlay Monitor — firmware toolkit, UI simulator, and three mods

**Date:** 2026-08-31
**Status:** Approved (design), pending spec review

---

## 1. Background

### 1.1 The device

The two `references/*.img` files are firmware for an aftermarket **ZKSW-branded wireless
CarPlay / Android Auto / HiCar adapter for BMW** (the user's "Linux monitor"). It is an
ARM 32-bit Linux system that renders its own GUI (`libzkgui.so` + an "EasyUI" engine) to
the attached screen and reads vehicle data from an **MCU over UART `/dev/ttyS1` @115200
baud**. The MCU bridges the BMW K-CAN; CAN message IDs such as `0x202` and `0x32E` reach
the SoC as frames on that serial link and are dispatched by `parseProtocol()` inside
`libzkgui.so`.

Relevant identifiers found in the image: `FactoryConfig_TK113_05.xml` (BMW model list,
version `BM20250102`), a separate CAN co-processor referenced as **`can_tk668_bmw.mce`**
(downloaded via OTA or USB — **not present in the root filesystem**), GUI library
`libzkgui.so`, layout engine consuming `*.ftu` files.

### 1.2 Firmware container format — `ZKSWEV` (fully reverse-engineered)

```
offset  size   field
0x000   16     magic string "ZKSWEV1.0-180127"
0x010   8      constant bytes (identical across all builds seen)
0x018   4      header length, LE u32 = 0x23C (572)
0x01C   4      payload length, LE u32 = filesize - 572 - trailing_pad
0x020   4      "hsqs" — mirror of the SquashFS magic
0x024   4      mirror of SquashFS inode_count (LE u32)
0x028   4      mirror of SquashFS modification_time (LE u32)
0x02C   4      mirror of SquashFS block_size (LE u32, = 131072)
0x030   ~0x208 static table of 32-bit values — IDENTICAL between the original and the
               community-modified build, therefore NOT a checksum of the payload;
               treated as an opaque constant blob.
0x238   4      CRC32 (zlib, LE) of header bytes [0x000 .. 0x238]
0x23C   ...    payload: XZ-compressed SquashFS 4.0
<end>   0..    zero padding so (filesize - 572) is a multiple of 4096
```

Payload = a **SquashFS 4.0** image: `comp_id=4` (xz), 128 KiB blocks, `no-xattr`,
exportable (NFS export table present), `id_count=1` (all files uid/gid 1000).
**The first 16 bytes of the SquashFS superblock (magic, inode_count, mod_time,
block_size) are blanked/scrambled by the vendor packer.** They are reconstructed from
the header mirror fields at 0x020–0x02C before the image can be read. Superblock bytes
16..96 (compression id, block_log, flags, table pointers, `bytes_used`) are intact.

Reference figures:

| file | payload len | inodes | dirs | files | notes |
|---|---|---|---|---|---|
| `Original Version 260309.img` | 19 329 024 | 983 | 25 | 958 | factory |
| `User Configurated Version(UI).img` | 21 307 392 | 983 | 25 | 958 | community BMW re-skin |

### 1.3 UI layout format — `.ftu` (reverse-engineered)

```
offset  size  field
0x00    4     magic "ZKSW"
0x04    2     0xAA 0x55
0x06    4     0x0000002A  (constant)
0x0A    4     LE u32 = uncompressed_size + 8
0x0E    4     LE u32 = compressed_size + 16
0x12    2     LE u16 — NOT yet fully decoded (0x11B8 / 0x15B8 in samples)
0x14    30    region NOT yet fully decoded (high-entropy, differs per file;
              the community modder reproduced it, so it is presumed deterministic
              from the content or ignored by the loader)
0x32    ...   zlib stream (default compression, starts 0x78 0x9C)
<end>   6     trailing bytes
```

The zlib payload is a **UTF-8 JSON document** describing the screen: a nested tree of
`window__N` / `button__N` / `textview__N` / `listview__N` / `slidewindow__N` /
`scrollwindow__N` / `radiogroup` nodes with `position {left,top,width,height}`,
`backgroundPic`, `picTab {pic0,pic1,pic2}`, `text` (literal or `@translationKey`),
`fontSize`, `colorTab {color0}`, `alignment` (integer bitmask), `visible`, `caption`.
`main.ftu` parses as strict JSON via `json.loads`.

Per-resolution variants exist (`main.ftu` = 1920×720, plus `main_1280_480.ftu`,
`main_1600_600.ftu`, `main_2400_900.ftu`, `main_1920_720_{1,2,3}.ftu`, …). Translations
live in `tr/<lang>.json` (`en_US.json`, `ko_KR.json`, `zh_CN.json`, …).

### 1.4 How the community "UI" build differs from factory

`diff` of the two extracted trees — identical file set, changes confined to:

* `lib/libzkgui.so` — **binary patches only** (no string changes): a data-table region
  around `0x1F36D0–0x1F416C`, four `ldr`→`b` detours near `0x1F7BF0`/`0x1F8B90`/
  `0x1F91E8`/`0x1F9218`, and injected ARM code filling a previously-zeroed **code cave
  at `0x2ECE1C`+**.
* ~40 `ui/HomePage/*.png`, ~18 `ui/bg/*.png` — asset swaps (BMW theme).
* `ui/main.ftu` — layout edits (added menu entries, English captions, BMW window set).

This establishes the modding recipe: **swap PNG assets + edit `main.ftu` JSON + patch
`libzkgui.so` via detour+code-cave**, then repack. No vendor tools required.

### 1.5 The three requested changes — findings

1. **Car image + remove "4 Series Gran Coupé" text.** The screen is the left-most home
   tab ("my car" / `@car_menu` = "Original Car"). It is a `button` node (`carMenuButton1`
   …`4`, one per home-window variant) with
   `picTab.pic0 = ui/HomePage/home_icon_carinfo_n.png` (tab **not selected**) and
   `picTab.pic1 = ui/HomePage/home_icon_carinfo_s.png` (tab **selected**), each 425×620.
   The `_n`/`_s` suffix here means normal/selected, **not** night/day. In the community
   build both PNGs are a **BMW 4 Series Gran Coupé render on black with the model name
   rasterised into the image**; the `@car_menu` ("Original Car") caption is a separate
   layout textview drawn over the button. The car picture and the "4 Series Gran Coupé"
   text are both part of the PNGs, not layout elements, so replacing the two PNGs
   replaces both. There is no runtime function to change the car image.
2. **Day/night trigger `0x202` → `0x32E`.** Current logic keys off the headlight
   ("big light") low-beam status carried in message `0x202`; because BMW keeps the
   low beam energised for ~2 min after tunnel exit (bulb-thermal protection), the
   monitor stays dimmed for that period. Target: key off the **IHKA ambient-light
   sensor** in message `0x32E`, **byte[0]** (`0` = dark, `16` = bright; threshold to be
   tuned on the road). Logic is compiled ARM code in `libzkgui.so`
   (`lk::set_link_night_mode(bool)`, `parseProtocol()`, strings `car_protocol`,
   `daytime` / `night`, `big light open/close: %d`).
3. **UI simulator** for the home screen — for previewing change #1 without flashing.

---

## 2. Goals / non-goals

### Goals

* A Python toolkit that unpacks and **repacks** `ZKSWEV` `.img` and `.ftu` files without
  vendor tools, verified by round-tripping the two reference images.
* A live-reload browser simulator of the 1920×720 home screen driven by the real
  `main.ftu` + on-disk PNG assets.
* Change #1 applied: new car-tab art from `references/car reference.jpg`, no model text.
* Change #2 investigated and, if the blocking risk clears, applied as a tunable
  `libzkgui.so` patch.
* The factory image is preserved as the recovery path; every change is reversible by
  re-flashing.

### Non-goals

* Modifying the TK668 CAN co-processor / `can_tk668_bmw.mce`.
* Supporting resolutions other than 1920×720, or the `aodi` / `lexus` skins.
* Simulating sub-screens (car-info, settings, media, dashboard, …) or real slide
  animations.
* A general-purpose SquashFS implementation — only what these images use
  (regular files + directories, single uid/gid, xz, no xattr).
* OTA, networking, or any change beyond the three listed.

---

## 3. Component 1 — `zkfw` toolkit

### 3.1 Layout

```
zkfw/
  __init__.py
  container.py     # ZKSWEV header parse/build + pad + CRC
  squashfs_read.py # superblock repair + SquashFS 4.0 reader
  squashfs_write.py# minimal SquashFS 4.0 writer (xz, 128K, fragments, export table)
  ftu.py           # .ftu decode/encode
  image.py         # high-level: unpack(img_path, out_dir) / pack(in_dir, img_path)
  cli.py           # argparse entry point
tests/
  test_container.py
  test_ftu_roundtrip.py
  test_squashfs_roundtrip.py
  test_image_roundtrip.py
```

Python 3.12, standard library only (`lzma`, `zlib`, `struct`, `pathlib`) plus `Pillow`
(already used) for the mods. `PySquashfsImage` is **not** a runtime dependency of the
final toolkit — it may be used in tests as an independent cross-check.

### 3.2 `container.py`

* `parse_header(bytes) -> ZkswevHeader` — validates magic, header length, CRC32.
* `ZkswevHeader.build(payload: bytes, *, inode_count, mod_time, block_size) -> bytes` —
  writes mirror fields, recomputes CRC32, appends the constant table verbatim (captured
  once from the factory image as a module constant).
* `wrap(payload) -> bytes` — header + payload + zero pad to 4096.
* `unwrap(image) -> (header, payload)`.

### 3.3 `squashfs_read.py`

* Repair: read mirror fields from the `ZKSWEV` header (caller passes them in), splice
  `struct.pack('<IIII', 0x73717368, inode_count, mod_time, block_size)` over payload
  bytes 0..16, then parse normally.
* Full SquashFS 4.0 read: superblock, inode table, directory table, fragment table,
  id table, export table; inflate metadata and data blocks (xz). Emit a directory tree
  of `(path, mode, uid, gid, mtime, bytes)`.
* Acceptance: extracted tree is identical (path set, sizes, sha256 of every file) to the
  `PySquashfsImage` extraction used during design.

### 3.4 `squashfs_write.py`

Builds a SquashFS 4.0 image from a directory tree. Supported inputs: directories and
regular files only, one uid/gid, no xattrs — matches these images exactly.

* Layout order mirrors mksquashfs: data blocks + fragments first, then inode table,
  directory table, fragment table, export (LOOKUP) table, id table, then superblock
  patched last.
* Compression: xz, 128 KiB blocks, `block_log=17`, flags `0xC0`
  (`DUPLICATES` + `EXPORTABLE` as observed), fragments enabled.
* Deterministic output (sorted directory entries, fixed mtime option) so tests can diff.
* **Acceptance test (the core bet):** unpack `Original Version 260309.img`, rebuild the
  SquashFS from the extract, and confirm:
  1. the rebuilt image re-reads (via `squashfs_read` **and** `PySquashfsImage`) to a
     byte-identical file tree;
  2. superblock `bytes_used`, table offsets, and flags are structurally consistent;
  3. ideally byte-identical to the original payload; if not, the diff is explained
     (compressor version / packing order) and limited to compressed-stream contents,
     not structure.
* Cross-check (dev only, not shipped): if `mksquashfs` or `gensquashfs` is available,
  compare our output against theirs.
* **Fallback if the vendor kernel rejects our image on first flash:** document the
  `gensquashfs` (squashfs-tools-ng Windows build) command line that produces an
  equivalent payload, and wrap that with `container.py`.

### 3.5 `ftu.py`

* `decode(path|bytes) -> dict` — strip 0x32-byte header, inflate, drop 6-byte trailer,
  `json.loads`.
* `encode(obj, *, template: bytes) -> bytes` — deflate canonical JSON, rebuild header.
  `template` is the original `.ftu` file, used to carry over the not-yet-decoded
  fields at 0x12 and 0x14..0x32 **when the content length class is unchanged**;
  otherwise those fields are computed once their meaning is confirmed.
* **Acceptance test:** for every `.ftu` in `ext_orig` and `ext_ui`,
  `encode(decode(f), template=f) == f` byte-for-byte. This test is the gate that
  confirms the format is fully understood; until it passes, `.ftu` writing is
  restricted to `main.ftu` with its own file as template.
* Note: change #1 needs **no `.ftu` edit** (the PNGs are swapped in place). `ftu.py` is
  still required by the simulator (decode) and useful for future layout tweaks.

### 3.6 `cli.py`

```
zkfw unpack  <img> <dir>
zkfw pack    <dir> <img>            # reuses inode_count/block_size; bumps mod_time
zkfw ftu decode <f.ftu> [<f.json>]
zkfw ftu encode <f.json> <f.ftu> --template <orig.ftu>
zkfw verify  <img>                  # unpack -> pack -> compare; also ftu round-trip
zkfw tune-daynight <img> --low N --high M   # see 5.2
```

### 3.7 Errors

* Bad magic / header length / CRC → `ContainerError` with offset and expected/actual.
* SquashFS parse failure → `SquashfsError` naming the table and offset.
* `.ftu` round-trip mismatch in `encode` → refuse to write, report first differing
  offset.
* `pack` refuses if the input tree contains symlinks/devices/multiple uids (out of
  scope, and a signal something is wrong).

---

## 4. Component 2 — home-screen simulator

### 4.1 `sim/server.py`

A `http.server`-based server; `python -m sim.server <firmware-tree> [--port 8777]`.

| route | behaviour |
|---|---|
| `/` | static `sim/index.html` |
| `/app.js`, `/app.css` | static |
| `/api/layout` | `ftu.decode(<tree>/ui/main.ftu)` → JSON, **re-read every request** |
| `/api/translations?lang=en_US` | `<tree>/tr/<lang>.json` passthrough |
| `/api/assets-manifest` | `{path: mtime_ns}` for every file under `<tree>/ui/` |
| `/ui/<path>` | raw file from `<tree>/ui/<path>` (PNG assets), no cache headers |

No write routes. Read-only view of the tree.

### 4.2 `sim/app.js` renderer

* Fetch `/api/layout` + translations, build the widget tree.
* 1920×720 stage in a CSS-scaled container (fit to window).
* Node handling:
  * `window` / generic container → positioned `<div>`, optional `backgroundPic`.
  * `button` → `backgroundPic` or `picTab.pic0` normally, `picTab.pic1` when it is the
    selected tab; overlaid `text` (resolve `@key`, apply `fontSize`, `colorTab.color0`
    as `#RRGGBB` from the 24-bit int, `alignment`).
  * `textview` → text/`backgroundPic`.
  * `listview` → render `item` template N times with placeholder rows (static).
  * `slidewindow` / `scrollwindow` → render only the currently-active child window
    (no animation).
  * `visible:false` → skip unless a control overrides it.
* `alignment` integer: decode empirically from known layouts (horizontal bits +
  vertical bits); default to centre if unrecognised.

### 4.3 Controls (overlay panel)

* **Day / Night** — the `main.ftu` JSON contains no night-specific asset names (checked:
  no `night` key, and `_n`/`_s` are normal/selected states, not day/night). The firmware
  does day/night as a **backlight/brightness change** via `libzkgui.so`
  (`set_link_night_mode`, `BrightnessHelper`), not a layout swap. So the simulator's
  Night mode = a **dimming overlay** over the stage (approximating reduced backlight).
  During implementation, confirm from `libzkgui.so` whether any home background is also
  swapped at runtime (e.g. a distinct `home_bg` night asset); if so, add that swap.
* **CarPlay connected / not** — choose the `bwm*Window` vs `bwm*NoProjeWindow` /
  `*China*` branch to display.
* **Selected tab** — which menu `button` shows its `picTab.pic1` art instead of `pic0`
  (this is how the user previews the new car-tab image — car tab selected → `_s`).
* **Language** — dropdown from `tr/*.json`.

### 4.4 Live reload

`app.js` polls `/api/layout` (hash) and `/api/assets-manifest` every 1000 ms; on any
change, re-fetch and re-render, preserving control state. Editing
`home_icon_carinfo_s.png` on disk and pressing nothing → view updates within ~1 s.

### 4.5 Acceptance

* Home screen renders recognisably (background, top bar with clock, tab row, selected
  tab art) for both `ext_orig` and `ext_ui` trees.
* Toggling **Selected tab = car** shows `home_icon_carinfo_s.png`; replacing that file
  on disk updates the view on next poll.
* No console errors; unknown node types are skipped with a `console.debug`, not a throw.

---

## 5. Component 3 — the mods

### 5.1 Change #1 — car-tab image

`mods/make_car_tab.py`:

* Input: `references/car reference.jpg` (949×949), plus the two originals as style
  reference.
* Diff `home_icon_carinfo_n.png` (unselected) vs `_s.png` (selected) to learn the
  selection treatment (highlight / brightness / accent); reproduce that delta so the
  new selected variant still reads as "selected".
* Output 425×620 `home_icon_carinfo_n.png` + `home_icon_carinfo_s.png`:
  * car image scaled/positioned to match the original's placement and margins;
  * background: solid black (matching original) — or transparent if the original alpha
    shows through to `bg1.png` (determine from the original);
  * **no baked text**, unless the user asks for a caption (parameter `--caption`).
* Write into the unpacked tree at `ui/HomePage/`, preview in the simulator, then
  `zkfw pack`.
* Check whether any in-scope `main_*.ftu` for 1920×720 references a different asset —
  if only `main.ftu` / `HomePage/` are used at the running resolution, those two files
  are the whole change.

Acceptance: simulator shows the new art with the car tab selected (and unselected),
in day and night (dimmed) modes; repacked image passes `zkfw verify`.

### 5.2 Change #2 — day/night on `0x32E` byte[0]  *(spike, go/no-go gate)*

**Phase A — reverse engineering (no code written yet).** Deliverable: a short
`docs/daynight-re.md`.

1. Resolve `parseProtocol` (`_Z13parseProtocoliPKhj`) and the light handler addresses
   from the dynamic symbol table; disassemble with capstone (ARM + Thumb as needed).
2. Determine how a serial frame's ID is matched, where `0x202` (514) is compared, how
   byte(s) are extracted, and the path to `lk::set_link_night_mode(bool)` /
   `daytime`/`night` / `BrightnessHelper`.
3. **Answer the blocking question: does `parseProtocol` receive `0x32E` frames at all,
   or is there an ID allow-list that would drop them?** If dropped and not wideable in
   `libzkgui.so`, **STOP** — record that the change needs TK668/`.mce` work that is out
   of scope, and close change #2.

**Go/No-Go checkpoint with the user** after Phase A.

**Phase B — patch (only if Go).** `mods/daynight_patch.py`:

* Injected stub in a `libzkgui.so` code cave (zeroed region, e.g. near `0x2ECE1C`
  following the community build's own usage — pick an unused one):
  * on a `0x32E` frame: read `byte[0]`;
  * hysteresis + debounce: `night` when `b0 <= T_low` for K consecutive frames,
    `day` when `b0 >= T_high` for K frames; ignore in-between;
  * call the same day/night setter the original code used.
* Neutralise the old `0x202` headlight→day/night path (branch over it).
* `T_low`, `T_high`, `K` stored as bytes at a **documented offset** inside the stub.
* `zkfw tune-daynight <img> --low --high` rewrites those bytes in a packed image
  (re-inflates the one affected block, patches, re-deflates, re-wraps) so the user can
  tune without a full rebuild. Initial values: `T_low = 2`, `T_high = 4`, `K = 3`
  (revised after road test).

Acceptance: `libzkgui.so` size unchanged; `zkfw verify` passes; disassembly review
shows the new path reaches the setter and the old path is bypassed; documented rollback
= re-flash factory image. Final confirmation is on-car by the user.

### 5.3 Sequencing

```
1. zkfw.container + tests
2. zkfw.squashfs_read + tests            ─┐
3. zkfw.ftu + round-trip test            ─┼─ can run in parallel after 1
4. zkfw.squashfs_write + round-trip test ─┘   (this is the risk item — do early)
5. zkfw.image + cli + `verify`
6. sim/server + sim/app.js  (needs 3)
7. Change #1: make_car_tab + preview + pack + verify   (needs 4,5,6)
8. Change #2 Phase A (RE)  →  go/no-go  →  Phase B      (needs 5)
```

---

## 6. Testing strategy

* **Unit / round-trip** (CI-able, no device): `container` CRC + pad; `.ftu`
  byte-identical round-trip for all 117 `.ftu` files × 2 trees; SquashFS read tree ==
  reference; SquashFS write → read == reference; `zkfw verify` on both reference images.
* **Simulator**: manual visual check against the two trees; automated check that
  `/api/layout` returns valid JSON and every referenced asset resolves under `/ui/`.
* **Mods**: `make_car_tab` output dimensions/format asserted; `daynight_patch` asserts
  unchanged file size and re-verifies; disassembly diff reviewed by hand.
* **Device**: user flashes via USB (recoverable), checks home screen art then
  road-tests day/night; factory image is the rollback.

## 7. Risks

| # | risk | mitigation |
|---|---|---|
| R1 | Pure-Python SquashFS writer produces an image the vendor kernel won't mount | validate structure + independent re-read here; keep `gensquashfs` recipe as fallback; user flash is recoverable |
| R2 | `.ftu` fields at 0x12 / 0x14–0x32 not reproducible | byte-identical round-trip test is a hard gate; until green, only touch `main.ftu` with itself as template; change #1 needs no `.ftu` edit anyway |
| R3 | `0x32E` never reaches `parseProtocol` | Phase-A RE answers this before any patching; change #2 is cancellable without affecting #1 |
| R4 | day/night threshold wrong in practice | `zkfw tune-daynight` for quick iteration; hysteresis + debounce built in |
| R5 | other 1920×720 `main_*.ftu` variants or skins reference different car art | audit during change #1; documented as out of scope if a different resolution/skin is selected on the device |

## 8. Decisions (resolved during spec review)

* Package / repo name: **`zkfw`**.
* New car tab: **no baked text** at all. The `@car_menu` ("Original Car") layout caption
  still renders over it. `make_car_tab.py` `--caption` stays available but unused.
* Initial day/night thresholds: **`T_low = 2`, `T_high = 4`, `K = 3`** — night when
  `0x32E` byte[0] ≤ 2, day when ≥ 4; tune on the road via `zkfw tune-daynight`.
