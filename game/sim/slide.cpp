#include "sim/slide.h"

#include "sim/walker.h"

namespace ph {
namespace {

constexpr float kEarth = 9.81f;    // Jumps use a stronger pull, because that feels better. Rubbing along the ground does not.
constexpr float kSteepest = 1.2f;  // Up for each metre across. Whatever is steeper than that is the edge of a stair.

}  // namespace

float slid(const Slide& slide, float speed, float walking, float seconds, float across, float rise) {
    const float peak = slide.push * walking;
    if (seconds <= slide.drop) {
        // Still pushing. A run is about 1.43 times as fast as walking, and the fall of the body makes up the rest.
        const Gait gait;
        const float gain = (slide.push - gait.sprint / gait.walk) * walking / slide.drop;
        if (speed < peak) speed = min(peak, speed + gain * kStepSeconds);
    } else {
        const float weight = smoothstep(slide.drop, slide.hip, seconds);  // On the ground already.
        speed = max(0.f, speed - weight * slide.friction * kEarth * kStepSeconds);
    }
    // Falling off the edge of a stair ends in a bump and pushes nobody on. Climbing one costs all it costs.
    const float gained = rise < -kSteepest * across - 0.01f ? 0.f : -rise;
    const float square = speed * speed + 2 * kEarth * gained;
    return square > 0 ? min(sqrt(square), max(speed, slide.fastest)) : 0.f;
}

float3 steered(const Slide& slide, float3 velocity, float3 towards) {
    const float speed = length(velocity), wish = length(towards);
    if (speed < 0.1f || wish < 0.1f || dot(velocity, towards) <= 0) return velocity;
    const float3 way = velocity / speed, aim = towards / wish;
    const float off = atan2(way.z * aim.x - way.x * aim.z, dot(way, aim));  // Around +Y.
    const float most = slide.steer * kStepSeconds;
    return rotate(turned_by(clamp(off, -most, most)), way) * speed;
}

}  // namespace ph
