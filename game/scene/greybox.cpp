#include "scene/greybox.h"

#include "scene/mesh_builder.h"

namespace ph {
namespace {

// Repeatable random numbers, so the scene is identical on every run and every platform.
struct Random {
    uint32_t state = 0x9E3779B9u;
    float next() {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        return float(state >> 8) / 16777216.f;
    }
    float range(float a, float b) { return a + (b - a) * next(); }
};

struct MaterialSpec {
    float3 base;
    float roughness = 0.6f;
    float metallic = 0;
    float coat = 0, coat_roughness = 0.08f;
    float anisotropy = 0;
    float3 sheen;
    float3 subsurface;
    float subsurface_strength = 0;
    float3 emissive;
    float alpha = 1;
    float3 second;
    float wetness = 0;
    int pattern = PH_PATTERN_NONE;
    float pattern_scale = 1, pattern_strength = 1;
};

float srgb(int v) {
    float c = float(v) / 255.f;
    return c <= 0.04045f ? c / 12.92f : pow((c + 0.055f) / 1.055f, 2.4f);
}
float3 hex(uint32_t c) { return {srgb((c >> 16) & 255), srgb((c >> 8) & 255), srgb(c & 255)}; }

class Builder {
public:
    Builder(Scene& scene, int detail) : scene(scene), mesh(scene, detail) {}

    uint32_t material(const MaterialSpec& m) {
        GpuMaterial g;
        g.base_metallic = float4(m.base, m.metallic);
        g.rough_coat = {m.roughness, m.coat, m.coat_roughness, m.anisotropy};
        g.sheen = float4(m.sheen, 0.5f);
        g.subsurface = float4(m.subsurface, m.subsurface_strength);
        g.emissive_alpha = float4(m.emissive, m.alpha);
        g.second_wet = float4(m.second, m.wetness);
        g.pattern = {float(m.pattern), m.pattern_scale, m.pattern_strength, 0};
        scene.materials.push_back(g);
        return uint32_t(scene.materials.size() - 1);
    }

    size_t put(uint32_t mesh_id, uint32_t mat, const float4x4& transform, bool solid = false, bool moves = false) {
        Instance i;
        i.transform = transform;
        i.mesh = mesh_id;
        i.material = mat;
        i.moves = moves;
        i.transparent = scene.materials[mat].emissive_alpha.w < 1.f;
        (moves ? moving : scene.instances).push_back(i);
        if (solid) {
            const Aabb& b = scene.meshes[mesh_id].bounds;
            Aabb world = {float3(1e9f), float3(-1e9f)};
            for (int c = 0; c < 8; ++c) {
                float3 p((c & 1) ? b.hi.x : b.lo.x, (c & 2) ? b.hi.y : b.lo.y, (c & 4) ? b.hi.z : b.lo.z);
                float3 w = (transform * float4(p, 1)).xyz();
                world.lo = min(world.lo, w);
                world.hi = max(world.hi, w);
            }
            scene.solids.push_back(world);
        }
        return (moves ? moving : scene.instances).size() - 1;
    }
    size_t put(uint32_t mesh_id, uint32_t mat, float3 at, float yaw = 0, float scale = 1, bool solid = false) {
        return put(mesh_id, mat, translation(at) * rotation({0, 1, 0}, radians(yaw)) * scaling(scale), solid);
    }
    void lamp(float3 at, float radius, float3 colour) {
        if (scene.lights.size() < PH_MAX_LIGHTS)
            scene.lights.push_back({float4(at, radius), float4(colour, 0)});
    }

    Scene& scene;
    MeshBuilder mesh;
    std::vector<Instance> moving;
    Random random;
};

}  // namespace

Scene make_greybox(GreyboxLoad load) {
    const bool heavy = load == GreyboxLoad::kFinalArtBudget;
    Scene scene;
    scene.separate_draws = heavy;
    Builder b(scene, heavy ? 3 : 1);

    // --- Materials: one for each family in section 2 of the spec ---
    MaterialSpec s;
    auto stone = [&](uint32_t colour, float wet) {
        MaterialSpec m;
        m.base = hex(colour);
        m.roughness = 0.78f;
        m.pattern = PH_PATTERN_STONE;
        m.pattern_scale = 9;
        m.wetness = wet;
        return b.material(m);
    };
    const uint32_t paving[3] = {stone(0xA79C8E, 0), stone(0x978D82, 0), stone(0xB3A697, 0)};
    const uint32_t wet_paving = stone(0x8D857C, 0.9f);
    const uint32_t grout = stone(0x5E564E, 0);
    const uint32_t trim = stone(0xC9BBA6, 0);
    auto plaster = [&](uint32_t colour) {
        MaterialSpec m;
        m.base = hex(colour);
        m.roughness = 0.88f;
        m.pattern = PH_PATTERN_STONE;
        m.pattern_scale = 3;
        m.pattern_strength = 0.35f;
        return b.material(m);
    };
    const uint32_t plaster_cream = plaster(0xE6D3B3), plaster_peach = plaster(0xDDB08C), plaster_white = plaster(0xE4DDD0);
    s = {};
    s.base = hex(0xB9623C);
    s.roughness = 0.72f;
    s.pattern = PH_PATTERN_STONE;
    s.pattern_scale = 6;
    const uint32_t terracotta = b.material(s);
    auto wood = [&](uint32_t colour, uint32_t dark, float rough) {
        MaterialSpec m;
        m.base = hex(colour);
        m.second = hex(dark);
        m.roughness = rough;
        m.pattern = PH_PATTERN_WOOD;
        m.pattern_scale = 7;
        return b.material(m);
    };
    const uint32_t oak = wood(0xA9713F, 0x6A4022, 0.55f), pale_wood = wood(0xC79A66, 0x8E6439, 0.7f);
    const uint32_t teal_paint = wood(0x3E7F7C, 0x265452, 0.5f);
    s = {};
    s.base = hex(0xC9302C);
    s.second = hex(0xF1E6D2);
    s.roughness = 0.85f;
    s.sheen = float3(0.10f);
    s.pattern = PH_PATTERN_STRIPES;
    s.pattern_scale = 3.2f;
    const uint32_t awning_red = b.material(s);
    s = {};
    s.base = hex(0xC6281F);
    s.roughness = 0.9f;
    s.sheen = {0.25f, 0.10f, 0.08f};
    const uint32_t red_cloth = b.material(s);
    s = {};
    s.base = {0.91f, 0.66f, 0.30f};
    s.metallic = 1;
    s.roughness = 0.30f;
    s.anisotropy = 0.6f;
    const uint32_t brass = b.material(s);
    s = {};
    s.base = {0.25f, 0.24f, 0.24f};
    s.metallic = 1;
    s.roughness = 0.5f;
    const uint32_t iron = b.material(s);
    s = {};
    s.base = hex(0x2C6EA6);
    s.roughness = 0.5f;
    s.coat = 1;
    const uint32_t glaze = b.material(s);
    s = {};
    s.base = {0.02f, 0.05f, 0.03f};
    s.roughness = 0.06f;
    s.alpha = 0.35f;
    const uint32_t glass = b.material(s);
    s = {};
    s.base = hex(0xE0A07A);
    s.roughness = 0.48f;
    s.subsurface = {1.0f, 0.32f, 0.18f};
    s.subsurface_strength = 0.8f;
    const uint32_t skin = b.material(s);
    s = {};
    s.base = hex(0x6B2F86);
    s.roughness = 0.9f;
    s.sheen = {0.55f, 0.35f, 0.70f};
    const uint32_t velvet = b.material(s);
    s = {};
    s.base = hex(0x7A4526);
    s.roughness = 0.46f;
    s.pattern = PH_PATTERN_STONE;
    s.pattern_scale = 26;
    s.pattern_strength = 0.4f;
    const uint32_t leather = b.material(s);
    s = {};
    s.base = {0.035f, 0.075f, 0.085f};
    s.roughness = 0.05f;
    s.pattern = PH_PATTERN_WATER;
    const uint32_t water = b.material(s);
    s = {};
    s.base = float3(0.8f, 0.6f, 0.3f);
    s.emissive = float3(1.0f, 0.52f, 0.16f) * 14.f;
    const uint32_t glow = b.material(s);
    s = {};
    s.base = hex(0x1B2730);
    s.roughness = 0.12f;
    const uint32_t window_glass = b.material(s);
    s = {};
    s.base = hex(0xE9BE4E);
    s.roughness = 0.5f;
    s.subsurface = {0.9f, 0.6f, 0.2f};
    s.subsurface_strength = 0.35f;
    const uint32_t cheese = b.material(s);
    s = {};
    s.base = hex(0xD9B35C);
    s.roughness = 0.95f;
    s.sheen = float3(0.18f);
    s.pattern = PH_PATTERN_WOOD;
    s.second = hex(0xA67C33);
    s.pattern_scale = 22;
    const uint32_t hay = b.material(s);
    s = {};
    s.base = hex(0x8E9BA8);
    s.roughness = 0.6f;
    s.pattern = PH_PATTERN_GRID;
    const uint32_t uniform_a = b.material(s);

    // --- Shapes ---
    const uint32_t tile = b.mesh.rounded_box({0.985f, 0.24f, 0.985f}, 0.035f, 2);
    const uint32_t barrel = b.mesh.turned({{0, 0, 0}, {0.30f, 0, 0.03f}, {0.40f, 0.5f, 0.45f}, {0.30f, 1.0f, 0.03f}, {0.27f, 1.0f, 0.01f}, {0.265f, 0.965f, 0.01f}, {0, 0.965f, 0}}, 36);
    const uint32_t hoop = b.mesh.turned({{0.345f, 0, 0.004f}, {0.372f, 0, 0.012f}, {0.376f, 0.065f, 0.012f}, {0.345f, 0.065f, 0.004f}}, 36);
    const uint32_t crate = b.mesh.rounded_box({0.72f, 0.6f, 0.72f}, 0.035f);
    const uint32_t batten = b.mesh.rounded_box({0.76f, 0.1f, 0.05f}, 0.018f);
    const uint32_t amphora = b.mesh.turned({{0, 0, 0}, {0.13f, 0, 0.03f}, {0.15f, 0.06f, 0.03f}, {0.31f, 0.44f, 0.22f}, {0.11f, 0.74f, 0.08f}, {0.105f, 0.84f, 0.03f}, {0.17f, 0.90f, 0.02f}, {0.15f, 0.93f, 0.015f}, {0.09f, 0.88f, 0.02f}, {0.08f, 0.6f, 0.01f}, {0, 0.6f, 0}}, 40);
    const uint32_t cheese_wheel = b.mesh.turned({{0, 0, 0}, {0.17f, 0, 0.035f}, {0.17f, 0.11f, 0.035f}, {0, 0.11f, 0}}, 40);
    const uint32_t bell = b.mesh.turned({{0.09f, 0.012f, 0.004f}, {0.105f, 0, 0.012f}, {0.075f, 0.055f, 0.05f}, {0.06f, 0.12f, 0.05f}, {0.018f, 0.135f, 0.02f}, {0.018f, 0.20f, 0.01f}, {0.026f, 0.22f, 0.012f}, {0, 0.235f, 0}}, 40);
    const uint32_t bale = b.mesh.turned({{0, 0, 0}, {0.55f, 0, 0.08f}, {0.55f, 0.95f, 0.08f}, {0, 0.95f, 0}}, 40);
    const uint32_t bottle = b.mesh.turned({{0, 0, 0}, {0.055f, 0, 0.015f}, {0.055f, 0.16f, 0.05f}, {0.018f, 0.22f, 0.02f}, {0.018f, 0.29f, 0.004f}, {0.024f, 0.29f, 0.004f}, {0.024f, 0.31f, 0.004f}, {0, 0.31f, 0}}, 28);
    const uint32_t ball = b.mesh.sphere(0.16f, 48);
    const uint32_t boot = b.mesh.rounded_box({0.24f, 0.2f, 0.40f}, 0.085f, 4);
    const uint32_t torso = b.mesh.turned({{0, 0, 0}, {0.23f, 0, 0.1f}, {0.36f, 0.62f, 0.2f}, {0.16f, 0.86f, 0.12f}, {0, 0.88f, 0}}, 32);
    const uint32_t head = b.mesh.sphere(0.25f, 36);
    const uint32_t nose = b.mesh.sphere(0.065f, 20);
    const uint32_t hat = b.mesh.turned({{0, 0, 0}, {0.42f, 0, 0.03f}, {0.42f, 0.04f, 0.018f}, {0.25f, 0.05f, 0.03f}, {0.22f, 0.24f, 0.06f}, {0, 0.24f, 0}}, 36);
    const uint32_t post = b.mesh.turned({{0, 0, 0}, {0.045f, 0, 0.01f}, {0.045f, 2.4f, 0.02f}, {0, 2.4f, 0}}, 16);
    const uint32_t lantern_body = b.mesh.rounded_box({0.17f, 0.24f, 0.17f}, 0.025f);
    const uint32_t lantern_cap = b.mesh.turned({{0, 0, 0}, {0.15f, 0, 0.012f}, {0.13f, 0.04f, 0.02f}, {0.03f, 0.12f, 0.02f}, {0, 0.13f, 0}}, 24);
    const uint32_t roof_tile = b.mesh.turned({{0, 0, 0}, {0.165f, 0, 0.02f}, {0.14f, 0.68f, 0.02f}, {0, 0.68f, 0}}, 12);
    const uint32_t frame = b.mesh.rounded_box({1.15f, 1.45f, 0.16f}, 0.045f);
    const uint32_t pane = b.mesh.rounded_box({0.86f, 1.14f, 0.05f}, 0.02f);
    const uint32_t bar_v = b.mesh.rounded_box({0.06f, 1.16f, 0.06f}, 0.02f), bar_h = b.mesh.rounded_box({0.88f, 0.06f, 0.06f}, 0.02f);
    const uint32_t shutter = b.mesh.rounded_box({0.5f, 1.4f, 0.07f}, 0.025f);
    const uint32_t door = b.mesh.rounded_box({1.15f, 2.2f, 0.12f}, 0.04f);
    const uint32_t door_frame = b.mesh.rounded_box({1.5f, 2.42f, 0.2f}, 0.06f);

    // --- Ground. A few damp stones around the fountain ---
    const float3 fountain(0, 0, 1);
    for (int z = -16; z < 16; ++z)
        for (int x = -16; x < 16; ++x) {
            float3 at(x + 0.5f, -0.12f + b.random.range(-0.007f, 0.007f), z + 0.5f);
            float away = length(float3(at.x, 0, at.z) - fountain);
            bool wet = away < 2.9f + b.random.range(0, 0.9f);
            size_t placed = b.put(tile, wet ? wet_paving : paving[int(b.random.next() * 2.99f)], at, 90.f * floor(b.random.next() * 4));
            scene.instances[placed].casts_shadow = false;
        }
    b.put(b.mesh.rounded_box({33, 0.4f, 33}, 0.05f, 1), grout, float3(0, -0.24f, 0));

    // --- Buildings. Each is made facing +Z, then turned into place ---
    auto building = [&](float3 at, float yaw, float w, float d, float h, uint32_t wall) {
        float4x4 place = translation(at) * rotation({0, 1, 0}, radians(yaw));
        auto part = [&](uint32_t m, uint32_t mat, float3 p, bool solid = false) { b.put(m, mat, place * translation(p), solid); };
        part(b.mesh.rounded_box({w, h, d}, 0.07f), wall, {0, h / 2, 0}, true);
        part(b.mesh.rounded_box({w + 0.14f, 0.55f, d + 0.14f}, 0.06f), trim, {0, 0.27f, 0});
        part(b.mesh.rounded_box({w + 0.3f, 0.16f, d + 0.3f}, 0.05f), trim, {0, h + 0.02f, 0});
        const float front = d / 2;
        const float rise = d * 0.27f, slope = sqrt(front * front + rise * rise), tilt = std::atan2(rise, front);
        for (int side = -1; side <= 1; side += 2) {
            float4x4 pitch = place * translation({0, h + 0.1f, 0}) * rotation({0, 1, 0}, side > 0 ? 0 : kPi) *
                             translation({0, 0, front + 0.18f}) * rotation({1, 0, 0}, -(kPi / 2 - tilt));
            b.put(b.mesh.rounded_box({w + 0.3f, slope + 0.2f, 0.1f}, 0.03f, 1), terracotta, pitch * translation({0, slope / 2, 0}));
            int columns = int((w + 0.3f) / 0.33f), rows = int(slope / 0.6f) + 1;
            for (int c = 0; c < columns; ++c)
                for (int r = 0; r < rows; ++r)
                    b.put(roof_tile, terracotta, pitch * translation({(c + 0.5f) * (w + 0.3f) / columns - (w + 0.3f) / 2, r * 0.58f - 0.06f, 0.07f + b.random.range(0, 0.015f)}));
        }
        int bays = int(w / 2.6f);
        for (int floor_index = 0; floor_index < (h > 5.2f ? 2 : 1); ++floor_index)
            for (int i = 0; i < bays; ++i) {
                float x = (i + 0.5f) * w / bays - w / 2, y = 1.95f + floor_index * 2.7f;
                if (floor_index == 0 && i == bays / 2) {
                    part(door_frame, trim, {x, 1.2f, front + 0.02f});
                    part(door, teal_paint, {x, 1.1f, front + 0.1f});
                    part(b.mesh.sphere(0.055f, 16), brass, {x + 0.42f, 1.1f, front + 0.2f});
                    continue;
                }
                part(frame, trim, {x, y, front + 0.02f});
                part(pane, window_glass, {x, y, front + 0.09f});
                part(bar_v, pale_wood, {x, y, front + 0.11f});
                part(bar_h, pale_wood, {x, y, front + 0.11f});
                part(shutter, teal_paint, {x - 0.86f, y, front + 0.04f});
                part(shutter, teal_paint, {x + 0.86f, y, front + 0.04f});
            }
    };
    building({-7.5f, 0, -12.5f}, 0, 8, 5, 5.6f, plaster_peach);
    building({1.4f, 0, -12.7f}, 0, 9.2f, 5, 6.6f, plaster_cream);
    building({10.6f, 0, -12.3f}, 0, 8, 5, 4.6f, plaster_white);
    building({13.2f, 0, -4.6f}, -90, 8.4f, 5, 5.8f, plaster_peach);
    building({13.2f, 0, 7.2f}, -90, 7.6f, 5, 4.4f, plaster_cream);

    // --- The tavern: open inside, so indoor light and bounced sun can be checked ---
    auto wall = [&](float3 lo, float3 hi, uint32_t mat) {
        b.put(b.mesh.rounded_box(hi - lo, 0.05f), mat, translation((lo + hi) * 0.5f), true);
    };
    const float tx0 = -16, tx1 = -9, tz0 = -7, tz1 = 5, th = 3.5f, tw = 0.4f;
    wall({tx0, 0, tz0}, {tx1, th, tz0 + tw}, plaster_cream);
    wall({tx0, 0, tz1 - tw}, {tx1, th, tz1}, plaster_cream);
    wall({tx0, 0, tz0}, {tx0 + tw, th, tz1}, plaster_cream);
    wall({tx1 - tw, 0, tz0}, {tx1, th, -4.4f}, plaster_cream);
    wall({tx1 - tw, 0, -4.4f}, {tx1, 0.95f, -2.2f}, plaster_cream);
    wall({tx1 - tw, 2.5f, -4.4f}, {tx1, th, -2.2f}, plaster_cream);
    wall({tx1 - tw, 0, -2.2f}, {tx1, th, -0.6f}, plaster_cream);
    wall({tx1 - tw, 2.6f, -0.6f}, {tx1, th, 1.2f}, plaster_cream);
    wall({tx1 - tw, 0, 1.2f}, {tx1, th, tz1}, plaster_cream);
    wall({tx0 - 0.2f, th - 0.08f, tz0 - 0.2f}, {tx1 + 0.35f, th + 0.35f, tz1 + 0.2f}, terracotta);
    b.put(b.mesh.rounded_box({tx1 - tx0 - 0.1f, 0.08f, tz1 - tz0 - 0.1f}, 0.02f), oak, float3((tx0 + tx1) / 2, 0.0f, (tz0 + tz1) / 2));
    for (int i = 0; i < 6; ++i)
        b.put(b.mesh.rounded_box({tx1 - tx0 - 0.5f, 0.24f, 0.24f}, 0.05f), oak, float3((tx0 + tx1) / 2, th - 0.14f, tz0 + 1.1f + i * 2.0f));
    wall({-15.6f, 0, -3.6f}, {-14.7f, 2.4f, -3.0f}, trim);
    wall({-15.6f, 0, -1.4f}, {-14.7f, 2.4f, -0.8f}, trim);
    wall({-15.6f, 1.5f, -3.6f}, {-14.6f, 2.5f, -0.8f}, trim);
    for (int i = 0; i < 3; ++i) b.put(ball, glow, float3(-15.1f, 0.18f, -2.6f + i * 0.4f), 0, 1.0f);
    b.lamp({-14.4f, 0.8f, -2.2f}, 7.5f, float3(1.0f, 0.46f, 0.14f) * 16.f);
    wall({-13.6f, 0, 1.4f}, {-11.4f, 0.84f, 2.6f}, oak);

    // --- Awnings. Red cloth near pale plaster shows colour bouncing between surfaces ---
    auto awning = [&](float3 at, float yaw, float w, float reach, uint32_t cloth) {
        float4x4 place = translation(at) * rotation({0, 1, 0}, radians(yaw));
        b.put(b.mesh.sheet([=](float u, float v) {
                  float sag = 0.09f * sin(kPi * u) * sin(kPi * saturate(v));
                  return float3((u - 0.5f) * w, 2.95f - 0.62f * v - sag, reach * v);
              }, 14, 10), cloth, place);
        b.put(b.mesh.sheet([=](float u, float v) {
                  return float3((u - 0.5f) * w, 2.36f - 0.29f * v * (0.75f + 0.25f * abs(sin(u * kPi * 7))), reach + 0.01f * sin(v * 3));
              }, 56, 3), cloth, place);
        for (int side = -1; side <= 1; side += 2) b.put(post, pale_wood, place * translation({side * (w / 2 - 0.08f), 0, reach - 0.06f}));
    };
    awning({-7.5f, 0, -9.95f}, 0, 4.6f, 1.9f, awning_red);
    awning({4.6f, 0, -10.15f}, 0, 3.4f, 1.7f, red_cloth);
    awning({10.65f, 0, 7.2f}, -90, 4.4f, 1.7f, awning_red);

    // --- Fountain ---
    b.put(b.mesh.turned({{0, 0, 0}, {1.75f, 0, 0.06f}, {1.75f, 0.16f, 0.05f}, {1.55f, 0.2f, 0.05f}, {1.55f, 0.55f, 0.05f}, {1.68f, 0.6f, 0.05f}, {1.68f, 0.74f, 0.06f}, {1.36f, 0.74f, 0.06f}, {1.32f, 0.3f, 0.05f}, {0, 0.3f, 0}}, 64), trim, fountain, 0, 1, true);
    b.put(b.mesh.turned({{0, 0.3f, 0}, {0.36f, 0.3f, 0.05f}, {0.24f, 0.5f, 0.1f}, {0.17f, 1.15f, 0.12f}, {0.75f, 1.42f, 0.1f}, {0.78f, 1.52f, 0.03f}, {0.70f, 1.52f, 0.03f}, {0.5f, 1.42f, 0.1f}, {0.1f, 1.4f, 0.05f}, {0.1f, 1.8f, 0.05f}, {0, 1.95f, 0}}, 48), trim, fountain);
    b.put(b.mesh.turned({{0, 0, 0}, {1.35f, 0, 0}}, 48), water, translation(fountain + float3(0, 0.6f, 0)) * rotation({1, 0, 0}, kPi));

    // --- Props ---
    auto put_barrel = [&](float3 at, float yaw, float scale) {
        b.put(barrel, oak, at, yaw, scale, true);
        b.put(hoop, iron, at + float3(0, 0.16f, 0) * scale, 0, 0.965f * scale);
        b.put(hoop, iron, at + float3(0, 0.75f, 0) * scale, 0, 0.965f * scale);
    };
    auto put_crate = [&](float3 at, float yaw, float scale) {
        float4x4 place = translation(at) * rotation({0, 1, 0}, radians(yaw)) * scaling(scale);
        b.put(crate, pale_wood, place * translation({0, 0.3f, 0}), true);
        for (int q = 0; q < 4; ++q)
            for (int e = 0; e < 2; ++e)
                b.put(batten, oak, place * rotation({0, 1, 0}, q * kPi / 2) * translation({0, 0.06f + e * 0.48f, 0.36f}));
    };
    put_barrel({-3.3f, 0, -9.2f}, 10, 1);
    put_barrel({-2.45f, 0, -9.4f}, 60, 1);
    put_barrel({-2.9f, 0, -8.5f}, 130, 0.9f);
    put_barrel({9.7f, 0, 1.6f}, 40, 1.1f);
    put_crate({-9.6f, 0, -8.9f}, 8, 1);
    put_crate({-8.7f, 0, -9.1f}, -5, 1);
    put_crate({-9.2f, 0.61f, -9.0f}, 24, 0.9f);
    put_crate({6.6f, 0, -9.1f}, 12, 1);
    b.put(amphora, terracotta, {-5.0f, 0, -8.7f}, 0, 1, true);
    b.put(amphora, glaze, {-4.3f, 0, -9.1f}, 0, 0.85f, true);
    b.put(amphora, terracotta, {8.3f, 0, -8.8f}, 0, 1.1f, true);
    b.put(bale, hay, translation({6.2f, 0.55f, 5.6f}) * rotation({0, 1, 0}, 0.5f) * rotation({0, 0, 1}, kPi / 2), true);
    b.put(cheese_wheel, cheese, {-12.6f, 0.84f, 2.0f});
    b.put(cheese_wheel, cheese, {-12.62f, 0.95f, 2.02f}, 20, 0.8f);
    b.put(bell, brass, {-12.0f, 0.84f, 1.8f}, 0, 1);

    // --- A table of material samples, one ball per family in the spec ---
    const float3 table(-3.6f, 0, 5.2f);
    b.put(b.mesh.rounded_box({3.9f, 0.12f, 1.0f}, 0.04f), oak, table + float3(0, 0.84f, 0), 24, 1, true);
    for (int i = 0; i < 4; ++i) {
        float4x4 place = translation(table) * rotation({0, 1, 0}, radians(24));
        b.put(b.mesh.rounded_box({0.14f, 0.8f, 0.14f}, 0.03f), oak, place * translation({(i & 1) ? 1.7f : -1.7f, 0.4f, (i & 2) ? 0.35f : -0.35f}));
    }
    const uint32_t samples[9] = {skin, oak, brass, iron, glaze, glass, velvet, leather, wet_paving};
    for (int i = 0; i < 9; ++i) {
        float4x4 place = translation(table) * rotation({0, 1, 0}, radians(24));
        b.put(ball, samples[i], place * translation({-1.62f + i * 0.405f, 1.06f, 0.14f}));
    }
    for (int i = 0; i < 3; ++i) {
        float4x4 place = translation(table) * rotation({0, 1, 0}, radians(24));
        b.put(bottle, glass, place * translation({0.35f + i * 0.17f, 0.9f, -0.26f - 0.05f * (i & 1)}));
    }

    // --- Lamps ---
    auto lantern = [&](float3 at) {
        b.put(lantern_body, glow, at);
        b.put(lantern_cap, iron, at + float3(0, 0.12f, 0));
        b.lamp(at, 4.5f, float3(1.0f, 0.52f, 0.18f) * 3.2f);
    };
    lantern({-5.0f, 2.4f, -9.75f});
    lantern({-3.1f, 2.7f, -10.0f});
    lantern({6.3f, 2.6f, -9.95f});
    lantern({10.4f, 2.6f, 0.2f});
    lantern({-8.7f, 2.4f, 1.9f});
    lantern({-8.7f, 2.4f, -1.4f});

    // --- Low wall to the south, where the sun comes in ---
    wall({-9, 0, 14.6f}, {-2.5f, 1.0f, 15.2f}, trim);
    wall({2.5f, 0, 14.6f}, {15, 1.0f, 15.2f}, trim);
    wall({-9, 0, 5.2f}, {-8.5f, 1.0f, 15.2f}, trim);

    // --- Stand-in Hunters, walking slowly around the fountain ---
    const int walkers = heavy ? 12 : 3;
    for (int i = 0; i < walkers; ++i) {
        auto part = [&](uint32_t m, uint32_t mat, float4x4 local) {
            // The parts of each walker are kept as offsets here. animate() moves them.
            b.put(m, mat, local, false, true);
        };
        part(torso, uniform_a, translation({0, 0.24f, 0}));
        part(head, skin, translation({0, 1.46f, 0}));
        part(nose, skin, translation({0, 1.44f, 0.25f}));
        part(hat, leather, translation({0, 1.6f, 0}));
        part(boot, leather, translation({-0.17f, 0.1f, 0.05f}));
        part(boot, leather, translation({0.17f, 0.1f, 0.05f}));
        part(ball, leather, translation({-0.46f, 0.72f, 0.08f}));
        part(ball, leather, translation({0.46f, 0.72f, 0.08f}));
    }

    if (heavy) {
        for (int i = 0; i < 170; ++i) {
            float x = b.random.range(-8.f, 10.f), z = b.random.range(-8.f, 13.5f);
            if (length(float3(x, 0, z) - fountain) < 2.4f) continue;
            float yaw = b.random.range(0, 360);
            switch (i % 7) {
                case 0: put_barrel({x, 0, z}, yaw, 0.7f); break;
                case 1: put_crate({x, 0, z}, yaw, 0.6f); break;
                case 2: b.put(amphora, terracotta, {x, 0, z}, yaw, 0.8f); break;
                case 3: b.put(cheese_wheel, cheese, {x, 0, z}, yaw); break;
                case 4: b.put(bell, brass, {x, 0, z}, yaw, 1.4f); break;
                case 5: b.put(bottle, glass, {x, 0, z}, yaw, 1.2f); break;
                default: b.put(amphora, glaze, {x, 0, z}, yaw, 0.5f); break;
            }
        }
        while (scene.lights.size() < PH_MAX_LIGHTS)
            b.lamp({b.random.range(-8, 10), b.random.range(0.8f, 2.6f), b.random.range(-8, 12)}, 4.5f, float3(1.0f, 0.55f, 0.2f) * 2.4f);
    }

    scene.instances.insert(scene.instances.end(), b.moving.begin(), b.moving.end());
    scene.bounds = {{-16.75f, -0.25f, -16.25f}, {16.25f, 9.25f, 15.75f}};
    scene.reflection_centre = {0, 2.2f, 4.5f};
    scene.reflection_box = {{-9, 0, -10}, {10.7f, 12, 15}};
    scene.spawn = {4.2f, 0, 10.5f};
    scene.spawn_yaw = radians(22);
    animate(scene, 0);
    return scene;
}

void animate(Scene& scene, float seconds) {
    const size_t parts = 8, first = scene.still_count();
    static const float3 offsets[parts] = {{0, 0.24f, 0}, {0, 1.27f, 0}, {0, 1.25f, 0.25f}, {0, 1.41f, 0},
                                          {-0.17f, 0.1f, 0.05f}, {0.17f, 0.1f, 0.05f}, {-0.45f, 0.6f, 0.08f}, {0.45f, 0.6f, 0.08f}};
    const size_t walkers = (scene.instances.size() - first) / parts;
    for (size_t w = 0; w < walkers; ++w) {
        float ring = 3.2f + 0.7f * float(w % 3), speed = 0.9f / ring;
        float a = seconds * speed + float(w) * 2 * kPi / float(walkers);
        float3 at(cos(a) * ring, 0, 1 + sin(a) * ring);
        float heading = std::atan2(-sin(a), cos(a));  // Facing along the circle.
        float stride = seconds * 6.2f + float(w) * 1.7f;
        float4x4 place = translation(at) * rotation({0, 1, 0}, heading);
        for (size_t p = 0; p < parts; ++p) {
            float3 o = offsets[p];
            if (p < 4) o.y += 0.035f * abs(sin(stride));
            if (p == 4 || p == 5) {
                float phase = stride + (p == 4 ? 0 : kPi);
                o.y += 0.11f * max(0.f, sin(phase));
                o.z += 0.16f * cos(phase);
            }
            if (p >= 6) o.z += 0.14f * cos(stride + (p == 6 ? kPi : 0));
            scene.instances[first + w * parts + p].transform = place * translation(o);
        }
    }
}

}  // namespace ph
