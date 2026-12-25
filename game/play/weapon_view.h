// Your own weapon and hands in first person, built from stand-in shapes. How they sway, kick, dip and
// tilt lives here and stays when the finished models and their animations arrive.
#pragma once
#include "play/stand_ins.h"
#include "render/view.h"
#include "sim/actor.h"

namespace ph {

class WeaponView {
public:
    // `shapes` must outlive this.
    WeaponView(Scene& scene, const StandIns& shapes);

    // Something you did.
    void act(const Event& event);
    // Each frame. `me` is null when there is nothing to hold.
    void update(Scene& scene, const Actor* me, const CameraPose& camera, float seconds);
    // Where your shots seem to leave from, as a place in the world. The weapon is drawn with its own
    // field of view, so this is not where its shape is.
    float3 muzzle() const { return muzzle_; }
    // Where empty cases seem to come out, and how fast.
    void port(float3& at, float3& velocity) const { at = port_, velocity = out_; }

private:
    const StandIns& shapes_;
    Slots slots_;

    bool holding_ = false;
    float last_yaw_ = 0, last_pitch_ = 0, last_fall_ = 0;
    float2 sway_;                      // Lags behind the view.
    float stride_ = 0, moving_ = 0, running_ = 0, inspect_ = 0, reload_ = 0;
    float back_ = 0, back_speed_ = 0;  // The kick, as a spring.
    float dip_ = 0, dip_speed_ = 0;    // Landing.
    float since_shot_ = 10, since_swing_ = 10;
    float3 muzzle_, port_, out_;
};

}  // namespace ph
