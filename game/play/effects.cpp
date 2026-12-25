#include "play/effects.h"

#include "render/look.h"
#include "scene/mesh_builder.h"

namespace ph {
namespace {

constexpr float kGravity = 9.8f;
constexpr float kTracerSpeed = 220;  // Metres each second. Slower than a bullet, so the eye catches it.
constexpr float kTracerLength = 3.2f;

uint32_t paint(Scene& scene, float3 colour, float roughness, float metallic = 0, float3 glow = {}) {
    GpuMaterial m = {};
    m.base_metallic = float4(colour, metallic);
    m.rough_coat = {roughness, 0, 0.1f, 0};
    m.sheen = {0, 0, 0, 0.5f};
    m.emissive_alpha = float4(glow, 1);
    scene.materials.push_back(m);
    return uint32_t(scene.materials.size() - 1);
}

}  // namespace

Effects::Effects(Scene& scene) {
    MeshBuilder build(scene, 1);
    const uint32_t ball = build.sphere(0.5f, 14);
    const uint32_t plank = build.rounded_box({0.07f, 0.34f, 0.025f}, 0.006f, 1);
    const uint32_t lump = build.rounded_box({0.11f, 0.09f, 0.10f}, 0.03f, 1);
    const uint32_t shard = build.rounded_box({0.13f, 0.11f, 0.018f}, 0.006f, 1);
    const uint32_t cog = build.turned({{0.025f, 0, 0}, {0.06f, 0, 0.004f}, {0.06f, 0.02f, 0.004f}, {0.025f, 0.02f, 0}}, 10);
    const uint32_t scrap = build.rounded_box({0.045f, 0.06f, 0.004f}, 0.0015f, 1);
    const uint32_t streak = build.rounded_box({0.012f, 1, 0.012f}, 0.005f, 1);
    const uint32_t disc = build.turned({{0, 0, 0}, {0.03f, 0, 0}, {0.022f, 0.002f, 0.001f}, {0, 0.002f, 0}}, 10);

    int all = 0;
    auto kind = [&](Kind k, uint32_t mesh, uint32_t material, int most) {
        styles_[k] = {mesh, material, most};
        all += most;
    };
    kind(kPuff, ball, paint(scene, hex(0xD8CDBB), 1), 48);
    kind(kSmoke, ball, paint(scene, hex(0xF4EDE0), 1, 0, float3(0.05f)), 40);
    kind(kSpark, scrap, paint(scene, {1, 0.7f, 0.3f}, 0.5f, 0, float3(1, 0.55f, 0.18f) * 18.f), 40);
    kind(kFlash, ball, paint(scene, {1, 0.8f, 0.4f}, 0.5f, 0, float3(1, 0.62f, 0.25f) * 22.f), 12);
    kind(kGlare, ball, paint(scene, {1, 1, 1}, 0.5f, 0, float3(1, 0.95f, 0.85f) * 40.f), 3);
    kind(kTracer, streak, paint(scene, {1, 0.8f, 0.5f}, 0.5f, 0, float3(1, 0.66f, 0.3f) * 9.f), 40);
    kind(kMark, disc, paint(scene, hex(0x2E2925), 0.95f), 90);
    kind(kWood, plank, paint(scene, hex(0xB5713A), 0.6f), 40);
    kind(kStone, lump, paint(scene, hex(0xB5AA9A), 0.85f), 40);
    kind(kClay, shard, paint(scene, hex(0xBF7450), 0.6f), 40);
    kind(kMetal, cog, paint(scene, hex(0xE2A93B), 0.35f, 1), 40);
    kind(kGlass, shard, paint(scene, hex(0x7FB08A), 0.08f), 40);
    kind(kCloth, scrap, paint(scene, hex(0xE9D9A8), 0.95f), 40);
    kind(kPink, scrap, paint(scene, hex(0xE8507A), 0.6f), 40);
    kind(kTeal, scrap, paint(scene, hex(0x1FA79E), 0.6f), 40);
    kind(kYellow, scrap, paint(scene, hex(0xF2B632), 0.6f), 40);
    slots_ = Slots(scene, all, PuppetKind::kObject, false);
}

float Effects::random(float from, float to) {
    state_ ^= state_ << 13;
    state_ ^= state_ >> 17;
    state_ ^= state_ << 5;
    return from + (to - from) * float(state_ >> 8) / 16777216.f;
}

float3 Effects::random_direction() {
    const float y = random(-1, 1), a = random(0, 2 * kPi), r = sqrt(1 - y * y);
    return {r * cos(a), y, r * sin(a)};
}

Effects::Kind Effects::debris_of(Material material) {
    switch (material) {
        case Material::kWood: return kWood;
        case Material::kMetal: return kMetal;
        case Material::kCeramic: return kClay;
        case Material::kGlass: return kGlass;
        case Material::kFabric:
        case Material::kRubber:
        case Material::kFlesh: return kCloth;
        default: return kStone;
    }
}

void Effects::add(const Bit& bit) {
    // When there are too many of one kind, the oldest makes room.
    int same = 0;
    size_t oldest = bits_.size();
    for (size_t i = 0; i < bits_.size(); ++i)
        if (bits_[i].kind == bit.kind && same++ == 0) oldest = i;
    if (same >= styles_[bit.kind].most) bits_.erase(bits_.begin() + long(oldest));
    bits_.push_back(bit);
}

void Effects::tracer(float3 from, float3 to) {
    const float distance = length(to - from);
    if (distance < 1.5f) return;
    Bit b;
    b.kind = kTracer;
    b.at = from;
    b.velocity = (to - from) / distance * kTracerSpeed;
    b.turn = between({0, 1, 0}, (to - from) / distance);
    b.size = distance;  // How far it has to go.
    b.life = distance / kTracerSpeed;
    add(b);
}

void Effects::flash(float3 at, float3 direction) {
    Bit b;
    b.kind = kFlash;
    b.at = at + direction * 0.06f;
    b.size = random(0.12f, 0.17f);
    b.life = 0.045f;
    add(b);
}

void Effects::impact(float3 at, float3 normal, Material material, bool mark) {
    if (mark && material != Material::kWater) {
        Bit b;
        b.kind = kMark;
        b.at = at + normal * 0.001f;
        b.turn = between({0, 1, 0}, normal);
        b.size = random(0.8f, 1.2f);
        b.life = 25;
        add(b);
    }
    for (int i = 0; i < 2; ++i) {
        Bit b;
        b.kind = kPuff;
        b.at = at + normal * 0.03f;
        b.velocity = (normal + random_direction() * 0.5f) * random(0.3f, 0.9f);
        b.size = random(0.06f, 0.13f);
        b.life = random(0.22f, 0.4f);
        add(b);
    }
    for (int i = 0; i < 2; ++i) {
        Bit b;
        b.kind = material == Material::kMetal || material == Material::kStone ? kSpark : debris_of(material);
        b.at = at + normal * 0.02f;
        b.velocity = (normal + random_direction() * 0.7f) * random(1.2f, 3.f);
        b.axis = random_direction();
        b.spin = random(-18, 18);
        b.size = b.kind == kSpark ? random(0.25f, 0.45f) : random(0.12f, 0.3f);
        b.life = random(0.2f, 0.5f);
        add(b);
    }
}

void Effects::hit(float3 at, float3 normal, Material material) {
    for (int i = 0; i < 7; ++i) {
        Bit b;
        b.kind = i < 2 ? kSpark : debris_of(material);
        b.at = at + normal * 0.03f;
        b.velocity = (normal + random_direction() * 0.8f) * random(1.5f, 4.f);
        b.axis = random_direction();
        b.spin = random(-20, 20);
        b.size = random(0.2f, 0.5f);
        b.life = random(0.3f, 0.7f);
        add(b);
    }
}

void Effects::smoke(float3 at, float size) {
    for (int i = 0; i < 9; ++i) {
        Bit b;
        b.kind = kSmoke;
        const float3 way = random_direction();
        b.at = at + way * float3(size * 0.35f);
        b.velocity = float3(way.x, abs(way.y) * 0.8f + 0.2f, way.z) * random(0.6f, 1.4f) * (0.5f + size * 0.5f);
        b.size = size * random(0.35f, 0.6f);
        b.life = random(0.28f, 0.5f);
        add(b);
    }
}

void Effects::burst(float3 at, float size, float floor, Material material) {
    smoke(at, size * 0.8f);
    for (int i = 0; i < 24; ++i) {
        Bit b;
        b.kind = debris_of(material);
        const float3 way = random_direction();
        b.at = at + way * float3(size * 0.3f);
        b.velocity = float3(way.x, abs(way.y) + 0.5f, way.z) * random(1.6f, 4.2f);
        b.axis = random_direction();
        b.spin = random(-14, 14);
        b.size = random(0.6f, 1.2f) * clamp(size, 0.35f, 1.3f);
        b.life = random(1.4f, 2.6f);
        b.floor = floor;
        add(b);
    }
}

void Effects::confetti(float3 at, float size, float floor) {
    for (int i = 0; i < 42; ++i) {
        Bit b;
        b.kind = Kind(kPink + i % 3);
        const float3 way = random_direction();
        b.at = at + way * float3(size * 0.25f);
        b.velocity = float3(way.x, abs(way.y) + 0.6f, way.z) * random(1.5f, 4.5f);
        b.axis = random_direction();
        b.spin = random(-22, 22);
        b.size = random(0.7f, 1.3f);
        b.life = random(1.2f, 2.4f);
        b.floor = floor;
        add(b);
    }
}

void Effects::glare(float3 at) {
    Bit b;
    b.kind = kGlare;
    b.at = at;
    b.size = 1.6f;
    b.life = 0.22f;
    add(b);
    smoke(at, 0.8f);
}

void Effects::clear() { bits_.clear(); }

void Effects::update(Scene& scene, float seconds) {
    size_t kept = 0;
    for (Bit& b : bits_) {
        b.age += seconds;
        if (b.age >= b.life) continue;
        bits_[kept++] = b;
    }
    bits_.resize(kept);
    for (Bit& b : bits_) {
        const float t = b.age / b.life;
        float3 scale(b.size);
        float3 at = b.at;
        switch (b.kind) {
            case kTracer: {
                // `size` is the whole way. The streak never sticks out beyond either end.
                const float head = min(b.size, b.age * kTracerSpeed + kTracerLength * 0.5f), tail = max(0.f, head - kTracerLength);
                at = b.at + b.velocity / kTracerSpeed * ((head + tail) * 0.5f);
                scale = {1, max(0.01f, head - tail), 1};
                break;
            }
            case kMark:
                scale = float3(b.size * (t > 0.9f ? (1 - t) * 10 : 1.f));
                break;
            case kPuff:
            case kSmoke:
                // Swells fast, then thins out to nothing.
                b.velocity *= exp(-seconds * 4);
                b.at += b.velocity * seconds;
                at = b.at;
                scale = float3(b.size * (t < 0.25f ? mix(0.4f, 1.f, t * 4) : 1 - smoothstep(0.25f, 1, t)));
                break;
            case kFlash:
                scale = float3(b.size * (1 - t * 0.5f));
                break;
            case kGlare:
                scale = float3(b.size * sin(kPi * min(1.f, 0.25f + t * 0.75f)));
                break;
            default: {
                // Thrown bits: they fall, bounce, spin and shrink away at the end. Paper is slowed by the air.
                const bool paper = b.kind == kPink || b.kind == kTeal || b.kind == kYellow || b.kind == kCloth;
                b.velocity.y -= kGravity * (b.kind == kSpark ? 0.4f : 1.f) * seconds;
                if (paper) b.velocity *= exp(-seconds * 3.2f);
                b.at += b.velocity * seconds;
                b.angle += b.spin * seconds;
                if (b.at.y < b.floor + 0.02f && b.velocity.y < 0) {
                    b.at.y = b.floor + 0.02f;
                    b.velocity = {b.velocity.x * 0.55f, paper ? 0 : -b.velocity.y * 0.38f, b.velocity.z * 0.55f};
                    b.spin *= 0.5f;
                    if (b.velocity.y < 0.5f) b.velocity.y = 0;
                }
                at = b.at;
                if (t > 0.8f) scale = scale * ((1 - t) * 5);
                b.turn = around(b.axis, b.angle);
                break;
            }
        }
        float4x4 place = to_matrix(b.turn, at);
        for (int c = 0; c < 3; ++c) place.c[c] = place.c[c] * (&scale.x)[c];
        slots_.add(scene, styles_[b.kind].mesh, styles_[b.kind].material, place);
    }
    slots_.finish(scene);
}

}  // namespace ph
