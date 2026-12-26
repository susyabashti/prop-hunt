// How the weapon in your hands jumps at a shot. Every shot pushes it, springs in the arms and the shoulder bring it back,
// and what is left of one shot is still there at the next. So a burst builds up and no two shots look the same. The
// elbows stay nearly where they are, and the arms fold. It only shows: where the shots go, and how the view climbs, is
// decided by the rules of the match.
#pragma once
#include "anim/clip.h"
#include "assets/model.h"

namespace ph {

class Recoil {
public:
    // The model must outlive this. One without a kickback stays still.
    explicit Recoil(const Model& model);

    void shot();
    void update(float seconds);  // Once a frame, after the shots of that frame.
    // Moves the weapon and the hands on it from where a pose has them. `aim` is 1 when looking down the sights, with the
    // weapon held tighter.
    void put_on(Stance& pose, float aim) const;

private:
    struct Swing {
        float at = 0, speed = 0;
        void advance(const Kickback::Spring& spring, float seconds);
    };
    const Model* model_;
    int weapon_, wrists_[2], arms_[2];  // Nodes.
    Swing back_, up_, side_, roll_;
    float push_ = 0;       // How hard the last shot was, around 1.
    float since_ = 10;     // Seconds since then.
    size_t knock_ = 0;     // The next one to come.
    int burst_ = 0;        // Shots in this one so far.
    uint32_t shots_ = 0;
};

}  // namespace ph
