// Data layouts shared by the C++ code and the shaders. Everything is built from 16-byte blocks so
// the two sides always agree.
#pragma once
#include "core/shader_compat.h"
#ifndef __METAL_VERSION__
#include <cstdint>
#endif

PH_SHARED_BEGIN

#define PH_CASCADES 4
#define PH_MAX_LIGHTS 32

// Placeholder surface detail, drawn by the shader until real textures arrive.
#define PH_PATTERN_NONE 0
#define PH_PATTERN_GRID 1
#define PH_PATTERN_STRIPES 2
#define PH_PATTERN_WOOD 3
#define PH_PATTERN_STONE 4
#define PH_PATTERN_WATER 5

struct GpuVertex {
    float px, py, pz;
    float nx, ny, nz;
    float tx, ty, tz;
};

struct GpuMesh {
    uint32_t first_index;
    uint32_t index_count;
    uint32_t base_vertex;
    uint32_t vertex_count;
};

struct GpuInstance {
    float4x4 transform;
    uint32_t mesh;
    uint32_t material;
    uint32_t lamps;  // One bit for each lamp close enough to light this object.
    uint32_t hunter; // 1 for a Hunter, who gets the edge light. Never set it on a Prop.
};

struct GpuMaterial {
    float4 base_metallic;   // rgb colour, a metalness
    float4 rough_coat;      // roughness, clearcoat, clearcoat roughness, anisotropy
    float4 sheen;           // rgb colour, a roughness
    float4 subsurface;      // rgb scatter colour, a strength
    float4 emissive_alpha;  // rgb light given off, a opacity
    float4 second_wet;      // rgb second pattern colour, a wetness
    float4 pattern;         // kind, scale, strength, unused
};

struct GpuLight {
    float4 position_radius;
    float4 colour;
};

struct GpuFrame {
    float4x4 view;
    float4x4 projection;
    float4x4 view_projection;
    float4x4 inverse_view_projection;
    float4x4 previous_view_projection;
    float4x4 shadow_matrix[PH_CASCADES];
    float4 cascade_far;        // View distance where each cascade ends.
    float4 cascade_texel;      // World size of one shadow texel in each cascade.
    float4 camera_near;        // xyz camera position, w near plane
    float4 sun_direction;      // xyz towards the sun, w sun size used for soft shadows
    float4 sun_colour;         // w how strongly lanterns shine
    float4 fill_zenith;        // Light on surfaces from all around.
    float4 fill_middle;
    float4 fill_horizon;
    float4 fill_ground;
    float4 fill_glow;
    float4 sky_top;            // The sky as the player sees it.
    float4 sky_low;
    float4 sky_haze;
    float4 lamp_power[PH_MAX_LIGHTS / 4];  // How bright each lamp is just now, four to a row.
    float4 rim_direction;      // Edge light on Hunters, always from behind them.
    float4 rim_colour;
    float4 gi_origin_spacing;  // xyz corner of the light grid, w spacing in metres
    float4 gi_size;            // xyz number of points
    float4 reflection_centre;  // xyz, w average brightness at that point
    float4 reflection_min;
    float4 reflection_max;
    float4 screen;             // width, height, 1/width, 1/height
    float4 air;                // density, height falloff, forward scatter, farthest distance
    float4 post;               // exposure, bloom amount, occlusion radius, occlusion strength
    float4 time_frame;         // seconds, frame number, light count, unused
};

PH_SHARED_END
