# Next steps — 2026-09-07

> Superseded by [2026-09-23 investigation](canbus-investigation-2026-09-23.md).
> The later 2026-09-20 device test found that even the seller-confirmed stock CAN file
> stalls at 0%; the statement below that both upload blockers are fixed is not current.

Both upload blockers are fixed **and** the app image is now built the right way:

- **MD5 seal** — `zkfw` recomputes it (commits `462cb5c`, `cbb889b`).
- **kernel mount** — `zkfw`'s own SquashFS writer is *not* kernel-mountable
  (confirmed in the VM). `build/UI-carswap.img` was **rebuilt from real
  `mksquashfs`** and verified: mounts in a live kernel, all 958 files readable,
  structure byte-identical to the vendor (flags `0xC0`, 63 fragments, no xz
  options record), MD5 seal valid, only the 2 carinfo tiles changed.
- **`.mce`** — correct filename + build stamp.

Nothing is verified **on the device** yet. Order: **app image first, confirm it
boots, then the `.mce`.**

Background: [`img-seal-and-repack.md`](img-seal-and-repack.md) ·
[`INSTALL.md`](INSTALL.md).

---

## A. Flash test — needs the car + a USB stick

### A1. `build/UI-carswap.img` (do this first — lowest risk)

Real-`mksquashfs` image, MD5-sealed. Only the 2 car-tile PNGs differ from the
image the device already runs; zero binary patching. Normal USB app-image update.

- **Installs + boots** → both fixes confirmed. Go to A2 / A3.
- **"업그레이드 패키지 형식 오류" again** → tell me (photo of the message + which
  slot/method). The seal is provably correct, so this would be new information.
- **Installs but the GUI doesn't come up** → USB-recover with any vendor image
  (`references/User Configurated Version(UI).img`, `Original Version 260309.img`,
  or the OTA `.img`), then tell me — we'd compare our `mksquashfs` flags against
  the vendor more closely (`unsquashfs -s`).

### A2. `build/UI-carswap-screenoff.img` (optional, only if A1 worked)

Same tiles **+** long-press-home → screen off. Riskier: it patches
`libzkgui.so` (adds an RWX segment). Same recovery path as A1.
**Rebuild it the mksquashfs way too** — the copy in `build/` is still the old
hand-rolled one. Host: stage the tree but keep the patched `libzkgui.so` (don't
copy `libzkgui.so.orig` over it); then the same VM `mksquashfs` + host `zkfw
wrap` as A1.

### A3. canbus `.mce` — **only after the app image is confirmed working**

Two variants, each already named `can_tk668_bmw.mce` in its folder — copy one to
the USB as-is (no rename):

1. **`build/mce-origdate/can_tk668_bmw.mce`** first — stock + the `0x32E` patch +
   recomputed checksum, nothing else changed. If the filename was the only
   blocker, this flashes.
2. **`build/mce-newdate/can_tk668_bmw.mce`** — same, plus build stamp bumped to
   `202604040947`. Use if `origdate` is refused as a downgrade / too old.

- **Before** flashing: note **System / App / Mcu / Car / Canbus** from the
  firmware panel → send them to me.
- **Both refused** → send me the exact message; the co-processor is checking the
  firmware body and we need the vendor's current `.mce` to re-patch.
- **Flashes OK** → road-test day/night. Too early / too late → tell me the
  behaviour, I retune `NIGHT_MAX` / `DAY_MIN` in `mods/patch_canbus.py`.
- Recovery: re-flash the stock `can_tk668_bmw.mce` from
  `references/old version 20241107BM113.zip`.

---

## B. Ubuntu VM repack — DONE for `UI-carswap.img`, repeat per image

The VM (`~/Shared` = `C:\Shared`, PuTTY `127.0.0.1:2222`) is set up and
`mksquashfs` 4.5 confirmed. `UI-carswap.img` is already rebuilt this way. For any
other image (screen-off, EVO theme, a re-tune):

```
# HOST (git-bash, in d:\carplay) — stage the tree:
rm -rf /c/Shared/tree && cp -r build/tree /c/Shared/tree
cp build/libzkgui.so.orig /c/Shared/tree/lib/libzkgui.so   # tiles-only; SKIP for screen-off/EVO
rm -f /c/Shared/tree/.zkfw-meta.json
```
```bash
# VM (PuTTY):
rm -rf /tmp/tree && cp -r ~/Shared/tree /tmp/tree && cd /tmp
mksquashfs tree out.sqfs -comp xz -b 131072 -Xdict-size 128K -all-root -noappend -no-progress
sudo umount /tmp/m 2>/dev/null; rm -rf /tmp/m; mkdir /tmp/m
sudo mount -o loop,ro /tmp/out.sqfs /tmp/m && echo MOUNTED   # must print MOUNTED
sudo find /tmp/m -type f | wc -l                             # must be 958
sudo umount /tmp/m
cp /tmp/out.sqfs ~/Shared/out.sqfs
```
```
# HOST — seal + wrap:
python -m zkfw wrap /c/Shared/out.sqfs build/<name>.img
```

`zkfw wrap` runs the device's CRC+MD5 gate on the result. Full notes + the
"if still refused" table: [`img-seal-and-repack.md`](img-seal-and-repack.md).

---

## D. Ask the vendor (for later — not blocking)

- The **current** `can_tk668_bmw.mce` and `mcuUpdate_tk1130_05.mce`. Every OTA
  `.mce` URL serves the same 322 MB junk file. Our `.mce` is still 2024-11
  firmware code + the `0x32E` patch; if the co-processor protocol changed since,
  we'd want to re-patch their current image.

## E. For me — tell me which

- Commit `docs/settings-map.md` and the `references/*.png` mockups + `DSC09398.jpg`?
- Push `zkfw-toolkit-and-mods` to the remote / open a PR?
- Day/night: after A3, if `0x32E` byte 0 turns out not to be the ambient level
  (day/night stuck or inverted), the fallback is a **hardware** re-source of the
  MCU's GPIOA4 pin from a real light sensor — no firmware risk. Say the word and
  I'll write that up.
