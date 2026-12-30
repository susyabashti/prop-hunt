// Checks on getting around: walking, walls, stairs, locking in place and what rays hit.
#include <cstring>
#include <vector>

#include "check.h"
#include "sim/map.h"
#include "sim/walker.h"
#include "sim/weapons.h"

using namespace ph;

namespace {

struct Random {
    uint32_t state = 12345;
    float next() {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        return float(state >> 8) / 16777216.f;
    }
    float range(float a, float b) { return a + (b - a) * next(); }
};

std::vector<SolidShape> all_shapes() {
    std::vector<SolidShape> shapes;
    for (const Form& f : form_table()) shapes.push_back(f.shape());
    return shapes;
}

float deepest(const Solids& s, ShapeId shape, const Pose& p) {
    std::vector<Touch> found;
    s.touches(shape, p, 0, {}, found);
    float worst = 0;
    for (const Touch& t : found) worst = max(worst, t.depth);
    return worst;
}

float3 heading(float yaw) { return {-ph::sin(yaw), 0, -ph::cos(yaw)}; }

void every_form_can_walk_and_jump() {
    const std::vector<SolidShape> shapes = all_shapes();
    const Solids solids({{{SolidShape::Kind::kBox, {60, 1, 60}}, {{0, -1, 0}, {}}, Material::kStone},
                         {{SolidShape::Kind::kBox, {30, 0.26f, 2}}, {{0, 0, -6}, {}}, Material::kStone}}, shapes);
    const Gait gait;
    for (size_t i = 0; i < shapes.size(); ++i) {
        const char* name = form_table()[i].id;
        Motion m;
        for (int t = 0; t < 60; ++t) m = walk(solids, ShapeId(i), {}, {}, m, {0, 0, 0}, false, gait);
        CHECK(m.grounded && abs(m.position.y) < 0.01f, "%s stands at %.3f", name, m.position.y);
        for (int t = 0; t < 180; ++t) m = walk(solids, ShapeId(i), {}, {}, m, heading(0) * gait.walk, false, gait);
        CHECK(m.position.z < -12.5f && m.grounded && abs(m.position.y) < 0.01f, "%s got to z %.2f height %.2f, so a kerb stopped it", name, m.position.z, m.position.y);
        float top = 0;
        for (int t = 0; t < 90; ++t) {
            m = walk(solids, ShapeId(i), {}, {}, m, {}, t == 0, gait);
            top = max(top, m.position.y);
        }
        CHECK(top > 0.85f && top < 1.1f && m.grounded, "%s jumped %.2f m", name, top);
    }
}

// Pushes every form around the plaza at random. Nothing may end up inside a wall or outside the map.
void nobody_gets_through_walls() {
    const std::vector<SolidShape> shapes = all_shapes();
    const Map map = make_plaza();
    const Solids solids(map.solids, shapes);
    Random random;
    size_t steps = 0, stuck = 0;
    float worst = 0;
    for (int form : forms_of(MapId::kVillage)) {
        for (const Spawn& spawn : map.prop_spawns) {
            Motion m;
            m.position = spawn.at + float3(0, 0.3f, 0);
            float yaw = random.range(0, 6);
            Gait gait;
            gait.sprint = 7.6f;
            Quat turn = turned_by(yaw);
            CHECK(make_room(solids, ShapeId(form), turn, {}, m.position, 1.5f), "%s has no room at a spawn", form_table()[size_t(form)].id);
            float3 far_from = m.position;
            for (int t = 0; t < 60 * 20; ++t) {
                if (t % 45 == 0) yaw += random.range(-1.6f, 1.6f);
                turn = turn_in_place(solids, ShapeId(form), turn, blend(turn, turned_by(yaw), 0.2f), {}, m.position);
                m = walk(solids, ShapeId(form), turn, {}, m, heading(yaw) * gait.sprint, random.next() < 0.02f, gait);
                const float inside = deepest(solids, ShapeId(form), {m.position, turn});
                worst = max(worst, inside);
                ++steps;
                if (inside > 0.02f) ++stuck;
                if (t % 300 == 299) {
                    if (length(m.position - far_from) < 0.05f) ++stuck;
                    far_from = m.position;
                }
            }
            CHECK(m.position.y > -0.05f && m.position.x > map.lo.x - 0.1f && m.position.x < map.hi.x + 0.1f && m.position.z > map.lo.z - 0.1f && m.position.z < map.hi.z + 0.1f,
                  "%s left the map at %.1f %.1f %.1f", form_table()[size_t(form)].id, m.position.x, m.position.y, m.position.z);
        }
    }
    CHECK(stuck < steps / 2000, "%zu of %zu steps were inside something, worst %.3f m", stuck, steps, worst);
}

void stairs_and_ramps_can_be_climbed() {
    const std::vector<SolidShape> shapes = all_shapes();
    const Map map = make_plaza();
    const Solids solids(map.solids, shapes);
    const Gait gait;
    for (const char* id : {"cheese-wheel", "wine-barrel", "tavern-chair", "olive-oil-bottle", "oak-table"}) {
        const ShapeId shape = ShapeId(find_form(id));
        Motion m;
        m.position = {-13.6f, 0.1f, 12.6f};
        for (int t = 0; t < 200; ++t) m = walk(solids, shape, {}, {}, m, heading(0) * gait.walk, false, gait);
        CHECK(m.position.y > 3.8f && m.grounded, "%s climbed the steps to %.2f m at z %.2f", id, m.position.y, m.position.z);
        m = {};
        m.position = {8.2f, 0.1f, 1.5f};
        for (int t = 0; t < 160; ++t) m = walk(solids, shape, turned_by(-kPi / 2), {}, m, heading(-kPi / 2) * gait.walk, false, gait);
        CHECK(m.position.y > 1.05f && m.grounded, "%s climbed the ramp to %.2f m at x %.2f", id, m.position.y, m.position.x);
    }
}

// Comes down between the side of a doorway and a bell that stands in it, with the lintel right above.
// Nobody may end up hanging there with the head in the lintel.
void nobody_hangs_in_a_doorway() {
    std::vector<SolidShape> shapes = all_shapes();
    const ShapeId hunter = ShapeId(shapes.size());
    shapes.push_back({SolidShape::Kind::kCylinder, {0.6f, 1.75f, 0.6f}});
    Solids solids({{{SolidShape::Kind::kBox, {20, 1, 20}}, {{0, -1, 0}, {}}, Material::kStone},
                   {{SolidShape::Kind::kBox, {1.3f, 0.76f, 0.4f}}, {{0, 2.3f, 0}, {}}, Material::kStone},
                   {{SolidShape::Kind::kBox, {3, 3, 0.4f}}, {{-2.14f, 0, 0}, {}}, Material::kStone}}, shapes);
    Body bell;
    bell.id = 1;
    bell.shape = ShapeId(find_form("hand-bell"));
    bell.pose = {{0.024f, 0, -0.132f}, turned_by(0.956f)};
    solids.bodies() = {bell};
    const Gait gait;
    Random random;
    int caught = 0;
    for (int run = 0; run < 80; ++run) {
        Motion m;
        m.position = {-0.348f + random.range(-0.01f, 0.01f), 0.53f + random.range(-0.02f, 0.02f), 0.1f + random.range(-0.03f, 0.03f)};
        m.velocity = {-0.38f, -0.47f, 0.12f};
        float3 way;
        for (int t = 0; t < 400; ++t) {
            if (t % 15 == 0) way = normalize(float3(random.range(-0.8f, 0.2f), 0, random.range(-1.15f, -0.15f))) * gait.walk;
            m = walk(solids, hunter, {}, {}, m, way, false, gait);
        }
        float furthest = 0;
        for (int k = 0; k < 8 && furthest < 0.5f; ++k) {
            Motion out = m;
            for (int t = 0; t < 120; ++t) out = walk(solids, hunter, {}, {}, out, heading(float(k) * kPi / 4) * gait.walk, t % 30 == 5, gait);
            furthest = max(furthest, length(out.position - m.position));
        }
        caught += furthest < 0.5f;
    }
    CHECK(caught == 0, "could not get away %d of 80 times", caught);
}

void locked_props_sit_flush() {
    const std::vector<SolidShape> shapes = all_shapes();
    const Map map = make_plaza();
    const Solids solids(map.solids, shapes);
    for (int form : forms_of(MapId::kVillage)) {
        const char* name = form_table()[size_t(form)].id;
        Pose rest;
        // Flat ground.
        CHECK(find_rest(solids, ShapeId(form), {{-1.5f, 0.05f, -3.5f}, turned_by(0.4f)}, {}, rest) && abs(rest.position.y) < 0.004f, "%s rests at %.4f", name, rest.position.y);
        // Half way up the ramp it must lean with it. Walking there leaves it upright, on its uphill edge.
        const float3 size = form_table()[size_t(form)].size;
        const float reach = 0.5f * length(float2(size.x, size.z));
        CHECK(find_rest(solids, ShapeId(form), {{11.1f, 0.531f + 0.38f * reach, 1.5f}, turned_by(0.4f)}, {}, rest), "%s found no floor on the ramp", name);
        const float3 up = rotate(rest.turn, {0, 1, 0}), slope = normalize(float3(-1.1f, 2.9f, 0));
        const bool wide = max(size.x, size.z) > 1.8f;  // Hangs over the side of the ramp.
        CHECK(wide || dot(up, slope) > 0.9995f, "%s leans to %.2f %.2f %.2f", name, up.x, up.y, up.z);
        const float height = dot(rest.position - float3(12.6f, 1.1f, 1.5f), slope);
        CHECK(wide || abs(height) < 0.006f, "%s floats %.4f above the ramp", name, height);
        CHECK(deepest(solids, ShapeId(form), rest) < 0.03f, "%s clips %.3f into something", name, deepest(solids, ShapeId(form), rest));
    }
    // A crate close to the tavern wall, nearly square to it, ends up flat against it.
    const int crate = find_form("bread-crate");
    Pose rest;
    const float half = form_table()[size_t(crate)].size.z / 2;
    CHECK(find_rest(solids, ShapeId(crate), {{-9 + half + 0.09f, 0.02f, 3.0f}, turned_by(kPi / 2 + 0.2f)}, {}, rest), "no floor by the wall");
    CHECK(abs(rest.position.x - (-9 + half)) < 0.01f, "the crate stopped %.3f m from the wall", rest.position.x + 9 - half);
}

void growing_makes_room_but_not_through_walls() {
    const std::vector<SolidShape> shapes = all_shapes();
    const Map map = make_plaza();
    const Solids solids(map.solids, shapes);
    Random random;
    const ShapeId tiny = ShapeId(find_form("olive-oil-bottle"));
    int fitted = 0, tried = 0;
    for (int form : forms_of(MapId::kVillage)) {
        for (int k = 0; k < 60; ++k) {
            // Right up against the tavern's east wall, on either side of it.
            const bool inside = k & 1;
            float3 at(inside ? -9.4f - 0.12f : -9 + 0.12f, inside ? 0.06f : 0.02f, random.range(1.8f, 4.0f));
            if (!solids.fits(tiny, {at, {}}, {})) continue;
            ++tried;
            const Quat turn = turned_by(random.range(0, 6.2f));
            float3 moved = at;
            if (!make_room(solids, ShapeId(form), turn, {}, moved, 1.6f)) continue;
            ++fitted;
            CHECK(inside == (moved.x < -9.2f), "%s came out on the other side of the wall", form_table()[size_t(form)].id);
            CHECK(deepest(solids, ShapeId(form), {moved, turn}) < 0.012f, "%s still clips", form_table()[size_t(form)].id);
        }
    }
    CHECK(tried > 900 && fitted > tried * 9 / 10, "%d of %d found room", fitted, tried);
}

void rays_hit_what_they_should() {
    const std::vector<SolidShape> shapes = all_shapes();
    Solids solids({{{SolidShape::Kind::kBox, {60, 1, 60}}, {{0, -1, 0}, {}}, Material::kWood}}, shapes);
    for (size_t i = 0; i < shapes.size(); ++i) {
        Body b;
        b.id = 7;
        b.shape = ShapeId(i);
        b.pose = {{3, 0, -4}, {}};
        solids.bodies() = {b};
        const float3 from(3, shapes[i].size.y * 0.5f, 4);
        RayHit hit;
        CHECK(solids.ray(from, {0, 0, -1}, 50, {}, hit) && hit.body == 7 && abs(hit.distance - (8 - shapes[i].size.z / 2)) < 0.01f, "%s hit at %.3f", form_table()[i].id, hit.distance);
        CHECK(hit.normal.z > 0.94f, "%s normal %.2f %.2f %.2f", form_table()[i].id, hit.normal.x, hit.normal.y, hit.normal.z);
        const float beside = shapes[i].size.x / 2 + 0.01f;
        CHECK(!solids.ray(from + float3(beside, 0, 0), {0, 0, -1}, 50, {}, hit), "%s was hit beside its edge", form_table()[i].id);
        Skip skip;
        skip.self = 7;
        CHECK(!solids.ray(from, {0, 0, -1}, 50, skip, hit), "skipping did not work");
    }
    RayHit hit;
    CHECK(solids.ray({9, 2, 9}, {0, -1, 0}, 5, {}, hit) && hit.body == 0 && hit.material == Material::kWood && abs(hit.distance - 2) < 1e-3f, "floor at %.3f", hit.distance);
}

// A pyramid 2 m wide and 2 m high, turned a quarter and standing at (5, 0, 0), with a railing in front of it.
void shapes_made_of_corners_are_solid_where_they_are_drawn() {
    StaticSolid pyramid{{SolidShape::Kind::kHull, {2, 2, 2}}, {{5, 0, 0}, turned_by(kPi / 2)}, Material::kMetal};
    pyramid.hull = std::make_shared<const Hull>(std::vector<float3>{{-1, 0, -1}, {1, 0, -1}, {1, 0, 1}, {-1, 0, 1}, {0, 2, 0}});
    StaticSolid railing{{SolidShape::Kind::kBox, {0.1f, 1, 4}}, {{2, 0, 0}, {}}, Material::kWood, true};
    const Solids solids({pyramid, railing}, all_shapes());
    // The same pyramid again, as the second part of another map. It must not be taken for the first part.
    const Solids others({railing, pyramid}, all_shapes());
    RayHit hit;
    CHECK(others.ray({3, 1, 0}, {1, 0, 0}, 10, {}, hit) && hit.material == Material::kMetal, "a shape that two maps share is made of the wrong thing");
    CHECK(solids.ray({3, 1, 0}, {1, 0, 0}, 10, {}, hit) && abs(hit.distance - 1.5f) < 0.01f && hit.material == Material::kMetal, "the slope was hit after %.3f m", hit.distance);
    CHECK(abs(hit.normal.x + 0.8944f) < 0.01f && abs(hit.normal.y - 0.4472f) < 0.01f, "the slope faces %.2f %.2f %.2f", hit.normal.x, hit.normal.y, hit.normal.z);
    CHECK(!solids.ray({3, 1.6f, 0.5f}, {1, 0, 0}, 10, {}, hit), "the air beside the tip is solid");
    CHECK(solids.ray({0, 0.5f, 0}, {1, 0, 0}, 10, {}, hit) && hit.see_through && abs(hit.distance - 1.95f) < 0.01f, "the railing was not there");
    CHECK(solids.shot({0, 0.5f, 0}, {1, 0, 0}, 10, {}, hit) && !hit.see_through && abs(hit.distance - 4.25f) < 0.01f, "a shot through the railing ended after %.3f m", hit.distance);
    CHECK(!solids.shot({0, 0.5f, 1.5f}, {1, 0, 0}, 10, {}, hit), "a railing stopped a shot");
}

// Poker chips right above a leaning board, in a place where the physics library once overlooked it and they sank in.
void small_things_stay_on_a_slope() {
    const Solids solids({{{SolidShape::Kind::kBox, {2.4f, 0.16f, 7.6158f}}, {{22.2f, -1.6471f, -13.437f}, {-0.2011f, 0, 0, 0.9796f}}, Material::kStone}}, all_shapes());
    ShapeId chips = 0;
    while (std::string(form_table()[chips].id) != "poker-chips") ++chips;
    int through = 0;
    for (int i = 0; i < 80; ++i) {
        const Pose from{{21.1751518f, -0.1934f + float(i) * 0.0001f, -10.6350269f}, {0, -0.980512619f, 0, -0.19645609f}};
        SweepHit hit;
        through += !solids.sweep(chips, from, {0, -0.322f, 0}, {}, hit) || hit.distance > 0.01f;
    }
    CHECK(through == 0, "poker chips sank through the board %d times", through);
}

void weapons_make_sense() {
    for (const Weapon& w : weapon_table()) {
        CHECK(w.shots_per_minute > 0 && w.damage >= w.far_damage, "%s", w.id);
        CHECK((w.slot() == WeaponSlot::kMelee) == (w.magazine == 0) && (w.slot() == WeaponSlot::kMelee) == (w.swing_reach > 0), "%s", w.id);
        float widest = 0;
        for (uint32_t seed = 0; seed < 500; ++seed)
            for (int p = 0; p < w.pellets; ++p) widest = max(widest, length(scatter(2, seed, p)));
        CHECK(widest <= 2 && widest > 1.9f, "%s scatters to %.2f", w.id, widest);
    }
    CHECK(allowed(Loadout{}), "the default loadout is not allowed");
    CHECK(!allowed(Loadout{{4, 0, 5}}), "a sidearm was allowed as the primary");
}

}  // namespace

int main() {
    every_form_can_walk_and_jump();
    nobody_gets_through_walls();
    stairs_and_ramps_can_be_climbed();
    nobody_hangs_in_a_doorway();
    locked_props_sit_flush();
    growing_makes_room_but_not_through_walls();
    rays_hit_what_they_should();
    shapes_made_of_corners_are_solid_where_they_are_drawn();
    small_things_stay_on_a_slope();
    weapons_make_sense();
    return report();
}
