// The menus and the in-match interface. Every shape is one rectangle, and the pixel shader works out
// what is inside it. Colours are blended in the encoding of the finished picture, as design tools do.
#include "common.h"
#include "render/ui_types.h"

struct UiVertex {
    float4 position [[position]];
    float2 at;                  // From the centre of the shape, before turning, in pixels.
    uint shape [[flat]];
};

vertex UiVertex ui_vertex(uint vid [[vertex_id]], uint id [[instance_id]], const device UiShape* shapes [[buffer(0)]], constant UiFrame& f [[buffer(1)]]) {
    const device UiShape& s = shapes[id];
    float room = 1;
    if (s.kind == PH_UI_SHADOW) room += s.edge.y * 3;
    if (s.kind == PH_UI_ARC) room += s.edge.x;
    float2 corner = float2(vid & 1, vid >> 1) * 2 - 1;
    float2 at = corner * (s.kind == PH_UI_LETTER ? s.rect.zw : s.rect.zw + room);
    if (s.kind == PH_UI_VEIL) at = mix(s.clip.xy, s.clip.zw, corner * 0.5f + 0.5f) - s.rect.xy;
    float2 turned = s.kind == PH_UI_VEIL ? at : float2(at.x * s.turn.x - at.y * s.turn.y, at.x * s.turn.y + at.y * s.turn.x);
    float2 pixel = s.rect.xy + turned;
    return {float4(pixel.x * f.screen.z * 2 - 1, 1 - pixel.y * f.screen.w * 2, 0, 1), at, id};
}

inline float inside(float distance) { return saturate(0.5f - distance); }

inline float rounded_box(float2 p, float2 half_size, float4 radii) {
    float r = p.x < 0 ? (p.y < 0 ? radii.x : radii.w) : (p.y < 0 ? radii.y : radii.z);
    float2 q = abs(p) - half_size + r;
    return min(max(q.x, q.y), 0.f) + length(max(q, 0.f)) - r;
}

// Puts `over` on top of `under`. Both are premultiplied.
inline float4 cover(float4 under, float4 over) { return over + under * (1 - over.w); }
inline float4 ink(uint colour, float amount) {
    float4 c = unpack_unorm4x8_to_float(colour);
    c.w *= amount;
    return float4(c.xyz * c.w, c.w);
}

inline float2 error_function(float2 x) {
    float2 s = sign(x), a = abs(x);
    x = 1 + (0.278393f + (0.230389f + 0.078108f * (a * a)) * a) * a;
    x *= x;
    return s - s / (x * x);
}
// How dark a blurred rounded box is at `p` (after Evan Wallace).
inline float blurred_box(float2 p, float2 half_size, float radius, float sigma) {
    float low = p.y - half_size.y, high = p.y + half_size.y;
    float start = clamp(-3 * sigma, low, high), end = clamp(3 * sigma, low, high), step = (end - start) / 6, y = start + step * 0.5f, sum = 0;
    for (int i = 0; i < 6; ++i, y += step) {
        float delta = min(half_size.y - radius - abs(p.y - y), 0.f);
        float curved = half_size.x - radius + sqrt(max(0.f, radius * radius - delta * delta));
        float2 across = 0.5f + 0.5f * error_function((p.x + float2(-curved, curved)) * (0.70710678f / sigma));
        sum += (across.y - across.x) * exp(-y * y / (2 * sigma * sigma)) * step;
    }
    return sum / (2.50662827f * sigma);
}

// The world behind a panel, from the small blurred copies the bloom pass has already made. Reading
// with a smooth curve hides how few pixels those copies have.
inline float3 world_behind(float2 uv, texture2d<float> blurred, float level, constant GpuFrame& f) {
    constexpr sampler s(filter::linear, mip_filter::nearest, address::clamp_to_edge);
    uint l = uint(level);
    float2 size = float2(blurred.get_width(l), blurred.get_height(l)), at = uv * size - 0.5f, k = fract(at), base = at - k;
    float2 k2 = k * k, k3 = k2 * k;
    float2 w0 = (1 - 3 * k + 3 * k2 - k3) / 6, w1 = (4 - 6 * k2 + 3 * k3) / 6, w3 = k3 / 6, w2 = 1 - w0 - w1 - w3;
    float2 g0 = w0 + w1, g1 = w2 + w3, h0 = (base - 0.5f + w1 / g0) / size, h1 = (base + 1.5f + w3 / g1) / size;
    float3 c = g0.y * (g0.x * blurred.sample(s, float2(h0.x, h0.y), metal::level(level)).xyz + g1.x * blurred.sample(s, float2(h1.x, h0.y), metal::level(level)).xyz) +
               g1.y * (g0.x * blurred.sample(s, float2(h0.x, h1.y), metal::level(level)).xyz + g1.x * blurred.sample(s, float2(h1.x, h1.y), metal::level(level)).xyz);
    if (f.post.x <= 0) return c;  // A finished picture, in the colours of the screen already.
    c = aces_filmic(c * f.post.x);
    return select(1.055f * pow(c, 1 / 2.4f) - 0.055f, c * 12.92f, c <= 0.0031308f);
}

fragment float4 ui_fragment(UiVertex in [[stage_in]], const device UiShape* shapes [[buffer(0)]], constant UiFrame& screen [[buffer(1)]], constant GpuFrame& f [[buffer(2)]],
                            texture2d<float> atlas [[texture(0)]], texture2d<float> blurred [[texture(1)]], array<texture2d<float>, PH_UI_PICTURE_SLOTS> pictures [[texture(2)]]) {
    const device UiShape& s = shapes[in.shape];
    if (any(in.position.xy < s.clip.xy) || any(in.position.xy > s.clip.zw)) discard_fragment();
    constexpr sampler smooth(filter::linear, mip_filter::linear, address::clamp_to_edge);
    const float2 p = in.at, half_size = s.rect.zw;
    float4 out = 0;
    switch (s.kind) {
        case PH_UI_VEIL:
        case PH_UI_BOX: {
            float shape = inside(rounded_box(p, half_size, s.form));
            if (s.kind == PH_UI_VEIL) shape = 1 - shape;
            float along = s.sideways ? p.x / max(half_size.x, 1e-3f) : p.y / max(half_size.y, 1e-3f);
            float4 low = unpack_unorm4x8_to_float(s.fill_low), fill = unpack_unorm4x8_to_float(s.fill);
            fill = mix(fill, low, saturate(along * 0.5f + 0.5f));
            out = float4(fill.xyz * fill.w, fill.w);
            if (s.turn.w > 0) {
                float3 world = world_behind(in.position.xy * screen.screen.zw, blurred, s.extra.x, f) * s.extra.y;
                world = saturate(mix(float3(dot(world, float3(0.2126f, 0.7152f, 0.0722f))), world, s.extra.z));
                out = cover(float4(world, 1), out);
            }
            const float w = s.edge.x;
            const float2 inner = half_size - w;
            const float4 radii = max(s.form - w, 0.f);
            const float body = w > 0 ? inside(rounded_box(p, inner, radii)) : 1;
            if (s.edge.z != 0) out = cover(out, ink(s.top, body * (1 - inside(rounded_box(p - float2(0, s.edge.z), inner, radii)))));
            if (s.edge.w != 0) out = cover(out, ink(s.bottom, body * (1 - inside(rounded_box(p + float2(0, s.edge.w), inner, radii)))));
            if (w > 0) out = cover(out, ink(s.line, 1 - body));
            out *= shape;
            break;
        }
        case PH_UI_SHADOW: {
            const float radius = min(s.form.x, min(half_size.x, half_size.y));
            const float box = inside(rounded_box(p - s.extra.xy, s.extra.zw, s.form));
            if (box >= 1) discard_fragment();
            const float dark = s.edge.y > 0.25f ? blurred_box(p, half_size, radius, s.edge.y) : inside(rounded_box(p, half_size, s.form));
            out = ink(s.fill, dark * (1 - box));
            break;
        }
        case PH_UI_GLOW: {
            const float light = 1 - blurred_box(p, max(half_size - s.edge.x, 1.f), s.form.x, max(s.edge.y, 0.5f));
            out = ink(s.fill, light);
            break;
        }
        case PH_UI_ARC: {
            const float half_run = s.form.w * 0.5f, middle = s.form.z + half_run;
            float2 q = float2(p.x * cos(middle) + p.y * sin(middle), -p.x * sin(middle) + p.y * cos(middle));  // The middle of the arc now points up.
            q = float2(abs(q.x), -q.y);
            const float2 end = float2(sin(half_run), cos(half_run));
            float away = end.y * q.x > end.x * q.y && half_run < 3.14159f ? length(q - end * s.form.x) : abs(length(q) - s.form.x);
            away -= s.form.y;
            out = cover(ink(s.line, s.edge.x > 0 ? inside(away - s.edge.x) : 0), ink(s.fill, inside(away)));
            break;
        }
        case PH_UI_LETTER: {
            const float2 uv = mix(s.form.xy, s.form.zw, p / half_size * 0.5f + 0.5f);
            const float from_edge = (0.5f - atlas.sample(smooth, uv).x) * s.extra.x, away = from_edge - s.edge.x;
            float shape = inside(away);
            // Soft shadows end where the atlas does, so they fade out before that.
            if (s.edge.y > 0) shape = (0.5f - 0.5f * error_function(float2(away / (s.edge.y * 1.41421356f))).x) * (1 - smoothstep(0.3f, 0.5f, from_edge / s.extra.x));
            out = ink(s.fill, shape);
            break;
        }
        case PH_UI_PICTURE: {
            const float2 uv = mix(s.extra.xy, s.extra.zw, p / half_size * 0.5f + 0.5f);
            float4 c = pictures[s.picture & 0xFF].sample(smooth, uv);  // Stored premultiplied.
            if (s.picture >> 31) c = ink(s.fill, c.w);
            else if (s.picture >> 30) c *= float4(unpack_unorm4x8_to_float(s.fill).xyz, 1) * unpack_unorm4x8_to_float(s.fill).w;
            else c *= unpack_unorm4x8_to_float(s.fill).w;
            out = c * inside(rounded_box(p, half_size, s.form));
            break;
        }
    }
    return out * s.turn.z;
}
