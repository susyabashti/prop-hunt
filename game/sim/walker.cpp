#include "sim/walker.h"

namespace ph {
namespace {

constexpr float kGap = 0.002f;          // Kept between a moving body and everything else.
constexpr float kWalkable = 0.64f;      // Up part of the steepest floor's normal, about 50 degrees.
constexpr float kAlreadyInside = 0.02f;
constexpr float kOver = 0.08f;          // How far a step up may reach to get over a rounded edge. No faster than running.

float smallest_half(const SolidShape& s) { return 0.5f * min(s.size.x, s.size.z); }

// Pushes the shape out of everything it overlaps. `walls` slides velocity along what it hits.
bool push_out(const Solids& solids, ShapeId shape, Quat turn, const Skip& skip, float3& at, float3* velocity, bool& hit_wall) {
    std::vector<Touch> found;
    for (int pass = 0; pass < 8; ++pass) {
        found.clear();
        solids.touches(shape, {at, turn}, 0, skip, found);
        const Touch* worst = nullptr;
        for (const Touch& t : found) {
            if (t.depth < 1e-4f || (worst && t.depth <= worst->depth)) continue;
            if (t.normal.y < -0.99f && t.depth < 0.025f) continue;  // Brushing a ceiling is harmless.
            worst = &t;
        }
        if (!worst) return true;
        float3 n = worst->normal;
        if (n.y >= kWalkable) {  // A floor or a gentle slope: straight up.
            at.y += worst->depth / n.y + kGap;
            continue;
        }
        // A wall, a slope too steep to climb or a low ceiling: straight back.
        float3 flat(n.x, 0, n.z);
        const float across = length(flat);
        if (across < 0.1f) return false;
        hit_wall = true;
        n = flat / across;
        at += n * (worst->depth / max(across, 0.3f) + kGap);
        if (velocity) {
            const float into = dot(*velocity, n);
            if (into < 0) *velocity = *velocity - n * into;
        }
    }
    return false;
}

// Lets the shape down until it stands on something. Returns false if there is no walkable floor within reach.
bool settle(const Solids& solids, ShapeId shape, Quat turn, const Skip& skip, float3& at, float reach, float3* normal = nullptr) {
    SweepHit hit;
    if (!solids.sweep(shape, {at, turn}, {0, -reach, 0}, skip, hit) || hit.normal.y < kWalkable) return false;
    at.y -= hit.distance - kGap;
    if (normal) *normal = hit.normal;
    return true;
}

}  // namespace

Skip skip_overlapping(const Solids& solids, ShapeId shape, const Pose& pose, const Skip& skip) {
    Skip more = skip;
    std::vector<Touch> inside;
    solids.touches(shape, pose, 0, skip, inside);
    for (const Touch& t : inside)
        if (t.body && t.depth > kAlreadyInside) more.also.push_back(t.body);
    return more;
}

Motion walk(const Solids& solids, ShapeId shape, Quat turn, const Skip& skip_these, const Motion& from, float3 wanted, bool jump, const Gait& gait, MotionEvents* events) {
    Motion next = from;
    const Skip skip = skip_overlapping(solids, shape, {from.position, turn}, skip_these);

    const float follow = 1 - exp(-(from.grounded ? gait.ground_response : gait.air_response) * kStepSeconds);
    next.velocity.x = mix(from.velocity.x, wanted.x, follow);
    next.velocity.z = mix(from.velocity.z, wanted.z, follow);
    if (jump && from.grounded) {
        next.velocity.y = gait.jump_speed;
        next.grounded = false;
        if (events) events->jumped = true;
    }

    // Sideways, in pieces small enough that a tiny shape cannot jump through a thin wall.
    const float3 travel(next.velocity.x * kStepSeconds, 0, next.velocity.z * kStepSeconds);
    const float distance = length(travel);
    const int pieces = std::max(1, int(std::ceil(distance / (0.8f * smallest_half(solids.shape(shape))))));
    for (int i = 0; i < pieces && distance > 1e-6f; ++i) {
        const float3 piece = float3(next.velocity.x, 0, next.velocity.z) * (kStepSeconds / float(pieces));
        const float3 start = next.position;
        float3 low = start + piece, velocity = next.velocity;
        bool wall = false;
        const bool free = push_out(solids, shape, turn, skip, low, &velocity, wall);
        if (!free || length(low - start) > length(piece) + 0.3f) low = start;  // Never shoved far.
        if (wall && next.grounded) {
            // Try the same move from on top of whatever is in the way.
            SweepHit above;
            const float3 way = normalize(piece);
            float rise = gait.step_up;
            if (solids.sweep(shape, {start, turn}, {0, rise, 0}, skip, above)) rise = max(0.f, above.distance - kGap);
            float3 high = start + float3(0, rise, 0) + piece, high_velocity = next.velocity;
            bool high_wall = false;
            const float3 lifted = high;
            bool up = push_out(solids, shape, turn, skip, high, &high_velocity, high_wall) && settle(solids, shape, turn, skip, high, rise + kGap * 2);
            if (!up && !high_wall) {
                // The edge may be round, and its side too steep to stand on. A little further on there may be a floor.
                high = lifted + way * min(kOver, 0.8f * smallest_half(solids.shape(shape)));
                high_velocity = next.velocity;
                up = push_out(solids, shape, turn, skip, high, &high_velocity, high_wall) && !high_wall && settle(solids, shape, turn, skip, high, rise + kGap * 2);
            }
            if (up &&
                dot(high - start, way) > dot(low - start, way) + 1e-4f) {
                low = high;
                velocity = high_velocity;
            }
        }
        next.position = low;
        next.velocity = velocity;
    }

    // Up and down.
    if (next.grounded) {
        next.velocity.y = 0;
        if (settle(solids, shape, turn, skip, next.position, gait.step_up + kGap)) return next;
        next.grounded = false;
    }
    next.velocity.y -= gait.gravity * kStepSeconds;
    const float rise = next.velocity.y * kStepSeconds;
    SweepHit hit;
    if (!solids.sweep(shape, {next.position, turn}, {0, rise + (rise > 0 ? kGap : -kGap), 0}, skip, hit)) {
        next.position.y += rise;
        return next;
    }
    float moved = hit.distance - kGap;
    // Right on something steep it goes up by the gap instead, over and over if it is wedged in. Not into a ceiling.
    if (rise <= 0 && moved < 0) {
        SweepHit above;
        if (solids.sweep(shape, {next.position, turn}, {0, kGap * 2, 0}, skip, above)) moved = 0;
    }
    if (rise > 0) {
        next.position.y += max(0.f, moved);
        next.velocity.y = 0;
    } else if (hit.normal.y >= kWalkable) {
        next.position.y -= moved;
        if (events) events->landed = max(-next.velocity.y, 0.01f);
        next.velocity.y = 0;
        next.grounded = true;
    } else {
        // Too steep to stand on: slide down it.
        next.position.y -= moved;
        next.velocity = next.velocity - hit.normal * min(0.f, dot(next.velocity, hit.normal));
        // Wedged in between things it goes nowhere. Then it can push off again.
        if (length(next.position - from.position) < 1e-4f) next.velocity.y = 0, next.grounded = true;
    }
    return next;
}

Quat turn_in_place(const Solids& solids, ShapeId shape, Quat now, Quat wanted, const Skip& skip_these, float3& position) {
    if (abs(likeness(now, wanted)) > 0.9999999f) return now;
    const Skip skip = skip_overlapping(solids, shape, {position, now}, skip_these);
    float3 at = position;
    bool wall = false;
    if (!push_out(solids, shape, wanted, skip, at, nullptr, wall) || length(at - position) > 0.25f) return now;
    position = at;
    return wanted;
}

bool make_room(const Solids& solids, ShapeId shape, Quat turn, const Skip& skip, float3& position, float furthest) {
    const float height = solids.shape(shape).size.y;
    float3 at = position;
    bool wall = false;
    if (!push_out(solids, shape, turn, skip, at, nullptr, wall)) return false;
    if (length(at - position) > furthest) return false;
    // The straight line between the two middles must be clear, or we came out on the far side of a wall.
    const float3 before = position + float3(0, min(0.1f, height * 0.5f), 0), after = at + float3(0, height * 0.5f, 0), way = after - before;
    const float distance = length(way);
    RayHit hit;
    Skip map_only = skip;
    map_only.all_bodies = true;
    if (distance > 1e-3f && solids.ray(before, way / distance, distance, map_only, hit)) return false;
    position = at;
    return true;
}

namespace {

// A wall within easy reach pulls a Prop flat against it.
Pose against_wall(const Solids& solids, ShapeId shape, const Pose& from, const Skip& skip) {
    const SolidShape& s = solids.shape(shape);
    constexpr float kReach = 0.14f;
    std::vector<Touch> near;
    solids.touches(shape, {from.position + float3(0, 0.01f, 0), from.turn}, kReach, skip, near);
    const Touch* wall = nullptr;
    for (const Touch& t : near)
        if (abs(t.normal.y) < 0.2f && (!wall || t.depth > wall->depth)) wall = &t;
    if (!wall) return from;
    const float3 out = normalize(float3(wall->normal.x, 0, wall->normal.z));
    Pose flat = from;
    if (s.kind == SolidShape::Kind::kBox) {
        // Square up if it is nearly square already.
        const float3 front = rotate(from.turn, {0, 0, 1});
        float off = wrap_angle(atan2(front.x, front.z) - atan2(out.x, out.z));
        off = off - kPi / 2 * floor(off / (kPi / 2) + 0.5f);
        if (abs(off) < radians(22)) flat.turn = turned_by(-off) * flat.turn;
    }
    flat.position += out * 0.12f;  // Clear of the wall while turning, then back against it.
    SweepHit hit;
    if (!solids.fits(shape, {flat.position + float3(0, 0.01f, 0), flat.turn}, skip) ||
        !solids.sweep(shape, {flat.position + float3(0, 0.01f, 0), flat.turn}, out * -(kReach + 0.24f), skip, hit) || abs(hit.normal.y) >= 0.2f)
        return from;
    flat.position = flat.position - out * hit.distance;
    return flat;
}

}  // namespace

Pose find_hold(const Solids& solids, ShapeId shape, const Pose& from, const Skip& skip) {
    return against_wall(solids, shape, from, skip_overlapping(solids, shape, from, skip));
}

bool find_rest(const Solids& solids, ShapeId shape, const Pose& from, const Skip& skip_these, Pose& rest) {
    const Skip skip = skip_overlapping(solids, shape, from, skip_these);
    const SolidShape& s = solids.shape(shape);
    rest = against_wall(solids, shape, from, skip);

    // Down to the floor.
    SweepHit floor_hit;
    float3 raised = rest.position + float3(0, 0.05f, 0);
    if (!solids.sweep(shape, {raised, rest.turn}, {0, -0.45f, 0}, skip, floor_hit)) return false;
    for (int tries = 0; tries < 3 && floor_hit.normal.y < 0.6f; ++tries) {
        // It caught on the wall beside it. A hair further out it goes all the way down.
        const float3 aside = raised + normalize(float3(floor_hit.normal.x, 0, floor_hit.normal.z)) * 0.008f;
        SweepHit again;
        if (!solids.fits(shape, {aside, rest.turn}, skip) || !solids.sweep(shape, {aside, rest.turn}, {0, -0.45f, 0}, skip, again)) break;
        raised = aside;
        floor_hit = again;
    }
    rest.position = raised - float3(0, floor_hit.distance, 0);

    // Lean with a slope, using the surface under the middle.
    RayHit under;
    if (solids.ray(rest.position + float3(0, 0.1f, 0), {0, -1, 0}, 0.1f + 0.6f * max(s.size.x, s.size.z), skip, under) && under.normal.y > kWalkable && under.normal.y < 0.9995f) {
        Pose lean;
        lean.turn = unit(between({0, 1, 0}, under.normal) * rest.turn);
        lean.position = under.point + under.normal * 0.25f;
        SweepHit seat;
        if (solids.sweep(shape, lean, under.normal * -0.5f, skip, seat)) {
            lean.position = lean.position - under.normal * seat.distance;
            if (length(lean.position - under.point) < 0.12f && solids.fits(shape, lean, skip, 0.03f)) rest = lean;
        }
    }
    return true;
}

}  // namespace ph
