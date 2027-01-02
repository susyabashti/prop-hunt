// The large Hunter on the screen for choosing one: a shadow, the Hunter with their weapon, and the ground they stand
// on. The light is worked out in render/stage.h. The result is see-through, and lies between the backdrop and the menu.
#include "common.h"
#include "fabric.h"
#include "render/paint.h"
#include "render/stage.h"

struct StageVertex {
    float4 position [[position]];
    float3 world;
    float3 normal;
    float4 tangent;  // w is the side the third direction is on.
    float2 uv;
};
vertex StageVertex stage_vertex(uint vid [[vertex_id]], const device GpuVertex* vertices [[buffer(0)]], constant float4x4& place [[buffer(1)]],
                                constant GpuStage& g [[buffer(2)]]) {
    const device GpuVertex& v = vertices[vid];
    const float4 world = place * float4(v.px, v.py, v.pz, 1);
    return {g.view_projection * world, world.xyz, normalize(turn_normal(place, unpack_direction(v.normal))),
            float4(normalize((place * float4(unpack_direction(v.tangent), 0)).xyz), tangent_side(v.tangent)), float2(v.u, v.v)};
}

struct StageShadowVertex {
    float4 position [[position]];
    float2 uv;
};
vertex StageShadowVertex stage_shadow_vertex(uint vid [[vertex_id]], const device GpuVertex* vertices [[buffer(0)]], constant float4x4& place [[buffer(1)]],
                                             constant GpuStage& g [[buffer(2)]]) {
    const device GpuVertex& v = vertices[vid];
    const float3 q = (g.shadow * (place * float4(v.px, v.py, v.pz, 1))).xyz;
    return {float4(q.x * 2 - 1, 1 - q.y * 2, q.z, 1), float2(v.u, v.v)};
}

inline float stage_opacity(float2 uv, constant GpuMaterial& m, texture2d<float> colour) {
    return m.emissive_alpha.w * (m.colour_image ? colour.sample(kPictureSampler, uv).w : 1.f);
}
fragment void stage_shadow_fragment(StageShadowVertex in [[stage_in]], constant GpuMaterial& m [[buffer(0)]], texture2d<float> colour [[texture(0)]]) {
    if (stage_opacity(in.uv, m, colour) < m.image_use.z) discard_fragment();
}

struct StageTextures {
    texture2d<float> colour [[texture(0)]];
    texture2d<float> surface [[texture(1)]];
    texture2d<float> normal [[texture(2)]];
    texture2d<float> glow [[texture(3)]];
    depth2d<float> shadow [[texture(4)]];
    texture2d<float> fabric [[texture(6)]];
    texture2d_array<float> fabrics [[texture(7)]];
    texture2d_array<float> around [[texture(5)]];  // One for each roughness, see render/surroundings.h.
};

inline float stage_sunlit(float3 q, float wide, int points, float2 pixel, depth2d<float> shadow) {
    constexpr sampler s(filter::linear, address::clamp_to_edge, compare_func::less_equal);
    const float spin = 2 * M_PI_F * screen_noise(pixel);
    float lit = 0;
    for (int i = 0; i < points; ++i) lit += shadow.sample_compare(s, q.xy + stage_spread(i, points, spin) * wide, q.z);
    return lit / points;
}

inline float3 stage_mirrored(float3 direction, float roughness, texture2d_array<float> around) {
    constexpr sampler s(filter::linear, s_address::repeat, t_address::clamp_to_edge);
    const float layer = saturate(roughness) * (PH_STAGE_ROUGHNESSES - 1), low = min(floor(layer), float(PH_STAGE_ROUGHNESSES - 2));
    const float2 at = stage_place(direction);
    return mix(around.sample(s, at, uint(low), level(0)).xyz, around.sample(s, at, uint(low) + 1, level(0)).xyz, layer - low);
}

// What the camera sees at one point, as a display shows it.
inline float3 stage_seen(StageVertex in, bool front, constant GpuMaterial& m, constant GpuStage& g, StageTextures t) {
    // Everything is drawn from both sides, because clothes show their inside. Hair keeps its direction, or strands seen
    // from behind would be dark.
    if (!front && m.image_use.z <= 0) in.normal = -in.normal;
    const float3 view = normalize(g.eye.xyz - in.world), smooth_normal = unit_or(in.normal, view);
    float3 n = smooth_normal, base = m.base_metallic.xyz, glow = m.emissive_alpha.xyz;
    float metallic = m.base_metallic.w, roughness = m.rough_coat.x, crevice = 1, coat = m.rough_coat.y, coat_roughness = m.rough_coat.z;
    // The pictures of a painted weapon hold more than others do. See Painted in render/paint.h.
    const bool painted = m.image_use.w > 0;
    if (m.colour_image) {
        const float4 c = t.colour.sample(kPictureSampler, in.uv);
        const float2 seen = in.world.xz - g.eye.xz, right = g.across.xz;
        base *= painted && m.shift[0].w > 0 ? shifted_colour(c.xyz, int(m.shift[0].w), m.shift[0].xyz, m.shift[1].xyz, m.shift[2].xyz, m.shift[3].xyz, c.w,
                                                             saturate(dot(smooth_normal, view)), smooth_normal.y, dot(seen, right) / dot(seen, float2(right.y, -right.x)))
                                            : c.xyz;
        if (painted) {
            const float ahead = dot(seen, float2(right.y, -right.x));
            const float4 mirror = shifted_mirror(int(m.shift[0].w), c.w, saturate(dot(smooth_normal, view)), smooth_normal.y, dot(seen, right) / ahead,
                                                 (in.world.y - g.eye.y) / ahead);
            base *= mirror.w;
            glow += mirror.xyz;
        }
    }
    const Threads threads = m.fabric_image ? threads_at(in.uv, t.fabric, t.fabrics, kPictureSampler) : Threads();
    base *= threads.light;
    if (m.surface_image) {
        const float4 s = t.surface.sample(kPictureSampler, in.uv);
        if (painted) coat *= s.w;
        crevice = mix(1.f, s.x, m.image_use.y);
        roughness *= s.y;
        metallic *= s.z;
    }
    if (m.normal_image) {
        const float4 picture = t.normal.sample(kPictureSampler, in.uv);
        if (painted) coat_roughness *= picture.w;
        float3 q = picture.xyz * 2 - 1;
        q.xy -= threads.slope * q.z;
        const float3 up = cross(in.normal, in.tangent.xyz) * in.tangent.w;
        n = unit_or(in.tangent.xyz * (q.x * m.image_use.x) + up * (q.y * m.image_use.x) + in.normal * q.z, smooth_normal);
    }
    if (m.glow_image) glow *= t.glow.sample(kPictureSampler, in.uv).xyz;

    Surface s;
    s.position = in.world;
    s.normal = n;
    s.coat_normal = painted ? smooth_normal : n;
    s.tangent = unit_or(in.tangent.xyz - n * dot(in.tangent.xyz, n), float3(0));
    s.view = view;
    s.diffuse = mediump3(base * (1 - metallic));
    s.f0 = mediump3(mix(float3(0.04f), base, metallic));
    // As light_surface() in surface.metal: tight bevels hold many angles in one pixel, so the highlight gets wider.
    const float3 dx = dfdx(smooth_normal), dy = dfdy(smooth_normal), bump_dx = dfdx(n), bump_dy = dfdy(n);
    const float spread = min(0.5f * (dot(dx, dx) + dot(dy, dy)), 0.18f);
    // The fine grooves of a weapon would glitter as it turns.
    const float bumps = painted ? min(0.5f * (dot(bump_dx, bump_dx) + dot(bump_dy, bump_dy)), 0.18f) : 0;
    s.roughness = sqrt(sqrt(saturate(sq(sq(max(roughness, 0.045f))) + max(spread, bumps))));
    s.anisotropy = m.rough_coat.w;
    s.coat = coat;
    s.coat_roughness = sqrt(sqrt(saturate(sq(sq(max(coat_roughness, 0.045f))) + spread)));
    s.sheen = mediump3(m.sheen.xyz);
    s.sheen_roughness = m.sheen.w;
    s.subsurface = mediump3(m.subsurface.xyz);
    s.subsurface_strength = m.subsurface.w;

    float3 q = (g.shadow * float4(in.world + smooth_normal * 0.012f, 1)).xyz;
    q.z -= 0.0004f;
    const float sunlit = stage_sunlit(q, 3.5f / t.shadow.get_width(), 16, in.position.xy, t.shadow);
    const float3 coated = coat > 0 ? stage_mirrored(reflect(-view, s.coat_normal), s.coat_roughness, t.around) : float3(0);
    return stage_display(glow + stage_colour(s, g, sunlit, crevice, stage_mirrored(reflect(-view, n), s.roughness, t.around), coated));
}

fragment float4 stage_fragment(StageVertex in [[stage_in]], bool front [[front_facing]], constant GpuMaterial& m [[buffer(0)]], constant GpuStage& g [[buffer(1)]],
                               StageTextures t) {
    return float4(stage_seen(in, front, m, g, t), 1);
}

// For hair. Opacity decides how many of a pixel's four samples are covered, and then those are solid.
fragment float4 stage_hole_fragment(StageVertex in [[stage_in]], bool front [[front_facing]], constant GpuMaterial& m [[buffer(0)]], constant GpuStage& g [[buffer(1)]],
                                    StageTextures t) {
    const float opacity = stage_opacity(in.uv, m, t.colour);
    const float covered = m.colour_image ? hair_cover(opacity, m.image_use.z, in.uv * t.colour.get_width()) : hole_cover(opacity, m.image_use.z);
    if (covered <= 0.02f || (!front && m.pattern.w > 0)) discard_fragment();  // As in a match: some hair is only there from its front.
    return float4(stage_seen(in, front, m, g, t), covered);
}

// The ground is only there to be in the shade. The backdrop has its cobbles.
struct StageGroundVertex {
    float4 position [[position]];
    float3 world;
};
vertex StageGroundVertex stage_ground_vertex(uint vid [[vertex_id]], constant GpuStage& g [[buffer(2)]]) {
    const float3 world = float3(vid & 1 ? 1.5f : -1.5f, 0, vid & 2 ? 1.5f : -1.5f);
    return {g.view_projection * float4(world, 1), world};
}
fragment float4 stage_ground_fragment(StageGroundVertex in [[stage_in]], constant GpuStage& g [[buffer(1)]], depth2d<float> shadow [[texture(4)]]) {
    float3 q = (g.shadow * float4(in.world, 1)).xyz;
    q.z -= 0.001f;
    const float shade = stage_ground(g, in.world, stage_sunlit(q, stage_ground_blur(in.world), PH_STAGE_GROUND_POINTS, in.position.xy, shadow));
    return float4(stage_ground_colour() * shade, shade);
}
