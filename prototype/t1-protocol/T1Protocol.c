#include "T1Protocol.h"

#if defined(_MSC_VER) && !defined(T1_PROTOCOL_WITH_CRT)
/*
 * The diagnostic DLL is deliberately linked without any CRT import library.
 * Supply the intrinsics the compiler may emit for copy/zeroing loops.
 * Driver builds that link the CRT define T1_PROTOCOL_WITH_CRT instead.
 */
void * __cdecl memset(void *destination, int value, T1_SIZE count);
#pragma function(memset)
void * __cdecl memset(void *destination, int value, T1_SIZE count)
{
    T1_U8 *p = (T1_U8 *)destination;
    while (count--) {
        *p++ = (T1_U8)value;
    }
    return destination;
}

void * __cdecl memcpy(void *destination, const void *source, T1_SIZE count);
#pragma function(memcpy)
void * __cdecl memcpy(void *destination, const void *source, T1_SIZE count)
{
    T1_U8 *to = (T1_U8 *)destination;
    const T1_U8 *from = (const T1_U8 *)source;
    while (count--) {
        *to++ = *from++;
    }
    return destination;
}
#endif

static void T1Zero(void *buffer, T1_SIZE length)
{
    T1_U8 *p = (T1_U8 *)buffer;
    while (length--) {
        *p++ = 0;
    }
}

static void T1Copy(void *destination, const void *source, T1_SIZE length)
{
    T1_U8 *to = (T1_U8 *)destination;
    const T1_U8 *from = (const T1_U8 *)source;
    while (length--) {
        *to++ = *from++;
    }
}

static void T1Write16(T1_U8 *p, T1_U16 v)
{
    p[0] = (T1_U8)v;
    p[1] = (T1_U8)(v >> 8);
}

static void T1Write32(T1_U8 *p, T1_U32 v)
{
    p[0] = (T1_U8)v;
    p[1] = (T1_U8)(v >> 8);
    p[2] = (T1_U8)(v >> 16);
    p[3] = (T1_U8)(v >> 24);
}

static void T1Write64(T1_U8 *p, T1_U64 v)
{
    T1Write32(p, (T1_U32)v);
    T1Write32(p + 4, (T1_U32)(v >> 32));
}

static T1_U32 T1Read32(const T1_U8 *p)
{
    return (T1_U32)p[0] | ((T1_U32)p[1] << 8) |
        ((T1_U32)p[2] << 16) | ((T1_U32)p[3] << 24);
}

T1_SIZE T1FrameRequestSize(T1_SIZE pixel_bytes)
{
    const T1_SIZE overhead = T1_FRAME_HEADER_BYTES + T1_FRAME_FOOTER_BYTES;
    const T1_SIZE maximum = ~(T1_SIZE)0;
    T1_SIZE size;
    if (pixel_bytes > maximum - overhead - 15u) {
        return 0;
    }
    size = (pixel_bytes + overhead + 15u) & ~(T1_SIZE)15u;
    if (size - 16u > 0x00ffffffu) {
        return 0;
    }
    return size;
}

void T1BuildGenericRequest(void *buffer, T1_U32 key)
{
    T1_U8 *p = (T1_U8 *)buffer;
    T1Zero(p, T1_GENERIC_REQUEST_BYTES);
    T1Write32(p + 0, 0x15120002u);
    T1Write32(p + 12, 16u);
    T1Write32(p + 16, key);
    T1Write32(p + 28, 16u);
}

int T1BuildFrameRequest(void *buffer, T1_SIZE capacity, T1_U64 frame_id,
    T1_U16 x, T1_U16 y, T1_U16 width, T1_U16 height,
    const void *pixels, T1_SIZE pixel_bytes)
{
    T1_SIZE size;
    T1_SIZE footer;
    T1_U8 *p = (T1_U8 *)buffer;
    if (!buffer || !pixels || !width || !height ||
        pixel_bytes != (T1_SIZE)width * (T1_SIZE)height * T1_FRAMEBUFFER_BYTES_PER_PIXEL) {
        return 0;
    }
    size = T1FrameRequestSize(pixel_bytes);
    if (!size || capacity < size) {
        return 0;
    }
    T1Zero(p, size);
    T1Write32(p + 0, 0x00120002u);
    T1Write32(p + 4, 9u);
    T1Write32(p + 12, (T1_U32)(size - 16u));
    T1Write16(p + 16, 1u);
    p[18] = (T1_U8)frame_id;
    T1Write16(p + 48, x);
    T1Write16(p + 50, y);
    T1Write16(p + 52, width);
    T1Write16(p + 54, height);
    T1Write32(p + 56, (T1_U32)pixel_bytes);
    T1Copy(p + T1_FRAME_HEADER_BYTES, pixels, pixel_bytes);
    footer = T1_FRAME_HEADER_BYTES + pixel_bytes;
    T1Write32(p + footer + 12, 0x0000fffeu);
    T1Write32(p + footer + 28, 0x00080001u);
    T1Write64(p + footer + 32, frame_id);
    T1Write32(p + footer + 52, 0x00080002u);
    T1Write32(p + footer + 76, 0x0000ffffu);
    return 1;
}

/*
 * T1's captured GINF replies use the same 65-byte layout as the T2 path.
 * T1Bridge validates the message key at offset 16, pixel depth/format, and
 * geometry. It does not require the T2-only Rev/header values, so neither do we.
 */
int T1ValidateInformation(const void *buffer, T1_SIZE length,
    T1_U32 *width, T1_U32 *height)
{
    const T1_U8 *p = (const T1_U8 *)buffer;
    T1_U32 w;
    T1_U32 h;
    T1_U32 row_bytes;
    if (!p || length != T1_INFORMATION_BYTES ||
        T1Read32(p + 16) != T1_KEY_GINF || p[40] != 24u) {
        return 0;
    }
    w = T1Read32(p + 32);
    h = T1Read32(p + 36);
    row_bytes = T1Read32(p + 41);
    if (!w || w > 0xffffu || !h || h > 0xffffu ||
        row_bytes != w * T1_FRAMEBUFFER_BYTES_PER_PIXEL ||
        T1Read32(p + 53) != T1_FRAMEBUFFER_FORMAT ||
        !T1FrameRequestSize((T1_SIZE)w * (T1_SIZE)h * T1_FRAMEBUFFER_BYTES_PER_PIXEL)) {
        return 0;
    }
    if (width) {
        *width = w;
    }
    if (height) {
        *height = h;
    }
    return 1;
}

T1_U32 T1ResponseKey(const void *buffer, T1_SIZE length)
{
    const T1_U8 *p = (const T1_U8 *)buffer;
    return p && length >= 20u ? T1Read32(p + 16) : 0u;
}

/*
 * T1 firmware may answer an update with a UDCL whose timestamp belongs to an
 * earlier frame. T1Bridge therefore treats a 40-byte UDCL as the completion
 * acknowledgement without comparing its timestamp to the current frame ID.
 * This is an acknowledgement-layer property, not proof that the latest pixels
 * were displayed.
 */
int T1ValidateFrameAcknowledgement(const void *buffer, T1_SIZE length)
{
    return buffer && length == T1_UPDATE_RESPONSE_BYTES &&
        T1ResponseKey(buffer, length) == T1_KEY_UDCL;
}

/*
 * A T1 reader may receive a valid-sized message for another key (for example
 * a stale UDCL while waiting for GINF). Read again up to the caller's bounded
 * attempt limit. A matching 40-byte UDCL or 65-byte GINF completes its phase.
 */
int T1ShouldRetryResponse(const void *buffer, T1_SIZE length, T1_U32 expected_key)
{
    if (T1ResponseKey(buffer, length) != expected_key) {
        return 1;
    }
    if (expected_key == T1_KEY_GINF) {
        return length != T1_INFORMATION_BYTES;
    }
    if (expected_key == T1_KEY_UDCL) {
        return length != T1_UPDATE_RESPONSE_BYTES;
    }
    return length == 0;
}
