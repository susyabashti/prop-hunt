// Paints finished weapons and gloves, once for each. The rules are in render/paint.h.
#include "common.h"

// Every machine must paint a finish the same way, but the patterns come from scattered numbers in which the smallest
// difference in rounding gives another pattern. So the compiler may not rearrange these sums, as it does elsewhere.
#pragma METAL fp math_mode(safe)
#pragma METAL fp contract(off)
#include "render/paint.h"

// The triangles are laid out flat, as in the pictures.
struct PaintVertex {
    float4 position [[position]];
    float3 at;  // In millimetres.
    float3 normal;
    int zone [[flat]];
};
vertex PaintVertex paint_vertex(uint vid [[vertex_id]], const device GpuVertex* vertices [[buffer(0)]], constant PaintRules& rules [[buffer(1)]],
                                const device uchar* zones [[buffer(2)]]) {
    const device GpuVertex& v = vertices[vid];
    PaintVertex out;
    out.position = float4(v.u * 2 - 1, 1 - v.v * 2, 0, 1);
    out.at = paint_point(rules, float3(v.px, v.py, v.pz));
    out.normal = paint_direction(rules, unpack_direction(v.normal)) / 1000;
    out.zone = rules.glove ? 0 : int(zones[vid]);
    return out;
}

struct PaintedSheets {
    float4 colour [[color(0)]];
    float4 surface [[color(1)]];
    float4 normal [[color(2)]];
};
constexpr sampler kPaintSampler(filter::linear, mip_filter::linear, address::repeat);

fragment PaintedSheets paint_fragment(PaintVertex in [[stage_in]], constant PaintRules& rules [[buffer(1)]], constant float& size [[buffer(3)]],
                                      texture2d<float> marks [[texture(0)]], texture2d<float> detail [[texture(1)]], texture2d<float> artwork [[texture(2)]]) {
    const float2 uv = in.position.xy / size;
    float3 m = marks.sample(kPaintSampler, uv, level(paint_level(marks.get_width(), size))).xyz;
    if (rules.glove) m.z = marks.read(uint2(uv * float2(marks.get_width(), marks.get_height()))).z;  // A number, which must not blend.
    const float3 d = detail.sample(kPaintSampler, uv, level(paint_level(detail.get_width(), size))).xyz;
    const PaintSpot spot = paint_spot(rules, in.at, in.normal, uv, dfdx(in.at), -dfdy(in.at), in.zone, m, d);

    PaintArt art = {float3(1), float3(0)};
    if (paint_has_art(rules)) {
        const level l = level(paint_art_level(rules, spot, artwork.get_width()));
        art.colour = artwork.sample(kPaintSampler, paint_art_place(rules, spot.at, spot.normal), l).xyz;
        if (rules.finish == PH_FINISH_ENGRAVED)
            for (int i = 0; i < 3; ++i) art.engraved[i] = artwork.sample(kPaintSampler, paint_engraving_at(rules, spot, i), l).x;
    }
    const Painted p = paint(rules, spot, art);
    const float3 n = paint_normal(rules, spot, art, p.chip, dfdx(p.chip), -dfdy(p.chip));
    return {float4(p.colour, p.shift), float4(p.open, p.rough, p.metal, p.coat), float4(n * 0.5f + 0.5f, p.coat_rough)};
}

// Copies the sheets, and fills the gaps between their islands from the nearest edge.
vertex float4 paint_fill_vertex(uint vid [[vertex_id]]) { return float4(float2((vid << 1) & 2, vid & 2) * 2 - 1, 0, 1); }

inline bool is_painted(texture2d<float> normal, uint2 at) { return normal.read(at).z > 0.1f; }  // Nothing painted leans that far.

fragment PaintedSheets paint_fill_fragment(float4 position [[position]], texture2d<float> colour [[texture(0)]], texture2d<float> surface [[texture(1)]],
                                           texture2d<float> normal [[texture(2)]]) {
    constexpr int kReach = 6;
    const int2 ways[8] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
    const int2 here = int2(position.xy), last = int2(normal.get_width(), normal.get_height()) - 1;
    uint2 from = uint2(here);
    bool found = is_painted(normal, from);
    for (int r = 1; r <= kReach && !found; ++r)
        for (int i = 0; i < 8 && !found; ++i) {
            from = uint2(clamp(here + ways[i] * r, int2(0), last));
            found = is_painted(normal, from);
        }
    if (!found) return {float4(0.2f, 0.2f, 0.2f, 0), float4(1, 0.5f, 0, 0), float4(0.5f, 0.5f, 1, 0.3f)};
    return {colour.read(from), surface.read(from), normal.read(from)};
}
