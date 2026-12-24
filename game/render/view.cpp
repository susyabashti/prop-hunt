#include "render/view.h"

namespace ph {

float3 look_direction(const CameraPose& p) {
    return {-sin(p.yaw) * cos(p.pitch), sin(p.pitch), -cos(p.yaw) * cos(p.pitch)};
}

namespace {

float4 row(const float4x4& m, int r) {
    return {(&m.c[0].x)[r], (&m.c[1].x)[r], (&m.c[2].x)[r], (&m.c[3].x)[r]};
}
float4 plane(float4 p) { return p / length(p.xyz()); }

}  // namespace

Culler Culler::for_camera(const float4x4& vp) {
    Culler c;
    float4 x = row(vp, 0), y = row(vp, 1), w = row(vp, 3);
    c.planes[0] = plane(w + x);
    c.planes[1] = plane(w - x);
    c.planes[2] = plane(w + y);
    c.planes[3] = plane(w - y);
    c.planes[4] = plane(w);
    c.count = 5;
    return c;
}

Culler Culler::for_shadow(const float4x4& m) {
    Culler c;
    float4 x = row(m, 0), y = row(m, 1), z = row(m, 2), w = row(m, 3);
    c.planes[0] = plane(w + x);
    c.planes[1] = plane(w - x);
    c.planes[2] = plane(w + y);
    c.planes[3] = plane(w - y);
    c.planes[4] = plane(w - z);  // Not beyond the far end. Things nearer the sun still cast shadows.
    c.count = 5;
    return c;
}

GpuFrame make_frame(const Scene& scene, const CameraPose& pose, float width, float height, float seconds,
                    uint32_t frame_number, const float4x4* previous) {
    const Look& look = scene.look;
    GpuFrame f = {};
    float aspect = width / height;
    float fov_y = 2 * std::atan(tan(radians(look.field_of_view) * 0.5f) * 9.f / 16.f);
    float3 forward = look_direction(pose);
    f.view = look_along(pose.position, forward, {0, 1, 0});
    f.projection = perspective_reverse_z(fov_y, aspect, kNearPlane);
    f.view_projection = f.projection * f.view;
    f.inverse_view_projection = inverse(f.view_projection);
    f.previous_view_projection = previous ? *previous : f.view_projection;

    // Each cascade covers a slice of the view with a sphere, so its size never changes as the camera
    // turns, and it moves in whole texels, so shadow edges do not shimmer.
    const float3 sun = look.sun_direction();
    const float ends[PH_CASCADES] = {5.f, 12.f, 24.f, 48.f};
    float start = kNearPlane;
    float ty = tan(fov_y * 0.5f), tx = ty * aspect;
    float k = tx * tx + ty * ty;
    float far_values[4], texels[4];
    for (int i = 0; i < PH_CASCADES; ++i) {
        float end = ends[i];
        float centre = min(end, 0.5f * (start + end) * (1 + k));
        float radius = sqrt((end - centre) * (end - centre) + end * end * k);
        radius = std::ceil(radius * 16.f) / 16.f;
        float texel = 2 * radius / kShadowSize;
        float3 middle = pose.position + forward * centre;
        float4x4 light = look_along(float3(0.f), -sun, {0, 1, 0});
        float4 m = light * float4(middle, 1);
        m.x = floor(m.x / texel) * texel;
        m.y = floor(m.y / texel) * texel;
        const float back = 40.f;
        float4x4 snapped = light;
        snapped.c[3] = {-m.x, -m.y, -m.z - back, 1};
        f.shadow_matrix[i] = orthographic(radius, radius, 0.f, back + radius) * snapped;
        far_values[i] = end;
        texels[i] = texel;
        start = end;
    }
    f.cascade_far = {far_values[0], far_values[1], far_values[2], far_values[3]};
    f.cascade_texel = {texels[0], texels[1], texels[2], texels[3]};

    f.camera_near = float4(pose.position, kNearPlane);
    f.sun_direction = float4(sun, look.sun_softness);
    f.sun_colour = float4(look.sun_colour, 0);
    f.sky_zenith = float4(look.sky_zenith, 0);
    f.sky_horizon = float4(look.sky_horizon, 0);
    f.ground_colour = float4(look.ground_colour, 0);
    float3 extent = scene.bounds.hi - scene.bounds.lo;
    f.gi_origin_spacing = float4(scene.bounds.lo, scene.light_spacing);
    f.gi_size = {floor(extent.x / scene.light_spacing) + 1, floor(extent.y / scene.light_spacing) + 1,
                 floor(extent.z / scene.light_spacing) + 1, 0};
    f.reflection_centre = float4(scene.reflection_centre, 1);
    f.reflection_min = float4(scene.reflection_box.lo, 0);
    f.reflection_max = float4(scene.reflection_box.hi, 0);
    f.screen = {width, height, 1 / width, 1 / height};
    f.air = {look.air_density, look.air_height_falloff, look.air_forward_scatter, look.air_distance};
    f.post = {look.exposure, look.bloom, look.occlusion_radius, look.occlusion_strength};
    f.time_frame = {seconds, float(frame_number), float(scene.lights.size()), 0};
    return f;
}

}  // namespace ph
