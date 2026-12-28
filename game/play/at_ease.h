// A Hunter who stands at ease with a weapon: breathing, shifting their weight, looking around, blinking, now and then
// checking the weapon or loosening their shoulders, and greeting when they are picked. The menus show them like this, on a stage of their own or in the village.
#pragma once
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "assets/model.h"
#include "assets/skin.h"
#include "play/hunters.h"

namespace ph {

class AtEase {
public:
    // Reads the Hunter, their movements and the weapon. That takes a while, so call it on a loading thread. A Hunter
    // without a file of movements for this stands as their model does. Null when something else is missing or broken, and
    // `error` says what.
    static std::unique_ptr<AtEase> load(const std::string& content, const HunterKind& hunter, int weapon, const SkinChoice& finish, std::string& error);

    // Puts both into the scene, before the renderer is made from it.
    void enter(Scene& scene);
    void greet();
    void advance(float seconds);
    // Brings the scene in step with that time.
    void show(Scene& scene, const float4x4& place, bool with_weapon = true);

    const Model& hunter() const { return *hunter_; }
    uint32_t body() const { return body_; }      // Places in Scene::puppets.
    uint32_t weapon() const { return weapon_; }
    // Where a part of the skeleton is, seen from where they stand, as show() last left it. A part they do not have is at `otherwise`.
    float3 place_of(std::string_view node, float3 otherwise = {}) const;

private:
    const Clip* playing() const { return between_ ? between_ : idle_; }

    std::shared_ptr<const Model> hunter_, held_;
    uint32_t body_ = 0, weapon_ = 0;
    int hand_ = -1;                              // The node that holds the weapon.
    const Clip *idle_ = nullptr, *greets_ = nullptr;
    std::vector<const Clip*> habits_;            // One of these after every round of the idle, in turn.
    const Clip* between_ = nullptr;              // A greeting or habit. All of them begin and end where the idle begins.
    size_t next_habit_ = 0;
    float time_ = 0;
    std::vector<float4x4> places_;
};

}  // namespace ph
