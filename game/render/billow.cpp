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

void keep_from_glaring(GpuSprite* sprites, int count, float eye) {
    if (eye <= 1) return;
    for (int i = 0; i < count; ++i)
        if (sprite_shines(int(sprites[i].look.x))) sprites[i].glow = float4(sprites[i].glow.xyz() / eye, sprites[i].glow.w);
}

namespace {

// Where a sprite is on the screen: its middle in pixels from the top left, how far it reaches, and how far away it is.
struct OnScreen {
    float2 at;
    float reach = 0, away = 0;
};
// A part of the screen, in pixels from the top left.
struct Part {
    float2 from, to;
};
OnScreen on_screen(const GpuSprite& s, const GpuFrame& f) {
    const float4 c = f.view_projection * float4(s.at_size.xyz(), 1);
    const float w = max(c.w, 0.05f), size = max(s.at_size.w * sprite_reach(int(s.look.x), s.glow.w, s.look.y), sprite_follows(int(s.look.x)) ? s.along.w : 0.f);
    return {{(c.x / w * 0.5f + 0.5f) * f.screen.x, (0.5f - c.y / w * 0.5f) * f.screen.y}, size * f.projection.c[1].y / w * 0.5f * f.screen.y, c.w};
}
Part part_of(const OnScreen& p, const GpuFrame& f) {
    return {{max(p.at.x - p.reach, 0.f), max(p.at.y - p.reach, 0.f)}, {min(p.at.x + p.reach, f.screen.x), min(p.at.y + p.reach, f.screen.y)}};
}
// The same for something that lies flat, by its corners.
Part part_of_flat(const GpuSprite& s, const GpuFrame& f) {
    const SpriteFrame frame = sprite_frame(s, f.camera_near.xyz(), {1, 0, 0}, {0, 1, 0});
    Part part = {{f.screen.x, f.screen.y}, {0, 0}};
    for (int i = 0; i < 4; ++i) {
        const float3 corner = s.at_size.xyz() + frame.right * (i & 1 ? s.at_size.w : -s.at_size.w) + frame.up * (i & 2 ? s.at_size.w : -s.at_size.w);
        const float4 c = f.view_projection * float4(corner, 1);
        if (c.w < 0.05f) return {{0, 0}, {f.screen.x, f.screen.y}};  // It goes on behind the eye.
        const float x = (c.x / c.w * 0.5f + 0.5f) * f.screen.x, y = (0.5f - c.y / c.w * 0.5f) * f.screen.y;
        part = {{max(min(part.from.x, x), 0.f), max(min(part.from.y, y), 0.f)}, {min(max(part.to.x, x), f.screen.x), min(max(part.to.y, y), f.screen.y)}};
    }
    return part;
}
// The same for a box, which can also be all around the eye.
Part part_of_box(float3 low, float3 up, const GpuFrame& f) {
    Part part = {{f.screen.x, f.screen.y}, {0, 0}};
    int behind = 0;
    for (int i = 0; i < 8; ++i) {
        const float4 c = f.view_projection * float4(i & 1 ? up.x : low.x, i & 2 ? up.y : low.y, i & 4 ? up.z : low.z, 1);
        if (c.w < 0.05f) {
            ++behind;
            continue;
        }
        const float x = (c.x / c.w * 0.5f + 0.5f) * f.screen.x, y = (0.5f - c.y / c.w * 0.5f) * f.screen.y;
        part = {{max(min(part.from.x, x), 0.f), max(min(part.from.y, y), 0.f)}, {min(max(part.to.x, x), f.screen.x), min(max(part.to.y, y), f.screen.y)}};
    }
    if (behind == 8) return {};
    return behind ? Part{{0, 0}, {f.screen.x, f.screen.y}} : part;
}
// How many pixels of the screen something round covers in there.
float area_of(const Part& p) {
    const float w = p.to.x - p.from.x, h = p.to.y - p.from.y;
    return w > 0 && h > 0 ? w * h * 0.79f : 0;
}

// How much of the screen these puffs hide completely, by looking at a few hundred places.
float hidden_by(const GpuSprite* smoke, const OnScreen* places, int count, const GpuFrame& f, const std::vector<std::shared_ptr<const SmokeCloud>>& clouds) {
    constexpr int kAcross = 24, kDown = 16;
    std::array<float, size_t(kAcross * kDown)> through;
    through.fill(1);
    const float2 cell = {f.screen.x / kAcross, f.screen.y / kDown};
    for (int i = 0; i < count; ++i) {
        const GpuSprite& s = smoke[i];
        const OnScreen& p = places[i];
        if (int(s.look.x) == PH_SPRITE_CLOUD) {
            const float3 right(f.view.c[0].x, f.view.c[1].x, f.view.c[2].x), up(f.view.c[0].y, f.view.c[1].y, f.view.c[2].y), front(-f.view.c[0].z, -f.view.c[1].z, -f.view.c[2].z);
            for (int y = int(s.along.y / cell.y); y <= min(int(s.along.w / cell.y), kDown - 1); ++y)
                for (int x = int(s.along.x / cell.x); x <= min(int(s.along.z / cell.x), kAcross - 1); ++x) {
                    float& left = through[size_t(y * kAcross + x)];
                    if (left < 0.015f) continue;
                    const float3 way = front + right * (((float(x) + 0.5f) / kAcross * 2 - 1) / f.projection.c[0].x) + up * ((1 - (float(y) + 0.5f) / kDown * 2) / f.projection.c[1].y);
                    left *= clouds[size_t(s.look.z)]->shows(f.camera_near.xyz() + way * PH_CLOUD_BEGINS, f.camera_near.xyz() + way * 200.f);
                }
            continue;
        }
        if (int(s.look.x) != PH_SPRITE_PUFF || p.away <= 0) continue;
        const float opacity = s.colour.w * saturate((p.away - 0.12f) / 0.45f), size = p.reach / max(sprite_reach(PH_SPRITE_PUFF, s.glow.w, s.look.y), 0.01f);
        if (opacity < 0.1f || p.reach < 1) continue;
        const int x0 = max(int((p.at.x - p.reach) / cell.x), 0), x1 = min(int((p.at.x + p.reach) / cell.x), kAcross - 1);
        const int y0 = max(int((p.at.y - p.reach) / cell.y), 0), y1 = min(int((p.at.y + p.reach) / cell.y), kDown - 1);
        for (int y = y0; y <= y1; ++y)
            for (int x = x0; x <= x1; ++x) {
                float& left = through[size_t(y * kAcross + x)];
                if (left < 0.015f) continue;
                const float2 off = (float2((float(x) + 0.5f) * cell.x, (float(y) + 0.5f) * cell.y) - p.at) * (1 / size);
                left *= 1 - opacity * puff_cover(dot(off, off), 0.6f, 0.5f, s.glow.w, s.look.y);
            }
    }
    return float(std::count_if(through.begin(), through.end(), [](float t) { return t < 0.015f; })) / float(through.size());
}

}  // namespace

SpriteLayers arrange_sprites(const std::vector<GpuSprite>& sprites, const GpuFrame& f, const SpriteLayers& last, float most_work, GpuSprite* out, int most,
                             const std::vector<std::shared_ptr<const SmokeCloud>>& clouds) {
    std::array<GpuSprite, size_t(kMostSprites)> all;
    std::array<OnScreen, size_t(kMostSprites)> places;  // Of the smoke, in the order it is drawn in.
    const int count = order_sprites(sprites, f, all.data(), std::min(most, kMostSprites) - PH_MAX_CLOUDS);
    const float screen = f.screen.x * f.screen.y;
    SpriteLayers layers;
    layers.from = {f.screen.x, f.screen.y};
    const auto is_smoke = [&](const GpuSprite& s, const OnScreen& p) {
        const int kind = int(s.look.x);
        // The flash of a bang covers most of the screen, and is soft at that size.
        return kind == PH_SPRITE_PUFF || kind == PH_SPRITE_WISP || kind == PH_SPRITE_GLOW || ((kind == PH_SPRITE_FLARE || kind == PH_SPRITE_FIRE) && area_of(part_of(p, f)) > screen * 0.15f);
    };
    for (int i = 0; i < count; ++i) {
        const int kind = int(all[size_t(i)].look.x);
        if (sprite_lies_flat(kind) && kind != PH_SPRITE_SHOCK) out[layers.flat++] = all[size_t(i)];
    }
    float work = 0;
    const auto add_smoke = [&](const GpuSprite& s, const OnScreen& p, const Part& part, float share) {
        const float area = area_of(part) * share;
        if (area <= 0) return;
        work += area / screen;
        layers.from = {min(layers.from.x, part.from.x), min(layers.from.y, part.from.y)};
        layers.to = {max(layers.to.x, part.to.x), max(layers.to.y, part.to.y)};
        places[size_t(layers.smoke)] = p;
        out[layers.flat + layers.smoke++] = s;
    };
    struct Whole {
        GpuSprite sprite;
        OnScreen place;
        Part part;
    };
    std::array<Whole, PH_MAX_CLOUDS> wholes;
    size_t whole = 0, next = 0;
    for (size_t i = 0; i < clouds.size() && whole < wholes.size(); ++i) {
        const GpuCloud& c = clouds[i]->gpu;
        const Part part = part_of_box(c.from.xyz(), c.to.xyz(), f);
        if (area_of(part) <= 0) continue;
        Whole w;
        w.part = part;
        w.sprite = {};
        w.sprite.at_size = float4((c.from.xyz() + c.to.xyz()) * 0.5f, 0);
        w.sprite.along = {part.from.x, part.from.y, part.to.x, part.to.y};
        w.sprite.colour = {0, 0, 0, 1};
        w.sprite.look = {float(PH_SPRITE_CLOUD), c.colour.w, float(i), 0};
        w.place.away = (f.view_projection * float4(w.sprite.at_size.xyz(), 1)).w;
        size_t at = whole++;  // The nearest comes first.
        for (; at > 0 && wholes[at - 1].place.away > w.place.away; --at) wholes[at] = wholes[at - 1];
        wholes[at] = w;
    }
    const auto add_clouds = [&](float nearer_than) {
        // One look through a cloud costs about as much as this many puffs, and more once it is so thin that it never ends
        // inside.
        for (; next < whole && wholes[next].place.away < nearer_than; ++next) add_smoke(wholes[next].sprite, wholes[next].place, wholes[next].part, 12 + 20 * wholes[next].sprite.look.y);
    };
    for (int i = count - 1; i >= 0; --i) {
        const GpuSprite& s = all[size_t(i)];
        const OnScreen p = on_screen(s, f);
        if (sprite_lies_flat(int(s.look.x)) || !is_smoke(s, p)) continue;
        add_clouds(p.away);
        add_smoke(s, p, part_of(p, f), 1);
    }
    add_clouds(1e9f);
    // The ring of a bang runs along the ground, under all smoke. It is soft too, and half of its square is empty.
    for (int i = count - 1; i >= 0; --i) {
        const GpuSprite& s = all[size_t(i)];
        if (int(s.look.x) == PH_SPRITE_SHOCK) add_smoke(s, on_screen(s, f), part_of_flat(s, f), 0.5f);
    }
    // A smaller screen has room for a finer picture, because what counts is how many points there are in all.
    most_work *= max(1.f, 3456.f * 2234.f / screen);
    for (const int step : {2, 3, 4, 6, 8}) {
        layers.step = step;
        // Goes back to a sharper picture only when that is well within the limit.
        if (work <= float(step * step) * most_work * (step < last.step && last.smoke > 0 ? 0.75f : 1.f)) break;
    }
    const GpuSprite* smoke = out + layers.flat;
    layers.hidden = hidden_by(smoke, places.data(), layers.smoke, f, clouds);
    for (int i = 0; i < count; ++i) {
        GpuSprite s = all[size_t(i)];
        const OnScreen p = on_screen(s, f);
        if (sprite_lies_flat(int(s.look.x)) || is_smoke(s, p)) continue;
        // Flames are deep, so smoke only hides them once it is well in front. Otherwise the dust of a hit would hide its flash.
        const int kind = int(s.look.x);
        const float front = p.away - (kind == PH_SPRITE_FLARE || kind == PH_SPRITE_TONGUE || kind == PH_SPRITE_FIRE ? max(s.at_size.w, 0.15f) : 0.f);
        float shows = 1;
        const float3 eye = f.camera_near.xyz();
        for (size_t j = 0; j < whole && shows > 0.01f; ++j)
            if (front > 0) shows *= clouds[size_t(wholes[j].sprite.look.z)]->shows(eye, eye + (s.at_size.xyz() - eye) * (front / max(p.away, front)));
        for (int j = 0; j < layers.smoke && places[size_t(j)].away < front && shows > 0.01f; ++j) {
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
