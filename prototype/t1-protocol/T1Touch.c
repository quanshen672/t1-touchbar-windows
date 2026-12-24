#include "T1Touch.h"

#ifdef _MSC_VER
/*
 * The diagnostic DLL is linked without the CRT. MSVC emits a reference to
 * _fltused whenever an object uses floating point; define the sentinel here.
 */
int _fltused = 0x9875;
#endif

#define T1_TOUCH_ID_MASK 0x0fu
#define T1_TOUCH_TIP_MASK 0x10u
#define T1_TOUCH_IN_RANGE_MASK 0x20u
#define T1_TOUCH_RESERVED_MASK 0xc0u

static void T1TouchZero(void *buffer, T1_SIZE length)
{
    T1_U8 *bytes = (T1_U8 *)buffer;
    while (length--) {
        *bytes++ = 0;
    }
}

int T1ParseTouchPayload(const void *payload, T1_SIZE length, T1_TOUCH_REPORT *report)
{
    const T1_U8 *p = (const T1_U8 *)payload;
    T1_U32 active_ids = 0;
    T1_U32 slot;
    int error = T1_TOUCH_OK;
    if (!report) {
        return T1_TOUCH_ERR_ARGUMENT;
    }
    T1TouchZero(report, sizeof(*report));
    if (!payload) {
        return T1_TOUCH_ERR_ARGUMENT;
    }
    if (length != T1_TOUCH_PAYLOAD_BYTES) {
        return T1_TOUCH_ERR_LENGTH;
    }
    for (slot = 0; slot < T1_TOUCH_SLOT_COUNT; ++slot) {
        const T1_U8 *s = p + slot * T1_TOUCH_SLOT_BYTES;
        T1_U8 flags = s[0];
        T1_U16 x = (T1_U16)((T1_U16)s[1] | ((T1_U16)s[2] << 8));
        T1_U8 y = s[3];
        T1_U8 id;
        T1_U8 tip;
        T1_U8 in_range;
        if (flags & T1_TOUCH_RESERVED_MASK) {
            error = T1_TOUCH_ERR_RESERVED_FLAGS;
            break;
        }
        if (x > T1_TOUCH_RAW_X_MAX) {
            error = T1_TOUCH_ERR_X_RANGE;
            break;
        }
        if (y > T1_TOUCH_RAW_Y_MAX) {
            error = T1_TOUCH_ERR_Y_RANGE;
            break;
        }
        id = (T1_U8)(flags & T1_TOUCH_ID_MASK);
        tip = (flags & T1_TOUCH_TIP_MASK) ? 1u : 0u;
        in_range = (flags & T1_TOUCH_IN_RANGE_MASK) ? 1u : 0u;
        if (tip || in_range) {
            T1_U32 id_bit = (T1_U32)1u << id;
            T1_TOUCH_CONTACT *contact;
            if (active_ids & id_bit) {
                error = T1_TOUCH_ERR_DUPLICATE_ACTIVE_ID;
                break;
            }
            active_ids |= id_bit;
            contact = &report->contacts[report->count];
            contact->x = x;
            contact->y = y;
            contact->id = id;
            contact->tip = tip;
            contact->in_range = in_range;
            contact->reserved[0] = 0;
            contact->reserved[1] = 0;
            report->count++;
        }
    }
    if (error != T1_TOUCH_OK) {
        T1TouchZero(report, sizeof(*report));
    }
    return error;
}

int T1ParseTouchInput(const void *input, T1_SIZE length, T1_TOUCH_REPORT *report)
{
    if (!report) {
        return T1_TOUCH_ERR_ARGUMENT;
    }
    T1TouchZero(report, sizeof(*report));
    if (!input) {
        return T1_TOUCH_ERR_ARGUMENT;
    }
    if (length == T1_TOUCH_PAYLOAD_BYTES) {
        return T1ParseTouchPayload(input, length, report);
    }
    if (length == T1_TOUCH_PAYLOAD_BYTES + 1u) {
        return T1ParseTouchPayload((const T1_U8 *)input + 1u,
                                   T1_TOUCH_PAYLOAD_BYTES, report);
    }
    return T1_TOUCH_ERR_INPUT_LENGTH;
}

int T1ScaleTouchContact(const T1_TOUCH_CONTACT *contact, T1_U32 width,
    T1_U32 height, double *x, double *y)
{
    if (!contact || !x || !y || !width || !height ||
        contact->x > T1_TOUCH_RAW_X_MAX || contact->y > T1_TOUCH_RAW_Y_MAX) {
        return T1_TOUCH_ERR_ARGUMENT;
    }
    *x = (double)contact->x * (double)(width - 1u) / (double)T1_TOUCH_RAW_X_MAX;
    *y = (double)contact->y * (double)(height - 1u) / (double)T1_TOUCH_RAW_Y_MAX;
    return T1_TOUCH_OK;
}