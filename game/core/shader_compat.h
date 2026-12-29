// Lets one header be read by the C++ compiler and by the GPU shader compiler.
#pragma once
#ifdef __METAL_VERSION__
#include <metal_stdlib>
using namespace metal;
#define PH_FN static inline
#define PH_SHARED_BEGIN
#define PH_SHARED_END
#define PH_IN constant  // For a large value that is only read, as in `PH_IN GpuFrame& frame`.
#define PH_THREAD thread  // For a value that a function fills in, as in `PH_THREAD float& twist`.
// At least 16 bits, for colours and other numbers that need no more. Graphics chips work on twice as many at once.
typedef half mediump;
typedef half3 mediump3;
typedef half4 mediump4;
// Four numbers of 16 bits in a buffer.
typedef half4 packed_half4x16;
static inline half4 unpack_half4(half4 v) { return v; }
#else
#include <cstdint>

#include "core/math.h"
#define PH_FN inline
#define PH_SHARED_BEGIN namespace ph {
#define PH_SHARED_END }
#define PH_IN const
#define PH_THREAD
namespace ph {
using uint = unsigned int;
using mediump = float;
using mediump3 = float3;
using mediump4 = float4;
// Four numbers of 16 bits in a buffer. render/pack.h fills and reads them.
struct alignas(8) packed_half4x16 {
    uint16_t x = 0, y = 0, z = 0, w = 0;
};
}  // namespace ph
#endif
