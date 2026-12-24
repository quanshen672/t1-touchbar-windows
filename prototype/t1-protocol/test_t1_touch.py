"""Offline tests for the T1 digitizer report helpers (no HID I/O).

Expected behaviours mirror t1bridge crates/t1-touchbar-hw/src/digitizer.rs.
"""
import ctypes as ct
from pathlib import Path
import unittest


ROOT = Path(__file__).parent
LIB = ct.CDLL(str(ROOT / "build" / "T1Protocol.dll"))


class Contact(ct.Structure):
    _fields_ = [("x", ct.c_uint16), ("y", ct.c_uint8), ("id", ct.c_uint8),
                ("tip", ct.c_uint8), ("in_range", ct.c_uint8),
                ("reserved", ct.c_uint8 * 2)]


class Report(ct.Structure):
    _fields_ = [("count", ct.c_uint32), ("reserved", ct.c_uint32),
                ("contacts", Contact * 10)]


LIB.T1ParseTouchPayload.argtypes = [ct.c_void_p, ct.c_size_t, ct.POINTER(Report)]
LIB.T1ParseTouchPayload.restype = ct.c_int
LIB.T1ParseTouchInput.argtypes = [ct.c_void_p, ct.c_size_t, ct.POINTER(Report)]
LIB.T1ParseTouchInput.restype = ct.c_int
LIB.T1ScaleTouchContact.argtypes = [ct.POINTER(Contact), ct.c_uint32, ct.c_uint32,
                                    ct.POINTER(ct.c_double), ct.POINTER(ct.c_double)]
LIB.T1ScaleTouchContact.restype = ct.c_int

OK = 0
ERR_ARG, ERR_LENGTH, ERR_INPUT_LENGTH = -1, -2, -3
ERR_RESERVED, ERR_X, ERR_Y, ERR_DUP = -4, -5, -6, -7
PAYLOAD_BYTES = 52


def flags(contact_id, tip=False, in_range=False):
    return contact_id | (0x10 if tip else 0) | (0x20 if in_range else 0)


def slot_bytes(contact_id, x, y, tip=False, in_range=False):
    value = flags(contact_id, tip, in_range)
    return bytes([value, x & 0xFF, (x >> 8) & 0xFF, y])


def payload_with(slot, data):
    payload = bytearray(PAYLOAD_BYTES)
    start = slot * 4
    payload[start:start + 4] = data
    return payload


def parse(payload, length=None):
    report = Report()
    buffer = ct.create_string_buffer(bytes(payload), max(1, len(payload)))
    result = LIB.T1ParseTouchPayload(buffer, len(payload) if length is None else length,
                                     ct.byref(report))
    return result, report


def parse_input(data):
    report = Report()
    buffer = ct.create_string_buffer(bytes(data), max(1, len(data)))
    result = LIB.T1ParseTouchInput(buffer, len(data), ct.byref(report))
    return result, report


def contact_tuple(contact):
    return (contact.x, contact.y, contact.id, contact.tip, contact.in_range)


def snapshot(report):
    return bytes(report)


class TouchParsingTests(unittest.TestCase):
    def test_struct_layout_is_packed_as_expected(self):
        self.assertEqual(ct.sizeof(Contact), 8)
        self.assertEqual(ct.sizeof(Report), 88)

    def test_parses_active_slots_and_omits_inactive_slots(self):
        payload = payload_with(0, bytes([0x31, 0xFF, 0x7F, 0x7F]))
        payload[4:8] = bytes([0x12, 0x00, 0x40, 0x20])
        result, report = parse(payload)
        self.assertEqual(result, OK)
        self.assertEqual(report.count, 2)
        self.assertEqual(contact_tuple(report.contacts[0]), (32767, 127, 1, 1, 1))
        self.assertEqual(contact_tuple(report.contacts[1]), (16384, 32, 2, 1, 0))

    def test_inactive_slot_fields_are_validated_but_not_counted(self):
        payload = bytearray(PAYLOAD_BYTES)
        payload[4:8] = slot_bytes(7, 0, 0)  # id 7, no tip, no in-range
        result, report = parse(payload)
        self.assertEqual(result, OK)
        self.assertEqual(report.count, 0)

        reserved = bytearray(PAYLOAD_BYTES)
        reserved[8] = 0x40  # inactive slot 2 with reserved flag bit
        self.assertEqual(parse(reserved)[0], ERR_RESERVED)

        bad_y = bytearray(PAYLOAD_BYTES)
        bad_y[11] = 128  # slot 2 y = 128
        self.assertEqual(parse(bad_y)[0], ERR_Y)

    def test_drops_vendor_tail(self):
        first = payload_with(0, bytes([0x31, 1, 0, 1]))
        second = bytearray(first)
        first[40:] = bytes([0x55]) * 12
        second[40:] = bytes([0xAA]) * 12
        result_a, report_a = parse(first)
        result_b, report_b = parse(second)
        self.assertEqual((result_a, result_b), (OK, OK))
        self.assertEqual(snapshot(report_a), snapshot(report_b))
        self.assertEqual(report_a.count, 1)

    def test_requires_exact_payload_length(self):
        payload = bytes(payload_with(0, slot_bytes(1, 5, 6, tip=True)))
        for length in (PAYLOAD_BYTES - 1, PAYLOAD_BYTES + 1, 0, 1):
            data = (payload + b"\0")[:length] if length <= PAYLOAD_BYTES else payload + b"\0"
            self.assertEqual(parse(data, length)[0], ERR_LENGTH, length)

    def test_input_normalizes_optional_report_id_byte(self):
        payload = bytes(payload_with(0, slot_bytes(3, 1000, 77, tip=True, in_range=True)))
        result_52, report_52 = parse_input(payload)
        result_53, report_53 = parse_input(b"\x06" + payload)
        self.assertEqual((result_52, result_53), (OK, OK))
        self.assertEqual(snapshot(report_52), snapshot(report_53))
        self.assertEqual(contact_tuple(report_53.contacts[0]), (1000, 77, 3, 1, 1))
        self.assertEqual(parse_input(payload[:-1])[0], ERR_INPUT_LENGTH)
        self.assertEqual(parse_input(payload + b"\x00\x00")[0], ERR_INPUT_LENGTH)

    def test_rejects_reserved_contact_flag_bits(self):
        for value in (0x40, 0x80, 0xC0):
            payload = payload_with(0, bytes([value, 0, 0, 0]))
            self.assertEqual(parse(payload)[0], ERR_RESERVED, value)

    def test_rejects_coordinates_outside_descriptor_ranges(self):
        self.assertEqual(parse(payload_with(0, slot_bytes(0, 32768, 0)))[0], ERR_X)
        self.assertEqual(parse(payload_with(0, slot_bytes(0, 0xFFFF, 0)))[0], ERR_X)
        self.assertEqual(parse(payload_with(0, slot_bytes(0, 0, 128)))[0], ERR_Y)
        self.assertEqual(parse(payload_with(0, slot_bytes(0, 0, 255)))[0], ERR_Y)
        result, report = parse(payload_with(0, slot_bytes(0, 32767, 127, tip=True, in_range=True)))
        self.assertEqual(result, OK)
        self.assertEqual(contact_tuple(report.contacts[0]), (32767, 127, 0, 1, 1))

        # Raw x/y at the limits in an inactive slot are valid and simply ignored.
        result, report = parse(payload_with(0, slot_bytes(0, 32767, 127)))
        self.assertEqual(result, OK)
        self.assertEqual(report.count, 0)

    def test_rejects_repeated_active_contact_ids(self):
        payload = payload_with(0, bytes([0x31, 0, 0, 0]))
        payload[4:8] = bytes([0x11, 1, 0, 1])
        self.assertEqual(parse(payload)[0], ERR_DUP)

        # The same id on an inactive slot is ignored, not treated as duplicate.
        payload[4:8] = bytes([0x01, 1, 0, 1])
        result, report = parse(payload)
        self.assertEqual(result, OK)
        self.assertEqual(report.count, 1)

        # In-range only and tip only both count as active for duplicate checks.
        payload = payload_with(0, bytes([0x21, 0, 0, 0]))
        payload[4:8] = bytes([0x11, 0, 0, 0])
        self.assertEqual(parse(payload)[0], ERR_DUP)

    def test_accepts_ten_distinct_active_contacts(self):
        payload = bytearray(PAYLOAD_BYTES)
        for index in range(10):
            payload[index * 4:(index + 1) * 4] = slot_bytes(index, 100 + index, index,
                                                           tip=True, in_range=True)
        result, report = parse(payload)
        self.assertEqual(result, OK)
        self.assertEqual(report.count, 10)
        for index in range(10):
            self.assertEqual(contact_tuple(report.contacts[index]),
                             (100 + index, index, index, 1, 1))

    def test_failure_zeroes_report_and_argument_checks(self):
        report = Report()
        report.count = 99
        report.contacts[0].id = 7
        self.assertEqual(LIB.T1ParseTouchPayload(None, PAYLOAD_BYTES, ct.byref(report)), ERR_ARG)
        self.assertEqual(snapshot(report), bytes(ct.sizeof(report)))
        self.assertEqual(LIB.T1ParseTouchPayload(None, PAYLOAD_BYTES, None), ERR_ARG)
        self.assertEqual(LIB.T1ParseTouchInput(None, PAYLOAD_BYTES, None), ERR_ARG)

        bad = bytes(PAYLOAD_BYTES - 1)
        report.count = 5
        buffer = ct.create_string_buffer(bad, len(bad))
        self.assertEqual(LIB.T1ParseTouchPayload(buffer, len(bad), ct.byref(report)), ERR_LENGTH)
        self.assertEqual(snapshot(report), bytes(ct.sizeof(report)))

        report.count = 4
        self.assertEqual(LIB.T1ParseTouchInput(None, PAYLOAD_BYTES, ct.byref(report)), ERR_ARG)
        self.assertEqual(snapshot(report), bytes(ct.sizeof(report)))

        # A mid-parse validation failure also clears contacts found earlier.
        payload = bytearray(payload_with(0, slot_bytes(1, 10, 10, tip=True)))
        payload[4:8] = bytes([0x40, 0, 0, 0])
        result, failed = parse(payload)
        self.assertEqual(result, ERR_RESERVED)
        self.assertEqual(snapshot(failed), bytes(ct.sizeof(failed)))


class TouchScalingTests(unittest.TestCase):
    def scale(self, contact, width, height):
        x, y = ct.c_double(123.0), ct.c_double(456.0)
        result = LIB.T1ScaleTouchContact(ct.byref(contact), width, height,
                                         ct.byref(x), ct.byref(y))
        return result, x.value, y.value

    def test_scales_raw_endpoints_to_negotiated_display(self):
        payload = payload_with(0, slot_bytes(1, 0, 0, tip=True, in_range=True))
        payload[4:8] = slot_bytes(2, 32767, 127, tip=True, in_range=True)
        result, report = parse(payload)
        self.assertEqual(result, OK)
        scaled = [self.scale(report.contacts[index], 2170, 60) for index in range(2)]
        self.assertEqual(scaled[0][0], OK)
        self.assertAlmostEqual(scaled[0][1], 0.0, places=9)
        self.assertAlmostEqual(scaled[0][2], 0.0, places=9)
        self.assertEqual(scaled[1][0], OK)
        self.assertAlmostEqual(scaled[1][1], 2169.0, places=9)
        self.assertAlmostEqual(scaled[1][2], 59.0, places=9)

    def test_scales_axes_without_assuming_orientation(self):
        payload = payload_with(0, bytes([0x31, 0x00, 0x40, 64]))
        result, report = parse(payload)
        self.assertEqual(result, OK)
        scale_result, x, y = self.scale(report.contacts[0], 101, 51)
        self.assertEqual(scale_result, OK)
        self.assertAlmostEqual(x, 50.001526, places=5)
        self.assertAlmostEqual(y, 25.196850, places=5)

    def test_scale_rejects_invalid_arguments(self):
        good = Contact(100, 10, 0, 1, 1, (ct.c_uint8 * 2)(0, 0))
        for width, height in ((0, 1), (1, 0), (0, 0)):
            result, x, y = self.scale(good, width, height)
            self.assertEqual(result, ERR_ARG)
            self.assertEqual((x, y), (123.0, 456.0))
        bad_x = Contact(32768, 0, 0, 0, 0, (ct.c_uint8 * 2)(0, 0))
        bad_y = Contact(0, 128, 0, 0, 0, (ct.c_uint8 * 2)(0, 0))
        self.assertEqual(self.scale(bad_x, 2170, 60)[0], ERR_ARG)
        self.assertEqual(self.scale(bad_y, 2170, 60)[0], ERR_ARG)
        x, y = ct.c_double(1.0), ct.c_double(2.0)
        self.assertEqual(LIB.T1ScaleTouchContact(None, 2170, 60, ct.byref(x), ct.byref(y)), ERR_ARG)
        self.assertEqual(LIB.T1ScaleTouchContact(ct.byref(good), 2170, 60, None, ct.byref(y)), ERR_ARG)
        self.assertEqual(LIB.T1ScaleTouchContact(ct.byref(good), 2170, 60, ct.byref(x), None), ERR_ARG)


if __name__ == "__main__":
    unittest.main(verbosity=2)