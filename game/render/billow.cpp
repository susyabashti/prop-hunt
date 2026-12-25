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
        const float beside = c.w + reach * 2;
        if (abs(c.x) > beside + reach * f.projection.c[0].x || abs(c.y) > beside + reach * f.projection.c[1].y) continue;
        places[count++] = {c.w, uint32_t(i)};
    }
    std::sort(places.begin(), places.begin() + long(count), [](const Place& a, const Place& b) { return a.away != b.away ? a.away > b.away : a.which < b.which; });
    const size_t skip = count > size_t(most) ? count - size_t(most) : 0;
    for (size_t i = skip; i < count; ++i) out[i - skip] = sprites[places[i].which];
    return int(count - skip);
}

}  // namespace ph
