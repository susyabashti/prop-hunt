#include "play/hands_stage.h"

#include "play/armory.h"
#include "render/look.h"

namespace ph {
namespace {

// The light of the other pictures of the weapons. Here it comes over the player's left shoulder.
constexpr uint32_t kSun = 0xFFE0C5;
constexpr float kSunBright = 3.4f, kSunHigh = 42, kSunSide = -34, kAroundBright = 2;
constexpr float kNear = 0.02f;
const float3 kHeld{0.05f, -0.12f, -0.42f};  // About the middle of what the player sees of weapon and arms, from the eye.
constexpr float kAll = 0.8f;                // Metres around it that cast shadows.

}  // namespace

std::unique_ptr<HandsStage> HandsStage::load(const std::string& content, int weapon, const SkinChoice& finish, const SkinChoice& gloves, std::string_view hunter, std::string& error, int caught) {
    auto s = std::make_unique<HandsStage>();
    error.clear();
    s->surroundings_ = surroundings_from(content + "/ui/light/plaza-day.hdr", error);
    const auto model = s->surroundings_ ? first_person_weapon(content, weapon, finish, gloves, hunter, error, caught) : nullptr;
    if (!model) return nullptr;
    s->hands_ = std::make_unique<Hands>(s->scene_, add_model(s->scene_, model));
    s->reach_ = tan(radians(s->hands_->field_of_view()) / 2) * 9 / 16;
    s->show({});
    return s;
}

void HandsStage::advance(float seconds) { passed_ += seconds; }

GpuStage HandsStage::show(const HandsStageView& view) {
    // Instead of the light, the player goes round, the other way. The surroundings stay as they are.
    CameraPose eye;
    eye.yaw = radians(-view.light);
    hands_->go({.shows = true}, passed_);  // Standing still. This also leaves the arms to the clip that plays.
    hands_->update(scene_, eye, passed_);
    passed_ = 0;

    const float w = view.right - view.left, h = view.top - view.bottom;
    float4x4 lens;
    lens.c[0] = {2 / w, 0, 0, 0};
    lens.c[1] = {0, 2 / h, 0, 0};
    lens.c[2] = {(view.left + view.right) / w, (view.bottom + view.top) / h, 0, -1};
    lens.c[3] = {0, 0, kNear, 0};
    const float4x4 round = rotation({0, 1, 0}, eye.yaw);
    GpuStage g = {};
    g.view_projection = lens * seen_from(eye);
    g.eye = {0, 0, 0, kAroundBright};
    g.across = round * float4(1, 0, 0, 0);
    const float side = radians(kSunSide), high = radians(kSunHigh);
    const float3 to_sun{sin(side) * cos(high), sin(high), cos(side) * cos(high)};
    g.to_light[0] = float4(to_sun, 0);
    g.light[0] = float4(hex(kSun) * kSunBright, 0);
    for (int i = 1; i < PH_STAGE_LIGHTS; ++i) g.to_light[i] = {0, 1, 0, 0};  // Only the sun shines here.
    const float3 held = (round * float4(kHeld, 0)).xyz();
    g.shadow = light_view(held + to_sun * 5, held, -kAll, kAll, kAll, -kAll);
    for (size_t i = 0; i < 9; ++i) g.around[i] = surroundings_->around[i] * kAroundBright;
    return g;
}

}  // namespace ph
