#include "core/math.h"

#include <limits>

namespace ph {

// --- The same on every machine: only +, -, *, / and square roots, which round the same way everywhere ---

namespace {

constexpr double kHalfTurn = 1.5707963267948966;

struct SinCos {
    double s, c;
};
SinCos sin_cos(double v) {
    const double quarter = std::floor(v / kHalfTurn + 0.5), r = v - quarter * kHalfTurn, q = r * r;
    const double s = r * (1 + q * (-1.0 / 6 + q * (1.0 / 120 + q * (-1.0 / 5040 + q * (1.0 / 362880 + q * (-1.0 / 39916800 + q / 6227020800.0))))));
    const double c = 1 + q * (-1.0 / 2 + q * (1.0 / 24 + q * (-1.0 / 720 + q * (1.0 / 40320 + q * (-1.0 / 3628800 + q * (1.0 / 479001600 - q / 87178291200.0))))));
    switch (int64_t(quarter) & 3) {
        case 0: return {s, c};
        case 1: return {c, -s};
        case 2: return {-s, -c};
        default: return {-c, s};
    }
}

double arc(double y, double x) {
    const double across = std::fabs(x), up = std::fabs(y);
    if (across == 0 && up == 0) return x < 0 ? (y < 0 ? -2 * kHalfTurn : 2 * kHalfTurn) : 0;
    // The angle within the first eighth of a turn, made smaller still so that the series is short.
    double t = up < across ? up / across : across / up, a = 0;
    if (t > 0.41421356237309503) t = (t - 1) / (t + 1), a = kHalfTurn / 2;
    const double q = t * t;
    double sum = 0;
    for (int n = 27; n >= 1; n -= 2) sum = 1.0 / n - q * sum;
    a += t * sum;
    if (up >= across) a = kHalfTurn - a;
    if (x < 0) a = 2 * kHalfTurn - a;
    return y < 0 ? -a : a;
}

}  // namespace

float sin(float v) { return float(sin_cos(double(v)).s); }
float cos(float v) { return float(sin_cos(double(v)).c); }
float tan(float v) {
    const SinCos both = sin_cos(double(v));
    return float(both.s / both.c);
}
float asin(float v) { return float(arc(double(v), std::sqrt(std::max(0.0, 1 - double(v) * double(v))))); }
float acos(float v) { return float(arc(std::sqrt(std::max(0.0, 1 - double(v) * double(v))), double(v))); }
float atan2(float y, float x) { return float(arc(double(y), double(x))); }
float exp(float v) {
    if (v > 88.7f) return std::numeric_limits<float>::infinity();
    if (v < -104) return 0;
    constexpr double kLog2 = 0.6931471805599453;
    const double whole = std::floor(double(v) / kLog2 + 0.5), r = double(v) - whole * kLog2;
    double sum = 1;
    for (int n = 12; n >= 1; --n) sum = 1 + r / n * sum;
    return float(std::ldexp(sum, int(whole)));
}

float4x4 inverse(const float4x4& mat) {
    float m[4][8] = {};
    for (int r = 0; r < 4; ++r) {
        for (int c = 0; c < 4; ++c) m[r][c] = (&mat.c[c].x)[r];
        m[r][4 + r] = 1;
    }
    for (int i = 0; i < 4; ++i) {
        int pivot = i;
        for (int r = i + 1; r < 4; ++r)
            if (std::fabs(m[r][i]) > std::fabs(m[pivot][i])) pivot = r;
        for (int c = 0; c < 8; ++c) std::swap(m[i][c], m[pivot][c]);
        float d = 1.f / m[i][i];
        for (int c = 0; c < 8; ++c) m[i][c] *= d;
        for (int r = 0; r < 4; ++r) {
            if (r == i) continue;
            float f = m[r][i];
            for (int c = 0; c < 8; ++c) m[r][c] -= f * m[i][c];
        }
    }
    float4x4 out;
    for (int r = 0; r < 4; ++r)
        for (int c = 0; c < 4; ++c) (&out.c[c].x)[r] = m[r][4 + c];
    return out;
}

}  // namespace ph
