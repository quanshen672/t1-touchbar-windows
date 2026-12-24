#pragma once

#include "T1Protocol.h"

/*
 * Transport-agnostic T1 display state machine.
 *
 * Callbacks are synchronous and return 0 on success, nonzero on failure.
 * read() sets *actual to the number of bytes received for a successful transfer.
 * No allocation, USB calls, or OS services are used by this module.
 *
 * Every response read offers a 65-byte receive buffer (the largest T1 reply)
 * so a stale longer reply cannot overrun a shorter UDCL buffer on Windows USB
 * stacks; only a matching-key 65-byte GINF (init) or 40-byte UDCL (frame) ends
 * a read phase. A read error or short-write failure is returned immediately.
 */

enum {
    T1_OK = 0,
    T1_ERR_ARGUMENT = -1,
    T1_ERR_NOT_READY = -2,
    T1_ERR_IO = -3,
    T1_ERR_BAD_RESPONSE = -4,
    T1_ERR_BUFFER = -5
};

/*
 * T1 sleep park (t1bridge kernel/appletbdrm-t1/appletbdrm.c appletbdrm_t1_park):
 * clear twice, issue one HID SET_REPORT control transfer to interface 6 with a
 * 15-byte report, then clear once more. The control-transfer fields are
 * bmRequestType=0x21, bRequest=0x09, wValue=0x0303, wIndex=6. Resume re-arms
 * with clear halt on both bulk pipes followed by the normal GINF/REDY/CLRD
 * initialisation and one extra CLRD. These are only report helpers; no park
 * or resume I/O has been sent to a real device.
 */
#define T1_PARK_REPORT_BYTES 15u
#define T1_PARK_INTERFACE 6u
#define T1_PARK_REQUEST_TYPE 0x21u
#define T1_PARK_REQUEST 0x09u
#define T1_PARK_VALUE 0x0303u

typedef int (*T1ResetEndpointsFn)(void *context);
typedef int (*T1WriteFn)(void *context, const void *buffer, T1_U32 length);
typedef int (*T1ReadFn)(void *context, void *buffer, T1_U32 capacity,
                        T1_U32 timeout_ms, T1_U32 *actual);
/*
 * Optional control-transfer callback used only by T1DisplayPark():
 * bmRequestType, bRequest, wValue, wIndex followed by the report buffer.
 * Returns 0 only when the full report was transferred.
 */
typedef int (*T1ControlFn)(void *context, T1_U8 request_type, T1_U8 request,
                           T1_U16 value, T1_U16 index, const void *buffer,
                           T1_U32 length);

typedef struct _T1_TRANSPORT {
    void *context;
    T1ResetEndpointsFn reset_endpoints;
    T1WriteFn write;
    T1ReadFn read;
    T1ControlFn control;
} T1_TRANSPORT;

typedef struct _T1_DISPLAY_STATE {
    T1_TRANSPORT transport;
    T1_U32 width;
    T1_U32 height;
    T1_U64 next_frame_id;
    int ready;
} T1_DISPLAY_STATE;

#ifdef __cplusplus
extern "C" {
#endif

T1_PROTO_API int T1DisplayInitialize(T1_DISPLAY_STATE *state, const T1_TRANSPORT *transport);
T1_PROTO_API int T1DisplayShutdown(T1_DISPLAY_STATE *state);
T1_PROTO_API int T1DisplayClear(T1_DISPLAY_STATE *state);

/*
 * T1 sleep park sequence (matches appletbdrm_t1_park):
 * clear twice, one HID SET_REPORT control transfer (0x21/0x09/0x0303/index 6,
 * 15-byte park report), then clear once more. The final clear is still sent if
 * the control transfer fails; that failure is then returned as T1_ERR_IO.
 * Requires transport->control and a ready state.
 */
T1_PROTO_API int T1DisplayPark(T1_DISPLAY_STATE *state);

/*
 * Writes the 15-byte park report (03 01 f4 01 followed by eleven zero bytes)
 * into buffer. Returns 1 on success, 0 if buffer is NULL or capacity < 15.
 */
T1_PROTO_API int T1BuildParkReport(void *buffer, T1_SIZE capacity);

/*
 * scratch must hold T1FrameRequestSize(width * height * 3) bytes.
 * The rectangle must lie inside the geometry reported by GINF
 * (x + width <= state->width and y + height <= state->height).
 * This function issues one bulk write, then accepts a 40-byte UDCL among at
 * most eight successful reads. T1 acknowledgements are not timestamp-matched.
 * A rejected call does not consume a frame ID or write to the transport.
 */
T1_PROTO_API int T1DisplaySendFrame(T1_DISPLAY_STATE *state, void *scratch,
    T1_SIZE scratch_capacity, T1_U16 x, T1_U16 y, T1_U16 width, T1_U16 height,
    const void *pixels, T1_SIZE pixel_bytes);

#ifdef __cplusplus
}
#endif
