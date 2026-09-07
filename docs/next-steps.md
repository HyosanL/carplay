# Next steps — 2026-09-07

Two root causes found and fixed (commit `462cb5c`); nothing is verified on the
device yet. Order matters: **app image first, confirm it boots, then the `.mce`.**

Background: [`img-seal-and-repack.md`](img-seal-and-repack.md) ·
[`INSTALL.md`](INSTALL.md).

---

## A. Flash test — needs the car + a USB stick

### A1. `build/UI-carswap.img` (do this first — lowest risk)

Only two PNG files differ from the image the device already runs; zero binary
patching. Normal USB app-image update.

- **Installs OK** → the MD5-seal fix works. Go to A2 / B.
- **"업그레이드 패키지 형식 오류" again** → tell me. Something beyond the seal
  (I'd want a photo of the exact message + which slot/method).
- **Installs, but the GUI doesn't come up** → USB-recover with any vendor image
  (`references/User Configurated Version(UI).img`, `Original Version 260309.img`,
  or the OTA `.img`). Then the kernel can't mount our hand-rolled SquashFS →
  do section **C** before trying again.

### A2. `build/UI-carswap-screenoff.img` (optional, only if A1 worked)

Same tiles **+** long-press-home → screen off. Riskier: it patches
`libzkgui.so` (adds an RWX segment). Same recovery path as A1.

### A3. `build/can_tk668_bmw.mce` — canbus, **only after the app image is confirmed working**

- Copy to the USB stick **keeping the name exactly `can_tk668_bmw.mce`**.
- **Before** flashing: note the **System / App / Mcu / Car / Canbus** versions
  from the firmware panel. Send them to me.
- Flash via the canbus firmware update.
  - **"version mismatch" / refuses** → send me the message + the versions above;
    I'll set the integer version field.
  - **Flashes OK** → road-test day/night. Switches too early or too late → tell
    me the behaviour and I'll retune the `2` / `4` ambient thresholds
    (`mods/patch_canbus.py`, `NIGHT_MAX` / `DAY_MIN`).
- Recovery: re-flash the stock `can_tk668_bmw.mce` from
  `references/old version 20241107BM113.zip`.

---

## B. Ubuntu VM — finish the setup you started

VirtualBox 7.1.10 + Ubuntu 22.04.5 LTS `.ova`, share `C:\Shared`,
PuTTY `127.0.0.1:2222` (`user` / `user`).

```bash
sudo apt-get update && sudo apt-get install -y squashfs-tools
```

Then the **kernel mount test** — the one check Windows can't do:

```
# on the host:
python -m zkfw sqfs build/UI-carswap.img C:\Shared\carswap.sqfs
```
```bash
# in the VM:
mkdir -p /tmp/m
sudo mount -o loop,ro /media/sf_Shared/carswap.sqfs /tmp/m   # error here = our writer is the bug
sudo tar -C /tmp/m -cf /dev/null . && echo "read every file OK"
sudo umount /tmp/m
unsquashfs -s /media/sf_Shared/carswap.sqfs
```

- **Mounts + reads clean** → our SquashFS is fine; A1 failing (if it did) is
  something else.
- **Fails** → section C is required for every image bigger than a PNG swap.

## C. Real `mksquashfs` repack (if B shows our writer is bad, or A1's GUI won't boot)

Full recipe in [`img-seal-and-repack.md`](img-seal-and-repack.md). Short form,
in the VM:

```bash
python3 -m zkfw unpack "<vendor>.img" tree      # or copy build/tree from the host
mksquashfs tree out.sqfs -comp xz -b 131072 -Xdict-size 128K \
    -no-xattrs -all-root -noappend -no-progress
sudo mount -o loop,ro out.sqfs /tmp/m && ls /tmp/m && sudo umount /tmp/m
```
```
# back on the host:
python -m zkfw wrap out.sqfs build/UI-from-mksquashfs.img
```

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
