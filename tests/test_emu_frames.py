from emu.frames import DAY, NIGHT, Frame, decode, encode


def test_encode_daynight_matches_firmware_wire_bytes():
    # framer 0x0800022e: AA 55 00 <L=len+2> <type> <payload> <cksum=(L+type+sum)&0xff>
    assert encode(0x8D, b"\x00") == bytes.fromhex("aa5500038d0090")
    assert encode(0x8D, b"\x01") == bytes.fromhex("aa5500038d0191")


def test_roundtrip():
    for f in (DAY, NIGHT, Frame(0x8A, bytes(range(6)))):
        assert decode(encode(f.type, f.payload)) == [f]


def test_decode_skips_garbage_and_bad_checksum():
    good = encode(0x8D, b"\x01")
    bad = bytearray(encode(0x8D, b"\x00"))
    bad[-1] ^= 0xFF
    stream = b"\x11\x22" + bytes(bad) + good
    assert decode(stream) == [NIGHT]


def test_decode_stream_of_two():
    s = encode(0x8D, b"\x00") + encode(0x8A, b"\xde\xad")
    assert decode(s) == [Frame(0x8D, b"\x00"), Frame(0x8A, b"\xde\xad")]
