"""SoC <-> co-processor serial framing (firmware framer at 0x0800022e).

Wire format::

    AA 55 00 <L> <type> <payload...> <cksum>
      L     = (len + 2) & 0xFF          # payload length + type + cksum
      cksum = (L + type + sum(payload)) & 0xFF

It is an 8-bit additive checksum, not CRC16 (disassembly of 0x0800022e).
The day/night frame (sender 0x08001e94) is ``type=0x8D``, ``payload=[Ill_Status]``.

Cross-check against the live framer's UART output lands in Task 4/5, once the
USART model exists (`CanbusRig.serial_out()`).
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


def decode(stream: bytes, *, checksum: str = 'additive') -> list[Frame]:
    if checksum not in ('additive','twos-complement'):
        raise ValueError('unsupported checksum convention')
    out: list[Frame] = []
    i, n = 0, len(stream)
    while i + 6 <= n:
        if stream[i] != 0xAA or stream[i + 1] != 0x55 or stream[i + 2] != 0x00:
            i += 1
            continue
        L = stream[i + 3]
        plen = L - 2
        end = i + 5 + plen            # index of the cksum byte
        if plen < 0 or end >= n:
            i += 1
            continue
        type_ = stream[i + 4]
        payload = bytes(stream[i + 5:i + 5 + plen])
        expected=(L + type_ + sum(payload)) & 0xFF
        if checksum=='twos-complement':expected=(-expected)&0xFF
        if expected == stream[end]:
            out.append(Frame(type_, payload))
            i = end + 1
        else:
            i += 1
    return out


DAY = Frame(0x8D, b"\x00")
NIGHT = Frame(0x8D, b"\x01")
