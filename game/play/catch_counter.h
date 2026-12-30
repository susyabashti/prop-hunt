// The small brass counter on a weapon that has reached its fifth level. It shows how many Props its owner caught with that
// weapon. Only the owner sees it, in their own hands and in the Loadout.
#pragma once
#include <string>
#include <vector>

#include "assets/model.h"
#include "scene/scene.h"
#include "scene/slots.h"
#include "sim/weapons.h"

namespace ph {

// Where it sits on one weapon.
struct CounterPlace {
    std::string part;  // The node that carries it, such as the slide of a pistol. Empty when it has no place.
    float4x4 at;       // Its middle, seen from that node. +X runs along the numbers, and +Z points out of the weapon.
};
bool load_counter_places(const std::string& content, std::vector<CounterPlace>& out, std::string& error);

class CatchCounter {
public:
    static constexpr int kDigits = 4, kPieces = 2 + kDigits;
    static constexpr const char* kFile = "/weapons/parts/catch-counter.glb";

    // Adds its shapes to the scene. Call before the renderer is made from the scene.
    bool load(const std::string& content, Scene& scene, std::string& error);
    // The node of this weapon that it goes on, or empty.
    const std::string& part(int weapon) const { return places_[size_t(weapon)].part; }

    // Each frame, with the weapon on show and its count. The numbers that changed roll over.
    void update(int weapon, int count, float seconds);
    // What to draw. `on` is where the part of the weapon is.
    void add_to(Slots& slots, Scene& scene, const float4x4& on) const;

private:
    std::vector<CounterPlace> places_;
    Piece case_, enamel_, numbers_[10];
    int weapon_ = -1, count_ = 0, before_ = 0;
    float rolls_ = 1;  // From 0 to 1.
};

// The same as part of a weapon's model, with a count that stays, for the menus.
bool add_counter(Model& weapon, const std::string& content, int which, int count, std::string& error);

// Which number stands at this place from the left. Past 9999 it stays there.
int counter_digit(int count, int place);

}  // namespace ph
