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

## 4b. Co-processor RE progress (Option A, started 2026-09-01)

**`can_tk668_bmw.mce` is confirmed to be the right firmware.** Its strings:
`Ill_Status is change=%0x!`, `Door is change`, `Key is change`, `AC=ON/AC=OFF`,
`Acc_Status`, `Brake_Status`, `Safety_belt`, `ShengyuYouLiang` (fuel), `Temperature_Out`,
`Water_temperature`, `@can2 reset start!`, version `BM42510`.

Decoded so far:
- **Chip:** STM32F1-family, Cortex-M3, Thumb-2, load `0x08000000`, SP `0x20002fe8`,
  reset `0x08002169`. FLASH_ACR `0x40021000`, CAN1 `0x40006400`, CAN2 `0x40006800`
  (BMW K-CAN is on **CAN2** — "@can2 reset").
- **CAN RX helper @ `0x08003202`:** reads `RIxR >> 21` → standard ID, plus IDE/RTR/DLC
  and 8 data bytes, into a message struct (`+0`=id, `+9`=rtr, `+0xa`=dlc, `+0xb..0x12`=
  data[0..7]). Filters appear to be broad/pass-all; dispatch by ID is in software.
- **CAN filter config** uses the STM32 16-bit scale (`ID << 5`): confirmed IDs
  `0x130` (terminal/ignition) and `0x2FC` (doors) are present in that form.

**Blockers before a patch can be written:**
1. **CAN IDs `0x202` / `0x32E` do not appear as constants anywhere in this image** —
   not as `movw`, not as a `.word` literal, not in `<<5`/`<<21` filter form. Either the
   ID→signal dispatch table is elsewhere (not yet located), or **this 2024-10-31 build
   predates the `0x202` day/night logic** (the user's device runs a newer OTA'd can FW
   that isn't in the zip and the OTA link is dead).
2. **Version gate:** the `.mce` version field `@0x54` is `0x14` (20). If the running app
   image requires a can-FW version > 20, a patched *old* build is rejected regardless of
   content — this is exactly the rejection the user hit before.

**No current firmware is available** (ADB shows nothing saved on the box; OTA dead) — so
the RE is against the 2024-10-31 build.

### What the 2024-10-31 `can_tk668_bmw.mce` actually is

Mapped the full CAN pipeline (STM32F1, Thumb-2, load 0x08000000):

```
CAN1_RX0 ISR 0x08000308 ─┐
CAN2_RX0 ISR 0x08000308 ─┤ read frame -> struct   (helper 0x08003202)
                          │   CAN1 frame -> 0x200001d8, ready flag 0x20000000
                          │   CAN2 frame -> 0x200001ec, ready flag 0x20000001
poller 0x08002de0 ────────┘
   flag 0x20000000 -> fn 0x08000350   "CAN1 frame processor"
   flag 0x20000001 -> fn 0x0800198c   (only handles ID 0x273: a handshake)
fn 0x08000350  = a CAN GATEWAY: inspects IDs 0x267 / 0x264 / 0x1D6 / 0x1B8 and their
                 data bytes, forwards selected frames between buses via TX helper
                 0x08003fd0 / 0x080032e8.
```

**This build is primarily a CAN bus-bridge.** The signal-decode debug strings
(`Ill_Status is change=%0x!`, `Door…`, `AC=ON`…) are present in `.rodata` but **have no
code references** — the logging (and possibly the decode) is compiled out or lives in
the other processor. IDs `0x202` / `0x32E` are genuinely absent.

### Where the day/night decision most likely is

`libzkgui.so` receives it as serial type **`0x8d` byte `0xa`** on `/dev/ttyS1`. That
serial framing is produced by the **main MCU (`mcuUpdate_tk1130_05.mce`)**, which digests
data from `can_tk668` over an internal link. So the headlight-vs-ambient logic is likely
in `mcuUpdate` (also STM32F1, also has the same debug strings — not yet disassembled),
**or** in the newer `can_tk668` build we don't have.

### What would make this tractable (in rough order of value)

1. **A `/dev/ttyS1` capture** driving into and out of a tunnel — pins down the exact
   message + byte carrying day/night and confirms whether raw CAN or digested data
   crosses to the SoC. (~1 evening of RE saved.)
2. **A capture of the internal MCU↔can_tk668 link** — shows what `can_tk668` forwards.
3. Disassemble `mcuUpdate_tk1130_05.mce`'s serial-frame builder (find where type `0x8d`
   is emitted) and trace back — doable but slow without (1).

## 4c. `mcuUpdate_tk1130_05.mce` RE — day/night pipeline located

`mcuUpdate` is STM32F1 Cortex-M3, load 0x08000000, reset 0x08004189. It has **no CAN
controller** — it receives already-decoded signals from `can_tk668` over an internal
UART and reformats them onto `/dev/ttyS1` for the SoC.

**Confirmed day/night pipeline:**

```
raw signal struct  0x20001b44   (filled from can_tk668's UART frames)
   +5  = illumination bit (0 = day, 1 = night)      <-- current day/night source
   +8/+9 = other gear/ACC-ish signals
   +0xa..+0xe = dimming levels (copied to 0x2000014c, +5 clamped to 0x0f)

digested/SoC-facing struct  0x20002da4
   +4  = day/night byte sent to the SoC

sync loop @ ~0x08002830:
   0x08002912  r0 = digested[0x20002da4 + 4]
   0x08002918  r1 = raw     [0x20001b44 + 5]
   0x0800291a  if (r0 == r1) skip
   0x0800291e  r0 = raw[0x20001b44 + 5]
   0x08002924  digested[0x20002da4 + 4] = r0
   0x08002926  bl 0x08003b7c   ->  send serial frame type 0x8d {1 byte day/night}

serial frame builder @ 0x08003b7c:
   payload[0] = (*(u8*)0x20002da8 == 1) ? 1 : 0     (0x20002da8 = 0x20002da4 + 4)
   type = 0x8d ; len = 1 ;  bl 0x080017f8 (send_frame)
```

`libgui.so` on the SoC then dispatches serial type `0x8d` byte `0xa` →
`lk::set_link_night_mode()` (established earlier).

**The two patch shapes:**

- **(P1) mcuUpdate-only** — if `can_tk668` also forwards the *raw ambient-light byte*
  somewhere in the signal stream, replace the copy at `0x0800291e`–`0x08002924` with
  `digested[+4] = (ambient_byte <= T_low) ? 1 : 0` (+ hysteresis). ~20 bytes of Thumb
  in a code cave, mcuUpdate `.mce` re-summed + version bumped. Small.
- **(P2) can_tk668 too** — if ambient light never reaches mcuUpdate, patch `can_tk668`
  to sample CAN `0x32E` byte[0], threshold it, and write the result where the
  illumination bit currently enters its UART output.

**Still unknown (both need the same missing piece):** which `can_tk668→mcuUpdate` frame
carries illumination, and whether the raw ambient value is in it. A **`/dev/ttyS1`
capture** (or the internal-link capture) resolves this immediately — every other route
is slow blind disassembly of two stripped images.

### Honest assessment

Option A is real and now half-mapped, but finishing it blind is a multi-session
Cortex-M RE effort on an old build that may fail the version gate. **A serial capture is
worth ~an evening of RE.** Recommend: grab the `/dev/ttyS1` log; run Option C (vendor)
in parallel.

## 4d. mcuUpdate has no CAN hardware — confirmed, and can_tk668 re-scanned exhaustively

User confirmed from memory: **can_tk668 computes the 0/1 illumination bit and sends it
out already-decided** — matches the code (`mcuUpdate` only ever copies
`raw[0x20001b44+5]` verbatim, no computation). So the only place to change the CAN
source is **`can_tk668_bmw.mce`**; `mcuUpdate` cannot be the patch target (it has no
`0x40006400`/`0x40006800` CAN-peripheral reference anywhere — verified again).

Re-scanned `can_tk668` exhaustively for where that bit is computed:

- **Peripherals used:** CAN1 (`0x40006400`, internal bus) + CAN2 (`0x40006800`,
  external K-CAN, "@can2 reset") + USART1/2/3 + UART4 + GPIOA/B/C + DAC. So it *can*
  talk to `mcuUpdate` over UART — the earlier "no USART" read was wrong (bad scan).
- **The CAN1-side frame processor (`0x08000350`, ~0x500 bytes) is a CAN1⇄CAN2
  bridge with ISO-TP-style multi-frame reassembly** (nibble tags `0x10`/`0x20` = PCI
  first/consecutive-frame bytes), forwarding frames wholesale between the two buses
  based on a session-direction flag (`[0x20000007] == 0x32`). It is **not** a
  per-signal decoder.
- **Every CAN ID referenced anywhere in the 78 KB image** (via `movw`, `.word` literal
  pool, `<<5`/`<<21` filter encodings, and a full-image `cmp r,#imm` sweep):
  `0x130, 0x1A0, 0x1B4, 0x1B8, 0x1C2, 0x1D6, 0x1F6, 0x264, 0x267, 0x273, 0x2FC, 0x438`.
  **`0x202` and `0x32E` are absent from all of these.**

**Conclusion: the 2024-10-31 `can_tk668_bmw.mce` does not contain the
headlight→illumination decode at all.** It is a CAN gateway/bridge build; the
"`Ill_Status is change`" strings are leftover from a decoder that is either compiled
out here or only exists in a newer build (pushed via the now-dead OTA link). This is
not "I couldn't find it" — the ID space was searched exhaustively across the whole
image with four independent techniques.

### What this changes

Modifying existing 0x202 logic is off the table for this firmware — there is none to
modify. The remaining paths:

- **C (vendor)** — ask for a current `can_tk668_bmw.mce`/OTA package. Now the clearly
  preferred option: it also solves the version-gate risk in one step.
- **A′ (write new logic from scratch)** — add a small handler in the code cave that
  listens for K-CAN `0x32E` on CAN2, thresholds `byte[0]`, and sends the result to
  `mcuUpdate` in whatever format its illumination update expects. This is *more* work
  than patching existing logic (nothing to reuse) and still needs the
  can_tk668→mcuUpdate wire format, which is unconfirmed. A `/dev/ttyS1` capture doesn't
  help here (that's mcuUpdate→SoC); what would help is a capture/trace of the
  **internal UART between can_tk668 and mcuUpdate**, if that's physically accessible.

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
