// Rotations that can be stored, blended and sent over the network.
#pragma once
#include "core/math.h"

namespace ph {

struct Quat {
    float x = 0, y = 0, z = 0, w = 1;
};

inline Quat operator*(Quat a, Quat b) {
    return {a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
            a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z};
}
inline Quat inverse(Quat q) { return {-q.x, -q.y, -q.z, q.w}; }
inline float likeness(Quat a, Quat b) { return a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w; }
inline Quat unit(Quat q) {
    float l = sqrt(likeness(q, q));
    return l > 0 ? Quat{q.x / l, q.y / l, q.z / l, q.w / l} : Quat{};
}
inline float3 rotate(Quat q, float3 v) {
    float3 u(q.x, q.y, q.z), t = cross(u, v) * 2.f;
    return v + t * q.w + cross(u, t);
}
inline Quat around(float3 axis, float angle) {
    float3 a = normalize(axis) * sin(angle * 0.5f);
    return {a.x, a.y, a.z, cos(angle * 0.5f)};
}
inline Quat turned_by(float yaw) { return {0, sin(yaw * 0.5f), 0, cos(yaw * 0.5f)}; }

// The shortest turn that takes one direction to another. Both must have length 1.
inline Quat between(float3 from, float3 to) {
    float d = dot(from, to);
    if (d < -0.9999f) return around(abs(from.x) < 0.9f ? cross(from, {1, 0, 0}) : cross(from, {0, 0, 1}), kPi);
    float3 c = cross(from, to);
    return unit(Quat{c.x, c.y, c.z, 1 + d});
}

// Blends along the short way round. Close to an even speed for the small turns the game makes.
inline Quat blend(Quat a, Quat b, float t) {
    float s = likeness(a, b) < 0 ? -t : t;
    return unit(Quat{a.x * (1 - t) + b.x * s, a.y * (1 - t) + b.y * s, a.z * (1 - t) + b.z * s, a.w * (1 - t) + b.w * s});
}

inline float4x4 to_matrix(Quat q, float3 at) {
    float4x4 m;
    m.c[0] = float4(rotate(q, {1, 0, 0}), 0);
    m.c[1] = float4(rotate(q, {0, 1, 0}), 0);
    m.c[2] = float4(rotate(q, {0, 0, 1}), 0);
    m.c[3] = float4(at, 1);
    return m;
}

// Which way a place is turned. It must not be stretched.
inline Quat turn_of(const float4x4& m) {
    const float x = m.c[0].x, y = m.c[1].y, z = m.c[2].z;
    if (x + y + z > 0) return unit(Quat{m.c[1].z - m.c[2].y, m.c[2].x - m.c[0].z, m.c[0].y - m.c[1].x, 1 + x + y + z});
    if (x > y && x > z) return unit(Quat{1 + x - y - z, m.c[1].x + m.c[0].y, m.c[2].x + m.c[0].z, m.c[1].z - m.c[2].y});
    if (y > z) return unit(Quat{m.c[1].x + m.c[0].y, 1 + y - x - z, m.c[2].y + m.c[1].z, m.c[2].x - m.c[0].z});
    return unit(Quat{m.c[2].x + m.c[0].z, m.c[2].y + m.c[1].z, 1 + z - x - y, m.c[0].y - m.c[1].x});
}
// The axis of the short way round from one turn to another. It is as long as the angle.
inline float3 way_round(Quat from, Quat to) {
    Quat q = to * inverse(from);
    if (q.w < 0) q = {-q.x, -q.y, -q.z, -q.w};
    const float3 axis(q.x, q.y, q.z);
    const float s = length(axis);
    return s > 1e-6f ? axis * (2 * atan2(s, q.w) / s) : axis * 2;
}

// Where something is and which way it is turned. The position is the centre of its base.
struct Pose {
    float3 position;
    Quat turn;
};

// Wraps an angle to between -pi and pi.
inline float wrap_angle(float a) { return a - 2 * kPi * floor(a / (2 * kPi) + 0.5f); }

}  // namespace ph
