#include "core/math.h"

namespace ph {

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
