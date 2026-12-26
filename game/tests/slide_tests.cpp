// Checks on a Hunter's slide: how far it goes, what slopes do to it, what may be done meanwhile and that nobody
// gets anywhere sooner by sliding all the time.
#include <cstring>
#include <vector>

#include "check.h"
#include "sim/actor.h"
#include "sim/map.h"

using namespace ph;

namespace {

// A Hunter alone in the world, looking along -Z.
struct Runner {
    Solids solids;
    Rules rules;
    Actor a;
    Input in;
    std::vector<Event> heard;
    Stage stage = Stage::kHunt;

    explicit Runner(std::vector<StaticSolid> world) : solids(std::move(world), match_shapes()) {
        a.team = Team::kHunters;
        a.alive = true;
        give_weapons(a, {});
        a.motion.position = {0, 0.02f, 0};
        step(30);
    }
    void step(int n = 1) {
        for (int i = 0; i < n; ++i) step_actor(a, in, {solids, rules, stage}, heard);
    }
    void run(float seconds = 1) {
        in.set_move({0, 1});
        in.buttons |= kSprint;
        step(ticks(seconds));
    }
    void press(Button b) {
        in.buttons |= b;
        step();
        in.buttons &= uint16_t(~b);
    }
    float speed() const { return length(float2(a.motion.velocity.x, a.motion.velocity.z)); }
    bool sliding() const { return a.slide_for > 0; }
    int count(What what) const {
        int n = 0;
        for (const Event& e : heard) n += e.what == what;
        return n;
    }
};

struct Ride {
    float seconds = 0, metres = 0, fastest = 0, lowest = 10, dropped = 0;
};
Ride ride(Runner& r) {
    Ride out;
    const float3 from = r.a.motion.position;
    r.press(kSlide);
    while (r.sliding() && out.seconds < 10) {
        out.seconds = r.a.slide_for;
        out.fastest = max(out.fastest, r.speed());
        out.lowest = min(out.lowest, hunter_eye(r.a).at.y - r.a.motion.position.y);
        r.step();
    }
    const float3 way = r.a.motion.position - from;
    out.metres = length(float2(way.x, way.z));
    out.dropped = way.y;
    return out;
}

const StaticSolid floor_below{{SolidShape::Kind::kBox, {200, 1, 200}}, {{0, -1, 0}, {}}, Material::kStone};

// Flat until 6 metres ahead, then a slope that rises `grade` metres for each metre.
std::vector<StaticSolid> with_slope(float grade) {
    const float tilt = ph::atan2(grade, 1);
    const Quat turn = around({1, 0, 0}, tilt);
    const float3 edge(0, 0, -6);
    return {{{SolidShape::Kind::kBox, {200, 1, 106}}, {{0, -1, 47}, {}}, Material::kStone},
            {{SolidShape::Kind::kBox, {200, 1, 60}}, {edge + rotate(turn, {0, -1, -30}), turn}, Material::kStone}};
}
// The same with stairs, each 0.3 metres deep.
std::vector<StaticSolid> with_stairs(float rise) {
    std::vector<StaticSolid> s{{{SolidShape::Kind::kBox, {200, 1, 106}}, {{0, -1, 47}, {}}, Material::kStone}};
    for (int i = 1; i < 60; ++i) s.push_back({{SolidShape::Kind::kBox, {200, 1, 0.3f}}, {{0, rise * float(i) - 1, -6 - 0.3f * (float(i) - 0.5f)}, {}}, Material::kStone});
    return s;
}

void a_slide_on_flat_ground() {
    Runner r({floor_below});
    r.run();
    const float before = r.speed();
    const int steps = r.count(What::kFootstep);
    const Ride s = ride(r);
    printf("flat: %.1f m/s, up to %.2f, %.2f s, %.2f m, eye at %.2f m\n", before, s.fastest, s.seconds, s.metres, s.lowest);
    CHECK(s.fastest > 7.0f && s.fastest < 7.2f, "%.2f m/s", s.fastest);
    CHECK(s.seconds > 0.75f && s.seconds < 1.0f && s.metres > 4.2f && s.metres < 5.2f, "%.2f s, %.2f m", s.seconds, s.metres);
    CHECK(s.lowest < 0.81f && s.lowest > 0.79f, "the eye was at %.2f m", s.lowest);
    CHECK(r.count(What::kSlide) == 1 && r.count(What::kFootstep) == steps, "%d slides, %d footsteps", r.count(What::kSlide), r.count(What::kFootstep) - steps);
    // Up again and back to a run, without a jolt.
    float last = r.speed(), worst = 0;
    int waited = 0;
    while (r.speed() < 6.4f && waited < 120) {
        r.step(), ++waited;
        worst = max(worst, abs(r.speed() - last) * kStepsPerSecond);
        last = r.speed();
    }
    CHECK(waited > 15 && waited < 45 && worst < 25, "running again after %d steps, at most %.0f m/s2", waited, worst);
    CHECK(r.a.low == 0 && abs(hunter_eye(r.a).at.y - r.a.motion.position.y - kHunterEye) < 0.001f, "still %.2f low", r.a.low);
}

void only_out_of_a_run() {
    Runner still({floor_below});
    still.press(kSlide), still.step(30);
    Runner walking({floor_below});
    walking.in.set_move({0, 1}), walking.step(60);
    walking.press(kSlide), walking.step(30);
    Runner slowed({floor_below});
    slowed.run(), slowed.a.slowed = 1;
    slowed.press(kSlide), slowed.step(10);
    Runner hiding({floor_below});
    hiding.run(), hiding.stage = Stage::kHiding;
    hiding.press(kSlide), hiding.step(10);
    CHECK(!still.count(What::kSlide) && !walking.count(What::kSlide) && !slowed.count(What::kSlide) && !hiding.count(What::kSlide), "slid from %d standing, %d walking, %d slowed, %d waiting", still.count(What::kSlide), walking.count(What::kSlide), slowed.count(What::kSlide), hiding.count(What::kSlide));
    // With every weapon it works.
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        Runner r({floor_below});
        r.a.loadout.weapon[0] = uint8_t(w);
        r.run();
        const Ride s = ride(r);
        CHECK(s.metres > 3.9f && s.metres < 6.6f, "%.2f m with a %s", s.metres, weapon_table()[w].id);
    }
}

void slopes_and_stairs() {
    const auto on = [](std::vector<StaticSolid> world) {
        Runner r(std::move(world));
        // So that it begins right where the slope does.
        r.in.set_move({0, 1}), r.in.buttons = kSprint;
        while (r.a.motion.position.z > -5.6f) r.step();
        return ride(r);
    };
    const Ride flat = on(with_slope(0)), down = on(with_slope(-0.3f)), steep = on(with_slope(-0.7f)), up = on(with_slope(0.3f)), stairs_down = on(with_stairs(-0.18f)), stairs_up = on(with_stairs(0.18f));
    const auto show = [](const char* name, const Ride& s) { printf("%-12s %.2f s, %.2f m, %+.2f m up, up to %.2f m/s\n", name, s.seconds, s.metres, s.dropped, s.fastest); };
    show("flat", flat), show("down 30%", down), show("down 70%", steep), show("up 30%", up), show("stairs down", stairs_down), show("stairs up", stairs_up);
    CHECK(down.metres > flat.metres * 1.5f, "downhill %.2f m, flat %.2f m", down.metres, flat.metres);
    CHECK(steep.fastest > 8 && steep.fastest < 9.1f, "%.2f m/s down a steep slope", steep.fastest);
    CHECK(up.metres < flat.metres * 0.8f, "uphill %.2f m, flat %.2f m", up.metres, flat.metres);
    CHECK(stairs_down.metres > flat.metres * 0.7f && stairs_down.metres < flat.metres * 1.4f, "down the stairs %.2f m, flat %.2f m", stairs_down.metres, flat.metres);
    CHECK(stairs_up.metres < flat.metres * 0.6f, "up the stairs %.2f m, flat %.2f m", stairs_up.metres, flat.metres);
}

void ways_out_of_it() {
    Runner jumper({floor_below});
    jumper.run(), jumper.press(kSlide), jumper.step(12);
    const float before = jumper.speed();
    jumper.press(kJump);
    CHECK(!jumper.sliding() && !jumper.a.motion.grounded && jumper.speed() > before - 0.2f, "%.2f m/s became %.2f", before, jumper.speed());
    Runner stopper({floor_below});
    stopper.run(), stopper.press(kSlide), stopper.step(24), stopper.press(kSlide);
    CHECK(!stopper.sliding(), "a second press did not end it");
    Runner puller({floor_below});
    puller.run(), puller.press(kSlide), puller.step(10), puller.in.set_move({0, -1}), puller.step(2);
    CHECK(!puller.sliding(), "pulling back did not end it");
    // Into a wall.
    Runner crasher({floor_below, {{SolidShape::Kind::kBox, {20, 4, 1}}, {{0, 0, -9}, {}}, Material::kStone}});
    crasher.run(), crasher.press(kSlide), crasher.step(30);
    CHECK(!crasher.sliding() && crasher.a.motion.position.z > -8.3f, "still sliding at %.2f", crasher.a.motion.position.z);
}

void asked_for_in_the_air() {
    Runner r({floor_below});
    r.run(), r.press(kJump), r.step(10);
    r.in.buttons |= kSlide;
    r.step();
    CHECK(!r.sliding() && !r.a.motion.grounded, "slides in the air");
    int waited = 0;
    while (!r.sliding() && waited < 60) r.step(), ++waited;
    CHECK(waited < 45, "no slide %d steps later", waited);
    // The key is still down when it ends. That does not begin another.
    r.step(240);
    CHECK(r.count(What::kSlide) == 1, "%d slides from one press", r.count(What::kSlide));
}

void it_goes_where_the_body_goes() {
    Runner r({floor_below});
    r.run(), r.press(kSlide), r.step(5);
    // Looking around and to the side while the body goes on ahead.
    r.in.set_look(radians(-90), 0.2f);
    r.in.set_move({-1, 0});
    r.step(20);
    const float3 v = r.a.motion.velocity;
    CHECK(r.sliding() && v.z < -4 && abs(v.x) < 0.2f, "%.2f %.2f", v.x, v.z);
    // Steering turns it a little.
    Runner s({floor_below});
    s.run(), s.press(kSlide), s.step(2);
    s.in.set_move({0.7f, 0.7f});
    s.step(30);
    const float turned = ph::atan2(s.a.motion.velocity.x, -s.a.motion.velocity.z) * 180 / kPi;
    CHECK(turned > 14 && turned < 24, "turned by %.0f degrees", turned);
}

void hands_stay_free() {
    Runner r({floor_below});
    r.run(), r.press(kSlide), r.step(3);
    r.in.buttons |= kAim;
    r.step(12);
    CHECK(r.sliding() && r.a.aim > 0.95f, "aimed %.2f", r.a.aim);
    r.in.buttons |= kFire;
    r.step(12);
    r.in.buttons = kSprint;
    r.press(kReload);
    CHECK(r.sliding() && r.count(What::kShot) > 0 && r.a.reload_left > 0, "%d shots, reload %.2f", r.count(What::kShot), r.a.reload_left);
    const Event* shot = nullptr;
    for (const Event& e : r.heard) shot = e.what == What::kShot ? &e : shot;
    CHECK(shot && shot->at.y < 0.9f, "the shot left from %.2f m up", shot ? shot->at.y : 0);
}

// Neither one slide after another nor hopping out of each gets anywhere much sooner than running.
void no_shortcut() {
    const auto metres = [](int hop_after) {
        Runner r({floor_below});
        r.run();
        const float from = r.a.motion.position.z;
        for (int t = 0; t < 600; ++t) {
            r.in.buttons = kSprint;
            if (hop_after >= 0 && !r.sliding() && t % 2) r.in.buttons |= kSlide;
            if (hop_after > 0 && r.sliding() && r.a.slide_for > float(hop_after) * kStepSeconds) r.in.buttons |= kJump;
            r.step();
        }
        return from - r.a.motion.position.z;
    };
    const float run = metres(-1), slides = metres(0);
    printf("10 seconds: %.1f m running, %.1f m sliding whenever possible, %.1f m hopping out after 0.15 s, %.1f m after 0.3 s\n", run, slides, metres(9), metres(18));
    CHECK(slides < run, "%.1f m sliding, %.1f m running", slides, run);
    for (int hop : {3, 6, 9, 12, 18, 30}) CHECK(metres(hop) < run * 1.04f, "%.1f m hopping after %d steps, %.1f m running", metres(hop), hop, run);
}

void the_same_twice() {
    // From any step on, the rest plays out the same. Clients go back and replay.
    Runner r({floor_below});
    r.run(), r.press(kSlide), r.step(10);
    Runner again({floor_below});
    again.a = r.a, again.in = r.in;
    r.step(90), again.step(90);
    CHECK(std::memcmp(&r.a.motion, &again.a.motion, sizeof(Motion)) == 0 && r.a.low == again.a.low && r.a.slide_wait == again.a.slide_wait, "came out differently");
}

// All over the plaza, in every direction. Nobody may end up in a wall.
void nobody_slides_into_walls() {
    const Map map = make_plaza();
    Runner r(map.solids);
    uint32_t dice = 7;
    const auto roll = [&] {
        dice ^= dice << 13, dice ^= dice >> 17, dice ^= dice << 5;
        return float(dice >> 8) / 16777216.f;
    };
    int inside = 0, steps = 0;
    for (const Spawn& spawn : map.prop_spawns) {
        r.a.motion = {};
        r.a.motion.position = spawn.at + float3(0, 0.1f, 0);
        CHECK(make_room(r.solids, hunter_shape(), {}, {}, r.a.motion.position, 1.5f), "no room at a spawn");
        float yaw = 6 * roll();
        for (int t = 0; t < 60 * 30; ++t, ++steps) {
            if (t % 50 == 0 || r.speed() < 1) yaw += roll() * 3 - 1.5f;
            r.in.set_look(yaw, 0);
            r.in.set_move({0, 1});
            r.in.buttons = uint16_t(kSprint | (roll() < 0.1f ? kSlide : 0) | (roll() < 0.01f ? kJump : 0));
            r.step();
            std::vector<Touch> found;
            r.solids.touches(hunter_shape(), {r.a.motion.position, {}}, 0, {}, found);
            for (const Touch& touch : found) inside += touch.depth > 0.02f;
        }
        const float3 at = r.a.motion.position;
        CHECK(at.y > -0.05f && at.x > map.lo.x - 0.1f && at.x < map.hi.x + 0.1f && at.z > map.lo.z - 0.1f && at.z < map.hi.z + 0.1f, "left the map at %.1f %.1f %.1f", at.x, at.y, at.z);
    }
    printf("%d slides around the plaza\n", r.count(What::kSlide));
    CHECK(r.count(What::kSlide) > 100 && inside < steps / 2000, "%d slides, %d of %d steps inside something", r.count(What::kSlide), inside, steps);
}

}  // namespace

int main() {
    a_slide_on_flat_ground();
    only_out_of_a_run();
    slopes_and_stairs();
    ways_out_of_it();
    asked_for_in_the_air();
    it_goes_where_the_body_goes();
    hands_stay_free();
    no_shortcut();
    the_same_twice();
    nobody_slides_into_walls();
    return report();
}
