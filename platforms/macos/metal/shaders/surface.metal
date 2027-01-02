// Shadows, depth, and the main pass that lights every surface.
#include "common.h"
#include "fabric.h"
#include "render/cloth.h"
#include "render/grass.h"
#include "render/paint.h"
#include "render/reach.h"
#include "render/sprites.h"
#include "render/water.h"

struct SurfaceVertex {
    float4 position [[position, invariant]];  // The two steps of something see-through have to agree to the last bit.
    float3 world;
    float3 normal;
    float4 tangent;  // w is the side the third direction is on.
    float3 object;
    float3 object_normal;
    float2 uv;
    uint material [[flat]];
    uint lamps [[flat]];
    uint flags [[flat]];
};

inline float3 position_of(const device GpuVertex& v) { return float3(v.px, v.py, v.pz); }

inline float3 cloth_wind(float3 at, constant GpuFrame& f) {
    float3 wind = cloth_breeze(at, f.time_frame.x);
    for (int n = 0; n < PH_MAX_BRUSHES && f.brushes[n * 2 + 1].w > 0; ++n) wind += cloth_brush(at, f.brushes[n * 2], f.brushes[n * 2 + 1]);
    return wind;
}

// Where a vertex is in the world. Cloth sways and swings. Grass sways in the breeze and parts around whatever stands in
// it. Its shapes have their origin on the ground, so a vertex's own height is how far up the blade it is.
inline float4 world_place(const device GpuInstance& i, const device GpuVertex& v, constant GpuFrame& f) {
    float4 world = i.transform * float4(position_of(v), 1);
    if (i.flags & PH_CLOTH) {
        const float3 normal = normalize(turn_normal(i.transform, unpack_direction(v.normal)));
        const float slack = unpack_slack(v.tangent);
        world.xyz += cloth_moved(normal, slack, cloth_lean(normal, slack, cloth_wind(world.xyz, f)));
        return world;
    }
    if (!(i.flags & PH_GRASS)) return world;
    const float height = max(v.py, 0.f);
    float2 lean = grass_breeze(world.xyz, height, f.time_frame.x);
    for (int n = 0; n < PH_MAX_PUSHES && f.pushes[n].w > 0; ++n) lean += grass_push(world.xyz, height, f.pushes[n]);
    world.xyz += grass_lean(height, lean.x, lean.y);
    return world;
}

// The side of a thin thing that is seen. A blade of grass is lit from above, whichever side of it that is.
inline float3 seen_side(float3 normal, bool front, uint flags) { return front || (flags & PH_GRASS) ? normal : -normal; }

// The way a vertex faces in the world.
inline float3 world_normal(const device GpuInstance& i, const device GpuVertex& v, constant GpuFrame& f) {
    const float3 normal = normalize(turn_normal(i.transform, unpack_direction(v.normal)));
    if (!(i.flags & PH_CLOTH)) return normal;
    const float3 at = (i.transform * float4(position_of(v), 1)).xyz, along = cloth_along(normal), across = cross(normal, along);
    const float slack = unpack_slack(v.tangent);
    return cloth_normal(normal, along, across, slack, cloth_lean(normal, slack, cloth_wind(at, f)), cloth_lean(normal, slack, cloth_wind(at + along * PH_CLOTH_STEP, f)),
                        cloth_lean(normal, slack, cloth_wind(at + across * PH_CLOTH_STEP, f)));
}

vertex float4 shadow_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device GpuVertex* vertices [[buffer(0)]],
                            const device GpuInstance* instances [[buffer(1)]], const device uint* visible [[buffer(2)]],
                            constant float4x4& matrix [[buffer(3)]], constant GpuFrame& f [[buffer(4)]]) {
    const device GpuInstance& i = instances[visible[iid]];
    if (i.flags & PH_CLOTH) return matrix * world_place(i, vertices[vid], f);
    return matrix * (i.transform * float4(position_of(vertices[vid]), 1));
}

// Starts a frame's shadow map from the kept one, before moving things are added.
struct KeptShadow {
    float depth [[depth(any)]];
};
fragment KeptShadow kept_shadow_fragment(float4 position [[position]], depth2d_array<float> kept [[texture(0)]], constant uint& slice [[buffer(0)]]) {
    return {kept.read(uint2(position.xy), slice)};
}

// Shadows of things with holes, such as hair.
struct HoleShadowVertex {
    float4 position [[position]];
    float2 uv;
    uint material [[flat]];
};
vertex HoleShadowVertex hole_shadow_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device GpuVertex* vertices [[buffer(0)]],
                                           const device GpuInstance* instances [[buffer(1)]], const device uint* visible [[buffer(2)]],
                                           constant float4x4& matrix [[buffer(3)]], constant GpuFrame& f [[buffer(4)]]) {
    const device GpuInstance& i = instances[visible[iid]];
    const device GpuVertex& v = vertices[vid];
    const float4 world = i.flags & PH_CLOTH ? world_place(i, v, f) : i.transform * float4(position_of(v), 1);
    return {matrix * world, float2(v.u, v.v), i.material};
}
inline float opacity_at(float2 uv, const device GpuMaterial& m, const device Picture* pictures) {
    return m.emissive_alpha.w * (m.colour_image ? pictures[m.colour_image - 1].image.sample(kPictureSampler, uv).w : 1.f);
}
fragment void hole_shadow_fragment(HoleShadowVertex in [[stage_in]], const device GpuMaterial* materials [[buffer(0)]], const device Picture* pictures [[buffer(3)]]) {
    const device GpuMaterial& m = materials[in.material];
    if (opacity_at(in.uv, m, pictures) < m.image_use.z) discard_fragment();
}

struct DepthVertex {
    float4 position [[position]];
    float3 normal;
    float2 uv;
    uint material [[flat]];
    uint flags [[flat]];
};
vertex DepthVertex depth_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device GpuVertex* vertices [[buffer(0)]],
                                const device GpuInstance* instances [[buffer(1)]], const device uint* visible [[buffer(2)]],
                                constant GpuFrame& f [[buffer(3)]]) {
    const device GpuInstance& i = instances[visible[iid]];
    const device GpuVertex& v = vertices[vid];
    DepthVertex out;
    out.position = f.view_projection * world_place(i, v, f);
    out.normal = (f.view * float4(world_normal(i, v, f), 0)).xyz;
    out.uv = float2(v.u, v.v);
    out.material = i.material;
    out.flags = i.flags;
    if (i.flags >> PH_GONE_SHIFT > 127) out.position = float4(0, 0, -1, 1);  // Hardly there any more, so it darkens nothing near it.
    return out;
}
fragment float2 depth_fragment(DepthVertex in [[stage_in]]) { return octahedral_encode(unit_or(in.normal, float3(0, 0, 1))); }
fragment float2 hole_depth_fragment(DepthVertex in [[stage_in]], bool front [[front_facing]], const device GpuMaterial* materials [[buffer(0)]],
                                    const device Picture* pictures [[buffer(3)]]) {
    const device GpuMaterial& m = materials[in.material];
    if (opacity_at(in.uv, m, pictures) < m.image_use.z || (!front && m.pattern.w > 0)) discard_fragment();
    return octahedral_encode(unit_or(seen_side(in.normal, front, in.flags), float3(0, 0, 1)));
}

vertex SurfaceVertex surface_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device GpuVertex* vertices [[buffer(0)]],
                                    const device GpuInstance* instances [[buffer(1)]], const device uint* visible [[buffer(2)]],
                                    constant GpuFrame& f [[buffer(3)]]) {
    const device GpuInstance& i = instances[visible[iid]];
    const device GpuVertex& v = vertices[vid];
    SurfaceVertex out;
    float4 world = world_place(i, v, f);
    out.position = (i.flags & PH_IN_HAND ? f.hand_view_projection : f.view_projection) * world;
    out.world = world.xyz;
    out.normal = world_normal(i, v, f);
    out.tangent = float4(normalize((i.transform * float4(unpack_direction(v.tangent), 0)).xyz), tangent_side(v.tangent));
    out.object = position_of(v) + float3(visible[iid] % 61) * 1.37f;
    out.object_normal = unpack_direction(v.normal);
    out.uv = float2(v.u, v.v);
    out.material = i.material;
    out.lamps = i.lamps;
    out.flags = i.flags;
    return out;
}

// Smooth noise and its slope (Quilez). Stands in for textures until real ones arrive.
inline float hash(float3 p) {
    p = 50 * fract(p * 0.3183099f + float3(0.71f, 0.113f, 0.419f));
    return -1 + 2 * fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
inline float4 noise_and_slope(float3 x) {
    float3 p = floor(x), w = fract(x);
    float3 u = w * w * w * (w * (w * 6 - 15) + 10), du = 30 * w * w * (w * (w - 2) + 1);
    float a = hash(p), b = hash(p + float3(1, 0, 0)), c = hash(p + float3(0, 1, 0)), d = hash(p + float3(1, 1, 0));
    float e = hash(p + float3(0, 0, 1)), f = hash(p + float3(1, 0, 1)), g = hash(p + float3(0, 1, 1)), h = hash(p + float3(1, 1, 1));
    float k0 = a, k1 = b - a, k2 = c - a, k3 = e - a, k4 = a - b - c + d, k5 = a - c - e + g, k6 = a - b - e + f;
    float k7 = -a + b + c - d + e - f - g + h;
    return float4(k0 + k1 * u.x + k2 * u.y + k3 * u.z + k4 * u.x * u.y + k5 * u.y * u.z + k6 * u.z * u.x + k7 * u.x * u.y * u.z,
                  du * float3(k1 + k4 * u.y + k6 * u.z + k7 * u.y * u.z, k2 + k5 * u.z + k4 * u.x + k7 * u.z * u.x,
                              k3 + k6 * u.x + k5 * u.y + k7 * u.x * u.y));
}

struct SurfaceLook {
    float3 base;
    float roughness;
    float3 bump;  // World-space tilt added to the normal.
};

// The finest grain fades out before it gets smaller than a pixel, and then costs nothing.
inline float4 fine_noise(float3 p, float amount) { return amount > 0 ? noise_and_slope(p) * amount : float4(0); }

inline SurfaceLook apply_pattern(const device GpuMaterial& m, SurfaceVertex in, float eye_distance, constant GpuFrame& f) {
    SurfaceLook s = {m.base_metallic.xyz, m.rough_coat.x, float3(0)};
    int kind = int(m.pattern.x);
    float scale = m.pattern.y, strength = m.pattern.z;
    float3 o = in.object;
    const float near = saturate(2 - eye_distance / 7);
    if (kind == PH_PATTERN_STRIPES) {
        float t = in.object.x * scale, w = fwidth(t);
        float edge = abs(fract(t) - 0.5f) - 0.25f;
        s.base = mix(s.base, m.second_wet.xyz, smoothstep(-w, w, edge));
    } else if (kind == PH_PATTERN_GRID) {
        float3 t = abs(fract(o * 4) - 0.5f);
        float3 w = fwidth(o * 4);
        float3 l = smoothstep(0.5f - w * 1.5f, 0.5f - w * 0.5f, t) * (1 - abs(in.object_normal));
        s.base *= 1 - 0.35f * max(l.x, max(l.y, l.z));
    } else if (kind == PH_PATTERN_WOOD) {
        bool flat_top = abs(in.object_normal.y) > 0.7f;
        float3 q = o * (flat_top ? float3(0.35f, 1, 4) : float3(4, 0.35f, 4)) * scale;
        float4 grain = noise_and_slope(q);
        float fine = fine_noise(q * 3.1f, near).x;
        float line = saturate(0.5f + 0.5f * grain.x + 0.25f * fine);
        s.base = mix(m.second_wet.xyz, s.base, 0.35f + 0.65f * line);
        s.roughness = saturate(s.roughness + 0.12f * (0.5f - line));
        s.bump = grain.yzw * (flat_top ? float3(0.1f, 0, 1) : float3(1, 0.1f, 1)) * 0.035f * strength;
    } else if (kind == PH_PATTERN_STONE) {
        float4 broad = noise_and_slope(o * scale), fine = fine_noise(o * scale * 3.7f, near);
        s.base *= 1 + strength * (0.10f * broad.x + 0.07f * fine.x);
        s.roughness = saturate(s.roughness + strength * 0.08f * broad.x);
        s.bump = (broad.yzw * 0.045f + fine.yzw * 0.045f) * strength;
        float wet = m.second_wet.w;
        if (wet > 0) {  // Water pools in the low parts: darker, and almost a mirror.
            float pool = wet * smoothstep(-0.35f, 0.25f, 0.2f - broad.x);
            s.base *= mix(1.f, 0.42f, pool);
            s.roughness = mix(s.roughness, 0.07f, pool);
            s.bump *= 1 - 0.93f * pool;
        }
    } else if (kind == PH_PATTERN_WATER) {  // A basin too small to see into. Pools are drawn by water_surface().
        float t = f.time_frame.x;
        float4 a = noise_and_slope(float3(in.world.x * 5 + t * 0.6f, t * 0.9f, in.world.z * 5));
        float4 b = noise_and_slope(float3(in.world.x * 11, t * 1.6f, in.world.z * 11 - t * 0.8f));
        s.bump = float3(a.y + b.y * 0.6f, 0, a.w + b.w * 0.6f) * 0.035f;
    }
    return s;
}

struct SurfaceTextures {
    depth2d_array<float> shadow [[texture(0)]];
    texture2d<float> occlusion [[texture(1)]];
    texture3d<float> air [[texture(2)]];
    texture3d<float> bounce_red [[texture(3)]];
    texture3d<float> bounce_green [[texture(4)]];
    texture3d<float> bounce_blue [[texture(5)]];
    texturecube<float> reflection [[texture(6)]];
    texture2d_array<float> fabrics [[texture(14)]];  // Those in between belong to effects, which are drawn in the same pass.
    sampler pictures [[sampler(0)]];  // As finely as the settings ask for.
};

// The occlusion image is half size. Take the neighbours that lie on the same surface.
inline float occlusion_at(float2 uv, float depth, texture2d<float> image) {
    constexpr sampler s(filter::nearest, address::clamp_to_edge);
    float2 size = float2(image.get_width(), image.get_height());
    float2 at = uv * size - 0.5f, part = fract(at);
    float2 centre = (floor(at) + 1) / size;
    float4 value = image.gather(s, centre, int2(0), component::x), z = image.gather(s, centre, int2(0), component::y);
    float4 bilinear = float4((1 - part.x) * part.y, part.x * part.y, part.x * (1 - part.y), (1 - part.x) * (1 - part.y));
    float4 weight = bilinear / (0.0005f + abs(z - depth) / depth) + 1e-5f;
    return dot(value, weight) / dot(weight, float4(1));
}

inline float3 reflection_from(float3 p, float3 r, float roughness, float3 local_light, SurfaceTextures t, constant GpuFrame& f) {
    constexpr sampler s(filter::linear, mip_filter::linear);
    float3 lo = f.reflection_min.xyz, hi = f.reflection_max.xyz;
    float3 d = r;
    if (all(p > lo - 0.3f) && all(p < hi + 0.3f)) {  // Bend the ray so reflections line up with the walls.
        float3 far_side = select(lo, hi, r > 0);
        float3 k = (far_side - p) / select(r, float3(1e-5f), abs(r) < 1e-5f);
        d = p + r * max(min(k.x, min(k.y, k.z)), 0.f) - f.reflection_centre.xyz;
    }
    float3 c = t.reflection.sample(s, d, level(roughness * 6)).xyz;
    // The image was taken in the open plaza. Dim it to match the light found here.
    float here = luminance(local_light), there = f.reflection_centre.w;
    return c * clamp(here / max(there, 1e-4f), 0.02f, 1.3f);
}

// How far below the surface of a pool a place is, or 0 outside. The walls of a pool count as inside.
inline float depth_in_water(float3 p, constant GpuFrame& f) {
    for (int i = 0; i < int(f.waters[0].w); ++i) {
        const float3 lo = f.waters[i * 2].xyz - float3(0.04f, 0.04f, 0.04f), hi = f.waters[i * 2 + 1].xyz + float3(0.04f, 0, 0.04f);
        if (all(p > lo) && all(p < hi)) return hi.y - p.y;
    }
    return 0;
}

// What is left of a colour once it has come from `at` to the camera, if some of the way is through water. The water
// itself is lit too, by the light at that place, so that far things turn into blue and not into black.
inline float3 through_water(float3 colour, float3 at, float3 light, constant GpuFrame& f) {
    float metres = 0;
    for (int i = 0; i < int(f.waters[0].w); ++i) metres += water_between(f.camera_near.xyz, at, f.waters[i * 2].xyz, f.waters[i * 2 + 1].xyz);
    if (metres <= 0) return colour;
    // In the open sea, whatever is too far to see takes one colour, so that no line shows where the floor ends.
    light = mix(light, f.open_average.xyz * 0.5f, smoothstep(20.f, 50.f, metres));
    return colour * water_leaves(metres) + light * float3(0.02f, 0.30f, 0.40f) * (1 - exp(-0.13f * metres));
}

// Candy and pearl paint, whose colour depends on where it is seen from.
inline float3 colour_from_here(float4 colour, const device GpuMaterial& m, float3 at, float3 normal, float3 view, constant GpuFrame& f) {
    const float3 seen = (f.view * float4(at, 1)).xyz;
    return shifted_colour(colour.xyz, int(m.shift[0].w), m.shift[0].xyz, m.shift[1].xyz, m.shift[2].xyz, m.shift[3].xyz, colour.w,
                          saturate(dot(normal, view)), (f.view * float4(normal, 0)).y, -seen.x / seen.z);
}

// What coloured chrome mirrors. See shifted_mirror().
inline float4 mirror_from_here(float alpha, const device GpuMaterial& m, float3 at, float3 normal, float3 view, constant GpuFrame& f) {
    const float3 seen = (f.view * float4(at, 1)).xyz;
    return shifted_mirror(int(m.shift[0].w), alpha, saturate(dot(normal, view)), (f.view * float4(normal, 0)).y, -seen.x / seen.z, -seen.y / seen.z);
}

inline float3 light_surface(SurfaceVertex in, const device GpuMaterial& m, SurfaceTextures t, const device GpuLight* lamps, constant GpuFrame& f,
                            const device Picture* pictures) {
    float3 to_eye = f.camera_near.xyz - in.world;
    // The GPU hands the fragment stage 1/w, not w.
    float eye_distance = length(to_eye), view_depth = 1 / in.position.w;
    SurfaceLook look = apply_pattern(m, in, eye_distance, f);
    float3 smooth_normal = unit_or(in.normal, to_eye / eye_distance);
    // Fade the fine bump out with distance, where it would only sparkle.
    float3 n = normalize(smooth_normal - (look.bump - smooth_normal * dot(look.bump, smooth_normal)) * saturate(1.4f - eye_distance * 0.05f));
    float metallic = m.base_metallic.w, crevice = 1;
    float3 glow = m.emissive_alpha.xyz;
    float3 own = 0;  // The bright of a mirror, which does not go with the lanterns.
    // The pictures of a painted weapon or glove hold more than others do. See Painted in render/paint.h.
    const bool painted = m.image_use.w > 0;
    float coat = m.rough_coat.y, coat_roughness = m.rough_coat.z;
    const Threads threads = m.fabric_image ? threads_at(in.uv, pictures[m.fabric_image - 1].image, t.fabrics, t.pictures) : Threads();
    if (m.colour_image) {
        float4 c = pictures[m.colour_image - 1].image.sample(t.pictures, in.uv);
        look.base *= painted && m.shift[0].w > 0 ? colour_from_here(c, m, in.world, smooth_normal, to_eye / eye_distance, f) : c.xyz;
        if (painted && int(m.shift[0].w) >= PH_SHIFT_CHROME) {  // A mirror shows less where there is less to mirror.
            const float here = luminance(bounce_average({t.bounce_red, t.bounce_green, t.bounce_blue}, in.world, f));
            const float4 mirror = mirror_from_here(c.w, m, in.world, smooth_normal, to_eye / eye_distance, f);
            look.base *= mirror.w;
            own = mirror.xyz * (0.3f + 0.7f * saturate(here / f.open_average.w));
        }
        if (painted && m.shift[1].w > 0) {
            const float here = luminance(bounce_average({t.bounce_red, t.bounce_green, t.bounce_blue}, in.world, f));
            look.base *= 1 - m.shift[1].w * c.w * smoothstep(0.3f, 0.8f, here / f.open_average.w);
        }
    }
    look.base *= threads.light;
    if (m.surface_image) {
        float4 s = pictures[m.surface_image - 1].image.sample(t.pictures, in.uv);
        if (painted) coat *= s.w;
        crevice = mix(1.f, s.x, m.image_use.y);
        look.roughness *= s.y;
        metallic *= s.z;
    }
    if (m.normal_image) {
        float4 picture = pictures[m.normal_image - 1].image.sample(t.pictures, in.uv);
        if (painted) coat_roughness *= picture.w;
        float3 q = picture.xyz * 2 - 1;
        q.xy -= threads.slope * q.z;
        // Exactly how baking tools expect it to be undone: neither direction is made unit length first.
        float3 up = cross(in.normal, in.tangent.xyz) * in.tangent.w;
        n = unit_or(in.tangent.xyz * (q.x * m.image_use.x) + up * (q.y * m.image_use.x) + in.normal * q.z, smooth_normal);
    }
    if (m.glow_image) glow *= pictures[m.glow_image - 1].image.sample(t.pictures, in.uv).xyz;

    Surface s;
    s.position = in.world;
    s.normal = n;
    s.coat_normal = painted ? smooth_normal : n;
    s.tangent = unit_or(in.tangent.xyz - n * dot(in.tangent.xyz, n), float3(0));
    s.view = to_eye / eye_distance;
    s.diffuse = mediump3(look.base * (1 - metallic));
    s.f0 = mediump3(mix(float3(0.04f), look.base, metallic));
    // Tight bevels seen from far away hold many angles in one pixel. Widen the highlight to match,
    // so edges glow steadily and never flicker.
    float3 dx = dfdx(smooth_normal), dy = dfdy(smooth_normal);
    float spread = min(0.5f * (dot(dx, dx) + dot(dy, dy)), 0.18f);
    float a2 = sq(sq(max(look.roughness, 0.045f)));
    s.roughness = sqrt(sqrt(saturate(a2 + spread)));
    s.anisotropy = m.rough_coat.w;
    s.coat = coat;
    s.coat_roughness = sqrt(sqrt(saturate(sq(sq(coat_roughness)) + spread)));
    s.sheen = mediump3(m.sheen.xyz);
    s.sheen_roughness = m.sheen.w;
    s.subsurface = mediump3(m.subsurface.xyz);
    s.subsurface_strength = m.subsurface.w;

    float2 uv = in.position.xy * f.screen.zw;
    float3 colour = glow * f.sun_colour.w + own;

    // Under water the sun is drawn into a net, and everything gets bluer and darker further down.
    const float deep = depth_in_water(in.world, f);
    float3 sun = f.sun_colour.xyz;
    // Sun.
    float facing = dot(smooth_normal, f.sun_direction.xyz);
    bool faces_sun = facing > -0.6f * s.subsurface_strength;
    float visible = sun_visible(faces_sun, in.world, smooth_normal, view_depth, in.position.xy, t.shadow, f);
    if (faces_sun && visible > 0) {
        if (deep > 0) {
            sun *= water_leaves(deep) * water_net(in.world.xz + f.sun_direction.xz * (0.75f * deep / max(f.sun_direction.y, 0.4f)), f.time_frame.x, deep);
        }
        colour += shade_light(s, f.sun_direction.xyz, sun, visible);
    }
    // Lamps.
    for (uint left = in.lamps; left != 0; left &= left - 1) {
        uint i = ctz(left);
        float3 to_lamp;
        float3 light = lamp_light(lamps[i], in.world, to_lamp) * f.lamp_power[i / 4][i % 4];
        if (light.x > 0.02f && (dot(n, to_lamp) > 0 || s.subsurface_strength > 0.01f)) colour += shade_light(s, to_lamp, light, 1);
    }

    // Muzzle flashes and bangs. They light every pixel near them, but only for a few frames. So they stop at walls, but
    // objects cast no shadows and there are no sharp highlights, which costs a tenth as much and does not show.
    if (f.time_frame.w > 0) {
        float3 flash = 0;
        for (uint i = 0; i < uint(f.time_frame.w); ++i) {
            // As lamp_light, without its early way out: every pixel here is near one.
            const half3 d = half3(f.flashes[i].position_radius.xyz - in.world);
            const half d2 = dot(d, d) + 0.001h, far = d2 * half(1 / (f.flashes[i].position_radius.w * f.flashes[i].position_radius.w)), window = saturate(1 - far * far);
            // Less than a hundredth of the light in a dark room is left out, or the walls would be looked up for nothing.
            const half3 bright = half3(f.flashes[i].colour.xyz);
            const half much = window * window * saturate(dot(half3(n), d) * rsqrt(d2)) / (d2 + 0.02h) - 0.02h / max(bright.x, 1.h);
            if (much > 0) {
                const float3 lit = float3(bright * (much * flash_passes(f.flashes[i], -d)));
                flash += lit * held_back(lit.x, f.flashes[i].colour.w);
            }
        }
        colour += flash * float3(s.diffuse + 0.5h * s.f0) / M_PI_F;
    }

    // Bounced light and sky, dimmed in corners and under objects.
    BounceLight bounce = {t.bounce_red, t.bounce_green, t.bounce_blue};
    // The player's own hands are not in the occlusion image, so only their stored occlusion counts.
    float ao = min(in.flags & PH_IN_HAND ? 1.f : occlusion_at(uv, view_depth, t.occlusion), crevice);
    if (m.image_use.z > 0) ao = mix(0.35f, 1.f, ao);  // Light finds its way between strands of hair, which that image takes for solid.
    float n_v = max(dot(n, s.view), 1e-3f);
    float3 around = bounce_light(bounce, in.world, n, f);
    float3 local_light = bounce_average(bounce, in.world + n * 0.3f, f);
    const float lift = room_lift(luminance(local_light), f.open_average.w);
    around *= lift;
    // The darkest corners get a little light from nowhere, so that nobody can hide in pure black.
    float3 least = f.open_average.xyz * 0.06f;
    around += least * saturate(1 - luminance(around) / luminance(least));
    // Light also bounces inside a pale crevice, so pale surfaces darken less.
    half3 a = 2.0404h * s.diffuse - 0.3324h, b = -4.7951h * s.diffuse + 0.6417h, c = 2.7552h * s.diffuse + 0.6903h;
    half dim = half(ao);
    half3 soft_ao = max(half3(dim), ((dim * a + b) * dim + c) * dim);
    float3 ambient = around * float3(s.diffuse * soft_ao);
    if (s.subsurface_strength > 0) ambient += bounce_light(bounce, in.world, -n, f) * float3(s.subsurface * s.diffuse * (0.25h * s.subsurface_strength)) * lift;
    float2 response = environment_response(s.roughness, n_v);
    float reflect_ao = saturate(pow(n_v + ao, exp2(-16 * float(s.roughness) - 1)) - 1 + ao);
    float3 r = reflect(-s.view, n);
    // Edge light on Hunters. It fades indoors, where nothing bright is behind them.
    if (in.flags & PH_HUNTER) {
        float open_air = saturate(luminance(local_light) / f.open_average.w);
        const float strands = m.image_use.z > 0 ? 0.35f : 1.f;  // Hair catches far more of it than a solid edge does.
        colour += shade_light(s, f.rim_direction.xyz, f.rim_colour.xyz, open_air * ao * strands);
    }
    // Whatever was just hit glows at its edges for a moment: a living Prop, a decoy and an ordinary object alike.
    if (uint struck = in.flags >> PH_STRUCK_SHIFT & 255) colour += hit_glow(n_v, float(struck) / 255);
    float3 mirrored = reflection_from(in.world, r, s.roughness, local_light, t, f) * lift;
    if (in.flags & PH_IN_HAND) {
        const float3 room = local_light / max(luminance(local_light), 1e-4f);  // The colour of the light here.
        const float3 soft = mix(float3(1), room, 0.5f) * (f.open_average.w * light_on_weapon(r.y) * f.rim_colour.w);
        mirrored += soft * saturate(1 - luminance(mirrored) / luminance(soft));
    }
    ambient += mirrored * (float3(s.f0) * response.x + response.y) * reflect_ao;
    float sheen_amount = max(s.sheen.x, max(s.sheen.y, s.sheen.z));
    if (sheen_amount > 0) ambient += float3(s.sheen) * around * (sheen_response(s.sheen_roughness, n_v) * ao);
    if (s.coat > 0) {
        float cf = (0.04f + 0.96f * fifth_power(1 - max(dot(s.coat_normal, s.view), 1e-3f))) * s.coat;
        ambient = ambient * (1 - cf) + reflection_from(in.world, reflect(-s.view, s.coat_normal), s.coat_roughness, local_light, t, f) * (cf * reflect_ao * lift);
    }
    if (deep > 0) ambient *= water_leaves(deep);
    colour += ambient;
    if (f.waters[0].w > 0) colour = through_water(colour, in.world, around, f);
    // The picture is kept at half precision, which cannot hold a glint thousands of times brighter than the sky.
    return through_air(min(colour, 4000.f), uv, view_depth, t.air, f);
}

struct ColourOut {
    half4 colour [[color(0)]];
};

fragment ColourOut surface_fragment(SurfaceVertex in [[stage_in]], const device GpuMaterial* materials [[buffer(0)]],
                                    const device GpuLight* lamps [[buffer(1)]], constant GpuFrame& f [[buffer(2)]], const device Picture* pictures [[buffer(3)]],
                                    SurfaceTextures t) {
    return {half4(half3(light_surface(in, materials[in.material], t, lamps, f, pictures)), 1)};
}

// The player's own weapon, arms and gloves. They are seen from both sides, because a glove is open at the wrist and shows
// its inside when that bends.
fragment ColourOut hand_fragment(SurfaceVertex in [[stage_in]], bool front [[front_facing]], const device GpuMaterial* materials [[buffer(0)]],
                                 const device GpuLight* lamps [[buffer(1)]], constant GpuFrame& f [[buffer(2)]], const device Picture* pictures [[buffer(3)]],
                                 SurfaceTextures t) {
    if (!front) in.normal = -in.normal;
    return {half4(half3(light_surface(in, materials[in.material], t, lamps, f, pictures)), 1)};
}

// For things with holes, such as hair. Opacity decides how many of a pixel's four samples are covered,
// which gives soft edges without sorting.
fragment ColourOut hole_fragment(SurfaceVertex in [[stage_in]], bool front [[front_facing]], const device GpuMaterial* materials [[buffer(0)]],
                                 const device GpuLight* lamps [[buffer(1)]], constant GpuFrame& f [[buffer(2)]], const device Picture* pictures [[buffer(3)]],
                                 SurfaceTextures t) {
    const device GpuMaterial& m = materials[in.material];
    float opacity = opacity_at(in.uv, m, pictures);
    const bool hair = (in.flags & PH_HUNTER) && m.colour_image;
    float covered = hair ? hair_cover(opacity, m.image_use.z, in.uv * pictures[m.colour_image - 1].image.get_width()) : hole_cover(opacity, m.image_use.z);
    if (covered <= 0.02f || (!front && m.pattern.w > 0)) discard_fragment();
    if (m.image_use.z <= 0) in.normal = seen_side(in.normal, front, in.flags);
    return {half4(half3(light_surface(in, m, t, lamps, f, pictures)), half(covered))};
}

// How many of a pixel's four samples a fading object covers. The pattern repeats every 4 x 4 pixels, which gives 64 steps
// and dots too fine to notice in a tenth of a second.
inline uint fading_samples(float2 pixel, uint flags) {
    constexpr uchar kOrder[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
    uint2 at = uint2(pixel) & 3;
    float share = 1 - float(flags >> PH_GONE_SHIFT) / 255;
    uint count = uint(share * 4 + (float(kOrder[at.y * 4 + at.x]) + 0.5f) / 16), turn = (at.x + at.y * 2) & 3;
    uint mask = (1u << min(count, 4u)) - 1;
    return ((mask << turn) | (mask >> (4 - turn))) & 15;
}
struct FadingSamples {
    uint samples [[sample_mask]];
};
// For anything between the camera and what it looks at, on its way out of the picture or back. Several such things often
// stand in front of one another, and each fills most of the picture. So the first step only finds out which is nearest
// in each sample, and the second lights that one alone.
fragment FadingSamples fading_first_fragment(SurfaceVertex in [[stage_in]], bool front [[front_facing]], const device GpuMaterial* materials [[buffer(0)]],
                                             const device Picture* pictures [[buffer(3)]]) {
    const device GpuMaterial& m = materials[in.material];
    const uint samples = fading_samples(in.position.xy, in.flags);
    if (samples == 0 || (m.image_use.z > 0 && opacity_at(in.uv, m, pictures) < m.image_use.z) || (!front && m.pattern.w > 0)) discard_fragment();
    return {samples};
}
fragment ColourOut fading_fragment(SurfaceVertex in [[stage_in]], bool front [[front_facing]], const device GpuMaterial* materials [[buffer(0)]],
                                   const device GpuLight* lamps [[buffer(1)]], constant GpuFrame& f [[buffer(2)]], const device Picture* pictures [[buffer(3)]],
                                   SurfaceTextures t) {
    in.normal = seen_side(in.normal, front, in.flags);
    return {half4(half3(light_surface(in, materials[in.material], t, lamps, f, pictures)), 1)};
}

// The surface of a pool, from above or from below. What lies behind it is already in the picture, coloured by the water
// on the way. Here only what the surface mirrors is laid over it: little from above, everything from below at a slant.
inline ColourOut water_surface(SurfaceVertex in, SurfaceTextures t, constant GpuFrame& f) {
    const float3 to_eye = f.camera_near.xyz - in.world;
    const float eye_distance = length(to_eye), view_depth = 1 / in.position.w, seconds = f.time_frame.x;
    const float3 view = to_eye / eye_distance;
    const bool below = in.normal.y < 0;
    float twist;
    float2 lean = water_shape(in.world.xz, seconds, twist).xy * 0.42f;
    const float near = saturate(1.6f - eye_distance / 9);
    if (near > 0) {  // Small ripples, which would only sparkle further away.
        const float4 fine = noise_and_slope(float3(in.world.x * 5.5f + seconds * 0.5f, seconds * 1.1f, in.world.z * 5.5f - seconds * 0.4f));
        lean += fine.yw * (0.020f * near);
    }
    lean /= 1 + eye_distance * 0.03f;  // From far away many waves fall into one pixel, and what is left of them is flatter.
    const float3 n = normalize(float3(-lean.x, 1, -lean.y)) * (below ? -1.f : 1.f);
    const float straight = max(dot(n, view), 0.02f);
    float mirrors = water_mirrors(straight, below);
    float3 r = reflect(-view, n);
    r.y = below ? min(r.y, -0.02f) : max(r.y, 0.02f);
    BounceLight bounce = {t.bounce_red, t.bounce_green, t.bounce_blue};
    const float3 local_light = bounce_average(bounce, in.world + float3(0, below ? -0.3f : 0.3f, 0), f);
    const float lift = room_lift(luminance(local_light), f.open_average.w);
    float3 colour = reflection_from(in.world, r, 0.12f, local_light, t, f) * lift;
    if (below) {
        // The mirrored floor is as far below as the pool is deep, seen through all that water.
        colour = colour * water_leaves(4) + local_light * lift * float3(0.02f, 0.30f, 0.40f) * 0.45f;
        colour = through_water(colour, in.world, local_light * lift, f);
    } else {
        // The sun in the water is broken into small sparkles by ripples too fine to see otherwise. Without them it would lie
        // there in large white patches.
        const float2 at = float2(0.8f * in.world.x - 0.6f * in.world.z, 0.6f * in.world.x + 0.8f * in.world.z) * 16;
        const float2 finer = float2(0.6f * in.world.x + 0.8f * in.world.z, 0.6f * in.world.z - 0.8f * in.world.x) * 39;
        const float2 rough = noise_and_slope(float3(at.x + seconds * 1.3f, seconds * 2.1f, at.y - seconds * 1.1f)).yw * 0.050f +
                             noise_and_slope(float3(finer.x - seconds * 1.7f, seconds * 3.3f, finer.y + seconds * 1.9f)).yw * 0.040f;
        const float2 broken = lean + rough * near;
        const float glint = pow(saturate(dot(reflect(-view, normalize(float3(-broken.x, 1, -broken.y))), f.sun_direction.xyz)), mix(1400.f, 2600.f, near));
        if (glint > 0.001f) colour += f.sun_colour.xyz * (glint * 90 * sun_visible(true, in.world, float3(0, 1, 0), view_depth, in.position.xy, t.shadow, f));
    }
    return {half4(half3(through_air(min(colour, 4000.f), in.position.xy * f.screen.zw, view_depth, t.air, f)), half(mirrors))};
}

fragment ColourOut glass_fragment(SurfaceVertex in [[stage_in]], const device GpuMaterial* materials [[buffer(0)]],
                                  const device GpuLight* lamps [[buffer(1)]], constant GpuFrame& f [[buffer(2)]], const device Picture* pictures [[buffer(3)]],
                                  SurfaceTextures t) {
    const device GpuMaterial& m = materials[in.material];
    if (int(m.pattern.x) == PH_PATTERN_WATER) return water_surface(in, t, f);
    float3 colour = light_surface(in, m, t, lamps, f, pictures);
    float edge = pow(1 - saturate(abs(dot(unit_or(in.normal, float3(0)), normalize(f.camera_near.xyz - in.world)))), 2.5f);
    // Where its picture has nothing, there is nothing to reflect either, as past the rim of a puddle.
    const float there = m.colour_image ? pictures[m.colour_image - 1].image.sample(kPictureSampler, in.uv).w : 1.f;
    float alpha = there * mix(m.emissive_alpha.w, 0.95f, edge);
    return {half4(half3(colour), half(alpha * (1 - float(in.flags >> PH_GONE_SHIFT) / 255)))};
}

struct SkyVertex {
    float4 position [[position]];
    float2 ndc;
};
vertex SkyVertex sky_vertex(uint vid [[vertex_id]]) {
    float2 p = float2((vid << 1) & 2, vid & 2) * 2 - 1;
    return {float4(p, 0, 1), p};
}
fragment ColourOut sky_fragment(SkyVertex in [[stage_in]], constant GpuFrame& f [[buffer(2)]], texture3d<float> air [[texture(2)]]) {
    float4 far_point = f.inverse_view_projection * float4(in.ndc, 0.0001f, 1);
    float3 d = normalize(far_point.xyz / far_point.w - f.camera_near.xyz);
    float3 c = sky(d, f);
    c += f.sun_colour.xyz * 14 * smoothstep(0.99985f, 0.99996f, dot(d, f.sun_direction.xyz));
    if (f.waters[0].w > 0) c = through_water(c, f.camera_near.xyz + d * 200, f.open_average.xyz * 0.5f, f);
    return {half4(half3(through_air(c, in.position.xy * f.screen.zw, f.air.w, air, f)), 1)};
}

// Runs in tile memory at the end of the main pass, so the four samples per pixel never leave the
// chip. Very bright samples count for less, which keeps sunlit edges smooth.
struct ColourBlock {
    half4 colour [[color(0)]];
};
kernel void resolve_tile(imageblock<ColourBlock, imageblock_layout_implicit> block, ushort2 at [[thread_position_in_threadgroup]],
                         ushort2 pixel [[thread_position_in_grid]], texture2d<half, access::write> out [[texture(0)]]) {
    if (pixel.x >= out.get_width() || pixel.y >= out.get_height()) return;
    half3 sum = 0;
    half weights = 0;
    for (ushort s = 0; s < 4; ++s) {
        half3 c = block.read(at, s, imageblock_data_rate::sample).colour.rgb;
        half w = 1 / (1 + max(c.r, max(c.g, c.b)));
        sum += c * w;
        weights += w;
    }
    out.write(half4(sum / weights, 1), pixel);
}
