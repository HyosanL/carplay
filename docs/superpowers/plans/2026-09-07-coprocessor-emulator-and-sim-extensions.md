# Co-processor Emulator + sim/ Extensions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the real `can_tk668_bmw.mce` firmware off-device under Unicorn to verify the `0x32E` day/night patch before the risky co-processor flash, plus additive `sim/` UI-preview tweaks.

**Architecture:** A staged Unicorn (`UC_ARCH_ARM`, Thumb/M-class) harness under `emu/`. Stage 1 calls straight into the patch code cave with a fake CAN-frame record in SRAM — no boot, proves the threshold/hysteresis/control-flow of the real assembled bytes. Stage 2 adds trace-driven peripheral models (CAN2 RX, one UART TX, SysTick, NVIC) so the firmware boots to its main loop and we can inject K-CAN and capture the SoC-UART frames it emits. Stage 3 parses logcat text into events. Stage 4 extends `sim/` (day/night, sub-menus, bezel). Everything is pytest, matching the existing repo.

**Tech Stack:** Python 3.12, `unicorn` (pip), `capstone` (already present), Pillow (already present), pytest.

## Progress (2026-09-07)

- **Task 1 DONE** — `emu/stm32.py` (`Stm32Core`), `tests/test_emu_stm32.py`, `requirements-dev.txt`, `patched_mce` fixture. Commit `23e2d12`. Notes: `call()` takes `**regs` (seed any register by name); the sentinel lives in high SRAM (`0x2000FF00`), no extra `mem_map` — mapping a low page segfaults unicorn on Windows. `pyproject.toml` disables the pytest faulthandler plugin (benign unicorn SEH on init).
- **Task 2 DONE** — `tests/test_emu_patch.py`, 10 tests green. The `0x32E` threshold / hysteresis / `0x202`-dead / fall-through all verified against `build/mce-origdate/can_tk668_bmw.mce`. Patched hook bytes at `0x08000852` = `0b f0 db b8`. Commit `66f6913`.
- **Task 3 DONE** — `emu/frames.py` + `tests/test_emu_frames.py`, 4 green. Commit `69a26ee`. The live-framer cross-check is deferred to Task 4 (needs the USART model).
- **RESUME AT Task 4.** 57 tests pass (`-m "not slow"`). Fresh session recommended — Task 4 is exploratory.

## Global Constraints

- Python interpreter: `C:\Users\User\AppData\Local\Programs\Python\Python312\python.exe` (bare `python` may hit the Windows Store stub).
- Use the Bash tool for `python - <<'PY'` heredocs; PowerShell has none. Console is cp949 — set `PYTHONIOENCODING=utf-8` for any script that prints non-ASCII, or write output to a file and Read it.
- Firmware base address `0x08000000`; `.mce` payload starts at file offset `0x80` (the 128-byte header). Vector table: initial SP `0x20002fe8`, reset `0x08002169`.
- STM32F105/107: SRAM `0x20000000` size 64 KiB; CAN1 `0x40006400`, CAN2 `0x40006800` (external K-CAN); GPIOA `0x40010800`, GPIOB `0x40010C00`, GPIOC `0x40011000`; SysTick/NVIC/SCB `0xE000E000`+.
- Decoded vehicle-state struct at SRAM `0x20002b6c`; `+2` = `Ill_Status` (1 = night, 0 = day).
- Patch anchors (patched `.mce` = `build/mce-origdate/can_tk668_bmw.mce`): dispatcher hook `0x08000852` (`b.w 0x0800ba0c`); `0x202` arm `0x080008c0` (`nop` = bytes `00 bf`); code cave `0x0800ba0c`; cave literal (STATE addr) at `0x0800ba34` = `6c 2b 00 20`.
- Serial framer `0x0800022e` — signature `frame(u8 type=r0, u8* payload=r1, u32 len=r2)`. Wire format (from disasm): `AA 55 00 <L> <type> <payload…> <cksum>` where `L = (len + 2) & 0xFF` and `cksum = (L + type + sum(payload)) & 0xFF`. It is an **8-bit additive checksum, not CRC16.**
- Day/night frame (sender `0x08001e94`): `type = 0x8D`, `len = 1`, `payload = [Ill_Status]`. Day = `AA 55 00 03 8D 00 90`; night = `AA 55 00 03 8D 01 91`.
- `0x202` handler `0x08000d64`: `byte0 = frame[+0xB]`; `(byte0 & 0xFE) == 0xFE` → `Ill_Status = 0` (day) else `1` (night). The frame record has the CAN id as a LE word at `[+0]` and data bytes from `[+0xB]`.
- Cave logic (`mods/patch_canbus.py`): for id `0x32E`, `b0 = frame[+0xB]`; `b0 <= 2` → `Ill_Status = 1`; `b0 >= 4` → `Ill_Status = 0`; `b0 == 3` → leave `Ill_Status` unchanged. Non-`0x32E` ids fall through the cave untouched.
- New dependency `unicorn` goes in a new `requirements-dev.txt`; do not add it to any runtime path.
- Commit after every task. Commit messages: `feat:` / `test:` / `docs:` prefix, end with the `Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>` trailer.

---

## File Structure

**Create:**
- `requirements-dev.txt` — `unicorn` pin
- `emu/__init__.py` — empty
- `emu/stm32.py` — `Stm32Core`: Unicorn Cortex-M core, memory map, MMIO hook + unhandled-access log, `load_mce`, `call`, mem/reg accessors (Stage 1); peripheral models (Stage 2)
- `emu/frames.py` — `encode(type, payload) -> bytes`, `decode(stream) -> list[Frame]`, `Frame` namedtuple; the additive-checksum codec
- `emu/canbus.py` — `CanbusRig`: boot a `.mce`, `inject_kcan`, `pump`, `serial_out`, `state`
- `emu/logtools.py` — `parse_logcat(text) -> list[LogEvent]`
- `emu/README.md` — how to run, what is stubbed, the "proves design not vehicle" caveat
- `tests/test_emu_stm32.py`, `tests/test_emu_frames.py`, `tests/test_emu_patch.py`, `tests/test_emu_daynight.py`, `tests/test_emu_logtools.py`
- `tests/test_sim_daynight.py`
- `tests/fixtures/logcat_sample.txt` — hand-written sample log

**Modify:**
- `sim/render.py` — add `--night`, `--bezel`
- `sim/server.py` + `sim/app.js` + `sim/app.css` — day/night switch, sub-menu click-through
- `sim/menu.py` — expose the sub-menu tree if not already navigable
- `tests/conftest.py` — add a `patched_mce` fixture path
- memory `project-zkfw-monitor-mods.md` env note — `unicorn` dep + `emu/` summary

---

## Task 1: `Stm32Core` — load + call, MMIO logger

**Files:**
- Create: `requirements-dev.txt`, `emu/__init__.py`, `emu/stm32.py`, `tests/test_emu_stm32.py`
- Modify: `tests/conftest.py`

**Interfaces:**
- Produces:
  - `emu.stm32.Stm32Core()` — constructor maps memory.
  - `Stm32Core.load_mce(path: str | Path) -> None` — reads the file, maps `file[0x80:]` at `0x08000000`.
  - `Stm32Core.write_mem(addr: int, data: bytes) -> None`, `read_mem(addr: int, size: int) -> bytes`
  - `Stm32Core.set_reg(name: str, val: int)`, `get_reg(name: str) -> int` (`"r0".."r15"`, `"sp"`, `"pc"`, `"lr"`)
  - `Stm32Core.call(addr: int, *, r0=0, r1=0, r2=0, r3=0, stack_top=0x20002fe8, max_insns=100_000) -> int` — pushes a sentinel return address, runs until `pc == sentinel`, returns `r0`.
  - `Stm32Core.unhandled_mmio: list[tuple[str, int, int, int]]` — `(op, addr, size, pc)` for every access to a mapped-but-unmodelled peripheral byte.
  - Module constant `SRAM_BASE = 0x20000000`, `FLASH_BASE = 0x08000000`, `STATE_ADDR = 0x20002b6c`.

- [ ] **Step 1: Write `requirements-dev.txt`**

```
# dev/test only — never imported at runtime
unicorn==2.1.1
```

- [ ] **Step 2: Write the failing test**

`tests/test_emu_stm32.py`:
```python
import struct
import pytest
from pathlib import Path

from emu.stm32 import Stm32Core, FLASH_BASE, SRAM_BASE

MCE = Path("build/mce-origdate/can_tk668_bmw.mce")


@pytest.mark.skipif(not MCE.exists(), reason="run mods/patch_canbus.py first")
def test_load_mce_maps_vector_table():
    core = Stm32Core()
    core.load_mce(MCE)
    sp, reset = struct.unpack("<II", core.read_mem(FLASH_BASE, 8))
    assert sp == 0x20002FE8
    assert reset == 0x08002169  # thumb bit not stripped here; that's the raw word


def test_call_runs_a_thumb_stub_and_returns_r0():
    core = Stm32Core()
    # movs r0, #42 ; bx lr   ->  2a20 7047
    core.write_mem(SRAM_BASE + 0x100, bytes.fromhex("2a207047"))
    out = core.call(SRAM_BASE + 0x100 + 1)  # +1 = thumb
    assert out == 42


def test_unhandled_mmio_is_logged_not_fatal():
    core = Stm32Core()
    # ldr r0,[r1] ; bx lr  with r1 = an unmodelled peripheral addr
    core.write_mem(SRAM_BASE + 0x200, bytes.fromhex("086800470000"))
    core.set_reg("r1", 0x40006800)  # CAN2 base, unmodelled in stage 1
    core.call(SRAM_BASE + 0x200 + 1)
    assert any(e[1] == 0x40006800 for e in core.unhandled_mmio)
```

- [ ] **Step 3: Run — expect failure**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_stm32.py -v`
Expected: `ModuleNotFoundError: No module named 'emu'`

- [ ] **Step 4: Install unicorn**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pip install -r requirements-dev.txt`
Expected: `Successfully installed unicorn-2.1.1`

- [ ] **Step 5: Implement `emu/__init__.py` (empty) and `emu/stm32.py`**

```python
"""Minimal Unicorn Cortex-M3 core for running can_tk668 / mcuUpdate firmware."""
from __future__ import annotations

import struct
from pathlib import Path

from unicorn import (
    Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_MEM_READ_UNMAPPED,
    UC_HOOK_MEM_WRITE_UNMAPPED, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE,
)
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4,
    UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8, UC_ARM_REG_R9,
    UC_ARM_REG_R10, UC_ARM_REG_R11, UC_ARM_REG_R12, UC_ARM_REG_SP, UC_ARM_REG_LR,
    UC_ARM_REG_PC, UC_ARM_REG_CPSR,
)

FLASH_BASE = 0x08000000
FLASH_SIZE = 0x00040000            # 256 KiB, covers every .mce we have
SRAM_BASE = 0x20000000
SRAM_SIZE = 0x00010000             # 64 KiB (F105/107)
PERIPH_BASE = 0x40000000
PERIPH_SIZE = 0x00030000           # 0x40000000..0x40030000
CORE_PERIPH_BASE = 0xE0000000
CORE_PERIPH_SIZE = 0x00100000
STATE_ADDR = 0x20002B6C

_SENTINEL = 0x0000FFF0             # unmapped-but-reserved return marker; see call()

_REGS = {
    "r0": UC_ARM_REG_R0, "r1": UC_ARM_REG_R1, "r2": UC_ARM_REG_R2, "r3": UC_ARM_REG_R3,
    "r4": UC_ARM_REG_R4, "r5": UC_ARM_REG_R5, "r6": UC_ARM_REG_R6, "r7": UC_ARM_REG_R7,
    "r8": UC_ARM_REG_R8, "r9": UC_ARM_REG_R9, "r10": UC_ARM_REG_R10, "r11": UC_ARM_REG_R11,
    "r12": UC_ARM_REG_R12, "sp": UC_ARM_REG_SP, "lr": UC_ARM_REG_LR, "pc": UC_ARM_REG_PC,
}


class Stm32Core:
    def __init__(self) -> None:
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        self.uc.mem_map(FLASH_BASE, FLASH_SIZE)
        self.uc.mem_map(SRAM_BASE, SRAM_SIZE)
        self.uc.mem_map(PERIPH_BASE, PERIPH_SIZE)
        self.uc.mem_map(CORE_PERIPH_BASE, CORE_PERIPH_SIZE)
        self.unhandled_mmio: list[tuple[str, int, int, int]] = []
        self._mmio_read: dict[int, "callable"] = {}
        self._mmio_write: dict[int, "callable"] = {}
        self.uc.hook_add(UC_HOOK_MEM_READ, self._on_read, begin=PERIPH_BASE, end=PERIPH_BASE + PERIPH_SIZE)
        self.uc.hook_add(UC_HOOK_MEM_WRITE, self._on_write, begin=PERIPH_BASE, end=PERIPH_BASE + PERIPH_SIZE)
        self.uc.hook_add(UC_HOOK_MEM_READ, self._on_read, begin=CORE_PERIPH_BASE, end=CORE_PERIPH_BASE + CORE_PERIPH_SIZE)
        self.uc.hook_add(UC_HOOK_MEM_WRITE, self._on_write, begin=CORE_PERIPH_BASE, end=CORE_PERIPH_BASE + CORE_PERIPH_SIZE)

    # --- memory / regs ---
    def load_mce(self, path: str | Path) -> None:
        blob = Path(path).read_bytes()
        self.uc.mem_write(FLASH_BASE, blob[0x80:])

    def write_mem(self, addr: int, data: bytes) -> None:
        self.uc.mem_write(addr, bytes(data))

    def read_mem(self, addr: int, size: int) -> bytes:
        return bytes(self.uc.mem_read(addr, size))

    def set_reg(self, name: str, val: int) -> None:
        self.uc.reg_write(_REGS[name], val & 0xFFFFFFFF)

    def get_reg(self, name: str) -> int:
        return self.uc.reg_read(_REGS[name]) & 0xFFFFFFFF

    # --- MMIO ---
    def on_mmio_read(self, addr: int, fn) -> None:
        self._mmio_read[addr] = fn

    def on_mmio_write(self, addr: int, fn) -> None:
        self._mmio_write[addr] = fn

    def _on_read(self, uc, access, address, size, value, user):
        base = address & ~0x3
        fn = self._mmio_read.get(base)
        if fn is not None:
            uc.mem_write(base, struct.pack("<I", fn() & 0xFFFFFFFF))
        else:
            self.unhandled_mmio.append(("r", address, size, self.get_reg("pc")))

    def _on_write(self, uc, access, address, size, value, user):
        base = address & ~0x3
        fn = self._mmio_write.get(base)
        if fn is not None:
            fn(value & 0xFFFFFFFF)
        else:
            self.unhandled_mmio.append(("w", address, size, self.get_reg("pc")))

    # --- execution ---
    def call(self, addr: int, *, r0=0, r1=0, r2=0, r3=0,
             stack_top=0x20002FE8, max_insns=100_000) -> int:
        for n, v in (("r0", r0), ("r1", r1), ("r2", r2), ("r3", r3),
                     ("sp", stack_top), ("lr", _SENTINEL | 1)):
            self.set_reg(n, v)
        self.uc.emu_start(addr | 1, _SENTINEL, count=max_insns)
        return self.get_reg("r0")
```

Notes for the implementer:
- The `_on_read` trick (writing the value back into the mapped page then letting the read complete) works because `PERIPH_BASE` is a real mapped region. If your Unicorn version double-fires the hook, guard with a re-entrancy flag.
- `_SENTINEL` is inside the FLASH-adjacent low space but **not mapped**; `emu_start`'s `until` address stops execution before fetching there. If your Unicorn build requires the `until` address to be mapped, map one page at `0x0000F000` and point `_SENTINEL` into it.

- [ ] **Step 6: Run tests — expect pass**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_stm32.py -v`
Expected: 3 passed (or 2 passed + 1 skipped if `build/mce-origdate/` absent — then run `python mods/patch_canbus.py` first and re-run).

- [ ] **Step 7: Add the `patched_mce` fixture to `tests/conftest.py`**

Append:
```python
@pytest.fixture(scope="session")
def patched_mce() -> Path:
    p = REPO / "build" / "mce-origdate" / "can_tk668_bmw.mce"
    if not p.exists():
        pytest.skip("run `python mods/patch_canbus.py` to build the patched .mce")
    return p
```

- [ ] **Step 8: Commit**

```bash
git add requirements-dev.txt emu/__init__.py emu/stm32.py tests/test_emu_stm32.py tests/conftest.py
git commit -m "feat: emu/stm32 — Unicorn Cortex-M core, load_mce + call + MMIO log

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 2: Stage 1 — patch unit test (call straight into the cave)

**Files:**
- Create: `tests/test_emu_patch.py`
- Modify: none (uses `emu/stm32.py` as-is)

**Interfaces:**
- Consumes: `Stm32Core`, `STATE_ADDR`, `patched_mce` fixture.
- Produces: nothing importable — this task's deliverable is the proof that the patched bytes behave.

**Background for the implementer:** `0x08000852` in the patched firmware is `b.w 0x0800ba0c`. The cave's first two instructions are the *displaced* original (`movw r2, #0x267`; `ldr r0, [r4]`), then `movw r1, #0x32e; cmp r0, r1; bne <out>`, then it reads `frame[+0xB]`, compares to 2 / 4, and writes `Ill_Status` at `STATE_ADDR + 2`, then `b.w 0x08000856` (back into the dispatcher). We call `0x08000852` with `r4` pointing at a fake frame record and an `lr` sentinel; when it branches back to `0x08000856` it will keep executing the dispatcher — so we instead **patch a `bx lr` over `0x08000856`** for the duration of the test (save/restore) so the cave returns cleanly.

- [ ] **Step 1: Write the failing test**

`tests/test_emu_patch.py`:
```python
import pytest
from emu.stm32 import Stm32Core, STATE_ADDR, SRAM_BASE

FRAME = SRAM_BASE + 0x400          # scratch: fake CAN frame record
RET_PATCH = 0x08000856            # dispatcher re-entry; we stub it to `bx lr`


def _rig(patched_mce):
    core = Stm32Core()
    core.load_mce(patched_mce)
    core.write_mem(RET_PATCH, bytes.fromhex("7047"))   # bx lr
    return core


def _decode(core, can_id: int, byte0: int, seed_ill: int) -> int:
    core.write_mem(STATE_ADDR + 2, bytes([seed_ill]))
    rec = bytearray(0x20)
    rec[0:4] = can_id.to_bytes(4, "little")
    rec[0xB] = byte0
    core.write_mem(FRAME, bytes(rec))
    core.call(0x08000852, r4=FRAME)
    return core.read_mem(STATE_ADDR + 2, 1)[0]


@pytest.mark.parametrize("b0,expect", [(0, 1), (1, 1), (2, 1), (4, 0), (10, 0), (16, 0)])
def test_0x32E_threshold(patched_mce, b0, expect):
    assert _decode(_rig(patched_mce), 0x32E, b0, seed_ill=0 if expect else 1) == expect


@pytest.mark.parametrize("seed", [0, 1])
def test_0x32E_hold_at_3(patched_mce, seed):
    assert _decode(_rig(patched_mce), 0x32E, 3, seed_ill=seed) == seed


def test_non_0x32E_falls_through(patched_mce):
    # id 0x202 must NOT be decoded by the cave (its own arm is NOP'd elsewhere)
    assert _decode(_rig(patched_mce), 0x202, 0x00, seed_ill=0) == 0


def test_patched_bytes_present(patched_mce):
    core = Stm32Core(); core.load_mce(patched_mce)
    assert core.read_mem(0x080008C0, 2) == bytes.fromhex("00bf")     # nop
    assert core.read_mem(0x08000852, 2) == bytes.fromhex("00f0")     # b.w ... (first half)
```

- [ ] **Step 2: Run — expect failure**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_patch.py -v`
Expected: FAIL — either an assertion mismatch or a Unicorn exception if `call`/cave interaction is off.

- [ ] **Step 3: Fix `emu/stm32.py` until the cave executes cleanly**

Likely fixes (make the minimal one that the failure points to):
- If Unicorn throws `UC_ERR_FETCH_UNMAPPED` at `_SENTINEL`: map a 4 KiB page at `0x0000F000` in `__init__` (`self.uc.mem_map(0xF000, 0x1000)`) and set `_SENTINEL = 0x0000FFF0`.
- If the cave's `movw`/`cmp` reads `[r4]` as something unexpected: confirm `FRAME` record layout — `[0:4]` LE id, `[0xB]` byte0 (per Global Constraints).
- If `b.w 0x08000856` runs past the `bx lr` stub: verify the stub bytes `7047` are at exactly `0x08000856` and thumb-aligned.

- [ ] **Step 4: Run — expect pass**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_patch.py -v`
Expected: 10 passed.

- [ ] **Step 5: Commit**

```bash
git add tests/test_emu_patch.py emu/stm32.py
git commit -m "test: emu — 0x32E patch cave verified against the assembled bytes

threshold (<=2 night / >=4 day / ==3 hold), non-0x32E fall-through, and the
NOP'd 0x202 arm, run straight into the cave with a fake CAN frame record.

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 3: `emu/frames.py` — serial framing codec

**Files:**
- Create: `emu/frames.py`, `tests/test_emu_frames.py`

**Interfaces:**
- Produces:
  - `emu.frames.Frame` — `typing.NamedTuple("Frame", [("type", int), ("payload", bytes)])`
  - `emu.frames.encode(type_: int, payload: bytes) -> bytes`
  - `emu.frames.decode(stream: bytes) -> list[Frame]` — scans for `AA 55 00`, validates `L` and the additive checksum, skips malformed prefixes.
  - `emu.frames.DAY = Frame(0x8D, b"\x00")`, `emu.frames.NIGHT = Frame(0x8D, b"\x01")`

- [ ] **Step 1: Write the failing test**

`tests/test_emu_frames.py`:
```python
from emu.frames import encode, decode, Frame, DAY, NIGHT


def test_encode_daynight_matches_firmware_wire_bytes():
    assert encode(0x8D, b"\x00") == bytes.fromhex("aa5500038d0090")
    assert encode(0x8D, b"\x01") == bytes.fromhex("aa5500038d0191")


def test_roundtrip():
    for f in (DAY, NIGHT, Frame(0x8A, bytes(range(6)))):
        assert decode(encode(f.type, f.payload)) == [f]


def test_decode_skips_garbage_and_bad_checksum():
    good = encode(0x8D, b"\x01")
    bad = bytearray(encode(0x8D, b"\x00")); bad[-1] ^= 0xFF
    stream = b"\x11\x22" + bytes(bad) + good
    assert decode(stream) == [NIGHT]


def test_decode_stream_of_two():
    s = encode(0x8D, b"\x00") + encode(0x8A, b"\xde\xad")
    assert decode(s) == [Frame(0x8D, b"\x00"), Frame(0x8A, b"\xde\xad")]
```

- [ ] **Step 2: Run — expect `ModuleNotFoundError`**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_frames.py -v`

- [ ] **Step 3: Implement `emu/frames.py`**

```python
"""SoC <-> co-processor serial framing (framer at firmware 0x0800022e).

Wire: AA 55 00 <L> <type> <payload...> <cksum>
  L     = (len + 2) & 0xFF
  cksum = (L + type + sum(payload)) & 0xFF
"""
from __future__ import annotations

from typing import NamedTuple


class Frame(NamedTuple):
    type: int
    payload: bytes


def encode(type_: int, payload: bytes) -> bytes:
    L = (len(payload) + 2) & 0xFF
    cksum = (L + type_ + sum(payload)) & 0xFF
    return bytes([0xAA, 0x55, 0x00, L, type_, *payload, cksum])


def decode(stream: bytes) -> list[Frame]:
    out: list[Frame] = []
    i, n = 0, len(stream)
    while i + 6 <= n:
        if stream[i] != 0xAA or stream[i + 1] != 0x55 or stream[i + 2] != 0x00:
            i += 1
            continue
        L = stream[i + 3]
        plen = L - 2
        end = i + 5 + plen
        if plen < 0 or end >= n:
            i += 1
            continue
        type_ = stream[i + 4]
        payload = stream[i + 5:i + 5 + plen]
        cksum = stream[end]
        if (L + type_ + sum(payload)) & 0xFF == cksum:
            out.append(Frame(type_, bytes(payload)))
            i = end + 1
        else:
            i += 1
    return out


DAY = Frame(0x8D, b"\x00")
NIGHT = Frame(0x8D, b"\x01")
```

- [ ] **Step 4: Run — expect pass**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_frames.py -v`
Expected: 4 passed.

- [ ] **Step 5: Cross-check against the real framer (one-off, no commit of the script)**

Run this and confirm the printed frame equals `aa5500038d0090`:
```bash
C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe - <<'PY'
from emu.stm32 import Stm32Core, SRAM_BASE
import pathlib
core = Stm32Core(); core.load_mce("build/mce-origdate/can_tk668_bmw.mce")
core.write_mem(SRAM_BASE+0x600, b"\x00")          # payload
# capture UART: stub the USART DR write the framer ultimately calls is out of scope here;
# instead call the framer and read its stack buffer is fragile -> skip if it needs UART.
PY
```
If capturing the framer's output needs a working UART model, defer this cross-check to Task 5 and note it in `emu/frames.py` as a TODO comment referencing Task 5.

- [ ] **Step 6: Commit**

```bash
git add emu/frames.py tests/test_emu_frames.py
git commit -m "feat: emu/frames — additive-checksum serial codec (AA 55 00 L type ... cksum)

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 4: Stage 2 — peripheral models + `CanbusRig` boot

**Files:**
- Modify: `emu/stm32.py` (add peripheral models + IRQ dispatch)
- Create: `emu/canbus.py`, `tests/test_emu_daynight.py`

**Interfaces:**
- Consumes: `Stm32Core`, `emu.frames`.
- Produces:
  - `emu.canbus.CanbusRig(mce_path: str | Path)`
  - `CanbusRig.boot(max_insns=5_000_000, boot_until: int | None = None) -> None`
  - `CanbusRig.inject_kcan(std_id: int, data: bytes) -> None` — RX FIFO0 on CAN2
  - `CanbusRig.pump(rounds: int = 20000) -> None`
  - `CanbusRig.serial_out() -> list[emu.frames.Frame]` — new frames since the last call
  - `CanbusRig.ill_status() -> int` — `read_mem(STATE_ADDR + 2, 1)[0]`

**This task is partly exploratory.** The peripheral surface the reset→main-loop path touches is not fully known. Work in this loop:

1. `CanbusRig.boot()` calls `core.uc.emu_start(reset_handler, 0, count=max_insns)` and catches the Unicorn exception.
2. Run the test; read `core.unhandled_mmio`; the last few entries show which register the firmware is spinning on.
3. Add the minimal model for that register to `emu/stm32.py` (`core.on_mmio_read(addr, lambda: <ready bits>)`).
4. Repeat until `boot()` reaches a steady main loop (PC cycles in a bounded range) or `boot_until` is hit.

Known models to add up front (write these before the first run):

- [ ] **Step 1: Add SysTick + a block counter to `emu/stm32.py`**

In `__init__`, after the hooks:
```python
        self._ticks = 0
        self.uc.hook_add(UC_HOOK_BLOCK, self._on_block)
        # SysTick CSR/RVR/CVR at 0xE000E010..0xE000E01C
        self.on_mmio_read(0xE000E010, lambda: 0x00000005)          # ENABLE|CLKSOURCE
        self.on_mmio_read(0xE000E018, lambda: self._ticks & 0xFFFFFF)  # CVR counts
```
```python
    def _on_block(self, uc, address, size, user):
        self._ticks += 1
```
Add `UC_HOOK_BLOCK` to the `unicorn` imports.

- [ ] **Step 2: Add RCC/FLASH ready bits**

```python
        # RCC CR (0x40021000) HSIRDY|HSERDY|PLLRDY ; RCC CFGR SWS = PLL
        self.on_mmio_read(0x40021000, lambda: 0x030A0002)
        self.on_mmio_read(0x40021004, lambda: 0x0000000A)   # SWS = 0b10 (PLL)
        # FLASH ACR (0x40022000) — return whatever was written; harmless
        self._flash_acr = 0
        self.on_mmio_read(0x40022000, lambda: self._flash_acr)
        self.on_mmio_write(0x40022000, lambda v: setattr(self, "_flash_acr", v))
```

- [ ] **Step 3: Add bxCAN CAN1 + CAN2 model to `emu/stm32.py`**

A small class, one instance per bus, RX FIFO0 only:
```python
class _BxCan:
    def __init__(self, base: int):
        self.base = base
        self.fifo: list[tuple[int, bytes]] = []
        self.msr = 0x00000000

    def install(self, core: "Stm32Core"):
        b = self.base
        core.on_mmio_read(b + 0x00, lambda: 0x00000000)          # MCR
        core.on_mmio_write(b + 0x00, lambda v: None)
        core.on_mmio_read(b + 0x04, self._read_msr)              # MSR: INAK cleared quickly
        core.on_mmio_read(b + 0x08, lambda: 0x1C000000)          # TSR: TME0..2 = 1 (tx empty)
        core.on_mmio_read(b + 0x0C, lambda: len(self.fifo) & 0x3)  # RF0R: FMP0
        core.on_mmio_write(b + 0x0C, self._write_rf0r)           # RFOM0 -> pop
        core.on_mmio_read(b + 0x1C, lambda: 0)                   # ESR
        # RX mailbox 0: RIR/RDTR/RDLR/RDHR at +0x1B0..+0x1BC
        core.on_mmio_read(b + 0x1B0, lambda: (self.fifo[0][0] << 21) if self.fifo else 0)
        core.on_mmio_read(b + 0x1B4, lambda: (len(self.fifo[0][1]) if self.fifo else 0))
        core.on_mmio_read(b + 0x1B8, self._rdlr)
        core.on_mmio_read(b + 0x1BC, self._rdhr)

    def _read_msr(self):
        self.msr = (self.msr + 1) & 0xFFFFFFFF
        return 0  # INAK=0, SLAK=0 -> init handshake completes

    def _write_rf0r(self, v):
        if v & 0x20 and self.fifo:        # RFOM0
            self.fifo.pop(0)

    def _rdlr(self):
        d = self.fifo[0][1] if self.fifo else b""
        return int.from_bytes(d[:4].ljust(4, b"\0"), "little")

    def _rdhr(self):
        d = self.fifo[0][1] if self.fifo else b""
        return int.from_bytes(d[4:8].ljust(4, b"\0"), "little")

    def inject(self, std_id: int, data: bytes):
        self.fifo.append((std_id & 0x7FF, bytes(data[:8])))
```
In `Stm32Core.__init__`: `self.can1 = _BxCan(0x40006400); self.can1.install(self); self.can2 = _BxCan(0x40006800); self.can2.install(self)`.

**Note:** the RIR/RDTR/RDLR/RDHR offsets and the `std_id << 21` shift are the standard bxCAN layout; if the firmware reads the id differently, adjust from the `unhandled_mmio` trace + the frame-processor disasm at `0x08000350`.

- [ ] **Step 4: Add USART TX capture**

```python
        self.uart_tx: dict[int, bytearray] = {}
        for name, base in (("USART1", 0x40013800), ("USART2", 0x40004400),
                           ("USART3", 0x40004800), ("UART4", 0x40004C00)):
            self.uart_tx[base] = bytearray()
            self.on_mmio_read(base + 0x00, lambda: 0x000000C0)     # SR: TXE|TC
            self.on_mmio_write(base + 0x04, self._uart_dr_writer(base))  # DR

    def _uart_dr_writer(self, base):
        def w(v):
            self.uart_tx[base].append(v & 0xFF)
        return w
```

- [ ] **Step 5: Write `emu/canbus.py`**

```python
"""Boot a can_tk668 / mcuUpdate .mce and drive it with synthetic K-CAN."""
from __future__ import annotations

import struct
from pathlib import Path

from unicorn import UcError

from . import frames
from .stm32 import Stm32Core, FLASH_BASE, STATE_ADDR

# Which UART carries the SoC link. Resolved empirically (Task 4 step 7); the
# firmware configures exactly one. Update this constant once observed.
SOC_UART = 0x40013800   # USART1 — PROVISIONAL, verify


class CanbusRig:
    def __init__(self, mce_path: str | Path):
        self.core = Stm32Core()
        self.core.load_mce(mce_path)
        self._seen = 0

    def boot(self, max_insns: int = 5_000_000, boot_until: int | None = None) -> None:
        reset = struct.unpack("<I", self.core.read_mem(FLASH_BASE + 4, 4))[0]
        stop = boot_until or 0
        try:
            self.core.uc.emu_start(reset | 1, stop, count=max_insns)
        except UcError:
            pass  # main loop reached / count exhausted; inspect unhandled_mmio if stuck

    def inject_kcan(self, std_id: int, data: bytes) -> None:
        self.core.can2.inject(std_id, data)

    def pump(self, rounds: int = 20_000) -> None:
        pc = self.core.get_reg("pc")
        try:
            self.core.uc.emu_start(pc | 1, 0, count=rounds)
        except UcError:
            pass

    def serial_out(self) -> list[frames.Frame]:
        buf = bytes(self.core.uart_tx[SOC_UART])
        fs = frames.decode(buf)
        new = fs[self._seen:]
        self._seen = len(fs)
        return new

    def ill_status(self) -> int:
        return self.core.read_mem(STATE_ADDR + 2, 1)[0]
```

- [ ] **Step 6: Write `tests/test_emu_daynight.py` (mark the uncertain ones `xfail(strict=False)` initially)**

```python
import pytest
from emu.canbus import CanbusRig
from emu.frames import DAY, NIGHT


@pytest.fixture
def rig(patched_mce):
    r = CanbusRig(patched_mce)
    r.boot()
    return r


@pytest.mark.parametrize("b0,ill", [(0, 1), (2, 1), (4, 0), (12, 0)])
def test_0x32E_sets_ill_status(rig, b0, ill):
    rig.inject_kcan(0x32E, bytes([b0, 0, 0, 0, 0, 0, 0, 0]))
    rig.pump()
    assert rig.ill_status() == ill


def test_0x32E_emits_daynight_frame(rig):
    rig.inject_kcan(0x32E, bytes([0, 0, 0, 0, 0, 0, 0, 0]))   # dark -> night
    rig.pump()
    assert NIGHT in rig.serial_out()


def test_hysteresis_hold_at_3(rig):
    rig.inject_kcan(0x32E, bytes([12] + [0]*7)); rig.pump()   # day
    rig.inject_kcan(0x32E, bytes([3] + [0]*7)); rig.pump()    # hold
    assert rig.ill_status() == 0


def test_0x202_no_longer_switches(rig):
    rig.inject_kcan(0x202, bytes([0x00]*8)); rig.pump()
    # 0x00 would have meant "night" under the old arm
    assert rig.ill_status() == 0
```

- [ ] **Step 7: Iterate boot; resolve `SOC_UART`; get tests green**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_daynight.py -v -x`

Loop:
- On a hang / count-exhausted with no frames: print `rig.core.unhandled_mmio[-20:]`, add the missing model to `emu/stm32.py`, re-run.
- To find `SOC_UART`: after `boot()`, print `{hex(k): len(v) for k,v in rig.core.uart_tx.items() if v}` — the firmware writes version/handshake frames on the real link at startup; pick that base, set `SOC_UART`.
- If after ~½ day the main loop still won't run: switch `boot()` to `boot_until=<main loop addr>` (find it by tracing PC), or escalate to Renode for `emu/canbus.py` (keep every interface + test unchanged), noted in `emu/README.md`.

When green, remove any `xfail` marks.

- [ ] **Step 8: Commit**

```bash
git add emu/stm32.py emu/canbus.py tests/test_emu_daynight.py
git commit -m "feat: emu/canbus — boot the .mce, inject K-CAN, capture the day/night frame

peripheral models: SysTick, RCC ready bits, bxCAN CAN1/CAN2 RX FIFO0, USART TX
capture. 0x32E threshold + hysteresis + 0x202-dead verified end to end.

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 5: `emu/logtools.py` — logcat parser

**Files:**
- Create: `emu/logtools.py`, `tests/test_emu_logtools.py`, `tests/fixtures/logcat_sample.txt`

**Interfaces:**
- Produces:
  - `emu.logtools.LogEvent` — `NamedTuple("LogEvent", [("ts", str), ("kind", str), ("detail", str)])`
  - `emu.logtools.parse_logcat(text: str) -> list[LogEvent]` — kinds: `"uart_open"`, `"night_mode"`, `"version"`, `"raw_frame"` (if `zkdebug` dumps hex).

- [ ] **Step 1: Write `tests/fixtures/logcat_sample.txt`**

```
09-07 12:00:01.100 I/zkgui  ( 900): openUart pFileName = /dev/ttyS1, baudRate = 115200
09-07 12:00:02.500 D/zkgui  ( 900): set_link_night_mode 0
09-07 12:03:40.200 D/zkgui  ( 900): set_link_night_mode 1
09-07 12:03:41.000 I/zkgui  ( 900): mcu_versions------set------BM20250102
09-07 12:03:42.000 D/zkgui  ( 900): recv AA 55 00 03 8D 01 91
```

- [ ] **Step 2: Write the failing test**

`tests/test_emu_logtools.py`:
```python
from pathlib import Path
from emu.logtools import parse_logcat, LogEvent

SAMPLE = Path("tests/fixtures/logcat_sample.txt").read_text()


def test_extracts_uart_open():
    ev = [e for e in parse_logcat(SAMPLE) if e.kind == "uart_open"]
    assert ev and "ttyS1" in ev[0].detail and "115200" in ev[0].detail


def test_night_mode_transitions_in_order():
    nm = [e.detail for e in parse_logcat(SAMPLE) if e.kind == "night_mode"]
    assert nm == ["0", "1"]


def test_raw_frame_decoded():
    from emu.frames import NIGHT
    fr = [e for e in parse_logcat(SAMPLE) if e.kind == "raw_frame"]
    assert fr and fr[0].detail == repr(NIGHT)
```

- [ ] **Step 3: Run — expect `ModuleNotFoundError`**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_logtools.py -v`

- [ ] **Step 4: Implement `emu/logtools.py`**

```python
"""Turn a device logcat capture into an ordered event list."""
from __future__ import annotations

import re
from typing import NamedTuple

from . import frames

_TS = re.compile(r"^(\d\d-\d\d \d\d:\d\d:\d\d\.\d+)")
_HEX = re.compile(r"((?:[0-9A-Fa-f]{2}[ ]){3,}[0-9A-Fa-f]{2})")


class LogEvent(NamedTuple):
    ts: str
    kind: str
    detail: str


def parse_logcat(text: str) -> list[LogEvent]:
    out: list[LogEvent] = []
    for line in text.splitlines():
        m = _TS.match(line)
        ts = m.group(1) if m else ""
        if "openUart" in line:
            out.append(LogEvent(ts, "uart_open", line.split("openUart", 1)[1].strip()))
        elif "set_link_night_mode" in line:
            out.append(LogEvent(ts, "night_mode", line.rsplit(None, 1)[-1].strip()))
        elif "mcu_versions" in line or "diban_version" in line:
            out.append(LogEvent(ts, "version", line.rsplit("------", 1)[-1].strip()))
        hx = _HEX.search(line)
        if hx:
            raw = bytes.fromhex(hx.group(1).replace(" ", ""))
            for f in frames.decode(raw):
                out.append(LogEvent(ts, "raw_frame", repr(f)))
    return out
```

- [ ] **Step 5: Run — expect pass**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_emu_logtools.py -v`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add emu/logtools.py tests/test_emu_logtools.py tests/fixtures/logcat_sample.txt
git commit -m "feat: emu/logtools — parse a device logcat into uart/night/version/frame events

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 6: `sim/` — day/night toggle

**Files:**
- Modify: `sim/render.py`, `sim/server.py`, `sim/app.js`, `sim/app.css`
- Create: `tests/test_sim_daynight.py`

**Interfaces:**
- Consumes: existing `sim` renderer.
- Produces:
  - `sim.render` CLI gains `--night` (flag).
  - `sim/server.py` serves `?night=1` and the browser has a toggle that reloads with it.

- [ ] **Step 1: Read the current renderer**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_sim_render.py -v` and open `sim/render.py`, `sim/server.py` to see how day/night state is currently expressed (it already renders a day/night indicator — find the variable).

- [ ] **Step 2: Write the failing test**

`tests/test_sim_daynight.py`:
```python
import subprocess, sys
from pathlib import Path

PY = sys.executable


def test_render_night_differs_from_day(tmp_path):
    day = tmp_path / "day.png"
    night = tmp_path / "night.png"
    base = ["-m", "sim.render", "build/tree", "-o"]
    subprocess.run([PY, *base, str(day)], check=True)
    subprocess.run([PY, *base, str(night), "--night"], check=True)
    assert day.read_bytes() != night.read_bytes()
    assert night.stat().st_size > 1000
```

- [ ] **Step 3: Run — expect failure**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_sim_daynight.py -v`
Expected: FAIL — `--night` not recognised (argparse error, non-zero exit).

- [ ] **Step 4: Implement `--night` in `sim/render.py` and thread it to the renderer**

Add to the arg parser: `p.add_argument("--night", action="store_true")`. Pass it into whatever function draws the screen; set the existing day/night state variable from it. (Exact lines depend on Step 1 — the renderer already has the concept.)

In `sim/server.py`: read `night = "night" in query` from the request path and pass through.
In `sim/app.js` + `sim/app.css`: add a `Day / Night` toggle button that sets `?night=1` and reloads.

- [ ] **Step 5: Run — expect pass**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_sim_daynight.py tests/test_sim_render.py -v`
Expected: all passed.

- [ ] **Step 6: Commit**

```bash
git add sim/render.py sim/server.py sim/app.js sim/app.css tests/test_sim_daynight.py
git commit -m "feat: sim — day/night toggle (--night flag + browser switch)

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 7: `sim/` — sub-menu click-through + optional bezel

**Files:**
- Modify: `sim/menu.py`, `sim/server.py`, `sim/app.js`, `sim/render.py`
- Test: extend `tests/test_sim_server.py`

**Interfaces:**
- Consumes: `sim.menu` structure.
- Produces:
  - `sim.menu` exposes `submenu(tile_id: str) -> list | None`.
  - `sim/server.py` serves `?page=<tile_id>` rendering that sub-page.
  - `sim/render.py` gains `--bezel PATH` compositing the frame into a device photo.

- [ ] **Step 1: Read `sim/menu.py`**

Confirm how the 2-page main menu + the sub-menu tiles (from the memory: `zlink=Navigation`, `carlife=Connected Drive`, etc.) are encoded.

- [ ] **Step 2: Write the failing test**

Extend `tests/test_sim_server.py`:
```python
def test_server_renders_submenu(sim_server_client):
    # sim_server_client: existing fixture that starts sim.server and returns a client
    r = sim_server_client.get("/?page=zlink")
    assert r.status == 200
    assert len(r.body) > 1000
```
If no such fixture exists, add a minimal one that launches `python -m sim.server build/tree` on an ephemeral port and yields an `http.client` wrapper; tear down after.

- [ ] **Step 3: Run — expect failure**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_sim_server.py -v`
Expected: FAIL — `?page=` ignored / 404.

- [ ] **Step 4: Implement**

`sim/menu.py`: add `submenu(tile_id)` returning the child tiles or `None`.
`sim/server.py`: parse `page` from the query; when set and valid, render the sub-page instead of the home screen.
`sim/app.js`: clicking a tile that has a submenu navigates to `?page=<id>`; a Back control returns home.
`sim/render.py`: `--bezel PATH` — after rendering, `Image.open(PATH)`, paste the screen render into the bezel's screen rectangle (rectangle hard-coded as a module constant `BEZEL_RECT = (x, y, w, h)` with a comment to tune it against `references/DSC09398.jpg`).

- [ ] **Step 5: Run — expect pass**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest tests/test_sim_server.py tests/test_sim_render.py -v`

- [ ] **Step 6: Commit**

```bash
git add sim/menu.py sim/server.py sim/app.js sim/render.py tests/test_sim_server.py
git commit -m "feat: sim — sub-menu click-through + optional device bezel

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 8: `emu/README.md` + memory + full test sweep

**Files:**
- Create: `emu/README.md`
- Modify: `C:\Users\User\.claude\projects\d--carplay\memory\project-zkfw-monitor-mods.md` (env note)

- [ ] **Step 1: Write `emu/README.md`**

Cover: purpose (verify the `.mce` day/night patch before flashing); `pip install -r requirements-dev.txt`; `pytest tests/test_emu_*.py`; the `Stm32Core` peripheral-stub list and that it is trace-driven / incomplete by design; **the hard caveat** — the emulator proves the patch does what `mods/patch_canbus.py` intends, NOT that `0x32E` byte 0 is really a 0–16 ambient level (only a car K-CAN trace shows that; thresholds `NIGHT_MAX`/`DAY_MIN` stay provisional); how to drop a real logcat into `references/` and point `test_emu_logtools.py` at it.

- [ ] **Step 2: Update the memory env note**

Add to the "Env gotcha" area: `unicorn` (pip, in `requirements-dev.txt`) for `emu/`. One line: `emu/` = Unicorn Cortex-M harness that runs the real `.mce` firmware to verify the 0x32E day/night patch off-device; `emu/canbus.py::CanbusRig` boots it, `inject_kcan` + `serial_out`; peripheral models in `emu/stm32.py` are trace-driven.

- [ ] **Step 3: Full test sweep**

Run: `C:/Users/User/AppData/Local/Programs/Python/Python312/python.exe -m pytest -q`
Expected: all green (existing 50 + the new `emu`/`sim` tests). Slow `zkfw` tests may take minutes — that's fine.

- [ ] **Step 4: Commit**

```bash
git add emu/README.md
git commit -m "docs: emu/ README — how to run, what's stubbed, the design-not-vehicle caveat

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 9 (OPTIONAL — only if Tasks 1–4 landed cleanly): `emu/arm_lib.py` — screen-off patch check

**Files:**
- Create: `emu/arm_lib.py`, `tests/test_emu_screenoff.py`

**Interfaces:**
- Produces: `emu.arm_lib.LibRig(so_path)` with `.call_export(addr, ...)`, PLT stubs recording calls in `.calls: list[tuple[str, tuple]]`, `.g_state` accessor.

Defer the detailed steps until Task 4 is green — the fake-MotionEvent / fake-`this` layout needs the same trace-driven discovery. Sketch:
- Load `build/tree/lib/libzkgui.so` (patched) into a Unicorn ARM (non-Thumb) instance at its link base.
- Map a fake stack + heap; stub the PLT entries `getInstance 0xc3c88`, `backlightOn 0xc35a4`, `backlightOff 0xc41c8`, `resetUserTimer 0x1f11a0`, `unregisterUserTimer 0x1f0d00` to append `(name, args)` to `.calls` and return a fake object pointer.
- Drive `mainActivity::onTouchEvent 0x1ee878` with a fake `this` and a fake MotionEvent (action + x + y at the offsets the patch reads — from `mods/patch_screenoff.py`).
- Assert: DOWN at (x<160,y<100) → `("resetUserTimer", (_, id, 700))` in `.calls`; UP → `("unregisterUserTimer", ...)`; manually invoke `onTimer 0x1fad48` → `g_state == 1` and `("backlightOff", ...)`; DOWN while `g_state==1` → `("backlightOn", ...)` and `onTouchEvent` returns `3`.

Commit:
```bash
git add emu/arm_lib.py tests/test_emu_screenoff.py
git commit -m "test: emu/arm_lib — screen-off patch call sequence verified

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Self-Review

**Spec coverage:**
- Goal 1 (run firmware, verify 0x32E patch) → Tasks 1, 2 (unit), 4 (end-to-end). ✓
- Goal 2 (logcat → events, golden reference) → Task 5; the "assert emulator matches log" test is noted in Task 5 / README as landing when a real capture exists. ✓
- Goal 3 (sim: day/night, sub-menu, bezel) → Tasks 6, 7. ✓
- Non-goal boundaries (no libzkgui run, no full QEMU, thresholds provisional) → stated in README (Task 8). ✓
- Stage 5 (screen-off ARM check) → Task 9, explicitly optional. ✓

**Placeholder scan:** Task 4 is explicitly exploratory but every step has concrete code and a concrete iteration procedure with the exact debugging command. Task 7 Step 4 leaves `BEZEL_RECT` to be tuned — acceptable, it is a visual constant with a named reference image. Task 9 defers detail by design and is gated/optional. No `TODO`/`TBD` in shipping code steps.

**Type consistency:** `Frame(type, payload)` used consistently across `frames.py`, `canbus.py`, `logtools.py`, tests. `Ill_Status` / `ill_status()` / `STATE_ADDR + 2` consistent. `CanbusRig` method names (`boot`, `inject_kcan`, `pump`, `serial_out`, `ill_status`) match between Task 4 interface block, implementation, and tests. `Stm32Core` (`load_mce`, `call`, `read_mem`, `write_mem`, `set_reg`, `get_reg`, `on_mmio_read`, `on_mmio_write`, `unhandled_mmio`) consistent across Tasks 1, 2, 4.
