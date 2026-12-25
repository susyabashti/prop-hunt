// What a player feels of what happens to them: the camera shakes, and a controller vibrates. Both follow only what
// the player did or what was done to them, so neither ever tells them something they don't know.
#pragma once
#include <vector>

#include "render/view.h"
#include "sim/actor.h"

namespace ph {

// One push. All of it is for the strongest setting.
struct Jolt {
    float heavy = 0, light = 0;  // How hard the slow and the quick motor of a controller run, 0 to 1.
    float lasts = 0;             // Seconds, fading out.
    float tip = 0;               // How far the camera tips over in degrees, to the left when above 0.
    float drop = 0;              // How far the camera sinks, in metres.
};
// `me` is the number of the player whose camera and controller this is for, and `you` that player.
Jolt jolt_of(const Event& e, int me, const Actor& you);

// Tips the picture over and lets a Hunter's knees give a little. What is in the middle of the picture stays there, so
// however hard it shakes, a shot goes where the crosshair is.
class CameraShake {
public:
    void feel(const Jolt& jolt);
    // Once a frame. `strength` is the setting, 0 to 1.
    void update(CameraPose& camera, float seconds, float strength);
    void stop() { tip_ = {}, drop_ = {}; }

private:
    // A weight on a spring. Moved on exactly, so it looks the same at every frame rate.
    struct Spring {
        float at = 0, speed = 0;
        void push(float far, float swings, float calm);  // So that it gets this far out from rest.
        void advance(float seconds, float swings, float calm);
    };
    Spring tip_, drop_;
};

struct Motors {
    float heavy = 0, light = 0;  // 0 to 1.
};

class Rumble {
public:
    void feel(const Jolt& jolt);
    Motors update(float seconds, float strength);  // Once a frame, like CameraShake.
    void stop() { running_.clear(); }
    bool still() const { return running_.empty(); }

private:
    struct Running {
        Jolt jolt;
        float age = 0;
    };
    std::vector<Running> running_;
};

}  // namespace ph
