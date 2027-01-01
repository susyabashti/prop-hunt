// Data layouts shared by the C++ code and the shaders. Everything is built from 16-byte blocks so
// the two sides always agree.
#pragma once
#include "core/shader_compat.h"

PH_SHARED_BEGIN

#define PH_CASCADES 4
#define PH_MAX_LIGHTS 32
#define PH_MAX_FLASHES 4   // Muzzle flashes and bangs that light the scene at once.
#define PH_REACH_SIDE 17   // Rays across and down, for how far a flash shines. See render/reach.h.
#define PH_MAX_PUSHES 16   // Things close enough to part the grass.
#define PH_MAX_BRUSHES 16  // Swings of cloth that someone brushed.
#define PH_MAX_WATERS 6    // Boxes of water, none inside another.

// Placeholder surface detail, drawn by the shader until real textures arrive.
#define PH_PATTERN_NONE 0
#define PH_PATTERN_GRID 1
#define PH_PATTERN_STRIPES 2
#define PH_PATTERN_WOOD 3
#define PH_PATTERN_STONE 4
#define PH_PATTERN_WATER 5

// Directions are packed into 32 bits each. See render/pack.h. The tangent also holds which side the
// third direction is on, because mirrored halves share one picture.
struct GpuVertex {
    float px, py, pz;
    uint32_t normal, tangent;
    float u, v;
};

// Which four bones pull on a vertex, and how hard. A byte for each.
struct GpuInfluence {
    uint32_t bones, weights;
};

// How far one expression moves a vertex and its normal, as fractions of GpuBend::morph_size.
struct GpuMorph {
    int16_t mx, my, mz, nx, ny, nz;
};

#define PH_ACTIVE_EXPRESSIONS 8
#define PH_NOTHING 0xFFFFFFFFu

// Bends one mesh part into the shape it has this frame.
struct GpuBend {
    uint32_t first_vertex, vertex_count;
    uint32_t first_influence;  // PH_NOTHING when no bones pull on it.
    uint32_t first_bone;
    uint32_t first_out;        // Where the result goes, in the frame's own vertices.
    uint32_t first_morph;      // Each expression has vertex_count entries, one after another.
    uint32_t expressions;      // How many are active now.
    uint32_t unused;
    float4 morph_size;         // x movement in metres, y normal change
    uint32_t which[PH_ACTIVE_EXPRESSIONS];
    float amount[PH_ACTIVE_EXPRESSIONS];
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
    uint32_t flags;
};

#define PH_GONE_SHIFT 24  // The highest eight bits say how much of it has faded away, from 0 for nothing to 255.
#define PH_HUNTER 1   // Gets the edge light. Never set it on a Prop.
#define PH_IN_HAND 2  // The player's own weapon and hands, drawn over the world.
#define PH_GRASS 4    // Sways, and bends away from whatever stands in it.
#define PH_CLOTH 8    // Hangs loose. The tangents of its vertices say how loose, see render/pack.h.
#define PH_STRUCK_SHIFT 8  // The eight bits from here say how strongly it glows from a hit.

struct GpuMaterial {
    float4 base_metallic;   // rgb colour, a metalness
    float4 rough_coat;      // roughness, clearcoat, clearcoat roughness, anisotropy
    float4 sheen;           // rgb colour, a roughness
    float4 subsurface;      // rgb scatter colour, a strength
    float4 emissive_alpha;  // rgb light given off, a opacity
    float4 second_wet;      // rgb second pattern colour, a wetness
    float4 pattern;         // kind, scale, strength, 1 if something with holes is only seen from its front
    float4 image_use;       // strength of the normal image, of the stored occlusion, opacity below which there is a hole, 1 when it is painted
    uint32_t colour_image, surface_image, normal_image, glow_image;  // One more than the place in Scene::images, or 0 for none.
    // Painted surfaces only, see render/paint.h. Their pictures hold the clear coat in the alpha of `surface`, its
    // roughness in that of `normal`, and in that of `colour` how much shifted_colour() changes it.
    float4 shift[4];        // rgb the finish's colours. The first also holds the kind, one of PH_SHIFT_ in paint.h.
                            // The second also holds how much darker its colour is under an open sky, 0 to 1.
    uint32_t fabric_image;  // As the other images: which cloth or leather is where, see shaders/fabric.h.
    uint32_t unused[3];
};

struct GpuLight {
    float4 position_radius;
    float4 colour;
};

// A muzzle flash or a bang.
struct GpuFlash {
    float4 position_radius;
    float4 colour;           // rgb, a the most it lights a surface right in front of it. In a scene 1 stands for a little less than the sun gives.
    packed_half4x16 reach[(PH_REACH_SIDE * PH_REACH_SIDE + 1) / 2 * 2];  // What each ray met, see reach.h.
};

struct GpuFrame {
    float4x4 view;
    float4x4 projection;
    float4x4 view_projection;
    float4x4 inverse_view_projection;
    float4x4 previous_view_projection;
    float4x4 hand_view_projection;  // For the player's own weapon and hands.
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
    float4 open_average;       // rgb: light arriving from all around with nothing in the way, w how bright it is out of doors
    float4 sky_top;            // The sky as the player sees it.
    float4 sky_low;
    float4 sky_haze;
    float4 lamp_power[PH_MAX_LIGHTS / 4];  // How bright each lamp is just now, four to a row.
    float4 rim_direction;      // Edge light on Hunters, always from behind them.
    float4 rim_colour;         // w how much weaker a light has to be to look as in the open, now that the eye has adjusted
    float4 gi_origin_spacing;  // xyz corner of the light grid, w spacing in metres
    float4 gi_size;            // xyz number of points
    float4 reflection_centre;  // xyz, w average brightness at that point
    float4 reflection_min;
    float4 reflection_max;
    float4 screen;             // width, height, 1/width, 1/height
    float4 air;                // density, height falloff, forward scatter, farthest distance
    float4 post;               // exposure, bloom amount, occlusion radius, occlusion strength. No exposure means a finished picture stands in for the world.
    float4 time_frame;         // seconds, frame number, light count, how many flashes
    GpuFlash flashes[PH_MAX_FLASHES];  // Short lights. They stop at walls, but objects cast no shadows in them.
    float4 pushes[PH_MAX_PUSHES];      // Things that part the grass: xyz the middle of its foot, w how wide it is, or 0 for none.
    float4 brushes[PH_MAX_BRUSHES * 2];  // What makes cloth swing: the place and the push of cloth_brush() in cloth.h.
    float4 waters[PH_MAX_WATERS * 2];  // The lowest corner of a box of water and then its highest. w of the very first is how many there are.
};

PH_SHARED_END
