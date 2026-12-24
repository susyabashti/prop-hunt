// Walking, jumping and bumping into things. Runs in fixed steps so it behaves the same at any
// frame rate and on every platform.
#pragma once
#include <vector>

#include "scene/scene.h"

namespace ph {

constexpr float kStepSeconds = 1.f / 60.f;

struct PlayerInput {
    float2 move;          // x right, y forward, each -1 to 1.
    float yaw = 0;        // Radians, turning left is positive.
    bool jump = false;
    bool sprint = false;
};

struct PlayerState {
    float3 position;      // Centre of the feet.
    float3 velocity;
    bool grounded = false;
};

struct PlayerShape {
    float radius = 0.3f;
    float height = 1.75f;
    float eye = 1.62f;
    float step_up = 0.32f;  // Lips lower than this are walked over without a jump.
};

struct PlayerTuning {
    float walk_speed = 4.6f;
    float sprint_speed = 6.6f;
    float ground_response = 14.f;  // How quickly speed follows the stick. Higher is snappier.
    float air_response = 3.f;
    float gravity = 19.f;
    float jump_speed = 6.2f;
};

PlayerState step_player(const PlayerState& state, const PlayerInput& input, const std::vector<Aabb>& solids,
                        const PlayerShape& shape = {}, const PlayerTuning& tuning = {});

// Runs whole steps for the time that has passed and blends the last two for display.
class PlayerClock {
public:
    explicit PlayerClock(PlayerState start) : before_(start), now_(start) {}
    void advance(float seconds, const PlayerInput& input, const std::vector<Aabb>& solids);
    float3 display_position() const { return mix(before_.position, now_.position, saturate(left_over_ / kStepSeconds)); }
    const PlayerState& state() const { return now_; }

private:
    PlayerState before_, now_;
    float left_over_ = 0;
    bool jump_waiting_ = false;
};

}  // namespace ph
