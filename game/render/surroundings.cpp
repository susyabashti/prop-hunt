#include "render/surroundings.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <string_view>

#include "render/pack.h"

namespace ph {
namespace {

struct Texel {
    float3 towards, light;
    float share;  // Of all directions.
};

// The middle of each texel of a picture of all directions. stage_place() turned round.
std::vector<Texel> texels(int width, int height) {
    std::vector<Texel> out;
    out.reserve(size_t(width * height));
    for (int y = 0; y < height; ++y) {
        const float up = kPi * (0.5f - (float(y) + 0.5f) / float(height)), flat = cos(up), high = kPi / float(height);
        for (int x = 0; x < width; ++x) {
            const float turn = 2 * kPi * ((float(x) + 0.5f) / float(width) - 0.5f);
            out.push_back({{cos(turn) * flat, sin(up), sin(turn) * flat}, {}, flat * high * high / (4 * kPi)});
        }
    }
    return out;
}

// The same picture at half the size.
std::vector<Texel> halved(const std::vector<Texel>& from, int width, int height) {
    std::vector<Texel> out = texels(width / 2, height / 2);
    for (int y = 0; y < height / 2; ++y)
        for (int x = 0; x < width / 2; ++x) {
            float3 light;
            for (int i = 0; i < 4; ++i) light += from[size_t((2 * y + i / 2) * width + 2 * x + i % 2)].light * 0.25f;
            out[size_t(y * width / 2 + x)].light = light;
        }
    return out;
}

// What a surface of this roughness sends back when it is looked at straight on.
float3 reflected(const std::vector<Texel>& from, float3 towards, float a2) {
    float3 sum;
    float weights = 0;
    for (const Texel& t : from) {
        const float n_l = dot(t.towards, towards);
        if (n_l <= 0) continue;
        const float n_h2 = (1 + n_l) / 2, d = n_h2 * (a2 - 1) + 1, weight = n_l * t.share / (d * d);
        sum += t.light * weight;
        weights += weight;
    }
    return sum / weights;
}

}  // namespace

bool Surroundings::read(std::span<const uint8_t> file, std::string& error) {
    const std::string_view text(reinterpret_cast<const char*>(file.data()), std::min<size_t>(file.size(), 1024));
    const size_t head = text.find("\n\n"), end = head == text.npos ? head : text.find('\n', head + 2);
    if (!text.starts_with("#?") || end == text.npos || std::sscanf(std::string(text.substr(head + 2, end - head - 2)).c_str(), "-Y %d +X %d", &height, &width) != 2)
        return error = "It is not a Radiance picture", false;
    if (width < 16 || width > 1024 || height * 2 != width || width % 8 || file.size() - end - 1 != size_t(width * height * 4))
        return error = "It has to show all directions, twice as wide as high, without compression", false;

    std::vector<Texel> sharp = texels(width, height);
    const uint8_t* from = file.data() + end + 1;
    for (Texel& t : sharp) {
        const float size = std::ldexp(1.f, int(from[3]) - 136);
        if (from[3]) t.light = float3(float(from[0]) + 0.5f, float(from[1]) + 0.5f, float(from[2]) + 0.5f) * size;
        from += 4;
    }

    // Matt surfaces only need the broadest changes from one side to another.
    around = {};
    for (const Texel& t : sharp) {
        const float3 d = t.towards;
        const float part[9] = {1, d.y, d.z, d.x, d.x * d.y, d.y * d.z, 3 * d.z * d.z - 1, d.x * d.z, d.x * d.x - d.y * d.y};
        // How strongly each counts, times how much of it is left once a matt surface has gathered it.
        static constexpr float kCounts[9] = {1, 3 * 2 / 3.f, 3 * 2 / 3.f, 3 * 2 / 3.f, 15 / 4.f, 15 / 4.f, 5 / 16.f, 15 / 4.f, 15 / 16.f};
        for (size_t i = 0; i < 9; ++i) around[i] = around[i] + float4(t.light * (part[i] * kCounts[i] * t.share), 0);
    }

    // The rougher, the wider the blur, and the smaller a picture is enough to work it out from.
    const std::vector<Texel> half = halved(sharp, width, height), quarter = halved(half, width / 2, height / 2);
    for (size_t level = 0; level < mirrored.size(); ++level) {
        const float roughness = float(level) / float(mirrored.size() - 1), a = roughness * roughness;
        const std::vector<Texel>& source = level == 1 ? sharp : level == 2 ? half : quarter;
        mirrored[level].clear();
        mirrored[level].reserve(sharp.size());
        for (const Texel& t : sharp) mirrored[level].push_back(pack_half4({level == 0 ? t.light : reflected(source, t.towards, a * a), 1}));
    }
    return true;
}

}  // namespace ph
