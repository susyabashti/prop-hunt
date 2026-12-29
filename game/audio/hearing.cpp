#include "audio/hearing.h"

#include "sim/actor.h"

namespace ph {
namespace {

constexpr float kHead = 0.0875f;        // Metres, its radius.
constexpr float kSpeedOfSound = 343;

bool open_way(const Solids& solids, float3 a, float3 b, const Skip& skip, float* first = nullptr) {
    const float3 way = b - a;
    const float distance = length(way), stop = distance - 0.15f;  // What stands on a table is not behind the table.
    RayHit hit;
    if (stop <= 0 || !solids.ray(a, way / distance, stop, skip, hit)) return true;
    if (first) *first = hit.distance;
    return false;
}

}  // namespace

Placement hear(const Ears& ears, float3 source, const Reach& reach, float blocked) {
    Placement p;
    blocked *= reach.walls;
    const float3 way = source - ears.at;
    const float distance = length(way);
    const float3 forward = look_towards(ears.yaw, ears.pitch), right = {cos(ears.yaw), 0, -sin(ears.yaw)}, up = cross(right, forward);
    // Very close sounds are all around you, not in one ear.
    const float3 to = way / max(distance, 0.6f);
    const float side = clamp(dot(to, right), -1, 1), ahead = dot(to, forward), above = clamp(dot(to, up), -1, 1);

    const float ends = pow(saturate(1 - pow(distance / reach.far, 4.f)), 2.f), nearness = reach.near / max(distance, reach.near);
    const float level = pow(nearness, reach.falls) * ends * pow(10.f, -11 * blocked / 20);
    // Air takes a little of the treble. Walls take nearly all of it, and that is most of what they do.
    const float air = 20000 / (1 + max(0.f, distance - 4) / 28), walls = 20000 * pow(0.045f, pow(blocked, 0.75f));
    p.cutoff = min(air, walls);
    // The room's answer fades more slowly than the sound itself. That is how ears judge distance.
    p.room = 0.5f * pow(nearness, reach.falls * 0.53f) * ends * pow(10.f, -8 * blocked / 20);

    if (ears.speakers || !ears.spatial) {
        const float turn = (side * (ears.speakers ? 0.9f : 0.8f) + 1) * kPi / 4;
        p.gain[0] = level * cos(turn) * 1.2f;
        p.gain[1] = level * sin(turn) * 1.2f;
        p.shade = ahead < 0 ? 1 + 0.25f * ahead : 1;
        return p;
    }
    const float angle = asin(side), later = kHead / kSpeedOfSound * (angle + side) * kSampleRate;
    p.late[0] = 17 + later * 0.5f;      // Up to 31 samples apart.
    p.late[1] = 17 - later * 0.5f;
    // A head makes sounds from the side louder than those ahead. A player should not lose a sound by turning to it.
    const float even = 0.85f * pow(10.f, (2.6f - 4.4f * side * side) / 20);
    for (int e = 0; e < 2; ++e) {
        // Brown and Duda's model of a head: treble grows for an ear that faces the sound and fades behind it.
        const float off = acos(clamp(e ? side : -side, -1, 1)) * 180 / kPi;
        p.bright[e] = 1.05f + 0.95f * cos(off / 150 * kPi);
        // A little of what a head does to the whole range too, so low sounds have a side as well.
        p.gain[e] = level * even * (1 + 0.22f * (e ? side : -side));
    }
    p.shade = ahead < 0 ? 1 + 0.45f * ahead : 1;
    p.notch = 7600 + 2900 * above;
    return p;
}

float blocked_between(const Solids& solids, float3 ear, float3 source) {
    Skip skip;
    skip.all_bodies = true;
    const float3 way = source - ear;
    const float distance = length(way);
    if (distance < 0.4f) return 0;
    const float3 ahead = way / distance;
    const float3 side = normalize(abs(ahead.y) > 0.95f ? float3(1, 0, 0) : cross(ahead, {0, 1, 0})), up = cross(side, ahead);

    // Straight there, and just past it on every side, so that an edge is not a switch.
    float front = 0;
    const bool direct = open_way(solids, ear, source, skip, &front);
    int clear = 0;
    for (const float3 off : {side * 0.7f, side * -0.7f, up * 0.8f, up * -0.5f}) clear += open_way(solids, ear, source + off, skip);
    if (direct) return 0.05f * float(4 - clear);

    // Through: a door takes the edge off, a thick wall or a floor takes nearly everything.
    float back = 0;
    open_way(solids, source, ear, skip, &back);
    const float thick = max(distance - front - back, 0.05f);
    float blocked = 0.45f + 0.55f * (1 - exp(-thick / 0.35f));

    // Around: how far would the ear have to go to have it in plain hearing? A step to the side of a corner,
    // or a few metres to a doorway or a window. The nearer that is, the more of the sound gets here.
    static constexpr float turns[][2] = {{0.5f, 0}, {-0.5f, 0}, {1.1f, 0}, {-1.1f, 0}, {1.75f, 0}, {-1.75f, 0}, {0, 0.6f}, {0, 1.3f}};
    for (const auto [aside, above] : turns) {
        const float3 turn = above > 0 ? ahead * cos(above) + up * sin(above) : ahead * cos(aside) + side * sin(aside);
        RayHit hit;
        const float open = solids.ray(ear, turn, 6.8f, skip, hit) ? hit.distance - 0.2f : 6.8f;
        for (const float away : {0.7f, 1.4f, 2.3f, 3.5f, 5.f, 6.6f}) {
            const float least = 0.2f + 0.5f * saturate((away - 0.5f) / 6);
            if (away > open || least >= blocked) break;
            const float3 step = ear + turn * away;
            if (!open_way(solids, step, source, skip)) continue;
            blocked = min(blocked, least + 0.3f * saturate((away + length(source - step) - distance) / 6));
            break;
        }
    }
    return blocked * (1 - 0.12f * float(clear));
}

Material ground_under(const Solids& solids, float3 at) {
    if (solids.water_above(at) > 0.03f) return Material::kWater;
    Skip skip;
    RayHit hit;
    skip.all_bodies = true;
    if (solids.ray(at + float3(0, 0.35f, 0), {0, -1, 0}, 1.6f, skip, hit)) return hit.material;
    return Material::kStone;
}

}  // namespace ph
