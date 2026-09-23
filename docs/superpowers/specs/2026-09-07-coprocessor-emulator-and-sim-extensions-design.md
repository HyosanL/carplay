# Co-processor firmware test harness (`emu/`) + `sim/` UI extensions

**Date:** 2026-09-07
**Status:** design approved (user delegated details)
**Prereq context:** `docs/daynight-findings.md`, `docs/img-seal-and-repack.md`

## Problem

The `can_tk668_bmw.mce` day/night patch (`mods/patch_canbus.py`, K-CAN `0x32E`
ambient decode) is **untested** and about to be flashed to the STM32
co-processor — the highest-risk mod, since co-processor recovery is harder than
the app image and there is no free downgrade. We need a way to run the real
firmware off-device, feed it synthetic K-CAN frames, and confirm the patch
behaves as designed **before** flashing. Separately, UI changes (EVO theme, car
tab, menu, day/night appearance) want a closer-to-device preview than `sim/`
currently gives.

No real K-CAN trace is available. A **logcat text capture** is (factory codes
`2580` start / `2582` copy-to-USB); `zkdebug` in `EasyUI.cfg` (an image we
already modify) can be flipped to `true` for richer frame logging.

## Goals

1. Execute the real `.mce` firmware (stock **and** patched) under emulation;
   inject synthetic K-CAN; capture SoC-UART output; assert the `0x32E` patch's
   control flow, thresholds, hysteresis, and that the `0x202` arm is dead — plus
   no regression in the rest of the CAN bridge.
2. Parse logcat captures into serial/day-night events — a golden reference for
   the emulator and a record of on-car behaviour.
3. Extend `sim/` so UI changes preview closer to the device (day/night,
   sub-menus, bezel).

## Non-goals

- Running `libzkgui.so` — needs the T113 rootfs (musl + base libs, absent from
  the UI partition) and Allwinner DISP2/ION kernel drivers that exist only on the
  SoC.
- Full-system T113 QEMU — no kernel, bootloader, or rootfs.
- libzkgui screen-off ARM emulation — **optional phase 5**; fiddly (fake
  Android-ish framework structs) and the app image has free recovery.
- Validating that `0x32E` byte 0 *is* a 0–16 ambient level — only a car K-CAN
  trace can. The emulator validates *our design*, not the vehicle.

## Target hardware facts (from `docs/daynight-findings.md`)

STM32F105/107 "connectivity line", dual bxCAN. `.mce` payload starts at flash
`0x08000000` with the Cortex-M vector table (initial SP `0x20002fe8`, reset
`0x08002169`). Peripherals: FLASH_ACR `0x40021000`, CAN1 `0x40006400`, CAN2
`0x40006800` (external K-CAN), USART1/2/3 + UART4, GPIOA `0x40010800`, GPIOB
`0x40010C00`, GPIOC `0x40011000`, SysTick/NVIC/SCB at `0xE000E000`+. Known code:
CAN1 RX0 ISR `0x08000308`, frame processor `0x08000350`, CAN-ID dispatcher hook
`0x08000852`, `0x202` handler `0x08000d64`, patch cave `0x0800ba0c`, UART framer
`0x0800022e`, decoded-state struct `0x20002b6c` (`+2` = Ill_Status).

## Approach

**Emulator: Unicorn, not Renode/QEMU.** The repo is Python + pytest end to end;
Unicorn (`pip install unicorn`) keeps the harness in-repo with full control and
no external toolchain. The firmware's peripheral surface for day/night is small
(CAN2 RX, one UART TX, SysTick, maybe GPIO). Renode has richer STM32F1 models and
is the fallback **only if** peripheral stubbing balloons past ~½ day.

**Staged**, so value lands early and the risky part is time-boxed.

### Stage 1 — `emu/` core + patch unit test (low risk, high value)

**`emu/stm32.py`** — `Stm32Core`: Unicorn `UC_ARCH_ARM`, Thumb / M-class.
- Memory: flash `0x08000000` (firmware, RO), SRAM `0x20000000` +64 KiB RW,
  peripheral windows `0x40000000`–`0x40030000` and `0xE0000000`–`0xE0100000` as
  MMIO served by read/write hooks (no backing store).
- `on_unhandled_mmio` — logs every unmodelled peripheral access (addr, size, PC).
  This is the primary debugging tool for Stage 2.
- API: `load_mce(path)` (strip the `0x80` header, map payload at `0x08000000`),
  `call(addr, r0=…, r1=…, r2=…, r3=…, stack_top=…) -> r0` (set LR to a sentinel,
  run until PC == sentinel), `mem`/`reg` accessors.

**`emu/test_patch.py`** (pytest) — drive the patch in isolation, no boot:
- Lay a fake CAN-frame record in SRAM: `r4 -> {[0]=can_id, [0xb]=byte0}`.
- Seed the decoded-state struct at `0x20002b6c`.
- `call(0x08000852)` — runs the displaced `movw` + `b.w 0x0800ba0c` (cave) →
  cave decodes → writes `state[+2]` → returns via `b.w 0x8000856`.
- Assert `state[+2]` for: `0x32E` byte0 ∈ {0,1,2}→night(1), {3}→unchanged,
  {4..16}→day(0); a non-`0x32E` id → cave falls through untouched.
- Load the **patched** `.mce` (`build/mce-origdate/…`) and also assert the
  `0x080008c0` arm is `nop` (bytes) and `0x08000852` is `b.w`.

Deliverable after Stage 1: the patch's threshold + hysteresis math and control
flow are proven against the real assembled bytes.

### Stage 2 — shallow firmware execution (the risk lives here, time-boxed ½–1 day)

**`emu/stm32.py`** grows peripheral models, only as deep as the boot path needs
(trace-driven from `on_unhandled_mmio`):
- RCC/FLASH/PWR — ready/locked/switched bits so clock init loops terminate.
- SysTick — counter incremented per translation block; COUNTFLAG on wrap.
- bxCAN CAN1/CAN2 — INAK/SLAK init handshake, TSR (TX empty), RF0R (FIFO count),
  RX mailbox regs (RI0R/RDT0R/RDL0R/RDH0R). `inject(bus, std_id, data)` pushes to
  that bus's RX FIFO0; pends the RX0 IRQ if enabled in IER + NVIC ISER.
- USART/UART — SR always TXE|TC; DR writes append to `tx[uart_idx]`.
- GPIOA/B/C — IDR/ODR store; `set_input(port,pin,level)`, ODR reads observable.
- NVIC/SCB — ISER/ICER/ISPR/ICPR + vector table offset; core dispatches the
  top pending+enabled IRQ (synthetic exception frame, PC = handler, LR =
  `0xFFFFFFF9`); EXC_RETURN magic on PC fetch pops the frame.

**`emu/frames.py`** — SoC↔co-processor serial codec: `encode`/`decode` for
`AA 55 <len> <type> <payload…> <crc16>` and the `88 55 …` variant; crc16
matching the framer at `0x0800022e` (derive the polynomial from the firmware).

**`emu/canbus.py`** — `CanbusRig(mce_path)`:
- `boot(max_insns, boot_until=None)` — run reset handler to the main loop
  (PC dwell heuristic, or explicit address).
- `inject_kcan(std_id, data)` — frame on CAN2.
- `pump(rounds=N)` — service the main loop + pending IRQs.
- `serial_out()` — `frames.decode(core.tx[SOC_UART])` since last call → `[(type,
  payload)]`. `SOC_UART` resolved by observing which UART the firmware configures
  at boot.
- `state()` — decoded-state struct snapshot (Ill_Status + documented fields).

**`emu/test_daynight.py`** (pytest):
- `stock` baseline: `0x202` byte0 `&0xFE==0xFE` → day (Ill=0) else night (Ill=1);
  a type-`0x8d` frame with the matching bool is emitted. Documents current
  behaviour.
- `patched` 0x32E sweep: {0,1,2}→night, {3}→hold, {4..16}→day.
- `patched` hysteresis sequence: 10→3→2→3→4 ⇒ day, day, night, night, day.
- `patched` 0x202 dead: any `0x202` ⇒ Ill unchanged.
- `regression`: inject door / ACC / a few other forwarded K-CAN ids; stock vs
  patched differ *only* in the day/night path.
- `frame integrity`: every emitted serial frame decodes with a valid crc16 and a
  known type byte.

If Stage 2 stalls on peripheral modelling past the time box: fall back to Renode
for `emu/canbus.py` (keep `emu/frames.py`, `emu/test_*` interfaces), or ship
Stage 1 + Stage 3 + Stage 4 and revisit.

### Stage 3 — `emu/logtools.py`

- `parse_logcat(text)` → chronological events: uart opens (`openUart
  pFileName=…`), night-mode transitions (`set_link_night_mode`, `night`),
  version reports, raw frame dumps if `zkdebug` was on.
- `emu/test_logtools.py` — synthetic sample now; when a real capture lands in
  `references/`, a test asserts `CanbusRig.serial_out()` for the same vehicle
  state matches the frames the log shows.

### Stage 4 — `sim/` extensions (additive, no core changes)

- `sim/server.py` + `app.js` — a day/night switch in the browser; `sim/render.py`
  gains `--night`.
- `sim/menu.py` + `app.js` — click-through to sub-menus (the 2-level structure is
  already encoded in `menu.py`).
- `sim/render.py` — optional `--bezel`: composite the render into a device-frame
  PNG at the true aspect ratio.
- No change to the `.ftu` decoder or the core renderer.

### Stage 5 — optional: `emu/arm_lib.py` (screen-off patch)

Only if Stages 1–2 went smoothly. Unicorn ARM (non-Thumb) runner for
`libzkgui.so`; stub the PLT (`getInstance`, `backlightOn/Off`, `resetUserTimer`,
`unregisterUserTimer`); drive `mainActivity::onTouchEvent` with a fake
MotionEvent + `this`; assert: DOWN in home box → `resetUserTimer(id,700)`; UP →
`unregisterUserTimer`; manual timer fire → `onTimer` → `g_state=1` +
`backlightOff`; DOWN while `g_state!=0` → `backlightOn` + return 3.

## Components & boundaries

| unit | does | used by | depends on |
|---|---|---|---|
| `emu/stm32.py` | Unicorn Cortex-M core + MMIO peripheral models | `canbus.py`, tests | `unicorn` |
| `emu/frames.py` | SoC↔co-proc serial framing codec | `canbus.py`, `logtools.py`, tests | stdlib |
| `emu/canbus.py` | boot a `.mce`, inject K-CAN, read UART + state | tests, future `sim` feed | `stm32.py`, `frames.py` |
| `emu/logtools.py` | logcat text → events | tests | `frames.py` |
| `sim/*` (extended) | UI layout preview | user | Pillow, existing |

## Dependencies

- `unicorn` (pip) — new. Add a `requirements-dev.txt` and note it in the memory
  env section. Everything else is stdlib + existing (Pillow).

## Risks

| risk | mitigation |
|---|---|
| CAN/boot init hangs on an unmodelled register | `on_unhandled_mmio` logs it; stub incrementally; `boot_until` to skip init |
| reset→main path touches more than expected | same logger; time-box Stage 2, Renode fallback |
| Cortex-M exception-return in Unicorn (EXC_RETURN, MSP/PSP) | handled explicitly in `stm32.py`; known pattern |
| which UART is the SoC link | observe the firmware's UART config writes at boot; else try each |
| emulator proves design, not vehicle reality | stated in README; logcat golden-ref + car test close the gap; thresholds stay provisional |

## Build order

Stage 1 → 2 → 3 → 4, then optional 5. Each stage lands working, tested code.
