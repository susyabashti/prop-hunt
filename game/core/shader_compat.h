// Lets one header be read by the C++ compiler and by the GPU shader compiler.
#pragma once
#ifdef __METAL_VERSION__
#include <metal_stdlib>
using namespace metal;
#define PH_FN static inline
#define PH_SHARED_BEGIN
#define PH_SHARED_END
#else
#include "core/math.h"
#define PH_FN inline
#define PH_SHARED_BEGIN namespace ph {
#define PH_SHARED_END }
#endif
