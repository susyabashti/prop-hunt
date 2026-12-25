// Where everything was in the picture before, and motion blur made from that.
#include "common.h"
#include "render/motion.h"

// What stands still only moves on the screen because the camera does.
kernel void motion_of_still(uint2 id [[thread_position_in_grid]], depth2d<float> depth [[texture(0)]], texture2d<float, access::write> out [[texture(1)]],
                            constant GpuMotion& m [[buffer(0)]]) {
    const float d = depth.read(id);
    float2 way = 0;
    if (d < PH_HAND_DEPTH) {
        const float2 at = (float2(id) + 0.5f) / float2(out.get_width(), out.get_height());
        // The sky is very far away, but not endlessly, or the numbers would run out.
        way = way_back(at, m.still * float4(at.x * 2 - 1, 1 - at.y * 2, max(d, 1e-5f), 1));
    }
    out.write(float4(way, 0, 0), id);
}

// Whatever moves by itself is drawn once more. `before` is where its points were, after bending, and `places` where the
// thing itself was.
struct MovingVertex {
    float4 position [[position]];
    float4 now, before;
};
vertex MovingVertex moving_vertex(uint vid [[vertex_id]], uint iid [[instance_id]], const device GpuVertex* vertices [[buffer(0)]],
                                  const device GpuInstance* instances [[buffer(1)]], const device uint* visible [[buffer(2)]], constant GpuFrame& f [[buffer(3)]],
                                  const device GpuVertex* before [[buffer(4)]], const device float4x4* places [[buffer(5)]], constant GpuMotion& m [[buffer(6)]]) {
    const uint which = visible[iid];
    const device GpuInstance& i = instances[which];
    const device GpuVertex &v = vertices[vid], &w = before[vid];
    const bool held = i.flags & PH_IN_HAND;
    MovingVertex out;
    out.position = out.now = (held ? f.hand_view_projection : f.view_projection) * (i.transform * float4(v.px, v.py, v.pz, 1));
    out.before = (held ? m.hand_before : m.before) * (places[which] * float4(w.px, w.py, w.pz, 1));
    return out;
}
fragment float2 moving_fragment(MovingVertex in [[stage_in]], depth2d<float> depth [[texture(0)]]) {
    // Only where it is what the player sees there. The picture has the nearest depth of each pixel's four samples, and
    // through holes, as between strands of hair, it has what is behind.
    const float d = depth.read(uint2(in.position.xy)), z = in.position.z;
    if (abs(z - d) > 1.5f * fwidth(z) + (d >= PH_HAND_DEPTH ? 0.0005f : 0.004f) * d) discard_fragment();
    return way_back(place_of(in.now), in.before);
}

// --- Motion blur, after McGuire et al. 2012 and Guertin et al. 2014 ---

// How far something moves while the shutter is open, in pixels.
inline float2 streak(float2 way, float2 size, constant GpuMotion& m) { return at_most(way * size * m.blur.x, m.blur.y); }
inline float2 longer(float2 a, float2 b) { return dot(a, a) >= dot(b, b) ? a : b; }

// The longest streak in each square of the picture, and then in the squares around it.
kernel void blur_squares(uint2 id [[thread_position_in_grid]], texture2d<float> motion [[texture(0)]], texture2d<float, access::write> out [[texture(1)]],
                         constant GpuMotion& m [[buffer(0)]]) {
    const uint side = uint(m.blur.y);
    const uint2 size = uint2(motion.get_width(), motion.get_height());
    float2 longest = 0;
    for (uint y = id.y * side + (id.x & 1); y < min((id.y + 1) * side, size.y); y += 2)
        for (uint x = id.x * side; x < min((id.x + 1) * side, size.x); x += 2) longest = longer(longest, motion.read(uint2(x, y)).xy);
    out.write(float4(streak(longest, float2(size), m), 0, 0), id);
}
kernel void blur_around(uint2 id [[thread_position_in_grid]], texture2d<float> squares [[texture(0)]], texture2d<float, access::write> out [[texture(1)]]) {
    const int2 last = int2(squares.get_width(), squares.get_height()) - 1;
    float2 longest = 0;
    for (int y = -1; y <= 1; ++y)
        for (int x = -1; x <= 1; ++x) longest = longer(longest, squares.read(uint2(clamp(int2(id) + int2(x, y), int2(0), last))).xy);
    out.write(float4(longest, 0, 0), id);
}

kernel void motion_blur(uint2 id [[thread_position_in_grid]], texture2d<float> picture [[texture(0)]], texture2d<float> motion [[texture(1)]],
                        depth2d<float> depth [[texture(2)]], texture2d<float> around [[texture(3)]], texture2d<float, access::write> out [[texture(4)]],
                        constant GpuMotion& m [[buffer(0)]], constant GpuFrame& f [[buffer(1)]]) {
    const float3 here = picture.read(id).xyz;
    const float2 size = float2(picture.get_width(), picture.get_height());
    // Looking into a square next to this one now and then hides where the squares meet.
    const float noise = screen_noise(float2(id)), other = fract(noise * 7.31f + 0.37f);
    const int2 squares = int2(around.get_width(), around.get_height());
    const float2 square = (float2(id) + (noise - 0.5f) * m.blur.y * 0.5f) / m.blur.y;
    const float2 way = around.read(uint2(clamp(int2(square), int2(0), squares - 1))).xy;
    if (dot(way, way) < 0.25f) { out.write(float4(here, 1), id); return; }

    const float2 mine = streak(motion.read(id).xy, size, m);
    // A streak goes half to each side of where something is now.
    const float my_length = max(0.5f * length(mine), 0.5f), my_metres = metres_away(depth.read(id), f.camera_near.w);
    float weights = 1 / my_length;
    float3 sum = here * weights;
    for (int i = 0; i < PH_BLUR_LOOKS; ++i) {
        const float t = (float(i) + other) / PH_BLUR_LOOKS - 0.5f;
        const float2 to = (i & 1) ? way : (dot(mine, mine) > 0.25f ? mine : way);
        const int2 at = int2(float2(id) + 0.5f + to * t);
        if (any(at < 0) || any(at >= int2(size))) continue;
        const float2 its = streak(motion.read(uint2(at)).xy, size, m);
        const float weight = smears(length(to * t), my_length, max(0.5f * length(its), 0.5f), my_metres, metres_away(depth.read(uint2(at)), f.camera_near.w));
        sum += picture.read(uint2(at)).xyz * weight;
        weights += weight;
    }
    out.write(float4(sum / weights, 1), id);
}
