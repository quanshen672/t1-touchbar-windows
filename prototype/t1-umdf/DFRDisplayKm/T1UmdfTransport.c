/*
 * T1 UMDF transport adapter.
 *
 * Binds the three synchronous callbacks expected by T1Display.c to the
 * existing WDF bulk-pipe helpers in DfrTransport.c:
 *   reset_endpoints -> clear halt on Bulk OUT 0x02 then Bulk IN 0x85
 *   write           -> synchronous bulk OUT, short writes fail
 *   read            -> synchronous bulk IN into the caller's 65-byte buffer
 *
 * NOTE: built by prototype/t1-umdf/build-t1-umdf.cmd (MSVC + WDK tracewpp/rc),
 * but never signed, installed or run against a real T1 yet. See
 * prototype/t1-umdf/README.md.
 */
#include <Driver.h>
#include "T1UmdfTransport.tmh"

static int
T1UmdfResetEndpoints(
    void *TransportContext
    )
{
    PDEVICE_CONTEXT Context = (PDEVICE_CONTEXT)TransportContext;
    WDF_REQUEST_SEND_OPTIONS Options;
    NTSTATUS Status;

    WDF_REQUEST_SEND_OPTIONS_INIT(&Options, WDF_REQUEST_SEND_OPTION_TIMEOUT);
    WDF_REQUEST_SEND_OPTIONS_SET_TIMEOUT(&Options,
        WDF_REL_TIMEOUT_IN_MS(DFR_USB_TIMEOUT_MS));

    Status = WdfUsbTargetPipeResetSynchronously(Context->BulkPipeOut, NULL, &Options);
    if (!NT_SUCCESS(Status)) {
        TraceEvents(TRACE_LEVEL_ERROR, TRACE_DRIVER,
            "%!FUNC! reset bulk OUT failed %!STATUS!", Status);
        return 1;
    }

    Status = WdfUsbTargetPipeResetSynchronously(Context->BulkPipeIn, NULL, &Options);
    if (!NT_SUCCESS(Status)) {
        TraceEvents(TRACE_LEVEL_ERROR, TRACE_DRIVER,
            "%!FUNC! reset bulk IN failed %!STATUS!", Status);
        return 1;
    }

    return 0;
}

static int
T1UmdfWrite(
    void *TransportContext,
    const void *Buffer,
    T1_U32 Length
    )
{
    PDEVICE_CONTEXT Context = (PDEVICE_CONTEXT)TransportContext;
    NTSTATUS Status;

    // DFRDisplaySendBufferSynchronously rejects NULL/0 and short writes.
    Status = DFRDisplaySendBufferSynchronously(Context, (PVOID)Buffer, (ULONG)Length);
    return NT_SUCCESS(Status) ? 0 : 1;
}

static int
T1UmdfRead(
    void *TransportContext,
    void *Buffer,
    T1_U32 Capacity,
    T1_U32 TimeoutMs,
    T1_U32 *Actual
    )
{
    PDEVICE_CONTEXT Context = (PDEVICE_CONTEXT)TransportContext;
    ULONG BytesTransferred = 0;
    NTSTATUS Status;

    // T1Display.c always passes T1_IO_TIMEOUT_MS (1000), the same value as
    // DFR_USB_TIMEOUT_MS used by DFRDisplayGetBufferSynchronously.
    UNREFERENCED_PARAMETER(TimeoutMs);

    Status = DFRDisplayGetBufferSynchronously(Context, Buffer, (ULONG)Capacity,
        &BytesTransferred);
    if (!NT_SUCCESS(Status)) {
        return 1;
    }
    if (Actual) {
        *Actual = (T1_U32)BytesTransferred;
    }
    return 0;
}

/*
 * The read callback must never report more bytes than the caller offered:
 * T1Display.c treats actual > capacity as an I/O error, so a WDF stack that
 * over-reports would turn every read into T1_ERR_IO instead of a retryable
 * short reply. Clamp defensively and keep the transfer bounded.
 */
static void
T1UmdfClampRead(
    T1_U32 Capacity,
    T1_U32 *Actual
    )
{
    if (Actual && *Actual > Capacity) {
        *Actual = Capacity;
    }
}

static int
T1UmdfReadClamped(
    void *TransportContext,
    void *Buffer,
    T1_U32 Capacity,
    T1_U32 TimeoutMs,
    T1_U32 *Actual
    )
{
    int Result = T1UmdfRead(TransportContext, Buffer, Capacity, TimeoutMs, Actual);
    if (Result == 0 && Actual) {
        T1UmdfClampRead(Capacity, Actual);
    }
    return Result;
}

/*
 * Park uses a HID SET_REPORT class request addressed to interface 6
 * (the HID interface in configuration 2): bmRequestType 0x21, bRequest 0x09,
 * wValue 0x0303, wIndex 6, 15-byte report. Other request layouts are refused.
 */
static int
T1UmdfControl(
    void *TransportContext,
    T1_U8 RequestType,
    T1_U8 Request,
    T1_U16 Value,
    T1_U16 Index,
    const void *Buffer,
    T1_U32 Length
    )
{
    PDEVICE_CONTEXT Context = (PDEVICE_CONTEXT)TransportContext;
    WDF_USB_CONTROL_SETUP_PACKET Packet;
    WDF_MEMORY_DESCRIPTOR Memory;
    WDF_REQUEST_SEND_OPTIONS Options;
    NTSTATUS Status;
    ULONG Transferred = 0;

    if (RequestType != 0x21 || !Buffer || !Length) {
        return 1;
    }

    WDF_USB_CONTROL_SETUP_PACKET_INIT_CLASS(
        &Packet, BmRequestHostToDevice, BmRequestToInterface,
        Request, Value, Index);
    WDF_MEMORY_DESCRIPTOR_INIT_BUFFER(&Memory, (PVOID)Buffer, Length);
    WDF_REQUEST_SEND_OPTIONS_INIT(&Options, WDF_REQUEST_SEND_OPTION_TIMEOUT);
    WDF_REQUEST_SEND_OPTIONS_SET_TIMEOUT(&Options,
        WDF_REL_TIMEOUT_IN_MS(DFR_USB_TIMEOUT_MS));

    Status = WdfUsbTargetDeviceSendControlTransferSynchronously(
        Context->UsbDevice, NULL, &Options, &Packet, &Memory, &Transferred);
    if (!NT_SUCCESS(Status) || Transferred != Length) {
        TraceEvents(TRACE_LEVEL_ERROR, TRACE_DRIVER,
            "%!FUNC! control transfer req=%02x type=%02x value=%04x index=%u "
            "len=%u transferred=%u failed %!STATUS!",
            Request, RequestType, Value, Index, Length, Transferred, Status);
        return 1;
    }
    return 0;
}

NTSTATUS
T1UmdfInitializeTransport(
    _In_ PDEVICE_CONTEXT DeviceContext
    )
{
    T1_TRANSPORT Transport;
    int Result;

    Transport.context = DeviceContext;
    Transport.reset_endpoints = T1UmdfResetEndpoints;
    Transport.write = T1UmdfWrite;
    Transport.read = T1UmdfReadClamped;
    Transport.control = T1UmdfControl;

    Result = T1DisplayInitialize(&DeviceContext->Display, &Transport);
    switch (Result) {
    case T1_OK:
        return STATUS_SUCCESS;
    case T1_ERR_NOT_READY:
        return STATUS_DEVICE_NOT_READY;
    case T1_ERR_BAD_RESPONSE:
        return STATUS_DEVICE_DATA_ERROR;
    case T1_ERR_IO:
        return STATUS_IO_DEVICE_ERROR;
    default:
        return STATUS_INVALID_PARAMETER;
    }
}