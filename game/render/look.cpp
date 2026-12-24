#include "render/look.h"

#include "render/shading.h"

namespace ph {
namespace {

// The art book draws with three.js. Its tone curve divides by 0.6 first, and its exposure is 1.0
// where ours is 0.5, so its light values are this much larger here.
constexpr float kFromArtBook = 1.f / (0.6f * 0.5f);
constexpr float kArtBookFill = 0.85f;  // The art book's strength for light from all around.

// The art book writes its fill colours as screen values raised to 2.2.
float3 gamma(float r, float g, float b) { return {pow(r, 2.2f), pow(g, 2.2f), pow(b, 2.2f)}; }

struct TimeOfDay {
    uint32_t sun, haze;
    float elevation, intensity, sky, lamps;
};
constexpr TimeOfDay kTimes[kPhaseCount] = {
    {0xFFE8D5, 0xDCCDB4, 42, 3.0f, 1.00f, 0.5f},  // Hiding, 5200 K
    {0xFFE0C5, 0xDCC4A0, 34, 3.4f, 0.90f, 1.0f},  // Active Hunt, 4800 K
    {0xFFD5AD, 0xD8A878, 18, 4.0f, 0.75f, 2.6f},  // Final Frenzy, 4200 K
};

float channel(uint32_t v) {
    float c = float(v & 255) / 255.f;
    return c <= 0.04045f ? c / 12.92f : pow((c + 0.055f) / 1.055f, 2.4f);
}

}  // namespace

float3 hex(uint32_t rgb) { return {channel(rgb >> 16), channel(rgb >> 8), channel(rgb)}; }

Look look_for(Phase phase) {
    const TimeOfDay& t = kTimes[int(phase)];
    Look look;
    look.sun_colour = hex(t.sun) * (t.intensity * kFromArtBook);
    look.sun_elevation = t.elevation;

    const float fill = t.sky * kArtBookFill * kFromArtBook;
    const float low = 1 - (t.elevation - 18) / 24;  // A lower sun turns the horizon more orange.
    look.fill_zenith = gamma(0.43f, 0.53f, 0.74f) * (1.55f * fill);
    look.fill_middle = gamma(0.62f, 0.70f, 0.84f) * (1.5f * fill);
    look.fill_horizon = mix(gamma(0.96f, 0.86f, 0.72f), gamma(1.f, 0.74f, 0.48f), low) * (1.7f * fill);
    look.fill_ground = gamma(0.75f, 0.60f, 0.45f) * (0.62f * fill);
    look.fill_glow = hex(t.sun) * fill;

    look.sky_top = hex(0x4A6FA5);
    look.sky_low = hex(0x6E7FA8);
    look.sky_haze = aces_filmic(hex(t.haze) * (1.05f * kFromArtBook * look.exposure));  // As the art book's backdrop appears.

    look.rim_colour = hex(0xFFD9A0) * (1.6f * kFromArtBook);
    look.lamp_strength = t.lamps;
    return look;
}

void Daylight::set(Phase phase) {
    target_ = phase;
    for (int i = 0; i < kPhaseCount; ++i) {
        weight_[i] = i == int(phase) ? 1.f : 0.f;
        speed_[i] = 0;
    }
}

// A spring with no bounce. It gives the same result at any frame rate, and the light can change
// direction part way without a jump.
void Daylight::advance(float seconds) {
    const float stiffness = 1.7f, kept = exp(-stiffness * seconds);
    bool settled = true;
    for (int i = 0; i < kPhaseCount; ++i) {
        const float goal = i == int(target_) ? 1.f : 0.f, away = weight_[i] - goal;
        const float push = (speed_[i] + stiffness * away) * seconds;
        weight_[i] = goal + (away + push) * kept;
        speed_[i] = (speed_[i] - stiffness * push) * kept;
        settled = settled && abs(weight_[i] - goal) < 5e-4f && abs(speed_[i]) < 5e-4f;
    }
    if (settled) set(target_);
}

Look Daylight::look() const {
    Look out = look_for(target_);
    if (weight(target_) == 1) return out;
    Look all[kPhaseCount];
    for (int i = 0; i < kPhaseCount; ++i) all[i] = look_for(Phase(i));
    auto blend = [&](auto Look::*part) {
        auto sum = all[0].*part * weight_[0];
        for (int i = 1; i < kPhaseCount; ++i) sum = sum + all[i].*part * weight_[i];
        out.*part = sum;
    };
    for (auto part : {&Look::sun_colour, &Look::fill_zenith, &Look::fill_middle, &Look::fill_horizon, &Look::fill_ground,
                      &Look::fill_glow, &Look::sky_top, &Look::sky_low, &Look::sky_haze, &Look::rim_colour})
        blend(part);
    for (auto part : {&Look::sun_elevation, &Look::lamp_strength}) blend(part);
    return out;
}

float3 sun_direction(float elevation, float heading) {
    float e = radians(elevation), h = radians(heading);
    return normalize({sin(h) * cos(e), sin(e), -cos(h) * cos(e)});
}

float3 light_for_screen_colour(float3 screen, float exposure) {
    // Undo aces_filmic one step at a time: the last matrix, the curve, then the first matrix.
    float4x4 out;
    out.c[0] = {1.60475f, -0.10208f, -0.00327f, 0};
    out.c[1] = {-0.53108f, 1.10813f, -0.07276f, 0};
    out.c[2] = {-0.07367f, -0.00605f, 1.07602f, 0};
    float4x4 in;
    in.c[0] = {0.59719f, 0.07600f, 0.02840f, 0};
    in.c[1] = {0.35458f, 0.90834f, 0.13383f, 0};
    in.c[2] = {0.04823f, 0.01566f, 0.83777f, 0};
    float3 y = (inverse(out) * float4(screen, 0)).xyz();
    auto undo = [](float v) {
        v = clamp(v, 0.f, 0.98f);
        float a = 1 - 0.983729f * v, b = 0.0245786f - 0.4329510f * v, c = -0.000090537f - 0.238081f * v;
        return (-b + sqrt(b * b - 4 * a * c)) / (2 * a);
    };
    float3 light = (inverse(in) * float4(undo(y.x), undo(y.y), undo(y.z), 0)).xyz();
    return max(light, float3(0.f)) / exposure;
}

}  // namespace ph
