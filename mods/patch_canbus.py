#!/usr/bin/env python3
"""Patch can_tk668_bmw.mce: day/night from K-CAN 0x32E ambient (byte0) instead of 0x202.

can_tk668 already decodes 0x202 byte0 -> Ill_Status (day/night) -> serial type 0x8d.
This patch:
  A) hooks the CAN-ID dispatcher (0x08000852) into a code cave that, for frame 0x32E,
     thresholds data byte 0:  <=2 -> night,  >=4 -> day,  ==3 -> hold (hysteresis)
     and writes decoded_state[0x20002b6c + 2] (the same Ill_Status field);
  B) NOPs the 0x202 -> Ill_Status dispatch arm (0x080008c0) so the headlight signal
     no longer drives day/night.
The existing change-detect + "send serial type 0x8d" path is untouched.

CAN filter is wide open (ID=0/mask=0), so 0x32E already reaches the decoder.
.mce checksum @0x74 = 32-bit additive sum of the payload; recomputed here.
"""
# Historical candidate: the address model below predates the linked-base audit.
# Do not silently produce a flashable-looking file from invalid absolute branches.
raise SystemExit(
    'CAN candidate generation disabled: archived CAN payload is linked at '
    '0x08002000, not BASE=0x08000000 below. Ambient signal/thresholds and '
    'installed bootloader compatibility remain unverified. See '
    'docs/can-mcu-relay-audit-2026-10-09.md. No output was written.'
)

import os, struct, zipfile
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB, KS_MODE_LITTLE_ENDIAN
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN

ZIP = r'references/old version 20241107BM113.zip'
MEMBER = '20241107BM113/can_tk668_bmw.mce'
# The updater only scans /mnt/{extsd,usb1,usbotg}[/temp]/ for this EXACT name
# (libzkgui .rodata @0x2cc09c). A renamed file "won't upload" — it is never found.
# Two variants are written so the device can decide whether the header stamp matters:
#   build/mce-origdate/can_tk668_bmw.mce  -- @0x34 left at the 2024-11 value (try first)
#   build/mce-newdate/can_tk668_bmw.mce   -- @0x34 = 202604040947 (one month past the app)
# Each dir holds the file under the exact scanned name; copy one to the USB as-is.
OUT_DIR = r'build'
OUT_NAME = 'can_tk668_bmw.mce'

BASE = 0x08000000
HOOK       = 0x08000852     # movw r2,#0x267   (40 f2 67 22)
HOOK_CONT  = 0x08000856     # ldr r0,[r4] ; subs r1,r0,r2
ARM_0x202  = 0x080008c0     # beq #0x800099a   (6b d0)  -> nop
CAVE       = 0x0800ba0c     # inside a 30 KB run of 0x00
STATE      = 0x20002b6c     # decoded vehicle-state struct; +2 = Ill_Status
NIGHT_MAX  = 2              # ambient byte0 <= this -> night
DAY_MIN    = 4              # ambient byte0 >= this -> day   (3 = hold)

# .mce header build stamp @0x34, "YYYYMMDDHHMM" (12 ASCII). The 2024-11 base reads
# "202410310947"; the community app this device runs is `T113-01-02-20260304-01`
# (libzkgui @0x2cc4ec) -> 2026-03-04.
DATE_OFF = 0x34
DATE_BASE = '202410310947'      # variant "origdate"
DATE_NEW  = '202604040947'      # variant "newdate" — one month past the app
VARIANTS = {'origdate': DATE_BASE, 'newdate': DATE_NEW}
# u16 @0x44 (base = 20). Not touched: the co-processor's reject is
# "software-hardware version mismatch" (model/board, not recency) and the device's
# current integer is unknown — a blind bump could break a good flash. Set an int
# here only if a flash reports a version mismatch.
VERSION    = None

ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB | KS_MODE_LITTLE_ENDIAN)
cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)

raw = bytearray(zipfile.ZipFile(ZIP).read(MEMBER))
hdr_len = 0x80
plen = struct.unpack_from('<I', raw, 8)[0]
pay = memoryview(raw)[hdr_len:hdr_len + plen]
FW = bytearray(pay)

orig_csum = struct.unpack_from('<I', raw, 0x74)[0]
assert (sum(FW) & 0xffffffff) == orig_csum, "checksum model wrong"


def rd(a, n):
    return bytes(FW[a - BASE:a - BASE + n])


def wr(a, b):
    FW[a - BASE:a - BASE + len(b)] = b


# ---- sanity: the bytes we expect ----
assert rd(HOOK, 4) == bytes.fromhex('40f26722'), rd(HOOK, 4).hex()          # movw r2,#0x267
assert rd(ARM_0x202, 2) == bytes.fromhex('6bd0'), rd(ARM_0x202, 2).hex()    # beq #0x800099a
assert set(rd(CAVE, 0x80)) == {0}, "cave not empty"

# ---- assemble the cave ----
# labels resolved in one keystone pass with numeric addresses.
def asm_at(lines, va):
    out = bytearray()
    cur = va
    for ln in lines:
        b, _ = ks.asm(ln, cur)
        b = bytes(b)
        out += b
        cur += len(b)
    return bytes(out)


# two-pass: first to size each insn, then resolve label addrs
tmpl = [
    "movw r2, #0x267",           # 0  displaced
    "ldr r0, [r4]",              # 1  canid
    "movw r1, #0x32e",           # 2
    "cmp r0, r1",                # 3
    "bne {LCONT}",               # 4
    "ldrb r0, [r4, #0xb]",       # 5  ambient byte0
    "ldr r1, [pc, {LSTREL}]",    # 6  -> STATE literal
    "ldrb r3, [r1, #2]",         # 7  current Ill
    "cmp r0, #%d" % NIGHT_MAX,   # 8
    "bhi {LDAYCHK}",             # 9
    "movs r3, #1",               # 10 night
    "b {LSTORE}",                # 11
    "cmp r0, #%d" % DAY_MIN,     # 12  (LDAYCHK)
    "blo {LSTORE}",             # 13  hold
    "movs r3, #0",              # 14  day
    "strb r3, [r1, #2]",        # 15  (LSTORE)
    "b.w {LHOOKCONT}",          # 16  (LCONT)  -> HOOK_CONT
]
# fixed sizes: movw=4, ldr[r4]=2, movw=4, cmp=2, bne=2, ldrb=2, ldr[pc]=2, ldrb=2,
#              cmp=2, bhi=2, movs=2, b=2, cmp=2, blo=2, movs=2, strb=2, b.w=4
sizes = [4, 2, 4, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 4]
off = [0]
for s in sizes:
    off.append(off[-1] + s)
code_len = off[-1]
LIT = (CAVE + code_len + 3) & ~3          # 4-aligned literal slot right after code
LDAYCHK = CAVE + off[12]
LSTORE = CAVE + off[15]
LCONT = CAVE + off[16]
# ldr r1,[pc,#imm] : pc = (insn_addr+4)&~3 ; imm = LIT - that
ldr_pc = CAVE + off[6]
LSTREL = LIT - (((ldr_pc + 4) & ~3))

lines = [t.format(LCONT=hex(LCONT), LDAYCHK=hex(LDAYCHK), LSTORE=hex(LSTORE),
                  LHOOKCONT=hex(HOOK_CONT), LSTREL="#%d" % LSTREL) for t in tmpl]
code = asm_at(lines, CAVE)
assert len(code) == code_len, (len(code), code_len)

cave_blob = bytearray(code)
cave_blob += b'\x00' * (LIT - (CAVE + code_len))
cave_blob += struct.pack('<I', STATE)

wr(CAVE, bytes(cave_blob))

# ---- patch A: hook ----
bw, _ = ks.asm(f"b.w #{hex(CAVE)}", HOOK)
bw = bytes(bw)
assert len(bw) == 4
wr(HOOK, bw)

# ---- patch B: NOP the 0x202 arm ----
wr(ARM_0x202, bytes.fromhex('00bf'))       # nop

# ---- write payload back, fix checksum + optional version ----
raw[hdr_len:hdr_len + plen] = FW
new_csum = sum(FW) & 0xffffffff
struct.pack_into('<I', raw, 0x74, new_csum)   # @0x74 = sum(payload) only; header date below doesn't affect it
if VERSION is not None:
    struct.pack_into('<H', raw, 0x44, VERSION)
base_date = bytes(raw[DATE_OFF:DATE_OFF + 12]).decode('ascii', 'replace')

print(f"in  checksum 0x{orig_csum:08x}  ->  out 0x{new_csum:08x}")
print(f"version @0x44 = 0x{struct.unpack_from('<H', raw, 0x44)[0]:x}"
      f"{'  (kept)' if VERSION is None else ''}")

for tag, date in VARIANTS.items():
    assert len(date) == 12 and date.isdigit(), f"{tag}: date must be 12 digits YYYYMMDDHHMM"
    variant = bytearray(raw)
    variant[DATE_OFF:DATE_OFF + 12] = date.encode('ascii')
    outdir = os.path.join(OUT_DIR, f'mce-{tag}')
    os.makedirs(outdir, exist_ok=True)
    outp = os.path.join(outdir, OUT_NAME)
    with open(outp, 'wb') as f:
        f.write(variant)
    r2 = open(outp, 'rb').read()
    assert (sum(r2[0x80:0x80 + plen]) & 0xffffffff) == struct.unpack_from('<I', r2, 0x74)[0]
    print(f"  wrote {outp}  (stamp @0x34 {base_date} -> {date}, checksum OK)")

print(f"\n[hook @0x{HOOK:x}]")
for ins in cs.disasm(rd(HOOK, 4), HOOK):
    print(f"  0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")
print(f"[0x202 arm @0x{ARM_0x202:x}]")
for ins in cs.disasm(rd(ARM_0x202 - 2, 8), ARM_0x202 - 2):
    print(f"  0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")
print(f"[cave @0x{CAVE:x}]")
for ins in cs.disasm(bytes(cave_blob[:code_len]), CAVE):
    print(f"  0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")
print(f"  0x{LIT:x}: .word 0x{STATE:08x}")
