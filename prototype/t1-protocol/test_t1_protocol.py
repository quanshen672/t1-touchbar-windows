"""Offline regression tests for the T1 wire helpers (no hardware I/O)."""
import ctypes as ct
from pathlib import Path
import struct
import unittest


LIB = ct.CDLL(str(Path(__file__).parent / "build" / "T1Protocol.dll"))
LIB.T1FrameRequestSize.argtypes = [ct.c_size_t]
LIB.T1FrameRequestSize.restype = ct.c_size_t
LIB.T1BuildGenericRequest.argtypes = [ct.c_void_p, ct.c_uint32]
LIB.T1BuildGenericRequest.restype = None
LIB.T1BuildFrameRequest.argtypes = [
    ct.c_void_p, ct.c_size_t, ct.c_uint64,
    ct.c_uint16, ct.c_uint16, ct.c_uint16, ct.c_uint16,
    ct.c_void_p, ct.c_size_t,
]
LIB.T1BuildFrameRequest.restype = ct.c_int
LIB.T1ValidateInformation.argtypes = [
    ct.c_void_p, ct.c_size_t, ct.POINTER(ct.c_uint32), ct.POINTER(ct.c_uint32),
]
LIB.T1ValidateInformation.restype = ct.c_int
LIB.T1ValidateFrameAcknowledgement.argtypes = [ct.c_void_p, ct.c_size_t]
LIB.T1ValidateFrameAcknowledgement.restype = ct.c_int
LIB.T1ResponseKey.argtypes = [ct.c_void_p, ct.c_size_t]
LIB.T1ResponseKey.restype = ct.c_uint32
LIB.T1ShouldRetryResponse.argtypes = [ct.c_void_p, ct.c_size_t, ct.c_uint32]
LIB.T1ShouldRetryResponse.restype = ct.c_int

GINF_KEY = 0x47494E46
UDCL_KEY = 0x5544434C

# Public captured 65-byte GINF layout from awalol/test_protocol.py's MIT tests.
# It is a T2 capture used here only to exercise the shared offsets. T1 specifically
# relaxes the response-header checks; separate cases below verify that behavior.
GINF = bytes.fromhex("""
02 00 12 01 00 00 00 00 00 00 00 00 31 00 00 00
46 4e 49 47 00 00 00 00 00 00 00 00 31 00 00 00
7a 08 00 00 3c 00 00 00 18 6e 19 00 00 00 00 00
00 00 00 00 00 41 42 47 52 d7 a3 08 41 fc a9 71 3e
""")


def ginf(width=2170, height=60, *, key=GINF_KEY, bpp=24, fmt=0x52474241):
    data = bytearray(GINF)
    struct.pack_into("<I", data, 16, key)
    struct.pack_into("<II", data, 32, width, height)
    data[40] = bpp
    struct.pack_into("<I", data, 41, width * 3)
    struct.pack_into("<I", data, 53, fmt)
    return bytes(data)


def validate_ginf(data):
    w, h = ct.c_uint32(), ct.c_uint32()
    valid = bool(LIB.T1ValidateInformation(
        ct.create_string_buffer(data), len(data), ct.byref(w), ct.byref(h)))
    return valid, w.value, h.value


def udcl(*, key=UDCL_KEY, timestamp=0):
    data = bytearray(40)
    struct.pack_into("<I", data, 0, 0x01120002)
    struct.pack_into("<I", data, 12, 24)
    struct.pack_into("<I", data, 16, key)
    struct.pack_into("<I", data, 28, 24)
    struct.pack_into("<Q", data, 32, timestamp)
    return bytes(data)


class T1ProtocolTests(unittest.TestCase):
    def test_sizes_align_to_16_and_reject_overflows(self):
        for pixels in range(0, 513):
            size = LIB.T1FrameRequestSize(pixels)
            self.assertEqual(size % 16, 0)
            self.assertGreaterEqual(size, pixels + 140)
            self.assertLess(size, pixels + 156)
        for pixels in (0x1000000, 2**32, 2**64 - 1):
            self.assertEqual(LIB.T1FrameRequestSize(pixels), 0)
        self.assertEqual(LIB.T1FrameRequestSize(6510) % 16, 0)

    def test_initialization_requests(self):
        for key in (GINF_KEY, 0x52454459, 0x434C5244):
            req = ct.create_string_buffer(32)
            LIB.T1BuildGenericRequest(req, key)
            self.assertEqual(req.raw, struct.pack("<8I", 0x15120002, 0, 0, 16, key, 0, 0, 16))

    def test_ginf_geometry_validation(self):
        for width, height in ((2170, 60), (60, 2170), (1, 1)):
            valid, w, h = validate_ginf(ginf(width, height))
            self.assertTrue(valid, (width, height))
            self.assertEqual((w, h), (width, height))
        for width, height in ((0, 60), (65536, 60), (2170, 0), (2170, 65536)):
            self.assertFalse(validate_ginf(ginf(width, height))[0], (width, height))

    def test_ginf_rejects_wrong_key_depth_format_and_lengths(self):
        self.assertFalse(validate_ginf(ginf(key=UDCL_KEY))[0])
        self.assertFalse(validate_ginf(ginf(bpp=32))[0])
        self.assertFalse(validate_ginf(ginf(fmt=0x12345678))[0])
        for length in range(len(GINF)):
            self.assertFalse(validate_ginf(GINF[:length])[0], length)
        self.assertFalse(validate_ginf(GINF + b"\0")[0])
        bad_rows = bytearray(ginf())
        struct.pack_into("<I", bad_rows, 41, 1)
        self.assertFalse(validate_ginf(bytes(bad_rows))[0])

    def test_t1_does_not_require_t2_response_header_revision_fields(self):
        # T1Bridge reads the message key at 16 and validates geometry, not T2's
        # captured header/rev values. This is intentionally more permissive.
        data = bytearray(ginf())
        data[0:16] = bytes(range(16))
        data[28:32] = b"\x00\x00\x00\x00"
        valid, w, h = validate_ginf(bytes(data))
        self.assertTrue(valid)
        self.assertEqual((w, h), (2170, 60))

    def test_udcl_accepts_stale_t1_timestamp_but_checks_shape_and_key(self):
        ack = udcl(timestamp=123)
        self.assertTrue(LIB.T1ValidateFrameAcknowledgement(
            ct.create_string_buffer(ack), len(ack)))
        self.assertEqual(LIB.T1ResponseKey(ct.create_string_buffer(ack), len(ack)), UDCL_KEY)
        for length in list(range(40)) + [41]:
            self.assertFalse(LIB.T1ValidateFrameAcknowledgement(
                ct.create_string_buffer((ack + b"\0")[:length]), length), length)
        wrong = udcl(key=GINF_KEY)
        self.assertFalse(LIB.T1ValidateFrameAcknowledgement(
            ct.create_string_buffer(wrong), len(wrong)))
        # Deliberately differs from the T2 helper, which rejects a stale FrameId.
        # T1Bridge's T1 read path accepts the reply based on type/length alone.
        self.assertNotEqual(struct.unpack_from("<Q", ack, 32)[0], 0x123456789ABCDEF0)

    def test_bounded_retry_accepts_expected_reply_after_stale_messages(self):
        self.assertEqual(LIB.T1ShouldRetryResponse(
            ct.create_string_buffer(ginf()), len(GINF), GINF_KEY), 0)
        self.assertEqual(LIB.T1ShouldRetryResponse(
            ct.create_string_buffer(udcl()), len(udcl()), UDCL_KEY), 0)
        self.assertEqual(LIB.T1ShouldRetryResponse(
            ct.create_string_buffer(udcl()), len(udcl()), GINF_KEY), 1)
        self.assertEqual(LIB.T1ShouldRetryResponse(
            ct.create_string_buffer(ginf()), len(GINF), UDCL_KEY), 1)
        self.assertEqual(LIB.T1ShouldRetryResponse(
            ct.create_string_buffer(GINF[:64]), 64, GINF_KEY), 1)
        self.assertEqual(LIB.T1ShouldRetryResponse(
            ct.create_string_buffer(udcl()[:39]), 39, UDCL_KEY), 1)
        replies = [udcl(timestamp=7), udcl(timestamp=8)] + [ginf()]
        accepted_at = None
        for attempt, reply in enumerate(replies, 1):
            self.assertLessEqual(attempt, 8)  # T1Bridge T1 response attempt limit
            if not LIB.T1ShouldRetryResponse(
                    ct.create_string_buffer(reply), len(reply), GINF_KEY):
                accepted_at = attempt
                break
        self.assertEqual(accepted_at, 3)

    def test_frame_roundtrip_layout(self):
        for width, height in ((1, 1), (2, 3), (2170, 60), (60, 2170)):
            with self.subTest(width=width, height=height):
                pixels = bytes(i % 251 for i in range(width * height * 3))
                size = LIB.T1FrameRequestSize(len(pixels))
                buf = ct.create_string_buffer(size)
                pb = ct.create_string_buffer(pixels, len(pixels))
                frame_id = 0x123456789ABCDEF0
                self.assertEqual(LIB.T1BuildFrameRequest(
                    buf, size, frame_id, 0, 0, width, height, pb, len(pixels)), 1)
                wire = buf.raw
                self.assertEqual(size % 16, 0)
                self.assertEqual(struct.unpack_from("<IIII", wire),
                                 (0x00120002, 9, 0, size - 16))
                self.assertEqual(struct.unpack_from("<HBB", wire, 16), (1, frame_id & 255, 0))
                self.assertEqual(struct.unpack_from("<HHHHI", wire, 48),
                                 (0, 0, width, height, len(pixels)))
                self.assertEqual(wire[60:60 + len(pixels)], pixels)
                footer = 60 + len(pixels)
                for off, expect in ((12, 0xFFFE), (28, 0x80001), (52, 0x80002), (76, 0xFFFF)):
                    self.assertEqual(struct.unpack_from("<I", wire, footer + off)[0], expect)
                self.assertEqual(struct.unpack_from("<Q", wire, footer + 32)[0], frame_id)
                self.assertEqual(wire[footer + 80:], bytes(size - footer - 80))

    def test_frame_rejects_bad_arguments_without_touching_buffer(self):
        size = LIB.T1FrameRequestSize(3)
        buf = ct.create_string_buffer(b"\xa5" * size, size)
        pixel = ct.create_string_buffer(b"\x01\x02\x03", 3)
        for cap, w, h, count in ((size - 1, 1, 1, 3), (size, 0, 1, 3),
                                  (size, 1, 0, 3), (size, 2, 1, 3),
                                  (size, 1, 1, 2), (size, 1, 1, 4)):
            self.assertEqual(LIB.T1BuildFrameRequest(buf, cap, 1, 0, 0, w, h, pixel, count), 0)
            self.assertEqual(buf.raw, b"\xa5" * size)
        self.assertEqual(LIB.T1BuildFrameRequest(None, size, 1, 0, 0, 1, 1, pixel, 3), 0)
        self.assertEqual(LIB.T1BuildFrameRequest(buf, size, 1, 0, 0, 1, 1, None, 3), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
