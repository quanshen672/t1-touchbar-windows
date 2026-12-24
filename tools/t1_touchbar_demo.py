#!/usr/bin/env python3
r"""Closed-loop Touch Bar demo: read T1 digitizer HID reports and paint the
touch position(s) back onto the T1 display through the UMDF driver IOCTL.

Requires:
  - MI_03 display driver (DFRDisplayUmdf) active in USB configuration 2;
  - MI_02 inbox HID digitizer (AppleDFR LowerFilters removed) exposing the
    53-byte usage_page 0x000d HID collection.

The display frame buffer is column-major RGB24: byte offset = (x * 60 + y) * 3.
This matches the R/G/B bar pattern confirmed visually on this hardware.

Usage: python t1_touchbar_demo.py [--seconds 30]
"""
import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path
import struct
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent.parent
LIB = ctypes.CDLL(str(ROOT / "prototype" / "t1-protocol" / "build" / "T1Protocol.dll"))

WIDTH, HEIGHT = 2170, 60
PIXEL_FORMAT = 0x52474241
GUID_DISPLAY = "{2003cacd-9e7c-477c-ab06-a5a8bbb1a63e}"
IOCTL_DFR_UPDATE_FRAMEBUFFER = (0x8086 << 16) | (2 << 14) | (0x801 << 2) | 0

HID_GUID = uuid.UUID("4D1E55B2-F16F-11CF-88CB-001111000030")
DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
ERROR_NO_MORE_ITEMS = 259
ERROR_IO_PENDING = 997
WAIT_OBJECT_0 = 0
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ_WRITE = 0x3
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("InterfaceClassGuid", GUID),
                ("Flags", wintypes.DWORD), ("Reserved", ctypes.c_void_p)]


class SP_DEVICE_INTERFACE_DETAIL_DATA_W(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("DevicePath", wintypes.WCHAR * 1024)]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Size", wintypes.ULONG), ("VendorID", wintypes.USHORT),
                ("ProductID", wintypes.USHORT), ("VersionNumber", wintypes.USHORT)]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wintypes.USHORT), ("UsagePage", wintypes.USHORT),
        ("InputReportByteLength", wintypes.USHORT),
        ("OutputReportByteLength", wintypes.USHORT),
        ("FeatureReportByteLength", wintypes.USHORT),
        ("Reserved", wintypes.USHORT * 17),
        ("NumberLinkCollectionNodes", wintypes.USHORT),
        ("NumberInputButtonCaps", wintypes.USHORT),
        ("NumberInputValueCaps", wintypes.USHORT),
        ("NumberInputDataIndices", wintypes.USHORT),
        ("NumberOutputButtonCaps", wintypes.USHORT),
        ("NumberOutputValueCaps", wintypes.USHORT),
        ("NumberOutputDataIndices", wintypes.USHORT),
        ("NumberFeatureButtonCaps", wintypes.USHORT),
        ("NumberFeatureValueCaps", wintypes.USHORT),
        ("NumberFeatureDataIndices", wintypes.USHORT),
    ]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [("Internal", ctypes.c_void_p), ("InternalHigh", ctypes.c_void_p),
                ("Offset", wintypes.DWORD), ("OffsetHigh", wintypes.DWORD),
                ("hEvent", wintypes.HANDLE)]


class Contact(ctypes.Structure):
    _fields_ = [("x", ctypes.c_uint16), ("y", ctypes.c_uint8), ("id", ctypes.c_uint8),
                ("tip", ctypes.c_uint8), ("in_range", ctypes.c_uint8),
                ("reserved", ctypes.c_uint8 * 2)]


class Report(ctypes.Structure):
    _fields_ = [("count", ctypes.c_uint32), ("reserved", ctypes.c_uint32),
                ("contacts", Contact * 10)]


setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
hid = ctypes.WinDLL("hid", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
ole32 = ctypes.WinDLL("ole32")


def bind(lib, name, restype, *argtypes):
    fn = getattr(lib, name)
    fn.restype = restype
    fn.argtypes = list(argtypes)
    return fn


CLSIDFromString = bind(ole32, "CLSIDFromString", ctypes.c_long, ctypes.c_wchar_p, ctypes.POINTER(GUID))
SetupDiGetClassDevsW = bind(setupapi, "SetupDiGetClassDevsW", ctypes.c_void_p,
                            ctypes.POINTER(GUID), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD)
SetupDiEnumDeviceInterfaces = bind(setupapi, "SetupDiEnumDeviceInterfaces", wintypes.BOOL,
                                   ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID),
                                   wintypes.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA))
SetupDiGetDeviceInterfaceDetailW = bind(setupapi, "SetupDiGetDeviceInterfaceDetailW", wintypes.BOOL,
                                        ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
                                        ctypes.c_void_p, wintypes.DWORD,
                                        ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p)
SetupDiDestroyDeviceInfoList = bind(setupapi, "SetupDiDestroyDeviceInfoList", wintypes.BOOL,
                                    ctypes.c_void_p)
CreateFileW = bind(kernel32, "CreateFileW", ctypes.c_void_p, wintypes.LPCWSTR, wintypes.DWORD,
                   wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p)
ReadFile = bind(kernel32, "ReadFile", wintypes.BOOL, wintypes.HANDLE, ctypes.c_void_p,
                wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(OVERLAPPED))
GetOverlappedResult = bind(kernel32, "GetOverlappedResult", wintypes.BOOL, wintypes.HANDLE,
                           ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wintypes.DWORD), wintypes.BOOL)
CancelIoEx = bind(kernel32, "CancelIoEx", wintypes.BOOL, wintypes.HANDLE, ctypes.POINTER(OVERLAPPED))
CreateEventW = bind(kernel32, "CreateEventW", wintypes.HANDLE, ctypes.c_void_p,
                    wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
WaitForSingleObject = bind(kernel32, "WaitForSingleObject", wintypes.DWORD, wintypes.HANDLE, wintypes.DWORD)
DeviceIoControl = bind(kernel32, "DeviceIoControl", wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD,
                       ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                       ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p)
CloseHandle = bind(kernel32, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
HidD_GetAttributes = bind(hid, "HidD_GetAttributes", wintypes.BOOLEAN, wintypes.HANDLE,
                          ctypes.POINTER(HIDD_ATTRIBUTES))
HidD_GetPreparsedData = bind(hid, "HidD_GetPreparsedData", wintypes.BOOLEAN, wintypes.HANDLE,
                             ctypes.POINTER(ctypes.c_void_p))
HidD_FreePreparsedData = bind(hid, "HidD_FreePreparsedData", wintypes.BOOLEAN, ctypes.c_void_p)
HidP_GetCaps = bind(hid, "HidP_GetCaps", wintypes.LONG, ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS))

LIB.T1ParseTouchInput.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(Report)]
LIB.T1ParseTouchInput.restype = ctypes.c_int
LIB.T1ScaleTouchContact.argtypes = [ctypes.POINTER(Contact), ctypes.c_uint32, ctypes.c_uint32,
                                    ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double)]
LIB.T1ScaleTouchContact.restype = ctypes.c_int


def enumerate_interfaces(guid_str_or_uuid, is_hid):
    g = GUID()
    if is_hid:
        ctypes.memmove(ctypes.byref(g), guid_str_or_uuid.bytes_le, ctypes.sizeof(g))
    else:
        CLSIDFromString(guid_str_or_uuid, ctypes.byref(g))
    handles = SetupDiGetClassDevsW(ctypes.byref(g), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if handles == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        index = 0
        while True:
            data = SP_DEVICE_INTERFACE_DATA()
            data.cbSize = ctypes.sizeof(data)
            if not SetupDiEnumDeviceInterfaces(handles, None, ctypes.byref(g), index, ctypes.byref(data)):
                if ctypes.get_last_error() == ERROR_NO_MORE_ITEMS:
                    break
                raise ctypes.WinError(ctypes.get_last_error())
            detail = SP_DEVICE_INTERFACE_DETAIL_DATA_W()
            detail.cbSize = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            needed = wintypes.DWORD(0)
            if SetupDiGetDeviceInterfaceDetailW(handles, ctypes.byref(data), ctypes.byref(detail),
                                                ctypes.sizeof(detail), ctypes.byref(needed), None):
                yield detail.DevicePath
            index += 1
    finally:
        SetupDiDestroyDeviceInfoList(handles)


def find_display():
    for path in enumerate_interfaces(GUID_DISPLAY, False):
        if "vid_05ac&pid_8600&mi_03" in path.lower():
            return path
    raise SystemExit("display interface not found (is config 2 + DFRDisplayUmdf installed?)")


def find_digitizer():
    for path in enumerate_interfaces(HID_GUID, True):
        h = CreateFileW(path, 0, 7, None, OPEN_EXISTING, 0, None)
        if h == INVALID_HANDLE_VALUE:
            continue
        try:
            attrs = HIDD_ATTRIBUTES()
            attrs.Size = ctypes.sizeof(attrs)
            if not HidD_GetAttributes(h, ctypes.byref(attrs)):
                continue
            if attrs.VendorID != 0x05AC or attrs.ProductID != 0x8600:
                continue
            preparsed = ctypes.c_void_p()
            if HidD_GetPreparsedData(h, ctypes.byref(preparsed)):
                try:
                    caps = HIDP_CAPS()
                    if HidP_GetCaps(preparsed, ctypes.byref(caps)) >= 0:
                        if caps.UsagePage == 0x000D and caps.InputReportByteLength == 53:
                            return path, caps.InputReportByteLength
                finally:
                    HidD_FreePreparsedData(preparsed)
        finally:
            CloseHandle(h)
    raise SystemExit("T1 digitizer HID collection not found (remove AppleDFR LowerFilters on MI_02?)")


def make_base():
    # One column (60 pixels) with a subtle vertical gradient; column-major.
    col = bytearray()
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        r = int(10 + 12 * t)
        g = int(14 + 18 * t)
        b = int(22 + 26 * t)
        col += bytes((r, g, b))
    return bytearray(bytes(col) * WIDTH)


def fill_rect(buf, x0, y0, x1, y1, color):
    r, g, b = color
    x0 = max(0, x0); y0 = max(0, y0); x1 = min(WIDTH - 1, x1); y1 = min(HEIGHT - 1, y1)
    if x0 > x1 or y0 > y1:
        return
    for x in range(x0, x1 + 1):
        start = (x * HEIGHT + y0) * 3
        buf[start:start + (y1 - y0 + 1) * 3] = bytes((r, g, b)) * (y1 - y0 + 1)


def draw_contact(buf, x_px, y_px, color):
    # Soft vertical column highlight + a bright disc at the contact point.
    fill_rect(buf, x_px - 40, 0, x_px + 40, HEIGHT - 1,
              (color[0] // 8, color[1] // 8, color[2] // 8))
    fill_rect(buf, x_px - 2, 0, x_px + 2, HEIGHT - 1,
              (color[0] // 2, color[1] // 2, color[2] // 2))
    r = 7
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                px, py = x_px + dx, y_px + dy
                if 0 <= px < WIDTH and 0 <= py < HEIGHT:
                    off = (px * HEIGHT + py) * 3
                    buf[off:off + 3] = bytes(color)


PALETTE = [(0, 230, 255), (255, 170, 0), (255, 80, 200), (120, 255, 90)]


def send_frame(handle, pixels):
    payload = struct.pack("<HHHHII", 0, 0, WIDTH, HEIGHT, PIXEL_FORMAT, 0) + bytes(pixels)
    buf = ctypes.create_string_buffer(payload, len(payload))
    returned = wintypes.DWORD(0)
    ok = DeviceIoControl(handle, IOCTL_DFR_UPDATE_FRAMEBUFFER, buf, len(payload), None, 0,
                         ctypes.byref(returned), None)
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=30.0)
    args = parser.parse_args()

    display_path = find_display()
    digitizer_path, report_len = find_digitizer()
    print("display:", display_path, flush=True)
    print("digitizer:", digitizer_path, flush=True)

    display = CreateFileW(display_path, GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING, 0, None)
    if display == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    digitizer = CreateFileW(digitizer_path, GENERIC_READ, FILE_SHARE_READ_WRITE, None,
                            OPEN_EXISTING, FILE_FLAG_OVERLAPPED, None)
    if digitizer == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    event = CreateEventW(None, True, False, None)
    base = make_base()
    last_frame = None
    deadline = time.monotonic() + args.seconds
    reports = 0
    frames = 0
    active_seen = 0
    max_contacts = 0
    try:
        send_frame(display, base)
        frames += 1
        last_frame = bytes(base)
        while time.monotonic() < deadline:
            remaining_ms = max(1, int((deadline - time.monotonic()) * 1000))
            buffer = ctypes.create_string_buffer(report_len)
            overlapped = OVERLAPPED()
            overlapped.hEvent = event
            n = wintypes.DWORD(0)
            ok = ReadFile(digitizer, buffer, report_len, ctypes.byref(n), ctypes.byref(overlapped))
            if not ok:
                err = ctypes.get_last_error()
                if err != ERROR_IO_PENDING:
                    print(f"ReadFile error {err}", flush=True)
                    break
                if WaitForSingleObject(event, remaining_ms) != WAIT_OBJECT_0:
                    CancelIoEx(digitizer, ctypes.byref(overlapped))
                    GetOverlappedResult(digitizer, ctypes.byref(overlapped), ctypes.byref(n), True)
                    break
                if not GetOverlappedResult(digitizer, ctypes.byref(overlapped), ctypes.byref(n), False):
                    break
            raw = bytes(buffer[:n.value])
            reports += 1
            report = Report()
            cbuf = ctypes.create_string_buffer(raw, len(raw))
            rc = LIB.T1ParseTouchInput(cbuf, len(raw), ctypes.byref(report))
            frame = bytearray(base)
            if rc == 0:
                active = 0
                for i in range(10):
                    c = report.contacts[i]
                    if not (c.tip or c.in_range):
                        continue
                    sx = ctypes.c_double()
                    sy = ctypes.c_double()
                    if LIB.T1ScaleTouchContact(ctypes.byref(c), WIDTH, HEIGHT,
                                               ctypes.byref(sx), ctypes.byref(sy)) != 0:
                        continue
                    color = PALETTE[active % len(PALETTE)]
                    draw_contact(frame, int(round(sx.value)), int(round(sy.value)), color)
                    active += 1
                max_contacts = max(max_contacts, active)
                if active:
                    active_seen += 1
            frame_bytes = bytes(frame)
            if frame_bytes != last_frame:
                send_frame(display, frame)
                last_frame = frame_bytes
                frames += 1
    finally:
        CloseHandle(event)
        CloseHandle(digitizer)
        CloseHandle(display)
    print(f"done reports={reports} active_reports={active_seen} max_contacts={max_contacts} frames={frames}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())