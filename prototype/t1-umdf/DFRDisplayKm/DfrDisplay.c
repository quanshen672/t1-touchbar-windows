#include <Driver.h>
#include "DfrDisplay.tmh"

NTSTATUS
DFRDisplayClear(_In_ WDFDEVICE Device)
{
    PDEVICE_CONTEXT Context = DeviceGetContext(Device);
    if (!Context->DeviceReady) {
        return STATUS_DEVICE_NOT_READY;
    }
    size_t Length = (size_t)Context->Width * Context->Height *
        DFR_FRAMEBUFFER_PIXEL_BYTES;
    WDF_OBJECT_ATTRIBUTES Attributes;
    WDF_OBJECT_ATTRIBUTES_INIT(&Attributes);
    Attributes.ParentObject = Device;
    WDFMEMORY Memory;
    PVOID Pixels;
    NTSTATUS Status = WdfMemoryCreate(&Attributes, PagedPool, POOL_TAG,
        Length, &Memory, &Pixels);
    if (!NT_SUCCESS(Status)) {
        return Status;
    }
    RtlZeroMemory(Pixels, Length);
    Status = DFRDisplayTransferFrameBuffer(Device, 0, 0,
        Context->Width, Context->Height, Pixels, Length);
    WdfObjectDelete(Memory);
    return Status;
}

NTSTATUS
DFRDisplayTransferFrameBuffer(
    _In_ WDFDEVICE Device,
    _In_ UINT16 BeginPosX,
    _In_ UINT16 BeginPosY,
    _In_ UINT16 Width,
    _In_ UINT16 Height,
    _In_ PVOID FrameBuffer,
    _In_ size_t FrameBufferLength)
{
    PDEVICE_CONTEXT Context = DeviceGetContext(Device);
    if (!Context->DeviceReady) {
        return STATUS_DEVICE_NOT_READY;
    }
    size_t RequestSize = T1FrameRequestSize(FrameBufferLength);
    if (!RequestSize) {
        return STATUS_INVALID_BUFFER_SIZE;
    }
    WDF_OBJECT_ATTRIBUTES Attributes;
    WDF_OBJECT_ATTRIBUTES_INIT(&Attributes);
    Attributes.ParentObject = Device;
    WDFMEMORY Memory;
    PVOID Buffer;
    NTSTATUS Status = WdfMemoryCreate(&Attributes, PagedPool, POOL_TAG,
        RequestSize, &Memory, &Buffer);
    if (!NT_SUCCESS(Status)) {
        return Status;
    }
    // The sequential default queue serializes the whole write/ack transaction.
    // T1DisplaySendFrame builds the 60-byte frame header, pixels, 80-byte
    // footer, performs one bulk write and accepts one 40-byte UDCL among at
    // most eight responses (T1 timestamps are not compared).
    int Result = T1DisplaySendFrame(&Context->Display, Buffer, RequestSize,
        BeginPosX, BeginPosY, Width, Height, FrameBuffer, FrameBufferLength);
    switch (Result) {
    case T1_OK:
        Status = STATUS_SUCCESS;
        break;
    case T1_ERR_NOT_READY:
        Status = STATUS_DEVICE_NOT_READY;
        break;
    case T1_ERR_ARGUMENT:
        Status = STATUS_INVALID_PARAMETER;
        break;
    case T1_ERR_BUFFER:
        Status = STATUS_INVALID_BUFFER_SIZE;
        break;
    case T1_ERR_BAD_RESPONSE:
        Status = STATUS_DEVICE_DATA_ERROR;
        break;
    default:
        Status = STATUS_IO_DEVICE_ERROR;
        break;
    }
    WdfObjectDelete(Memory);
    return Status;
}

NTSTATUS
DFRDisplayHandleUsermodeBufferTransfer(
    _In_ WDFDEVICE Device,
    _In_ WDFREQUEST Request,
    _In_ size_t InputBufferLength,
    _Out_ BOOLEAN *RequestPending)
{
    *RequestPending = FALSE;
    PDEVICE_CONTEXT Context = DeviceGetContext(Device);
    if (!Context->DeviceReady) {
        return STATUS_DEVICE_NOT_READY;
    }
    if (InputBufferLength < sizeof(DFR_HOSTIO_UPDATE_FRAMEBUFFER_HEADER)) {
        return STATUS_BUFFER_TOO_SMALL;
    }
    PVOID Buffer;
    size_t BufferSize;
    NTSTATUS Status = WdfRequestRetrieveInputBuffer(Request,
        sizeof(DFR_HOSTIO_UPDATE_FRAMEBUFFER_HEADER), &Buffer, &BufferSize);
    if (!NT_SUCCESS(Status)) {
        return Status;
    }
    // Copy the packed header before inspecting fields.
    DFR_HOSTIO_UPDATE_FRAMEBUFFER_HEADER Header;
    RtlCopyMemory(&Header, Buffer, sizeof(Header));
    if (!Header.Width || !Header.Height ||
        Header.BeginX >= Context->Width || Header.BeginY >= Context->Height ||
        (UINT32)Header.BeginX + Header.Width > Context->Width ||
        (UINT32)Header.BeginY + Header.Height > Context->Height ||
        Header.FrameBufferPixelFormat != Context->FrameBufferPixelFormat) {
        return STATUS_INVALID_PARAMETER;
    }
    if (Header.RequireVertFlip) {
        return STATUS_NOT_IMPLEMENTED;
    }
    size_t PixelBytes = (size_t)Header.Width * Header.Height *
        DFR_FRAMEBUFFER_PIXEL_BYTES;
    if (PixelBytes > InputBufferLength - sizeof(Header) ||
        PixelBytes > BufferSize - sizeof(Header)) {
        return STATUS_INVALID_BUFFER_SIZE;
    }
    return DFRDisplayTransferFrameBuffer(Device, Header.BeginX, Header.BeginY,
        Header.Width, Header.Height, (PUCHAR)Buffer + sizeof(Header), PixelBytes);
}
