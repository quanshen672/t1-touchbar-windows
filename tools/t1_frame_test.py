#!/usr/bin/env python3
"""Send a solid-colour test frame to the T1 UMDF display driver via its
GUID_DEVINTERFACE_DFRDisplayKm user-mode interface (IOCTL_DFR_UPDATE_FRAMEBUFFER).

Usage: python t1_frame_test.py [width height [r g b]]
Defaults: 2170x60 white.
"""
import ctypes
import struct
import sys
from ctypes import wintypes

GUID = "{2003cacd-9e7c-477c-ab06-a5a8bbb1a63e}"
FILE_DEVICE_DFR = 0x8086
IOCTL_DFR_UPDATE_FRAMEBUFFER = (FILE_DEVICE_DFR << 16) | (2 << 14) | (0x801 << 2) | 0
PIXEL_FORMAT = 0x52474241  # DFR_FRAMEBUFFER_FORMAT
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class GUIDStructure(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def guid_from_string(s):
    g = GUIDStructure()
    ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(g))
    return g


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUIDStructure),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class SP_DEVICE_INTERFACE_DETAIL_DATA_W(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("DevicePath", wintypes.WCHAR * 1024)]


def find_interfaces():
    DIGCF_PRESENT = 0x02
    DIGCF_DEVICEINTERFACE = 0x10
    guid = guid_from_string(GUID)
    hdev = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    if hdev == INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), "SetupDiGetClassDevsW failed")
    paths = []
    index = 0
    while True:
        iface = SP_DEVICE_INTERFACE_DATA()
        iface.cbSize = ctypes.sizeof(iface)
        if not setupapi.SetupDiEnumDeviceInterfaces(
            hdev, None, ctypes.byref(guid), index, ctypes.byref(iface)
        ):
            break
        detail = SP_DEVICE_INTERFACE_DETAIL_DATA_W()
        detail.cbSize = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
        needed = wintypes.DWORD(0)
        if not setupapi.SetupDiGetDeviceInterfaceDetailW(
            hdev, ctypes.byref(iface), ctypes.byref(detail),
            ctypes.sizeof(detail), ctypes.byref(needed), None
        ):
            raise OSError(ctypes.get_last_error(), "SetupDiGetDeviceInterfaceDetailW failed")
        paths.append(detail.DevicePath)
        index += 1
    kernel32.CloseHandle(hdev) if hasattr(kernel32, "CloseHandle") else None
    return paths


def make_payload(width, height, mode, rgb):
    if mode == "solid":
        return bytes(rgb) * (width * height)
    if mode == "bars":
        # Three equal vertical bars: left = rgb0, middle = rgb1, right = rgb2.
        bar = width // 3
        pixels = bytearray()
        for x in range(width):
            color = rgb if x < bar else (0, 255, 0) if x < bar * 2 else (0, 0, 255)
            pixels += bytes(color) * height
        return bytes(pixels)
    raise ValueError(f"unknown mode {mode}")


def send_frame(path, width, height, mode="solid", rgb=(255, 255, 255)):
    kernel32.CreateFileW.restype = ctypes.c_void_p
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    ]
    handle = kernel32.CreateFileW(
        path, GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING, 0, None
    )
    if handle == INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), "CreateFileW failed")
    pixels = make_payload(width, height, mode, rgb)
    payload = struct.pack("<HHHHII", 0, 0, width, height, PIXEL_FORMAT, 0) + pixels
    buf = ctypes.create_string_buffer(payload, len(payload))
    returned = wintypes.DWORD(0)
    ok = kernel32.DeviceIoControl(
        ctypes.c_void_p(handle), wintypes.DWORD(IOCTL_DFR_UPDATE_FRAMEBUFFER),
        buf, wintypes.DWORD(len(payload)), None, 0,
        ctypes.byref(returned), None,
    )
    err = ctypes.get_last_error()
    kernel32.CloseHandle(ctypes.c_void_p(handle))
    if not ok:
        raise OSError(err, f"DeviceIoControl failed (width={width}, height={height})")
    return True


def main():
    args = sys.argv[1:]
    mode = "solid"
    rgb = (255, 255, 255)
    candidates = []
    if args and args[0] == "bars":
        mode = "bars"
        rgb = (255, 0, 0)  # left bar; middle is (0,255,0), right is (0,0,255)
        candidates = [(2170, 60)]
    elif len(args) >= 2:
        candidates = [(int(args[0]), int(args[1]))]
    else:
        candidates = [(2170, 60), (60, 2170), (60, 60)]
    if len(args) >= 5:
        rgb = tuple(int(v) for v in args[2:5])
    paths = find_interfaces()
    print("interfaces:", paths)
    if not paths:
        print("no DFRDisplayKm interface found")
        return 1
    for w, h in candidates:
        try:
            send_frame(paths[0], w, h, mode, rgb)
            print(f"sent {mode} {w}x{h} rgb={rgb} OK")
            return 0
        except OSError as exc:
            print(f"{w}x{h} failed: {exc}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())