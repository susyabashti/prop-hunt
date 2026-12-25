// Work done on whole images: occlusion, sunlit air, bloom and the final picture.
#include "common.h"

// --- Ambient occlusion, following the ground-truth method of Jimenez et al. 2016 ---
inline float3 view_position(float2 uv, float depth, constant GpuFrame& f) {
    float z = f.camera_near.w / max(depth, 1e-6f);
    float2 ndc = float2(uv.x, 1 - uv.y) * 2 - 1;
    return float3(ndc.x * z / f.projection[0][0], ndc.y * z / f.projection[1][1], -z);
}

kernel void occlusion(uint2 id [[thread_position_in_grid]], depth2d<float> depth [[texture(0)]], texture2d<float> normals [[texture(1)]],
                      texture2d<float, access::write> out [[texture(2)]], constant GpuFrame& f [[buffer(0)]]) {
    constexpr sampler s(filter::nearest, address::clamp_to_edge);
    float2 size = float2(out.get_width(), out.get_height());
    float2 uv = (float2(id) + 0.5f) / size;
    float d = depth.read(id);
    if (d <= 0) { out.write(float4(1, 1e4f, 0, 0), id); return; }
    float3 p = view_position(uv, d, f), v = normalize(-p);
    float3 n = octahedral_decode(normals.read(id).xy);
    float radius = f.post.z;
    float reach = min(radius * f.projection[1][1] * 0.5f * size.y / -p.z, 0.22f * size.y);
    float noise = screen_noise(float2(id)), jitter = fract(noise * 7.31f + 0.37f);
    const int slices = 2, steps = 4;
    float seen = 0;
    for (int i = 0; i < slices; ++i) {
        float angle = (float(i) + noise) * 3.14159265f / slices;
        float2 way = float2(cos(angle), sin(angle));
        float3 along = float3(way, 0);
        float3 axis = normalize(cross(along, v));
        float3 flat_dir = along - v * dot(along, v);
        float3 n_plane = n - axis * dot(n, axis);
        float n_length = length(n_plane);
        float gamma = sign(dot(flat_dir, n_plane)) * acos(clamp(dot(n_plane, v) / max(n_length, 1e-5f), -1.f, 1.f));
        float horizon[2] = {-1, -1};
        for (int side = 0; side < 2; ++side)
            for (int k = 0; k < steps; ++k) {
                float r = sq((float(k) + jitter) / steps) * reach + 1.2f;
                float2 at = uv + (side ? 1.f : -1.f) * float2(way.x, -way.y) * r / size;
                float3 q = view_position(at, depth.sample(s, at, level(0)), f) - p;
                float len = length(q);
                float fade = saturate(1 - sq(len / radius) * 0.9f);
                horizon[side] = max(horizon[side], mix(-1.f, dot(q / max(len, 1e-5f), v), fade));
            }
        float h0 = gamma + max(-acos(horizon[0]) - gamma, -1.5707963f);
        float h1 = gamma + min(acos(horizon[1]) - gamma, 1.5707963f);
        float sg = sin(gamma), cg = cos(gamma);
        seen += n_length * 0.25f * ((cg + 2 * h0 * sg - cos(2 * h0 - gamma)) + (cg + 2 * h1 * sg - cos(2 * h1 - gamma)));
    }
    out.write(float4(pow(saturate(seen / slices), f.post.w), -p.z, 0, 0), id);
}

kernel void occlusion_smooth(uint2 id [[thread_position_in_grid]], texture2d<float> in [[texture(0)]], texture2d<float, access::write> out [[texture(1)]]) {
    int2 edge = int2(in.get_width(), in.get_height()) - 1;
    float2 centre = in.read(id).xy;
    float sum = 0, weights = 0;
    for (int y = -2; y <= 2; ++y)
        for (int x = -2; x <= 2; ++x) {
            float2 c = in.read(uint2(clamp(int2(id) + int2(x, y), int2(0), edge))).xy;
            float w = exp(-abs(c.y - centre.y) / (centre.y * 0.012f)) * exp(-0.12f * float(x * x + y * y));
            sum += c.x * w;
            weights += w;
        }
    out.write(float4(sum / weights, centre.y, 0, 0), id);
}

// --- Sunlit air: a grid of cells fitted to the view. Each finds how much light it scatters ---
kernel void air_light(uint3 id [[thread_position_in_grid]], texture3d<float, access::write> out [[texture(0)]], texture3d<float> before [[texture(1)]],
                      depth2d_array<float> shadow [[texture(2)]], texture3d<float> red [[texture(3)]], texture3d<float> green [[texture(4)]],
                      texture3d<float> blue [[texture(5)]], constant GpuFrame& f [[buffer(0)]]) {
    float3 size = float3(out.get_width(), out.get_height(), out.get_depth());
    float shift = fract(screen_noise(float2(id.xy)) + f.time_frame.y * 0.61803399f);
    float3 cell = (float3(id) + float3(0.5f, 0.5f, shift)) / size;
    float distance = air_distance(cell.z, f);
    float2 ndc = float2(cell.x, 1 - cell.y) * 2 - 1;
    float4 q = f.inverse_view_projection * float4(ndc * distance, f.camera_near.w, distance);
    float3 p = q.xyz / q.w;
    float density = f.air.x * exp(-max(p.y, 0.f) * f.air.y);
    float g = f.air.z, c = dot(normalize(p - f.camera_near.xyz), f.sun_direction.xyz);
    float phase = (1 - g * g) / (4 * 3.14159265f * pow(1 + g * g - 2 * g * c, 1.5f));
    float3 light = f.sun_colour.xyz * phase * sun_visible_hard(p, distance, shadow, f);
    light += bounce_average({red, green, blue}, p, f) * 0.55f;
    float4 now = float4(light * density, density);

    // Blend with the last frame, looked up where this cell was then.
    float3 centre_cell = float3((float2(id.xy) + 0.5f) / size.xy, (float(id.z) + 0.5f) / size.z);
    float d2 = air_distance(centre_cell.z, f);
    float4 q2 = f.inverse_view_projection * float4((float2(centre_cell.x, 1 - centre_cell.y) * 2 - 1) * d2, f.camera_near.w, d2);
    float4 old = f.previous_view_projection * float4(q2.xyz / q2.w, 1);
    float3 at = float3(float2(old.x, -old.y) / old.w * 0.5f + 0.5f, air_slice(old.w, f));
    if (f.time_frame.y > 0 && old.w > 0 && all(at > 0) && all(at < 1)) {
        constexpr sampler s(filter::linear, address::clamp_to_edge);
        now = mix(before.sample(s, at, level(0)), now, 0.08f);
    }
    out.write(now, id);
}

// Adds the cells up from the camera outwards.
kernel void air_gather(uint2 id [[thread_position_in_grid]], texture3d<float> in [[texture(0)]], texture3d<float, access::write> out [[texture(1)]],
                       constant GpuFrame& f [[buffer(0)]]) {
    uint depth = in.get_depth();
    float3 light = 0;
    float clear = 1, last = 0;
    for (uint z = 0; z < depth; ++z) {
        float4 c = in.read(uint3(id, z));
        float next = air_distance(float(z + 1) / depth, f), kept = exp(-c.w * (next - last));
        light += clear * c.xyz * (1 - kept) / max(c.w, 1e-6f);
        clear *= kept;
        last = next;
        out.write(float4(light, clear), uint3(id, z));
    }
}

// --- Bloom ---
kernel void bloom_shrink(uint2 id [[thread_position_in_grid]], texture2d<float> in [[texture(0)]], texture2d<float, access::write> out [[texture(1)]],
                         constant uint& first [[buffer(0)]]) {
    constexpr sampler s(filter::linear, address::clamp_to_edge);
    float2 t = 1 / float2(in.get_width(), in.get_height()), uv = (float2(id) + 0.5f) / float2(out.get_width(), out.get_height());
    float3 sum = 0;
    float weights = 0;
    const float2 spots[5] = {{0, 0}, {-1, -1}, {1, -1}, {-1, 1}, {1, 1}};
    for (int i = 0; i < 5; ++i) {
        float3 c = in.sample(s, uv + spots[i] * t).xyz;
        float w = i == 0 ? 0.5f : 0.125f;
        if (first) w /= 1 + luminance(c) * 0.25f;  // One very bright pixel should not flash a whole area.
        sum += c * w;
        weights += w;
    }
    out.write(float4(sum / weights, 1), id);
}
kernel void bloom_grow(uint2 id [[thread_position_in_grid]], texture2d<float> small [[texture(0)]], texture2d<float, access::read_write> large [[texture(1)]]) {
    constexpr sampler s(filter::linear, address::clamp_to_edge);
    float2 t = 1 / float2(small.get_width(), small.get_height()), uv = (float2(id) + 0.5f) / float2(large.get_width(), large.get_height());
    float3 c = small.sample(s, uv).xyz * 4;
    c += (small.sample(s, uv + float2(t.x, 0)).xyz + small.sample(s, uv - float2(t.x, 0)).xyz + small.sample(s, uv + float2(0, t.y)).xyz + small.sample(s, uv - float2(0, t.y)).xyz) * 2;
    c += small.sample(s, uv + t).xyz + small.sample(s, uv - t).xyz + small.sample(s, uv + float2(t.x, -t.y)).xyz + small.sample(s, uv + float2(-t.x, t.y)).xyz;
    large.write(float4(mix(large.read(id).xyz, c / 16, 0.62f), 1), id);
}

// --- Final picture ---
struct FinalVertex {
    float4 position [[position]];
    float2 uv;
};
vertex FinalVertex final_vertex(uint vid [[vertex_id]]) {
    float2 p = float2((vid << 1) & 2, vid & 2);
    return {float4(p * 2 - 1, 0, 1), float2(p.x, 1 - p.y)};
}
fragment float4 final_fragment(FinalVertex in [[stage_in]], texture2d<float> scene [[texture(0)]], texture2d<float> bloom [[texture(1)]],
                               constant GpuFrame& f [[buffer(0)]]) {
    constexpr sampler s(filter::linear, address::clamp_to_edge);
    float3 c = mix(scene.sample(s, in.uv).xyz, bloom.sample(s, in.uv).xyz, f.post.y);
    c = aces_filmic(c * f.post.x);
    c = select(1.055f * pow(c, 1 / 2.4f) - 0.055f, c * 12.92f, c <= 0.0031308f);
    return float4(c + (screen_noise(in.position.xy) - 0.5f) / 1023.f, 1);
}

// --- A finished picture instead of the world ---
// `part` is the piece of it to show: left, top, right and bottom, 0 to 1. This copy is only for panels to blur.
kernel void picture_behind(uint2 id [[thread_position_in_grid]], texture2d<float> picture [[texture(0)]], texture2d<float, access::write> out [[texture(1)]],
                           constant float4& part [[buffer(0)]]) {
    constexpr sampler s(filter::linear, address::clamp_to_edge);
    float2 uv = (float2(id) + 0.5f) / float2(out.get_width(), out.get_height());
    out.write(picture.sample(s, mix(part.xy, part.zw, uv)), id);
}
fragment float4 picture_fragment(FinalVertex in [[stage_in]], texture2d<float> picture [[texture(0)]], constant float4& part [[buffer(0)]]) {
    constexpr sampler s(filter::linear, mip_filter::linear, address::clamp_to_edge);
    return float4(picture.sample(s, mix(part.xy, part.zw, in.uv)).xyz + (screen_noise(in.position.xy) - 0.5f) / 1023.f, 1);
}
