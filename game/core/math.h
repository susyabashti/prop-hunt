// Small vector maths for the shared game code.
// Names match GPU shading languages on purpose, so render/shading.h compiles as both.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ph {

constexpr float kPi = 3.14159265358979f;

struct float2 {
    float x = 0, y = 0;
    float2() = default;
    explicit float2(float s) : x(s), y(s) {}
    float2(float x_, float y_) : x(x_), y(y_) {}
};

struct float3 {
    float x = 0, y = 0, z = 0;
    float3() = default;
    explicit float3(float s) : x(s), y(s), z(s) {}
    float3(float x_, float y_, float z_) : x(x_), y(y_), z(z_) {}
};

struct alignas(16) float4 {
    float x = 0, y = 0, z = 0, w = 0;
    float4() = default;
    explicit float4(float s) : x(s), y(s), z(s), w(s) {}
    float4(float x_, float y_, float z_, float w_) : x(x_), y(y_), z(z_), w(w_) {}
    float4(float3 v, float w_) : x(v.x), y(v.y), z(v.z), w(w_) {}
    float3 xyz() const { return {x, y, z}; }
};

#define PH_OP2(op)                                                                                  \
    inline float2 operator op(float2 a, float2 b) { return {a.x op b.x, a.y op b.y}; }              \
    inline float3 operator op(float3 a, float3 b) { return {a.x op b.x, a.y op b.y, a.z op b.z}; }  \
    inline float4 operator op(float4 a, float4 b) {                                                 \
        return {a.x op b.x, a.y op b.y, a.z op b.z, a.w op b.w};                                    \
    }                                                                                               \
    inline float2 operator op(float2 a, float s) { return a op float2(s); }                         \
    inline float3 operator op(float3 a, float s) { return a op float3(s); }                         \
    inline float4 operator op(float4 a, float s) { return a op float4(s); }                         \
    inline float2 operator op(float s, float2 a) { return float2(s) op a; }                         \
    inline float3 operator op(float s, float3 a) { return float3(s) op a; }                         \
    inline float4 operator op(float s, float4 a) { return float4(s) op a; }
PH_OP2(+)
PH_OP2(-)
PH_OP2(*)
PH_OP2(/)
#undef PH_OP2

inline float3 operator-(float3 a) { return {-a.x, -a.y, -a.z}; }
inline float3& operator+=(float3& a, float3 b) { return a = a + b; }
inline float3& operator*=(float3& a, float s) { return a = a * s; }

using std::abs;
using std::exp2;
using std::floor;
using std::log2;
using std::pow;
using std::sqrt;

// Every system's own versions of these round a little differently. The match uses these instead, so that
// it plays out the same on every machine. Correct to the last digit or the one before it.
float sin(float radians);
float cos(float radians);
float tan(float radians);
float asin(float v);
float acos(float v);
float atan2(float y, float x);
float exp(float v);

inline float max(float a, float b) { return a > b ? a : b; }
inline float min(float a, float b) { return a < b ? a : b; }
inline float3 max(float3 a, float3 b) { return {max(a.x, b.x), max(a.y, b.y), max(a.z, b.z)}; }
inline float3 min(float3 a, float3 b) { return {min(a.x, b.x), min(a.y, b.y), min(a.z, b.z)}; }
inline float clamp(float v, float lo, float hi) { return min(max(v, lo), hi); }
inline float saturate(float v) { return clamp(v, 0.f, 1.f); }
inline float3 saturate(float3 v) { return {saturate(v.x), saturate(v.y), saturate(v.z)}; }
inline float mix(float a, float b, float t) { return a + (b - a) * t; }
inline float3 mix(float3 a, float3 b, float t) { return a + (b - a) * t; }
inline float smoothstep(float a, float b, float v) {
    float t = saturate((v - a) / (b - a));
    return t * t * (3 - 2 * t);
}
inline float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; }
inline float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline float dot(float4 a, float4 b) { return a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w; }
inline float3 cross(float3 a, float3 b) {
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
inline float length(float3 v) { return sqrt(dot(v, v)); }
inline float length(float2 v) { return sqrt(dot(v, v)); }
inline float3 normalize(float3 v) {
    float l = length(v);
    return l > 0 ? v / l : v;
}
inline float radians(float degrees) { return degrees * (kPi / 180.f); }
inline float degrees(float radians) { return radians * (180.f / kPi); }

struct Aabb {
    float3 lo, hi;
};

// Column-major, like the GPU.
struct float4x4 {
    float4 c[4] = {{1, 0, 0, 0}, {0, 1, 0, 0}, {0, 0, 1, 0}, {0, 0, 0, 1}};
};

inline float4 operator*(const float4x4& m, float4 v) {
    return m.c[0] * v.x + m.c[1] * v.y + m.c[2] * v.z + m.c[3] * v.w;
}
inline float4x4 operator*(const float4x4& a, const float4x4& b) {
    float4x4 r;
    for (int i = 0; i < 4; ++i) r.c[i] = a * b.c[i];
    return r;
}

float4x4 inverse(const float4x4& m);
inline float4x4 translation(float3 t) {
    float4x4 m;
    m.c[3] = float4(t, 1);
    return m;
}
inline float4x4 scaling(float3 s) {
    float4x4 m;
    m.c[0].x = s.x, m.c[1].y = s.y, m.c[2].z = s.z;
    return m;
}
inline float4x4 scaling(float s) {
    float4x4 m;
    m.c[0].x = m.c[1].y = m.c[2].z = s;
    return m;
}
inline float4x4 rotation(float3 axis, float angle) {
    float3 a = normalize(axis);
    float s = sin(angle), c = cos(angle), k = 1 - c;
    float4x4 m;
    m.c[0] = {c + a.x * a.x * k, a.y * a.x * k + a.z * s, a.z * a.x * k - a.y * s, 0};
    m.c[1] = {a.x * a.y * k - a.z * s, c + a.y * a.y * k, a.z * a.y * k + a.x * s, 0};
    m.c[2] = {a.x * a.z * k + a.y * s, a.y * a.z * k - a.x * s, c + a.z * a.z * k, 0};
    return m;
}

// Right-handed view matrix looking along `forward`.
inline float4x4 look_along(float3 eye, float3 forward, float3 up) {
    float3 f = normalize(forward), r = normalize(cross(f, up)), u = cross(r, f);
    float4x4 m;
    m.c[0] = {r.x, u.x, -f.x, 0};
    m.c[1] = {r.y, u.y, -f.y, 0};
    m.c[2] = {r.z, u.z, -f.z, 0};
    m.c[3] = {-dot(r, eye), -dot(u, eye), dot(f, eye), 1};
    return m;
}

// Perspective with depth 1 at the near plane falling to 0 at infinity, which keeps precision far away.
inline float4x4 perspective_reverse_z(float fov_y, float aspect, float near_plane) {
    float f = 1.f / tan(fov_y * 0.5f);
    float4x4 m;
    m.c[0] = {f / aspect, 0, 0, 0};
    m.c[1] = {0, f, 0, 0};
    m.c[2] = {0, 0, 0, -1};
    m.c[3] = {0, 0, near_plane, 0};
    return m;
}

// Depth 0 to 1 from near to far.
inline float4x4 orthographic(float half_width, float half_height, float near_plane, float far_plane) {
    float4x4 m;
    float d = 1.f / (near_plane - far_plane);
    m.c[0] = {1.f / half_width, 0, 0, 0};
    m.c[1] = {0, 1.f / half_height, 0, 0};
    m.c[2] = {0, 0, d, 0};
    m.c[3] = {0, 0, near_plane * d, 1};
    return m;
}

}  // namespace ph
