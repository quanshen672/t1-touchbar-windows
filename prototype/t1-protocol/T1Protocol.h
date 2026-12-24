#pragma once

/*
 * T1 Touch Bar display wire helpers.
 *
 * Layout follows the public T1Bridge Linux protocol description and the MIT
 * awalol/DFRDisplayKm-UMDF wire helpers. This module only builds and checks
 * buffers; it does not perform USB I/O or modify any device.
 */
/*
 * Freestanding fixed-width types: the research host lacks the Windows SDK/UCRT
 * headers, but MSVC can still compile and link this DLL without them.
 */
typedef unsigned char T1_U8;
typedef unsigned short T1_U16;
typedef unsigned int T1_U32;
typedef unsigned long long T1_U64;
typedef unsigned long long T1_SIZE;

#if defined(_WIN32) && !defined(T1_PROTOCOL_WITH_CRT)
#define T1_PROTO_API __declspec(dllexport)
#else
#define T1_PROTO_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define T1_GENERIC_REQUEST_BYTES 32u
#define T1_FRAME_HEADER_BYTES 60u
#define T1_FRAME_FOOTER_BYTES 80u
#define T1_INFORMATION_BYTES 65u
#define T1_UPDATE_RESPONSE_BYTES 40u
#define T1_RESPONSE_READ_ATTEMPTS 8u

#define T1_KEY_GINF 0x47494e46u
#define T1_KEY_REDY 0x52454459u
#define T1_KEY_CLRD 0x434c5244u
#define T1_KEY_UDCL 0x5544434cu
#define T1_FRAMEBUFFER_FORMAT 0x52474241u
#define T1_FRAMEBUFFER_BYTES_PER_PIXEL 3u

T1_PROTO_API T1_SIZE T1FrameRequestSize(T1_SIZE pixel_bytes);
T1_PROTO_API void T1BuildGenericRequest(void *buffer, T1_U32 key);
T1_PROTO_API int T1BuildFrameRequest(void *buffer, T1_SIZE capacity, T1_U64 frame_id,
    T1_U16 x, T1_U16 y, T1_U16 width, T1_U16 height,
    const void *pixels, T1_SIZE pixel_bytes);
T1_PROTO_API int T1ValidateInformation(const void *buffer, T1_SIZE length,
    T1_U32 *width, T1_U32 *height);
T1_PROTO_API int T1ValidateFrameAcknowledgement(const void *buffer, T1_SIZE length);
T1_PROTO_API T1_U32 T1ResponseKey(const void *buffer, T1_SIZE length);
T1_PROTO_API int T1ShouldRetryResponse(const void *buffer, T1_SIZE length,
    T1_U32 expected_key);

#ifdef __cplusplus
}
#endif
