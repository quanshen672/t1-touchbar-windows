"""Transport-state-machine tests using a pure in-memory fake USB transport.

No real device I/O is performed. The fake transport implements only write(),
read(), and reset_endpoints() callbacks expected by T1Display.c.
"""
import ctypes as ct
from pathlib import Path
import struct
import unittest


ROOT = Path(__file__).parent
LIB = ct.CDLL(str(ROOT / "build" / "T1Protocol.dll"))
RESET = ct.CFUNCTYPE(ct.c_int, ct.c_void_p)
WRITE = ct.CFUNCTYPE(ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_uint32)
READ = ct.CFUNCTYPE(ct.c_int, ct.c_void_p, ct.c_void_p, ct.c_uint32, ct.c_uint32,
                    ct.POINTER(ct.c_uint32))
CONTROL = ct.CFUNCTYPE(ct.c_int, ct.c_void_p, ct.c_uint8, ct.c_uint8, ct.c_uint16,
                       ct.c_uint16, ct.c_void_p, ct.c_uint32)


class Transport(ct.Structure):
    _fields_ = [("context", ct.c_void_p), ("reset_endpoints", RESET),
                ("write", WRITE), ("read", READ), ("control", CONTROL)]


class DisplayState(ct.Structure):
    _fields_ = [("transport", Transport), ("width", ct.c_uint32), ("height", ct.c_uint32),
                ("next_frame_id", ct.c_uint64), ("ready", ct.c_int)]


LIB.T1DisplayInitialize.argtypes = [ct.POINTER(DisplayState), ct.POINTER(Transport)]
LIB.T1DisplayInitialize.restype = ct.c_int
LIB.T1DisplayShutdown.argtypes = [ct.POINTER(DisplayState)]
LIB.T1DisplayShutdown.restype = ct.c_int
LIB.T1DisplayClear.argtypes = [ct.POINTER(DisplayState)]
LIB.T1DisplayClear.restype = ct.c_int
LIB.T1DisplayPark.argtypes = [ct.POINTER(DisplayState)]
LIB.T1DisplayPark.restype = ct.c_int
LIB.T1DisplaySendFrame.argtypes = [
    ct.POINTER(DisplayState), ct.c_void_p, ct.c_size_t, ct.c_uint16, ct.c_uint16,
    ct.c_uint16, ct.c_uint16, ct.c_void_p, ct.c_size_t,
]
LIB.T1DisplaySendFrame.restype = ct.c_int
LIB.T1FrameRequestSize.argtypes = [ct.c_size_t]
LIB.T1FrameRequestSize.restype = ct.c_size_t
LIB.T1BuildParkReport.argtypes = [ct.c_void_p, ct.c_size_t]
LIB.T1BuildParkReport.restype = ct.c_int

OK, ERR_ARG, ERR_NOT_READY, ERR_IO, ERR_BAD_RESPONSE, ERR_BUFFER = 0, -1, -2, -3, -4, -5
GINF_KEY, UDCL_KEY, REDY_KEY, CLRD_KEY = 0x47494E46, 0x5544434C, 0x52454459, 0x434C5244
GINF = bytes.fromhex("""
02 00 12 01 00 00 00 00 00 00 00 00 31 00 00 00
46 4e 49 47 00 00 00 00 00 00 00 00 31 00 00 00
7a 08 00 00 3c 00 00 00 18 6e 19 00 00 00 00 00
00 00 00 00 00 41 42 47 52 d7 a3 08 41 fc a9 71 3e
""")


def ginf(width=2170, height=60):
    data = bytearray(GINF)
    struct.pack_into("<II", data, 32, width, height)
    struct.pack_into("<I", data, 41, width * 3)
    return bytes(data)


def response(key, size=40, timestamp=0):
    data = bytearray(size)
    struct.pack_into("<I", data, 0, 0x01120002)
    struct.pack_into("<I", data, 12, size - 16)
    struct.pack_into("<I", data, 16, key)
    struct.pack_into("<I", data, 28, size - 16)
    if size >= 40:
        struct.pack_into("<Q", data, 32, timestamp)
    return bytes(data)


class FakeTransport:
    def __init__(self):
        self.writes = []
        self.replies = []
        self.read_calls = 0
        self.reset_calls = 0
        self.write_fail = False
        self.reset_fail = False
        self.control_fail = False
        self.control_calls = []
        self.events = []
        # ctypes callback objects must stay alive with their closures.
        self._reset = RESET(self._on_reset)
        self._write = WRITE(self._on_write)
        self._read = READ(self._on_read)
        self._control = CONTROL(self._on_control)
        self.structure = Transport(None, self._reset, self._write, self._read, self._control)

    def _on_reset(self, _context):
        self.reset_calls += 1
        return 1 if self.reset_fail else 0

    def _on_write(self, _context, buffer, length):
        self.events.append("write")
        self.writes.append(ct.string_at(buffer, length))
        return 1 if self.write_fail else 0

    def _on_control(self, _context, request_type, request, value, index, buffer, length):
        self.events.append("control")
        self.control_calls.append((request_type, request, value, index,
                                   ct.string_at(buffer, length)))
        return 1 if self.control_fail else 0

    def _on_read(self, _context, buffer, capacity, _timeout_ms, actual):
        self.read_calls += 1
        if not self.replies:
            actual[0] = 0
            return 1
        reply = self.replies.pop(0)
        if reply is None:
            actual[0] = 0
            return 1
        # Deliberately allow actual > capacity to exercise the core's guard.
        ct.memmove(buffer, reply, min(len(reply), capacity))
        actual[0] = len(reply)
        return 0


def key_of(request):
    return struct.unpack_from("<I", request, 16)[0]


class SimulatedT1Device:
    """Minimal T1 firmware model used to exercise the whole session.

    It answers GINF with a 65-byte information reply, accepts REDY/CLRD without
    a reply, validates each frame layout/footer and answers with a UDCL whose
    timestamp is deliberately stale (as the real T1 firmware may do).
    """
    STALE_UDCL_TIMESTAMP = 0x5A5A5A5A5A5A5A5A

    def __init__(self, width=2170, height=60):
        self.width = width
        self.height = height
        self.requests = []
        self.frames = []
        self.errors = []
        self.pending = []
        self.reset_calls = 0
        self.control_calls = []
        self._reset = RESET(self._on_reset)
        self._write = WRITE(self._on_write)
        self._read = READ(self._on_read)
        self._control = CONTROL(self._on_control)
        self.structure = Transport(None, self._reset, self._write, self._read, self._control)

    def _on_reset(self, _context):
        self.reset_calls += 1
        return 0

    def _on_control(self, _context, request_type, request, value, index, buffer, length):
        self.control_calls.append((request_type, request, value, index,
                                   ct.string_at(buffer, length)))
        return 0

    def _on_write(self, _context, buffer, length):
        data = ct.string_at(buffer, length)
        self.requests.append(data)
        header = struct.unpack_from("<I", data, 0)[0] if length >= 4 else 0
        if length == 32 and header == 0x15120002:
            key = struct.unpack_from("<I", data, 16)[0]
            if key == GINF_KEY:
                self.pending.append(ginf(self.width, self.height))
            elif key not in (REDY_KEY, CLRD_KEY):
                self.errors.append("unknown generic key %08x" % key)
                return 1
            return 0
        if length >= 140 and header == 0x00120002:
            if length % 16:
                self.errors.append("frame request is not 16-byte aligned")
                return 1
            declared = struct.unpack_from("<I", data, 12)[0]
            msg_id = data[18]
            x, y, width, height, buf_size = struct.unpack_from("<HHHHI", data, 48)
            footer = 60 + buf_size
            footer_tags = tuple(struct.unpack_from("<I", data, footer + off)[0]
                                for off in (12, 28, 52, 76))
            frame_id = struct.unpack_from("<Q", data, footer + 32)[0]
            if (declared != length - 16 or x + width > self.width or y + height > self.height or
                    not width or not height or buf_size != width * height * 3 or
                    footer + 80 > length or footer_tags != (0xFFFE, 0x80001, 0x80002, 0xFFFF) or
                    frame_id & 0xFF != msg_id):
                self.errors.append("malformed frame request")
                return 1
            self.frames.append({"x": x, "y": y, "width": width, "height": height,
                                "bytes": buf_size, "id": frame_id, "data": data[60:60 + buf_size]})
            self.pending.append(response(UDCL_KEY, timestamp=self.STALE_UDCL_TIMESTAMP))
            return 0
        self.errors.append("unexpected host write of %d bytes" % length)
        return 1

    def _on_read(self, _context, buffer, capacity, _timeout_ms, actual):
        if not self.pending:
            actual[0] = 0
            return 1
        reply = self.pending.pop(0)
        if len(reply) > capacity:
            self.errors.append("reply larger than receive buffer")
            return 1
        ct.memmove(buffer, reply, len(reply))
        actual[0] = len(reply)
        return 0


class DisplayStateTests(unittest.TestCase):
    def setUp(self):
        self.transport = FakeTransport()
        self.state = DisplayState()

    def init(self, replies=None):
        self.transport.replies = list(replies if replies is not None else [ginf()])
        return LIB.T1DisplayInitialize(ct.byref(self.state), ct.byref(self.transport.structure))

    def send_frame(self, x, y, width, height):
        pixels = bytes(width * height * 3)
        capacity = LIB.T1FrameRequestSize(len(pixels))
        scratch = ct.create_string_buffer(capacity)
        pixel_buffer = ct.create_string_buffer(pixels, len(pixels))
        return LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, capacity,
                                      x, y, width, height, pixel_buffer, len(pixels))

    def test_initialization_sequence_and_reply_retry(self):
        # A stale UDCL and a GINF-keyed message with the wrong length are both
        # skipped; the next 65-byte GINF completes the information phase.
        result = self.init([response(UDCL_KEY), response(GINF_KEY, 40), ginf()])
        self.assertEqual(result, OK)
        self.assertEqual(self.transport.reset_calls, 1)
        self.assertEqual([key_of(w) for w in self.transport.writes], [GINF_KEY, REDY_KEY, CLRD_KEY])
        self.assertTrue(all(len(w) == 32 for w in self.transport.writes))
        self.assertEqual(self.transport.read_calls, 3)
        self.assertEqual((self.state.width, self.state.height, self.state.ready), (2170, 60, 1))

    def test_geometry_is_not_assumed_to_be_landscape(self):
        self.assertEqual(self.init([ginf(60, 2170)]), OK)
        self.assertEqual((self.state.width, self.state.height), (60, 2170))

    def test_ninth_reply_is_too_late_and_init_is_not_ready(self):
        replies = [response(UDCL_KEY)] * 8 + [ginf()]
        self.assertEqual(self.init(replies), ERR_BAD_RESPONSE)
        self.assertEqual(self.transport.read_calls, 8)
        self.assertEqual([key_of(w) for w in self.transport.writes], [GINF_KEY])
        self.assertEqual(self.state.ready, 0)

    def test_invalid_ginf_does_not_advance_to_ready_commands(self):
        # T1Bridge's reader accepts a reply by key and length, then rejects
        # invalid depth/format/geometry without asking for another read.
        self.assertEqual(self.init([response(GINF_KEY, 65, 0), ginf()]), ERR_BAD_RESPONSE)
        self.assertEqual(self.transport.read_calls, 1)
        self.assertEqual([key_of(w) for w in self.transport.writes], [GINF_KEY])
        self.assertEqual((self.state.width, self.state.height, self.state.ready), (0, 0, 0))

    def test_oversized_read_and_io_error_fail_boundedly(self):
        # actual > the 65-byte receive buffer is an I/O error, not a retry.
        self.assertEqual(self.init([response(GINF_KEY, 66)]), ERR_IO)
        self.assertEqual(self.transport.read_calls, 1)

        # A failed read is returned immediately without retrying.
        self.transport = FakeTransport()
        self.assertEqual(self.init([None]), ERR_IO)
        self.assertEqual(self.transport.read_calls, 1)
        self.assertEqual([key_of(w) for w in self.transport.writes], [GINF_KEY])

        # A failed clear-halt or write never reads.
        self.transport = FakeTransport()
        self.transport.write_fail = True
        self.assertEqual(self.init(), ERR_IO)
        self.assertEqual(self.transport.read_calls, 0)
        self.transport = FakeTransport()
        self.transport.reset_fail = True
        self.assertEqual(self.init(), ERR_IO)
        self.assertEqual(self.transport.writes, [])
        self.assertEqual(self.transport.read_calls, 0)

    def test_missing_transport_callbacks_rejected(self):
        empty = Transport()
        self.assertEqual(LIB.T1DisplayInitialize(ct.byref(self.state), ct.byref(empty)), ERR_ARG)
        self.assertEqual(LIB.T1DisplayInitialize(None, None), ERR_ARG)

    def test_failed_reinitialize_leaves_state_not_ready(self):
        self.assertEqual(self.init(), OK)
        self.assertEqual(self.state.ready, 1)
        self.transport = FakeTransport()
        self.assertEqual(self.init([None]), ERR_IO)
        self.assertEqual((self.state.width, self.state.height, self.state.ready), (0, 0, 0))
        self.assertEqual(self.state.next_frame_id, 0)

    def test_frame_sends_once_and_accepts_stale_ack(self):
        self.assertEqual(self.init(), OK)
        self.transport.writes.clear()
        self.transport.read_calls = 0
        self.transport.replies = [response(UDCL_KEY, timestamp=0xBEEF), response(UDCL_KEY, timestamp=0)]
        pixels = bytes(range(18))
        capacity = LIB.T1FrameRequestSize(len(pixels))
        scratch = ct.create_string_buffer(capacity)
        result = LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, capacity,
                                        0, 0, 3, 2, ct.create_string_buffer(pixels, len(pixels)), len(pixels))
        self.assertEqual(result, OK)
        self.assertEqual(self.transport.read_calls, 1)  # first UDCL accepted despite old timestamp
        self.assertEqual(len(self.transport.writes), 1)
        wire = self.transport.writes[0]
        self.assertEqual(len(wire), capacity)
        self.assertEqual(struct.unpack_from("<IIII", wire), (0x00120002, 9, 0, capacity - 16))
        self.assertEqual(struct.unpack_from("<HHHHI", wire, 48), (0, 0, 3, 2, len(pixels)))
        self.assertEqual(wire[18], 1)  # auto frame id
        self.assertEqual(wire[60:60 + len(pixels)], pixels)
        self.assertEqual(self.state.next_frame_id, 1)
        result = LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, capacity,
                                        0, 0, 3, 2, ct.create_string_buffer(pixels, len(pixels)), len(pixels))
        self.assertEqual(result, OK)
        self.assertEqual(self.state.next_frame_id, 2)
        self.assertEqual(self.transport.writes[-1][18], 2)

    def test_frame_retry_uses_eight_matching_reads(self):
        self.assertEqual(self.init(), OK)
        pixels = bytes(range(12))
        capacity = LIB.T1FrameRequestSize(len(pixels))
        scratch = ct.create_string_buffer(capacity)
        pb = ct.create_string_buffer(pixels, len(pixels))
        # 65-byte messages are also skipped in the UDCL phase: the receive
        # buffer is always 65 bytes so they cannot overrun/abort the read.
        self.transport.replies = ([response(UDCL_KEY, 65), response(GINF_KEY, 65)] +
                                  [response(GINF_KEY)] * 5 + [response(UDCL_KEY)])
        self.transport.read_calls = 0
        self.assertEqual(LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, capacity,
                                                0, 0, 2, 2, pb, len(pixels)), OK)
        self.assertEqual(self.transport.read_calls, 8)
        self.transport.replies = [response(GINF_KEY)] * 8
        self.transport.read_calls = 0
        self.assertEqual(LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, capacity,
                                                0, 0, 2, 2, pb, len(pixels)), ERR_BAD_RESPONSE)
        self.assertEqual(self.transport.read_calls, 8)

    def test_frame_rect_must_fit_reported_geometry(self):
        self.assertEqual(self.init([ginf(60, 100)]), OK)
        self.transport.writes.clear()
        self.transport.read_calls = 0
        for x, y, width, height in ((0, 1, 60, 100), (1, 0, 60, 100), (0, 0, 61, 1),
                                    (0, 0, 1, 101), (60, 0, 1, 1), (0, 100, 1, 1),
                                    (65535, 0, 1, 1)):
            with self.subTest(x=x, y=y, width=width, height=height):
                self.assertEqual(self.send_frame(x, y, width, height), ERR_ARG)
        self.assertEqual(self.transport.writes, [])
        self.assertEqual(self.transport.read_calls, 0)
        self.assertEqual(self.state.next_frame_id, 0)
        # The exact right/bottom edge is still inside the panel.
        self.transport.replies = [response(UDCL_KEY)]
        self.assertEqual(self.send_frame(59, 99, 1, 1), OK)
        self.assertEqual(self.transport.writes[-1][18], 1)
        self.assertEqual(struct.unpack_from("<HHHHI", self.transport.writes[-1], 48),
                         (59, 99, 1, 1, 3))

    def test_frame_read_error_and_invalid_arguments(self):
        self.assertEqual(self.init(), OK)
        self.transport.writes.clear()
        pixels = bytes(range(12))
        capacity = LIB.T1FrameRequestSize(len(pixels))
        scratch = ct.create_string_buffer(capacity)
        pb = ct.create_string_buffer(pixels, len(pixels))
        self.transport.replies = [None]
        self.assertEqual(LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, capacity,
                                                0, 0, 2, 2, pb, len(pixels)), ERR_IO)
        self.assertEqual(len(self.transport.writes), 1)
        self.transport.replies = []
        self.assertEqual(LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, capacity - 1,
                                                0, 0, 2, 2, pb, len(pixels)), ERR_BUFFER)
        self.assertEqual(LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, capacity,
                                                0, 0, 3, 2, pb, len(pixels)), ERR_ARG)
        self.assertEqual(LIB.T1DisplaySendFrame(None, scratch, capacity, 0, 0, 2, 2, pb, len(pixels)), ERR_ARG)
        self.assertEqual(LIB.T1DisplaySendFrame(ct.byref(self.state), None, capacity, 0, 0, 2, 2, pb, len(pixels)), ERR_ARG)
        self.assertEqual(len(self.transport.writes), 1)  # only the first call reached the transport
        self.assertEqual(self.state.next_frame_id, 1)    # rejected calls consume no frame ID

    def test_full_session_with_simulated_t1_device(self):
        device = SimulatedT1Device(2170, 60)
        state = DisplayState()
        device.pending.append(response(UDCL_KEY, timestamp=7))  # stale reply from an earlier session

        self.assertEqual(LIB.T1DisplayInitialize(ct.byref(state), ct.byref(device.structure)), OK)
        self.assertEqual(device.reset_calls, 1)
        self.assertEqual([key_of(r) for r in device.requests], [GINF_KEY, REDY_KEY, CLRD_KEY])
        self.assertEqual((state.width, state.height, state.ready), (2170, 60, 1))
        self.assertEqual(device.pending, [])

        for fill in (0x11, 0x22):
            pixels = bytes([fill]) * (4 * 3 * 3)
            capacity = LIB.T1FrameRequestSize(len(pixels))
            scratch = ct.create_string_buffer(capacity)
            pixel_buffer = ct.create_string_buffer(pixels, len(pixels))
            self.assertEqual(LIB.T1DisplaySendFrame(ct.byref(state), scratch, capacity,
                                                    10, 5, 4, 3, pixel_buffer, len(pixels)), OK)

        self.assertEqual(device.errors, [])
        self.assertEqual([(f["x"], f["y"], f["width"], f["height"], f["bytes"], f["id"])
                          for f in device.frames], [(10, 5, 4, 3, 36, 1), (10, 5, 4, 3, 36, 2)])
        self.assertEqual(device.frames[0]["data"], bytes([0x11]) * 36)
        self.assertEqual(device.frames[1]["data"], bytes([0x22]) * 36)

        self.assertEqual(LIB.T1DisplayClear(ct.byref(state)), OK)
        self.assertEqual(key_of(device.requests[-1]), CLRD_KEY)
        self.assertEqual(LIB.T1DisplayShutdown(ct.byref(state)), OK)
        self.assertEqual(state.ready, 0)

    def test_park_report_layout_and_arguments(self):
        expected = bytes([0x03, 0x01, 0xF4, 0x01]) + bytes(11)
        exact = ct.create_string_buffer(b"\xa5" * 15, 15)
        self.assertEqual(LIB.T1BuildParkReport(exact, 15), 1)
        self.assertEqual(exact.raw, expected)
        larger = ct.create_string_buffer(b"\xa5" * 20, 20)
        self.assertEqual(LIB.T1BuildParkReport(larger, 20), 1)
        self.assertEqual(larger.raw, expected + b"\xa5" * 5)
        too_small = ct.create_string_buffer(b"\xa5" * 14, 14)
        self.assertEqual(LIB.T1BuildParkReport(too_small, 14), 0)
        self.assertEqual(too_small.raw, b"\xa5" * 14)
        self.assertEqual(LIB.T1BuildParkReport(None, 15), 0)

    def test_park_sequence_and_control_packet(self):
        expected = bytes([0x03, 0x01, 0xF4, 0x01]) + bytes(11)
        self.assertEqual(LIB.T1DisplayPark(ct.byref(self.state)), ERR_NOT_READY)
        self.assertEqual(LIB.T1DisplayPark(None), ERR_ARG)
        self.assertEqual(self.init(), OK)
        self.transport.events.clear()
        self.transport.writes.clear()
        self.transport.control_calls.clear()
        self.assertEqual(LIB.T1DisplayPark(ct.byref(self.state)), OK)
        self.assertEqual(self.transport.events, ["write", "write", "control", "write"])
        self.assertEqual([key_of(w) for w in self.transport.writes],
                         [CLRD_KEY, CLRD_KEY, CLRD_KEY])
        self.assertEqual(self.transport.control_calls,
                         [(0x21, 0x09, 0x0303, 6, expected)])
        self.assertEqual(self.state.ready, 1)

    def test_park_control_failure_still_sends_final_clear(self):
        self.assertEqual(self.init(), OK)
        self.transport.events.clear()
        self.transport.writes.clear()
        self.transport.control_fail = True
        self.assertEqual(LIB.T1DisplayPark(ct.byref(self.state)), ERR_IO)
        self.assertEqual(self.transport.events, ["write", "write", "control", "write"])
        self.assertEqual([key_of(w) for w in self.transport.writes],
                         [CLRD_KEY, CLRD_KEY, CLRD_KEY])

    def test_park_requires_control_callback_and_stops_on_clear_error(self):
        fresh = FakeTransport()
        fresh.structure.control = CONTROL()
        fresh.replies = [ginf(2170, 60)]
        state = DisplayState()
        self.assertEqual(LIB.T1DisplayInitialize(ct.byref(state), ct.byref(fresh.structure)), OK)
        self.assertEqual(LIB.T1DisplayPark(ct.byref(state)), ERR_ARG)
        self.assertEqual(self.init(), OK)
        self.transport.events.clear()
        self.transport.write_fail = True
        self.assertEqual(LIB.T1DisplayPark(ct.byref(self.state)), ERR_IO)
        self.assertEqual(self.transport.events, ["write"])

    def test_clear_and_shutdown(self):
        pixels = ct.create_string_buffer(b"\0\0\0", 3)
        scratch = ct.create_string_buffer(LIB.T1FrameRequestSize(3))
        self.assertEqual(LIB.T1DisplayClear(ct.byref(self.state)), ERR_NOT_READY)
        self.assertEqual(LIB.T1DisplaySendFrame(ct.byref(self.state), scratch, len(scratch),
                                                0, 0, 1, 1, pixels, 3), ERR_NOT_READY)
        self.assertEqual(self.init(), OK)
        self.assertEqual(LIB.T1DisplayClear(ct.byref(self.state)), OK)
        self.assertEqual(key_of(self.transport.writes[-1]), CLRD_KEY)
        self.assertEqual(LIB.T1DisplayShutdown(ct.byref(self.state)), OK)
        self.assertEqual(self.state.ready, 0)
        self.assertEqual(LIB.T1DisplayClear(ct.byref(self.state)), ERR_NOT_READY)
        self.assertEqual(LIB.T1DisplayShutdown(None), ERR_ARG)


if __name__ == "__main__":
    unittest.main(verbosity=2)