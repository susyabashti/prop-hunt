#include "core/grid.h"

namespace ph {
namespace {
constexpr int kTurnBits = 11;
constexpr float kLargestPart = 0.70710678f;
}  // namespace

GridPose to_grid(const Pose& pose) {
    GridPose g;
    g.x = int32_t(std::lround(pose.position.x * kGridPerMetre));
    g.y = int32_t(std::lround(pose.position.y * kGridPerMetre));
    g.z = int32_t(std::lround(pose.position.z * kGridPerMetre));
    // The largest of the four parts follows from the other three.
    float parts[4] = {pose.turn.x, pose.turn.y, pose.turn.z, pose.turn.w};
    int largest = 3;
    for (int i = 0; i < 3; ++i)
        if (abs(parts[i]) > abs(parts[largest]) + 0.001f) largest = i;
    const float sign = parts[largest] < 0 ? -1.f : 1.f;
    constexpr int kHalf = (1 << (kTurnBits - 1)) - 1;
    g.turn = uint64_t(largest);
    int shift = 2;
    for (int i = 0; i < 4; ++i) {
        if (i == largest) continue;
        const int v = int(std::lround(clamp(parts[i] * sign / kLargestPart, -1, 1) * float(kHalf))) + kHalf;
        g.turn |= uint64_t(v) << shift;
        shift += kTurnBits;
    }
    return g;
}

Pose from_grid(const GridPose& g) {
    Pose pose;
    pose.position = float3(float(g.x), float(g.y), float(g.z)) / kGridPerMetre;
    constexpr int kHalf = (1 << (kTurnBits - 1)) - 1;
    float parts[4] = {};
    float sum = 0;
    const int largest = int(g.turn & 3);
    int shift = 2;
    for (int i = 0; i < 4; ++i) {
        if (i == largest) continue;
        parts[i] = float(int(g.turn >> shift & ((1 << kTurnBits) - 1)) - kHalf) / float(kHalf) * kLargestPart;
        sum += parts[i] * parts[i];
        shift += kTurnBits;
    }
    parts[largest] = sqrt(max(0.f, 1 - sum));
    pose.turn = unit({parts[0], parts[1], parts[2], parts[3]});
    return pose;
}

}  // namespace ph
