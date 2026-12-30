#include "play/aim_help.h"

#include <cmath>

#include "play/session.h"
#include "sim/forms.h"

namespace ph {
namespace {

constexpr float kReach = 35;                 // Metres.
const float kMargin = radians(1.4f);     // Helps this far beside a thing too.
const float kSmall = radians(2), kLarge = radians(9);  // Things that look larger than this are easy to hit.
constexpr float kSlowest = 0.55f;
constexpr float kAlong = 0.5f;               // The share of a thing's movement that the view goes along with.

float2 angles_to(float3 way) { return {ph::atan2(-way.x, -way.z), ph::atan2(way.y, length(float2(way.x, way.z)))}; }

}  // namespace

StickHelp AimHelp::update(const Session& session, float seconds) {
    const Actor& me = session.me();
    if (!me.alive || me.team != Team::kHunters || me.weapon().slot() == WeaponSlot::kMelee) return forget(), StickHelp{};
    const Eye eye = hunter_eye(me);
    return look(eye.at, eye.yaw, eye.pitch, session.things(), session.solids(), seconds);
}

StickHelp AimHelp::look(float3 eye, float yaw, float pitch, std::span<const Client::Thing> things, const Solids& solids, float seconds) {
    const float3 ahead = look_towards(yaw, pitch);
    On on;
    float best = 1, radius = 0;              // From 0 in the middle of a thing to 1 at the end of its margin.
    for (const Client::Thing& t : things) {
        const float3 size = form_table()[t.form].size, middle = t.pose.position + rotate(t.pose.turn, {0, size.y * 0.5f, 0}), way = middle - eye;
        const float far = length(way);
        if (far > kReach || dot(way, ahead) < far * 0.8f) continue;
        const float looks = ph::atan2(0.4f * length(float2(max(size.x, size.z), size.y)), far);
        const float off = ph::atan2(length(cross(ahead, way)), dot(ahead, way)) / (looks + kMargin);
        if (off < best) best = off, radius = looks, on = {t.id, t.form, middle};
    }
    // Only what can be seen.
    RayHit hit;
    const float3 way = on.middle - eye;
    if (on.id && (!solids.ray(eye, normalize(way), length(way), {}, hit) || hit.body != on.id)) on = {};

    const float close = on.id ? 1 - smoothstep(0.5f, 1, best) : 0;
    const float slow = 1 - (1 - kSlowest) * close * (1 - smoothstep(kSmall, kLarge, radius));
    slow_ = mix(slow, slow_, exp(-seconds * 18));
    StickHelp help{.slow = slow_};
    if (on.id && on.id == on_.id && on.form == on_.form && seconds > 0) {
        const float speed = length(on.middle - on_.middle) / seconds;
        // Slower is just settling down, and faster is something else in its place.
        if (speed > 0.3f && speed < 15) {
            float2 by = angles_to(way) - angles_to(on_.middle - eye);
            if (std::fabs(by.x) > kPi) by.x -= std::copysign(2 * kPi, by.x);
            help.follow = by * (kAlong * close);
        }
    }
    on_ = on;
    return help;
}

}  // namespace ph
