#include "play/hunter_stage.h"

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <mutex>

#include "assets/join.h"
#include "play/armory.h"
#include "render/look.h"
#include "sim/weapons.h"

namespace ph {
namespace {

constexpr float kAway = 5.6f;           // From the camera to the Hunter.
constexpr float kAroundBright = 1.25f;  // The evening light in the picture of the surroundings, times this.
constexpr float kBlink = 0.15f, kFaceIn = 0.2f, kFaceMost = 0.8f;

struct Lamp {
    uint32_t colour;
    float strength;
    float3 from;
};
const float3 kLampsAim{0, 1, 0};
// The low sun, which casts the shadows, and two from behind that draw the edges, one warm and one cool.
const Lamp kLamps[PH_STAGE_LIGHTS] = {{0xFFE6CB, 4.1f, {-3.7f, 3.6f, 2.0f}}, {0xFFB46A, 4.2f, {2.6f, 2.4f, -2.6f}}, {0x8FB4FF, 2.2f, {-2.8f, 2.3f, -2.7f}}};

// Without the lighter versions that load_model() adds. Nothing is far away here, and it is quicker.
std::shared_ptr<Model> read_model(const std::string& path, std::string& error) {
    std::ifstream in(path, std::ios::binary);
    const std::vector<uint8_t> file((std::istreambuf_iterator<char>(in)), {});
    auto model = std::make_shared<Model>();
    if (file.empty()) return error = "Could not open " + path, nullptr;
    if (!load_glb(file, *model, error)) return error = path + ": " + error, nullptr;
    return model;
}

// Worked out once. Every Hunter stands in the same place.
std::shared_ptr<const Surroundings> evening(const std::string& content, std::string& error) {
    static std::mutex mutex;
    static std::shared_ptr<const Surroundings> known;
    std::lock_guard lock(mutex);
    if (known) return known;
    const std::string path = content + "/ui/light/plaza-evening.hdr";
    std::ifstream in(path, std::ios::binary);
    const std::vector<uint8_t> file((std::istreambuf_iterator<char>(in)), {});
    auto fresh = std::make_shared<Surroundings>();
    if (!fresh->read(file, error)) return error = path + ": " + error, nullptr;
    return known = fresh;
}

// The sun's view of the stage, from 0 to 1 across, down and away from it.
float4x4 shadow_view() {
    constexpr float kLeft = -1.3f, kRight = 1.3f, kTop = 1.5f, kBottom = -1.7f, kNear = 1, kFar = 9;
    float4x4 fit;
    fit.c[0] = {1 / (kRight - kLeft), 0, 0, 0};
    fit.c[1] = {0, 1 / (kBottom - kTop), 0, 0};
    fit.c[2] = {0, 0, 1 / (kNear - kFar), 0};
    fit.c[3] = {kLeft / (kLeft - kRight), kTop / (kTop - kBottom), kNear / (kNear - kFar), 1};
    return fit * look_along(kLamps[0].from, kLampsAim - kLamps[0].from, {0, 1, 0});
}

// 0 to 1 and back while a clip asks for `name`.
float face(const Clip& clip, float time, std::string_view name) {
    float most = 0;
    for (const ClipEvent& e : clip.events)
        if (e.name == name && time > e.time && time < e.time + kBlink) most = max(most, sin(kPi * (time - e.time) / kBlink));
    for (const ClipFace& f : clip.faces)
        if (f.name == name) most = max(most, kFaceMost * saturate(min(time - f.start, f.end - time) / kFaceIn));
    return most;
}

}  // namespace

std::unique_ptr<HunterStage> HunterStage::load(const std::string& content, const HunterKind& hunter, int weapon, const SkinChoice& finish, std::string& error) {
    auto s = std::make_unique<HunterStage>();
    error.clear();
    const auto model = read_model(hunter.model, error);
    if (!model) return nullptr;
    if (std::filesystem::exists(hunter.show)) {
        const auto moves = read_model(hunter.show, error);
        if (!moves) return nullptr;
        join(*model, *moves);
    }
    s->surroundings_ = evening(content, error);
    const auto held = weapon_on_show(content, weapon, finish, error);
    if (!held || !s->surroundings_) return nullptr;

    const std::string id = weapon_table()[size_t(weapon)].id;
    s->idle_ = model->find_clip("idle-" + id);
    s->greets_ = model->find_clip("picked-" + id);
    s->hand_ = s->idle_ ? model->find_node("weapon") : -1;
    if (!s->idle_) s->idle_ = model->find_clip("idle");
    s->soles_[0] = model->find_node("foot_l"), s->soles_[1] = model->find_node("foot_r");
    s->hunter_ = model;
    s->body_ = add_puppet(s->scene_, add_model(s->scene_, model), {}, PuppetKind::kHunter);
    s->weapon_ = add_puppet(s->scene_, add_model(s->scene_, held), {}, PuppetKind::kObject);
    show_puppet(s->scene_, s->weapon_, s->hand_ >= 0);  // Without the movement that holds it, it would float.
    s->show({});
    if (model->find_node("head") >= 0) s->head_ = s->place_of("head").y;
    return s;
}

void HunterStage::greet() {
    greeting_ = greets_;
    if (greeting_) time_ = 0;
}

void HunterStage::advance(float seconds) {
    time_ += seconds;
    if (greeting_ && time_ >= greeting_->length) time_ -= greeting_->length, greeting_ = nullptr;  // It ends where the other one starts.
    if (const Clip* c = playing(); c && c->length > 0) time_ = std::fmod(time_, c->length);
}

GpuStage HunterStage::show(const StageView& view) {
    const float4x4 turned = rotation({0, 1, 0}, radians(view.turned));
    Puppet& body = scene_.puppets[body_];
    body.place = turned;
    if (const Clip* clip = playing()) {
        body.pose.mix_in(*clip, time_, 1, hunter_->nodes);
        for (const ModelPart& part : hunter_->parts)
            for (size_t i = 0; i < part.expressions.size(); ++i)
                if (const float shown = face(*clip, time_, part.expressions[i]); shown > 0) body.pose.expressions[size_t(body.pose.first_expression[size_t(part.node)]) + i] = shown;
    }
    body.pose.place(hunter_->nodes, places_);
    update_puppet(scene_, body_);
    if (hand_ >= 0) {
        show_puppet(scene_, weapon_, view.weapon);
        scene_.puppets[weapon_].place = turned * places_[size_t(hand_)];
        update_puppet(scene_, weapon_);
    }
    return light(view);
}

GpuStage HunterStage::light(const StageView& view) const {
    const float turn = radians(view.turned);
    GpuStage g = {};
    const float w = view.right - view.left, h = view.top - view.bottom, x = (view.left + view.right) / w, y = view.bottom + view.top;
    g.view_projection.c[0] = {2 * kAway / w, 0, 0, 0};
    g.view_projection.c[1] = {0, 2 * kAway / h, 0, 0};
    g.view_projection.c[2] = {x, (y - 2 * view.eye) / h, 0, -1};
    g.view_projection.c[3] = {-x * kAway, -y * kAway / h, 0.3f, kAway};
    static const float4x4 shadow = shadow_view();
    g.shadow = shadow;
    g.eye = {0, view.eye, kAway, kAroundBright};
    for (int i = 0; i < PH_STAGE_LIGHTS; ++i) {
        g.to_light[i] = float4(normalize(kLamps[i].from - kLampsAim), 0);
        g.light[i] = float4(hex(kLamps[i].colour) * kLamps[i].strength, 0);
    }
    for (size_t i = 0; i < 9; ++i) g.around[i] = surroundings_->around[i] * kAroundBright;
    g.facing = {sin(turn), 0, cos(turn), 0};
    for (int i = 0; i < 2; ++i) {
        float3 sole = soles_[i] < 0 ? float3(i ? -0.12f : 0.12f, 0, 0) : places_[size_t(soles_[i])].c[3].xyz();
        sole = {sole.x, 0, sole.z + 0.06f};
        g.feet[i] = rotation({0, 1, 0}, turn) * float4(sole, 1);
    }
    return g;
}

bool HunterStage::show_gloves(float aspect, GpuStage& out) {
    const Puppet& body = scene_.puppets[body_];
    show_puppet(scene_, weapon_, false);
    show_puppet(scene_, body_, false);
    Aabb around[2] = {{float3(1e9f), float3(-1e9f)}, {float3(1e9f), float3(-1e9f)}};
    float4x4 upright[2];
    std::vector<std::pair<size_t, int>> turned;  // Which hand each bone belongs to, by its place in Scene::bones.
    size_t first = body.first_bone;
    for (size_t k = 0; k < hunter_->skins.size(); first += hunter_->skins[k++].bones.size()) {
        const ModelSkin& skin = hunter_->skins[k];
        for (size_t p = 0; p < hunter_->parts.size(); ++p) {
            const ModelPart& part = hunter_->parts[p];
            if (part.skin != int(k) || part.material < 0 || !hunter_->materials[size_t(part.material)].name.ends_with("-gloves")) continue;
            // The model was made with its hands open. So the gloves keep that shape, and each only turns as a whole.
            const auto made_at = [&](const std::string& name) {
                for (size_t b = 0; b < skin.bones.size(); ++b)
                    if (hunter_->nodes[size_t(skin.bones[b])].name == name) return inverse(skin.to_bone[b]).c[3].xyz();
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
                const GpuVertex& v = hunter_->vertices[part.mesh.base_vertex + i];
                const std::string& bone = hunter_->nodes[size_t(skin.bones[hunter_->influences[part.mesh.base_vertex + i].bones & 255])].name;
                const int hand = bone.ends_with("_r");
                const float3 at = (upright[hand] * float4(v.px, v.py, v.pz, 1)).xyz();
                around[hand] = {min(around[hand].lo, at), max(around[hand].hi, at)};
            }
            for (size_t b = 0; b < skin.bones.size(); ++b) turned.push_back({first + b, hunter_->nodes[size_t(skin.bones[b])].name.ends_with("_r")});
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

float3 HunterStage::place_of(std::string_view node) const {
    const int n = hunter_->find_node(node);
    return n < 0 ? float3() : places_[size_t(n)].c[3].xyz();
}

}  // namespace ph
