# Why every self-made `.img` was rejected — the MD5 seal

**Symptom (recurring):** every modified app image — hand-patched or `zkfw`-packed —
is refused by the updater with

> 업그레이드 패키지 형식 오류, 업그레이드 패키지를 다시 생성해 주세요!
> ("upgrade package format error, please **regenerate** the upgrade package")

Vendor images (`Original Version 260309.img`, the OTA image, the third-party
`User Configurated Version(UI).img`) flash fine. The user confirmed the device's
acceptance check did **not** change across the OTA — only modified images fail.

## Root cause

The `.img` payload is a normal SquashFS 4.0 image **except its first 16 bytes**.
A stock SquashFS superblock starts with `hsqs` + `inode_count` + `mod_time` +
`block_size` (16 bytes). The vendor overwrites those 16 bytes with

```
MD5( <real 16-byte superblock> || <rest of the 4 KiB-padded payload> )
```

The real `inode_count` / `mod_time` / `block_size` survive only in the ZKSWEV
header mirror at `0x24 / 0x28 / 0x2c`. On update the device:

1. checks the header CRC32 at `0x238`,
2. reconstructs the real superblock `[0:16]` from the `0x24` mirror,
3. recomputes the MD5 over the reconstructed payload,
4. compares it to the shipped 16 bytes — **mismatch ⇒ "format error, regenerate"**,
5. only then mounts / flashes.

Proven: `Original Version 260309.img` and `User Configurated Version(UI).img` were
both rebuilt **byte-for-byte** from their extracted SquashFS bodies using only
this rule (`tests/` + `docs/` history).

### The bug in `zkfw`

`zkfw pack` copied the **vendor's** 16 bytes from `.zkfw-meta.json` verbatim onto
a payload it had just rebuilt with different compression. `MD5(new payload)` no
longer matched, so the device rejected it — exactly the "regenerate" case. The
third-party `User Configurated` image works because whoever built it recomputed
the seal (vendor tool, or the same discovery).

### The fix

`zkfw/container.py::build()` now seals `[0:16]` with a fresh MD5 over the payload
it is actually shipping. `zkfw/container.py::parse()` re-runs the device's full
CRC + MD5 gate and raises if it fails, so a bad seal can never leave the toolkit
again. `.zkfw-meta.json`'s old `blanked_prefix` is renamed `vendor_md5_seal` and
is informational only.

This is a pre-mount check — it says **nothing** about whether the rebuilt
SquashFS itself mounts on the device kernel. That is what the VM route below
nails down.

---

# Repacking with real `mksquashfs` (VM route)

**2026-09-07 — CONFIRMED: `zkfw`'s hand-rolled SquashFS writer is not
kernel-mountable.** In the VM, `mount -t squashfs -o loop` on a `zkfw sqfs` dump
fails ("bad superblock", no dmesg detail); `unsquashfs -s` still reads it, so two
Python readers + `unsquashfs`'s lenient parser are not enough. A real `mksquashfs`
image from the same tree mounts, `find` walks all 958 files, `cat` reads them.
So: **build every image with `mksquashfs` in the VM; `zkfw` only seals + wraps.**
`zkfw pack` on Windows is now for round-trip tests, not for images to flash.

**VM:** VirtualBox 7.1.10 + Ubuntu 22.04.5 LTS OVA, host↔guest share mounted at
`~/Shared` (`= C:\Shared`), SSH `127.0.0.1:2222` (`user` / `user`).
`mksquashfs` 4.5 is preinstalled (else `sudo apt-get install -y squashfs-tools`).

## Keep the wrapped image within the known-good size

The device checks the wrapped file against the app partition before installation.
The vendor OTA image `update2607latestOTA.img` is 20,689,468 bytes and has already
installed successfully, so use that as a conservative output limit:

```bash
python -m zkfw unpack "C:/Users/<you>/Downloads/UI-OTA-ID6-F20-LCI-v3.img" build/tree-v3
python -m zkfw unpack references/firmwares/update2607latestOTA.img build/base_ota
python mods/optimize_pngs.py build/tree-v3 --baseline build/base_ota
rm -f build/tree-v3/.zkfw-meta.json
rm -rf /c/Shared/tree && cp -r build/tree-v3 /c/Shared/tree
```

This preserves vendor PNGs that are byte-identical to the baseline and applies
high-quality palette quantization only to added or modified PNGs. The tool keeps
the original whenever the optimized version is larger or cannot meet the minimum
quality setting. `imagequant` and Pillow are included in `pip install -e ".[dev]"`.

For the uploaded `UI-OTA-ID6-F20-LCI-v3.img`, the original is 23,851,580 bytes,
3,162,112 bytes larger than the known-good OTA image. The image contains 131
additional files under `ui/id6/` and 175 modified or added PNGs that benefited
from optimization. Repacking the optimized tree with the local Python writer
estimates 18,018,876 bytes; the flashable build must still be made with
`mksquashfs` as described below. In the VM, build and return the payload:

```bash
rm -f /tmp/out.sqfs
cp -r ~/Shared/tree /tmp/tree
cd /tmp
mksquashfs tree out.sqfs -comp xz -b 131072 -Xdict-size 128K -all-root -noappend -no-progress
cp out.sqfs ~/Shared/out.sqfs
```

Pass the same size limit to `zkfw wrap`; it refuses to write an oversized `.img`:

```bash
python -m zkfw wrap /c/Shared/out.sqfs build/UI-OTA-ID6-F20-LCI-v3-compact.img --max-bytes 20689468
```

If wrapping reports that the limit was exceeded, keep the `.sqfs` for inspection,
optimize the modified PNGs, and rebuild it in the VM. The known-good limit is a
conservative reference, not a measurement of the partition's exact byte capacity.

**Host** — stage the tree (Windows, git-bash):
```bash
rm -rf /c/Shared/tree && cp -r build/tree /c/Shared/tree
python mods/optimize_pngs.py /c/Shared/tree --baseline build/base_ota
cp build/libzkgui.so.orig /c/Shared/tree/lib/libzkgui.so   # tiles-only build; omit for screen-off
rm -f /c/Shared/tree/.zkfw-meta.json                        # must not be packed
```

**VM** — build + kernel-check (a vboxsf share can't back a loop device, so copy to `/tmp`):
```bash
rm -rf /tmp/tree && cp -r ~/Shared/tree /tmp/tree && cd /tmp
mksquashfs tree out.sqfs -comp xz -b 131072 -Xdict-size 128K -all-root -noappend -no-progress
sudo umount /tmp/m 2>/dev/null; rm -rf /tmp/m; mkdir /tmp/m
sudo mount -o loop,ro /tmp/out.sqfs /tmp/m && echo MOUNTED    # <-- must print MOUNTED
sudo find /tmp/m -type f | wc -l                              # <-- must be 958
sudo umount /tmp/m
unsquashfs -s /tmp/out.sqfs                                   # comp xz / block 131072 / exportable
cp /tmp/out.sqfs ~/Shared/out.sqfs
```

**Host** — seal + wrap:
```bash
python -m zkfw wrap /c/Shared/out.sqfs build/UI-carswap.img
```

`zkfw wrap` reads `inode_count` / `mod_time` / `block_size` from the `.sqfs`
superblock, computes the MD5 seal, prepends the ZKSWEV header + CRC, and re-parses
the result through the device's gate. Flags come out as `0xC0` (no `-no-xattrs`,
so no `0x0200`; no compressor-options record with default xz) — matching the
vendor. Directory perms land at `0770 root:root`; the device runs as root so this
is fine.

### If `mksquashfs` output is still refused

Compare `unsquashfs -s` against the vendor image. Likely divergences and fixes:

| vendor | modern mksquashfs default | make it match |
|---|---|---|
| no compressor-options record, flag `0x0400` clear | writes an 8-byte xz options record, sets `0x0400` | try `-Xbcj` off (default) is not enough; a small post-processor can strip the record + clear the flag + shift the data section, or try `squashfs-tools-ng gensquashfs` which omits it |
| flag `0x0200` (NO_XATTRS) **clear** | `-no-xattrs` **sets** `0x0200` | drop `-no-xattrs`; xattrs are simply absent |
| all inodes uid/gid 0 | same with `-all-root` | keep `-all-root` |
| perms 0777/0755/0644 mixed (junk, device ignores them) | from the ext4 tree | irrelevant — device never checks perms |

The device mounts the vendor image, so a kernel-`mount`-clean `mksquashfs` image
is very likely accepted once the seal is correct.

---

# canbus `.mce` — "won't upload" was the filename

libzkgui `.rodata` (0x2cc09c…) lists the only paths the updater scans:

```
/mnt/extsd/can_tk668_bmw.mce      /mnt/usb1/can_tk668_bmw.mce
/mnt/usbotg/can_tk668_bmw.mce     /mnt/extsd/temp/can_tk668_bmw.mce
```

— the **exact name `can_tk668_bmw.mce`**. The old `can_tk668_bmw_0x32E.mce` was
never found, hence "the upload doesn't even start". `mods/patch_canbus.py` now
writes two variants, each under that name:

- `build/mce-origdate/can_tk668_bmw.mce` — header vs stock: **only** `@0x74` +
  the 49 patch bytes. Try first.
- `build/mce-newdate/can_tk668_bmw.mce` — above **+** `@0x34` bumped.

**`.mce` header** (no header checksum — only `@0x74` = `sum(payload)`):

| off | field | base (2024-11) | our build |
|---|---|---|---|
| `0x00` | u32 | `4` | unchanged |
| `0x04` | magic | `55aa55aa` | unchanged |
| `0x0C` | model | `d4500a_08` | unchanged (board match) |
| `0x34` | build stamp `YYYYMMDDHHMM` | `202410310947` | origdate: kept · newdate: `202604040947` |
| `0x44` | u16 version | `20` | `20` (kept) |
| `0x46` | u16 (board/proto id) | `138` | unchanged |
| `0x74` | `sum(payload)` u32 | — | recomputed |
| `0x7C` | record count | `2859` | unchanged (in-place patch, same length) |

`.mce` has **no MD5 seal and no filesystem**, so it can't fail for the `.img`'s
two reasons. `mcu_update_error2` ("MCU software-hardware version **mismatch**") is
a board check, not recency; nothing in libzkgui compares canbus recency before
sending. If **both** variants are refused, the co-processor bootloader is
validating the firmware body itself → get the vendor's **current**
`can_tk668_bmw.mce` (OTA `.mce` URLs all serve the same 322 MB junk) and re-patch
from that. `VERSION` in the patcher sets `@0x44` if it ever comes to that.

This `.mce` is still the **2024-11 firmware code** + the `0x32E` patch — only the
day/night decode changed; if the co-processor protocol moved on since then,
prefer re-patching the vendor's current image.
