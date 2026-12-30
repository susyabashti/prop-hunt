#include "render/view.h"

#include <array>

#include "render/shading.h"

namespace ph {

float3 look_direction(const CameraPose& p) {
    return {-sin(p.yaw) * cos(p.pitch), sin(p.pitch), -cos(p.yaw) * cos(p.pitch)};
}
float4x4 seen_from(const CameraPose& p) { return rotation({0, 0, 1}, -p.roll) * look_along(p.position, look_direction(p), {0, 1, 0}); }

namespace {

// How much of the light from all around reaches a street or a deck, where houses hide part of the sky. The village's
// plaza gets this much.
constexpr float kOutOfDoors = 0.48f;

float4 row(const float4x4& m, int r) {
    return {(&m.c[0].x)[r], (&m.c[1].x)[r], (&m.c[2].x)[r], (&m.c[3].x)[r]};
}
float4 plane(float4 p) { return p / length(p.xyz()); }

// The places nearest to the camera: how far they are and which they are, the nearest first. One more than are used, so
// that the farthest can count for less, and nothing jumps when one takes the place of another. 1e9 metres for none.
template <size_t kUsed, class Place>
std::array<std::pair<float, uint32_t>, kUsed + 1> nearest_of(size_t count, float3 eye, Place place) {
    std::array<std::pair<float, uint32_t>, kUsed + 1> nearest;
    nearest.fill({1e9f, 0});
    for (uint32_t i = 0; i < count; ++i) {
        const std::pair<float, uint32_t> one = {length(place(i) - eye), i};
        if (one.first >= nearest.back().first) continue;
        nearest.back() = one;
        for (size_t n = nearest.size() - 1; n > 0 && nearest[n].first < nearest[n - 1].first; --n) std::swap(nearest[n], nearest[n - 1]);
    }
    return nearest;
}

// Lamp flames waver a little, each at its own time.
float flicker(float seconds, uint32_t lamp) {
    const float t = seconds * 7 + float(lamp) * 13.7f;
    return 1 + 0.09f * sin(t) + 0.06f * sin(t * 2.31f + 1.7f) + 0.04f * sin(t * 5.13f);
}

}  // namespace

uint32_t StillShadows::update(GpuFrame& f, uint32_t frame_number, uint32_t wrong, uint32_t missing) {
    uint32_t redraw = 0;
    int soonest = -1;
    float most_used = 0.5f;  // Below this there is no hurry.
    float3 ahead[PH_CASCADES] = {};  // How far each map may go on in the direction the view is moving, in its own units.
    for (int i = 0; i < PH_CASCADES; ++i) {
        const float4x4 &fresh = f.shadow_matrix[i], &kept = kept_[i];
        bool sun_moved = false;
        for (int c = 0; c < 3; ++c) sun_moved |= length(fresh.c[c].xyz() - kept.c[c].xyz()) > 1e-6f;
        const float radius = (&f.cascade_texel.x)[i] * float(points_) / 2;
        const float spare = radius - radius / (1 + kShadowMargin);
        const float3 metres(radius, radius, kShadowReach + radius);
        const float3 moved = (fresh.c[3] - kept.c[3]).xyz() * metres, step = have_ ? (fresh.c[3] - wanted_[i].c[3]).xyz() * metres : float3();
        const float used = max(abs(moved.x), max(abs(moved.y), abs(moved.z))) / spare;
        // What a map has left on the side that the view is moving away from is of no use, so only the other side counts.
        const auto going = [](float so_far, float now) { return so_far * now < 0 ? 0.f : abs(so_far); };
        const float leaving = max(going(moved.x, step.x), max(going(moved.y, step.y), going(moved.z, step.z))) / spare;
        // A map that is drawn while the view turns goes ahead of it, and lasts about twice as long. By whole texels, so
        // the shadows are the ones it would have had. A view that jumps is not going anywhere.
        const float fastest = max(abs(step.x), max(abs(step.y), abs(step.z)));
        if (fastest > 0 && fastest < 4 * spare) {
            const float3 lead = step * min(kLeadFrames, 0.9f * spare / fastest);
            const float texel = 2 / float(points_);
            ahead[i] = {std::round(lead.x / radius / texel) * texel, std::round(lead.y / radius / texel) * texel, lead.z / metres.z};
        }
        wanted_[i] = fresh;
        // While the time of day changes, every map goes out of date at once. The nearest is drawn in every frame, and the
        // others take turns: 1, 2, 1, 3. The sun gets less than a tenth of a degree further from one frame to the next.
        static constexpr int kTurns[] = {1, 2, 1, 3};
        const bool turn = i == 0 || kTurns[frame_number & 3] == i;
        if (!have_ || used > 0.95f || (sun_moved && turn)) redraw |= 1u << i;
        else if (leaving > most_used) most_used = leaving, soonest = i;
    }
    // Spread the work: when no map is due, correct a wrong one, nearest first, or draw the one that will be due first.
    // Taking over objects at rest only saves time later, so that happens at most once a second for each map.
    if (!redraw && wrong) redraw = wrong & -wrong;
    if (!redraw && soonest >= 0) redraw = 1u << soonest;
    for (int i = 0; i < PH_CASCADES && !redraw; ++i)
        if (missing >> i & 1 && frame_number - drawn_at_[i] > 120) redraw = 1u << i;
    for (int i = 0; i < PH_CASCADES; ++i) {
        if (redraw >> i & 1) {
            kept_[i] = f.shadow_matrix[i], drawn_at_[i] = frame_number;
            kept_[i].c[3] = kept_[i].c[3] + float4(ahead[i], 0);
        }
        f.shadow_matrix[i] = kept_[i];
    }
    have_ = true;
    return redraw;
}

void RestingShadows::watch(const Scene& scene) {
    things_.resize(scene.instances.size());
    missing_ = 0;
    for (size_t i = scene.still_count(); i < things_.size(); ++i) {
        const Instance& now = scene.instances[i];
        Thing& t = things_[i];
        // Measured from where it came to rest, so that something creeping along is noticed in the end.
        float moved = 0;
        for (int c = 0; c < 4; ++c) {
            const float4 d = now.transform.c[c] - t.transform.c[c];
            moved = max(moved, max(max(abs(d.x), abs(d.y)), abs(d.z)));
        }
        const bool changes_shape = scene.meshes[now.mesh].bend >= 0;
        if (moved > 1e-4f || now.mesh != t.mesh || now.shown != t.shown || changes_shape || now.in_hand) {
            wrong_ |= t.maps;
            t = {now.transform, now.mesh, 0, 0, now.shown};
        } else if (t.frames < kRestFrames) {
            ++t.frames;
        }
        if (t.shown && t.frames >= kRestFrames) missing_ |= ~t.maps & ((1u << PH_CASCADES) - 1);
    }
}

void RestingShadows::redrawn(int cascade) {
    for (Thing& t : things_)
        if (t.shown && t.frames >= kRestFrames) t.maps |= 1u << cascade;
    wrong_ &= ~(1u << cascade);
}

uint32_t lamps_reaching(const Scene& scene, const Instance& object) {
    // Measure to the object's box, not to a sphere around it, which for a long wall is mostly empty air.
    const Aabb& box = scene.meshes[object.mesh].bounds;
    const float4x4 to_object = inverse(object.transform);
    uint32_t bits = 0;
    for (size_t i = 0; i < scene.lights.size() && i < PH_MAX_LIGHTS; ++i) {
        const float4& lamp = scene.lights[i].position_radius;
        const float3 nearest = min(max((to_object * float4(lamp.xyz(), 1)).xyz(), box.lo), box.hi);
        if (length((object.transform * float4(nearest, 1)).xyz() - lamp.xyz()) < lamp.w) bits |= 1u << i;
    }
    return bits;
}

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

GpuFrame make_frame(const Scene& scene, const Look& look, const CameraPose& pose, float width, float height, float seconds,
                    uint32_t frame_number, const float4x4* previous, int shadow_points) {
    GpuFrame f = {};
    float aspect = width / height;
    auto top_to_bottom = [](float across) { return 2 * std::atan(tan(radians(across) * 0.5f) * 9.f / 16.f); };
    const float fov_y = top_to_bottom(pose.field_of_view);
    float3 forward = look_direction(pose);
    f.view = seen_from(pose);
    f.projection = perspective_reverse_z(fov_y, aspect, kNearPlane);
    f.view_projection = f.projection * f.view;
    f.inverse_view_projection = inverse(f.view_projection);
    // Things in the player's hands have their own field of view, so they are not stretched at the edges
    // of the screen. Depth 0.5 to 1 is theirs. The world only reaches that within 10 cm of the eye, so
    // a weapon never sinks into a wall.
    float4x4 nearer = perspective_reverse_z(top_to_bottom(pose.hand_field_of_view), aspect, kHandNearPlane * 0.5f);
    nearer.c[2].z = -0.5f;
    f.hand_view_projection = nearer * f.view;
    f.previous_view_projection = previous ? *previous : f.view_projection;

    // Each cascade covers a slice of the view with a sphere, so its size never changes as the camera
    // turns, and it moves in whole texels, so shadow edges do not shimmer.
    const float3 sun = sun_direction(look.sun_elevation, scene.sun_heading);
    const float ends[PH_CASCADES] = {5.f, 12.f, 24.f, 48.f};
    float start = kNearPlane;
    float ty = tan(fov_y * 0.5f), tx = ty * aspect;
    float k = tx * tx + ty * ty;
    float far_values[4], texels[4];
    for (int i = 0; i < PH_CASCADES; ++i) {
        float end = ends[i];
        float centre = min(end, 0.5f * (start + end) * (1 + k));
        float radius = sqrt((end - centre) * (end - centre) + end * end * k);
        radius = std::ceil(radius * (1 + kShadowMargin) * 16.f) / 16.f;
        float texel = 2 * radius / float(shadow_points);
        float3 middle = pose.position + forward * centre;
        float4x4 light = look_along(float3(0.f), -sun, {0, 1, 0});
        float4 m = light * float4(middle, 1);
        m.x = floor(m.x / texel) * texel;
        m.y = floor(m.y / texel) * texel;
        float4x4 snapped = light;
        snapped.c[3] = {-m.x, -m.y, -m.z - kShadowReach, 1};
        f.shadow_matrix[i] = orthographic(radius, radius, 0.f, kShadowReach + radius) * snapped;
        far_values[i] = end;
        texels[i] = texel;
        start = end;
    }
    f.cascade_far = {far_values[0], far_values[1], far_values[2], far_values[3]};
    f.cascade_texel = {texels[0], texels[1], texels[2], texels[3]};

    f.camera_near = float4(pose.position, kNearPlane);
    f.sun_direction = float4(sun, look.sun_softness);
    f.sun_colour = float4(look.sun_colour, look.lamp_strength);
    f.fill_zenith = float4(look.fill_zenith, 0);
    f.fill_middle = float4(look.fill_middle, 0);
    f.fill_horizon = float4(look.fill_horizon, 0);
    f.fill_ground = float4(look.fill_ground, 0);
    f.fill_glow = float4(look.fill_glow, 0);
    const float3 open = open_average(sun, look.fill_zenith, look.fill_middle, look.fill_horizon, look.fill_ground, look.fill_glow);
    f.open_average = float4(open, kOutOfDoors * luminance(open));
    const SkyColours sky = scene.sky.value_or(SkyColours{look.sky_top, look.sky_low, look.sky_haze});
    f.sky_top = float4(light_for_screen_colour(sky.top, look.exposure), 0);
    f.sky_low = float4(light_for_screen_colour(sky.low, look.exposure), 0);
    f.sky_haze = float4(light_for_screen_colour(sky.haze, look.exposure), 0);
    // 30 degrees up, behind whatever the camera faces and off to the right, as in the art book.
    const float3 back = normalize(float3(-sin(pose.yaw), 0, -cos(pose.yaw))), right(-back.z, 0, back.x);
    const float rim_up = radians(30), rim_side = radians(25);
    f.rim_direction = float4(back * (cos(rim_side) * cos(rim_up)) + right * (sin(rim_side) * cos(rim_up)) + float3(0, sin(rim_up), 0), 0);
    f.rim_colour = float4(look.rim_colour, 1);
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
    for (uint32_t i = 0; i < PH_MAX_LIGHTS; ++i)
        (&f.lamp_power[i / 4].x)[i % 4] = look.lamp_strength * mix(1.f, flicker(seconds, i), i < scene.lights.size() ? scene.lights[i].colour.w : 0.f);
    f.time_frame = {seconds, float(frame_number), float(scene.lights.size()), float(std::min<size_t>(scene.flashes.size(), PH_MAX_FLASHES))};
    for (size_t i = 0; i < scene.flashes.size() && i < PH_MAX_FLASHES; ++i) f.flashes[i] = scene.flashes[i];
    // Only the things nearest to the camera part the grass and move cloth.
    const auto parting = nearest_of<PH_MAX_PUSHES>(scene.pushes.size(), pose.position, [&](uint32_t i) { return scene.pushes[i].xyz(); });
    for (size_t i = 0; i < PH_MAX_PUSHES && parting[i].first < 1e9f; ++i) {
        f.pushes[i] = scene.pushes[parting[i].second];
        f.pushes[i].w *= saturate(parting.back().first - parting[i].first);
    }
    const auto brushing = nearest_of<PH_MAX_BRUSHES>(scene.brushes.size(), pose.position, [&](uint32_t i) { return scene.brushes[i].place.xyz(); });
    for (size_t i = 0; i < PH_MAX_BRUSHES && brushing[i].first < 1e9f; ++i) {
        const ClothBrush& b = scene.brushes[brushing[i].second];
        f.brushes[i * 2] = b.place;
        f.brushes[i * 2 + 1] = float4(b.push.xyz() * saturate(brushing.back().first - brushing[i].first), b.push.w);
    }
    const size_t waters = std::min<size_t>(scene.waters.size(), PH_MAX_WATERS);
    for (size_t i = 0; i < waters; ++i) f.waters[i * 2] = float4(scene.waters[i].lo, 0), f.waters[i * 2 + 1] = float4(scene.waters[i].hi, 0);
    f.waters[0].w = float(waters);
    return f;
}

}  // namespace ph
