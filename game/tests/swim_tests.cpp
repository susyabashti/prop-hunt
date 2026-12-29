// Checks on swimming: who floats, how to dive and to get out again, and that nobody shoots with the head under water.
#include <vector>

#include "check.h"
#include "render/water.h"
#include "scene/map_scene.h"
#include "sim/actor.h"
#include "sim/map.h"
#include "sim/swim.h"

using namespace ph;

namespace {

constexpr float kLevel = -0.24f;

StaticSolid block(float3 lo, float3 hi) { return {{SolidShape::Kind::kBox, hi - lo}, {{(lo.x + hi.x) / 2, lo.y, (lo.z + hi.z) / 2}, {}}, Material::kStone}; }

// A pool from z = 0 to -10, three metres deep, with a deck in front and behind, and steps at its side.
std::vector<StaticSolid> pool() {
    std::vector<StaticSolid> s = {block({-20, -4, -30}, {90, -3, 20}), block({-20, -3, 0}, {20, 0, 20}), block({-20, -3, -30}, {20, 0, -10}), block({-20, -3, -10}, {-6, 0, 0})};
    for (int i = 0; i < 14; ++i) s.push_back(block({4 + float(i) * 0.3f, -3, -10}, {4.3f + float(i) * 0.3f, -3 + 0.2f * float(i + 1), 0}));
    s.push_back(block({8.2f, -3, -10}, {90, 0, 0}));
    return s;
}

struct Swimmer {
    Solids solids{pool(), match_shapes(), {{{-6, -3, -10}, {8.2f, kLevel, 0}}}};
    Rules rules;
    Actor a;
    Input in;
    std::vector<Event> heard;

    explicit Swimmer(int form = -1, float3 at = {0, -1, -5}) {
        a.team = form < 0 ? Team::kHunters : Team::kProps;
        a.form = int16_t(form);
        a.alive = true;
        if (form < 0) give_weapons(a, {});
        a.motion.position = at;
    }
    void step(float seconds) {
        for (int i = 0; i < ticks(seconds); ++i) step_actor(a, in, {solids, rules, Stage::kHunt}, heard);
    }
    float y() const { return a.motion.position.y; }
    int count(What what) const {
        int n = 0;
        for (const Event& e : heard) n += e.what == what;
        return n;
    }
};

void hunters_float_and_dive() {
    Swimmer s;
    s.step(4);
    const float floats = kLevel - 1.75f * Swim().hunter;
    CHECK(std::abs(s.y() - floats) < 0.05f, "it floats at %.2f instead of %.2f", double(s.y()), double(floats));
    CHECK(hunter_eye(s.a).at.y > kLevel + 0.1f, "the eye is at %.2f", double(hunter_eye(s.a).at.y));
    s.in.buttons = kFire;
    s.step(0.1f);
    CHECK(s.count(What::kShot) > 0, "nobody shoots while floating");
    s.in.buttons = kSlide;
    s.step(3);
    CHECK(s.y() < -2.95f, "after diving for three seconds it is at %.2f", double(s.y()));
    const int before = s.count(What::kShot);
    s.in.buttons = kSlide | kFire;
    s.step(1);
    CHECK(s.count(What::kShot) == before, "a weapon fires under water");
    s.in.buttons = 0;
    s.step(4);
    CHECK(std::abs(s.y() - floats) < 0.05f, "it came up to %.2f", double(s.y()));
}

void everybody_gets_out() {
    for (int form = -1; form < int(form_table().size()); ++form) {
        Swimmer over(form);
        over.step(3);
        over.in.set_move({0, 1});
        over.in.buttons = kJump;
        over.step(6);
        CHECK(over.y() > -0.05f, "%s does not get out over the edge, it is at %.2f", form < 0 ? "a Hunter" : form_table()[size_t(form)].id, double(over.y()));
        Swimmer steps(form);
        steps.step(3);
        steps.in.set_move({1, 0});
        steps.step(8);
        const bool low = form >= 0 && form_table()[size_t(form)].size.y < 0.3f;  // Too small to reach over the last step without a jump.
        CHECK(low || steps.y() > -0.3f, "%s does not get out by the steps, it is at %.2f", form < 0 ? "a Hunter" : form_table()[size_t(form)].id, double(steps.y()));
    }
}

void a_fall_is_caught() {
    Swimmer s(-1, {0, 3.4f, -5});
    float lowest = 0;
    for (int i = 0; i < 300; ++i) s.step(1.f / 60), lowest = min(lowest, s.y());
    CHECK(lowest < -1.8f && lowest > -2.99f, "from the board it goes down to %.2f", double(lowest));
    CHECK(s.count(What::kLand) == 1 && s.heard.front().at.y > kLevel - 0.5f, "it is heard to land %d times, first at %.2f", s.count(What::kLand), double(s.heard.empty() ? 0 : s.heard.front().at.y));
}

void strokes_are_heard() {
    Swimmer s(-1, {0, -1, -9});
    s.step(2);
    s.heard.clear();
    s.in.set_move({0, -1});
    s.step(2);
    const int strokes = s.count(What::kFootstep);
    CHECK(strokes >= 2 && strokes <= 5, "%d strokes in two seconds", strokes);
    s.in.buttons = kSlide;
    s.in.set_move({0, 0});
    s.step(1);
    s.heard.clear();
    s.in.set_move({0, 1});
    s.step(2);
    CHECK(s.count(What::kFootstep) == 0, "a diver is heard %d times", s.count(What::kFootstep));
}

void props_hide_in_it() {
    Swimmer s(0);
    s.in.buttons = kSlide;
    s.step(3);
    s.in.buttons = kSlide | kLock;
    s.step(0.1f);
    s.in.buttons = 0;
    s.step(2);
    CHECK(s.a.locked && s.y() < -2.95f, "locked on the floor it is at %.2f", double(s.y()));
}

void shallow_water_is_waded_through() {
    Swimmer s(-1, {0, 0.05f, 5});
    s.in.set_move({0, -1});
    s.step(1);
    CHECK(length(s.a.motion.velocity) > 4, "on land it goes %.2f m/s", double(length(s.a.motion.velocity)));
}

// The formulas in render/water.h, which the shaders share.
void it_looks_like_water() {
    const float3 lo(0, -3, 0), hi(4, 0, 4);
    CHECK(std::fabs(water_between({2, 2, 2}, {2, -3, 2}, lo, hi) - 3) < 1e-3f, "from above, straight down");
    CHECK(std::fabs(water_between({1, -1, 2}, {3, -1, 2}, lo, hi) - 2) < 1e-3f, "both ends in it");
    CHECK(std::fabs(water_between({-5, -1, 2}, {9, -1, 2}, lo, hi) - 4) < 1e-3f, "through a porthole and out again");
    CHECK(water_between({-5, 1, 2}, {9, 1, 2}, lo, hi) == 0 && water_between({2, 5, 2}, {2, 1, 2}, lo, hi) == 0, "past it");
    CHECK(water_mirrors(1, false) < 0.03f && water_mirrors(0.05f, false) > 0.7f, "a mirror only at a slant");
    CHECK(water_mirrors(1, true) < 0.03f && water_mirrors(0.6f, true) == 1, "from below there is a round window");
    // The sun is drawn into lines, but there is no more of it than before.
    for (float deep : {0.3f, 1.2f, 2.8f}) {
        float sum = 0, most = 0;
        constexpr int kSide = 150;
        for (int i = 0; i < kSide * kSide; ++i) {
            const float net = water_net({float(i % kSide) * 0.08f, float(i / kSide) * 0.08f}, 3, deep);
            sum += net, most = max(most, net);
        }
        CHECK(sum / (kSide * kSide) > 0.75f && sum / (kSide * kSide) < 1.2f, "%.1f m down it is %.2f times as bright", double(deep), double(sum / (kSide * kSide)));
        CHECK(deep < 1 || most > 2.5f, "%.1f m down the brightest line is only %.2f", double(deep), double(most));
    }
}

// Pools whose boxes lie half inside each other are drawn without any water twice.
void pools_are_put_together() {
    MapFile map;
    map.rules.lo = {-10, -4, -10}, map.rules.hi = {10, 4, 10};
    map.rules.solids = {block({-10, -4, -10}, {10, -3, 10})};
    map.rules.hunter_spawns = {{}};
    map.rules.waters = {{{-9, -3, -7}, {1.5f, 0, 2}}, {{-1.5f, -3, -2}, {9, 0, 7}}};
    Scene scene;
    std::string error;
    CHECK(load_map_scene("nowhere", map, scene, error), "%s", error.c_str());
    float much = 0;
    for (const Aabb& a : scene.waters) {
        much += (a.hi.x - a.lo.x) * (a.hi.z - a.lo.z) * (a.hi.y - a.lo.y);
        for (const Aabb& b : scene.waters)
            CHECK(&a == &b || a.hi.x <= b.lo.x || b.hi.x <= a.lo.x || a.hi.z <= b.lo.z || b.hi.z <= a.lo.z, "two boxes share water");
    }
    CHECK(std::fabs(much - 3 * (2 * 10.5f * 9 - 3 * 4)) < 0.01f, "together they hold %.2f", double(much));
    CHECK(scene.waters.size() <= PH_MAX_WATERS, "%zu boxes", scene.waters.size());
}

}  // namespace

int main() {
    it_looks_like_water();
    pools_are_put_together();
    hunters_float_and_dive();
    everybody_gets_out();
    a_fall_is_caught();
    strokes_are_heard();
    props_hide_in_it();
    shallow_water_is_waded_through();
    return report();
}
