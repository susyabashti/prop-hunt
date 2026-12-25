// Smoke, flames, sparkles, splashes and bullet marks: everything in Scene::sprites. This file only puts the
// squares in place and gathers the light on them. How each one looks is in render/sprites.h, and why there are three
// layers is in render/billow.h.
#include "common.h"
#include "render/sprites.h"

// Each layer has its own copy of the shaders, with only the kinds it can hold.
constant int kLayer [[function_constant(0)]];
constant constexpr int kFlat = 0, kSmoke = 1;  // And 2 for sharp things.

struct SpriteVertex {
    float4 position [[position]];
    float2 p;                   // From -1 to 1 across the square.
    float away;                 // How far it is from the eye, along the view.
    float3 sun;                 // Dimmed at each corner by itself, so a shadow can fall across a puff.
    float4 air;                 // The light of the air in front of it, and how much shines through that.
    float3 to_sun [[flat]];
    float3 up [[flat]];
    float3 above [[flat]];
    float3 below [[flat]];
    float3 to_flash [[flat]];
    float3 flash [[flat]];
    float blur [[flat]];        // Which size of the billow picture fits.
    uint which [[flat]];
};

inline float3 seen_from(SpriteFrame s, float3 d) { return float3(dot(s.right, d), dot(s.up, d), dot(s.front, d)); }

inline void add_lamp(GpuLight lamp, float power, float3 at, thread float3& way, thread float3& light) {
    float3 to_lamp;
    const float3 one = lamp_light(lamp, at, to_lamp) * power;
    if (one.x + one.y + one.z <= 0) return;
    way += to_lamp * luminance(one);
    light += one;
}

vertex SpriteVertex sprite_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device GpuSprite* sprites [[buffer(0)]],
                                  const device GpuLight* lamps [[buffer(1)]], constant GpuFrame& f [[buffer(3)]], constant float& step [[buffer(4)]],
                                  depth2d_array<float> shadow [[texture(0)]], texture3d<float> air [[texture(2)]],
                                  texture3d<float> bounce_red [[texture(3)]], texture3d<float> bounce_green [[texture(4)]],
                                  texture3d<float> bounce_blue [[texture(5)]]) {
    const GpuSprite s = sprites[iid];
    const int kind = int(s.look.x);
    const float3 eye = f.camera_near.xyz, middle = s.at_size.xyz;
    const SpriteFrame frame = sprite_frame(s, eye, float3(f.view[0][0], f.view[1][0], f.view[2][0]), float3(f.view[0][1], f.view[1][1], f.view[2][1]));
    // Eight corners fit round things more closely than four. Those that follow a direction do fill a whole rectangle.
    constexpr float kIn = 0.41421356f;
    constexpr float2 corners[8] = {{-kIn, -1}, {kIn, -1}, {-1, -kIn}, {1, -kIn}, {-1, kIn}, {1, kIn}, {-kIn, 1}, {kIn, 1}};
    const float2 p = (sprite_follows(kind) ? sign(corners[vid]) : corners[vid]) * sprite_reach(kind, s.glow.w, s.look.y);
    const float3 across = frame.right * (p.x * frame.half_size.x) + frame.up * (p.y * frame.half_size.y), at = middle + across;

    SpriteVertex out;
    out.position = f.view_projection * float4(at, 1);
    out.p = p;
    out.away = out.position.w;
    out.which = iid;
    const float middle_away = max((f.view_projection * float4(middle, 1)).w, 0.05f);
    // Only the depth changes here, never the place on the screen.
    if (kLayer == kSmoke) out.position.z = 0.5f * out.position.w;  // Nothing is tested against it.
    // Things that lie flat come a little closer, so that they do not sink into what they lie on.
    else if (kLayer == kFlat) out.position.z /= max(1 - 0.004f - 0.012f / max(out.away, 0.05f), 0.5f);
    else out.position.z /= clamp(1 - sprite_bulge(kind, float2(0), s.at_size.w) / middle_away, min(1.f, 1.5f * f.camera_near.w / middle_away), 1.f);

    const float3 lifted = kLayer == kFlat ? s.along.xyz * 0.04f : float3(0);
    float lit = 0;
    for (int i = 1; i <= 3; ++i) lit += sun_visible_hard(middle + across * (0.3f * float(i)) + lifted, max(out.away, 0.f), shadow, f);
    out.sun = f.sun_colour.xyz * (lit / 3);
    out.to_sun = seen_from(frame, f.sun_direction.xyz);
    out.up = seen_from(frame, float3(0, 1, 0));
    const BounceLight bounce = {bounce_red, bounce_green, bounce_blue};
    const float3 least = f.open_average.xyz * 0.03f;  // As surfaces get in the darkest corners.
    out.above = max(bounce_light(bounce, middle, float3(0, 1, 0), f), least);
    out.below = max(bounce_light(bounce, middle, float3(0, -1, 0), f), least);

    float3 way = 0, light = 0;
    for (uint i = 0; i < uint(f.time_frame.w); ++i) add_lamp(f.flashes[i], 1, middle, way, light);
    for (uint i = 0; i < uint(f.time_frame.z); ++i) add_lamp(lamps[i], f.lamp_power[i / 4][i % 4], middle, way, light);
    out.to_flash = seen_from(frame, unit_or(way, float3(0, 1, 0)));
    out.flash = light / M_PI_F;

    constexpr sampler smooth_sampler(filter::linear, address::clamp_to_edge);
    const float2 on_screen = float2(out.position.x, -out.position.y) / max(out.away, 0.05f) * 0.5f + 0.5f;
    out.air = air.sample(smooth_sampler, float3(on_screen, saturate(air_slice(out.away, f))), level(0));

    // A square shows about a third of the picture from its middle to its side.
    const float points = s.at_size.w * f.projection[1][1] / middle_away * 0.5f * f.screen.y / (kLayer == kSmoke ? step : 1.f);
    out.blur = max(log2(256 * 0.32f / max(points, 1.f)), 0.f);
    return out;
}

inline float4 billow_at(SpriteVertex in, GpuSprite s, texture2d<float> billow) {
    constexpr sampler repeats(filter::linear, mip_filter::linear, address::repeat);
    float4 b = billow.sample(repeats, billow_place(in.p, s.look.z, s.look.y), level(in.blur));
    b.xy = b.xy * 2 - 1;
    return b;
}
inline SpriteLight light_on(SpriteVertex in) { return {in.to_sun, in.sun, in.up, in.above, in.below, in.to_flash, in.flash}; }
inline float3 seen_through_air(SpriteVertex in, float4 c) { return min(c.xyz, 4000.f) * in.air.w + in.air.xyz * c.w; }

struct SpriteOut {
    half4 colour [[color(0)]];
};

// --- What lies flat, and sharp things. In the main pass ---

fragment SpriteOut sprite_fragment(SpriteVertex in [[stage_in]], const device GpuSprite* sprites [[buffer(4)]], constant GpuFrame& f [[buffer(2)]],
                                   depth2d<float> depth [[texture(7)]], texture2d<float> billow [[texture(8)]]) {
    const GpuSprite s = sprites[in.which];
    const int kind = int(s.look.x);
    const float wear = s.look.y, seed = s.look.z;
    const float3 glow = s.glow.xyz;
    if (kLayer == kFlat) {
        float4 c;
        if (kind == PH_SPRITE_RIPPLE) c = shade_ripple(in.p, billow_at(in, s, billow), s.colour, wear, light_on(in));
        else if (kind == PH_SPRITE_SPOT) c = shade_spot(in.p, billow_at(in, s, billow), s.colour, wear, light_on(in));
        else if (kind == PH_SPRITE_SHOCK) c = shade_shock(in.p, billow_at(in, s, billow), glow, s.colour.w, wear);
        else c = shade_mark(in.p, billow_at(in, s, billow), s.colour, s.glow.x, s.glow.y, seed, wear, light_on(in));
        return {half4(half3(seen_through_air(in, c)), half(c.w))};
    }
    float4 c;
    if (kind == PH_SPRITE_GLINT) c = shade_glint(in.p, glow, wear);
    else if (kind == PH_SPRITE_DROP) c = shade_drop(in.p, s.colour, light_on(in));
    else if (kind == PH_SPRITE_STREAK) c = shade_streak(in.p, glow, wear);
    else if (kind == PH_SPRITE_TONGUE) c = shade_tongue(in.p, billow_at(in, s, billow), glow, wear);
    else c = shade_flare(in.p, billow_at(in, s, billow), glow, s.colour.x, seed, wear);
    c *= s.glow.w;  // What the smoke in front of it lets through.
    if (kind == PH_SPRITE_GLINT || kind == PH_SPRITE_DROP) {
        constexpr sampler nearest(filter::nearest, address::clamp_to_edge);
        const float behind = f.camera_near.w / max(depth.sample(nearest, in.position.xy * f.screen.zw), 1e-6f);
        c *= sprite_fade(kind, s.at_size.w, max(behind - in.away + sprite_bulge(kind, in.p, s.at_size.w), 0.f), in.away);
    }
    return {half4(half3(seen_through_air(in, c)), half(c.w))};
}

// --- Smoke, in its own smaller picture ---

// The depth that one point of the smaller picture stands for. Points take turns to go by the nearest and by the
// farthest thing they cover, so that something thin in front of the smoke is known to some of them.
inline float smoke_depth(uint2 at, float step, depth2d<float> depth) {
    if (step < 2.5f) return depth.read(min(at, uint2(depth.get_width() - 1, depth.get_height() - 1)));
    constexpr sampler nearest(filter::nearest, address::clamp_to_edge);
    const float4 z = depth.gather(nearest, (float2(at) + 0.5f) * (step * 0.5f) / float2(depth.get_width(), depth.get_height()));
    return (at.x ^ at.y) & 1 ? max(max(z.x, z.y), max(z.z, z.w)) : min(min(z.x, z.y), min(z.z, z.w));
}

// The nearest is drawn first and `before` holds what is there so far, so each adds what still shows through.
fragment SpriteOut smoke_fragment(SpriteVertex in [[stage_in]], half4 before [[color(0)]], const device GpuSprite* sprites [[buffer(4)]],
                                  constant GpuFrame& f [[buffer(2)]], constant float& step [[buffer(5)]], depth2d<float> depth [[texture(7)]],
                                  texture2d<float> billow [[texture(8)]]) {
    if (before.w > 0.99h) return {before};
    const GpuSprite s = sprites[in.which];
    const int kind = int(s.look.x);
    const float behind = f.camera_near.w / max(smoke_depth(uint2(in.position.xy), step, depth), 1e-6f), gap = behind - in.away + sprite_bulge(kind, in.p, s.at_size.w);
    if (gap <= 0) return {before};
    float4 c;
    if (kind == PH_SPRITE_PUFF) c = shade_puff(in.p, billow_at(in, s, billow), s.colour, s.glow.w, s.look.y, light_on(in));
    else if (kind == PH_SPRITE_WISP) c = shade_wisp(in.p, billow_at(in, s, billow), s.colour, s.look.y, light_on(in));
    else if (kind == PH_SPRITE_GLOW) c = shade_glow(in.p, s.glow.xyz, s.look.y);
    else c = shade_flare(in.p, billow_at(in, s, billow), s.glow.xyz, s.colour.x, s.look.z, s.look.y);
    c *= sprite_fade(kind, s.at_size.w, gap, in.away);
    return {before + half4(half3(seen_through_air(in, c)), half(c.w)) * (1 - before.w)};
}

// Puts that picture over the main one.
struct SmokeArea {
    float2 from, to;  // In pixels.
    float step;
};
struct OverVertex {
    float4 position [[position]];
};
vertex OverVertex smoke_over_vertex(uint vid [[vertex_id]], constant SmokeArea& area [[buffer(0)]], constant GpuFrame& f [[buffer(3)]]) {
    const float2 at = select(area.from, area.to, bool2(vid & 1, vid >> 1)) * f.screen.zw;
    return {float4(at.x * 2 - 1, 1 - at.y * 2, 0.4999f, 1)};  // Behind the player's own hands, in front of everything else.
}
fragment SpriteOut smoke_over_fragment(OverVertex in [[stage_in]], constant GpuFrame& f [[buffer(2)]], constant SmokeArea& area [[buffer(5)]],
                                       depth2d<float> depth [[texture(7)]], texture2d<half> smoke [[texture(9)]]) {
    constexpr sampler smooth_sampler(filter::linear, address::clamp_to_edge);
    constexpr sampler nearest(filter::nearest, address::clamp_to_edge);
    const float2 place = in.position.xy / area.step, size = float2(smoke.get_width(), smoke.get_height());
    const half4 blended = smoke.sample(smooth_sampler, place / size);
    if (all(blended == 0)) return {half4(0)};
    // Take the points that lie on the same surface as this pixel, or smoke would spill over whatever stands in front.
    const float here = depth.sample(nearest, in.position.xy * f.screen.zw);
    const float2 corner = floor(place - 0.5f), part = place - 0.5f - corner;
    const uint2 last = uint2(ceil(f.screen.xy / area.step)) - 1;
    half4 sum = 0;
    float weights = 0;
    for (uint i = 0; i < 4; ++i) {
        const float2 step_by = float2(i & 1, i >> 1);
        const uint2 at = min(uint2(max(corner + step_by, 0.f)), last);
        const float2 share = mix(1 - part, part, step_by);
        const float weight = (share.x * share.y + 1e-3f) / (0.03f + abs(smoke_depth(at, area.step, depth) - here) / (here + 1e-4f));
        sum += smoke.read(at) * half(weight);
        weights += weight;
    }
    return {sum / half(weights)};
}
