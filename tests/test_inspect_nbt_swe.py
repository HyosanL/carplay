import binascii
import struct
import unittest
from tools.inspect_nbt_swe import PNG, png_end


def chunk(kind, payload):
    return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', binascii.crc32(kind + payload) & 0xffffffff)


class PngValidationTests(unittest.TestCase):
    def test_chunk_boundaries_and_crc(self):
        data = PNG + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 6, 0, 0, 0)) + chunk(b'IEND', b'')
        self.assertEqual(png_end(data, 0, len(data)), len(data))
        self.assertIsNone(png_end(data, 0, len(data) - 1))
        corrupt = bytearray(data)
        corrupt[20] ^= 1
        self.assertIsNone(png_end(corrupt, 0, len(corrupt)))

    def test_invalid_first_chunk(self):
        data = PNG + chunk(b'IEND', b'')
        self.assertIsNone(png_end(data, 0, len(data)))
