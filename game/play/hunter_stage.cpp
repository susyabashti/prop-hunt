#include "play/hunter_stage.h"

#include "render/look.h"
#include "scene/puppet.h"

namespace ph {
namespace {

constexpr float kAway = 5.6f;           // From the camera to the Hunter.
constexpr float kAroundBright = 1.25f;  // The evening light in the picture of the surroundings, times this.

struct Lamp {
    uint32_t colour;
    float strength;
    float3 from;
};
const float3 kLampsAim{0, 1, 0};
// The low sun, which casts the shadows, and two from behind that draw the edges, one warm and one cool.
const Lamp kLamps[PH_STAGE_LIGHTS] = {{0xFFE6CB, 4.1f, {-3.7f, 3.6f, 2.0f}}, {0xFFB46A, 4.2f, {2.6f, 2.4f, -2.6f}}, {0x8FB4FF, 2.2f, {-2.8f, 2.3f, -2.7f}}};

}  // namespace

std::unique_ptr<HunterStage> HunterStage::load(const std::string& content, const HunterKind& hunter, int weapon, const SkinChoice& finish, std::string& error) {
    auto s = std::make_unique<HunterStage>();
    s->hunter_ = AtEase::load(content, hunter, weapon, finish, error);
    if (!s->hunter_ || !(s->surroundings_ = surroundings_from(content + "/ui/light/plaza-evening.hdr", error))) return nullptr;
    s->hunter_->enter(s->scene_);
    s->head_ = s->hunter_->place_of("head", {0, s->head_, 0}).y;
    return s;
}

GpuStage HunterStage::show(const StageView& view) {
    hunter_->show(scene_, rotation({0, 1, 0}, radians(view.turned)), view.weapon);
    return light(view);
}

GpuStage HunterStage::light(const StageView& view) const {
    const float turn = radians(view.turned);
    GpuStage g = {};
    g.view_projection = stage_camera(kAway, view.left, view.right, view.top - view.eye, view.bottom - view.eye) * translation({0, -view.eye, 0});
    static const float4x4 shadow = light_view(kLamps[0].from, kLampsAim, -1.3f, 1.3f, 1.5f, -1.7f);
    g.shadow = shadow;
    g.eye = {0, view.eye, kAway, kAroundBright};
    for (int i = 0; i < PH_STAGE_LIGHTS; ++i) {
        g.to_light[i] = float4(normalize(kLamps[i].from - kLampsAim), 0);
        g.light[i] = float4(hex(kLamps[i].colour) * kLamps[i].strength, 0);
    }
    for (size_t i = 0; i < 9; ++i) g.around[i] = surroundings_->around[i] * kAroundBright;
    g.facing = {sin(turn), 0, cos(turn), 0};
    g.across = {1, 0, 0, 0};
    for (int i = 0; i < 2; ++i) {
        float3 sole = hunter_->place_of(i ? "foot_r" : "foot_l", {i ? -0.12f : 0.12f, 0, 0});
        sole = {sole.x, 0, sole.z + 0.06f};
        g.feet[i] = rotation({0, 1, 0}, turn) * float4(sole, 1);
    }
    return g;
}

bool HunterStage::show_gloves(float aspect, GpuStage& out) {
    const Model& model = hunter_->hunter();
    const Puppet& body = scene_.puppets[hunter_->body()];
    show_puppet(scene_, hunter_->weapon(), false);
    show_puppet(scene_, hunter_->body(), false);
    Aabb around[2] = {{float3(1e9f), float3(-1e9f)}, {float3(1e9f), float3(-1e9f)}};
    float4x4 upright[2];
    std::vector<std::pair<size_t, int>> turned;  // Which hand each bone belongs to, by its place in Scene::bones.
    size_t first = body.first_bone;
    for (size_t k = 0; k < model.skins.size(); first += model.skins[k++].bones.size()) {
        const ModelSkin& skin = model.skins[k];
        for (size_t p = 0; p < model.parts.size(); ++p) {
            const ModelPart& part = model.parts[p];
            if (part.skin != int(k) || part.material < 0 || !model.materials[size_t(part.material)].name.ends_with("-gloves")) continue;
            // The model was made with its hands open. So the gloves keep that shape, and each only turns as a whole.
            const auto made_at = [&](const std::string& name) {
                for (size_t b = 0; b < skin.bones.size(); ++b)
                    if (model.nodes[size_t(skin.bones[b])].name == name) return inverse(skin.to_bone[b]).c[3].xyz();
                return float3();
            };
            for (int hand = 0; hand < 2; ++hand) {
                const char* const side = hand ? "_r" : "_l";
                const float3 wrist = made_at(std::string("hand") + side), up = normalize(made_at(std::string("middle_01") + side) - wrist);
                const float3 to_thumb = made_at(std::string("index_01") + side) - made_at(std::string("pinky_01") + side);
                const float3 right = normalize(to_thumb - up * dot(to_thumb, up)) * (hand ? -1.f : 1.f), back = cross(right, up);
                float4x4 m;
                m.c[0] = {right.x, up.x, back.x, 0}, m.c[1] = {right.y, up.y, back.y, 0}, m.c[2] = {right.z, up.z, back.z, 0};
                upright[hand] = rotation({0, 0, 1}, radians(hand ? -7 : 7)) * m * translation(-wrist);
            }
            for (uint32_t i = 0; i < part.mesh.vertex_count; ++i) {
                const GpuVertex& v = model.vertices[part.mesh.base_vertex + i];
                const std::string& bone = model.nodes[size_t(skin.bones[model.influences[part.mesh.base_vertex + i].bones & 255])].name;
                const int hand = bone.ends_with("_r");
                const float3 at = (upright[hand] * float4(v.px, v.py, v.pz, 1)).xyz();
                around[hand] = {min(around[hand].lo, at), max(around[hand].hi, at)};
            }
            for (size_t b = 0; b < skin.bones.size(); ++b) turned.push_back({first + b, model.nodes[size_t(skin.bones[b])].name.ends_with("_r")});
            Instance& instance = scene_.instances[body.first_instance + p];
            instance.shown = true;
            instance.transform = {};
            scene_.materials[instance.material].image_use.y = 0;  // The sleeves that shade the cuffs are gone.
        }
    }
    if (turned.empty() || around[0].lo.x > around[0].hi.x || around[1].lo.x > around[1].hi.x) return false;

    constexpr float kApart = 0.012f, kHeight = 1.2f;  // Metres.
    const float3 size0 = around[0].hi - around[0].lo, size1 = around[1].hi - around[1].lo;
    const float wide = size0.x + kApart + size1.x, high = max(size0.y, size1.y);
    const float4x4 places[2] = {translation({-wide / 2 - around[0].lo.x, kHeight - high / 2 - around[0].lo.y, 0}) * upright[0],
                                translation({wide / 2 - around[1].hi.x, kHeight - high / 2 - around[1].lo.y, 0}) * upright[1]};
    const float half = 0.51f * max(high, wide / aspect);
    out = light({.eye = kHeight, .left = -half * aspect, .right = half * aspect, .bottom = kHeight - half, .top = kHeight + half});
    for (const auto& [bone, hand] : turned) scene_.bones[bone] = places[hand];
    return true;
}

}  // namespace ph
