// How a body gets around: walking, jumping, climbing low steps, sliding along walls and standing on
// slopes. Works for Hunters and for every Prop form, one fixed step at a time. It keeps no memory
// between steps, so a client can go back and replay it.
#pragma once
#include "sim/solids.h"

namespace ph {

constexpr int kStepsPerSecond = 60;
constexpr float kStepSeconds = 1.f / kStepsPerSecond;

struct Gait {
    float walk = 4.6f;
    float sprint = 6.6f;
    float ground_response = 14.f;  // How quickly speed follows the stick. Higher turns tighter.
    float air_response = 3.f;
    float gravity = 19.f;
    float jump_speed = 6.2f;
    float step_up = 0.32f;         // Lips lower than this are walked over without a jump.
};

struct Motion {
    float3 position;      // Centre of the base.
    float3 velocity;
    bool grounded = false;
};

struct MotionEvents {
    bool jumped = false;
    float landed = 0;     // Speed of the landing in metres per second, or 0.
};

// `wanted` is the speed the player asks for, on the ground plane.
Motion walk(const Solids& solids, ShapeId shape, Quat turn, const Skip& skip, const Motion& from, float3 wanted, bool jump, const Gait& gait, MotionEvents* events = nullptr);

// `skip`, plus everything the shape is already inside of. Nobody gets stuck in a decoy they just
// dropped, or in a Prop that ran into them.
Skip skip_overlapping(const Solids& solids, ShapeId shape, const Pose& pose, const Skip& skip);

// Turns the shape towards `wanted`, nudging it aside if it brushes something. Keeps the old turn if
// there is no room to turn.
Quat turn_in_place(const Solids& solids, ShapeId shape, Quat now, Quat wanted, const Skip& skip, float3& position);

// Moves a shape out of whatever it is stuck in, by at most `furthest`. Returns false if there is no
// room, or if the way there would lead through a wall.
bool make_room(const Solids& solids, ShapeId shape, Quat turn, const Skip& skip, float3& position, float furthest);

// The resting place for a Prop that locks: flush with the floor and leaning with it, and drawn against
// a wall that is within easy reach. Returns false if there is no floor close below.
bool find_rest(const Solids& solids, ShapeId shape, const Pose& from, const Skip& skip, Pose& rest);
// The same in mid-air: only the wall counts. Without one it stays where it is.
Pose find_hold(const Solids& solids, ShapeId shape, const Pose& from, const Skip& skip);

}  // namespace ph
