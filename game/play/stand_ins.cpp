#include "play/stand_ins.h"

#include "render/look.h"
#include "scene/mesh_builder.h"
#include "sim/weapons.h"

namespace ph {
namespace {

uint32_t paint(Scene& scene, uint32_t colour, float roughness, float metallic = 0, float3 glow = {}) {
    GpuMaterial m = {};
    m.base_metallic = float4(hex(colour), metallic);
    m.rough_coat = {roughness, 0, 0.1f, 0};
    m.sheen = {0, 0, 0, 0.5f};
    m.emissive_alpha = float4(glow, 1);
    scene.materials.push_back(m);
    return uint32_t(scene.materials.size() - 1);
}

// Puts weapons together out of boxes and tubes.
class Gunsmith {
public:
    explicit Gunsmith(Scene& scene) : build_(scene, 1) {
        steel = paint(scene, 0x35373B, 0.42f, 0.9f);
        polymer = paint(scene, 0x1E1F21, 0.62f);
        wood = paint(scene, 0x8A4F27, 0.5f);
        bright = paint(scene, 0xB9BCC2, 0.25f, 1);
    }
    uint32_t steel, polymer, wood, bright;

    int box(StandInWeapon& w, float3 size, float3 middle, uint32_t material, float lean = 0, float round = 0.006f) {
        w.pieces.push_back({build_.rounded_box(size, round, 2), material, translation(middle) * rotation({1, 0, 0}, radians(lean))});
        return int(w.pieces.size()) - 1;
    }
    // Along +Z, starting at `from`.
    int tube(StandInWeapon& w, float radius, float length, float3 from, uint32_t material) {
        const float round = min(radius * 0.3f, 0.004f);
        w.pieces.push_back({build_.turned({{0, 0, 0}, {radius, 0, round}, {radius, length, round}, {0, length, 0}}, 18), material, translation(from) * rotation({1, 0, 0}, kPi / 2)});
        return int(w.pieces.size()) - 1;
    }

private:
    MeshBuilder build_;
};

StandInWeapon make(Gunsmith& g, const char* which) {
    StandInWeapon w;
    const std::string id = which;
    w.two_handed = true;
    if (id == "mp5") {
        g.box(w, {0.040f, 0.065f, 0.30f}, {0, 0.065f, 0.07f}, g.steel);
        g.box(w, {0.050f, 0.055f, 0.17f}, {0, 0.055f, 0.28f}, g.polymer, 0, 0.012f);
        g.tube(w, 0.011f, 0.10f, {0, 0.065f, 0.36f}, g.steel);
        g.box(w, {0.032f, 0.10f, 0.045f}, {0, -0.02f, -0.012f}, g.polymer, 14);
        w.magazine = g.box(w, {0.024f, 0.17f, 0.036f}, {0, -0.04f, 0.145f}, g.steel, -9);
        g.box(w, {0.030f, 0.035f, 0.20f}, {0, 0.060f, -0.17f}, g.polymer);
        g.box(w, {0.034f, 0.13f, 0.025f}, {0, 0.03f, -0.275f}, g.polymer);
        g.box(w, {0.008f, 0.040f, 0.012f}, {0, 0.098f, 0.34f}, g.steel, 0, 0.002f);
        g.box(w, {0.006f, 0.026f, 0.012f}, {-0.011f, 0.107f, -0.03f}, g.steel, 0, 0.002f);
        g.box(w, {0.006f, 0.026f, 0.012f}, {0.011f, 0.107f, -0.03f}, g.steel, 0, 0.002f);
        w.muzzle = {0, 0.065f, 0.47f}, w.port = {-0.02f, 0.075f, 0.08f}, w.support = {0, 0.03f, 0.27f}, w.sight = 0.122f;
    } else if (id == "m4a1-s") {
        g.box(w, {0.042f, 0.080f, 0.21f}, {0, 0.06f, 0.055f}, g.steel);
        g.box(w, {0.052f, 0.058f, 0.24f}, {0, 0.075f, 0.28f}, g.polymer, 0, 0.012f);
        g.tube(w, 0.010f, 0.08f, {0, 0.075f, 0.39f}, g.steel);
        g.tube(w, 0.020f, 0.19f, {0, 0.075f, 0.46f}, g.polymer);
        g.box(w, {0.032f, 0.11f, 0.045f}, {0, -0.03f, -0.015f}, g.polymer, 16);
        w.magazine = g.box(w, {0.026f, 0.18f, 0.062f}, {0, -0.05f, 0.115f}, g.polymer, -6);
        g.tube(w, 0.015f, 0.12f, {0, 0.065f, -0.17f}, g.steel);
        g.box(w, {0.036f, 0.13f, 0.12f}, {0, 0.035f, -0.23f}, g.polymer, 0, 0.012f);
        g.box(w, {0.024f, 0.022f, 0.17f}, {0, 0.111f, 0.06f}, g.steel);
        g.box(w, {0.005f, 0.034f, 0.05f}, {-0.017f, 0.138f, 0.03f}, g.polymer, 0, 0.002f);  // An open sight.
        g.box(w, {0.005f, 0.034f, 0.05f}, {0.017f, 0.138f, 0.03f}, g.polymer, 0, 0.002f);
        g.box(w, {0.039f, 0.005f, 0.05f}, {0, 0.156f, 0.03f}, g.polymer, 0, 0.002f);
        w.muzzle = {0, 0.075f, 0.65f}, w.port = {-0.02f, 0.085f, 0.10f}, w.support = {0, 0.045f, 0.29f}, w.sight = 0.140f;
    } else if (id == "radian-model-1") {
        g.box(w, {0.042f, 0.080f, 0.20f}, {0, 0.06f, 0.055f}, g.steel);
        g.box(w, {0.044f, 0.052f, 0.34f}, {0, 0.075f, 0.32f}, g.steel, 0, 0.012f);  // The long free-floating handguard.
        g.tube(w, 0.009f, 0.07f, {0, 0.075f, 0.52f}, g.steel);
        g.box(w, {0.032f, 0.11f, 0.045f}, {0, -0.03f, -0.015f}, g.polymer, 16);
        w.magazine = g.box(w, {0.026f, 0.18f, 0.062f}, {0, -0.05f, 0.115f}, g.polymer, -6);
        g.tube(w, 0.015f, 0.12f, {0, 0.065f, -0.17f}, g.steel);
        g.box(w, {0.036f, 0.13f, 0.12f}, {0, 0.035f, -0.23f}, g.polymer, 0, 0.012f);
        g.box(w, {0.018f, 0.008f, 0.54f}, {0, 0.108f, 0.21f}, g.steel, 0, 0.002f);  // One rail along the whole top.
        w.muzzle = {0, 0.075f, 0.56f}, w.port = {-0.02f, 0.085f, 0.10f}, w.support = {0, 0.045f, 0.29f}, w.sight = 0.125f;
    } else if (id == "ak-47") {
        g.box(w, {0.040f, 0.070f, 0.26f}, {0, 0.060f, 0.06f}, g.steel);
        g.box(w, {0.050f, 0.060f, 0.18f}, {0, 0.060f, 0.285f}, g.wood, 0, 0.014f);
        g.tube(w, 0.010f, 0.26f, {0, 0.060f, 0.36f}, g.steel);
        g.tube(w, 0.009f, 0.17f, {0, 0.092f, 0.27f}, g.steel);
        g.tube(w, 0.014f, 0.04f, {0, 0.060f, 0.60f}, g.steel);
        g.box(w, {0.032f, 0.10f, 0.042f}, {0, -0.025f, -0.02f}, g.wood, 16);
        w.magazine = g.box(w, {0.028f, 0.21f, 0.065f}, {0, -0.055f, 0.155f}, g.steel, -22, 0.01f);
        g.box(w, {0.036f, 0.095f, 0.24f}, {0, 0.02f, -0.19f}, g.wood, 8, 0.012f);
        g.box(w, {0.010f, 0.045f, 0.014f}, {0, 0.105f, 0.56f}, g.steel);
        g.box(w, {0.026f, 0.014f, 0.05f}, {0, 0.099f, 0.18f}, g.steel);
        g.box(w, {0.007f, 0.012f, 0.008f}, {-0.009f, 0.111f, 0.16f}, g.steel, 0, 0.002f);
        g.box(w, {0.007f, 0.012f, 0.008f}, {0.009f, 0.111f, 0.16f}, g.steel, 0, 0.002f);
        w.muzzle = {0, 0.060f, 0.645f}, w.port = {-0.02f, 0.080f, 0.10f}, w.support = {0, 0.035f, 0.29f}, w.sight = 0.128f;
    } else if (id == "remington-870") {
        g.box(w, {0.042f, 0.075f, 0.21f}, {0, 0.055f, 0.055f}, g.steel);
        g.tube(w, 0.012f, 0.55f, {0, 0.075f, 0.15f}, g.steel);
        g.tube(w, 0.013f, 0.42f, {0, 0.045f, 0.15f}, g.steel);
        w.pump = g.box(w, {0.052f, 0.052f, 0.17f}, {0, 0.045f, 0.35f}, g.wood, 0, 0.018f);
        g.box(w, {0.034f, 0.10f, 0.045f}, {0, -0.01f, -0.03f}, g.wood, 34, 0.012f);
        g.box(w, {0.038f, 0.10f, 0.25f}, {0, 0.005f, -0.19f}, g.wood, 10, 0.014f);
        g.box(w, {0.008f, 0.012f, 0.008f}, {0, 0.094f, 0.68f}, g.bright);
        w.muzzle = {0, 0.075f, 0.70f}, w.port = {-0.02f, 0.070f, 0.09f}, w.support = {0, 0.020f, 0.35f}, w.sight = 0.110f;
    } else if (id == "desert-eagle") {
        g.box(w, {0.032f, 0.045f, 0.255f}, {0, 0.072f, 0.075f}, g.bright);
        g.box(w, {0.028f, 0.030f, 0.17f}, {0, 0.040f, 0.075f}, g.bright);
        w.magazine = g.box(w, {0.026f, 0.10f, 0.040f}, {0, -0.028f, -0.010f}, g.steel, 14);
        g.box(w, {0.034f, 0.105f, 0.052f}, {0, -0.020f, -0.008f}, g.polymer, 14, 0.01f);
        g.box(w, {0.006f, 0.012f, 0.014f}, {0, 0.099f, 0.185f}, g.steel);
        g.box(w, {0.007f, 0.012f, 0.012f}, {-0.008f, 0.099f, -0.035f}, g.steel, 0, 0.002f);
        g.box(w, {0.007f, 0.012f, 0.012f}, {0.008f, 0.099f, -0.035f}, g.steel, 0, 0.002f);
        w.muzzle = {0, 0.075f, 0.205f}, w.port = {-0.015f, 0.095f, 0.06f}, w.support = {0.018f, -0.035f, 0.01f}, w.sight = 0.107f;
    } else if (id == "glock-18") {
        g.box(w, {0.026f, 0.028f, 0.185f}, {0, 0.070f, 0.060f}, g.steel);
        g.box(w, {0.028f, 0.022f, 0.14f}, {0, 0.045f, 0.060f}, g.polymer);
        w.magazine = g.box(w, {0.024f, 0.11f, 0.032f}, {0, -0.020f, -0.020f}, g.steel, 22);
        g.box(w, {0.032f, 0.10f, 0.045f}, {0, -0.012f, -0.016f}, g.polymer, 22, 0.01f);
        g.box(w, {0.004f, 0.006f, 0.008f}, {0, 0.087f, 0.145f}, g.steel);
        g.box(w, {0.006f, 0.008f, 0.010f}, {-0.006f, 0.087f, -0.028f}, g.steel, 0, 0.002f);
        g.box(w, {0.006f, 0.008f, 0.010f}, {0.006f, 0.087f, -0.028f}, g.steel, 0, 0.002f);
        w.muzzle = {0, 0.070f, 0.155f}, w.port = {-0.014f, 0.078f, 0.04f}, w.support = {0.016f, -0.03f, -0.01f}, w.sight = 0.095f;
    } else if (id == "karambit") {
        g.box(w, {0.020f, 0.035f, 0.10f}, {0, 0, 0}, g.polymer, 0, 0.009f);
        g.box(w, {0.006f, 0.034f, 0.06f}, {0, 0.006f, 0.075f}, g.bright, 18, 0.0025f);
        g.box(w, {0.005f, 0.026f, 0.055f}, {0, -0.014f, 0.118f}, g.bright, 48, 0.0022f);
        w.muzzle = {0, 0, 0.13f}, w.two_handed = false;
    } else {  // The mallet.
        g.tube(w, 0.014f, 0.30f, {0, 0, -0.05f}, g.wood);
        g.box(w, {0.085f, 0.155f, 0.085f}, {0, 0, 0.27f}, g.wood, 0, 0.016f);
        g.box(w, {0.088f, 0.016f, 0.088f}, {0, 0.055f, 0.27f}, g.bright, 0, 0.004f);
        g.box(w, {0.088f, 0.016f, 0.088f}, {0, -0.055f, 0.27f}, g.bright, 0, 0.004f);
        w.muzzle = {0, 0, 0.3f}, w.two_handed = false;
    }
    return w;
}

}  // namespace

StandIns::StandIns(Scene& scene) {
    Gunsmith g(scene);
    for (const Weapon& w : weapon_table()) weapons.push_back(make(g, w.id));

    cloth = paint(scene, 0x7C8791, 0.9f);
    vest = paint(scene, 0x5A3B26, 0.7f);
    skin = paint(scene, 0xC9906B, 0.55f);
    leather = paint(scene, 0x3E2A1D, 0.5f);
    trousers = paint(scene, 0x4C4A45, 0.9f);

    MeshBuilder m(scene, 1);
    const Bones b;
    auto limb = [&](float from, float to, float length) {
        const float round = min(from, to) * 0.95f;
        return m.turned({{0, -from * 0.6f, 0}, {from, -from * 0.6f, round}, {from * 1.05f, length * 0.3f, length * 0.2f}, {to, length + to * 0.4f, round}, {0, length + to * 0.4f, 0}}, 16);
    };
    body.pelvis = m.rounded_box({0.32f, 0.22f, 0.20f}, 0.085f, 3);
    body.chest = m.rounded_box({0.38f, 0.50f, 0.23f}, 0.10f, 4);
    body.neck = limb(0.058f, 0.055f, 0.07f);
    body.head = m.turned({{0, 0, 0}, {0.062f, 0, 0.04f}, {0.092f, 0.12f, 0.07f}, {0.078f, 0.235f, 0.06f}, {0, 0.245f, 0}}, 22);
    body.hat = m.turned({{0.06f, 0, 0}, {0.185f, 0.004f, 0.006f}, {0.185f, 0.014f, 0.006f}, {0.103f, 0.018f, 0.02f}, {0.088f, 0.115f, 0.03f}, {0, 0.112f, 0}}, 28);
    body.upper_arm = limb(0.058f, 0.046f, b.upper_arm);
    body.forearm = limb(0.047f, 0.034f, b.forearm);
    body.hand = m.rounded_box({0.085f, 0.095f, 0.10f}, 0.035f, 3);
    body.thigh = limb(0.088f, 0.062f, b.thigh);
    body.shin = limb(0.062f, 0.044f, b.shin);
    body.boot = m.rounded_box({0.10f, 0.11f, 0.28f}, 0.045f, 3);
    sleeve = m.turned({{0, 0, 0}, {0.036f, 0, 0.012f}, {0.044f, 0.05f, 0.02f}, {0.062f, 0.55f, 0.02f}, {0, 0.55f, 0}}, 20);
}

float3 bend_to(float3 start, float3& end, float upper, float lower, float3 way) {
    float3 along = end - start;
    float far = length(along);
    const float most = (upper + lower) * 0.998f, least = abs(upper - lower) * 1.05f + 0.01f;
    along = far > 1e-5f ? along / far : float3(0, -1, 0);
    if (far > most) far = most;
    if (far < least) far = least;
    end = start + along * far;
    // The two bones and the line between the ends make a triangle with known sides.
    const float x = (upper * upper - lower * lower + far * far) / (2 * far), y = sqrt(max(0.f, upper * upper - x * x));
    float3 side = way - along * dot(way, along);
    if (length(side) < 1e-4f) side = cross(along, {1, 0, 0});
    return start + along * x + normalize(side) * y;
}

}  // namespace ph
