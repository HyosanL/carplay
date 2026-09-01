# Day/night trigger (`0x202` → `0x32E`) — reverse-engineering findings

**Date:** 2026-09-01
**Goal:** stop the monitor staying dimmed for ~2 min after a tunnel (BMW keeps the low
beam energised for bulb-thermal protection) by driving day/night off the IHKA
ambient-light sensor (`0x32E` byte[0], `0` = dark … `16` = bright) instead of the
headlight low-beam status (`0x202`).

## 1. The decision is **not** in the app image

`libzkgui.so` (the GUI process in the flashable `.img`) contains **no `0x202` / `0x32E`
constant anywhere in `.text`** (checked every immediate and `movw`). It does not decode
CAN.

What it does: a serial-frame dispatcher (`parseProtocol` @ `0xfebd4`, frames are
`AA 55 <len> <type> <payload…> <checksum>`) hands each frame to listeners as an
`SProtocolData` struct. The big listener at `0x1f6878` switches on the 1-byte message
type (`SProtocolData.byte[4]` ∈ {`0x81 0x83 0x8a 0x8d 0xd0 0xd2 0xde`}):

- **type `0x8d`** carries day/night. Handler at `0x1f6a78`:
  `r4 = SProtocolData.byte[0xa]` (`0` = day, `1` = night) → stored to a global at
  `+0x45` → `lk::set_link_night_mode(bool)` (`0x119c44`) is called at `0x1f6aa4` /
  `0x1f6df4` with that byte. The global `+0x45` is also written at `0x1f7368` /
  `0x1f7494`.

So the SoC receives the day/night decision **already made** by a co-processor. Patching
`libzkgui.so` to "use `0x32E`" is not possible — `libzkgui.so` never sees a CAN ID.

## 2. Where the decision actually is

Three co-processors, all in the old-version zip (`references/old version
20241107BM113.zip`, 2024-10-31 builds):

| file | chip | role |
|---|---|---|
| `can_tk668_bmw.mce` (78 624 B) | TK668 | K-CAN decoder |
| `mcuUpdate_tk1130_05.mce` (72 040 B) | main MCU | system/serial bridge |
| `107Update.bin` (83 928 B) | "107" (Cortex-M, flash `0x08000000`) | "Car display" processor |

One of these reads K-CAN `0x202`, decides day/night, and sends serial type `0x8d` to the
SoC. (Grepping the raw firmware for `0x0202` / `0x032E` as u16 gave only false positives
— code/data coincidences — so the CAN IDs are likely in a decode table or byte-swapped;
identifying the right chip needs Thumb-2 / ARM disassembly of ~80 KB.)

## 3. Update-file format (decoded — no signatures)

`.mce` = **128-byte header + payload**:

```
0x00  4   0x00000004
0x04  4   0xAA55AA55                       magic
0x08  4   payload length                   (file length − 128)
0x0C  ~   "d4500a_08"                      build id
0x3C  4   "APPL"
0x44  16  build timestamp e.g. 202410310947
0x54  ~   version field   CAN=0x14 (20), MCU=0x12 (18)   <- the app-image version gate
0x74  4   32-bit additive sum of the payload   <- the ONLY integrity check
0x78  4   frame/record count
```

`107Update.bin` is a raw Cortex-M image (vector table at 0; SP `0x2000e928`,
reset `0x0801c671`). Its trailer (last 16 B `02 04 06 08 …`) may hold a length/CRC.

**Implication:** a modified `.mce` only needs the sum at `0x74` recomputed and the
version at `0x54` set high enough — there is no crypto signature. This mirrors the app
`.img`, whose only check is the header CRC32 that `zkfw` already handles. The user's past
rejected canbus-FW mod almost certainly failed on one of those two fields.

## 4. Constraints (from the user)

- App `.img`: no version check, downgrade is free.
- Canbus/MCU FW: **version-gated** — must be ≥ what the running app image requires. Only
  old-version co-processor FW is available (OTA link dead). The vendor may supply newer
  FW if asked.

## 5. Options

### A — patch the co-processor firmware
Disassemble the three `.mce`/`.bin`, find which decodes `0x202` for day/night, change it
to threshold `0x32E` byte[0] (night ≤ 2 / day ≥ 4, with hysteresis + a few-frame
debounce), recompute the sum at `0x74`, and bump the version at `0x54` to ≥ the required
value. **Risk:** ~80 KB of Thumb-2/ARM RE per firmware; the running app image may demand
a newer FW than the fake version bump satisfies; on-car iteration needed. Recovery = the
device is USB-recoverable and the vendor can re-send FW.

### B — app-side override *(recommended first)*
If **some serial message already carries the raw ambient-light byte** to `libzkgui.so`,
add a code-cave hook (same technique the community build already uses in `libzkgui.so`)
that, on that message, applies the threshold and calls `set_link_night_mode` directly —
ignoring the co-processor's `0x8d` decision. Stays entirely on the app-`.img`
toolchain (`zkfw`), can't brick anything the recovery image doesn't fix, no version
gate.
**Gate:** need a serial capture from the device. Log `/dev/ttyS1` @115200 (or the
MCU→SoC line) while driving **into and out of a tunnel** in daylight. If a byte in some
frame tracks ambient light, B is viable — identify `(type, offset, dark/bright values)`
and I write the patch. If no such byte exists, B is impossible.

### C — ask the vendor
Request firmware that switches day/night on `0x32E`. Lowest effort/risk; depends on
vendor cooperation. Worth doing in parallel with B.

## 6. Recommendation

1. **C in parallel** — email the vendor now.
2. **B** — capture serial traffic through a tunnel; if the ambient byte is there, it's a
   small `libzkgui.so` patch delivered as a normal `zkfw`-repacked `.img`.
3. **A** only if B is impossible and the vendor won't help — and first confirm the app
   image's required co-processor version so we know the version bump is even accepted.
