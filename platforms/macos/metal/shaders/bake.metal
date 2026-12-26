// Works out bounced light by tracing rays through the still parts of the scene, when it loads.
#include "common.h"
#include <metal_raytracing>
using namespace raytracing;

struct BakePass {
    uint pass;       // Which batch of rays this is for the current bounce.
    uint rays;       // Rays from each point in one batch.
    uint seed;
    uint mirror_level;
};

struct World {
    instance_acceleration_structure shape;
    const device GpuVertex* vertices;
    const device uint* indices;
    const device GpuInstance* instances;
    const device GpuMesh* meshes;
    const device GpuMaterial* materials;
    const device GpuLight* lamps;
    const device Picture* pictures;

    // A small, blurred copy is enough for light that bounces.
    float3 colour_of(uint image, float2 uv) const {
        texture2d<float> t = pictures[image - 1].image;
        return t.sample(kPictureSampler, uv, level(max(float(t.get_num_mip_levels()) - 5, 0.f))).xyz;
    }
};

inline uint scramble(uint v) {
    v = v * 747796405u + 2891336453u;
    v = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u;
    return (v >> 22u) ^ v;
}
inline float random(thread uint& state) {
    state = scramble(state);
    return float(state >> 8) / 16777216.f;
}

inline bool open_path(World w, float3 from, float3 d, float far) {
    intersector<triangle_data, instancing> i;
    i.assume_geometry_type(geometry_type::triangle);
    i.force_opacity(forced_opacity::opaque);
    i.accept_any_intersection(true);
    ray r(from, d, 0.002f, far);
    return i.intersect(r, w.shape, 0xFF).type == intersection_type::none;
}

struct Seen {
    float3 light;
    bool inside;  // The ray hit the back of a surface, so it started inside something solid.
};

inline Seen look_along_ray(World w, float3 from, float3 d, BounceLight bounce, bool show_lamps, thread uint& state, constant GpuFrame& f) {
    intersector<triangle_data, instancing> i;
    i.assume_geometry_type(geometry_type::triangle);
    i.force_opacity(forced_opacity::opaque);
    ray r(from, d, 0.001f, 200);
    auto hit = i.intersect(r, w.shape, 0xFF);
    if (hit.type == intersection_type::none) return {fill(d, f), false};
    const device GpuInstance& instance = w.instances[hit.instance_id];
    const device GpuMesh& mesh = w.meshes[instance.mesh];
    const device GpuMaterial& m = w.materials[instance.material];
    float2 b = hit.triangle_barycentric_coord;
    float3 n = 0;
    float2 uv = 0;
    for (int c = 0; c < 3; ++c) {
        const device GpuVertex& v = w.vertices[mesh.base_vertex + w.indices[mesh.first_index + hit.primitive_id * 3 + c]];
        const float part = c == 0 ? 1 - b.x - b.y : c == 1 ? b.x : b.y;
        n += unpack_direction(v.normal) * part;
        uv += float2(v.u, v.v) * part;
    }
    n = unit_or(turn_normal(instance.transform, n), -d);
    if (dot(n, d) > 0.02f) return {float3(0), true};
    float3 p = from + d * hit.distance + n * 0.004f;
    int kind = int(m.pattern.x);
    float3 base = kind == PH_PATTERN_STRIPES || kind == PH_PATTERN_WOOD ? mix(m.base_metallic.xyz, m.second_wet.xyz, 0.4f) : m.base_metallic.xyz;
    float3 glow = m.emissive_alpha.xyz * f.sun_colour.w;
    if (m.colour_image) base *= w.colour_of(m.colour_image, uv);
    if (m.glow_image) glow *= w.colour_of(m.glow_image, uv);
    float3 light = bounce_light(bounce, p, n, f);
    float sun = dot(n, f.sun_direction.xyz);
    if (sun > 0 && open_path(w, p, f.sun_direction.xyz, 200)) light += f.sun_colour.xyz * (sun / 3.14159265f);
    // One lamp stands in for all of them, picked by how much light it would bring if nothing were in its way. Picking
    // blindly is right on average too, but in a room with many lamps it leaves blotches on the walls.
    float3 from_lamp = 0, to_lamp = 0;
    float all = 0, chosen = 0, reach = 0, dice = random(state);
    for (int k = 0; k < int(f.time_frame.z); ++k) {
        float3 way = 0;
        float3 l = lamp_light(w.lamps[k], p, way) * f.sun_colour.w;
        l *= max(dot(n, way), 0.f);
        const float much = luminance(l);
        if (much <= 1e-5f) continue;
        all += much;
        const float share = much / all;
        if (dice < share) {
            from_lamp = l, to_lamp = way, chosen = much, reach = length(w.lamps[k].position_radius.xyz - p) - 0.22f;
            dice /= share;
        } else {
            dice = (dice - share) / (1 - share);
        }
    }
    if (chosen > 0 && open_path(w, p, to_lamp, max(reach, 0.01f))) light += from_lamp * (all / (chosen * 3.14159265f));
    return {base * light + (show_lamps ? glow : float3(0)), false};
}

kernel void bake_points(uint3 id [[thread_position_in_grid]], constant GpuFrame& f [[buffer(0)]], constant BakePass& pass [[buffer(1)]],
                        instance_acceleration_structure shape [[buffer(2)]], const device GpuVertex* vertices [[buffer(3)]],
                        const device uint* indices [[buffer(4)]], const device GpuInstance* instances [[buffer(5)]],
                        const device GpuMesh* meshes [[buffer(6)]], const device GpuMaterial* materials [[buffer(7)]],
                        const device GpuLight* lamps [[buffer(8)]], const device Picture* pictures [[buffer(9)]], texture3d<float> red [[texture(0)]], texture3d<float> green [[texture(1)]],
                        texture3d<float> blue [[texture(2)]], texture3d<float, access::read_write> sum_red [[texture(3)]],
                        texture3d<float, access::read_write> sum_green [[texture(4)]], texture3d<float, access::read_write> sum_blue [[texture(5)]],
                        texture3d<float, access::read_write> inside [[texture(6)]]) {
    World w = {shape, vertices, indices, instances, meshes, materials, lamps, pictures};
    float3 p = f.gi_origin_spacing.xyz + float3(id) * f.gi_origin_spacing.w;
    uint state = scramble(id.x + 97u * id.y + 7919u * id.z + 104729u * pass.seed);
    float turn = random(state), lift = random(state);
    float4 r = 0, g = 0, b = 0;
    float buried = 0;
    for (uint k = 0; k < pass.rays; ++k) {
        float y = 1 - 2 * fract((float(k) + lift) / pass.rays), a = 6.2831853f * fract(float(k) * 0.61803399f + turn);
        float s = sqrt(max(0.f, 1 - y * y));
        float3 d = float3(s * cos(a), y, s * sin(a));
        Seen seen = look_along_ray(w, p, d, {red, green, blue}, false, state, f);
        buried += seen.inside ? 1 : 0;
        float4 way = float4(1, d);
        r += seen.light.x * way;
        g += seen.light.y * way;
        b += seen.light.z * way;
    }
    bool more = pass.pass > 0;
    sum_red.write(r + (more ? sum_red.read(id) : float4(0)), id);
    sum_green.write(g + (more ? sum_green.read(id) : float4(0)), id);
    sum_blue.write(b + (more ? sum_blue.read(id) : float4(0)), id);
    inside.write(float4(buried, pass.rays, 0, 0) + (more ? inside.read(id) : float4(0)), id);
}

// Points inside walls saw nothing useful. Fill them from their good neighbours, trusting the darkest
// most, so a sunny street outside does not glow through into a dim room.
kernel void bake_finish(uint3 id [[thread_position_in_grid]], texture3d<float> sum_red [[texture(0)]], texture3d<float> sum_green [[texture(1)]],
                        texture3d<float> sum_blue [[texture(2)]], texture3d<float> inside [[texture(3)]],
                        texture3d<float, access::write> red [[texture(4)]], texture3d<float, access::write> green [[texture(5)]],
                        texture3d<float, access::write> blue [[texture(6)]]) {
    int3 edge = int3(red.get_width(), red.get_height(), red.get_depth()) - 1;
    float4 r = 0, g = 0, b = 0;
    float weights = 0;
    for (int reach = 0; reach <= 2 && weights == 0; ++reach)
        for (int z = -reach; z <= reach; ++z)
            for (int y = -reach; y <= reach; ++y)
                for (int x = -reach; x <= reach; ++x) {
                    int3 q = int3(id) + int3(x, y, z);
                    if (any(q < 0) || any(q > edge)) continue;
                    float2 state = inside.read(uint3(q)).xy;
                    if (state.x > state.y * 0.2f) continue;
                    float w = 1.f / (state.y * (1 + float(x * x + y * y + z * z)));
                    if (reach > 0) {
                        float bright = luminance(float3(sum_red.read(uint3(q)).x, sum_green.read(uint3(q)).x, sum_blue.read(uint3(q)).x)) / state.y;
                        w /= sq(bright + 0.01f);
                    }
                    r += sum_red.read(uint3(q)) * w;
                    g += sum_green.read(uint3(q)) * w;
                    b += sum_blue.read(uint3(q)) * w;
                    weights += w * state.y;
                }
    float k = weights > 0 ? 1 / weights : 0;
    red.write(r * k, id);
    green.write(g * k, id);
    blue.write(b * k, id);
}

// How bright it is where the reflection image is taken, so reflections elsewhere can be dimmed to match.
kernel void bake_brightness(constant GpuFrame& f [[buffer(0)]], device float& out [[buffer(1)]], texture3d<float> red [[texture(0)]],
                            texture3d<float> green [[texture(1)]], texture3d<float> blue [[texture(2)]]) {
    out = luminance(bounce_average({red, green, blue}, f.reflection_centre.xyz, f));
}

// How bright it is around every point, for the game to read.
kernel void bake_brightness_map(uint3 id [[thread_position_in_grid]], constant uint3& size [[buffer(0)]], device float* out [[buffer(1)]],
                                texture3d<float> red [[texture(0)]], texture3d<float> green [[texture(1)]], texture3d<float> blue [[texture(2)]]) {
    out[(id.z * size.y + id.y) * size.x + id.x] = luminance(float3(red.read(id).x, green.read(id).x, blue.read(id).x));
}

// --- The reflection image, taken once from the middle of the plaza ---
inline float3 cube_direction(uint2 id, uint face, float size) {
    float2 c = (float2(id) + 0.5f) / size * 2 - 1;
    switch (face) {
        case 0: return normalize(float3(1, -c.y, -c.x));
        case 1: return normalize(float3(-1, -c.y, c.x));
        case 2: return normalize(float3(c.x, 1, c.y));
        case 3: return normalize(float3(c.x, -1, -c.y));
        case 4: return normalize(float3(c.x, -c.y, 1));
        default: return normalize(float3(-c.x, -c.y, -1));
    }
}

kernel void bake_reflection(uint3 id [[thread_position_in_grid]], constant GpuFrame& f [[buffer(0)]], constant BakePass& pass [[buffer(1)]],
                            instance_acceleration_structure shape [[buffer(2)]], const device GpuVertex* vertices [[buffer(3)]],
                            const device uint* indices [[buffer(4)]], const device GpuInstance* instances [[buffer(5)]],
                            const device GpuMesh* meshes [[buffer(6)]], const device GpuMaterial* materials [[buffer(7)]],
                            const device GpuLight* lamps [[buffer(8)]], const device Picture* pictures [[buffer(9)]], texture3d<float> red [[texture(0)]], texture3d<float> green [[texture(1)]],
                            texture3d<float> blue [[texture(2)]], texturecube<float, access::write> out [[texture(3)]]) {
    World w = {shape, vertices, indices, instances, meshes, materials, lamps, pictures};
    uint state = scramble(id.x + 4099u * id.y + 65537u * id.z);
    float3 sum = 0;
    for (uint k = 0; k < pass.rays; ++k)
        sum += look_along_ray(w, f.reflection_centre.xyz, cube_direction(id.xy, id.z, out.get_width()), {red, green, blue}, true, state, f).light;
    out.write(float4(sum / pass.rays, 1), id.xy, id.z);
}

// Blurs the image for rougher surfaces, one level for each step of roughness.
kernel void blur_reflection(uint3 id [[thread_position_in_grid]], texturecube<float> in [[texture(0)]], texturecube<float, access::write> out [[texture(1)]],
                            constant BakePass& pass [[buffer(0)]]) {
    constexpr sampler s(filter::linear, mip_filter::linear);
    float3 n = cube_direction(id.xy, id.z, out.get_width());
    float roughness = float(pass.mirror_level) / 6, a = max(roughness * roughness, 0.001f);
    float3 up = abs(n.y) < 0.99f ? float3(0, 1, 0) : float3(1, 0, 0), t = normalize(cross(up, n)), b = cross(n, t);
    float3 sum = 0;
    float weights = 0;
    const uint count = pass.mirror_level == 0 ? 1 : 256;
    for (uint i = 0; i < count; ++i) {
        float u = (float(i) + 0.5f) / count, v = fract(float(i) * 0.61803399f);
        float c = pass.mirror_level == 0 ? 1 : sqrt((1 - u) / (1 + (a * a - 1) * u)), si = sqrt(max(0.f, 1 - c * c));
        float3 h = t * (si * cos(6.2831853f * v)) + b * (si * sin(6.2831853f * v)) + n * c;
        float3 l = 2 * dot(n, h) * h - n;
        float n_l = dot(n, l);
        if (n_l <= 0) continue;
        float chance = ggx_distribution(c, a) * 0.25f;
        float area = 4 * 3.14159265f / (6.f * in.get_width() * in.get_width());
        float lod = pass.mirror_level == 0 ? 0 : max(0.f, 0.5f * log2(1 / (count * chance * area + 1e-6f)) + 1);
        sum += min(in.sample(s, l, level(lod)).xyz, 60.f) * n_l;
        weights += n_l;
    }
    out.write(float4(sum / max(weights, 1e-4f), 1), id.xy, id.z);
}

// --- Changing from one time of day to another: mixes the stored light of all three ---
kernel void blend_volume(uint3 id [[thread_position_in_grid]], constant float4& amount [[buffer(0)]], texture3d<float> a [[texture(0)]],
                         texture3d<float> b [[texture(1)]], texture3d<float> c [[texture(2)]], texture3d<float, access::write> out [[texture(3)]]) {
    out.write(a.read(id) * amount.x + b.read(id) * amount.y + c.read(id) * amount.z, id);
}
kernel void blend_cube(uint3 id [[thread_position_in_grid]], constant float4& amount [[buffer(0)]], texturecube<float> a [[texture(0)]],
                       texturecube<float> b [[texture(1)]], texturecube<float> c [[texture(2)]], texturecube<float, access::write> out [[texture(3)]]) {
    out.write(a.read(id.xy, id.z) * amount.x + b.read(id.xy, id.z) * amount.y + c.read(id.xy, id.z) * amount.z, id.xy, id.z);
}
