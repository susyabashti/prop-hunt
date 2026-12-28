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
    bool raised = false;  // This run is the one with the muzzle up. Changes between runs or in a slide, not on the way.
    float stride = 0;     // How much of a stride has gone by since the left foot met the ground, from 0 to 1.
    float slide_for = 0;  // Seconds since a slide began. 0 when there is none.
    bool shows = false;   // The weapon is opened up for a look inside.
    float aim = 0;        // 1 looks down the sights, and then the weapon is where the sights want it.
};

class Carry {
public:
    // The clips are `sprint`, one stride long, `slide-down`, `slide`, over and over, and `slide-up`. Weapons with a
    // second way to run have `sprint-raised` too. `rest` is how the weapon is held when nothing happens. The model must
    // outlive this.
    Carry(const Model& model, const Stance& rest);

    // False for a weapon without the clips.
    bool any() const { return sprint_ != nullptr; }
    // Each frame. `busy` hands have something to do that takes both.
    void update(const Going& now, bool busy, float seconds);
    // Leaves the hands to the other clip as far as those that hold another of the same weapon do. For standing still.
    void go_on_from(const Carry& other) { free_ = other.free_, both_ = other.both_; }
    // Brings a pose of the hands to where the weapon is carried.
    void put_on(Stance& pose) const;

private:
    const Model* model_;
    const Clip *sprint_, *raised_, *down_, *slide_, *up_;
    int weapon_, arm_;               // Nodes: `weapon` and `left-forearm`.
    std::vector<int> left_, right_;  // Every bone of each hand.
    bool holds_ = false;             // The left hand is on the weapon at rest and on the run.
    Stance rest_, carried_, shown_;
    Stance slid_;                 // Where the last slide ended.
    float low_ = 0, high_ = 0;    // How far it is into each of the two runs.
    float from_high_ = 0;         // How far it was into the upright one when the slide began.
    float aim_ = 0;
    float free_ = 1;              // How far the hands go along. At 0 both do what the other clip says.
    float since_up_ = 10;         // Seconds since the last slide ended.
    float up_in_ = 0;             // Seconds until nothing is left of where it ended.
    float slid_for_ = 0;
    bool raises_ = false, slides_ = false, both_ = false, ran_on_ = false;
};

}  // namespace ph
