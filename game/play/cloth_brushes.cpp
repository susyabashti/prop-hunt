#include "play/cloth_brushes.h"

#include <algorithm>

#include "render/cloth.h"

namespace ph {
namespace {

constexpr float kStep = 0.55f;       // Metres between two brushes of one body. The swings of a few steps add up.
constexpr float kSlowest = 0.8f;     // Metres per second. Whoever goes slower than this does not disturb cloth.
constexpr float kFastest = 6.5f;     // Going even faster pushes no harder.
constexpr float kAlong = 0.09f, kOutwards = 0.06f;  // How hard it pushes for each metre per second.
constexpr float kReach = PH_BRUSH_REACH + 0.45f;    // The places in Scene::cloth can be this much off.

bool near_cloth(const Scene& scene, float3 foot, float tall) {
    return std::any_of(scene.cloth.begin(), scene.cloth.end(), [&](float3 c) {
        return length(float3(c.x - foot.x, c.y - clamp(c.y, foot.y, foot.y + tall), c.z - foot.z)) < kReach;
    });
}

}  // namespace

void ClothBrushes::go(const Scene& scene, Trail& t, float3 foot, float tall, float weight, float seconds) {
    t.since += seconds;
    const float2 way(foot.x - t.last.x, foot.z - t.last.z);
    const float far = length(way);
    if (!t.known || far > kStep + 30 * seconds) {  // It is new here, or was put somewhere else.
        t = {foot, 0, true};
        return;
    }
    if (far < kStep) return;
    const float speed = far / max(t.since, 1e-3f);
    t = {foot, 0, true};
    if (speed < kSlowest || !near_cloth(scene, foot, tall)) return;
    const float hard = min(speed, kFastest) * weight;
    swings_.push_back({float4(foot, 0), {way.x / far * kAlong * hard, kOutwards * hard, way.y / far * kAlong * hard, tall}});
}

void ClothBrushes::update(Scene& scene, float seconds) {
    for (ClothBrush& s : swings_) s.place.w += seconds;
    std::erase_if(swings_, [](const ClothBrush& s) { return s.place.w > PH_BRUSH_LASTS; });
    scene.brushes = swings_;
}

}  // namespace ph
