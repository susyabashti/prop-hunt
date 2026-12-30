#include "play/weapon_stage.h"

#include <algorithm>

#include "play/armory.h"
#include "render/look.h"
#include "scene/puppet.h"

namespace ph {
namespace {

// The same light and lens as the pictures of the weapons, so that one can turn into the other.
constexpr uint32_t kSun = 0xFFE0C5;
constexpr float kSunBright = 3.4f, kSunHigh = 34, kSunSide = -40, kAroundBright = 2;
constexpr float kReach = 1.25f;       // From the middle of the stage to the furthest corner of the weapon.
const float3 kMiddle{0, 1, 0};
constexpr float kHalfLens = 0.17633f;  // The tangent of 10 degrees.

}  // namespace

std::unique_ptr<WeaponStage> WeaponStage::load(const std::string& content, int weapon, const SkinChoice& finish, std::string& error, int caught) {
    auto s = std::make_unique<WeaponStage>();
    error.clear();
    s->surroundings_ = surroundings_from(content + "/ui/light/plaza-day.hdr", error);
    const auto model = s->surroundings_ ? weapon_on_show(content, weapon, finish, error, caught) : nullptr;
    if (!model) return nullptr;
    const uint32_t puppet = add_puppet(s->scene_, add_model(s->scene_, model), {}, PuppetKind::kObject);
    update_puppet(s->scene_, puppet);
    Aabb around{float3(1e9f), float3(-1e9f)};
    for (size_t p = 0; p < model->parts.size(); ++p) {
        const ModelPart& part = model->parts[p];
        const float4x4& place = s->scene_.instances[s->scene_.puppets[puppet].first_instance + p].transform;
        for (uint32_t i = 0; i < part.mesh.vertex_count; ++i) {
            const GpuVertex& v = model->vertices[part.mesh.base_vertex + i];
            const float3 at = (place * float4(v.px, v.py, v.pz, 1)).xyz();
            around = {min(around.lo, at), max(around.hi, at)};
        }
    }
    s->size_ = around.hi - around.lo, s->middle_ = (around.lo + around.hi) * 0.5f;
    if (s->size_.z <= 0) return error = "The weapon has no shape", nullptr;
    s->grow_ = kReach / (0.5f * length(s->size_));
    return s;
}

GpuStage WeaponStage::show(const WeaponStageView& view) {
    // Instead of the light, the camera and the weapon go round, the other way. The surroundings stay as they are.
    const float4x4 round = rotation({0, 1, 0}, radians(-view.light));
    Puppet& weapon = scene_.puppets[0];
    weapon.place = translation(kMiddle) * round * rotation({1, 0, 0}, radians(view.tilted)) * rotation({0, 1, 0}, radians(view.turned + 90)) * scaling(grow_) * translation(-middle_);
    update_puppet(scene_, 0);

    const float longest = max(size_.z, size_.y * 0.9f), k = grow_;
    const float away = k * (size_.x + max(max(size_.y, longest * 0.3f) * 1.22f, longest * 1.1f / 1.667f) / (2 * kHalfLens));
    GpuStage g = {};
    g.view_projection = stage_camera(away, k * view.left, k * view.right, k * view.top, k * view.bottom) * rotation({0, 1, 0}, radians(view.light)) * translation(-kMiddle);
    g.eye = float4(kMiddle + (round * float4(0, 0, away, 0)).xyz(), kAroundBright);
    g.across = round * float4(1, 0, 0, 0);
    const float side = radians(kSunSide), high = radians(kSunHigh);
    const float3 to_sun{sin(side) * cos(high), sin(high), cos(side) * cos(high)};
    g.to_light[0] = float4(to_sun, 0);
    g.light[0] = float4(hex(kSun) * kSunBright, 0);
    for (int i = 1; i < PH_STAGE_LIGHTS; ++i) g.to_light[i] = {0, 1, 0, 0};  // Only the sun shines here.
    g.shadow = light_view(kMiddle + to_sun * 5, kMiddle, -1.3f, 1.3f, 1.3f, -1.3f);
    for (size_t i = 0; i < 9; ++i) g.around[i] = surroundings_->around[i] * kAroundBright;
    return g;
}

}  // namespace ph
