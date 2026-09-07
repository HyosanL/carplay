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

`zkfw`'s SquashFS writer is hand-rolled. Two independent Python readers accept its
output and its xz matches the vendor (LZMA2, 128 KiB dict, CRC32), but it has
never been mounted by a real Linux kernel. For anything bigger than a PNG swap,
build the SquashFS with the real tool in a Linux VM and let `zkfw` only do the
seal + header.

**VM:** VirtualBox 7.1.10 + Ubuntu 22.04.5 LTS OVA, host↔guest share `C:\Shared`,
SSH `127.0.0.1:2222` (`user` / `user`).

```bash
sudo apt-get update && sudo apt-get install -y squashfs-tools   # mksquashfs 4.5

# FIRST: does the kernel mount what zkfw already builds?  (the test Windows can't run)
#   host:  python -m zkfw sqfs build/UI-carswap.img C:\Shared\carswap.sqfs
mkdir -p /tmp/m
sudo mount -o loop,ro /media/sf_Shared/carswap.sqfs /tmp/m   # errors here => writer is the bug
sudo tar -C /tmp/m -cf /dev/null . && echo "kernel read every file OK"
sudo umount /tmp/m
unsquashfs -s /media/sf_Shared/carswap.sqfs                  # compare comp / flags / block size
#   mounts + reads clean -> zkfw's writer is fine; the sealed .img should just flash.
#   mount or read fails  -> rebuild with mksquashfs below.

# tree/ = the unpacked image (from: python -m zkfw unpack <vendor>.img tree)
mksquashfs tree out.sqfs \
    -comp xz -b 131072 -Xdict-size 128K \
    -no-xattrs -all-root -noappend -no-progress \
    -mkfs-time 1730000000 -all-time 1730000000

# sanity: does *the kernel* mount it?  (the test zkfw can't do on Windows)
mkdir -p /tmp/m && sudo mount -o loop,ro out.sqfs /tmp/m && ls /tmp/m && sudo umount /tmp/m
unsquashfs -s out.sqfs        # compare block size / comp / flags to the vendor
```

Copy `out.sqfs` to the host, then:

```
python -m zkfw wrap out.sqfs build/UI-from-mksquashfs.img
```

`zkfw wrap` reads `inode_count` / `mod_time` / `block_size` from the `.sqfs`
superblock, computes the MD5 seal, and prepends the ZKSWEV header + CRC.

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

— the **exact name `can_tk668_bmw.mce`**. The old `build/can_tk668_bmw_0x32E.mce`
was never found, hence "the upload doesn't even start". `mods/patch_canbus.py` now
writes `build/can_tk668_bmw.mce`.

**Header stamps** (no header checksum — only `@0x74` = `sum(payload)`):

| off | field | base (2024-11) | our build |
|---|---|---|---|
| `0x0C` | model | `d4500a_08` | unchanged (board match) |
| `0x34` | build stamp `YYYYMMDDHHMM` | `202410310947` | **`202604040947`** — 1 month past the running app `T113-01-02-20260304-01` |
| `0x44` | u16 version | `20` | `20` (kept) |
| `0x46` | u16 (board/proto id) | `138` | unchanged |
| `0x74` | `sum(payload)` u32 | — | recomputed |

The co-processor's own reject string is `mcu_update_error2` = "MCU software-hardware
version **mismatch**" — a board/hardware check, not a recency gate; nothing in
libzkgui compares canbus recency before sending. So the rename + newer stamp
should be enough. If a flash still fails on version, set `VERSION` in the patcher
(`0x44`) and/or get the **current** `can_tk668_bmw.mce` from the vendor (the OTA
`.mce` URLs all serve the same 322 MB junk) to re-patch from a matching base.

This `.mce` is still the **2024-11 firmware code** + the `0x32E` patch — only the
day/night decode changed; if the co-processor protocol moved on since then,
prefer re-patching the vendor's current image.
