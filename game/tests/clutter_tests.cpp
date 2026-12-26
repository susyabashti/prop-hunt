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
    for (const Clutter::Knock& k : knocks) CHECK(k.speed >= 0.8f && k.speed < 20 && k.grams > 0, "a knock at %g m/s, %g g", k.speed, k.grams);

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

void a_busy_match_is_cheap() {
    ClutterPlan plan;
    plan.kinds = some_kinds();
    for (int i = 0; i < 200; ++i) plan.things.push_back({i % 6, {{-9 + float(i % 20) * 0.9f, 0, -8 + float(i / 20) * 1.7f}, turned_by(float(i))}});
    Clutter c(room(), plan);
    std::vector<Clutter::Mover> movers;
    for (uint32_t i = 0; i < 260; ++i) movers.push_back({i + 1, i < 8 ? kHunter : kBarrel, {{-10 + float(i % 20) * 1.05f, 0, -10 + float(i / 20) * 1.6f}, {}}, i < 8});
    double total = 0, worst = 0;
    for (int n = 0; n < 1200; ++n) {
        for (size_t i = 0; i < 16; ++i) {
            const float along = float(n) / 60 * (0.4f + 0.05f * float(i)), wide = 3 + 0.5f * float(i);
            movers[i].pose.position = {wide * ph::sin(along + float(i)), 0, wide * ph::cos(along + float(i))};
        }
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
    a_busy_match_is_cheap();
    the_files_are_checked();
    return report();
}
