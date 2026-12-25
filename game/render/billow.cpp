#include "render/billow.h"

#include <algorithm>
#include <array>

namespace ph {
namespace {

uint32_t scramble(uint32_t v) {
    v ^= v >> 16;
    v *= 0x7feb352du;
    v ^= v >> 15;
    v *= 0x846ca68bu;
    return v ^ (v >> 16);
}
float at_random(int x, int y, int cells, uint32_t salt) {
    x = ((x % cells) + cells) % cells;
    y = ((y % cells) + cells) % cells;
    return float(scramble(uint32_t(x) * 73856093u ^ uint32_t(y) * 19349663u ^ salt * 83492791u) >> 8) / 16777216.f;
}

// Round lumps pressed together, like a cauliflower: 1 on top of each, falling to 0 in the creases.
float lumps(float u, float v, int cells, uint32_t salt) {
    const float x = u * float(cells), y = v * float(cells);
    const int cx = int(floor(x)), cy = int(floor(y));
    float top = 0;
    for (int j = -1; j <= 1; ++j)
        for (int i = -1; i <= 1; ++i) {
            const int a = cx + i, b = cy + j;
            const float dx = float(a) + 0.15f + 0.7f * at_random(a, b, cells, salt) - x, dy = float(b) + 0.15f + 0.7f * at_random(a, b, cells, salt + 1) - y;
            const float radius = 0.72f + 0.30f * at_random(a, b, cells, salt + 2);
            const float inside = 1 - (dx * dx + dy * dy) / (radius * radius);
            if (inside > 0) top = max(top, sqrt(inside));
        }
    return top;
}

float soft_noise(float u, float v, int cells, uint32_t salt) {
    const float x = u * float(cells), y = v * float(cells);
    const int cx = int(floor(x)), cy = int(floor(y));
    const float fx = smoothstep(0, 1, x - float(cx)), fy = smoothstep(0, 1, y - float(cy));
    return mix(mix(at_random(cx, cy, cells, salt), at_random(cx + 1, cy, cells, salt), fx),
               mix(at_random(cx, cy + 1, cells, salt), at_random(cx + 1, cy + 1, cells, salt), fx), fy);
}

uint8_t to_byte(float v) { return uint8_t(saturate(v) * 255 + 0.5f); }

}  // namespace

std::vector<uint8_t> make_billow_picture() {
    constexpr int n = kBillowSize;
    std::vector<float> height(size_t(n * n));
    float low = 1e9f, high = -1e9f;
    for (int y = 0; y < n; ++y)
        for (int x = 0; x < n; ++x) {
            const float u = (float(x) + 0.5f) / n, v = (float(y) + 0.5f) / n;
            const float h = 0.70f * lumps(u, v, 5, 11) + 0.24f * lumps(u, v, 10, 23) + 0.06f * lumps(u, v, 19, 37);
            height[size_t(y * n + x)] = h;
            low = min(low, h), high = max(high, h);
        }
    std::vector<uint8_t> out(size_t(n * n * 4));
    const auto at = [&](int x, int y) { return (height[size_t(((y + n) % n) * n + (x + n) % n)] - low) / (high - low); };
    for (int y = 0; y < n; ++y)
        for (int x = 0; x < n; ++x) {
            const float u = (float(x) + 0.5f) / n, v = (float(y) + 0.5f) / n;
            uint8_t* p = &out[size_t((y * n + x) * 4)];
            // Averaged over a few points, so that creases do not sparkle.
            const float right = (at(x + 2, y) - at(x - 2, y) + at(x + 1, y) - at(x - 1, y)) * float(n) / 6, up = (at(x, y + 2) - at(x, y - 2) + at(x, y + 1) - at(x, y - 1)) * float(n) / 6;
            const float slow = 0.55f * soft_noise(u, v, 6, 51) + 0.30f * soft_noise(u, v, 13, 67) + 0.15f * soft_noise(u, v, 29, 79);
            p[0] = to_byte(right / 12 * 0.5f + 0.5f);
            p[1] = to_byte(up / 12 * 0.5f + 0.5f);
            p[2] = to_byte(at(x, y));
            p[3] = to_byte((slow - 0.5f) * 1.5f + 0.5f);
        }
    return out;
}

int order_sprites(const std::vector<GpuSprite>& sprites, const GpuFrame& f, GpuSprite* out, int most) {
    struct Place {
        float away;
        uint32_t which;
    };
    std::array<Place, size_t(kMostSprites) * 2> places;
    size_t count = 0;
    for (size_t i = 0; i < sprites.size() && count < places.size(); ++i) {
        const GpuSprite& s = sprites[i];
        const float reach = max(s.at_size.w, s.along.w) * 1.42f;
        const float4 c = f.view_projection * float4(s.at_size.xyz(), 1);
        // c.w is how far away it is. The projection's scale says how far the edges of the screen are at that distance.
        if (c.w < -reach) continue;
        // Smoke and light right at the eye have faded out, but would still cost a whole screen of work.
        if (c.w < 0.12f && !sprite_lies_flat(int(s.look.x)) && !sprite_follows(int(s.look.x))) continue;
        const float beside = c.w + reach * 2;
        if (abs(c.x) > beside + reach * f.projection.c[0].x || abs(c.y) > beside + reach * f.projection.c[1].y) continue;
        places[count++] = {c.w, uint32_t(i)};
    }
    std::sort(places.begin(), places.begin() + long(count), [](const Place& a, const Place& b) { return a.away != b.away ? a.away > b.away : a.which < b.which; });
    const size_t skip = count > size_t(most) ? count - size_t(most) : 0;
    for (size_t i = skip; i < count; ++i) out[i - skip] = sprites[places[i].which];
    return int(count - skip);
}

namespace {

// Where a sprite is on the screen: its middle in pixels from the top left, how far it reaches, and how far away it is.
struct OnScreen {
    float2 at;
    float reach = 0, away = 0;
};
OnScreen on_screen(const GpuSprite& s, const GpuFrame& f) {
    const float4 c = f.view_projection * float4(s.at_size.xyz(), 1);
    const float w = max(c.w, 0.05f), size = max(s.at_size.w * sprite_reach(int(s.look.x), s.glow.w, s.look.y), sprite_follows(int(s.look.x)) ? s.along.w : 0.f);
    return {{(c.x / w * 0.5f + 0.5f) * f.screen.x, (0.5f - c.y / w * 0.5f) * f.screen.y}, size * f.projection.c[1].y / w * 0.5f * f.screen.y, c.w};
}
// How many pixels of the screen it covers.
float area_of(const OnScreen& p, const GpuFrame& f) {
    const float w = min(p.at.x + p.reach, f.screen.x) - max(p.at.x - p.reach, 0.f), h = min(p.at.y + p.reach, f.screen.y) - max(p.at.y - p.reach, 0.f);
    return w > 0 && h > 0 ? w * h * 0.79f : 0;
}

}  // namespace

SpriteLayers arrange_sprites(const std::vector<GpuSprite>& sprites, const GpuFrame& f, const SpriteLayers& last, float most_work, GpuSprite* out, int most) {
    std::array<GpuSprite, size_t(kMostSprites)> all;
    std::array<OnScreen, size_t(kMostSprites)> places;  // Of the smoke, in the order it is drawn in.
    const int count = order_sprites(sprites, f, all.data(), std::min(most, kMostSprites));
    const float screen = f.screen.x * f.screen.y;
    SpriteLayers layers;
    layers.from = {f.screen.x, f.screen.y};
    const auto is_smoke = [&](const GpuSprite& s, const OnScreen& p) {
        const int kind = int(s.look.x);
        // The flash of a bang covers most of the screen, and is soft at that size.
        return kind == PH_SPRITE_PUFF || kind == PH_SPRITE_WISP || kind == PH_SPRITE_GLOW || (kind == PH_SPRITE_FLARE && area_of(p, f) > screen * 0.15f);
    };
    for (int i = 0; i < count; ++i)
        if (sprite_lies_flat(int(all[size_t(i)].look.x))) out[layers.flat++] = all[size_t(i)];
    float work = 0;
    for (int i = count - 1; i >= 0; --i) {
        const GpuSprite& s = all[size_t(i)];
        const OnScreen p = on_screen(s, f);
        if (sprite_lies_flat(int(s.look.x)) || !is_smoke(s, p)) continue;
        const float area = area_of(p, f);
        if (area <= 0) continue;
        work += area / screen;
        layers.from = {max(min(layers.from.x, p.at.x - p.reach), 0.f), max(min(layers.from.y, p.at.y - p.reach), 0.f)};
        layers.to = {min(max(layers.to.x, p.at.x + p.reach), f.screen.x), min(max(layers.to.y, p.at.y + p.reach), f.screen.y)};
        places[size_t(layers.smoke)] = p;
        out[layers.flat + layers.smoke++] = s;
    }
    for (const int step : {2, 3, 4, 6, 8}) {
        layers.step = step;
        // Goes back to a sharper picture only when that is well within the limit.
        if (work <= float(step * step) * most_work * (step < last.step && last.smoke > 0 ? 0.75f : 1.f)) break;
    }
    const GpuSprite* smoke = out + layers.flat;
    for (int i = 0; i < count; ++i) {
        GpuSprite s = all[size_t(i)];
        const OnScreen p = on_screen(s, f);
        if (sprite_lies_flat(int(s.look.x)) || is_smoke(s, p)) continue;
        float shows = 1;
        for (int j = 0; j < layers.smoke && places[size_t(j)].away < p.away && shows > 0.01f; ++j) {
            const GpuSprite& puff = smoke[j];
            if (int(puff.look.x) != PH_SPRITE_PUFF) continue;
            const float2 off = (p.at - places[size_t(j)].at) * (sprite_reach(PH_SPRITE_PUFF, puff.glow.w, puff.look.y) / max(places[size_t(j)].reach, 1.f));
            shows *= 1 - puff.colour.w * puff_cover(dot(off, off), 0.6f, 0.5f, puff.glow.w, puff.look.y);
        }
        s.glow.w = shows;
        if (shows > 0.01f) out[layers.flat + layers.smoke + layers.sharp++] = s;
    }
    return layers;
}

}  // namespace ph
