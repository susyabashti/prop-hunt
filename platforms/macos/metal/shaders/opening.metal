// The studio's film at the start of the game. What it looks like is in render/opening.h, which every platform shares.
#include <metal_stdlib>
using namespace metal;
#include "render/opening.h"

struct FilmCorner {
    float4 place [[position]];
    float4 colour;
};

// The ninja and the effects: triangles in points of the film.
vertex FilmCorner film_vertex(uint id [[vertex_id]], constant GpuFilmCorner* corners [[buffer(0)]], constant GpuOpening& f [[buffer(1)]]) {
    const GpuFilmCorner c = corners[id];
    const float2 at = (float2(c.at) - f.seen.xy) / f.seen.zw;
    return {float4(at.x * 2 - 1, 1 - at.y * 2, 0, 1), unpack_unorm4x8_to_float(c.colour)};
}
fragment float4 film_fragment(FilmCorner in [[stage_in]]) { return float4(in.colour.rgb * in.colour.a, in.colour.a); }

struct FilmPictures {
    texture2d<float> hills_picture, logo_picture, ninja_picture;
    float2 hills(float2 at, float blur) const thread {
        constexpr sampler s(filter::linear, mip_filter::linear, address::clamp_to_edge);
        return hills_picture.sample(s, at, level(blur)).xy;
    }
    float2 logo(float2 at, float2 across, float2 down) const thread {
        constexpr sampler s(filter::linear, mip_filter::linear, address::clamp_to_edge, max_anisotropy(8));
        if (any(at <= 0) || any(at >= 1)) return 0;
        return logo_picture.sample(s, at, gradient2d(across, down)).xy;
    }
    float4 ninja(float2 at) const thread {
        constexpr sampler s(filter::linear, address::clamp_to_edge);
        return ninja_picture.sample(s, at, level(0));
    }
};

struct FilmScreen {
    float4 place [[position]];
};
vertex FilmScreen film_screen_vertex(uint id [[vertex_id]]) { return {float4(id == 1 ? 3 : -1, id == 2 ? 3 : -1, 0, 1)}; }
fragment float4 film_screen_fragment(FilmScreen in [[stage_in]], constant GpuOpening& f [[buffer(0)]], constant float2& size [[buffer(1)]],
                                     texture2d<float> hills [[texture(0)]], texture2d<float> logo [[texture(1)]], texture2d<float> ninja [[texture(2)]]) {
    const FilmPictures pictures = {hills, logo, ninja};
    return film_colour(f, pictures, f.seen.xy + in.place.xy / size * f.seen.zw, f.seen.z / size.x);
}

// Lays the finished film over a picture of the game. Only for pictures without a window, where the Mac does not do it.
fragment float4 film_over_fragment(FilmScreen in [[stage_in]], texture2d<float> film [[texture(0)]]) { return film.read(uint2(in.place.xy)); }
