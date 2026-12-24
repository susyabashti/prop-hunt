// Works out the shape of everything that bends, such as Hunters and gloved hands, once a frame.
// Shadows, depth and the main pass then all read the result.
#include "common.h"

kernel void bend(uint i [[thread_position_in_grid]], const device GpuVertex* rest [[buffer(0)]], const device GpuInfluence* influences [[buffer(1)]],
                 const device GpuMorph* morphs [[buffer(2)]], const device float4x4* bones [[buffer(3)]], constant GpuBend& b [[buffer(4)]],
                 device GpuVertex* out [[buffer(5)]]) {
    GpuVertex v = rest[b.first_vertex + i];
    float3 p = float3(v.px, v.py, v.pz), n = unpack_direction(v.normal), t = unpack_direction(v.tangent);
    for (uint k = 0; k < b.expressions; ++k) {
        const device GpuMorph& m = morphs[b.first_morph + b.which[k] * b.vertex_count + i];
        const float amount = b.amount[k] / 32767;
        p += float3(m.mx, m.my, m.mz) * (amount * b.morph_size.x);
        n += float3(m.nx, m.ny, m.nz) * (amount * b.morph_size.y);
    }
    if (b.first_influence != PH_NOTHING) {
        const GpuInfluence f = influences[b.first_influence + i];
        const float4 weight = unpack_unorm4x8_to_float(f.weights);
        float4x4 bone = bones[b.first_bone + (f.bones & 255)] * weight.x;
        for (uint k = 1; k < 4; ++k)
            if (weight[k] > 0) bone += bones[b.first_bone + (f.bones >> (8 * k) & 255)] * weight[k];
        p = (bone * float4(p, 1)).xyz;
        n = (bone * float4(n, 0)).xyz;
        t = (bone * float4(t, 0)).xyz;
    }
    v.px = p.x, v.py = p.y, v.pz = p.z;
    v.normal = pack_direction(normalize(n));
    v.tangent = pack_tangent(normalize(t), v.tangent & 1);
    out[b.first_out + i] = v;
}
