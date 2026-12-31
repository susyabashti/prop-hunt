// Smoke, flames, sparkles, splashes and bullet marks: everything in Scene::sprites and
// Scene::clouds. This file only puts them in place and gathers the light on them. How each one looks is in
// render/sprites.h, and for smoke in render/cloud.h. Why there are three
// layers is in render/billow.h.
#include "common.h"
#include "render/cloud.h"
#include "render/reach.h"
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
    else out.position.z /= clamp(1 - sprite_bulge(kind, float2(0), s.at_size.w) / middle_away, min(1.f, 2 * f.camera_near.w / middle_away), 1.f);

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
    // Smoke hangs right at the muzzle, where the light of a point would burn it out to a blob. So for smoke a flash is
    // a ball of light, which gives no more than twice what it gives at a metre.
    const float ball = kind == PH_SPRITE_PUFF || kind == PH_SPRITE_WISP ? 0.5f : 0.02f;
    for (uint i = 0; i < uint(f.time_frame.w); ++i) {
        const float3 way_there = middle - f.flashes[i].position_radius.xyz;
        const float away2 = length_squared(way_there), passes = away2 < 0.01f ? 1.f : float(flash_passes(f.flashes[i], half3(way_there)));
        add_lamp({f.flashes[i].position_radius, f.flashes[i].colour}, passes * (away2 + 0.02f) / (away2 + ball), middle, way, light);
    }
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
    float4 b = billow.sample(repeats, billow_place(int(s.look.x), in.p, s.look.z, s.look.y), level(in.blur));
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
        else c = shade_mark(in.p, billow_at(in, s, billow), s.colour, glow.x, glow.y, glow.z, seed, wear, length(fwidth(in.p)) * 0.7f, light_on(in));
        return {half4(half3(seen_through_air(in, c)), half(c.w))};
    }
    float4 c;
    if (kind == PH_SPRITE_GLINT) c = shade_glint(in.p, glow, wear);
    else if (kind == PH_SPRITE_DROP) c = shade_drop(in.p, s.colour, light_on(in));
    else if (kind == PH_SPRITE_STREAK) c = shade_streak(in.p, glow, wear);
    else if (kind == PH_SPRITE_TONGUE) c = shade_tongue(in.p, billow_at(in, s, billow), glow, s.colour.x, wear);
    else if (kind == PH_SPRITE_FIRE) c = shade_fire(in.p, billow_at(in, s, billow), glow, s.colour.x, s.colour.y, wear);
    else c = shade_flare(in.p, billow_at(in, s, billow), glow, s.colour.x, seed, wear);
    c *= s.glow.w;  // What the smoke in front of it lets through.
    if (kind == PH_SPRITE_GLINT || kind == PH_SPRITE_DROP || kind == PH_SPRITE_FIRE) {
        constexpr sampler nearest(filter::nearest, address::clamp_to_edge);
        const float behind = f.camera_near.w / max(depth.sample(nearest, in.position.xy * f.screen.zw), 1e-6f);
        c *= sprite_fade(kind, s.at_size.w, max(behind - in.away + sprite_bulge(kind, in.p, s.at_size.w), 0.f), in.away);
    }
    return {half4(half3(seen_through_air(in, c)), half(c.w))};
}

// --- Smoke, in its own smaller picture ---

// Which part of the screen has smoke, and how the smaller picture fits on it. The same as in effects_renderer.mm.
struct SmokeArea {
    float2 from, to;  // In pixels of the screen.
    float2 points;    // How many points of the smaller picture are used.
    float step;
    float solid;      // From this opacity on, smoke is drawn like something solid.
};
struct WholeVertex {
    float4 position [[position]];
};
constant constexpr float kInFront = 1.015f;  // Smoke stays this much nearer than what it touches.

vertex WholeVertex smoke_start_vertex(uint vid [[vertex_id]]) { return {float4(float2((vid << 1) & 2, vid & 2) * 2 - 1, 0.5f, 1)}; }

// Depth grows towards the eye. This is just in front of something, and never so near that the screen cuts it off.
inline float in_front_of(float depth) { return min(depth * kInFront, 0.4999f); }
// The same with more room, for light. The depth picture has half the points of the screen, so it misses things as thin as
// the rim of a roof tile. Without this room they would show through a bang as dark specks.
inline float well_in_front_of(float depth) { return min(depth * 1.15f, 0.4999f); }

// Before any smoke: how deep the scene is at each point. Something thin or the edge of something counts as not there, so
// the smoke behind it goes on under it. smoke_over_fragment cuts it out again, at full size.
struct SmokeStart {
    half4 colour [[color(0)]];
    float2 place [[color(1)]];
    float4 scene [[color(2)]];  // How deep it is, and its closest part. Then what smoke_fragment adds up.
};
fragment SmokeStart smoke_start_fragment(WholeVertex in [[stage_in]], constant GpuFrame& f [[buffer(2)]], constant SmokeArea& area [[buffer(5)]], depth2d<float> depth [[texture(7)]]) {
    constexpr sampler nearest(filter::nearest, address::clamp_to_edge);
    const float2 at = in.position.xy / area.points, beside = 0.75f / area.points;
    const float middle = depth.sample(nearest, at);
    const float4 a = depth.gather(nearest, at - beside), b = depth.gather(nearest, at + beside);
    const float4 c = depth.gather(nearest, at + float2(beside.x, -beside.y)), d = depth.gather(nearest, at + float2(-beside.x, beside.y));
    const float4 low = min(min(a, b), min(c, d)), high = max(max(a, b), max(c, d));
    const float farthest = min(min(low.x, low.y), min(low.z, low.w)), closest = max(max(high.x, high.y), max(high.z, high.w));
    // On a floor or a wall these numbers change evenly, however steeply it is seen. There the middle is exact.
    const bool even = abs(dot(a + b + c + d, float4(1.f / 16)) - middle) < 0.01f * middle && closest - farthest < 0.3f * middle;
    float surface = even ? middle : farthest;
    // The bottom of a groove, such as between the boards of a barrel, counts as level with its two sides. Otherwise the
    // smoke would go on inside, and show as a bright line.
    const float2 apart = 1.75f / area.points;
    const float left = depth.sample(nearest, at - float2(apart.x, 0)), right = depth.sample(nearest, at + float2(apart.x, 0));
    const float over = depth.sample(nearest, at - float2(0, apart.y)), under = depth.sample(nearest, at + float2(0, apart.y));
    const float sides = max(min(left, right), min(over, under));
    if (sides > surface && f.camera_near.w * (sides - surface) < 1.2f * sides * surface) surface = sides;  // Up to 1.2 m deep.
    return {half4(0), float2(in_front_of(surface)), float4(surface, even ? middle : closest, 0, in_front_of(surface))};
}

// The nearest is drawn first and `before` holds what is there so far, so each adds what still shows through. `place`
// is how far away it is, averaged by how much each part of it shows. Where most of it is in front of the closest thing
// there, it all goes in front, or the edge of that thing would show through as a line. Then it also hides everything
// behind the middle of its smoke and light, such as a thin railing that the depth picture missed.
struct SmokeOut {
    half4 colour [[color(0)]];
    float2 place [[color(1)]];  // Where it goes, and the average place with light counted where it shines from.
    float4 scene [[color(2)]];  // Adds up how much shows in front of the closest thing, and the average place.
};
inline float shows(float4 c) { return c.w + 0.25f * luminance(c.xyz); }

// Puts `c` under what is there. `itself` is the depth of its own middle, `goes` where it counts as being, and `in_front`
// how much of it is in front of the closest thing there.
inline SmokeOut put_under(float4 c, float itself, float goes, float in_front, half4 before, float2 place, float4 scene) {
    const half4 after = before + half4(c);
    const float part = shows(c), all = max(shows(float4(after)), 1e-4f);
    scene.z += part * in_front;
    scene.w = mix(scene.w, goes, saturate(part / all));
    const float middle = mix(place.y, itself, saturate(part / all));
    // Compared as the eye sees it. A bang is so bright that all else would count for nothing.
    const bool covers = scene.z / (1 + scene.z) > 0.45f * all / (1 + all);
    return {after, float2(covers ? max(max(scene.w, middle), in_front_of(scene.y)) : scene.w, middle), scene};
}

fragment SmokeOut smoke_fragment(SpriteVertex in [[stage_in]], half4 before [[color(0)]], float2 place [[color(1)]], float4 scene [[color(2)]],
                                 const device GpuSprite* sprites [[buffer(4)]], constant GpuFrame& f [[buffer(2)]], texture2d<float> billow [[texture(8)]],
                                 texture3d<float> noise [[texture(13)]]) {
    if (before.w > 0.99h) return {before, place, scene};
    const GpuSprite s = sprites[in.which];
    const int kind = int(s.look.x);
    const float bulge = sprite_bulge(kind, in.p, s.at_size.w);
    // A ring on the ground is right at the surface, so it needs some room.
    const float2 gaps = f.camera_near.w / max(scene.xy, 1e-6f) - in.away + (kind == PH_SPRITE_SHOCK ? 0.03f + 0.015f * in.away : bulge);
    if (gaps.x <= 0) return {before, place, scene};
    float4 c;
    if (kind == PH_SPRITE_PUFF) c = shade_small_puff(in.p, s.colour, s.glow.w, s.look.z, s.look.y, light_on(in), noise);
    else if (kind == PH_SPRITE_WISP) c = shade_wisp(in.p, billow_at(in, s, billow), s.colour, s.look.y, light_on(in));
    else if (kind == PH_SPRITE_GLOW) c = shade_glow(in.p, s.glow.xyz, s.look.y);
    else if (kind == PH_SPRITE_SHOCK) c = shade_shock(in.p, billow_at(in, s, billow), s.glow.xyz, s.colour.w, s.look.y);
    else if (kind == PH_SPRITE_FIRE) c = shade_fire(in.p, billow_at(in, s, billow), s.glow.xyz, s.colour.x, s.colour.y, s.look.y);
    else c = shade_flare(in.p, billow_at(in, s, billow), s.glow.xyz, s.colour.x, s.look.z, s.look.y);
    const float fade = sprite_fade(kind, s.at_size.w, gaps.x, in.away);
    c *= fade * float(1 - before.w);
    c.xyz = seen_through_air(in, c);
    // Light has no place of its own. It counts as being on what it falls on.
    const bool light = kind == PH_SPRITE_GLOW || kind == PH_SPRITE_FLARE || kind == PH_SPRITE_FIRE || kind == PH_SPRITE_SHOCK;
    const float itself = clamp(f.camera_near.w / max(in.away - 0.5f * bulge, 0.05f), in_front_of(scene.x), 0.4999f);
    const float in_front = gaps.y > 0 ? saturate(sprite_fade(kind, s.at_size.w, gaps.y, in.away) / max(fade, 1e-4f)) : 0;
    return put_under(c, itself, light ? well_in_front_of(scene.x) : itself, in_front, before, place, scene);
}

// --- Clouds, in the same picture ---

struct CloudVertex {
    float4 position [[position]];
    float3 way;                 // From the eye, one metre along the view.
    float2 on_screen;
    float3 above [[flat]];
    float3 below [[flat]];
    float3 flash_at [[flat]];
    float3 flash [[flat]];
    // How much sun gets past the walls and trees around, at 4 x 3 x 4 places in the cloud. Each holds a row of four.
    float4 sun0 [[flat]], sun1 [[flat]], sun2 [[flat]], sun3 [[flat]], sun4 [[flat]], sun5 [[flat]];
    float4 sun6 [[flat]], sun7 [[flat]], sun8 [[flat]], sun9 [[flat]], sun10 [[flat]], sun11 [[flat]];
};

// Light spreads inside smoke, so no shadow on it has a sharp edge. So this is the average over a good part of the cloud.
constant constexpr int3 kSunPlaces = int3(4, 3, 4);
inline float sun_around(int3 one, float3 front, constant GpuCloud& c, texture3d<float> air, depth2d_array<float> shadow, constant GpuFrame& f) {
    constexpr sampler smooth_sampler(filter::linear, address::clamp_to_edge);
    float sum = 0, all = 0;
    for (int i = 0; i < 20; ++i) {
        // Evenly strewn (Roberts 2018), and overlapping with the neighbours.
        const float3 strewn = fract(0.5f + float(i + 1) * float3(0.8191725f, 0.6710436f, 0.5497005f));
        const float3 in = saturate((float3(one) + 0.5f + (strewn - 0.5f) * 1.4f) / float3(kSunPlaces));
        const float3 at = c.low_cell.xyz + in * c.cells_dense.xyz * c.low_cell.w;
        // Only places with smoke matter, not those inside a wall.
        const float much = air.sample(smooth_sampler, in, level(0)).w + 0.001f;
        sum += much * sun_visible_hard(at, max(dot(at - f.camera_near.xyz, front), 0.f), shadow, f), all += much;
    }
    return sum / all;
}
inline float sun_at(CloudVertex v, float3 in) {
    const float4 rows[12] = {v.sun0, v.sun1, v.sun2, v.sun3, v.sun4, v.sun5, v.sun6, v.sun7, v.sun8, v.sun9, v.sun10, v.sun11};
    const float3 at = clamp(in * float3(kSunPlaces) - 0.5f, 0.f, float3(kSunPlaces) - 1);
    const int3 a = int3(at), b = min(a + 1, kSunPlaces - 1);
    const float3 part = at - float3(a);
    const float4 row = mix(mix(rows[a.z * 3 + a.y], rows[a.z * 3 + b.y], part.y), mix(rows[b.z * 3 + a.y], rows[b.z * 3 + b.y], part.y), part.z);
    return mix(row[a.x], row[b.x], part.x);
}

// As add_lamp, and adds up how far away the light is.
inline void add_far_lamp(GpuLight lamp, float power, float3 at, thread float3& way, thread float3& light, thread float& away) {
    const float before = luminance(light);
    add_lamp(lamp, power, at, way, light);
    away += (luminance(light) - before) * length(lamp.position_radius.xyz - at);
}

vertex CloudVertex cloud_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device GpuSprite* sprites [[buffer(0)]],
                                const device GpuLight* lamps [[buffer(1)]], constant GpuFrame& f [[buffer(3)]], constant GpuCloud& c [[buffer(5)]],
                                depth2d_array<float> shadow [[texture(0)]], texture3d<float> bounce_red [[texture(3)]],
                                texture3d<float> bounce_green [[texture(4)]], texture3d<float> bounce_blue [[texture(5)]],
                                texture3d<float> air [[texture(11)]]) {
    const float4 part = sprites[iid].along;
    const float2 at = select(part.xy, part.zw, bool2(vid & 1, vid >> 1)) * f.screen.zw;
    CloudVertex out;
    out.position = float4(at.x * 2 - 1, 1 - at.y * 2, 0.5f, 1);
    out.on_screen = at;
    const float3 right = float3(f.view[0][0], f.view[1][0], f.view[2][0]), up = float3(f.view[0][1], f.view[1][1], f.view[2][1]);
    const float3 front = -float3(f.view[0][2], f.view[1][2], f.view[2][2]);
    out.way = front + right * (out.position.x / f.projection[0][0]) + up * (out.position.y / f.projection[1][1]);

    const float3 middle = 0.5f * (c.from.xyz + c.to.xyz), least = f.open_average.xyz * 0.03f;
    const BounceLight bounce = {bounce_red, bounce_green, bounce_blue};
    out.above = max(bounce_light(bounce, middle, float3(0, 1, 0), f), least);
    out.below = max(bounce_light(bounce, middle, float3(0, -1, 0), f), least);
    // All flashes and lamps become one, as far away as they are on average.
    float3 way = 0, light = 0;
    float away = 0;
    for (uint i = 0; i < uint(f.time_frame.w); ++i) {
        const float3 way_there = middle - f.flashes[i].position_radius.xyz;
        const float away2 = length_squared(way_there), passes = away2 < 0.01f ? 1.f : float(flash_passes(f.flashes[i], half3(way_there)));
        add_far_lamp({f.flashes[i].position_radius, f.flashes[i].colour}, passes * (away2 + 0.02f) / (away2 + 0.5f), middle, way, light, away);
    }
    for (uint i = 0; i < uint(f.time_frame.z); ++i) add_far_lamp(lamps[i], f.lamp_power[i / 4][i % 4], middle, way, light, away);
    away /= max(luminance(light), 1e-5f);
    out.flash_at = middle + unit_or(way, float3(0, 1, 0)) * away;
    out.flash = light * ((1 + 2 * away * away) / M_PI_F);  // See see_cloud.
    float4 rows[12] = {};
    for (int z = 0; z < kSunPlaces.z && vid < 2; ++z)  // Only the first corner of each of the two triangles counts.
        for (int y = 0; y < kSunPlaces.y; ++y)
            for (int x = 0; x < kSunPlaces.x; ++x) rows[z * 3 + y][x] = sun_around(int3(x, y, z), front, c, air, shadow, f);
    out.sun0 = rows[0], out.sun1 = rows[1], out.sun2 = rows[2], out.sun3 = rows[3], out.sun4 = rows[4], out.sun5 = rows[5];
    out.sun6 = rows[6], out.sun7 = rows[7], out.sun8 = rows[8], out.sun9 = rows[9], out.sun10 = rows[10], out.sun11 = rows[11];
    return out;
}

fragment SmokeOut cloud_fragment(CloudVertex in [[stage_in]], half4 before [[color(0)]], float2 place [[color(1)]], float4 scene [[color(2)]],
                                 constant GpuFrame& f [[buffer(2)]], constant GpuCloud& c [[buffer(6)]], texture3d<float> fog [[texture(2)]],
                                 texture3d<float> air [[texture(11)]], texture3d<float> light [[texture(12)]], texture3d<float> noise [[texture(13)]]) {
    if (before.w > 0.99h) return {before, place, scene};
    const float slant = length(in.way);  // How much longer the ray is than the distance along the view.
    const float3 way = in.way / slant, eye = f.camera_near.xyz;
    const float2 behind = f.camera_near.w / max(scene.xy, 1e-6f);
    // Where the smoke is on this ray.
    const float3 turned = 1 / select(way, float3(1e-5f), abs(way) < 1e-5f);
    const float3 a = (c.from.xyz - eye) * turned, b = (c.to.xyz - eye) * turned;
    const float from = max(max3(min(a.x, b.x), min(a.y, b.y), min(a.z, b.z)), PH_CLOUD_BEGINS);
    const float end = min3(max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)), to = min(end, behind.x * slant);
    if (to <= from) return {before, place, scene};
    CloudLight l;
    l.to_sun = f.sun_direction.xyz;
    l.sun = f.sun_colour.xyz;
    l.above = in.above, l.below = in.below;
    l.flash_at = in.flash_at, l.flash = in.flash;
    const float3 size = c.cells_dense.xyz * c.low_cell.w, start_in = (eye - c.low_cell.xyz) / size, way_in = way / size;
    l.shade_from = sun_at(in, start_in + way_in * from);
    l.shade_middle = sun_at(in, start_in + way_in * (0.5f * (from + end)));
    l.shade_to = sun_at(in, start_in + way_in * end);
    // Each point begins at another place than its neighbours, the same four over and over. smoke_over_fragment takes the
    // average of four, so nothing of that pattern shows.
    constexpr float kStarts[4] = {0.125f, 0.625f, 0.875f, 0.375f};
    const uint2 point = uint2(in.position.xy) & 1;
    const float start = kStarts[point.y * 2 + point.x];
    const CloudSeen seen = see_cloud(c, air, light, noise, eye, way, from, to, start, l);
    if (seen.colour.w <= 0) return {before, place, scene};
    const float away = seen.away / slant;
    constexpr sampler smooth_sampler(filter::linear, address::clamp_to_edge);
    const float4 between = fog.sample(smooth_sampler, float3(in.on_screen, saturate(air_slice(away, f))), level(0));
    float4 colour = seen.colour * float(1 - before.w);
    colour.xyz = min(colour.xyz, 4000.f) * between.w + between.xyz * colour.w;
    const float itself = clamp(f.camera_near.w / max(away, 0.05f), in_front_of(scene.x), 0.4999f);
    return put_under(colour, itself, itself, saturate((behind.y - away) * 8), before, place, scene);
}

// --- That picture on the main one ---

// Drawn twice. First of all, where the smoke hides everything, it goes in like something solid: nothing behind it is
// drawn then, which saves more than the smoke costs. And last, over everything, where it is thinner. Both go by where
// the smoke is, so that whatever is in front of it keeps clean edges.
constant bool kSolid [[function_constant(1)]];

vertex WholeVertex smoke_over_vertex(uint vid [[vertex_id]], constant SmokeArea& area [[buffer(0)]], constant GpuFrame& f [[buffer(3)]]) {
    const float2 at = select(area.from, area.to, bool2(vid & 1, vid >> 1)) * f.screen.zw;
    return {float4(at.x * 2 - 1, 1 - at.y * 2, 0.4999f, 1)};
}
struct OverOut {
    half4 colour [[color(0)]];
    float place [[depth(any)]];
};
fragment OverOut smoke_over_fragment(WholeVertex in [[stage_in]], constant GpuFrame& f [[buffer(2)]], constant SmokeArea& area [[buffer(5)]],
                                     texture2d<half> smoke [[texture(9)]], texture2d<float> places [[texture(10)]]) {
    constexpr sampler smooth_sampler(filter::linear, address::clamp_to_edge);
    const float2 at = min(in.position.xy * f.screen.zw * area.points, area.points - 1) / float2(smoke.get_width(), smoke.get_height());
    // Four looks exactly one point apart, see cloud_fragment.
    const float2 half_point = 0.5f / float2(smoke.get_width(), smoke.get_height());
    const half4 c = 0.25h * (smoke.sample(smooth_sampler, at - half_point) + smoke.sample(smooth_sampler, at + half_point) +
                             smoke.sample(smooth_sampler, at + float2(half_point.x, -half_point.y)) + smoke.sample(smooth_sampler, at + float2(-half_point.x, half_point.y)));
    const bool hides_all = c.w >= half(area.solid);
    if (kSolid ? !hides_all : hides_all || all(c == 0)) discard_fragment();
    return {kSolid ? half4(c.xyz / max(c.w, 0.5h), 1) : c, places.sample(smooth_sampler, at).x};
}
