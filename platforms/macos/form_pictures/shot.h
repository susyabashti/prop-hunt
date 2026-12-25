// Data shared by the program that draws the Props' pictures and its shader.
#pragma once
#include "core/shader_compat.h"
#include "render/gpu_types.h"

PH_SHARED_BEGIN

// One corner of a triangle. Three in a row make one, already placed in the world.
struct ShotCorner {
    float px, py, pz;
    float nx, ny, nz;
    float tx, ty, tz, side;
    float u, v;
};

struct Shot {
    float4 eye;
    float4 right;      // xyz across the picture, w where its middle is that way
    float4 up;         // The same upwards.
    float4 forward;    // w half the width of the picture, one metre from the eye
    float4 to_sun;     // w how wide the sun is, in radians
    float4 sun;        // rgb
    uint32_t first, count;  // Which rays of each pixel to follow now.
    uint32_t size, unused;
};

PH_SHARED_END
