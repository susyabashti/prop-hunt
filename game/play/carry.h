// How your weapon is carried on the run and in a slide, seen from inside. It goes underneath whatever else the hands do
// with the weapon: a shot, a reload or a look down the sights starts from where the weapon is carried, and brings back
// the hand that had left it.
#pragma once
#include <vector>

#include "anim/clip.h"

namespace ph {

struct Model;

// What the rest of the body does.
struct Going {
    bool runs = false;    // Out of breath, with no use for the weapon.
    float stride = 0;     // How much of a stride has gone by since the left foot met the ground, from 0 to 1.
    float slide_for = 0;  // Seconds since a slide began. 0 when there is none.
    float aim = 0;        // 1 looks down the sights, and then the weapon is where the sights want it.
};

class Carry {
public:
    // The clips are `sprint`, one stride long, `slide-down`, `slide`, over and over, and `slide-up`. `rest` is how the
    // weapon is held when nothing happens. The model must outlive this.
    Carry(const Model& model, const Stance& rest);

    // False for a weapon without the clips.
    bool any() const { return sprint_ != nullptr; }
    // Each frame. `busy` hands have something to do that takes both.
    void update(const Going& now, bool busy, float seconds);
    // Brings a pose of the hands to where the weapon is carried.
    void put_on(Stance& pose) const;

private:
    const Model* model_;
    const Clip *sprint_, *down_, *slide_, *up_;
    int weapon_;
    std::vector<int> left_, right_;  // Every bone of each hand.
    bool holds_ = false;             // The left hand is on the weapon at rest and on the run.
    Stance rest_, carried_, shown_;
    float running_ = 0, aim_ = 0;
    float free_ = 1;       // How far the hands go along. At 0 both do what the other clip says.
    float since_up_ = 10;  // Seconds since the last slide ended.
    bool slides_ = false, both_ = false;
};

}  // namespace ph
