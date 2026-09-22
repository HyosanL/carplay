# Firmware history — every update installed on this unit

Source: `references/firmwares/` (collected by the user; "all updates ever installed on this
device"). Analysed 2026-09-20 by unpacking each image with `python -m zkfw unpack` and diffing.

| file | app (`libzkgui`) | files | co-processor firmware? | notes |
|---|---|---|---|---|
| `update2411.zip` (= `references/old version 20241107BM113.zip`) | `T113-01-02-20241107-01` | 847 | **yes**: `can_tk668_bmw.mce` (v20, stamp 202410310947), `mcuUpdate_tk1130_05.mce` (v18, 202410310945), `107Update.bin` | the only full set. CAN chip then reports `can-bm-00-241031-001`. |
| `update2412.img` | `T113-01-02-20241123-01` | 847 | no | 3 files differ from 2411: `libzkgui.so` + 2 ui files. |
| `update2603.img` (= `Original Version 260309.img`) | `T113-01-02-20260304-01` | 958 | no | big rebuild vs 2412: +133 −22 ~171 (Hicar tiles, 15 languages, lylink libs, `blink_bak1`). Basis of `references/ext_ui` and every image we build. |
| `update2607.img` | `T113-01-02-20260709-01` | 985 | no | +27 ~146 vs 2603: updated libs, `bin/fbviewer`, `ui/FactoryConfig_{AD,BZ,lx}113_05.xml`, `*_1600_600_small.ftu` variants; OTA image URL becomes `.../%s-new.img`. **Newer than the app our mods are patched against.** |

## What this shows

* **Only the 2411 zip ever carried CAN / MCU / 107 firmware.** No app image contains a `.mce`
  or the strings `hd44`, `bm113`, `can-bm` (scanned all four unpacked trees).
* The CANBUS readout history (user-reported): `can-bm-00-241031-001` after the 2024-11 update
  (exactly what the stock file builds, see `INSTALL.md` §2), later `can-bm-00-bm113-hd44`.
  Nothing in the installed set explains the change, so its origin is unknown.
* OTA (`szhj-ota.oss-cn-hongkong.aliyuncs.com/t113-hp/`): `ota_version.xml` lists the **app
  only**; every `.mce` / `107update.bin` URL still serves the same 322 MB junk file
  (mis-uploaded 2025-08-13); `T113-01-02-20260309-01.img` and `-new.img` were re-uploaded
  2026-09-11.
* Mods are patched against the **2603** `libzkgui.so`. Moving them onto 2607 means re-locating
  every patch address (and re-checking the screen-off hooks) — not a rebuild-only change.
