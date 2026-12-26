// Checks the small loose things: that they lie still, make way for whoever comes, come to rest, and give no Prop away.
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>

#include "check.h"
#include "play/clutter.h"

using namespace ph;

namespace {

enum Kinds { kApple, kCoin, kBook, kLeaf, kMug, kPumpkin };

std::vector<ClutterKind> some_kinds() {
    using Shape = ClutterKind::Shape;
    return {
        {"apple", "", Shape::kBall, {0.08f, 0.08f, 0.08f}, 180, Material::kWood, false},
        {"coin", "", Shape::kCylinder, {0.03f, 0.003f, 0.03f}, 8, Material::kMetal, false},
        {"book", "", Shape::kBox, {0.15f, 0.03f, 0.21f}, 400, Material::kWood, false},
        {"leaf", "", Shape::kBox, {0.08f, 0.004f, 0.06f}, 1, Material::kFabric, true},
        {"mug", "", Shape::kCylinder, {0.09f, 0.1f, 0.09f}, 350, Material::kCeramic, false},
        {"pumpkin", "", Shape::kBall, {0.3f, 0.3f, 0.3f}, 5000, Material::kWood, false},
    };
}

// A floor with walls around it, and a table.
std::vector<StaticSolid> room() {
    using Kind = SolidShape::Kind;
    std::vector<StaticSolid> r = {{{Kind::kBox, {24, 1, 24}}, {{0, -1, 0}, {}}}, {{Kind::kBox, {1.2f, 0.75f, 0.8f}}, {{4, 0, 0}, {}}, Material::kWood}};
    for (float s : {-1.f, 1.f}) {
        r.push_back({{Kind::kBox, {24, 3, 0.4f}}, {{0, 0, 12 * s}, {}}});
        r.push_back({{Kind::kBox, {0.4f, 3, 24}}, {{12 * s, 0, 0}, {}}});
    }
    return r;
}

ClutterPlan carpet() {
    ClutterPlan p;
    p.kinds = some_kinds();
    for (int i = 0; i < 48; ++i) {
        const float x = -4 + float(i % 12) * 0.35f, z = -0.5f + float(i / 12) * 0.33f;
        p.things.push_back({i % 5, {{x, 0, z}, turned_by(float(i))}});
    }
    p.things.push_back({kPumpkin, {{1, 0, 0}, {}}});
    p.things.push_back({kMug, {{4, 0.75f, 0}, {}}});
    p.things.push_back({kBook, {{4, 0.75f, 0.25f}, {}}});
    p.things.push_back({kBook, {{4, 0.78f, 0.25f}, turned_by(0.3f)}});
    return p;
}

const SolidShape kHunter{SolidShape::Kind::kCapsule, {0.7f, 1.8f, 0.7f}};
const SolidShape kBarrel{SolidShape::Kind::kCylinder, {0.6f, 0.9f, 0.6f}};

bool same(const Pose& a, const Pose& b) { return length(a.position - b.position) < 1e-6f && std::abs(likeness(a.turn, b.turn)) > 0.999999f; }
bool well(const Pose& p) { return std::isfinite(p.position.x + p.position.y + p.position.z + p.turn.x + p.turn.y + p.turn.z + p.turn.w); }

float settle(Clutter& c, std::span<const Clutter::Mover> movers, float most = 15) {
    float t = 0;
    do c.update(1.f / 60, movers), t += 1.f / 60;
    while (c.stirring() > 0 && t < most);
    c.update(1.f / 60, movers);
    return t;
}
void nothing_fell_through(const Clutter& c, const char* when) {
    for (int i = 0; i < c.size(); ++i) {
        const Pose& p = c.pose(i);
        CHECK(well(p) && p.position.y > -0.31f && std::abs(p.position.x) < 12 && std::abs(p.position.z) < 12, "%s: %s %d is at %g %g %g", when, c.kind(i).id.c_str(), i, p.position.x, p.position.y, p.position.z);
        const float middle = p.position.y + rotate(p.turn, {0, c.kind(i).size.y * 0.5f, 0}).y;
        const float3 s = c.kind(i).size;
        CHECK(middle > min(s.x, min(s.y, s.z)) * 0.5f - 0.004f, "%s: %s %d sank into the floor, its middle is at %g", when, c.kind(i).id.c_str(), i, middle);
    }
}
// How deep the middle of the deepest thing is inside a round mover. Whoever walks may step on what is thinner than `thin`.
float deepest(const Clutter& c, float3 at, float radius, float height, float thin = 0) {
    float most = 0;
    for (int i = 0; i < c.size(); ++i) {
        if (c.kind(i).size.y < thin) continue;
        const float3 p = c.pose(i).position + rotate(c.pose(i).turn, {0, c.kind(i).size.y * 0.5f, 0});
        if (p.y - at.y < height) most = max(most, radius - length(float2(p.x - at.x, p.z - at.z)));
    }
    return most;
}

void they_lie_still() {
    const ClutterPlan plan = carpet();
    Clutter c(room(), plan);
    CHECK(c.size() == int(plan.things.size()), "%d things", c.size());
    // Someone walks by at a distance.
    for (int n = 0; n < 240; ++n) {
        const Clutter::Mover far{1, kHunter, {{-6 + float(n) * 0.05f, 0, 5}, {}}, true};
        c.update(1.f / 60, {&far, 1});
    }
    for (int i = 0; i < c.size(); ++i) CHECK(same(c.pose(i), plan.things[size_t(i)].pose) && !c.moved(i), "thing %d moved without a reason", i);
    CHECK(c.stirring() == 0 && c.take_knocks().empty(), "%d are awake", c.stirring());

    // Nor do they jump when something wakes them where they lie.
    Clutter woken(room(), plan);
    woken.burst({4, 0.8f, 0.6f}, 0.2f, 0.01f);
    woken.burst({-4, 0, -0.5f}, 9, 0.002f);
    settle(woken, {});
    for (int i = 0; i < woken.size(); ++i) {
        const float far = length(woken.pose(i).position - plan.things[size_t(i)].pose.position);
        CHECK(far < 0.02f, "%s %d slid %g m by itself", woken.kind(i).id.c_str(), i, far);
    }
}

void a_run_scatters_them() {
    for (const float rate : {30.f, 60.f, 144.f}) {
        for (const float speed : {1.5f, 5.f, 7.f}) {
            Clutter c(room(), carpet());
            size_t heard = 0;
            float fastest = 0, highest = 0, deep = 0;
            std::vector<Pose> last;
            for (int i = 0; i < c.size(); ++i) last.push_back(c.pose(i));
            Clutter::Mover m{1, kHunter, {{-6, 0, 0}, {}}, true};
            while (m.pose.position.x < 2.5f) {
                m.pose.position.x += speed / rate;
                c.update(1 / rate, {&m, 1});
                heard += c.take_knocks().size();
                for (int i = 0; i < c.size(); ++i) {
                    fastest = max(fastest, length(c.pose(i).position - last[size_t(i)].position) * rate);
                    highest = max(highest, i < 49 ? c.pose(i).position.y : 0.f);
                    last[size_t(i)] = c.pose(i);
                }
                deep = max(deep, deepest(c, m.pose.position, 0.35f, 1.5f, 0.02f));
            }
            const float rest = settle(c, {&m, 1});
            heard += c.take_knocks().size();
            nothing_fell_through(c, "after a run");
            int went = 0;
            float widest = 0;
            for (int i = 0; i < c.size(); ++i) {
                const float far = length(c.pose(i).position - carpet().things[size_t(i)].pose.position);
                went += far > 0.05f;
                widest = max(widest, far);
            }
            printf("  %3.0f frames, %g m/s: %d of %d went, up to %.1f m, %.1f m/s, %.2f m high, %.2f m deep, at rest after %.1f s, %zu knocks\n", double(rate), double(speed), went, c.size(), double(widest), double(fastest), double(highest), double(deep), double(rest), heard);
            CHECK(went >= 24, "only %d went", went);
            CHECK(widest < 10, "one went %g m", widest);
            CHECK(fastest < 14, "one flew at %g m/s", fastest);
            CHECK(rest < 9, "they still move after %g s", rest);
            CHECK(highest < 1.6f, "one flew %g m high", highest);
            CHECK(deep < 0.25f, "one was %g m deep in the Hunter", deep);
            CHECK(heard > 0, "nothing was heard");
            CHECK(same(c.pose(c.size() - 3), carpet().things[size_t(c.size() - 3)].pose), "the mug on the table moved");
        }
    }
}

// What stands on them must not give it away: whatever appears is treated alike, and nobody sees it happen.
void newcomers_make_no_stir() {
    for (const bool big : {false, true}) {
        const SolidShape shape = big ? SolidShape{SolidShape::Kind::kBox, {1.4f, 1.2f, 0.9f}} : kBarrel;
        Clutter a(room(), carpet()), b(room(), carpet());
        const Clutter::Mover one{7, shape, {{-2.5f, 0, 0}, turned_by(0.4f)}}, other{65001, shape, {{-2.5f, 0, 0}, turned_by(0.4f)}};
        a.update(1.f / 60, {}), b.update(1.f / 60, {});
        a.update(1.f / 60, {&one, 1}), b.update(1.f / 60, {&other, 1});
        CHECK(a.stirring() == 0 && a.take_knocks().empty(), "%d stir after something appeared", a.stirring());
        for (int i = 0; i < a.size(); ++i) CHECK(same(a.pose(i), b.pose(i)), "thing %d tells two movers apart", i);
        if (!big) CHECK(deepest(a, one.pose.position, 0.3f, 0.9f) < 0.005f, "one is %g m inside of it", deepest(a, one.pose.position, 0.3f, 0.9f));
        nothing_fell_through(a, "beside a newcomer");
        // It sways, as a Prop that waits does.
        std::vector<Pose> before;
        for (int i = 0; i < a.size(); ++i) before.push_back(a.pose(i));
        for (int n = 0; n < 200; ++n) {
            Clutter::Mover m = one;
            m.pose.turn = turned_by(0.4f + 0.01f * ph::sin(float(n) * 0.1f));
            m.pose.position.y += 0.002f * ph::sin(float(n) * 0.13f);
            a.update(1.f / 60, {&m, 1});
        }
        for (int i = 0; i < a.size(); ++i) CHECK(same(a.pose(i), before[size_t(i)]), "thing %d moved beside a Prop that waits", i);
        // What rolls against it stops there.
        a.shot({-6, 0.04f, 0}, {1, 0, 0}, 8, 3);
        settle(a, {&one, 1});
        if (!big) CHECK(deepest(a, one.pose.position, 0.3f, 0.9f) < 0.06f, "one rolled %g m into it", deepest(a, one.pose.position, 0.3f, 0.9f));
        // Then it is gone.
        settle(a, {});
        nothing_fell_through(a, "after it left");
    }
}

void a_prop_that_moves_shoves_them() {
    Clutter c(room(), carpet());
    Clutter::Mover m{9, kBarrel, {{-5, 0, 0}, {}}};
    for (int n = 0; n < 100; ++n) {
        m.pose.position.x += 3.f / 60;
        c.update(1.f / 60, {&m, 1});
    }
    settle(c, {&m, 1});
    nothing_fell_through(c, "after a Prop hopped through");
    CHECK(deepest(c, m.pose.position, 0.3f, 0.9f) < 0.03f, "one is still %g m inside of the Prop", deepest(c, m.pose.position, 0.3f, 0.9f));
    CHECK(c.stirring() == 0, "%d still stir", c.stirring());
}

void shots_and_bangs() {
    Clutter c(room(), carpet());
    c.update(1.f / 60, {});
    const int mug = c.size() - 3;
    c.shot({4, 0.8f, 3}, {0, 0, -1}, 10, 3);
    for (int n = 0; n < 8; ++n) c.update(1.f / 60, {});
    CHECK(c.moved(mug) || c.moved(mug + 1) || c.moved(mug + 2), "a shot moved nothing on the table");
    settle(c, {});
    const std::vector<Clutter::Knock> knocks = c.take_knocks();
    CHECK(!knocks.empty(), "what fell from the table was not heard");
    for (const Clutter::Knock& k : knocks) CHECK(k.speed >= 0.8f && k.speed < 20 && k.grams > 0 && !k.magazine, "a knock at %g m/s, %g g", k.speed, k.grams);

    c.reset();
    c.update(0, {});
    for (int i = 0; i < c.size(); ++i) CHECK(same(c.pose(i), carpet().things[size_t(i)].pose), "%d is not back at home", i);
    CHECK(c.stirring() == 0, "%d stir after the reset", c.stirring());

    c.burst({-2.5f, 0.1f, 0}, 3, 5);
    CHECK(c.stirring() > 20, "a bang only moved %d", c.stirring());
    const float rest = settle(c, {});
    CHECK(rest < 9, "a bang keeps them moving for %g s", rest);
    nothing_fell_through(c, "after a bang");
}

// The magazine of an AK-47: 19 cm long and curved. Empty, and with 20 rounds.
ClutterPlan magazines(int room) {
    ClutterPlan p = carpet();
    p.room = room;
    ClutterKind m{"magazine", "", ClutterKind::Shape::kHull, {0.028f, 0.185f, 0.145f}, 330, Material::kMetal, false};
    for (int i = 0; i < 7; ++i) {
        const float up = float(i) / 6, bow = 0.075f * up * up;
        for (float x : {-0.014f, 0.014f})
            for (float z : {-0.0725f, -0.0025f}) m.corners.push_back({x, 0.185f * up, z + bow});
    }
    p.kinds.push_back(m);
    m.grams = 660;
    p.kinds.push_back(m);
    return p;
}
constexpr int kEmptyOne = 6, kFullOne = 7;
float3 middle(const Pose& p) { return p.position + rotate(p.turn, {0, 0.0925f, 0}); }

void what_is_let_go_of_falls() {
    uint32_t dice = 77;
    const auto roll = [&] { return dice = dice * 1664525 + 1013904223, float(dice >> 8) / 8388608 - 1; };
    const float3 place(-2, 0, 5);
    float longest = 0, lowest = 9, highest = 0, widest = 0;
    int upright = 0;
    for (int n = 0; n < 200; ++n) {
        Clutter c(room(), magazines(4));
        const Clutter::Mover me{1, kHunter, {place, {}}, true};
        for (int i = 0; i < 20; ++i) c.update(1.f / 60, {&me, 1});
        CHECK(c.stirring() == 0 && !c.dropped(0), "something fell before anything was let go of");
        const float3 hand = place + float3(0, 1.4f, 0.3f);
        Clutter::Drop d{n % 2 ? kFullOne : kEmptyOne, {hand, unit(Quat{roll(), roll(), roll(), roll()})}, {roll() * 0.8f, roll() * 0.8f, 0.5f + roll() * 0.8f}, {roll() * 8, roll() * 8, roll() * 8}, place + float3(0, 1.6f, 0)};
        const float up = d.velocity.y, high = hand.y + rotate(d.pose.turn, {0, 0.0925f, 0}).y;
        CHECK(c.drop(d) == 0 && c.dropped(0) && same(*c.dropped(0), d.pose), "it does not begin where it was let go of");
        float t = 0, landed = 0, hop = 0;
        while (t < 6) {
            c.update(1.f / 60, {&me, 1}), t += 1.f / 60;
            const float y = middle(*c.dropped(0)).y;
            if (!landed && !c.knocks().empty()) landed = t;
            // It turns about the centre of its weight, which is a little beside its middle.
            if (!landed) CHECK(std::abs(y - (high + up * t - 4.9f * t * t)) < 0.05f + 0.25f * t, "after %g s it is %g m high and not in free fall", t, y);
            else hop = max(hop, y);
            if (landed && c.stirring() == 0) break;
        }
        // Fallen from a hand, that takes half a second.
        CHECK(landed > 0.3f && landed < 0.75f, "it landed after %g s", landed);
        const std::vector<Clutter::Knock> knocks = c.take_knocks();
        CHECK(!knocks.empty() && knocks[0].speed > 2 && knocks[0].material == Material::kMetal && knocks[0].magazine, "nobody hears it land");
        const Pose rest = *c.dropped(0);
        const float lies = middle(rest).y;
        CHECK(well(rest) && lies > 0.012f && lies < 0.1f, "it lies at %g m", lies);
        upright += lies > 0.05f;
        longest = max(longest, t), lowest = min(lowest, hop), highest = max(highest, hop), widest = max(widest, length(float2(rest.position.x - hand.x, rest.position.z - hand.z)));
        // It stays, whoever stands beside it.
        for (int i = 0; i < 600; ++i) c.update(1.f / 60, {&me, 1});
        CHECK(same(*c.dropped(0), rest), "it moved while it lay there");
    }
    printf("  let go of 200 times: at rest after %.1f s at most, up to %.2f m high again, up to %.1f m away, %d stand on an end\n", double(longest), double(highest), double(widest), upright);
    CHECK(longest < 4 && highest > 0.08f && highest < 0.6f && widest < 2.5f && upright < 20, "that is not how steel falls");
}

void what_was_let_go_of_stays_out_of_the_way() {
    const auto at = [](float3 p) { return Clutter::Drop{kEmptyOne, {p, {}}, {}, {0, 0, 3}, p}; };
    Clutter c(room(), magazines(3));
    for (int n = 0; n < 5; ++n) {
        CHECK(c.drop(at({-6 + float(n), 1, 6})) == n % 3, "it took the wrong place");
        settle(c, {});
    }
    for (int n = 0; n < 3; ++n) CHECK(c.dropped(n) && std::abs(c.dropped(n)->position.x - (n < 2 ? -3 + float(n) : -4.f)) < 0.6f, "not the oldest made room");
    // Running over them moves some a little. Walking players and Props are not stopped by anything here, because it only reads where they are.
    float most = 0;
    int caught = 0;
    for (int n = 0; n < 40; ++n) {
        Clutter::Mover runner{1, kHunter, {{-8, 0, 6 - 0.4f + 0.02f * float(n)}, {}}, true};
        std::vector<Pose> before;
        for (int i = 0; i < 3; ++i) before.push_back(*c.dropped(i));
        for (int i = 0; i < 100; ++i) runner.pose.position.x += 6.5f / 60, c.update(1.f / 60, {&runner, 1});
        settle(c, {});
        for (int i = 0; i < 3; ++i) {
            const float far = length(c.dropped(i)->position - before[size_t(i)].position);
            most = max(most, far), caught += far > 0.05f;
        }
    }
    printf("  40 runs over them moved one %d times, by %.1f m at most\n", caught, double(most));
    CHECK(caught > 0 && most < 5, "feet caught one %d times and sent it %g m", caught, most);

    // Not through a wall, however close someone stands to it.
    c.reset();
    for (int n = 0; n < 3; ++n) CHECK(!c.dropped(n), "one is left from the last round");
    c.drop({kFullOne, {{0, 1.3f, 11.95f}, {}}, {0, 0, 5}, {}, {0, 1.6f, 11.4f}});
    settle(c, {});
    CHECK(c.dropped(0)->position.z < 11.8f && c.dropped(0)->position.y > -0.05f, "it fell through the wall, to %g", c.dropped(0)->position.z);

    // The same beside a Prop and the object that it copies, and whoever appears there finds it beside them.
    Clutter a(room(), magazines(3)), b(room(), magazines(3));
    const Clutter::Mover one{7, kBarrel, {{-2.5f, 0, 6}, {}}}, other{65001, kBarrel, {{-2.5f, 0, 6}, {}}};
    for (int i = 0; i < 30; ++i) a.update(1.f / 60, {&one, 1}), b.update(1.f / 60, {&other, 1});
    a.drop(at({-2.45f, 1.2f, 6.1f})), b.drop(at({-2.45f, 1.2f, 6.1f}));
    settle(a, {&one, 1}), settle(b, {&other, 1});
    CHECK(same(*a.dropped(0), *b.dropped(0)), "it tells two movers apart");
    a.update(1.f / 60, {});
    settle(a, {});
    CHECK(a.dropped(0)->position.y < 0.1f, "it still hangs in the air where the barrel was");

    // It sinks. An apple does not.
    std::vector<StaticSolid> pond = room();
    pond.push_back({{SolidShape::Kind::kCylinder, {3, 0.5f, 3}}, {{-6, 0, -6}, {}}, Material::kWater});
    Clutter wet(pond, magazines(1));
    wet.drop(at({-6, 1.2f, -6}));
    const float t = settle(wet, {});
    const auto knocks = wet.take_knocks();
    CHECK(middle(*wet.dropped(0)).y < 0.1f && t < 5, "it lies on the water, at %g", wet.dropped(0)->position.y);
    CHECK(!knocks.empty() && knocks[0].material == Material::kWater && !knocks[0].magazine && std::abs(knocks[0].at.y - 0.5f) < 0.01f, "no splash");
}

void a_busy_match_is_cheap() {
    ClutterPlan plan = magazines(48);
    plan.things.clear();
    for (int i = 0; i < 200; ++i) plan.things.push_back({i % 6, {{-9 + float(i % 20) * 0.9f, 0, -8 + float(i / 20) * 1.7f}, turned_by(float(i))}});
    Clutter c(room(), plan);
    for (int i = 0; i < 40; ++i) c.drop({kEmptyOne, {{-9 + float(i % 10) * 2, 1, -9 + float(i / 10) * 4}, {}}, {}, {2, 0, 3}, {-9 + float(i % 10) * 2, 1, -9 + float(i / 10) * 4}});
    std::vector<Clutter::Mover> movers;
    for (uint32_t i = 0; i < 260; ++i) movers.push_back({i + 1, i < 8 ? kHunter : kBarrel, {{-10 + float(i % 20) * 1.05f, 0, -10 + float(i / 20) * 1.6f}, {}}, i < 8});
    double total = 0, worst = 0;
    for (int n = 0; n < 1200; ++n) {
        for (size_t i = 0; i < 16; ++i) {
            const float along = float(n) / 60 * (0.4f + 0.05f * float(i)), wide = 3 + 0.5f * float(i);
            movers[i].pose.position = {wide * ph::sin(along + float(i)), 0, wide * ph::cos(along + float(i))};
        }
        if (n % 60 == 0) c.drop({kFullOne, {movers[0].pose.position + float3(0, 1.3f, 0.3f), {}}, {}, {2, 0, 3}, movers[0].pose.position + float3(0, 1.6f, 0)});
        const auto start = std::chrono::steady_clock::now();
        c.update(1.f / 60, movers);
        const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
        if (n == 0) printf("  first frame %.2f ms\n", ms);
        else total += ms, worst = std::max(worst, ms);
    }
    nothing_fell_through(c, "in a busy match");
    CHECK(total / 1199 < 10, "a frame takes %.2f ms", total / 1199);
    printf("  a busy frame takes %.3f ms, the slowest %.2f ms, %d stir\n", total / 1199, worst, c.stirring());
}

void the_files_are_checked() {
    const std::string folder = (std::filesystem::temp_directory_path() / "clutter_tests").string();
    std::filesystem::remove_all(folder);
    std::filesystem::create_directories(folder + "/clutter");
    std::filesystem::create_directories(folder + "/maps/village");
    const auto write = [&](const char* name, const std::string& text) { std::ofstream(folder + "/" + name) << text; };
    ClutterPlan p;
    std::string error;
    CHECK(load_clutter(folder, MapId::kVillage, p, error) && p.things.empty(), "a map without things: %s", error.c_str());

    const std::string apple = R"({"id": "apple", "model": "apple.glb", "shape": "ball", "size": [0.08, 0.08, 0.08], "grams": 180, "material": "wood"})";
    const std::string leaf = R"({"id": "leaf", "model": "leaf.glb", "shape": "box", "size": [0.08, 0.004, 0.06], "grams": 1, "material": "fabric", "flutters": true})";
    const auto kinds = [&](const std::string& list) { write("clutter/clutter.json", R"({"format": 1, "kinds": [)" + list + "]}"); };
    const auto things = [&](const std::string& list) { write("maps/village/clutter.json", R"({"format": 1, "things": [)" + list + "]}"); };
    kinds(apple + "," + leaf);
    things(R"({"id": "leaf", "at": [1, 0, 2], "yaw": 90}, {"id": "apple", "at": [1, 2, 3], "turn": [0, 0, 0, 1]})");
    CHECK(load_clutter(folder, MapId::kVillage, p, error), "%s", error.c_str());
    CHECK(p.kinds.size() == 2 && p.things.size() == 2 && p.things[0].kind == 1 && p.kinds[1].flutters && !p.kinds[0].flutters && p.kinds[0].model == folder + "/clutter/apple.glb", "the files were read wrong");
    if (p.things.size() == 2) CHECK(same(p.things[0].pose, {{1, 0, 2}, turned_by(kPi / 2)}) && p.things[1].pose.position.y == 2, "the places were read wrong");

    const auto refused = [&](const char* word) {
        CHECK(!load_clutter(folder, MapId::kVillage, p, error) && error.find(word) != std::string::npos, "expected \"%s\", got \"%s\"", word, error.c_str());
        error.clear();
    };
    things(R"({"id": "pear", "at": [1, 0, 2]})"), refused("not in the list");
    things(R"({"id": "leaf", "at": [1, 0]})"), refused("place");
    things(R"({"id": "leaf", "at": [1, 0, 2], "turn": [0, 0, 0, 3]})"), refused("rotation");
    things(R"({"id": "leaf", "at": [1, 0, 2]})");
    kinds(R"({"id": "leaf", "model": "leaf.glb", "shape": "cone"})"), refused("shape");
    kinds(R"({"id": "leaf", "model": "leaf.glb", "shape": "box", "size": [9, 1, 1]})"), refused("size");
    kinds(R"({"id": "leaf", "model": "leaf.glb", "shape": "box", "size": [0.1, 0.1, 0.1], "material": "fabric"})"), refused("weight");
    kinds(R"({"id": "leaf", "model": "leaf.glb", "shape": "box", "size": [0.1, 0.1, 0.1], "grams": 5, "material": "cheese"})"), refused("material");
    kinds("{"), refused("clutter.json");
    std::filesystem::remove(folder + "/clutter/clutter.json"), refused("missing");
    kinds(leaf);
    std::string many;
    for (int i = 0; i < 201; ++i) many += std::string(i ? "," : "") + R"({"id": "leaf", "at": [1, 0, 2]})";
    things(many), refused("more than");
    std::filesystem::remove_all(folder);
}

}  // namespace

int main() {
    they_lie_still();
    a_run_scatters_them();
    newcomers_make_no_stir();
    a_prop_that_moves_shoves_them();
    shots_and_bangs();
    what_is_let_go_of_falls();
    what_was_let_go_of_stays_out_of_the_way();
    a_busy_match_is_cheap();
    the_files_are_checked();
    return report();
}
