#pragma once

#include "T1Protocol.h"

/*
 * T1 Touch Bar digitizer report helpers (pure buffer parsing, no HID I/O).
 *
 * Layout follows t1bridge crates/t1-touchbar-hw/src/digitizer.rs and
 * c/t1_touchbar_digitizer.c: 10 little-endian 4-byte contact slots (40 bytes)
 * followed by 12 vendor bytes that are ignored.
 *
 * Slot byte 0 (flags): bits 0-3 contact id, bit 4 tip, bit 5 in-range,
 * bits 6-7 reserved (must be zero).
 * Slot bytes 1-2: little-endian u16 x (0..32767).
 * Slot byte 3: u8 y (0..127).
 *
 * These rules come from the Linux T1Bridge source; the 782-byte HID report
 * descriptor and the actual Windows HID report layout have NOT been observed
 * on this machine yet. T1ParseTouchInput accepts either a bare 52-byte payload
 * or a 53-byte buffer with a leading report-ID byte, matching T1Bridge's
 * Linux hidraw normalisation.
 */

#define T1_TOUCH_PAYLOAD_BYTES 52u
#define T1_TOUCH_SLOT_COUNT 10u
#define T1_TOUCH_SLOT_BYTES 4u
#define T1_TOUCH_RAW_X_MAX 32767u
#define T1_TOUCH_RAW_Y_MAX 127u

enum {
    T1_TOUCH_OK = 0,
    T1_TOUCH_ERR_ARGUMENT = -1,
    T1_TOUCH_ERR_LENGTH = -2,
    T1_TOUCH_ERR_INPUT_LENGTH = -3,
    T1_TOUCH_ERR_RESERVED_FLAGS = -4,
    T1_TOUCH_ERR_X_RANGE = -5,
    T1_TOUCH_ERR_Y_RANGE = -6,
    T1_TOUCH_ERR_DUPLICATE_ACTIVE_ID = -7
};

typedef struct _T1_TOUCH_CONTACT {
    T1_U16 x;
    T1_U8 y;
    T1_U8 id;
    T1_U8 tip;
    T1_U8 in_range;
    T1_U8 reserved[2];
} T1_TOUCH_CONTACT;

typedef struct _T1_TOUCH_REPORT {
    T1_U32 count;
    T1_U32 reserved;
    T1_TOUCH_CONTACT contacts[T1_TOUCH_SLOT_COUNT];
} T1_TOUCH_REPORT;

#ifdef __cplusplus
extern "C" {
#endif

/* Parses exactly T1_TOUCH_PAYLOAD_BYTES bytes. On any failure *report is zeroed. */
T1_PROTO_API int T1ParseTouchPayload(const void *payload, T1_SIZE length,
    T1_TOUCH_REPORT *report);

/*
 * Accepts a raw HID input buffer: 52 bytes (payload) or 53 bytes (leading
 * report ID byte followed by the 52-byte payload). On any failure *report is
 * zeroed.
 */
T1_PROTO_API int T1ParseTouchInput(const void *input, T1_SIZE length,
    T1_TOUCH_REPORT *report);

/*
 * Scales a raw contact to pixel coordinates for negotiated display dimensions:
 * x * (width - 1) / 32767, y * (height - 1) / 127. This is the exact floating
 * point mapping used by T1Bridge's digitizer tests (width=2170, height=60 maps
 * raw 32767/127 to 2169/59). Returns T1_TOUCH_OK or T1_TOUCH_ERR_ARGUMENT;
 * *x and *y are untouched on failure.
 */
T1_PROTO_API int T1ScaleTouchContact(const T1_TOUCH_CONTACT *contact,
    T1_U32 width, T1_U32 height, double *x, double *y);

#ifdef __cplusplus
}
#endif