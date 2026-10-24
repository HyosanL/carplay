"""Minimal ELF32 (ARM, little-endian) reader for the libzkgui patchers.

Just enough to stop hard-coding addresses per firmware build: dynamic symbols, PLT stub
names, PT_LOAD extent, string search and PC-relative string references.

The first PT_LOAD of libzkgui maps file offset 0 to vaddr 0, so for text/rodata a file offset
is its virtual address.
"""
from __future__ import annotations

import struct
from functools import cached_property


def _rot(x: int) -> int:
    """Decode an ARM modified-immediate (imm8 rotated right by 2*rot)."""
    r = ((x >> 8) & 0xF) * 2
    v = x & 0xFF
    return ((v >> r) | (v << (32 - r))) & 0xFFFFFFFF if r else v


class Elf:
    def __init__(self, data: bytes) -> None:
        self.data = bytes(data)
        if self.data[:4] != b"\x7fELF" or self.data[4] != 1:
            raise ValueError("not an ELF32 file")
        loads = [p for p in self.phdrs() if p[0] == 1]
        if not loads or loads[0][1] != 0 or loads[0][2] != 0:
            raise ValueError("first PT_LOAD must map file offset 0 to vaddr 0")

    # --- headers -------------------------------------------------------------
    def phdrs(self) -> list[tuple]:
        phoff = struct.unpack_from("<I", self.data, 0x1C)[0]
        entsize, phnum = struct.unpack_from("<HH", self.data, 0x2A)
        return [struct.unpack_from("<8I", self.data, phoff + i * entsize) for i in range(phnum)]

    def load_end(self) -> int:
        """Highest end (vaddr + memsz, bss included) of any PT_LOAD."""
        return max(va + ms for t, _o, va, _p, _fs, ms, _f, _a in self.phdrs() if t == 1)

    @cached_property
    def sections(self) -> dict[str, tuple[int, int, int]]:
        """name -> (addr, file offset, size)."""
        shoff = struct.unpack_from("<I", self.data, 0x20)[0]
        shentsize, shnum, shstrndx = struct.unpack_from("<HHH", self.data, 0x2E)
        raw = [struct.unpack_from("<10I", self.data, shoff + i * shentsize) for i in range(shnum)]
        names_off = raw[shstrndx][4]
        out = {}
        for name, _t, _f, addr, off, size, *_ in raw:
            b = names_off + name
            out[self.data[b:self.data.index(b"\0", b)].decode()] = (addr, off, size)
        return out

    # --- symbols -------------------------------------------------------------
    @cached_property
    def _dynsym(self) -> list[tuple[str, int, int]]:
        _a, off, size = self.sections[".dynsym"]
        _a, stroff, _s = self.sections[".dynstr"]
        out = []
        for i in range(size // 16):
            n, v, sz, *_ = struct.unpack_from("<IIIBBH", self.data, off + i * 16)
            b = stroff + n
            out.append((self.data[b:self.data.index(b"\0", b)].decode(), v & ~1, sz))
        return out

    def symbols(self) -> dict[str, tuple[int, int]]:
        """Defined dynamic symbols: name -> (address, size); the Thumb bit is stripped."""
        return {n: (v, sz) for n, v, sz in self._dynsym if v}

    def sym(self, name: str) -> int:
        try:
            return self.symbols()[name][0]
        except KeyError:
            raise LookupError(f"symbol not found: {name}") from None

    def local_sym(self, name: str) -> int:
        """Link-time symbol in an unstripped, pinned helper; never a live lookup."""
        _a, off, size = self.sections[".symtab"]
        _a, strings, _s = self.sections[".strtab"]
        for at in range(off, off + size, 16):
            n, value = struct.unpack_from("<II", self.data, at)
            begin = strings + n
            if self.data[begin:self.data.index(b"\0", begin)].decode() == name:
                return value
        raise LookupError(f"local symbol not found: {name}")

    # --- PLT -----------------------------------------------------------------
    def plt(self) -> dict[str, int]:
        """Imported function name -> address of its PLT stub."""
        _a, roff, rsize = self.sections[".rel.plt"]
        paddr, poff, psize = self.sections[".plt"]
        got = {}
        for i in range(rsize // 8):
            r_off, info = struct.unpack_from("<II", self.data, roff + i * 8)
            got[r_off] = self._dynsym[info >> 8][0]
        out = {}
        for a in range(paddr + 20, paddr + psize, 12):      # 20-byte header, then 12-byte stubs
            w = struct.unpack_from("<III", self.data, poff + a - paddr)
            if (w[0] >> 20) != 0xE28 or (w[2] >> 20) != 0xE5B:    # add ip,pc,#; add ip,ip,#; ldr pc,[ip,#]!
                continue
            name = got.get(a + 8 + _rot(w[0]) + _rot(w[1]) + (w[2] & 0xFFF))
            if name:
                out[name] = a
        return out

    def plt_stub(self, name: str) -> int:
        try:
            return self.plt()[name]
        except KeyError:
            raise LookupError(f"no PLT stub for {name}") from None

    # --- words / strings -----------------------------------------------------
    def u32(self, va: int) -> int:
        return struct.unpack_from("<I", self.data, va)[0]

    def find_all(self, needle: bytes) -> list[int]:
        out, i = [], self.data.find(needle)
        while i != -1:
            out.append(i)
            i = self.data.find(needle, i + 1)
        return out

    def pc_refs(self, target: int, window: int = 80) -> list[tuple[int, int, int]]:
        """(ldr_va, add_va, reg) for every `ldr rN,[pc,#x]` ... `add rN,pc,rN` in .text that
        computes `target` (the position-independent way GCC loads a string address)."""
        taddr, toff, tsize = self.sections[".text"]
        out = []
        for a in range(taddr, taddr + tsize, 4):
            w = self.u32(a)
            if (w >> 16) != 0xE59F:                             # ldr rN, [pc, #imm]
                continue
            rn, lit = (w >> 12) & 0xF, a + 8 + (w & 0xFFF)
            if lit + 4 > len(self.data):
                continue
            val = self.u32(lit)
            for k in range(1, window):
                b = a + 4 * k
                wb = self.u32(b)
                if (wb >> 20) == 0xE08 and ((wb >> 16) & 0xF) == 0xF and (wb & 0xF) == rn \
                        and ((wb >> 12) & 0xF) == rn:           # add rN, pc, rN
                    if (b + 8 + val) & 0xFFFFFFFF == target:
                        out.append((a, b, rn))
                    break
        return out
