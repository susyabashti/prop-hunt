// Lets one header be read by the C++ compiler and by the GPU shader compiler.
#pragma once
#ifdef __METAL_VERSION__
#include <metal_stdlib>
using namespace metal;
#define PH_FN static inline
#define PH_SHARED_BEGIN
#define PH_SHARED_END
// At least 16 bits, for colours and other numbers that need no more. Graphics chips work on twice as many at once.
typedef half mediump;
typedef half3 mediump3;
#else
#include "core/math.h"
#define PH_FN inline
#define PH_SHARED_BEGIN namespace ph {
#define PH_SHARED_END }
namespace ph {
using mediump = float;
using mediump3 = float3;
}  // namespace ph
#endif
