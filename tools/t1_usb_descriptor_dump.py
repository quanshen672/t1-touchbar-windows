#!/usr/bin/env python3
"""Read-only USB descriptor dump for the Apple T1 (05ac:8600) via the Windows
USB hub IOCTLs (USB_GET_NODE_CONNECTION_INFORMATION_EX and
USB_GET_DESCRIPTOR_FROM_NODE_CONNECTION).

Never writes a descriptor, sets a configuration, or resets the device.
Output: every configuration descriptor's interfaces (class/subclass/protocol,
endpoints), so the T1 display/AV interface can be located without guessing.
"""
import argparse
import ctypes
from ctypes import wintypes
import json
import struct

USB_GET_NODE_CONNECTION_INFORMATION_EX = 0x220448
USB_GET_DESCRIPTOR_FROM_NODE_CONNECTION = 0x220410
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
FILE_SHARE_WRITE = 2

USB_DEVICE_DESCRIPTOR_SIZE = 18
USB_CONFIGURATION_DESCRIPTOR_SIZE = 9
USB_INTERFACE_DESCRIPTOR_SIZE = 9
USB_ENDPOINT_DESCRIPTOR_SIZE = 7


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class USB_DEVICE_DESCRIPTOR(ctypes.Structure):
    _fields_ = [("bLength", ctypes.c_ubyte), ("bDescriptorType", ctypes.c_ubyte),
                ("bcdUSB", ctypes.c_ushort), ("bDeviceClass", ctypes.c_ubyte),
                ("bDeviceSubClass", ctypes.c_ubyte), ("bDeviceProtocol", ctypes.c_ubyte),
                ("bMaxPacketSize0", ctypes.c_ubyte), ("idVendor", ctypes.c_ushort),
                ("idProduct", ctypes.c_ushort), ("bcdDevice", ctypes.c_ushort),
                ("iManufacturer", ctypes.c_ubyte), ("iProduct", ctypes.c_ubyte),
                ("iSerialNumber", ctypes.c_ubyte), ("bNumConfigurations", ctypes.c_ubyte)]


class USB_NODE_CONNECTION_INFORMATION_EX(ctypes.Structure):
    class _PIPE(ctypes.Structure):
        _fields_ = [("EndpointDescriptor", ctypes.c_ubyte * 7), ("u", ctypes.c_ubyte * 8)]
    _fields_ = [("ConnectionIndex", wintypes.ULONG),
                ("DeviceDescriptor", USB_DEVICE_DESCRIPTOR),
                ("CurrentConfigurationValue", ctypes.c_ubyte),
                ("Speed", ctypes.c_ubyte), ("DeviceIsHub", ctypes.c_ubyte),
                ("DeviceAddress", ctypes.c_ushort),
                ("NumberOfOpenPipes", ctypes.c_ulong),
                ("ConnectionStatus", ctypes.c_ulong),
                ("PipeList", _PIPE * 30)]


class USB_DEVICE_DESCRIPTOR_TYPE:
    DEVICE = 0x01
    CONFIGURATION = 0x02
    STRING = 0x03
    INTERFACE = 0x04
    ENDPOINT = 0x05


setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

SetupDiGetClassDevsW = setupapi.SetupDiGetClassDevsW
SetupDiGetClassDevsW.restype = ctypes.c_void_p
SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
SetupDiEnumDeviceInterfaces = setupapi.SetupDiEnumDeviceInterfaces
SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p]
SetupDiGetDeviceInterfaceDetailW = setupapi.SetupDiGetDeviceInterfaceDetailW
SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
SetupDiDestroyDeviceInfoList = setupapi.SetupDiDestroyDeviceInfoList
SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL
SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
CreateFileW = kernel32.CreateFileW
CreateFileW.restype = wintypes.HANDLE
CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
DeviceIoControl = kernel32.DeviceIoControl
DeviceIoControl.restype = wintypes.BOOL
DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
CloseHandle = kernel32.CloseHandle
CloseHandle.restype = wintypes.BOOL
CloseHandle.argtypes = [wintypes.HANDLE]


def get_hub_paths():
    # {f18a0e88-c30c-11d0-8815-00a0c906bed8} = GUID_DEVINTERFACE_USB_HUB
    guid = GUID.from_buffer_copy(
        bytes.fromhex("880e8af10cc3d011881500a0c906bed8"))

    class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("InterfaceClassGuid", GUID),
                    ("Flags", wintypes.DWORD), ("Reserved", ctypes.c_void_p)]

    handles = SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x12)  # present|deviceinterface
    if handles == INVALID_HANDLE_VALUE:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        index = 0
        while True:
            data = SP_DEVICE_INTERFACE_DATA()
            data.cbSize = ctypes.sizeof(data)
            ok = SetupDiEnumDeviceInterfaces(handles, None, ctypes.byref(guid), index,
                                             ctypes.byref(data))
            if not ok:
                break
            size = wintypes.DWORD()
            SetupDiGetDeviceInterfaceDetailW(handles, ctypes.byref(data), None, 0,
                                             ctypes.byref(size), None)
            buf = ctypes.create_string_buffer(size.value)
            ctypes.c_uint32.from_buffer(buf).value = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if SetupDiGetDeviceInterfaceDetailW(handles, ctypes.byref(data), buf, size.value, None, None):
                yield ctypes.wstring_at(ctypes.addressof(buf) + 4)
            index += 1
    finally:
        SetupDiDestroyDeviceInfoList(handles)


def ioctl(handle, code, inp, inpsize, out, outsize):
    returned = wintypes.DWORD()
    ok = DeviceIoControl(handle, code, inp, inpsize, out, outsize, ctypes.byref(returned), None)
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    return returned.value


def get_descriptor(handle, connection_index, descriptor_type, descriptor_index=0, length=255, language=0x0409):
    # struct _USB_DESCRIPTOR_REQUEST { ULONG ConnectionIndex; struct {UCHAR bmRequest; UCHAR bRequest; USHORT wValue; USHORT wIndex; } SetupPacket; }
    for w_index in (language, 0):
        req = ctypes.create_string_buffer(12)
        ctypes.c_ulong.from_buffer(req, 0).value = connection_index
        ctypes.c_ubyte.from_buffer(req, 4).value = 0x80            # bmRequestType: device-to-host, standard, device
        ctypes.c_ubyte.from_buffer(req, 5).value = 0x06            # bRequest: GET_DESCRIPTOR
        ctypes.c_ushort.from_buffer(req, 6).value = (descriptor_type << 8) | descriptor_index
        ctypes.c_ushort.from_buffer(req, 8).value = w_index
        buf = ctypes.create_string_buffer(12 + length)
        ctypes.memmove(buf, req, 12)
        try:
            returned = ioctl(handle, USB_GET_DESCRIPTOR_FROM_NODE_CONNECTION, buf, 12 + length, buf, 12 + length)
        except OSError:
            if w_index == language:
                continue
            raise
        return buf.raw[12:returned]


def parse_config(blob):
    if len(blob) < USB_CONFIGURATION_DESCRIPTOR_SIZE:
        return None
    total = struct.unpack_from("<H", blob, 2)[0]
    interfaces = []
    i = USB_CONFIGURATION_DESCRIPTOR_SIZE
    current = None
    while i + 2 <= len(blob):
        dlen, dtype = blob[i], blob[i + 1]
        if dlen == 0:
            break
        if dtype == 0x04 and dlen >= 9:  # interface
            current = {
                "number": blob[i + 2], "alt": blob[i + 3],
                "class": blob[i + 5], "subclass": blob[i + 6], "protocol": blob[i + 7],
                "endpoints": [],
            }
            interfaces.append(current)
        elif dtype == 0x05 and dlen >= 7 and current is not None:  # endpoint
            addr = blob[i + 2]
            current["endpoints"].append({
                "address": "0x%02x" % addr,
                "direction": "IN" if addr & 0x80 else "OUT",
                "number": addr & 0x0F,
                "transfer": {0: "control", 1: "isoch", 2: "bulk", 3: "interrupt"}[(blob[i + 3]) & 3],
                "max_packet": struct.unpack_from("<H", blob, i + 4)[0],
            })
        i += dlen
    return {"wTotalLength": total, "interfaces": interfaces}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="write JSON here instead of stdout")
    args = parser.parse_args()

    found = []
    for path in get_hub_paths():
        handle = CreateFileW(path, GENERIC_WRITE, FILE_SHARE_WRITE, None, OPEN_EXISTING, 0, None)
        if handle == INVALID_HANDLE_VALUE:
            continue
        try:
            for index in range(1, 64):
                try:
                    info = USB_NODE_CONNECTION_INFORMATION_EX()
                    info.ConnectionIndex = index
                    ioctl(handle, USB_GET_NODE_CONNECTION_INFORMATION_EX, ctypes.byref(info),
                          ctypes.sizeof(info), ctypes.byref(info), ctypes.sizeof(info))
                except OSError:
                    continue
                desc = info.DeviceDescriptor
                if desc.idVendor != 0x05AC or desc.idProduct != 0x8600:
                    continue
                entry = {
                    "hub": path, "port": index,
                    "current_configuration_value": info.CurrentConfigurationValue,
                    "speed": info.Speed, "device_address": info.DeviceAddress,
                    "b_num_configurations": desc.bNumConfigurations,
                    "bcd_device": "0x%04x" % desc.bcdDevice,
                    "configurations": [],
                }
                for cfg_index in range(desc.bNumConfigurations):
                    # Some device/stack combinations only answer GET_DESCRIPTOR(CONFIG) for
                    # the currently selected configuration; others need wIndex=0. Try
                    # wIndex=language then 0 and note failures instead of aborting.
                    head = None
                    for w_index in (0x0409, 0):
                        try:
                            head = get_descriptor(handle, index, USB_DEVICE_DESCRIPTOR_TYPE.CONFIGURATION, cfg_index, 9, w_index)
                            break
                        except OSError as error:
                            entry.setdefault("config_errors", []).append(
                                {"index": cfg_index, "w_index": w_index, "winerror": error.winerror})
                    if not head or len(head) < 9:
                        continue
                    total = struct.unpack_from("<H", head, 2)[0]
                    full = head
                    if total > len(head):
                        try:
                            full = get_descriptor(handle, index, USB_DEVICE_DESCRIPTOR_TYPE.CONFIGURATION,
                                                 cfg_index, total, 0)
                        except OSError as error:
                            entry.setdefault("config_errors", []).append(
                                {"index": cfg_index, "winerror": error.winerror, "stage": "full"})
                            continue
                    parsed = parse_config(full)
                    if parsed:
                        parsed["b_configuration_value"] = head[5]
                        parsed["index"] = cfg_index
                        entry["configurations"].append(parsed)
                found.append(entry)
        finally:
            CloseHandle(handle)

    payload = {"scope": "USB descriptors via hub IOCTLs (read-only)", "t1_devices": found}
    text = json.dumps(payload, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as stream:
            stream.write(text + "\n")
    else:
        print(text)


if __name__ == "__main__":
    main()
