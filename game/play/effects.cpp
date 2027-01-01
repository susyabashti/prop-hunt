#include "play/effects.h"

#include <algorithm>
#include <array>
#include <cstring>

#include "render/look.h"
#include "render/reach.h"
#include "sim/forms.h"
#include "sim/weapons.h"

namespace ph {
namespace {

constexpr float kGravity = 9.8f;
constexpr float kTracerSpeed = 240;  // Metres each second. Slower than a bullet, so the eye catches it.
constexpr size_t kMostMotes = 900, kMostBits = 240, kMostMarks = 90;
constexpr int kPieceSlots = int(kMostBits) + 40;  // Some pieces are made of two shapes.

const float3 kSunny(1.f, 0.74f, 0.30f), kFire(1.f, 0.62f, 0.26f);

// How each gun fires, by its id.
struct Muzzle {
    const char* id;
    float fire;        // Half the width of a ball of burning gas in metres.
    int balls;         // How many of them make up the flash.
    float reach;       // How far ahead of the muzzle they get.
    float hot;         // 1 burns white, 0.6 orange.
    float ragged;      // How torn the fire is.
    float light;       // At one metre.
    float smoke;
    int sparks;
    PieceShape shell;
    float bullet;      // How wide its bullet is in metres.
    float crater;      // How wide a crater it breaks out of stone.
};
// Rifles leave craters of 34 to 74 mm in limestone and sandstone (Campbell and others 2022, Royal Society Open Science 9).
// The others are worked out from those: what breaks out grows with the energy of the bullet.
const Muzzle kMuzzles[] = {
    {"mp5", 0.050f, 3, 0.085f, 0.70f, 0.55f, 6.5f, 0.45f, 2, PieceShape::kSmallCase, 0.0090f, 0.034f},
    {"m4a1-s", 0.020f, 1, 0.025f, 0.55f, 0.6f, 0.9f, 0.95f, 0, PieceShape::kRifleCase, 0.0057f, 0.052f},  // Its silencer hides the fire, not the smoke.
    {"radian-model-1", 0.045f, 3, 0.075f, 0.70f, 0.8f, 5.5f, 0.55f, 2, PieceShape::kRifleCase, 0.0057f, 0.052f},  // Two prongs let some fire out to the sides.
    {"ak-47", 0.074f, 5, 0.165f, 0.88f, 1.0f, 11.f, 0.70f, 5, PieceShape::kRifleCase, 0.0079f, 0.055f},
    {"remington-870", 0.105f, 9, 0.400f, 0.85f, 1.0f, 15.f, 1.70f, 14, PieceShape::kShotshell, 0.0084f, 0.026f},
    {"desert-eagle", 0.100f, 6, 0.230f, 0.80f, 0.9f, 13.f, 1.10f, 6, PieceShape::kPistolCase, 0.0127f, 0.050f},
    {"glock-18", 0.045f, 3, 0.070f, 0.70f, 0.6f, 5.5f, 0.45f, 2, PieceShape::kSmallCase, 0.0090f, 0.034f},
};
const Muzzle* muzzle_of(int weapon) {
    if (weapon < 0 || size_t(weapon) >= weapon_table().size()) return nullptr;
    for (const Muzzle& m : kMuzzles)
        if (!std::strcmp(m.id, weapon_table()[size_t(weapon)].id)) return &m;
    return nullptr;
}

// The dust a surface gives off.
float3 dust_of(Material m) {
    switch (m) {
        case Material::kWood: return hex(0xC9A67C);
        case Material::kMetal: return hex(0xB8B2AA);
        case Material::kCeramic: return hex(0xD49A78);
        case Material::kGlass: return hex(0xE4EFEA);
        case Material::kFabric: return hex(0xE3D3AC);
        case Material::kPlaster: return hex(0xF0E4CE);
        case Material::kWater: return hex(0xE8F4F4);
        case Material::kSnow: return hex(0xF1F5FA);
        case Material::kIce: return hex(0xD6EAF2);
        case Material::kRubber: return hex(0x8A8580);
        default: return hex(0xD2C5AF);
    }
}

float3 aside(float3 way) { return normalize(cross(way, abs(way.y) < 0.9f ? float3(0, 1, 0) : float3(1, 0, 0))); }

// Quickly to nearly full size, then slowly on.
float growth(float t, float grown) {
    if (t >= grown) return 1 + 0.12f * (t - grown);
    const float left = 1 - t / grown;
    return 1 - left * left * left;
}

}  // namespace

void Bounce::update(float rise, float seconds) {
    const float target = abs(rise) < 25 ? clamp(rise * 0.028f, -0.10f, 0.14f) : 0.f;
    for (float left = min(seconds, 0.1f); left > 0; left -= 0.004f) {
        const float dt = min(left, 0.004f);
        speed += (300 * (target - stretch) - 14 * speed) * dt;
        stretch += speed * dt;
    }
    if (abs(stretch) < 2e-4f && abs(speed) < 2e-3f) stretch = speed = 0;
}

Effects::Effects(Scene& scene) : shapes_(scene), slots_(scene, kPieceSlots, PuppetKind::kObject, true) {
    motes_.reserve(kMostMotes + 64);
    bits_.reserve(kMostBits + 1);
}

float Effects::random(float from, float to) {
    state_ ^= state_ << 13;
    state_ ^= state_ >> 17;
    state_ ^= state_ << 5;
    return from + (to - from) * float(state_ >> 8) / 16777216.f;
}
float3 Effects::random_direction() {
    const float y = random(-1, 1), a = random(0, 2 * kPi), r = sqrt(1 - y * y);
    return {r * ph::cos(a), y, r * ph::sin(a)};
}
float3 Effects::random_colour_near(float3 colour, float by) { return colour * random(1 - by, 1 + by); }

void Effects::add(Mote m) {
    m.seed = random(0, 1);
    if (m.kind == PH_SPRITE_MARK) {
        size_t marks = 0, oldest = 0;
        for (size_t i = motes_.size(); i-- > 0;)
            if (motes_[i].kind == PH_SPRITE_MARK) ++marks, oldest = i;
        if (marks >= kMostMarks) motes_.erase(motes_.begin() + long(oldest));
    } else if (motes_.size() >= kMostMotes) {
        const auto oldest = std::find_if(motes_.begin(), motes_.end(), [](const Mote& o) { return o.kind != PH_SPRITE_MARK; });
        if (oldest != motes_.end()) motes_.erase(oldest);
    }
    motes_.push_back(m);
}
void Effects::add(const Bit& b) {
    if (bits_.size() >= kMostBits) bits_.erase(bits_.begin());
    bits_.push_back(b);
}
void Effects::light(float3 at, float3 from, float3 colour, float reach, float life, float most) { lights_.push_back({at, from, colour, reach, 0, life, most}); }

// --- Things that many effects share ---

void Effects::glints(float3 middle, float3 reach, int count, float size, float speed, float life) {
    const float turn = random(0, 2 * kPi);
    for (int i = 0; i < count; ++i) {
        const float y = random(-0.25f, 0.95f), r = sqrt(1 - y * y), a = turn + 2 * kPi * (float(i) + random(-0.25f, 0.25f)) / float(count);
        const float3 way(r * ph::cos(a), y, r * ph::sin(a));
        Mote m;
        m.kind = PH_SPRITE_GLINT;
        m.at = middle + way * reach;
        m.velocity = way * (speed * random(0.7f, 1.25f));
        m.drag = 5.5f;
        m.fall = 0.6f;
        m.glow = i % 3 == 0 ? float3(1, 0.93f, 0.80f) * 9.f : kSunny * 5.f;
        m.from = size * 0.3f;
        m.to = size * random(0.6f, 1.25f);
        m.grown = 0.25f;
        m.wears_from = 0.55f;
        m.twinkle = random(5, 9);
        m.life = life * random(0.7f, 1.2f);
        m.turn = random(-0.25f, 0.25f);
        add(m);
    }
}

void Effects::drops(float3 at, float3 way, float spread, int count, float size, float speed, float3 colour, float floor) {
    for (int i = 0; i < count; ++i) {
        Mote m;
        m.kind = PH_SPRITE_DROP;
        m.at = at + random_direction() * (size * 2);
        m.velocity = (way + random_direction() * spread) * (speed * random(0.45f, 1.15f));
        m.fall = kGravity;
        m.drag = 0.6f;
        m.colour = colour;
        m.opacity = 0.92f;
        m.from = m.to = size * random(0.5f, 1.2f);
        m.life = random(0.5f, 1.0f);
        m.wears_from = 1;
        m.floor = floor;
        add(m);
    }
}

// A flat wet spot that dries up.
void Effects::spill(float3 at, float size, float3 colour, float life) {
    Mote m;
    m.kind = PH_SPRITE_SPOT;
    m.at = at + float3(0, 0.005f, 0);
    m.colour = colour;
    m.opacity = 0.85f;
    m.from = size * 0.45f;
    m.to = size;
    m.grown = 0.12f;
    m.life = life;
    m.wears_from = 0.45f;
    m.turn = random(0, 2 * kPi);
    born_.push_back(m);
}

void Effects::pieces_of(int form, float3 middle, float3 reach, int count, float size, float3 push, float speed, float floor, float life) {
    const Matter& matter = matter_of(form);
    for (int i = 0; i < count; ++i) {
        const int part = i % 4 < 2 ? 0 : i % 4 - 1;
        const Substance& s = matter.parts[part];
        const float3 way = random_direction();
        Bit b;
        b.mesh = shapes_.mesh(s.shape, state_ >> 9);
        b.material = shapes_.material(form, part);
        b.at = middle + way * reach * random(0.3f, 0.9f);
        b.at.y = max(b.at.y, floor + 0.03f);
        b.velocity = float3(way.x, abs(way.y) * 0.9f + 0.35f, way.z) * (speed * random(0.55f, 1.25f)) + push * random(0.5f, 1.3f);
        b.axis = random_direction();
        b.turn = around(random_direction(), random(0, 6));
        b.spin = random(-16, 16);
        b.size = size * random(0.7f, 1.3f);
        b.life = life * random(0.8f, 1.25f);
        b.floor = floor;
        const bool light_stuff = s.shape == PieceShape::kScrap || s.shape == PieceShape::kPaper || s.shape == PieceShape::kLeaf || s.shape == PieceShape::kFluff;
        b.paper = light_stuff;
        b.drag = light_stuff ? 2.6f : s.shape == PieceShape::kStraw ? 2.0f : 0.15f;
        b.bounce = light_stuff ? 0.05f : s.metal ? 0.42f : s.shape == PieceShape::kLump ? 0.3f : 0.34f;
        b.rest = s.shape == PieceShape::kLump || s.shape == PieceShape::kFluff ? Bit::kTumbles : Bit::kOnItsFace;
        add(b);
    }
}

// --- Weapons ---

Effects::Barrel& Effects::barrel(int who) {
    for (Barrel& b : barrels_)
        if (b.who == who) return b;
    barrels_.push_back({});
    barrels_.back().who = who;
    barrels_.back().clock = random(0, 20);
    return barrels_.back();
}

void Effects::fire(int who, float3 at, float3 along, int weapon) {
    const Muzzle* gun = muzzle_of(weapon);
    if (!gun) return;
    // No two shots burn alike. A few light up hardly any of the gas.
    const float big = random(0.55f, 1.15f) + (random(0, 1) < 0.25f ? 0.15f : 0.f);
    const float3 side = aside(along), over = cross(along, side);
    Mote m;
    // The jet that leaves the barrel, white hot and gone first.
    m.kind = PH_SPRITE_TONGUE;
    m.length = gun->fire * 0.9f * big;
    m.at = at + along * m.length * 0.95f;
    m.along = along;
    m.colour = float3(gun->hot * 1.1f, 0, 0);
    m.glow = float3(9.f);
    m.from = m.to = gun->fire * 0.36f;
    m.wears_from = 0.25f;
    m.life = random(0.030f, 0.040f);
    add(m);
    // Then the gas mixes with air and burns, a little ahead of the barrel: one torn cloud made of a few balls.
    for (int i = 0; i < gun->balls; ++i) {
        const float t = gun->balls > 1 ? float(i) / float(gun->balls - 1) : 0.f, turn = random(0, 2 * kPi);
        const float bulge = 0.62f + 0.55f * ph::sin(kPi * clamp(0.18f + 0.72f * t, 0, 1));  // Thickest just past its middle.
        const float size = gun->fire * big * bulge * random(0.80f, 1.20f);
        const float3 off = side * ph::cos(turn) + over * ph::sin(turn);
        m = {};
        m.kind = PH_SPRITE_FIRE;
        m.at = at + along * (gun->fire * (gun->balls > 1 ? 0.75f : 0.25f) + gun->reach * big * t * 0.85f) + off * (gun->fire * random(0.05f, 0.50f) * (0.4f + 0.6f * t));
        m.velocity = along * (gun->reach * random(3, 7) * (0.5f + t)) + off * (gun->fire * random(2, 9));
        m.drag = 14;
        m.colour = float3(gun->hot * mix(1.08f, 0.80f, t) * random(0.92f, 1.08f), gun->ragged, 0);
        m.glow = float3(6.5f);
        m.from = size * 0.72f;
        m.to = size * 1.30f;
        m.grown = 0.45f;
        m.wears_from = 0.12f;
        m.life = random(0.042f, 0.062f) * (0.85f + 0.35f * t);
        m.turn = random(0, 2 * kPi);
        add(m);
    }
    m = {};
    m.kind = PH_SPRITE_GLOW;
    m.at = at + along * (gun->fire + gun->reach * 0.45f);
    m.glow = float3(1, 0.50f, 0.18f) * (gun->light * 0.13f);
    m.from = m.to = (gun->fire + gun->reach * 0.5f) * 3.4f;
    m.wears_from = 0;
    m.life = 0.060f;
    add(m);
    light(at + along * 0.10f, at - along * 0.5f, kFire * gun->light, gun->light > 2 ? 7.f : 3.f, 0.060f);

    // A little cloud pushed out ahead, on top of what rises from the barrel later.
    const int clouds = gun->smoke > 1.5f ? 7 : gun->smoke > 0.8f ? 5 : 4;
    for (int i = 0; i < clouds; ++i) {
        Mote s;
        s.at = at + along * random(0.02f, 0.06f + gun->reach * 0.8f) + random_direction() * (gun->fire * 0.4f);
        s.velocity = (along + random_direction() * 0.22f) * (random(1.2f, 3.2f) * (gun->fire > 0.03f ? 1.f : 0.5f));
        s.drag = 6.5f;
        s.fall = -0.35f;
        s.curl = 0.5f;
        s.colour = hex(0xE9E4DC);
        s.opacity = 0.16f + 0.06f * gun->smoke;
        s.softness = 0.8f;
        s.to = random(0.07f, 0.19f) * (0.75f + 0.35f * gun->smoke);
        s.from = s.to * 0.45f;
        s.grown = 0.55f;
        s.wears_from = -1.1f;  // Thin and torn from the start.
        s.age = -0.040f;       // It shows once the fire is gone.
        s.life = random(0.35f, 0.65f);
        s.turn = random(0, 2 * kPi);
        s.spin = random(-1, 1);
        add(s);
    }
    for (int i = 0; i < gun->sparks; ++i) {
        Mote s;
        s.kind = PH_SPRITE_STREAK;
        s.at = at;
        s.velocity = (along + random_direction() * 0.34f) * random(3, 14);  // Grains of powder that are still burning.
        s.drag = 9;
        s.fall = 5;
        s.glow = float3(1, 0.48f, 0.12f) * random(5, 16);
        s.from = s.to = random(0.0016f, 0.0032f);
        s.life = random(0.05f, 0.17f);
        s.wears_from = 0.4f;
        add(s);
    }
    Barrel& b = barrel(who);
    b.heat = min(b.heat + 0.16f * gun->smoke, 1.f);
    b.since = 0;
    b.at = at;
}

void Effects::hold(int who, float3 at, float3 along, float seconds) {
    Barrel* found = nullptr;
    for (Barrel& b : barrels_)
        if (b.who == who) found = &b;
    if (!found) return;
    Barrel& b = *found;
    b.since += seconds;
    b.clock += seconds;
    b.heat *= ph::exp(-seconds * 0.95f);
    if (seconds > 0) b.speed = mix(b.speed, length(at - b.at) / seconds, saturate(seconds * 25));
    b.at = at;
    if (b.heat < 0.09f || b.since < 0.10f) return;
    // A barrel that swings round or is carried along would leave the strand in pieces, so it tears away.
    const float whole = 1 / (1 + b.speed * b.speed * 7);
    if (whole < 0.2f) {
        b.owed = 0;
        return;
    }
    // One strand that winds as it climbs: each new part starts off the way the last one was going.
    for (b.owed += seconds * 46; b.owed >= 1; b.owed -= 1) {
        const float t = b.clock - b.owed / 46;
        Mote m;
        m.kind = PH_SPRITE_WISP;
        m.at = at + along * 0.004f;
        m.velocity = float3(0.075f * ph::sin(t * 5.3f) + 0.04f * ph::sin(t * 11.7f), 0.34f + 0.05f * ph::sin(t * 3.1f), 0.075f * ph::cos(t * 4.1f) + 0.04f * ph::cos(t * 9.3f)) + along * 0.05f;
        m.drag = 0.5f;
        m.curl = 0.45f;
        m.colour = hex(0xEFEBE4);
        m.opacity = 0.55f * saturate(b.heat * 1.6f) * whole;
        m.from = 0.007f;
        m.to = 0.034f;
        m.grown = 1;
        m.length = 0.026f;
        m.wears_from = 0.25f;
        m.life = random(0.95f, 1.25f);
        add(m);
    }
}

void Effects::eject(float3 port, float3 velocity, int weapon, float floor) {
    const Muzzle* gun = muzzle_of(weapon);
    if (!gun) return;
    Bit b;
    const bool shell = gun->shell == PieceShape::kShotshell;
    b.mesh = shapes_.mesh(gun->shell, 0);
    b.material = shell ? shapes_.shell_red : shapes_.brass;
    if (shell) b.with = int(shapes_.mesh(gun->shell, 1)), b.with_material = shapes_.brass;
    b.at = port;
    b.velocity = velocity + random_direction() * 0.25f;
    const float3 way = normalize(velocity);
    b.turn = between({0, 1, 0}, aside(way));
    b.axis = normalize(cross(way, {0, 1, 0}) + random_direction() * 0.5f);
    b.spin = random(16, 34) * (random(0, 1) < 0.5f ? -1.f : 1.f);
    b.size = shell ? 0.95f : 0.9f;
    b.bounce = shell ? 0.32f : 0.5f;
    b.life = random(3.0f, 4.0f);
    b.floor = floor;
    b.rest = Bit::kOnItsSide;
    add(b);
}

void Effects::tracer(float3 from, float3 to) {
    const float distance = length(to - from);
    smoke_.pierce(from, to);
    if (distance < 1.5f) return;
    const float3 way = (to - from) / distance;
    Mote m;
    m.kind = PH_SPRITE_STREAK;
    m.length = min(1.5f, distance * 0.3f);
    m.at = from + way * m.length;
    m.along = way;
    m.velocity = way * kTracerSpeed;
    m.glow = float3(1, 0.72f, 0.36f) * 11.f;
    m.from = m.to = 0.011f;
    m.life = max((distance - 2 * m.length) / kTracerSpeed, 0.008f);
    m.wears_from = 1;
    add(m);
}

// What a shot leaves in a surface, as widths in metres.
struct Mark {
    float chip;        // Where the surface is broken away.
    float hole;        // The dark hole in it. 0 for none.
    float cracks = 0;  // How far cracks run, in glass and glaze.
    float depth = 1;   // How dark the hole is.
};
Mark mark_of(int weapon, Material m) {
    const Muzzle* gun = muzzle_of(weapon);
    if (!gun) {  // Blades only nick a wall, and the mallet dents it.
        const bool blade = weapon < 0 || size_t(weapon) >= weapon_table().size() || !std::strcmp(weapon_table()[size_t(weapon)].id, "karambit");
        const bool brittle = m == Material::kGlass || m == Material::kCeramic || m == Material::kIce;
        return blade ? Mark{0.012f, 0} : Mark{0.034f, 0, brittle ? 0.11f : 0.f};
    }
    const float b = gun->bullet, c = gun->crater;
    switch (m) {
        case Material::kStone: return {c, b * 1.3f, 0, 0.75f};  // A bowl. The bullet breaks up in it.
        case Material::kPlaster: return {max(c * 0.6f, b * 1.9f), b * 1.2f};
        case Material::kWood: return {b * 2.2f, b * 0.95f};  // Its fibres close up again behind a bullet, and splinter around it.
        case Material::kMetal: return {b * 2.3f, b * 1.1f};  // Bare metal, where the paint came off.
        case Material::kGlass:
        case Material::kCeramic: return {b * 3.0f, b * 1.4f, c * 2.4f};
        case Material::kIce: return {b * 3.4f, b * 1.3f, c * 2.8f, 0.5f};
        case Material::kSnow: return {b * 2.6f, b * 1.8f, 0, 0.35f};  // It falls back into the hole.
        case Material::kRubber: return {b * 1.1f, b * 0.5f};
        default: return {b * 1.5f, b * 0.9f};
    }
}

void Effects::impact(float3 at, float3 normal, Material material, int weapon, bool mark) {
    if (material == Material::kWater) {
        splash(at, 0.05f, 0.35f);
        return;
    }
    const Substance chip = shapes_.chip(material);
    const float3 dust = dust_of(material), across = aside(normal);
    const bool sparks = material == Material::kMetal || material == Material::kStone;
    if (mark) {
        const Mark left = mark_of(weapon, material);
        const float reach = max(left.chip / PH_MARK_CHIP, left.cracks);  // The whole square.
        Mote m;
        m.kind = PH_SPRITE_MARK;
        m.at = at + normal * 0.004f;
        m.along = normal;
        m.colour = material == Material::kMetal ? hex(0xC9C6C0) : material == Material::kWood ? hex(0xDDB07C) : material == Material::kGlass ? hex(0xF2FBF8) : dust;
        m.glow = {left.depth, left.chip / reach, left.hole / reach};
        m.opacity = 0.95f;
        m.from = m.to = reach * 0.5f * random(0.9f, 1.15f);
        m.life = 25;
        m.wears_from = 0.92f;
        m.turn = random(0, 2 * kPi);
        add(m);
    }
    // One plume straight out, and a low ring of dust along the surface.
    for (int i = 0; i < 6; ++i) {
        const bool plume = i < 3;
        const float a = 2 * kPi * float(i) / 3 + random(0, 1);
        const float3 ring = across * ph::cos(a) + cross(normal, across) * ph::sin(a);
        Mote m;
        m.at = at + normal * 0.02f;
        m.velocity = plume ? (normal + random_direction() * 0.25f) * random(0.8f, 2.2f) : (ring + normal * 0.35f) * random(0.35f, 0.8f);
        m.drag = 6;
        m.curl = 0.3f;
        m.colour = random_colour_near(dust, 0.06f);
        m.opacity = plume ? 0.85f : 0.6f;
        m.softness = 0.8f;
        m.from = 0.02f;
        m.to = plume ? random(0.07f, 0.12f) : random(0.06f, 0.10f);
        m.grown = 0.4f;
        m.wears_from = 0.12f;
        m.life = random(0.32f, 0.55f);
        m.turn = random(0, 2 * kPi);
        m.spin = random(-1.5f, 1.5f);
        add(m);
    }
    const int chips = material == Material::kMetal ? 1 : 4;
    for (int i = 0; i < chips; ++i) {
        Bit b;
        b.mesh = shapes_.mesh(chip.shape, state_ >> 9);
        b.material = shapes_.chip_material(material);
        b.at = at + normal * 0.02f;
        b.velocity = (normal + random_direction() * 0.7f) * random(1.2f, 3.2f);
        b.axis = random_direction();
        b.spin = random(-20, 20);
        b.size = random(0.12f, 0.26f) * (chip.shape == PieceShape::kStraw ? 2.f : 1.f);
        b.life = random(0.35f, 0.7f);
        b.drag = 0.4f;
        add(b);
    }
    if (sparks) {
        const int count = material == Material::kMetal ? 9 : 3;
        for (int i = 0; i < count; ++i) {
            Mote m;
            m.kind = PH_SPRITE_STREAK;
            m.at = at;
            m.velocity = (normal + random_direction() * 0.85f) * random(2.5f, 8);
            m.drag = 3;
            m.fall = 7;
            m.glow = kFire * 16.f;
            m.from = m.to = 0.0045f;
            m.life = random(0.10f, 0.28f);
            m.wears_from = 0.45f;
            add(m);
        }
        if (material == Material::kMetal) light(at + normal * 0.05f, at + normal * 0.05f, kFire * 0.8f, 1.5f, 0.05f);
    }
}

void Effects::hit(float3 at, float3 normal, Material material, int form) {
    // A warm wink where the shot lands, a little dust, chips of the thing itself, and a few drops if it holds something.
    Mote m;
    m.kind = PH_SPRITE_GLOW;
    m.at = at + normal * 0.03f;
    m.glow = float3(1, 0.55f, 0.20f) * 6.f;
    m.from = 0.12f;
    m.to = 0.26f;
    m.life = 0.09f;
    m.wears_from = 0;
    add(m);
    m.kind = PH_SPRITE_FLARE;
    m.at = at + normal * 0.16f;  // In front of its own dust.
    m.glow = float3(1, 0.80f, 0.50f) * 16.f;
    m.colour = float3(6.f);
    m.from = 0.12f;
    m.to = 0.24f;
    m.life = 0.065f;
    m.turn = random(0, 2 * kPi);
    add(m);
    for (int i = 0; i < 7; ++i) {
        m = {};
        m.at = at + normal * 0.02f;
        m.velocity = (normal + random_direction() * 0.9f) * random(0.9f, 2.6f);
        m.drag = 7;
        m.colour = random_colour_near(mix(hex(0xEFE3D2), dust_of(material), 0.6f), 0.06f);
        m.opacity = 0.7f;
        m.softness = 0.85f;
        m.from = 0.02f;
        m.to = random(0.07f, 0.13f);
        m.grown = 0.5f;
        m.wears_from = 0.05f;
        m.life = random(0.25f, 0.45f);
        m.turn = random(0, 2 * kPi);
        add(m);
    }
    const Matter* matter = form >= 0 ? &matter_of(form) : nullptr;
    for (int i = 0; i < 8; ++i) {
        const int part = i % 4 < 2 ? 0 : i % 4 - 1;
        const Substance s = matter ? matter->parts[part] : shapes_.chip(material);
        Bit b;
        b.mesh = shapes_.mesh(s.shape, state_ >> 9);
        b.material = matter ? shapes_.material(form, part) : shapes_.chip_material(material);
        b.at = at + normal * 0.03f;
        b.velocity = (normal + random_direction() * 0.75f) * random(1.4f, 4.2f);
        b.axis = random_direction();
        b.turn = around(random_direction(), random(0, 6));
        b.spin = random(-22, 22);
        b.size = random(0.22f, 0.42f);
        b.life = random(0.45f, 0.8f);
        b.drag = 0.5f;
        add(b);
    }
    if (material == Material::kMetal)
        for (int i = 0; i < 6; ++i) {
            m = {};
            m.kind = PH_SPRITE_STREAK;
            m.at = at;
            m.velocity = (normal + random_direction() * 0.8f) * random(2.5f, 7);
            m.drag = 3;
            m.fall = 7;
            m.glow = kFire * 14.f;
            m.from = m.to = 0.005f;
            m.life = random(0.10f, 0.25f);
            add(m);
        }
    if (matter && matter->liquid) drops(at, normal, 0.55f, 9, 0.016f, 2.6f, hex(matter->liquid), -1000);
}

// --- Props ---

void Effects::change_form(float3 base, float3 size, uint32_t smoke) {
    const float3 half = size * 0.5f, middle = base + float3(0, half.y, 0);
    const float mean = clamp((half.x + half.y + half.z) / 3, 0.12f, 0.75f);
    // Thick enough to cover the moment one shape becomes another, and gone soon after.
    SmokeBurst b;
    b.middle = middle;
    b.half = max(half * 1.05f, float3(mean * 0.5f));
    b.thick = 16;
    b.colour = hex(smoke);
    b.room = 0.15f + mean;
    b.force = 0.65f + 2.7f * mean;
    b.swells = 1.1f;
    bursts_.push_back(b);
    glints(middle, half * 0.9f, 11, 0.07f + mean * 0.09f, 2.4f + mean * 3.2f, 0.55f);
    // Short bright lines straight outwards.
    const float turn = random(0, 2 * kPi);
    for (int i = 0; i < 9; ++i) {
        const float y = random(-0.1f, 0.8f), r = sqrt(1 - y * y), a = turn + 2 * kPi * float(i) / 9;
        const float3 way(r * ph::cos(a), y, r * ph::sin(a));
        Mote m;
        m.kind = PH_SPRITE_STREAK;
        m.at = middle + way * half * 1.1f;
        m.along = way;
        m.velocity = way * (3.5f + mean * 5);
        m.drag = 7;
        m.length = 0.05f + mean * 0.14f;
        m.glow = kSunny * 7.f;
        m.from = m.to = 0.008f + mean * 0.010f;
        m.life = random(0.16f, 0.24f);
        m.wears_from = 0.3f;
        add(m);
    }
}

void Effects::pop(float3 middle, int form, float3 push, float floor) {
    if (form < 0 || size_t(form) >= form_table().size()) return;
    const float3 size = form_table()[size_t(form)].size, half = size * 0.5f;
    const float mean = clamp((half.x + half.y + half.z) / 3, 0.12f, 0.75f);
    const Matter& matter = matter_of(form);
    const float3 tint = mix(hex(0xF6EEDF), hex(matter.parts[0].colour), 0.30f);
    push = push * (1.4f + mean * 1.6f);

    Mote m;
    m.kind = PH_SPRITE_GLOW;
    m.at = middle;
    m.glow = float3(1, 0.70f, 0.36f) * 8.f;
    m.from = mean * 1.2f;
    m.to = mean * 3.4f;
    m.life = 0.12f;
    m.wears_from = 0;
    add(m);
    light(middle, middle, float3(1, 0.70f, 0.36f) * (4 + 6 * mean), 4, 0.10f);
    SmokeBurst b;
    b.middle = middle;
    b.half = max(half * 0.85f, float3(mean * 0.4f));
    b.colour = tint;
    b.room = 0.2f + 1.2f * mean;
    b.force = 1.1f + 3.4f * mean;
    b.swells = 1.5f;
    b.thick = 11;
    b.thins_from = 0.06f, b.gone_at = 0.75f;
    bursts_.push_back(b);
    glints(middle, half * 0.8f, 7, 0.06f + mean * 0.07f, 3 + mean * 3, 0.45f);
    pieces_of(form, middle, half, int(clamp(14 + mean * 34, 16, 40)), clamp(0.45f + mean * 1.15f, 0.5f, 1.35f), push, 2.0f + mean * 2.4f, floor, 1.7f);
    if (matter.liquid) {
        drops(middle, normalize(push * 0.3f + float3(0, 1, 0)), 0.9f, int(18 + mean * 24), 0.020f + mean * 0.022f, 2.2f + mean * 2.4f, hex(matter.liquid), floor);
        spill(float3(middle.x, floor, middle.z), mean * 1.5f, hex(matter.liquid), 2.6f);
    }
}

void Effects::learn(int burst, const Burst& what) {
    if (burst <= 0) return;
    if (size_t(burst) >= fillings_.size()) fillings_.resize(size_t(burst) + 1);
    fillings_[size_t(burst)] = what;
}

void Effects::confetti(float3 middle, float3 half, float mean, float floor) {
    for (int i = 0; i < 84; ++i) {
        const float3 way = random_direction();
        Bit b;
        b.mesh = shapes_.mesh(PieceShape::kConfetti, uint32_t(i));
        b.material = shapes_.confetti[size_t(i) % std::size(shapes_.confetti)];
        b.at = middle + way * half * 0.4f;
        b.at.y = max(b.at.y, floor + 0.03f);
        b.velocity = float3(way.x, abs(way.y) + 0.75f, way.z) * (random(2.2f, 6.4f) * (0.75f + 0.5f * mean));
        b.axis = random_direction();
        b.turn = around(random_direction(), random(0, 6));
        b.spin = random(-26, 26);
        b.size = random(0.75f, 1.35f) * (0.8f + 0.5f * mean);
        b.drag = 3.4f;
        b.bounce = 0;
        b.paper = true;
        b.rest = Bit::kOnItsFace;
        b.life = random(2.0f, 3.4f);
        b.floor = floor;
        add(b);
    }
}

// Fewer than of confetti, because each is a thing of its own that the eye can follow.
void Effects::burst_of(const Burst& what, float3 middle, float3 half, float mean, float floor) {
    const bool light = what.kind == Burst::kLight;
    const int count = light ? 38 : 26;
    // Small things are made larger, so that a coin is seen across a square as well as a lemon.
    const float grown = clamp(0.21f / max(what.size.x, max(what.size.y, what.size.z)), 1.25f, 2.5f);
    for (int i = 0; i < count; ++i) {
        const float3 way = random_direction();
        Bit b;
        b.mesh = what.mesh;
        b.material = what.material;
        b.at = middle + way * half * 0.4f;
        b.velocity = float3(way.x, abs(way.y) + 0.85f, way.z) * (random(1.5f, light ? 5.2f : 3.5f) * (0.75f + 0.5f * mean));
        b.axis = random_direction();
        b.turn = around(random_direction(), random(0, 6));
        b.spin = random(-11, 11);
        b.size = random(0.75f, 1.05f) * (0.8f + 0.45f * mean) * grown;
        b.drag = light ? 3.0f : 0.35f;
        b.bounce = light ? 0 : 0.42f;
        b.paper = light;
        b.middle = what.size.y * 0.5f;
        b.rest = what.kind == Burst::kRound ? Bit::kTumbles : what.kind == Burst::kLong ? Bit::kOnItsSide : Bit::kOnItsFoot;
        b.thick = what.kind == Burst::kLong ? min(what.size.x, what.size.z) * 0.5f : what.size.y * 0.5f;
        b.life = random(2.2f, 3.4f);
        b.floor = floor;
        b.at.y = max(b.at.y, floor + b.thick * b.size + 0.01f);
        add(b);
    }
}

void Effects::pop_decoy(float3 middle, int form, float floor, int burst) {
    const float3 half = form >= 0 && size_t(form) < form_table().size() ? form_table()[size_t(form)].size * 0.5f : float3(0.3f);
    const float mean = clamp((half.x + half.y + half.z) / 3, 0.14f, 0.7f);
    SmokeBurst smoke;
    smoke.middle = middle;
    smoke.half = max(half * 0.7f, float3(mean * 0.4f));
    smoke.colour = hex(0xF4EADB);
    smoke.room = 0.2f + mean;
    smoke.force = 1.4f + 3.2f * mean;
    smoke.swells = 1.4f;
    smoke.thick = 9;
    smoke.thins_from = 0.03f, smoke.gone_at = 0.52f;
    bursts_.push_back(smoke);
    const bool earned = burst > 0 && size_t(burst) < fillings_.size() && fillings_[size_t(burst)].size.x > 0;
    if (earned) burst_of(fillings_[size_t(burst)], middle, half, mean, floor);
    else confetti(middle, half, mean, floor);
    const float turn = random(0, 2 * kPi);
    // Fewer stars where something else is there to be looked at.
    const int stars = earned ? 3 : 7;
    for (int i = 0; i < stars; ++i) {
        const float a = turn + 2 * kPi * float(i) / float(stars);
        Bit b;
        b.mesh = shapes_.mesh(PieceShape::kStar, 0);
        b.material = shapes_.star;
        b.at = middle;
        b.velocity = float3(ph::cos(a), random(1.0f, 1.9f), ph::sin(a)) * (random(1.6f, 2.3f) * (0.8f + 0.7f * mean));
        // Each turns like a wheel, with its face to whoever it flies towards.
        b.axis = normalize(float3(ph::cos(a), random(-0.1f, 0.5f), ph::sin(a)));
        b.turn = around(b.axis, random(0, 6)) * between({0, 0, 1}, b.axis);
        b.spin = random(5, 9) * (i % 2 ? 1.f : -1.f);
        b.size = random(0.95f, 1.5f) * (0.75f + 0.9f * mean);
        b.drag = 0.9f;
        b.bounce = 0.45f;
        b.life = random(0.95f, 1.3f);
        b.pops_in = 0.16f;
        b.floor = floor;
        b.ends_in_glint = true;
        add(b);
    }
    // Glitter hangs in the air and winks.
    for (int i = 0; i < 34; ++i) {
        const float3 way = random_direction();
        Mote m;
        m.kind = PH_SPRITE_GLINT;
        m.at = middle + way * half * 0.5f;
        m.velocity = float3(way.x, way.y * 0.8f + 0.7f, way.z) * random(1.4f, 4.4f);
        m.drag = 3.6f;
        m.fall = 0.9f;
        m.curl = 0.5f;
        m.glow = (i % 3 == 0 ? float3(1, 0.95f, 0.86f) : i % 3 == 1 ? kSunny : float3(1, 0.52f, 0.66f)) * 8.f;
        m.from = m.to = random(0.022f, 0.050f);
        m.wears_from = 0.7f;
        m.twinkle = random(3, 7);
        m.life = random(0.8f, 1.7f);
        add(m);
    }
}

void Effects::bang(float3 at, float floor, bool softened) {
    const float bright = softened ? 0.1f : 1;  // Of the white in the middle, which can fill the whole view.
    Mote m;
    m.kind = PH_SPRITE_GLOW;
    m.at = at;
    m.glow = float3(1, 0.96f, 0.90f) * (60 * bright);
    m.from = 1.6f;
    m.to = 2.8f;
    m.life = 0.16f;
    m.wears_from = 0;
    add(m);
    m.kind = PH_SPRITE_FLARE;
    m.glow = float3(1, 0.97f, 0.92f) * (40 * bright);
    m.colour = float3(9.f);
    m.from = 0.5f;
    m.to = 1.15f;
    m.life = 0.10f;
    m.turn = random(0, 2 * kPi);
    add(m);
    light(at + float3(0, 0.3f, 0), at, float3(1, 0.95f, 0.86f) * 70.f, 12, 0.26f, softened ? 1.f : 6.f);  // It blinds, so it may wash out what is close.
    for (int i = 0; i < 22; ++i) {
        const float3 way = normalize(random_direction() + float3(0, 0.35f, 0));
        m = {};
        m.kind = PH_SPRITE_STREAK;
        m.at = at + way * 0.2f;
        m.velocity = way * random(9, 20);
        m.drag = 6;
        m.fall = 5;
        m.glow = float3(1, 0.88f, 0.62f) * 18.f;
        m.from = m.to = random(0.007f, 0.014f);
        m.life = random(0.18f, 0.50f);
        m.wears_from = 0.4f;
        add(m);
    }
    m = {};
    m.kind = PH_SPRITE_SHOCK;
    m.at = float3(at.x, floor + 0.02f, at.z);
    m.glow = float3(1, 0.95f, 0.86f) * 6.f;
    m.opacity = 0.9f;
    m.from = 0.3f;
    m.to = 3.0f;
    m.grown = 1;
    m.life = 0.32f;
    m.wears_from = 0;
    add(m);
    // The smoke rolls outwards along the ground and leaves a gap to slip through.
    SmokeBurst b;
    b.half = {0.70f, 0.45f, 0.70f};
    b.middle = {at.x, max(floor + b.half.y, at.y), at.z};
    b.colour = hex(0xE6DED3);
    b.room = 2;
    b.force = 6.5f;
    b.swells = 3.5f;
    b.along_ground = 0.75f;
    b.thick = 9;
    b.billow = 1.5f;
    b.folds = 1.7f;
    b.carried = 0.25f;
    b.thins_from = 0.45f, b.gone_at = 1.6f;
    bursts_.push_back(b);
}

// --- The ground ---

void Effects::land(float3 at, float radius, float strength, Material ground, float room) {
    if (ground == Material::kWater) return splash(at, radius, strength, room);
    const float3 dust = dust_of(ground);
    radius = clamp(radius, 0.08f, 1.1f);
    const int count = int(clamp(12 + radius * 22, 14, 28));
    const float turn = random(0, 2 * kPi);
    for (int i = 0; i < count; ++i) {
        const float a = turn + 2 * kPi * (float(i) + random(-0.3f, 0.3f)) / float(count);
        const float3 way(ph::cos(a), 0, ph::sin(a));
        Mote m;
        m.to = (0.10f + radius * 0.62f) * random(0.6f, 1.35f) * (0.55f + 0.45f * strength);
        m.from = m.to * 0.55f;
        m.at = at + way * (radius * random(0.6f, 1.0f)) + float3(0, m.to * 0.15f, 0);
        m.velocity = (way + float3(0, random(0.05f, 0.25f), 0)) * ((0.7f + 1.9f * strength) * (0.6f + radius) * random(0.6f, 1.3f));
        m.drag = 5.5f;
        m.fall = -0.15f;
        m.colour = random_colour_near(dust, 0.06f);
        m.opacity = 0.40f + 0.30f * strength;
        m.softness = 0.80f;
        m.grown = 0.6f;
        m.wears_from = -0.6f;  // Thin and torn from the start.
        m.life = random(0.40f, 0.70f) * (0.75f + 0.4f * radius);
        m.turn = random(0, 2 * kPi);
        m.spin = random(-1, 1);
        add(m);
    }
}

void Effects::scrape(float3 at, float3 velocity, Material ground) {
    const float speed = length(velocity);
    if (speed < 0.5f) return;
    const float3 way = velocity / speed, side = normalize(cross(way, {0, 1, 0})), dust = dust_of(ground);
    const float strength = saturate(speed / 7);
    for (int i = 0; i < 2; ++i) {
        const float out = random(-1, 1);
        Mote m;
        m.to = random(0.20f, 0.44f) * (0.5f + 0.5f * strength);
        m.from = m.to * 0.50f;
        m.at = at + side * (0.24f * out) + way * random(-0.35f, 0.45f) + float3(0, m.to * 0.15f, 0);
        // Dragged along for a moment, then it hangs in the air behind.
        m.velocity = velocity * random(0.12f, 0.38f) + side * (0.9f * out * strength) + float3(0, random(0.15f, 0.55f) * strength, 0);
        m.drag = 5;
        m.fall = -0.12f;
        m.colour = random_colour_near(dust, 0.06f);
        m.opacity = 0.26f + 0.26f * strength;
        m.softness = 0.80f;
        m.grown = 0.6f;
        m.wears_from = -0.6f;  // Thin and torn from the start.
        m.life = random(0.45f, 0.95f);
        m.turn = random(0, 2 * kPi);
        m.spin = random(-1, 1);
        add(m);
    }
}

void Effects::splash(float3 at, float radius, float strength, float room) {
    radius = clamp(radius, 0.04f, 1.1f);
    for (int i = 0; i < 2; ++i) {
        Mote m;
        m.kind = PH_SPRITE_RIPPLE;
        m.at = at + float3(0, 0.006f + 0.002f * float(i), 0);
        m.colour = hex(0xEAF6F6);
        m.opacity = i ? 0.6f : 0.9f;
        m.from = radius * (i ? 0.2f : 0.7f);
        m.to = min((0.16f + radius * 2.7f) * (0.6f + 0.6f * strength) * (i ? 0.7f : 1.f), max(room * 1.1f, 0.12f));
        m.from = min(m.from, m.to * 0.8f);
        m.grown = 0.95f;
        m.wears_from = 0.08f;
        m.life = (0.6f + 0.5f * strength) * (i ? 1.25f : 1.f);
        add(m);
    }
    const int crown = int(8 + 44 * strength * (0.4f + min(radius, 0.8f)));
    const float turn = random(0, 2 * kPi);
    for (int i = 0; i < crown; ++i) {
        const float a = turn + 2 * kPi * float(i) / float(crown);
        const float3 way(ph::cos(a), 0, ph::sin(a));
        Mote m;
        m.kind = PH_SPRITE_DROP;
        m.at = at + way * (radius * 0.8f) + float3(0, 0.02f, 0);
        m.velocity = (way * random(0.35f, 0.75f) + float3(0, random(0.7f, 1.5f), 0)) * (1.1f + 2.2f * strength);
        m.fall = kGravity;
        m.drag = 0.5f;
        m.colour = hex(0xC4E2E4);
        m.opacity = 0.9f;
        m.from = m.to = (0.009f + 0.026f * strength * (0.4f + min(radius, 0.8f))) * random(0.5f, 1.4f);
        m.life = 0.9f;
        m.wears_from = 1;
        m.floor = at.y;
        const float lands_at = radius * 0.8f + length(float2(m.velocity.x, m.velocity.z)) * (2 * m.velocity.y / kGravity);
        m.lands = lands_at < room && random(0, 1) < 0.5f ? Mote::kInARing : Mote::kInNothing;
        add(m);
    }
    for (int i = 0; i < int(3 + 7 * strength); ++i) {  // Spray.
        const float3 way = random_direction();
        Mote m;
        m.to = (0.03f + 0.13f * radius) * random(0.7f, 1.2f);
        m.from = m.to * 0.4f;
        m.at = at + float3(way.x * radius * 0.7f, 0.02f, way.z * radius * 0.7f);
        m.velocity = float3(way.x * 0.5f, 0.6f + abs(way.y), way.z * 0.5f) * (0.5f + 1.2f * strength);
        m.drag = 5;
        m.fall = 2;
        m.colour = hex(0xF4FBFB);
        m.opacity = 0.5f;
        m.softness = 0.5f;
        m.wears_from = 0.05f;
        m.life = random(0.22f, 0.42f);
        m.turn = random(0, 2 * kPi);
        add(m);
    }
}

// --- Motion ---

void Effects::clear() {
    motes_.clear();
    born_.clear();
    bits_.clear();
    lights_.clear();
    barrels_.clear();
    bursts_.clear();
    smoke_.clear();
}

void Effects::clear_air() {
    std::erase_if(motes_, [](const Mote& m) { return m.kind != PH_SPRITE_MARK; });
    born_.clear();
    bits_.clear();
    lights_.clear();
    barrels_.clear();
    bursts_.clear();
    smoke_.clear();
}

void Effects::move(Mote& m, float seconds) {
    if (m.curl > 0) {
        // Slow eddies, the same for everything in one place, so that neighbours drift together.
        const float3 q = m.at * 3.1f;
        const float3 air(ph::sin(q.y * 1.7f + clock_ * 1.3f) + ph::sin(q.z * 1.1f - clock_ * 0.9f), 0.5f * ph::sin(q.x * 1.3f + clock_ * 1.1f), ph::sin(q.x * 1.5f - clock_ * 1.2f) + ph::cos(q.y * 1.9f + clock_ * 0.8f));
        m.velocity += air * (m.curl * seconds);
    }
    m.velocity.y -= m.fall * seconds;
    m.velocity *= ph::exp(-m.drag * seconds);
    m.at += m.velocity * seconds;
    m.turn += m.spin * seconds;
}

void Effects::move(Bit& b, float seconds, const Ground& ground) {
    if (b.still) return;
    b.velocity.y -= kGravity * (b.paper ? 0.55f : 1.f) * seconds;
    if (b.drag > 0) b.velocity *= ph::exp(-b.drag * seconds);
    if (b.paper) {
        // Paper slides from side to side as it falls.
        const float sway = b.age * 5 + b.axis.x * 9;
        b.velocity += float3(ph::sin(sway), 0, ph::cos(sway * 0.8f)) * (1.6f * seconds);
    }
    const float3 before = b.at;
    b.at += b.velocity * seconds;
    float3 normal(0, 1, 0), touch = b.at;
    // A long thing that comes down on its end reaches further than one that lies.
    const float upright = b.rest == Bit::kOnItsSide && b.middle > b.thick ? abs(rotate(b.turn, float3(0, 1, 0)).y) : 0;
    const float thick = b.size * mix(b.thick, b.middle, upright);
    bool lands = false;
    if (ground && length(b.at - before) > 1e-5f) lands = ground(before, b.at + normalize(b.at - before) * thick, touch, normal);
    if (!lands && b.at.y < b.floor + thick && b.velocity.y < 0) lands = true, touch = float3(b.at.x, b.floor, b.at.z);
    if (lands) {
        b.at = touch + normal * thick;
        const float into = dot(b.velocity, normal);
        const float3 along = b.velocity - normal * into;
        b.velocity = along * (b.paper ? 0.2f : 0.62f) + normal * (into < 0 ? -into * b.bounce : 0);
        b.spin *= 0.55f;
        if (length(b.velocity) < 0.55f && normal.y > 0.6f) {
            b.velocity = {};
            b.still = b.rest == Bit::kTumbles;
            // Lies down over the next moment.
            b.spin = 0;
            const float3 thin = rotate(b.turn, b.rest == Bit::kOnItsSide || b.rest == Bit::kOnItsFoot ? float3(0, 1, 0) : float3(0, 0, 1));
            if (b.rest == Bit::kOnItsFace || b.rest == Bit::kOnItsFoot) {
                const float side = dot(thin, normal) < 0 ? -1.f : 1.f;
                b.turn = blend(b.turn, between(thin, normal * side) * b.turn, 1 - ph::exp(-22 * seconds));
                b.still = abs(dot(thin, normal)) > 0.9995f;
            } else if (b.rest == Bit::kOnItsSide) {
                const float3 flat = thin - normal * dot(thin, normal);
                if (length(flat) > 1e-3f) b.turn = blend(b.turn, between(thin, normalize(flat)) * b.turn, 1 - ph::exp(-22 * seconds));
                b.still = abs(dot(thin, normal)) < 0.02f;
            }
            return;
        }
    }
    b.turn = unit(around(b.axis, b.spin * seconds) * b.turn);
}

// Where the light of a flash is stopped. Without this, a bang would light the room next door, and give away who is there.
void Effects::find_walls(Light& l, const Walls& walls) {
    if (!walls || l.reach < 2) return;  // The smallest do not get anywhere.
    // A muzzle that pokes into a wall shines from in front of it. One that is all in the wall gives no light.
    if (const float far = length(l.at - l.from); far > 0.01f) {
        const float3 way = (l.at - l.from) / far;
        float3 normal;
        const float free = walls(l.from, way, far + 0.08f, normal);
        if (free > 0.001f && free < far + 0.08f) l.at = l.from + way * max(free - 0.08f, 0.f);
    }
    struct Met {
        float3 at, into;
        float far = -1;  // Less than 0 for nothing in the way.
    };
    Met met[PH_REACH_SIDE][PH_REACH_SIDE];
    for (int y = 0; y < PH_REACH_SIDE; ++y)
        for (int x = 0; x < PH_REACH_SIDE; ++x) {
            const float3 way = reach_direction({float(x), float(y)});
            float3 normal;
            const float far = walls(l.at, way, l.reach + 0.5f, normal);
            if (far > l.reach) continue;
            met[y][x] = {way * far, dot(normal, way) < -0.01f ? normal * -1.f : way, far};
        }
    for (int y = 0; y < PH_REACH_SIDE; ++y)
        for (int x = 0; x < PH_REACH_SIDE; ++x) {
            const Met& m = met[y][x];
            if (m.far < 0) continue;
            // A surface goes on past its edges here. Where it would cut off something nearer that the ray beside it
            // met, it is tilted just enough to miss that.
            float3 into = m.into;
            for (int v = max(y - 1, 0); v <= min(y + 1, PH_REACH_SIDE - 1); ++v)
                for (int u = max(x - 1, 0); u <= min(x + 1, PH_REACH_SIDE - 1); ++u) {
                    const float3 beside = met[v][u].at - m.at;
                    const float behind = dot(beside, into);
                    if (met[v][u].far >= 0 && met[v][u].far < m.far && behind > 0.02f) into = normalize(into - beside * (behind / dot(beside, beside)));
                }
            l.flash.reach[y * PH_REACH_SIDE + x] = pack_half4(float4(into, dot(m.at, into)));
        }
}

// The same rays tell where a cloud has to stop.
void Effects::begin(const SmokeBurst& b, const Walls& walls) {
    if (!walls) return smoke_.burst(b, [&](float3 at) { return at.y < b.middle.y - b.half.y; });
    Light l;
    l.at = l.from = b.middle;
    l.reach = max(length(b.half) + b.room * 1.8f, 2.f);
    find_walls(l, walls);
    std::array<float4, size_t(PH_REACH_SIDE * PH_REACH_SIDE)> met;
    for (size_t i = 0; i < met.size(); ++i) met[i] = unpack_half4(l.flash.reach[i]);
    smoke_.burst(b, [&](float3 at) {
        const float3 way = at - b.middle;
        if (dot(way, way) < 1e-6f) return false;
        const float2 p = reach_place(way);
        const int x = min(int(p.x), PH_REACH_SIDE - 2), y = min(int(p.y), PH_REACH_SIDE - 2);
        const float u = p.x - float(x), v = p.y - float(y);
        const auto behind = [&](int i, int j) {
            const float4& m = met[size_t((y + j) * PH_REACH_SIDE + x + i)];
            return clamp(dot(way, m.xyz()) - m.w, -0.1f, 0.1f);
        };
        return mix(mix(behind(0, 0), behind(1, 0), u), mix(behind(0, 1), behind(1, 1), u), v) > 0.02f;
    });
}

void Effects::update(Scene& scene, float seconds, const Ground& ground, const Walls& walls) {
    clock_ = std::fmod(clock_ + seconds, 1000.f);
    // Quick things need small steps, or they would bounce differently at another frame rate.
    const int steps = std::clamp(int(std::ceil(seconds / 0.0085f)), 1, 12);
    const float step = seconds / float(steps);

    size_t kept = 0;
    for (size_t i = 0; i < motes_.size(); ++i) {
        Mote& m = motes_[i];
        m.age += seconds;
        bool gone = m.age >= m.life;
        for (int s = 0; s < steps && !gone; ++s) move(m, step);
        if (!gone && m.kind == PH_SPRITE_DROP && m.at.y < m.floor) {
            gone = true;
            if (m.lands == Mote::kInASpot) {
                spill(float3(m.at.x, m.floor, m.at.z), m.to * 2.6f, m.colour, 1.6f);
            } else if (m.lands == Mote::kInARing) {
                Mote ring;
                ring.kind = PH_SPRITE_RIPPLE;
                ring.at = float3(m.at.x, m.floor + 0.008f, m.at.z);
                ring.colour = mix(m.colour, float3(1.f), 0.3f);
                ring.opacity = 0.7f;
                ring.from = m.to;
                ring.to = m.to * 5;
                ring.grown = 0.9f;
                ring.life = 0.32f;
                ring.wears_from = 0.05f;
                born_.push_back(ring);
            }
        }
        if (!gone) motes_[kept++] = m;
    }
    motes_.resize(kept);

    kept = 0;
    for (size_t i = 0; i < bits_.size(); ++i) {
        Bit& b = bits_[i];
        b.age += seconds;
        if (b.age < b.life) {
            for (int s = 0; s < steps; ++s) move(b, step, ground);
            bits_[kept++] = b;
        } else if (b.ends_in_glint) {
            Mote m;
            m.kind = PH_SPRITE_GLINT;
            m.at = b.at;
            m.glow = kSunny * 9.f;
            m.from = b.size * 0.10f;
            m.to = b.size * 0.24f;
            m.life = 0.22f;
            m.wears_from = 0.3f;
            born_.push_back(m);
        }
    }
    bits_.resize(kept);
    for (const Mote& m : born_) add(m);
    born_.clear();

    for (const SmokeBurst& b : bursts_) begin(b, walls);
    bursts_.clear();

    // --- What the renderer gets.
    scene.clouds = smoke_.update(seconds, sun_direction(scene.daylight.look().sun_elevation, scene.sun_heading));
    scene.sprites.clear();
    for (const Mote& m : motes_) {
        if (m.age < 0) continue;  // Not to be seen yet.
        const float t = saturate(m.age / m.life);
        float half = mix(m.from, m.to, growth(t, m.grown));
        if (m.twinkle > 0) half *= 0.35f + 0.65f * abs(ph::sin((m.age * m.twinkle + m.seed * 7) * kPi));
        if (m.kind == PH_SPRITE_DROP) half *= saturate((1 - t) * 4);  // Drops shrink away, because they cannot fade.
        float3 along = m.along;
        float reach = m.length;
        if (sprite_follows(m.kind) && m.kind != PH_SPRITE_TONGUE) {
            const float speed = length(m.velocity);
            if (speed > 1e-3f) along = m.velocity / speed;
            // Drawn out by their own speed, as if a camera had caught them moving.
            if (reach <= 0) reach = max(half * (m.kind == PH_SPRITE_DROP ? 1.15f : 2.f), speed * (m.kind == PH_SPRITE_DROP ? 0.007f : 0.012f));
            if (m.kind == PH_SPRITE_WISP) reach *= 1 + 1.5f * t;
        }
        const float wear = m.wears_from >= 1 ? 0 : smoothstep(m.wears_from, 1, t);
        scene.sprites.push_back({float4(m.at, half), float4(along, reach), float4(m.colour, m.opacity), float4(m.glow, m.softness), {float(m.kind), wear, m.seed, m.turn}});
    }
    for (const Bit& b : bits_) {
        const float t = b.age / b.life;
        float size = b.size * saturate((1 - t) * 6);
        if (b.pops_in > 0 && b.age < b.pops_in) {
            const float in = b.age / b.pops_in;
            size *= in * (1 + 1.1f * (1 - in) * in * 2);
        }
        float4x4 place = to_matrix(b.turn, b.at - rotate(b.turn, {0, b.middle * size, 0}));
        for (int c = 0; c < 3; ++c) place.c[c] = place.c[c] * max(size, 1e-3f);
        slots_.add(scene, b.mesh, b.material, place);
        if (b.with >= 0) slots_.add(scene, uint32_t(b.with), b.with_material, place);
    }
    slots_.finish(scene);

    scene.flashes.clear();
    kept = 0;
    for (Light& l : lights_) {
        const float left = 1 - l.age / l.life;
        if (l.age == 0) find_walls(l, walls);
        l.age += seconds;  // After, so that even the shortest is seen for a frame.
        if (left <= 0) continue;
        l.flash.position_radius = float4(l.at, l.reach);
        l.flash.colour = float4(l.colour * (left * left), l.most);
        scene.flashes.push_back(l.flash);
        lights_[kept++] = l;
    }
    lights_.resize(kept);
    // Only the strongest few are drawn.
    std::sort(scene.flashes.begin(), scene.flashes.end(), [](const GpuFlash& a, const GpuFlash& b) { return a.colour.x * a.position_radius.w > b.colour.x * b.position_radius.w; });
    // Those close together, with no wall in between, light the scene as one. That looks the same and costs far less.
    const auto beside = [](const GpuFlash& a, const GpuFlash& b) {
        const float3 way = b.position_radius.xyz() - a.position_radius.xyz();
        const float away = length(way);
        return away < 0.01f || (away < 1.6f && flash_passes(a, way) > 0.5f);
    };
    size_t apart = 0;
    for (size_t i = 0; i < scene.flashes.size(); ++i) {
        const GpuFlash l = scene.flashes[i];
        size_t near = 0;
        while (near < apart && !beside(scene.flashes[near], l)) ++near;
        if (near < apart) {
            GpuFlash& to = scene.flashes[near];
            to.position_radius.w = max(to.position_radius.w, l.position_radius.w);
            to.colour = float4(to.colour.xyz() + l.colour.xyz(), max(to.colour.w, l.colour.w));
        } else if (apart < PH_MAX_FLASHES) {
            scene.flashes[apart++] = l;
        }
    }
    scene.flashes.resize(apart);
}

}  // namespace ph
