#include "sim/player.h"

namespace ph {
namespace {

bool overlaps(const Aabb& box, float3 feet, const PlayerShape& s) {
    if (feet.y >= box.hi.y || feet.y + s.height <= box.lo.y) return false;
    float dx = feet.x - clamp(feet.x, box.lo.x, box.hi.x);
    float dz = feet.z - clamp(feet.z, box.lo.z, box.hi.z);
    return dx * dx + dz * dz < s.radius * s.radius;
}

// Slides the player out of anything they overlap sideways. Returns false if they are still stuck.
bool push_out(float3& feet, float3& velocity, const std::vector<Aabb>& solids, const PlayerShape& s) {
    for (int pass = 0; pass < 4; ++pass) {
        bool touched = false;
        for (const Aabb& box : solids) {
            if (!overlaps(box, feet, s)) continue;
            touched = true;
            float cx = clamp(feet.x, box.lo.x, box.hi.x), cz = clamp(feet.z, box.lo.z, box.hi.z);
            float3 away(feet.x - cx, 0, feet.z - cz);
            float distance = length(away);
            float depth;
            if (distance > 1e-4f) {
                away = away / distance;
                depth = s.radius - distance;
            } else {  // The centre is inside: leave through the nearest side.
                float left = feet.x - box.lo.x, right = box.hi.x - feet.x;
                float back = feet.z - box.lo.z, front = box.hi.z - feet.z;
                float nearest = min(min(left, right), min(back, front));
                away = nearest == left ? float3(-1, 0, 0) : nearest == right ? float3(1, 0, 0) : nearest == back ? float3(0, 0, -1) : float3(0, 0, 1);
                depth = nearest + s.radius;
            }
            feet += away * (depth + 1e-4f);
            float into = dot(velocity, away);
            if (into < 0) velocity = velocity - away * into;
        }
        if (!touched) return true;
    }
    return false;
}

float floor_under(float3 feet, float reach, const std::vector<Aabb>& solids, const PlayerShape& s) {
    float best = 0;  // The ground.
    for (const Aabb& box : solids) {
        if (box.hi.y > feet.y + reach || box.hi.y <= best) continue;
        float dx = feet.x - clamp(feet.x, box.lo.x, box.hi.x), dz = feet.z - clamp(feet.z, box.lo.z, box.hi.z);
        if (dx * dx + dz * dz < s.radius * s.radius * 0.8f) best = box.hi.y;
    }
    return best;
}

bool blocked(float3 feet, const std::vector<Aabb>& solids, const PlayerShape& s) {
    for (const Aabb& box : solids)
        if (overlaps(box, feet, s)) return true;
    return false;
}

}  // namespace

PlayerState step_player(const PlayerState& state, const PlayerInput& input, const std::vector<Aabb>& solids,
                        const PlayerShape& shape, const PlayerTuning& tuning) {
    PlayerState next = state;
    float amount = length(input.move);
    float2 move = amount > 1 ? input.move / amount : input.move;
    float speed = input.sprint ? tuning.sprint_speed : tuning.walk_speed;
    float3 forward(-sin(input.yaw), 0, -cos(input.yaw)), right(cos(input.yaw), 0, -sin(input.yaw));
    float3 wanted = (right * move.x + forward * move.y) * speed;
    float follow = 1 - exp(-(state.grounded ? tuning.ground_response : tuning.air_response) * kStepSeconds);
    next.velocity.x = mix(state.velocity.x, wanted.x, follow);
    next.velocity.z = mix(state.velocity.z, wanted.z, follow);
    if (input.jump && state.grounded) {
        next.velocity.y = tuning.jump_speed;
        next.grounded = false;
    }
    next.velocity.y -= tuning.gravity * kStepSeconds;

    // Sideways first. If a low lip is in the way, try the same move from on top of it.
    float3 travel(next.velocity.x * kStepSeconds, 0, next.velocity.z * kStepSeconds);
    float3 feet = state.position + travel;
    if (state.grounded && blocked(feet, solids, shape)) {
        float top = floor_under(feet, shape.step_up, solids, shape);
        float3 raised(feet.x, top, feet.z);
        if (top > state.position.y && !blocked(raised, solids, shape)) feet = raised;
    }
    if (!push_out(feet, next.velocity, solids, shape)) feet = {state.position.x, feet.y, state.position.z};

    // Then up or down.
    float ground = floor_under(feet, 0.02f, solids, shape);
    float y = feet.y + next.velocity.y * kStepSeconds;
    if (next.velocity.y > 0) {
        for (const Aabb& box : solids)
            if (box.lo.y >= feet.y + shape.height && overlaps(box, {feet.x, y, feet.z}, shape)) {
                y = box.lo.y - shape.height;
                next.velocity.y = 0;
            }
    }
    // Stay stuck to the ground when walking off a small lip instead of floating down.
    bool snap = state.grounded && next.velocity.y <= 0 && feet.y - ground <= shape.step_up;
    if (y <= ground || snap) {
        y = ground;
        next.velocity.y = 0;
        next.grounded = true;
    } else {
        next.grounded = false;
    }
    next.position = {feet.x, y, feet.z};
    return next;
}

void PlayerClock::advance(float seconds, const PlayerInput& input, const std::vector<Aabb>& solids) {
    left_over_ += min(seconds, 0.25f);  // After a long pause, do not try to catch up.
    jump_waiting_ = jump_waiting_ || input.jump;
    while (left_over_ >= kStepSeconds) {
        PlayerInput step = input;
        step.jump = jump_waiting_;
        jump_waiting_ = false;
        before_ = now_;
        now_ = step_player(now_, step, solids);
        left_over_ -= kStepSeconds;
    }
}

}  // namespace ph
