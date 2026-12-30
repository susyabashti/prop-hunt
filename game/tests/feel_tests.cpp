// Checks what the player feels: that the camera shakes and settles without spoiling the aim, what a controller's motors
// do, and that aim help treats every object alike.
#include <cmath>

#include "check.h"
#include "play/aim_help.h"
#include "play/jolts.h"
#include "sim/forms.h"

using namespace ph;

namespace {

Actor hunter(const char* weapon) {
    Actor a;
    a.team = Team::kHunters;
    a.alive = true;
    const int w = find_weapon(weapon);
    a.slot = uint8_t(weapon_table()[size_t(w)].slot());
    a.loadout.weapon[a.slot] = uint8_t(w);
    return a;
}

Event shot_with(const char* weapon, uint8_t player = 3) { return {.what = What::kShot, .player = player, .detail = int16_t(find_weapon(weapon)), .seed = 7}; }

// The furthest the camera tips and sinks after this.
struct Shaken {
    float tip = 0, drop = 0;
    CameraPose end;
};
Shaken shake(const Jolt& jolt, int frames_a_second, float strength) {
    CameraShake s;
    s.feel(jolt);
    Shaken r;
    for (int i = 0; i < 2 * frames_a_second; ++i) {
        CameraPose c{.position = {1, 2, 3}, .yaw = 0.4f, .pitch = -0.2f};
        s.update(c, 1.f / float(frames_a_second), strength);
        CHECK(c.yaw == 0.4f && c.pitch == -0.2f, "shaking turned the view away from the aim");
        CHECK(c.position.x == 1 && c.position.z == 3, "shaking moved the view sideways");
        r.tip = max(r.tip, std::fabs(c.roll)), r.drop = max(r.drop, 2 - c.position.y), r.end = c;
    }
    return r;
}

void test_jolts() {
    const char* guns[] = {"mp5", "m4a1-s", "radian-model-1", "ak-47", "desert-eagle", "remington-870"};  // From the gentlest to the hardest.
    Jolt before;
    for (const char* gun : guns) {
        const Jolt j = jolt_of(shot_with(gun), 3, hunter(gun));
        CHECK(j.heavy > before.heavy && j.lasts > before.lasts && std::fabs(j.tip) > std::fabs(before.tip), "the %s is not stronger than the one before", gun);
        CHECK(j.heavy <= 1 && j.light <= 1, "the %s asks for more than a motor can do", gun);
        const Jolt other = jolt_of(shot_with(gun, 4), 3, hunter(gun));
        CHECK(other.heavy == 0 && other.light == 0 && other.tip == 0, "somebody else's %s is felt", gun);
        before = j;
    }
    // A Hunter feels nothing of what a Prop does nearby, and hears of it without a name anyway.
    for (int what = 0; what <= int(What::kStageBegan); ++what) {
        if (What(what) == What::kStageBegan) continue;
        const Jolt j = jolt_of({.what = What(what), .player = kNobody, .amount = 100}, 3, hunter("ak-47"));
        CHECK(j.lasts == 0 && j.tip == 0 && j.drop == 0, "event %d of somebody unknown is felt", what);
    }
    // Hurt from the left tips the head to the right, and the other way round.
    Actor prop;
    prop.team = Team::kProps;
    const Event left{.what = What::kPropHurt, .player = 3, .other = 1, .amount = 40, .direction = {-1, 0, 0}}, right{.what = What::kPropHurt, .player = 3, .other = 1, .amount = 40, .direction = {1, 0, 0}};
    CHECK(jolt_of(left, 3, prop).tip < 0 && jolt_of(right, 3, prop).tip > 0, "a hit does not push the head away from it");
}

void test_shake() {
    const Shaken once = shake({.tip = 2}, 60, 1), quick = shake({.tip = 2}, 240, 1), half = shake({.tip = 2}, 240, 0.5f), none = shake({.tip = 2, .drop = 0.1f}, 60, 0);
    printf("a tip of 2 degrees gets to %.2f at 240 frames a second and %.2f at 60\n", double(quick.tip * 180 / kPi), double(once.tip * 180 / kPi));
    CHECK(std::fabs(quick.tip - radians(2)) < radians(0.05f), "it tips %.2f degrees instead of 2", double(quick.tip * 180 / kPi));
    CHECK(std::fabs(once.tip - quick.tip) < radians(0.3f), "it looks different at another frame rate");
    CHECK(std::fabs(half.tip * 2 - quick.tip) < 1e-4f, "half the setting is not half the shaking");
    CHECK(none.tip == 0 && none.drop == 0, "it shakes although it is switched off");
    CHECK(std::fabs(quick.end.roll) < radians(0.01f), "it never settles");
    const Shaken landing = shake({.drop = 0.05f}, 120, 1);
    CHECK(std::fabs(landing.drop - 0.05f) < 0.002f && std::fabs(landing.end.position.y - 2) < 0.001f, "a landing sinks %.3f m and ends at %.3f", double(landing.drop), double(landing.end.position.y));

    // A full magazine leaves the picture almost level.
    CameraShake s;
    float most = 0;
    for (int i = 0; i < 360; ++i) {
        if (i % 12 == 0) s.feel(jolt_of({.what = What::kShot, .player = 3, .detail = int16_t(find_weapon("ak-47")), .seed = uint32_t(i)}, 3, hunter("ak-47")));
        CameraPose c;
        s.update(c, 1.f / 120, 0.6f);
        most = max(most, std::fabs(c.roll));
    }
    printf("holding down the AK-47's trigger tips the picture by at most %.2f degrees\n", double(most * 180 / kPi));
    CHECK(most > radians(0.2f) && most < radians(1.2f), "holding the trigger tips the picture by %.2f degrees", double(most * 180 / kPi));
}

void test_rumble() {
    Rumble r;
    CHECK(r.still() && r.update(0.01f, 1).heavy == 0, "a new controller is not still");
    r.feel({.heavy = 0.8f, .light = 0.4f, .lasts = 0.1f});
    const Motors first = r.update(0.05f, 1), later = r.update(0.05f, 1), after = r.update(0.05f, 1);
    CHECK(std::fabs(first.heavy - 0.8f) < 1e-5f && std::fabs(first.light - 0.4f) < 1e-5f, "it starts at %.2f and %.2f", double(first.heavy), double(first.light));
    CHECK(later.heavy < first.heavy && later.heavy > 0, "it does not fade");
    CHECK(after.heavy == 0 && r.still(), "it does not end");
    for (int i = 0; i < 20; ++i) r.feel({.heavy = 0.9f, .light = 0.9f, .lasts = 1});
    const Motors much = r.update(0.01f, 1), some = r.update(0.01f, 0.1f), off = r.update(0.01f, 0);
    CHECK(much.heavy <= 1 && much.heavy > 0.95f, "many at once give %.2f", double(much.heavy));
    CHECK(some.heavy < much.heavy && off.heavy == 0 && off.light == 0, "the setting does nothing");
    r.stop();
    CHECK(r.update(0.01f, 1).light == 0, "it does not stop");
}


// An eye at (0, 1.6, 0) that looks along -z, and one thing.
struct Range {
    std::vector<Client::Thing> things;
    Solids solids;
    AimHelp help;
    float yaw = 0, pitch = 0;
    const float3 kEye{0, 1.6f, 0};

    Range(int form, float3 at, const std::vector<StaticSolid>& walls = {}) : solids(walls, match_shapes()) {
        things.push_back({7, uint16_t(form), {at, {}}});
        solids.bodies().push_back({7, ShapeId(form), {at, {}}, false});
        face();
    }
    float3 middle() const { return things[0].pose.position + float3(0, form_table()[things[0].form].size.y * 0.5f, 0); }
    void face() {
        const float3 way = middle() - kEye;
        yaw = std::atan2(-way.x, -way.z), pitch = std::atan2(way.y, length(float2(way.x, way.z)));
    }
    void move(float3 by) { things[0].pose.position += by, solids.bodies()[0].pose.position += by; }
    StickHelp frame() { return help.look(kEye, yaw, pitch, things, solids, 1.f / 60); }
    StickHelp settled() {
        for (int i = 0; i < 60; ++i) frame();
        return frame();
    }
};

void test_aim_help() {
    int small = 0, large = 0;
    for (size_t i = 0; i < form_table().size(); ++i) {
        const auto big = [](float3 s) { return length(float2(max(s.x, s.z), s.y)); };
        if (big(form_table()[i].size) < big(form_table()[size_t(small)].size)) small = int(i);
        if (big(form_table()[i].size) > big(form_table()[size_t(large)].size)) large = int(i);
    }
    printf("the smallest form is the %s, the largest the %s\n", form_table()[size_t(small)].id, form_table()[size_t(large)].id);
    CHECK(Range(small, {0, 0, -10}).settled().slow < 0.6f, "no help with something small");
    CHECK(Range(large, {0, 0, -3}).settled().slow > 0.98f, "it slows down on something that nobody can miss");
    Range beside(small, {0, 0, -10});
    beside.yaw += radians(6);
    CHECK(beside.settled().slow == 1, "it slows down beside a thing");
    CHECK(Range(small, {0, 0, -60}).settled().slow == 1, "it slows down for something too far away");
    CHECK(Range(small, {0, 0, -10}, {{{SolidShape::Kind::kBox, {6, 4, 0.2f}}, {{0, 0, -5}, {}}}}).settled().slow == 1, "it feels things through a wall");

    // It goes along with something that moves, at half its speed, and only while it moves.
    Range runs(small, {0, 0, -10});
    CHECK(length(runs.settled().follow) == 0, "it pulls towards something that stands still");
    float turned = 0;
    for (int i = 0; i < 30; ++i) {
        const float before = runs.yaw;
        runs.move({3.f / 60, 0, 0});
        runs.face();
        turned += runs.frame().follow.x / (runs.yaw - before);
    }
    printf("it goes along with %.0f%% of a movement\n", double(turned / 30 * 100));
    CHECK(turned / 30 > 0.4f && turned / 30 < 0.6f, "it goes along with %.2f of the movement", double(turned / 30));
    runs.move({5, 0, 0});  // Gone, and something else is there.
    runs.face();
    CHECK(length(runs.frame().follow) == 0, "it jumps to another place");

    // The stick itself.
    const auto turn = [](float stick, const StickHelp& help, float walk = 0) {
        ControlReader r;
        r.handle({.what = InputEvent::What::kSticks, .at = {walk, 0}, .by = {stick, 0}});
        return r.take(1.f / 60, false, false, help).turn.x;
    };
    const StickHelp slower{.slow = 0.5f}, along{.follow = {0.01f, 0}};
    CHECK(std::fabs(turn(0.5f, slower) / turn(0.5f, {}) - 0.5f) < 1e-3f, "the stick is not slower");
    CHECK(turn(1, slower) == turn(1, {}), "a stick pushed all the way is slower too");
    CHECK(turn(0, along) == 0, "it aims by itself");
    CHECK(std::fabs(turn(0, along, 1) - 0.01f) < 1e-6f && std::fabs(turn(0.5f, along) - turn(0.5f, {}) - 0.01f) < 1e-6f, "it does not go along");
    ControlReader mouse;
    mouse.handle({.what = InputEvent::What::kLook, .by = {40, 0}});
    ControlReader plain = mouse;
    CHECK(mouse.take(1.f / 60, false, false, slower).turn.x == plain.take(1.f / 60, false).turn.x, "the mouse is slower");
}

}  // namespace

int main() {
    test_jolts();
    test_shake();
    test_rumble();
    test_aim_help();
    return report();
}
