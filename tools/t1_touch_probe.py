#!/usr/bin/env python3
r"""Read T1 Touch Bar digitizer HID input reports and parse them with T1Touch.c.

Requires MI_02 (USB\VID_05AC&PID_8600&MI_02) to be running on the inbox HID
stack (AppleDFR lower filter removed) so the 53-byte digitizer collection is
present. Read-only: opens the HID collection for input reports only.

Usage: python t1_touch_probe.py [--seconds 10] [--count 50]
Prints one line per input report with parsed contact slots.
"""
import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent.parent
LIB = ctypes.CDLL(str(ROOT / "prototype" / "t1-protocol" / "build" / "T1Protocol.dll"))

HID_GUID = uuid.UUID("4D1E55B2-F16F-11CF-88CB-001111000030")
DIGCF_PRESENT = 0x02
DIGCF_DEVICEINTERFACE = 0x10
ERROR_NO_MORE_ITEMS = 259
ERROR_IO_PENDING = 997
WAIT_OBJECT_0 = 0
GENERIC_READ = 0x80000000
FILE_SHARE_READ_WRITE = 0x3
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
IOCTL_HID_GET_REPORT_DESCRIPTOR = 0x000B0000


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("InterfaceClassGuid", GUID),
                ("Flags", wintypes.DWORD), ("Reserved", ctypes.c_void_p)]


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


def bind(lib, name, restype, *argtypes):
    fn = getattr(lib, name)
    fn.restype = restype
    fn.argtypes = list(argtypes)
    return fn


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
CreateFileW = bind(kernel32, "CreateFileW", wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD,
                   wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p)
ReadFile = bind(kernel32, "ReadFile", wintypes.BOOL, wintypes.HANDLE, ctypes.c_void_p,
                wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(OVERLAPPED))
GetOverlappedResult = bind(kernel32, "GetOverlappedResult", wintypes.BOOL, wintypes.HANDLE,
                           ctypes.POINTER(OVERLAPPED), ctypes.POINTER(wintypes.DWORD), wintypes.BOOL)
CancelIoEx = bind(kernel32, "CancelIoEx", wintypes.BOOL, wintypes.HANDLE, ctypes.POINTER(OVERLAPPED))
CreateEventW = bind(kernel32, "CreateEventW", wintypes.HANDLE, ctypes.c_void_p,
                    wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
WaitForSingleObject = bind(kernel32, "WaitForSingleObject", wintypes.DWORD, wintypes.HANDLE, wintypes.DWORD)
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


def get_interfaces():
    guid = GUID.from_buffer_copy(HID_GUID.bytes_le)
    handles = SetupDiGetClassDevsW(ctypes.byref(guid), None, None,
                                   DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if handles == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        index = 0
        while True:
            data = SP_DEVICE_INTERFACE_DATA()
            data.cbSize = ctypes.sizeof(data)
            if not SetupDiEnumDeviceInterfaces(handles, None, ctypes.byref(guid), index,
                                               ctypes.byref(data)):
                if ctypes.get_last_error() == ERROR_NO_MORE_ITEMS:
                    break
                raise ctypes.WinError(ctypes.get_last_error())
            size = wintypes.DWORD()
            SetupDiGetDeviceInterfaceDetailW(handles, ctypes.byref(data), None, 0,
                                             ctypes.byref(size), None)
            if size.value:
                buffer = ctypes.create_string_buffer(size.value)
                ctypes.c_uint32.from_buffer(buffer).value = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
                if SetupDiGetDeviceInterfaceDetailW(handles, ctypes.byref(data), buffer,
                                                     size.value, None, None):
                    yield ctypes.wstring_at(ctypes.addressof(buffer) + 4)
            index += 1
    finally:
        SetupDiDestroyDeviceInfoList(handles)


def describe(path):
    handle = CreateFileW(path, 0, 7, None, OPEN_EXISTING, 0, None)
    if handle == INVALID_HANDLE_VALUE:
        return None
    try:
        attrs = HIDD_ATTRIBUTES()
        attrs.Size = ctypes.sizeof(attrs)
        if not HidD_GetAttributes(handle, ctypes.byref(attrs)):
            return None
        info = {"path": path, "vid": attrs.VendorID, "pid": attrs.ProductID,
                "usage_page": None, "usage": None, "input_len": None}
        preparsed = ctypes.c_void_p()
        if HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
            try:
                caps = HIDP_CAPS()
                if HidP_GetCaps(preparsed, ctypes.byref(caps)) >= 0:
                    info.update({"usage_page": caps.UsagePage, "usage": caps.Usage,
                                 "input_len": caps.InputReportByteLength})
            finally:
                HidD_FreePreparsedData(preparsed)
        return info
    finally:
        CloseHandle(handle)


def format_report(raw):
    report = Report()
    buf = ctypes.create_string_buffer(raw, len(raw))
    rc = LIB.T1ParseTouchInput(buf, len(raw), ctypes.byref(report))
    if rc != 0:
        return f"parse_err={rc} raw={raw.hex()}"
    parts = []
    for i in range(10):
        c = report.contacts[i]
        if c.tip or c.in_range:
            sx = ctypes.c_double()
            sy = ctypes.c_double()
            scale_rc = LIB.T1ScaleTouchContact(ctypes.byref(c), 2170, 60,
                                               ctypes.byref(sx), ctypes.byref(sy))
            parts.append(f"id={c.id} tip={c.tip} in={c.in_range} raw=({c.x},{c.y}) "
                         f"px=({sx.value:.1f},{sy.value:.1f}) scale_rc={scale_rc}")
    return f"report_id=0x{raw[0]:02x} count={report.count} active=" + "; ".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    target = None
    for path in get_interfaces():
        info = describe(path)
        if info is None:
            continue
        if info["vid"] == 0x05AC and info["pid"] == 0x8600 and info["usage_page"] == 0x000D:
            target = info
            print("digitizer:", info["path"], "usage=0x%04x/0x%04x input_len=%s" %
                  (info["usage"], info["usage_page"], info["input_len"]), flush=True)
            break
    if target is None:
        print("no T1 digitizer HID collection found")
        return 1

    report_len = target["input_len"] or 53
    handle = CreateFileW(target["path"], GENERIC_READ, FILE_SHARE_READ_WRITE, None,
                         OPEN_EXISTING, FILE_FLAG_OVERLAPPED, None)
    if handle == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    event = CreateEventW(None, True, False, None)
    deadline = time.monotonic() + args.seconds
    seen = 0
    errors = 0
    try:
        while seen < args.count and time.monotonic() < deadline:
            remaining_ms = max(1, int((deadline - time.monotonic()) * 1000))
            buffer = ctypes.create_string_buffer(report_len)
            overlapped = OVERLAPPED()
            overlapped.hEvent = event
            n = wintypes.DWORD(0)
            ok = ReadFile(handle, buffer, report_len, ctypes.byref(n), ctypes.byref(overlapped))
            if not ok:
                err = ctypes.get_last_error()
                if err != ERROR_IO_PENDING:
                    print(f"ReadFile error {err}", flush=True)
                    errors += 1
                    break
                wait = WaitForSingleObject(event, remaining_ms)
                if wait != WAIT_OBJECT_0:
                    CancelIoEx(handle, ctypes.byref(overlapped))
                    GetOverlappedResult(handle, ctypes.byref(overlapped), ctypes.byref(n), True)
                    break
                if not GetOverlappedResult(handle, ctypes.byref(overlapped), ctypes.byref(n), False):
                    err = ctypes.get_last_error()
                    print(f"GetOverlappedResult error {err}", flush=True)
                    errors += 1
                    break
            raw = bytes(buffer[:n.value])
            seen += 1
            print(f"{time.strftime('%H:%M:%S')}.{int(time.time()*1000)%1000:03d} len={len(raw)} "
                  + format_report(raw), flush=True)
    finally:
        CloseHandle(event)
        CloseHandle(handle)
    print(f"done reports={seen} errors={errors}", flush=True)
    return 0 if seen else 2


if __name__ == "__main__":
    raise SystemExit(main())