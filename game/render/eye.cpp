#include "render/eye.h"

namespace ph {
namespace {

constexpr float kDim = 0.45f;       // Rooms darker than this part of the open brighten.
constexpr float kMakesUp = 0.9f;   // How much of the difference. A cellar should still feel darker than a kitchen.
constexpr float kMostStops = 2.3f;
constexpr float kSeconds = 0.35f;   // To cover most of the change.
constexpr float kJump = 3;          // Metres in one picture.

}  // namespace

float BrightnessMap::at(float3 p) const {
    if (values.empty()) return 0;
    const float3 q = (p - origin) / spacing;
    const float x = clamp(q.x, 0, float(width - 1)), y = clamp(q.y, 0, float(height - 1)), z = clamp(q.z, 0, float(depth - 1));
    const int x0 = int(x), y0 = int(y), z0 = int(z);
    float sum = 0;
    for (int k = 0; k < 8; ++k) {
        const int i = k & 1, j = k >> 1 & 1, l = k >> 2;
        const float share = (i ? x - float(x0) : 1 - x + float(x0)) * (j ? y - float(y0) : 1 - y + float(y0)) * (l ? z - float(z0) : 1 - z + float(z0));
        if (share > 0) sum += share * values[size_t(((z0 + l) * height + y0 + j) * width + x0 + i)];
    }
    return sum;
}

float EyeAdjustment::adjust(float around, float open, float3 camera, float seconds) {
    const float dim = kDim * open / max(around, 1e-6f);
    const float goal = open > 0 ? clamp(kMakesUp * std::log2(dim), 0, kMostStops) : 0;
    if (stops_ < 0 || length(camera - last_) > kJump) stops_ = goal;
    else stops_ += (goal - stops_) * (1 - exp(-max(seconds, 0.f) / kSeconds));
    last_ = camera;
    return exp2(stops_);
}

}  // namespace ph
