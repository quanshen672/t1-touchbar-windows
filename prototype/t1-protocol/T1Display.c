#include "T1Display.h"

#define T1_IO_TIMEOUT_MS 1000u

static void T1DisplayZero(void *buffer, T1_SIZE length)
{
    T1_U8 *bytes = (T1_U8 *)buffer;
    while (length--) {
        *bytes++ = 0;
    }
}

static void T1DisplayCopy(void *destination, const void *source, T1_SIZE length)
{
    T1_U8 *to = (T1_U8 *)destination;
    const T1_U8 *from = (const T1_U8 *)source;
    while (length--) {
        *to++ = *from++;
    }
}

static int T1TransportWrite(T1_TRANSPORT *transport, const void *buffer, T1_U32 length)
{
    if (!transport->write) {
        return T1_ERR_ARGUMENT;
    }
    return transport->write(transport->context, buffer, length) == 0 ? T1_OK : T1_ERR_IO;
}

static int T1SendKey(T1_DISPLAY_STATE *state, T1_U32 key)
{
    T1_U8 request[T1_GENERIC_REQUEST_BYTES];
    T1BuildGenericRequest(request, key);
    return T1TransportWrite(&state->transport, request, (T1_U32)sizeof(request));
}

/*
 * Always receive into a 65-byte buffer: 65 is the largest T1 reply (GINF), so
 * a stale longer message arriving during the 40-byte UDCL phase is skipped as
 * a retryable reply instead of overflowing the caller's shorter buffer.
 */
static int T1ReadExpected(T1_DISPLAY_STATE *state, void *buffer, T1_U32 length,
                          T1_U32 expected_key)
{
    T1_U8 reply[T1_INFORMATION_BYTES];
    T1_U32 attempt;
    if (!state->transport.read || !buffer || length > (T1_U32)sizeof(reply)) {
        return T1_ERR_ARGUMENT;
    }
    for (attempt = 0; attempt < T1_RESPONSE_READ_ATTEMPTS; ++attempt) {
        T1_U32 actual = 0;
        int result;
        T1DisplayZero(reply, (T1_SIZE)sizeof(reply));
        result = state->transport.read(state->transport.context, reply,
                                       (T1_U32)sizeof(reply), T1_IO_TIMEOUT_MS,
                                       &actual);
        if (result != 0) {
            return T1_ERR_IO;
        }
        if (actual > (T1_U32)sizeof(reply)) {
            return T1_ERR_IO;
        }
        if (!T1ShouldRetryResponse(reply, actual, expected_key)) {
            T1DisplayZero(buffer, length);
            T1DisplayCopy(buffer, reply, length);
            return T1_OK;
        }
    }
    return T1_ERR_BAD_RESPONSE;
}

T1_PROTO_API int T1DisplayInitialize(T1_DISPLAY_STATE *state, const T1_TRANSPORT *transport)
{
    T1_U8 information[T1_INFORMATION_BYTES];
    T1_U32 width = 0;
    T1_U32 height = 0;
    int result;
    if (!state || !transport) {
        return T1_ERR_ARGUMENT;
    }
    T1DisplayZero(state, sizeof(*state));
    state->transport = *transport;
    state->ready = 0;
    if (!transport->write || !transport->read) {
        return T1_ERR_ARGUMENT;
    }
    if (transport->reset_endpoints &&
        transport->reset_endpoints(transport->context) != 0) {
        return T1_ERR_IO;
    }
    result = T1SendKey(state, T1_KEY_GINF);
    if (result != T1_OK) {
        return result;
    }
    result = T1ReadExpected(state, information, T1_INFORMATION_BYTES, T1_KEY_GINF);
    if (result != T1_OK) {
        return result;
    }
    if (!T1ValidateInformation(information, T1_INFORMATION_BYTES, &width, &height)) {
        return T1_ERR_BAD_RESPONSE;
    }
    result = T1SendKey(state, T1_KEY_REDY);
    if (result != T1_OK) {
        return result;
    }
    result = T1SendKey(state, T1_KEY_CLRD);
    if (result != T1_OK) {
        return result;
    }
    state->width = width;
    state->height = height;
    state->next_frame_id = 0;
    state->ready = 1;
    return T1_OK;
}

T1_PROTO_API int T1DisplayShutdown(T1_DISPLAY_STATE *state)
{
    if (!state) {
        return T1_ERR_ARGUMENT;
    }
    state->ready = 0;
    state->next_frame_id = 0;
    return T1_OK;
}

T1_PROTO_API int T1DisplayClear(T1_DISPLAY_STATE *state)
{
    if (!state) {
        return T1_ERR_ARGUMENT;
    }
    if (!state->ready) {
        return T1_ERR_NOT_READY;
    }
    return T1SendKey(state, T1_KEY_CLRD);
}

T1_PROTO_API int T1BuildParkReport(void *buffer, T1_SIZE capacity)
{
    static const T1_U8 report[T1_PARK_REPORT_BYTES] = { 0x03u, 0x01u, 0xf4u, 0x01u };
    if (!buffer || capacity < T1_PARK_REPORT_BYTES) {
        return 0;
    }
    T1DisplayZero(buffer, T1_PARK_REPORT_BYTES);
    T1DisplayCopy(buffer, report, T1_PARK_REPORT_BYTES);
    return 1;
}

T1_PROTO_API int T1DisplayPark(T1_DISPLAY_STATE *state)
{
    T1_U8 report[T1_PARK_REPORT_BYTES];
    T1_U32 attempt;
    int result;
    if (!state) {
        return T1_ERR_ARGUMENT;
    }
    if (!state->ready) {
        return T1_ERR_NOT_READY;
    }
    if (!state->transport.control) {
        return T1_ERR_ARGUMENT;
    }
    if (!T1BuildParkReport(report, (T1_SIZE)sizeof(report))) {
        return T1_ERR_ARGUMENT;
    }
    result = T1DisplayClear(state);
    if (result != T1_OK) {
        return result;
    }
    result = T1DisplayClear(state);
    if (result != T1_OK) {
        return result;
    }
    attempt = state->transport.control(state->transport.context,
        T1_PARK_REQUEST_TYPE, T1_PARK_REQUEST, T1_PARK_VALUE, T1_PARK_INTERFACE,
        report, (T1_U32)sizeof(report)) == 0 ? T1_OK : T1_ERR_IO;
    result = T1DisplayClear(state);
    if (result != T1_OK) {
        return result;
    }
    return attempt;
}

T1_PROTO_API int T1DisplaySendFrame(T1_DISPLAY_STATE *state, void *scratch,
    T1_SIZE scratch_capacity, T1_U16 x, T1_U16 y, T1_U16 width, T1_U16 height,
    const void *pixels, T1_SIZE pixel_bytes)
{
    T1_SIZE size;
    T1_U8 response[T1_UPDATE_RESPONSE_BYTES];
    T1_U64 frame_id;
    int result;
    if (!state || !scratch || !pixels || !width || !height) {
        return T1_ERR_ARGUMENT;
    }
    if (!state->ready) {
        return T1_ERR_NOT_READY;
    }
    if ((T1_U32)x + (T1_U32)width > state->width ||
        (T1_U32)y + (T1_U32)height > state->height) {
        return T1_ERR_ARGUMENT;
    }
    size = T1FrameRequestSize(pixel_bytes);
    if (!size) {
        return T1_ERR_BUFFER;
    }
    if (scratch_capacity < size) {
        return T1_ERR_BUFFER;
    }
    frame_id = state->next_frame_id + 1u;
    if (!T1BuildFrameRequest(scratch, scratch_capacity, frame_id, x, y,
                             width, height, pixels, pixel_bytes)) {
        return T1_ERR_ARGUMENT;
    }
    state->next_frame_id = frame_id;
    result = T1TransportWrite(&state->transport, scratch, (T1_U32)size);
    if (result != T1_OK) {
        return result;
    }
    result = T1ReadExpected(state, response, T1_UPDATE_RESPONSE_BYTES, T1_KEY_UDCL);
    if (result != T1_OK) {
        return result;
    }
    if (!T1ValidateFrameAcknowledgement(response, T1_UPDATE_RESPONSE_BYTES)) {
        return T1_ERR_BAD_RESPONSE;
    }
    return T1_OK;
}
