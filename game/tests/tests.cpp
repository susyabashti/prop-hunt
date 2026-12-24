// Checks on the shared code. Run with: ctest --test-dir build
#include <cstdio>
#include <vector>

#include "render/shading.h"
#include "render/view.h"
#include "scene/greybox.h"
#include "sim/player.h"

using namespace ph;

static int failures = 0;
#define CHECK(condition, ...)                                     \
    do {                                                          \
        if (!(condition)) {                                       \
            ++failures;                                           \
            printf("FAILED %s:%d: %s: ", __FILE__, __LINE__, #condition); \
            printf(__VA_ARGS__);                                  \
            printf("\n");                                         \
        }                                                         \
    } while (0)

static Surface plain(float roughness, float metallic) {
    Surface s = {};
    s.normal = {0, 1, 0};
    s.tangent = {1, 0, 0};
    s.view = normalize({0.4f, 1, 0});
    s.diffuse = float3(1.f - metallic);
    s.f0 = float3(metallic > 0 ? 1.f : 0.04f);
    s.roughness = roughness;
    s.coat_roughness = 0.1f;
    s.sheen_roughness = 0.5f;
    return s;
}

// Adds up the light leaving a surface that is lit equally from every direction. More than went in
// means the material would glow by itself.
static float returned_light(Surface s) {
    double sum = 0;
    const int rings = 400, around = 800;
    for (int i = 0; i < rings; ++i)
        for (int j = 0; j < around; ++j) {
            float y = (i + 0.5f) / rings, a = 2 * kPi * (j + 0.5f) / around, r = sqrt(1 - y * y);
            sum += shade_light(s, {r * cos(a), y, r * sin(a)}, float3(1.f), 1).y;
        }
    return float(sum * 2 * kPi / (rings * around));
}

static void materials_do_not_create_light() {
    for (float roughness : {0.2f, 0.4f, 0.6f, 0.9f}) {
        for (float metallic : {0.f, 1.f}) {
            float e = returned_light(plain(roughness, metallic));
            CHECK(e > 0.4f && e < 1.06f, "roughness %.1f metal %.0f returned %.3f", roughness, metallic, e);
        }
        Surface glazed = plain(roughness, 0);
        glazed.coat = 1;
        float e = returned_light(glazed);
        CHECK(e < 1.06f, "glaze over roughness %.1f returned %.3f", roughness, e);
        Surface cloth = plain(roughness, 0);
        cloth.sheen = float3(0.5f);
        e = returned_light(cloth);
        CHECK(e < 1.2f, "cloth over roughness %.1f returned %.3f", roughness, e);
        Surface skin = plain(roughness, 0);
        skin.subsurface = {1.f, 0.32f, 0.18f};
        skin.subsurface_strength = 0.8f;
        e = returned_light(skin);
        CHECK(e < 1.2f, "skin over roughness %.1f returned %.3f", roughness, e);
    }
}

static void tone_curve_is_well_behaved() {
    float last = -1;
    for (float x = 0; x < 60; x += 0.05f) {
        float y = aces_filmic(float3(x)).y;
        CHECK(y >= last - 1e-5f && y >= 0 && y <= 1, "at %.2f got %.4f after %.4f", x, y, last);
        last = y;
    }
}

static void matrices_agree() {
    float4x4 m = translation({1, 2, 3}) * rotation({0.3f, 1, 0.2f}, 0.7f) * scaling(1.4f);
    float4 p = inverse(m) * (m * float4(0.5f, -2, 4, 1));
    CHECK(length(p.xyz() - float3(0.5f, -2, 4)) < 1e-4f, "%f %f %f", p.x, p.y, p.z);
    float4x4 proj = perspective_reverse_z(1, 1.6f, 0.05f);
    float4 near_point = proj * float4(0, 0, -0.05f, 1), far_point = proj * float4(0, 0, -1e6f, 1);
    CHECK(abs(near_point.z / near_point.w - 1) < 1e-4f, "near depth %f", near_point.z / near_point.w);
    CHECK(far_point.z / far_point.w < 1e-4f, "far depth %f", far_point.z / far_point.w);
}

static void scene_is_sound() {
    Scene s = make_greybox(GreyboxLoad::kNormal);
    for (const Mesh& m : s.meshes) {
        size_t wrong = 0, counted = 0;
        for (uint32_t i = 0; i < m.gpu.index_count; i += 3) {
            float3 p[3], n(0.f);
            for (int k = 0; k < 3; ++k) {
                uint32_t index = s.indices[m.gpu.first_index + i + uint32_t(k)];
                CHECK(index < m.gpu.vertex_count, "index %u of %u", index, m.gpu.vertex_count);
                const GpuVertex& v = s.vertices[m.gpu.base_vertex + index];
                p[k] = {v.px, v.py, v.pz};
                n += float3(v.nx, v.ny, v.nz);
            }
            float3 face = cross(p[1] - p[0], p[2] - p[0]);
            if (length(face) < 1e-9f) continue;
            ++counted;
            if (dot(face, n) < 0) ++wrong;
        }
        CHECK(wrong == 0, "%zu of %zu triangles face the wrong way in mesh %zu", wrong, counted, size_t(&m - s.meshes.data()));
    }
    for (const Instance& i : s.instances) CHECK(i.mesh < s.meshes.size() && i.material < s.materials.size(), "bad instance");
    CHECK(s.lights.size() <= PH_MAX_LIGHTS, "%zu lamps", s.lights.size());
    Scene again = make_greybox(GreyboxLoad::kNormal);
    CHECK(again.instances.size() == s.instances.size() && length(again.instances[40].transform.c[3].xyz() - s.instances[40].transform.c[3].xyz()) == 0, "scene differs between runs");
}

static PlayerState play(float frame_seconds, float total, PlayerInput input, PlayerState start, const std::vector<Aabb>& solids) {
    PlayerClock clock(start);
    int frames = int(std::round(total / frame_seconds));
    for (int i = 0; i < frames; ++i) clock.advance(frame_seconds, input, solids);
    return clock.state();
}

static void walking_is_the_same_at_any_frame_rate() {
    PlayerState start;
    start.grounded = true;
    PlayerInput input;
    input.move = {0.3f, 1};
    float3 slow = play(1 / 30.f, 2, input, start, {}).position, fast = play(1 / 240.f, 2, input, start, {}).position;
    CHECK(length(slow - fast) < 0.12f, "30 fps and 240 fps ended %.3f m apart", length(slow - fast));  // At most one step apart.
}

static void walls_stop_players() {
    std::vector<Aabb> solids = {{{-5, 0, -4}, {5, 3, -3.8f}}, {{-5, 0, -2}, {5, 0.25f, -1.6f}}};
    PlayerState start;
    start.grounded = true;
    PlayerInput input;
    input.move = {0, 1};
    input.sprint = true;
    PlayerState end = play(kStepSeconds, 3, input, start, solids);
    CHECK(end.position.z > -3.8f && end.position.z < -3.4f, "stopped at z %.3f, so the low step or the wall failed", end.position.z);
    CHECK(end.position.y == 0 && end.grounded, "ended at height %.3f", end.position.y);
    input = {};
    input.jump = true;
    PlayerState up = step_player(start, input, {});
    float top = 0;
    for (int i = 0; i < 120; ++i) {
        top = max(top, up.position.y);
        up = step_player(up, {}, {});
    }
    CHECK(top > 0.7f && top < 1.3f && up.grounded, "jump reached %.2f m", top);
}

static void view_skips_what_it_cannot_see() {
    Scene s = make_greybox(GreyboxLoad::kNormal);
    CameraPose pose;
    pose.position = {0, 1.6f, 0};
    GpuFrame f = make_frame(s, pose, 1600, 1000, 0, 0, nullptr);
    Culler c = Culler::for_camera(f.view_projection);
    CHECK(c.sees({0, 1.6f, -5}, 0.1f), "missed something straight ahead");
    CHECK(!c.sees({0, 1.6f, 5}, 0.1f), "kept something behind the camera");
    CHECK(!c.sees({30, 1.6f, -5}, 0.1f), "kept something far to the side");
    float4 ahead = f.shadow_matrix[0] * float4(0, 1.6f, -2, 1);
    CHECK(abs(ahead.x) < 1 && abs(ahead.y) < 1 && ahead.z > 0 && ahead.z < 1, "near point is outside the first shadow");
}

int main() {
    materials_do_not_create_light();
    tone_curve_is_well_behaved();
    matrices_agree();
    scene_is_sound();
    walking_is_the_same_at_any_frame_rate();
    walls_stop_players();
    view_skips_what_it_cannot_see();
    if (failures) printf("%d checks failed\n", failures);
    else printf("All checks passed\n");
    return failures ? 1 : 0;
}
