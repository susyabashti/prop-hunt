// The placeholder village plaza, as solid shapes. Buildings match game/scene/greybox.cpp. A test
// checks that they still do.
#include "sim/map.h"

namespace ph {
namespace {

struct Builder {
    Map map;

    void box(float3 lo, float3 hi, Material m, bool drawn = true) {
        const float3 middle = (lo + hi) * 0.5f;
        add({{SolidShape::Kind::kBox, hi - lo}, {{middle.x, lo.y, middle.z}, {}}, m}, drawn);
    }
    void add(StaticSolid s, bool drawn = true) {
        if (!drawn) map.undrawn.push_back(int(map.solids.size()));
        map.solids.push_back(s);
    }
    void building(float3 at, float yaw_degrees, float w, float d, float h) {
        const Quat turn = turned_by(radians(yaw_degrees));
        add({{SolidShape::Kind::kBox, {w, h, d}}, {at, turn}, Material::kPlaster});
        add({{SolidShape::Kind::kBox, {w + 0.3f, 0.16f, d + 0.3f}}, {at + float3(0, h - 0.06f, 0), turn}, Material::kStone});
        const float front = d / 2, rise = d * 0.27f, slope = sqrt(front * front + rise * rise), tilt = std::atan2(rise, front);
        for (int side = -1; side <= 1; side += 2) {
            const Quat lean = turn * turned_by(side > 0 ? 0 : kPi);
            const float3 eave = at + rotate(lean, {0, h + 0.1f, front + 0.18f});
            const Quat pitch = lean * around({1, 0, 0}, -(kPi / 2 - tilt));
            add({{SolidShape::Kind::kBox, {w + 0.3f, slope + 0.2f, 0.26f}}, {eave + rotate(pitch, {0, -0.1f, 0.08f}), pitch}, Material::kCeramic});
        }
        add({{SolidShape::Kind::kBox, {w - 0.3f, rise * 0.6f, d * 0.35f}}, {at + float3(0, h, 0), turn}, Material::kPlaster});
    }
    void awning_posts(float3 at, float yaw_degrees, float w, float reach) {
        const Quat turn = turned_by(radians(yaw_degrees));
        for (int side = -1; side <= 1; side += 2)
            add({{SolidShape::Kind::kCylinder, {0.09f, 2.4f, 0.09f}}, {at + rotate(turn, {side * (w / 2 - 0.08f), 0, reach - 0.06f}), turn}, Material::kWood});
    }
};

}  // namespace

Map make_plaza() {
    Builder b;
    b.map.id = MapId::kVillage;
    b.map.name = "Village Plaza";
    b.map.lo = {-16, -1, -16};
    b.map.hi = {16, 14, 16};

    b.box({-20, -1, -20}, {20, 0, 20}, Material::kStone);
    // Unseen walls at the edge of the world.
    const size_t first_unseen = b.map.solids.size();
    b.box({-17, 0, -17}, {-16, 14, 17}, Material::kStone);
    b.box({16, 0, -17}, {17, 14, 17}, Material::kStone);
    b.box({-17, 0, -17}, {17, 14, -16}, Material::kStone);
    b.box({-17, 0, 15.2f}, {17, 14, 17}, Material::kStone);
    b.box({-17, 1.0f, 14.9f}, {17, 14, 15.2f}, Material::kStone);
    for (size_t i = first_unseen; i < b.map.solids.size(); ++i) b.map.solids[i].see_through = true;

    b.building({-7.5f, 0, -12.5f}, 0, 8, 5, 5.6f);
    b.building({1.4f, 0, -12.7f}, 0, 9.2f, 5, 6.6f);
    b.building({10.6f, 0, -12.3f}, 0, 8, 5, 4.6f);
    b.building({13.2f, 0, -4.6f}, -90, 8.4f, 5, 5.8f);
    b.building({13.2f, 0, 7.2f}, -90, 7.6f, 5, 4.4f);
    // Close the slits between buildings, which only a tiny Prop could enter and nobody could follow.
    b.box({-3.6f, 0, -14.5f}, {-3.1f, 4.2f, -10.9f}, Material::kPlaster, false);
    b.box({5.9f, 0, -14.5f}, {6.7f, 3.6f, -10.7f}, Material::kPlaster, false);
    b.box({14.4f, 0, -11.0f}, {16, 3.2f, -10.4f}, Material::kPlaster, false);
    b.box({-16, 0, -11.4f}, {-11.4f, 3.0f, -10.8f}, Material::kPlaster, false);

    // The tavern.
    const float tx0 = -16, tx1 = -9, tz0 = -7, tz1 = 5, th = 3.5f, tw = 0.4f;
    b.box({tx0, 0, tz0}, {tx1, th, tz0 + tw}, Material::kPlaster);
    b.box({tx0, 0, tz1 - tw}, {tx1, th, tz1}, Material::kPlaster);
    b.box({tx0, 0, tz0}, {tx0 + tw, th, tz1}, Material::kPlaster);
    b.box({tx1 - tw, 0, tz0}, {tx1, th, -4.4f}, Material::kPlaster);
    b.box({tx1 - tw, 0, -4.4f}, {tx1, 0.95f, -2.2f}, Material::kPlaster);
    b.box({tx1 - tw, 2.5f, -4.4f}, {tx1, th, -2.2f}, Material::kPlaster);
    b.box({tx1 - tw, 0, -2.2f}, {tx1, th, -0.6f}, Material::kPlaster);
    b.box({tx1 - tw, 2.6f, -0.6f}, {tx1, th, 1.2f}, Material::kPlaster);
    b.box({tx1 - tw, 0, 1.2f}, {tx1, th, tz1}, Material::kPlaster);
    b.box({tx0 - 0.2f, th - 0.08f, tz0 - 0.2f}, {tx1 + 0.35f, th + 0.35f, tz1 + 0.2f}, Material::kCeramic);
    b.box({tx0, 0, tz0}, {tx1, 0.04f, tz1}, Material::kWood);
    b.box({-15.6f, 0, -3.6f}, {-14.7f, 2.4f, -3.0f}, Material::kStone);
    b.box({-15.6f, 0, -1.4f}, {-14.7f, 2.4f, -0.8f}, Material::kStone);
    b.box({-15.6f, 1.5f, -3.6f}, {-14.6f, 2.5f, -0.8f}, Material::kStone);
    b.box({-13.6f, 0, 1.4f}, {-11.4f, 0.84f, 2.6f}, Material::kWood);
    b.box({-15.55f, 1.25f, 2.0f}, {-15.15f, 1.31f, 4.4f}, Material::kWood, false);  // Shelves.
    b.box({-12.6f, 0, -6.55f}, {-10.2f, 0.92f, -5.95f}, Material::kWood, false);

    // Steps up to a terrace on the tavern's roof, with a low edge around it.
    const int steps = 14;
    const float top = th + 0.35f;
    for (int i = 0; i < steps; ++i) {
        const float z1 = 11.2f - float(i) * 0.43f;
        b.box({-14.6f, 0, z1 - 0.43f}, {-12.6f, top * float(i + 1) / steps, z1}, Material::kStone, false);
    }
    b.box({-16, top, tz0 - 0.1f}, {-15.7f, top + 0.7f, tz1 + 0.1f}, Material::kPlaster, false);
    b.box({-9.0f, top, tz0 - 0.1f}, {-8.7f, top + 0.7f, tz1 + 0.1f}, Material::kPlaster, false);
    b.box({-15.7f, top, tz0 - 0.1f}, {-9.0f, top + 0.7f, tz0 + 0.2f}, Material::kPlaster, false);
    b.box({-15.7f, top, tz1 - 0.2f}, {-14.6f, top + 0.7f, tz1 + 0.1f}, Material::kPlaster, false);
    b.box({-12.6f, top, tz1 - 0.2f}, {-9.0f, top + 0.7f, tz1 + 0.1f}, Material::kPlaster, false);

    // A loading platform with a ramp, in the gap on the east side.
    b.box({12.6f, 0, -0.35f}, {16, 1.1f, 3.35f}, Material::kWood, false);
    const float run = 2.9f, climb = std::atan2(1.1f, run), along = sqrt(run * run + 1.1f * 1.1f);
    const Quat lean = around({0, 0, 1}, climb);
    b.add({{SolidShape::Kind::kBox, {along, 0.16f, 1.7f}}, {float3(12.6f - run / 2, 0.55f, 1.5f) - rotate(lean, {0, 0.16f, 0}), lean}, Material::kWood}, false);

    b.awning_posts({-7.5f, 0, -9.95f}, 0, 4.6f, 1.9f);
    b.awning_posts({4.6f, 0, -10.15f}, 0, 3.4f, 1.7f);
    b.awning_posts({10.65f, 0, 7.2f}, -90, 4.4f, 1.7f);

    // The fountain: a rim around water, and the column with its bowl.
    const float3 fountain(0, 0, 1);
    b.add({{SolidShape::Kind::kCylinder, {2.9f, 0.6f, 2.9f}}, {fountain, {}}, Material::kWater});
    for (int i = 0; i < 16; ++i) {
        const Quat turn = turned_by(2 * kPi * float(i) / 16);
        b.add({{SolidShape::Kind::kBox, {0.68f, 0.74f, 0.36f}}, {fountain + rotate(turn, {0, 0, 1.54f}), turn}, Material::kStone});
    }
    b.add({{SolidShape::Kind::kCylinder, {0.55f, 1.95f, 0.55f}}, {fountain, {}}, Material::kStone});
    b.add({{SolidShape::Kind::kCylinder, {1.56f, 0.2f, 1.56f}}, {fountain + float3(0, 1.32f, 0), {}}, Material::kStone});

    // Low walls to the south. The one beside the yard has a way through.
    b.box({-9, 0, 14.6f}, {-2.5f, 1.0f, 15.2f}, Material::kStone);
    b.box({2.5f, 0, 14.6f}, {15, 1.0f, 15.2f}, Material::kStone);
    b.box({-16, 0, 14.6f}, {-9, 1.0f, 15.2f}, Material::kStone, false);
    b.box({-2.5f, 0, 14.6f}, {2.5f, 0.45f, 15.2f}, Material::kStone, false);
    b.box({-9, 0, 5.2f}, {-8.5f, 1.0f, 8.2f}, Material::kStone, false);
    b.box({-9, 0, 10.4f}, {-8.5f, 1.0f, 15.2f}, Material::kStone, false);

    constexpr uint8_t large = 0b001, medium = 0b010, tiny = 0b100, small = medium | tiny, big = large | medium;
    auto spot = [&](float x, float y, float z, uint8_t tiers, float yaw = 0) { b.map.spots.push_back({{x, y, z}, tiers, yaw}); };
    // Along the north side, under the awnings.
    spot(-10.6f, 0.4f, -9.1f, big, 5);
    spot(-9.4f, 0.4f, -9.4f, small);
    spot(-8.3f, 0.4f, -9.3f, medium);
    spot(-6.4f, 0.4f, -9.4f, tiny);
    spot(-5.6f, 0.4f, -8.9f, small, 20);
    spot(-4.4f, 0.4f, -9.2f, big);
    spot(-2.4f, 0.4f, -9.3f, big, 0);
    spot(-1.0f, 0.4f, -9.6f, tiny);
    spot(0.6f, 0.4f, -9.5f, medium);
    spot(2.9f, 0.4f, -9.4f, small);
    spot(4.6f, 0.4f, -9.4f, large);
    spot(6.6f, 0.4f, -9.1f, small, 12);
    spot(8.4f, 0.4f, -8.7f, big);
    spot(9.9f, 0.4f, -9.3f, tiny);
    // The open plaza.
    spot(-5.6f, 0.4f, -4.6f, large, 30);
    spot(-4.0f, 0.4f, -5.2f, tiny);
    spot(3.4f, 0.4f, -4.4f, large, -15);
    spot(4.9f, 0.4f, -3.9f, tiny);
    spot(7.6f, 0.4f, -5.0f, medium);
    spot(-2.6f, 0.4f, 2.4f, tiny);
    spot(2.5f, 0.4f, -0.4f, small);
    spot(0.6f, 0.4f, 3.6f, medium);
    spot(-6.9f, 0.4f, 1.6f, medium);
    spot(-7.9f, 0.4f, -3.6f, big);
    spot(-7.8f, 0.4f, -1.9f, tiny);
    spot(-3.6f, 0.4f, 6.4f, large, 24);
    spot(-5.4f, 0.4f, 6.9f, small);
    spot(-1.6f, 0.4f, 8.4f, medium);
    spot(6.2f, 0.4f, 5.6f, large, 30);
    spot(7.6f, 0.4f, 5.2f, tiny);
    spot(4.6f, 0.4f, 9.0f, big, -10);
    spot(3.4f, 0.4f, 12.8f, small);
    spot(8.6f, 0.4f, 12.9f, big, 0);
    spot(9.9f, 0.4f, 13.4f, tiny);
    spot(-3.2f, 0.4f, 13.4f, big, 0);
    spot(-6.0f, 0.4f, 13.7f, small);
    spot(-7.7f, 0.4f, 11.9f, medium);
    spot(-7.8f, 0.4f, 6.4f, small);
    // By the east houses.
    spot(9.6f, 0.4f, -6.4f, medium);
    spot(9.9f, 0.4f, -2.2f, big, 90);
    spot(9.6f, 0.4f, 4.8f, small);
    spot(9.8f, 0.4f, 9.7f, big, 90);
    spot(12.4f, 0.4f, 12.8f, big);
    spot(14.6f, 0.4f, 13.2f, small);
    spot(14.4f, 1.5f, 2.4f, big, 90);
    spot(13.4f, 1.5f, 0.3f, small);
    spot(15.2f, 1.5f, 0.4f, tiny);
    // Inside the tavern.
    spot(-12.0f, 0.4f, -1.4f, large, 90);
    spot(-10.4f, 0.4f, -3.4f, medium);
    spot(-10.2f, 0.4f, 3.8f, big);
    spot(-14.6f, 0.4f, 3.4f, small);
    spot(-13.6f, 0.4f, -5.4f, big);
    spot(-15.0f, 0.4f, 0.4f, small);
    spot(-13.1f, 1.2f, 2.0f, tiny);
    spot(-12.0f, 1.2f, 1.9f, tiny);
    spot(-15.35f, 1.6f, 2.5f, tiny);
    spot(-15.35f, 1.6f, 3.8f, tiny);
    spot(-11.9f, 1.3f, -6.25f, tiny);
    spot(-10.8f, 1.3f, -6.25f, tiny);
    // Behind the tavern, and the yard.
    spot(-14.4f, 0.4f, -8.6f, big);
    spot(-12.3f, 0.4f, -9.6f, small);
    spot(-15.2f, 0.4f, 7.4f, small);
    spot(-11.3f, 0.4f, 6.4f, big);
    spot(-10.2f, 0.4f, 12.9f, big, 0);
    spot(-14.0f, 0.4f, 13.2f, medium);
    spot(-9.9f, 0.4f, 7.6f, tiny);
    // On the terrace.
    spot(-14.6f, 4.3f, -5.4f, big);
    spot(-10.2f, 4.3f, -5.8f, small);
    spot(-10.0f, 4.3f, 3.4f, big);
    spot(-12.2f, 4.3f, -1.0f, medium);
    spot(-15.0f, 4.3f, 0.6f, tiny);
    spot(-9.9f, 4.3f, -1.6f, tiny);

    for (int i = 0; i < 6; ++i) b.map.hunter_spawns.push_back({{5.4f + float(i % 3) * 1.1f, 0, 10.6f + float(i / 3) * 1.2f}, radians(25)});
    b.map.prop_spawns = {{{-4.5f, 0, -2.0f}, 0}, {{-2.5f, 0, -3.0f}, 0}, {{0.5f, 0, -5.5f}, 0}, {{2.2f, 0, 3.8f}, 0}, {{-5.5f, 0, 3.4f}, 0}, {{5.4f, 0, -1.4f}, 0}};
    return b.map;
}

std::vector<int> find_blinds(const Map& map) {
    std::vector<int> blinds;
    for (size_t i = 0; i < map.solids.size(); ++i) {
        const StaticSolid& s = map.solids[i];
        const float3 e = s.shape.size;
        const float second_longest = max(min(e.x, e.y), min(max(e.x, e.y), e.z));
        if (!s.see_through && s.shape.kind == SolidShape::Kind::kBox && second_longest >= 0.6f) blinds.push_back(int(i));
    }
    return blinds;
}

}  // namespace ph
