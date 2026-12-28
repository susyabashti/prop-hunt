#include "play/at_ease.h"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <future>
#include <iterator>

#include "assets/join.h"
#include "play/armory.h"
#include "scene/puppet.h"
#include "sim/weapons.h"

namespace ph {
namespace {

constexpr float kBlink = 0.15f, kFaceIn = 0.2f, kFaceMost = 0.8f;

// Without the lighter versions that load_model() adds. Nothing is far away here, and it is quicker.
std::shared_ptr<Model> read_model(const std::string& path, std::string& error) {
    std::ifstream in(path, std::ios::binary);
    const std::vector<uint8_t> file((std::istreambuf_iterator<char>(in)), {});
    auto model = std::make_shared<Model>();
    if (file.empty()) return error = "Could not open " + path, nullptr;
    if (!load_glb(file, *model, error)) return error = path + ": " + error, nullptr;
    return model;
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

std::unique_ptr<AtEase> AtEase::load(const std::string& content, const HunterKind& hunter, int weapon, const SkinChoice& finish, std::string& error) {
    auto a = std::make_unique<AtEase>();
    error.clear();
    std::string no_weapon;
    auto held = std::async(std::launch::async, [&] { return weapon_on_show(content, weapon, finish, no_weapon); });
    const auto model = read_model(hunter.model, error);
    if (model && std::filesystem::exists(hunter.show)) {
        if (const auto moves = read_model(hunter.show, error)) join(*model, *moves);
    }
    a->held_ = held.get();
    if (!error.empty()) return nullptr;
    if (!a->held_) return error = no_weapon, nullptr;

    const std::string id = weapon_table()[size_t(weapon)].id;
    a->idle_ = model->find_clip("idle-" + id);
    a->greets_ = model->find_clip("picked-" + id);
    a->hand_ = a->idle_ ? model->find_node("weapon") : -1;
    for (const char* habit : {"check-", "loosen-"})
        if (const Clip* c = model->find_clip(habit + id); c && a->idle_) a->habits_.push_back(c);
    if (!a->idle_) a->idle_ = model->find_clip("idle");
    a->hunter_ = model;
    return a;
}

void AtEase::enter(Scene& scene) {
    body_ = add_puppet(scene, add_model(scene, hunter_), {}, PuppetKind::kHunter);
    weapon_ = add_puppet(scene, add_model(scene, held_), {}, PuppetKind::kObject);
    show(scene, {});
}

void AtEase::greet() {
    between_ = greets_;
    if (between_) time_ = 0;
}

void AtEase::advance(float seconds) {
    time_ += seconds;
    for (const Clip* c = playing(); c && c->length > 0 && time_ >= c->length; c = playing()) {
        time_ -= c->length;
        between_ = between_ || habits_.empty() ? nullptr : habits_[next_habit_++ % habits_.size()];
    }
}

void AtEase::show(Scene& scene, const float4x4& place, bool with_weapon) {
    Puppet& body = scene.puppets[body_];
    body.place = place;
    if (const Clip* clip = playing()) {
        body.pose.mix_in(*clip, time_, 1, hunter_->nodes);
        for (const ModelPart& part : hunter_->parts)
            for (size_t i = 0; i < part.expressions.size(); ++i)
                if (const float shown = face(*clip, time_, part.expressions[i]); shown > 0) body.pose.expressions[size_t(body.pose.first_expression[size_t(part.node)]) + i] = shown;
    }
    body.pose.place(hunter_->nodes, places_);
    update_puppet(scene, body_);
    show_puppet(scene, weapon_, with_weapon && hand_ >= 0);  // Without the movement that holds it, it would float.
    if (hand_ < 0) return;
    scene.puppets[weapon_].place = place * places_[size_t(hand_)];
    update_puppet(scene, weapon_);
}

float3 AtEase::place_of(std::string_view node, float3 otherwise) const {
    const int n = hunter_->find_node(node);
    return n < 0 ? otherwise : places_[size_t(n)].c[3].xyz();
}

}  // namespace ph
