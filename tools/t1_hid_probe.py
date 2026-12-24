#!/usr/bin/env python3
"""Read-only Windows HID discovery for Apple T1 research.

Only opens HID collections for metadata queries and report-descriptor reads.
It never writes reports, changes driver bindings, or selects USB configurations.
"""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import sys
import uuid


HID_GUID = uuid.UUID("4D1E55B2-F16F-11CF-88CB-001111000030")
DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010
ERROR_INSUFFICIENT_BUFFER = 122
ERROR_NO_MORE_ITEMS = 259
IOCTL_HID_GET_REPORT_DESCRIPTOR = 0x000B0000
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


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


setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
hid = ctypes.WinDLL("hid", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def bind(lib, name, restype, *argtypes):
    function = getattr(lib, name)
    function.restype = restype
    function.argtypes = list(argtypes)
    return function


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
                error = ctypes.get_last_error()
                if error == ERROR_NO_MORE_ITEMS:
                    break
                raise ctypes.WinError(error)
            size = wintypes.DWORD()
            SetupDiGetDeviceInterfaceDetailW(handles, ctypes.byref(data), None, 0,
                                             ctypes.byref(size), None)
            if size.value == 0:
                raise ctypes.WinError(ctypes.get_last_error())
            buffer = ctypes.create_string_buffer(size.value)
            # cbSize is padded to 8 on x64 and 6 on x86. DevicePath itself is at offset 4.
            pointer_size = ctypes.sizeof(ctypes.c_void_p)
            ctypes.c_uint32.from_buffer(buffer).value = 8 if pointer_size == 8 else 6
            if not SetupDiGetDeviceInterfaceDetailW(handles, ctypes.byref(data), buffer,
                                                     size.value, None, None):
                raise ctypes.WinError(ctypes.get_last_error())
            yield ctypes.wstring_at(ctypes.addressof(buffer) + 4)
            index += 1
    finally:
        SetupDiDestroyDeviceInfoList(handles)


def query(path):
    handle = CreateFileW(path, 0, 7, None, 3, 0, None)
    if handle == INVALID_HANDLE_VALUE:
        handle = CreateFileW(path, 0x80000000, 7, None, 3, 0, None)
    if handle == INVALID_HANDLE_VALUE:
        return None
    try:
        attrs = HIDD_ATTRIBUTES()
        attrs.Size = ctypes.sizeof(attrs)
        if not HidD_GetAttributes(handle, ctypes.byref(attrs)):
            return None
        result = {"vendor_id": f"0x{attrs.VendorID:04x}", "product_id": f"0x{attrs.ProductID:04x}",
                  "version": f"0x{attrs.VersionNumber:04x}"}
        preparsed = ctypes.c_void_p()
        if HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
            try:
                caps = HIDP_CAPS()
                status = HidP_GetCaps(preparsed, ctypes.byref(caps))
                if status >= 0:
                    result.update({
                        "usage_page": f"0x{caps.UsagePage:04x}", "usage": f"0x{caps.Usage:04x}",
                        "input_report_bytes": caps.InputReportByteLength,
                        "output_report_bytes": caps.OutputReportByteLength,
                        "feature_report_bytes": caps.FeatureReportByteLength,
                        "input_value_caps": caps.NumberInputValueCaps,
                        "input_button_caps": caps.NumberInputButtonCaps,
                        "link_collections": caps.NumberLinkCollectionNodes,
                    })
            finally:
                HidD_FreePreparsedData(preparsed)
        buffer = ctypes.create_string_buffer(16384)
        returned = wintypes.DWORD()
        if DeviceIoControl(handle, IOCTL_HID_GET_REPORT_DESCRIPTOR, None, 0, buffer,
                           len(buffer), ctypes.byref(returned), None):
            desc = buffer.raw[:returned.value]
            result["report_descriptor_bytes"] = len(desc)
            result["report_descriptor_sha256"] = hashlib.sha256(desc).hexdigest()
        else:
            result["report_descriptor_error"] = ctypes.get_last_error()
        return result
    finally:
        CloseHandle(handle)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="include non-Apple HID collections")
    parser.add_argument("--output", help="write JSON here instead of stdout")
    args = parser.parse_args()
    devices = []
    for path in get_interfaces():
        item = query(path)
        if item is None:
            continue
        if not args.all and item["vendor_id"] != "0x05ac":
            continue
        devices.append(item)
    devices.sort(key=lambda item: (item["product_id"], item.get("usage_page", ""),
                                   item.get("usage", ""), item.get("report_descriptor_bytes", 0)))
    payload = {"scope": "Windows HID collections (present, read-only metadata)",
               "apple_collections_found": len(devices), "collections": devices}
    text = json.dumps(payload, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as stream:
            stream.write(text + "\n")
    else:
        print(text)


if __name__ == "__main__":
    main()
