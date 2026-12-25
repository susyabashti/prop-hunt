// Smoke, flames, sparkles, splashes and bullet marks: everything in Scene::sprites. This file only puts the
// squares in place and gathers the light on them. How each one looks is in render/sprites.h.
#include "common.h"
#include "render/sprites.h"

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
                                  const device GpuLight* lamps [[buffer(1)]], constant GpuFrame& f [[buffer(3)]],
                                  depth2d_array<float> shadow [[texture(0)]], texture3d<float> air [[texture(2)]],
                                  texture3d<float> bounce_red [[texture(3)]], texture3d<float> bounce_green [[texture(4)]],
                                  texture3d<float> bounce_blue [[texture(5)]]) {
    const GpuSprite s = sprites[iid];
    const int kind = int(s.look.x);
    const float3 eye = f.camera_near.xyz, middle = s.at_size.xyz;
    const SpriteFrame frame = sprite_frame(s, eye, float3(f.view[0][0], f.view[1][0], f.view[2][0]), float3(f.view[0][1], f.view[1][1], f.view[2][1]));
    const float2 p = float2(vid & 1, vid >> 1) * 2 - 1;
    const float3 across = frame.right * (p.x * frame.half_size.x) + frame.up * (p.y * frame.half_size.y), at = middle + across;

    SpriteVertex out;
    out.position = f.view_projection * float4(at, 1);
    out.p = p;
    out.away = out.position.w;
    out.which = iid;
    // A ball of smoke is tested against what is in front of the whole ball, and the fragment shader does the rest.
    // Things that lie flat come a little closer, so that they do not sink into what they lie on. Only the depth
    // changes, never the place on the screen.
    const float middle_away = (f.view_projection * float4(middle, 1)).w;
    if (sprite_lies_flat(kind)) out.position.z /= max(1 - 0.004f - 0.012f / max(out.away, 0.05f), 0.5f);
    else if (middle_away > 0.12f) out.position.z /= clamp(1 - sprite_bulge(kind, float2(0), s.at_size.w) / middle_away, min(1.f, 1.5f * f.camera_near.w / middle_away), 1.f);

    const float3 lifted = sprite_lies_flat(kind) ? s.along.xyz * 0.04f : float3(0);
    float lit = 0;
    for (int i = 1; i <= 3; ++i) lit += sun_visible_hard(middle + across * (0.3f * float(i)) + lifted, max(out.away, 0.f), shadow, f);
    out.sun = f.sun_colour.xyz * (lit / 3);
    out.to_sun = seen_from(frame, f.sun_direction.xyz);
    out.up = seen_from(frame, float3(0, 1, 0));
    const BounceLight bounce = {bounce_red, bounce_green, bounce_blue};
    out.above = bounce_light(bounce, middle, float3(0, 1, 0), f);
    out.below = bounce_light(bounce, middle, float3(0, -1, 0), f);

    float3 way = 0, light = 0;
    for (uint i = 0; i < uint(f.time_frame.w); ++i) add_lamp(f.flashes[i], 1, middle, way, light);
    for (uint i = 0; i < uint(f.time_frame.z); ++i) add_lamp(lamps[i], f.lamp_power[i / 4][i % 4], middle, way, light);
    out.to_flash = seen_from(frame, unit_or(way, float3(0, 1, 0)));
    out.flash = light / M_PI_F;

    constexpr sampler smooth_sampler(filter::linear, address::clamp_to_edge);
    const float2 on_screen = float2(out.position.x, -out.position.y) / max(out.away, 0.05f) * 0.5f + 0.5f;
    out.air = air.sample(smooth_sampler, float3(on_screen, saturate(air_slice(out.away, f))), level(0));
    return out;
}

struct SpriteOut {
    half4 colour [[color(0)]];
};

fragment SpriteOut sprite_fragment(SpriteVertex in [[stage_in]], const device GpuSprite* sprites [[buffer(4)]], constant GpuFrame& f [[buffer(2)]],
                                   depth2d<float> depth [[texture(7)]], texture2d<float> billow [[texture(8)]]) {
    constexpr sampler repeats(filter::linear, mip_filter::linear, address::repeat);
    constexpr sampler nearest(filter::nearest, address::clamp_to_edge);
    const GpuSprite s = sprites[in.which];
    const int kind = int(s.look.x);

    float fade = 1;
    if (!sprite_lies_flat(kind) || kind == PH_SPRITE_SHOCK) {
        // The depth picture is half size. Fade against each of the four points around this pixel and mix the
        // results, so that the outline of whatever stands in smoke stays smooth.
        const float2 size = float2(depth.get_width(), depth.get_height()), place = in.position.xy * f.screen.zw * size - 0.5f, part = fract(place);
        const float4 z = depth.gather(nearest, (floor(place) + 1) / size), weight = float4((1 - part.x) * part.y, part.x * part.y, part.x * (1 - part.y), (1 - part.x) * (1 - part.y));
        const float near_side = in.away - sprite_bulge(kind, in.p, s.at_size.w);
        fade = 0;
        for (int i = 0; i < 4; ++i) {
            const float gap = f.camera_near.w / max(z[i], 1e-6f) - near_side;
            if (gap > 0) fade += weight[i] * sprite_fade(kind, s.at_size.w, gap, in.away);
        }
        if (fade <= 0) return {half4(0)};
    }

    float4 b = billow.sample(repeats, billow_place(in.p, s.look.z, s.look.y));
    b.xy = b.xy * 2 - 1;
    const SpriteLight light = {in.to_sun, in.sun, in.up, in.above, in.below, in.to_flash, in.flash};
    const float4 c = shade_sprite(in.p, b, s, light) * fade;
    return {half4(half3(min(c.xyz, 4000.f) * in.air.w + in.air.xyz * c.w), half(c.w))};
}
