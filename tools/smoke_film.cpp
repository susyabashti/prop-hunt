// Draws the cloud of a new disguise from its own code, without a Mac, one moment after another. The Loadout shows it on the
// barrel, and a smaller cloud for every smoke in its list. The game gives them their colour, so they are drawn white here.
//
// Run it with the file to write: kAcross by kDown pictures, each kSide wide, four bytes for each point.
// art/effects/smoke_film.py makes the picture for the game out of that.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <thread>
#include <vector>

#include "play/effects.h"
#include "sim/forms.h"

using namespace ph;

int main(int argc, char** argv) {
    constexpr int kAcross = 6, kDown = 4, kSide = 400, kSamples = 4;
    constexpr float kEachSecond = 30, kWide = 2.5f;  // Of the barrel's height.
    if (argc != 2) return std::fprintf(stderr, "smoke_film FILE\n"), 1;
    const float3 barrel = form_table()[size_t(find_form("wine-barrel"))].size;
    Scene scene;
    Effects effects(scene);
    effects.change_form({0, 0, 0}, barrel, 0xFFFFFF);
    // The last one is for the list: a low round cloud says "smoke" at that size, and the barrel's is as square as the barrel.
    Scene alone;
    Effects one(alone);
    one.change_form({0, 0, 0}, {1.3f, 0.5f, 1.04f}, 0xFFFFFF);
    for (int i = 0; i < 26; ++i) one.update(alone, 1.f / 120);

    CloudLight light = {};
    light.to_sun = normalize(float3(-0.95f, 0.80f, 0.15f));
    light.sun = float3(3.6f);
    light.above = float3(0.24f), light.below = float3(0.13f);
    light.shade_from = light.shade_middle = light.shade_to = 1;
    const float3 middle(0, barrel.y * 0.6f, 0), eye = middle + float3(0, 0.55f, 4.2f);
    const float3 ahead = normalize(middle - eye), right = normalize(cross(ahead, float3(0, 1, 0))), up = cross(right, ahead);
    const float reach = kWide * barrel.y * 0.5f / length(middle - eye);

    std::vector<uint8_t> out(size_t(kAcross * kDown * kSide * kSide * 4));
    for (int picture = 0; picture < kAcross * kDown; ++picture) {
        for (int i = 0; i < 4; ++i) effects.update(scene, 1 / (4 * kEachSecond));
        const bool last = picture == kAcross * kDown - 1;
        const auto& clouds = (last ? alone : scene).clouds;
        if (clouds.empty()) continue;
        const SmokeCloud& c = *clouds[0];
        const auto rows = [&](int from, int to) {
            for (int y = from; y < to; ++y)
                for (int x = 0; x < kSide; ++x) {
                    float4 sum;
                    for (int k = 0; k < kSamples; ++k) {
                        const float a = (float(x) + (k % 2 ? 0.75f : 0.25f)) / kSide * 2 - 1, b = 1 - (float(y) + (k / 2 ? 0.75f : 0.25f)) / kSide * 2;
                        const float start = (float((x * 5 + y * 3 + k * 7) % 16) + 0.5f) / 16;
                        sum = sum + see_cloud(c.gpu, c.air_grid(), c.light_grid(), noise_grid(), eye, normalize(ahead + right * (a * reach) + up * (b * reach)), 0, 100, start, light).colour;
                    }
                    sum = sum * (1.f / kSamples);
                    if (sum.w < 0.002f) continue;
                    uint8_t* p = &out[size_t(((picture / kAcross * kSide + y) * kAcross * kSide + picture % kAcross * kSide + x) * 4)];
                    // Bright parts come close to white and never quite get there.
                    const float much = sum.y / sum.w, seen = 1 - std::exp(-4.f * much);
                    p[0] = p[1] = p[2] = uint8_t(255 * clamp(std::pow(seen, 1 / 1.2f), 0.f, 1.f) + 0.5f);
                    p[3] = uint8_t(255 * clamp(sum.w, 0.f, 1.f) + 0.5f);
                }
        };
        const int parts = std::max(1, int(std::thread::hardware_concurrency()));
        std::vector<std::thread> all;
        for (int i = 0; i < parts; ++i) all.emplace_back(rows, kSide * i / parts, kSide * (i + 1) / parts);
        for (std::thread& t : all) t.join();
    }
    std::FILE* file = std::fopen(argv[1], "wb");
    if (!file || std::fwrite(out.data(), 1, out.size(), file) != out.size()) return std::fprintf(stderr, "Cannot write %s\n", argv[1]), 1;
    std::fclose(file);
}
