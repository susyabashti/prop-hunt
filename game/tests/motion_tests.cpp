// Checks on how Hunters move: feet that hold the ground, hands that hold the weapon, and no jumps from one moment to the next.
#include <algorithm>
#include <array>
#include <memory>
#include <string>
#include <vector>

#include "check.h"
#include "letting_go.h"
#include "play/hunter_motion.h"
#include "sim/player.h"
#include "sim/slide.h"
#include "sim/weapons.h"

using namespace ph;

namespace {

constexpr float kFrame = 1.f / 60;

struct Hunter {
    std::string id;
    std::shared_ptr<const Model> model;
    std::shared_ptr<const HunterMoves> moves;
};

// A Hunter played by a script, and what can be measured on them.
struct Stage {
    const Hunter& who;
    HunterMotion motion;
    Client::Figure f;
    HunterMotion::Ground ground;
    float3 wanted;  // The speed they are getting to, as quickly as the rules allow.
    std::vector<float4x4> bones;
    float4x4 place;

    explicit Stage(const Hunter& hunter, const char* weapon) : who(hunter), motion(hunter.moves) { f.weapon = uint8_t(find_weapon(weapon)); }

    void act(What what, int amount = 0, uint32_t seed = 0) {
        Event e;
        e.what = what, e.player = f.player, e.detail = f.weapon, e.amount = int16_t(amount), e.seed = seed;
        motion.act(e);
    }
    void step(float seconds = kFrame) {
        const float follow = f.grounded ? 1 - ph::exp(-PlayerTuning().ground_response * seconds) : 0.f;
        f.velocity.x = mix(f.velocity.x, wanted.x, follow), f.velocity.z = mix(f.velocity.z, wanted.z, follow);
        f.position += f.velocity * seconds;
        motion.update(f, seconds, ground);
        motion.stance().place(who.model->nodes, bones);
        place = motion.place();
    }
    // Goes on for a while, `each` frame by frame.
    template <typename Each>
    void run(float seconds, Each each) {
        for (int i = 0, n = int(seconds / kFrame + 0.5f); i < n; ++i) step(), each();
    }
    void run(float seconds) {
        run(seconds, [] {});
    }
    float4x4 bone(const char* name) const { return place * bones[size_t(who.model->find_node(name))]; }
    float3 at(const char* name) const { return bone(name).c[3].xyz(); }
    float4x4 weapon() const { return place * motion.weapon(); }
    // Sets off in a direction, counted in degrees to the left of where they look.
    void go(float speed, float left) {
        const float a = f.yaw + kPi + radians(left);
        wanted = float3(ph::sin(a), 0, ph::cos(a)) * speed;
    }
};

// The fastest any joint turns or moves between two frames, seen from the Hunter.
struct Smoothness {
    std::vector<float4x4> before;
    float fastest = 0, fastest_blow = 0;
    std::string where, where_blow;

    void look(const Stage& s, const std::string& moment) {
        if (!before.empty())
            for (const char* name : {"pelvis", "spine_03", "head", "hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "calf_l", "calf_r", "foot_l", "foot_r"}) {
                const size_t i = size_t(s.who.model->find_node(name));
                const float speed = length(s.bones[i].c[3].xyz() - before[i].c[3].xyz()) / kFrame;
                const bool blow = moment == "swinging";
                if (speed > (blow ? fastest_blow : fastest)) (blow ? fastest_blow : fastest) = speed, (blow ? where_blow : where) = std::string(name) + " " + moment;
            }
        before = s.bones;
    }
};

const char* const kIds[] = {"mp5", "m4a1-s", "radian-model-1", "ak-47", "remington-870", "desert-eagle", "glock-18", "karambit", "mallet"};

// Whoever stands still moves all the same, but the feet stay where they are.
void standing_is_alive(const Hunter& who) {
    for (const char* weapon : kIds) {
        Stage s(who, weapon);
        s.run(4.5f);  // By now they stand at ease.
        const float3 left = s.at("foot_l"), right = s.at("foot_r");
        float slid = 0, turned = 0, moved = 0;
        const float3 hand = s.at("hand_r");
        const float3 face = s.bone("head").c[2].xyz();
        s.run(14, [&] {
            slid = max(slid, max(length(s.at("foot_l") - left), length(s.at("foot_r") - right)));
            turned = max(turned, ph::acos(clamp(dot(face, s.bone("head").c[2].xyz()), -1, 1)));
            moved = max(moved, length(s.at("hand_r") - hand));
        });
        CHECK(slid < 0.003f, "%s with the %s: a foot slid %.1f mm", who.id.c_str(), weapon, double(slid * 1000));
        CHECK(turned > radians(20), "%s with the %s only turned the head by %.0f degrees", who.id.c_str(), weapon, double(turned * 180 / kPi));
        CHECK(moved > 0.05f, "%s with the %s only moved the hand by %.0f mm", who.id.c_str(), weapon, double(moved * 1000));
        // With empty arms the hands hang beside the hips, not in front of them.
        if (weapon_table()[s.f.weapon].slot() != WeaponSlot::kPrimary)
            for (const char* name : {"hand_l", "hand_r"}) {
                const float3 at = (inverse(s.place) * float4(s.at(name), 1)).xyz();
                CHECK(at.y < 1.06f && abs(at.z) < 0.17f && abs(at.x) > 0.18f, "%s: %s hangs at %.2f %.2f %.2f", who.id.c_str(), name, double(at.x), double(at.y), double(at.z));
            }
    }
}

// Out of breath the chest heaves, and calms down with rest.
void breathing_shows(const Hunter& who) {
    for (const char* weapon : {"ak-47", "desert-eagle", "karambit"}) {
        Stage s(who, weapon);
        const auto heaves = [&](bool aiming) {
            s.f.aiming = aiming;
            s.run(3);
            float before = 10, tilted = 0;
            s.run(3, [&] {
                const float lean = ph::asin(clamp((inverse(s.place) * float4(s.bone("spine_03").c[2].xyz(), 0)).y, -1, 1));
                if (before < 10) tilted += abs(lean - before);
                before = lean;
            });
            return tilted / 3;
        };
        const float rested = heaves(false);
        s.f.winded = true, s.f.breath = 0;
        const float spent = heaves(false), aimed = heaves(weapon_table()[s.f.weapon].slot() != WeaponSlot::kMelee);
        s.f.winded = false, s.f.breath = 1;
        const float again = heaves(false);
        CHECK(spent > radians(4) && spent < radians(12) && spent > 2 * rested, "%s with the %s: the chest heaves %.1f degrees each second out of breath and %.1f rested", who.id.c_str(), weapon, double(spent * 180 / kPi), double(rested * 180 / kPi));
        CHECK(aimed <= spent && again < spent, "%s with the %s: %.1f degrees aiming, %.1f later", who.id.c_str(), weapon, double(aimed * 180 / kPi), double(again * 180 / kPi));
    }
}

// With a weapon up the feet are wide apart and one ahead. After a while with nothing to do they come together, and part again.
void feet_know_the_stance(const Hunter& who) {
    Stage s(who, "ak-47");
    const auto apart = [&] { return length(s.at("foot_l") - s.at("foot_r")); };
    s.run(1);
    const float ready = apart();
    s.run(4);
    const float at_ease = apart();
    s.f.aiming = true, s.run(1);
    const float again = apart();
    CHECK(ready > at_ease + 0.12f, "%s: the feet are %.2f m apart in the stance and %.2f m at ease", who.id.c_str(), double(ready), double(at_ease));
    CHECK(abs(again - ready) < 0.03f, "%s: aiming, the feet are %.2f m apart, not %.2f m", who.id.c_str(), double(again), double(ready));
}

// The foot that carries the weight stays where it is, whichever way and however fast they go.
void feet_hold_the_ground(const Hunter& who) {
    Stage still(who, "ak-47");
    still.run(0.5f);
    const float down = still.at("ball_l").y + 0.003f;  // The ball of a foot that stands.
    for (float how : {-1.2f, -2.f, -2.5f, 1.8f, 2.6f, 3.0f, 4.32f, 4.6f, 6.2f})  // The first ones crouched.
        for (float left : {0.f, 20.f, 45.f, 90.f, 135.f, 180.f, -45.f, -90.f, -135.f}) {
            const float speed = abs(how);
            if (speed > 5 && abs(left) > 45) continue;
            Stage s(who, "ak-47");
            s.f.crouching = how < 0;
            s.go(speed, left);
            s.run(1.5f);
            float lowest = 1, slid = 0;
            float3 before[2] = {s.at("ball_l"), s.at("ball_r")};
            int steps = 0;
            s.run(2, [&] {
                int i = 0;
                for (const char* name : {"ball_l", "ball_r"}) {
                    const float3 at = s.at(name);
                    // On the ground, and staying there.
                    if (at.y < down && before[i].y < down) slid += length(float2(at.x - before[i].x, at.z - before[i].z)), ++steps;
                    lowest = min(lowest, at.y);
                    before[i++] = at;
                }
            });
            CHECK(steps > 20, "%s at %.1f m/s, %.0f degrees: the feet hardly touch the ground", who.id.c_str(), double(speed), double(left));
            const float worst = slid / (float(steps + 1) * kFrame) / speed;
            CHECK(worst < 0.17f, "%s at %.1f m/s, %.0f degrees: the feet slide at %.0f%% of the speed", who.id.c_str(), double(speed), double(left), double(worst * 100));
            CHECK(lowest > -0.012f, "%s at %.1f m/s, %.0f degrees: a foot goes %.0f mm into the ground", who.id.c_str(), double(speed), double(left), double(-lowest * 1000));
        }
}

// Looking around, the feet stay until the hips have to follow. Then they step.
void turning_takes_steps(const Hunter& who) {
    Stage s(who, "ak-47");
    s.run(1);
    const float3 left = s.at("foot_l");
    float slid = 0;
    for (int i = 0; i < 12; ++i) s.f.yaw += radians(2.5f), s.step(), slid = max(slid, length(s.at("foot_l") - left));
    CHECK(slid < 0.004f, "%s: a foot slid %.1f mm in a turn of 30 degrees", who.id.c_str(), double(slid * 1000));
    float highest = 0;
    s.run(1.5f, [&] { highest = max(highest, max(s.at("foot_l").y, s.at("foot_r").y)); });
    CHECK(highest > 0.10f, "%s: the feet never left the ground, %.3f m", who.id.c_str(), double(highest));
    // Afterwards both point the way they did at first, seen from the Hunter.
    Stage fresh(who, "ak-47");
    fresh.run(1);
    for (const char* name : {"foot_l", "foot_r"}) {
        const float3 a = (inverse(s.place) * float4(s.at(name), 1)).xyz(), b = (inverse(fresh.place) * float4(fresh.at(name), 1)).xyz();
        CHECK(length(a - b) < 0.02f, "%s: %s ends %.0f mm from its place", who.id.c_str(), name, double(length(a - b) * 1000));
    }
}

// Aiming, the barrel points where the Hunter looks, and the eye is behind it.
void aim_follows_the_look(const Hunter& who) {
    for (const char* weapon : {"mp5", "m4a1-s", "radian-model-1", "ak-47", "remington-870", "desert-eagle", "glock-18"})
        for (float pitch : {-80.f, -55.f, -20.f, 0.f, 30.f, 60.f, 80.f})
            for (float speed : {0.f, 3.f}) {
                Stage s(who, weapon);
                s.f.aiming = true;
                s.f.pitch = radians(pitch);
                s.go(speed, 30);
                s.run(1.2f);
                const float3 barrel = s.weapon().c[2].xyz();
                const float3 look(-ph::sin(s.f.yaw) * ph::cos(s.f.pitch), ph::sin(s.f.pitch), -ph::cos(s.f.yaw) * ph::cos(s.f.pitch));
                const float off = ph::acos(clamp(dot(normalize(barrel), look), -1, 1)) * 180 / kPi;
                CHECK(off < (speed > 0 ? 9 : 6), "%s with the %s looking up %.0f at %.0f m/s: the barrel is %.1f degrees off", who.id.c_str(), weapon, double(pitch), double(speed), double(off));
            }
}

// The left hand stays on the weapon through every blend.
void both_hands_hold_on(const Hunter& who) {
    for (const char* weapon : {"mp5", "m4a1-s", "radian-model-1", "ak-47", "remington-870"}) {
        Stage s(who, weapon);
        s.run(0.5f);
        const auto grip = [&] { return (inverse(s.weapon()) * float4(s.at("hand_l"), 1)).xyz(); };
        const float3 first = grip();
        float worst = 0;
        const auto watch = [&] { worst = max(worst, length(grip() - first)); };
        s.go(4.4f, 0), s.run(1, watch);
        s.f.aiming = true, s.go(3, 90), s.run(0.6f, watch);
        s.f.aiming = false, s.go(6.2f, 0), s.run(0.8f, watch);
        s.go(0, 0), s.run(5, watch);
        CHECK(worst < 0.16f, "%s: the left hand moves %.0f mm along the %s", who.id.c_str(), double(worst * 1000), weapon);
    }
}

// The two ways to sprint with a long weapon: low in both hands, and upright beside the head in one.
void sprints_both_ways(const Hunter& who) {
    for (const char* weapon : {"mp5", "m4a1-s", "radian-model-1", "ak-47", "remington-870"}) {
        const auto up = [](const Stage& s) { return s.weapon().c[2].y / length(s.weapon().c[2].xyz()); };
        for (Sprint way : {Sprint::kLow, Sprint::kRaised}) {
            Stage s(who, weapon);
            Smoothness smooth;
            const auto watch = [&] { smooth.look(s, "sprinting"); };
            s.motion.sprint_like(way);
            s.run(0.5f, watch), s.go(6.2f, 0), s.run(1, watch);
            const bool raised = way == Sprint::kRaised;
            float lowest = 1, highest = -1, apart = 1, swing = 0, nearest = 1;
            const float3 first = (inverse(s.place) * float4(s.at("hand_l"), 1)).xyz();
            s.run(1.5f, [&] {
                watch();
                lowest = min(lowest, up(s)), highest = max(highest, up(s));
                apart = min(apart, length(s.at("hand_l") - s.at("hand_r")));
                swing = max(swing, length((inverse(s.place) * float4(s.at("hand_l"), 1)).xyz() - first));
                nearest = min(nearest, length(s.at("hand_r") - s.at("head")));
            });
            if (raised) {
                CHECK(lowest > 0.93f, "%s with the %s raised: the barrel leans %.0f degrees", who.id.c_str(), weapon, double(ph::acos(lowest) * 180 / kPi));
                CHECK(swing > 0.25f && apart > 0.2f, "%s with the %s raised: the free hand swings %.2f m and comes within %.2f m of the other", who.id.c_str(), weapon, double(swing), double(apart));
                CHECK(nearest > 0.15f && nearest < 0.6f, "%s with the %s raised: the hand is %.2f m from the head", who.id.c_str(), weapon, double(nearest));
            } else {
                CHECK(highest < 0, "%s with the %s low: the barrel points up", who.id.c_str(), weapon);
            }
            s.f.aiming = true, s.go(3, 0), s.run(0.6f, watch);
            CHECK(abs(up(s)) < 0.2f, "%s with the %s does not aim after a sprint", who.id.c_str(), weapon);
            CHECK(smooth.fastest < 13, "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, smooth.where.c_str(), double(smooth.fastest));
        }
        // Left to themselves they do both, and never the same three times in a row.
        Stage s(who, weapon);
        int raised = 0, alike = 0, most = 0, before = -1;
        for (int i = 0; i < 16; ++i) {
            s.go(6.2f, 0), s.run(1);
            const int now = up(s) > 0;
            alike = now == before ? alike + 1 : 1, before = now, most = max(most, alike), raised += now;
            s.go(0, 0), s.run(1);
        }
        CHECK(raised > 3 && raised < 13 && most < 3, "%s with the %s raised it in %d of 16 sprints, %d in a row", who.id.c_str(), weapon, raised, most);
    }
}

// Whatever happens and whenever, nothing jumps.
void nothing_jumps(const Hunter& who) {
    for (const char* weapon : kIds) {
        const Weapon& w = weapon_table()[size_t(find_weapon(weapon))];
        Stage s(who, weapon);
        Smoothness smooth;
        const auto go = [&](float seconds, const char* moment) {
            s.run(seconds, [&] { smooth.look(s, moment); });
        };
        go(0.5f, "standing");
        s.go(4.4f, 0), go(0.6f, "setting off");
        s.go(4.4f, 90), go(0.6f, "going left");
        s.go(4.4f, 180), go(0.6f, "going back");
        s.go(4.4f, -45), go(0.6f, "going right");
        s.go(6.3f, 0), go(0.6f, "sprinting");
        s.go(0, 0), go(0.6f, "stopping");
        if (w.magazine) {
            s.f.aiming = true, go(0.4f, "aiming");
            for (int i = 0; i < 6; ++i) s.act(What::kShot), go(60 / w.shots_per_minute, "shooting");
            s.f.aiming = false;
            for (uint32_t style = 0; style < 3; ++style) {
                const char* const loading[] = {"reloading", "reloading fast", "reloading in a rush"};
                s.f.reloading = true;
                if (w.one_at_a_time) {
                    s.act(What::kReload, 1, style), go(style ? w.fast_reload_empty : w.reload_empty, loading[style]);
                    for (int i = 0; i < 2; ++i) s.act(What::kReload, 2, style), go(style ? w.fast_reload : w.reload, loading[style]);
                } else {
                    s.act(What::kReload, 1, style), go(style ? w.fast_reload_empty : w.reload_empty, loading[style]);
                }
                s.act(What::kReloaded), s.f.reloading = false, go(1, "after the reload");
            }
        } else {
            for (int i = 0; i < 4; ++i) s.act(What::kSwing), go(60 / w.shots_per_minute, "swinging");
        }
        s.f.dazzled = true, go(0.7f, "dazzled"), s.f.dazzled = false, go(0.7f, "after the flash");
        const uint8_t other = uint8_t((s.f.weapon + 3) % weapon_table().size());
        s.f.weapon = other, s.act(What::kDraw), go(0.7f, "changing weapons");
        s.act(What::kJump), s.f.grounded = false;
        s.f.velocity = {0, 6.2f, 0};
        while (s.f.position.y > 0 || s.f.velocity.y > 0) s.f.velocity.y -= 19 * kFrame, go(kFrame, "jumping");
        s.f.position.y = 0, s.f.velocity = {}, s.f.grounded = true, go(0.7f, "landing");
        CHECK(smooth.fastest < 12, "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, smooth.where.c_str(), double(smooth.fastest));
        CHECK(smooth.fastest_blow < 20, "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, smooth.where_blow.c_str(), double(smooth.fastest_blow));
    }
}

// Into the water with a jump, about in it and out again. The weapon stays dry, and the legs never stop.
void swims_like_a_person(const Hunter& who) {
    constexpr float kFloats = 1.75f * 0.74f;
    for (const char* weapon : kIds) {
        const Weapon& w = weapon_table()[size_t(find_weapon(weapon))];
        Stage s(who, weapon);
        Smoothness smooth;
        const auto go = [&](float seconds, const char* moment) {
            s.run(seconds, [&] { smooth.look(s, moment); });
        };
        const auto swim = [&](float speed, float left) {
            const float a = s.f.yaw + kPi + radians(left);
            s.f.velocity = float3(ph::sin(a), 0, ph::cos(a)) * speed;
        };
        go(0.5f, "standing");
        s.act(What::kJump), s.f.grounded = false, s.f.velocity = {0, 5, 0};
        while (s.f.position.y > -kFloats) {
            s.f.velocity.y -= 19 * kFrame, s.f.wet = max(0.f, -s.f.position.y), go(kFrame, "jumping in");
        }
        s.f.velocity = {}, s.f.wet = kFloats, go(1, "treading water");
        float most = 0, least = 10;
        s.run(2, [&] {
            const float knee = (inverse(s.place) * float4(s.at("calf_l"), 1)).z;
            most = max(most, knee), least = min(least, knee);
            smooth.look(s, "treading water");
        });
        CHECK(most - least > 0.10f, "%s with the %s: a knee moves %.2f m while they tread water", who.id.c_str(), weapon, double(most - least));
        for (const auto& [speed, left] : {std::pair{2.7f, 0.f}, {2.7f, 90.f}, {2.7f, 180.f}, {2.7f, -90.f}, {3.6f, 0.f}}) swim(speed, left), go(1.2f, "swimming");
        const float3 hips = s.at("pelvis"), feet = (s.at("foot_l") + s.at("foot_r")) * 0.5f;
        CHECK(hips.y - feet.y < 0.55f, "%s with the %s: the feet hang %.2f m under the hips on the way", who.id.c_str(), weapon, double(hips.y - feet.y));
        CHECK(s.at("head").y - s.f.position.y > 1.35f, "%s with the %s: the head is at %.2f m", who.id.c_str(), weapon, double(s.at("head").y - s.f.position.y));
        if (w.slot() == WeaponSlot::kPrimary) CHECK(s.weapon().c[3].y - s.f.position.y > kFloats - 0.12f, "%s holds the %s %.2f m under water", who.id.c_str(), weapon, double(kFloats - s.weapon().c[3].y + s.f.position.y));
        swim(0, 0);
        if (w.magazine) s.f.aiming = true, go(0.5f, "aiming in the water"), s.f.aiming = false, go(0.5f, "after that");
        s.f.velocity.y = -2.2f, s.f.wet = 2.6f, go(1, "diving"), s.f.velocity.y = 2.4f, go(1, "coming up");
        s.f.velocity.y = 3.5f, s.f.wet = 0.8f, go(0.2f, "climbing out");
        s.f.velocity = {}, s.f.wet = 0, s.f.grounded = true, go(0.8f, "on the edge");
        CHECK(smooth.fastest < 12, "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, smooth.where.c_str(), double(smooth.fastest));
    }
}

// The lowest that anything goes, counted from the ground. Joints, not skin.
float deepest_of(const Stage& s) {
    float y = 1;
    for (const char* name : {"pelvis", "head", "hand_l", "hand_r", "calf_l", "calf_r", "foot_l", "foot_r", "ball_l", "ball_r"}) y = min(y, s.at(name).y);
    return y;
}

// Down on one knee with the foot ahead where it was, and up again into the same stance.
void crouches_like_a_person(const Hunter& who) {
    for (const char* weapon : kIds) {
        Stage s(who, weapon);
        Smoothness smooth;
        s.run(1);
        const float tall = s.at("head").y, size = tall / 1.56f;
        const float3 left = s.at("foot_l"), right = s.at("foot_r");
        float slid = 0, deepest = 1, down_after = 0, up_after = 0, time = 0;
        const auto watch = [&] {
            time += kFrame, smooth.look(s, "crouching");
            const float3 at = s.at("foot_l");
            slid = max(slid, length(at - left)), deepest = min(deepest, deepest_of(s));
        };
        s.f.crouching = true;
        s.run(0.6f, [&] {
            watch();
            if (!down_after && s.at("head").y < 0.71f * tall) down_after = time;
        });
        CHECK(down_after > 0.15f && down_after < 0.36f, "%s with the %s is down on one knee after %.2f s", who.id.c_str(), weapon, double(down_after));
        const float knee = s.at("calf_r").y;
        CHECK(knee < 0.105f * size, "%s with the %s: the knee is %.0f mm above the ground", who.id.c_str(), weapon, double(knee * 1000));
        s.run(4, watch);
        CHECK(s.at("head").y < 0.71f * tall, "%s with the %s comes up by themselves", who.id.c_str(), weapon);
        s.f.crouching = false, time = 0;
        s.run(0.8f, [&] {
            watch();
            if (!up_after && s.at("head").y > 0.97f * tall) up_after = time;
        });
        CHECK(up_after > 0.18f && up_after < 0.48f, "%s with the %s is up again after %.2f s", who.id.c_str(), weapon, double(up_after));
        CHECK(slid < 0.006f, "%s with the %s: the foot ahead slid %.0f mm", who.id.c_str(), weapon, double(slid * 1000));
        CHECK(length(s.at("foot_r") - right) < 0.05f, "%s with the %s: the foot behind ends %.0f mm from its place", who.id.c_str(), weapon, double(length(s.at("foot_r") - right) * 1000));
        CHECK(deepest > -0.012f, "%s with the %s: something goes %.0f mm into the ground", who.id.c_str(), weapon, double(-deepest * 1000));
        CHECK(smooth.fastest < 7, "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, smooth.where.c_str(), double(smooth.fastest));
    }
}

// Whatever they do in a crouch and however it ends, nothing jumps, the feet are on the ground and the weapon is out of it.
void crouches_go_with_everything(const Hunter& who) {
    for (const char* weapon : kIds) {
        const Weapon& w = weapon_table()[size_t(find_weapon(weapon))];
        for (int what = 0; what < 9; ++what) {
            const char* const names[] = {"a change of mind", "crouching on the run", "crouched steps", "aiming crouched", "reloading crouched", "turning crouched", "a sprint out of the crouch", "a fall out of the crouch", "swinging crouched"};
            if ((what == 3 || what == 4) && !w.magazine) continue;
            if (what == 8 && w.magazine) continue;
            Stage s(who, weapon);
            Smoothness smooth;
            float deepest = 1, muzzle = 1;
            const auto go = [&](float seconds) {
                s.run(seconds, [&] {
                    smooth.look(s, what == 8 ? "swinging" : names[what]);
                    if (s.f.grounded) deepest = min(deepest, deepest_of(s) - s.f.position.y);
                    if (w.magazine) muzzle = min(muzzle, (s.weapon() * float4(0, 0, w.slot() == WeaponSlot::kPrimary ? 0.5f : 0.15f, 1)).y - s.f.position.y);
                });
            };
            go(0.8f);
            if (what == 0)
                for (float t : {0.1f, 0.1f, 0.2f, 0.15f, 0.05f, 0.3f}) s.f.crouching = !s.f.crouching, go(t);
            if (what == 1)
                for (float left : {0.f, 90.f, 180.f, -45.f}) s.go(4.4f, left), go(0.7f), s.f.crouching = true, s.go(2.4f, left), go(0.7f), s.f.crouching = false;
            if (what > 1) s.f.crouching = true, go(0.5f);
            if (what == 2)
                for (float left : {0.f, 60.f, 120.f, 180.f, -120.f, -60.f}) s.go(2.4f, left), go(0.8f), s.go(0, 0), go(0.5f);
            if (what == 3) {
                s.f.aiming = true, go(0.4f);
                for (int i = 0; i < 4; ++i) s.act(What::kShot), go(60 / w.shots_per_minute);
                s.go(1.7f, 0), go(1);
                for (int i = 0; i < 60; ++i) s.f.pitch += radians(i < 20 ? -1.75f : 1.75f), go(kFrame);
                s.f.aiming = false, go(0.4f), s.f.pitch = 0;
            }
            if (what == 4)
                for (float speed : {0.f, 2.4f}) s.go(speed, 0), s.f.reloading = true, s.act(What::kReload), go(w.reload + 0.3f), s.act(What::kReloaded), s.f.reloading = false, go(0.7f);
            if (what == 5)
                for (int i = 0; i < 90; ++i) s.f.yaw += radians(i < 60 ? 2.5f : -4.f), go(kFrame);
            if (what == 6) s.go(2.4f, 0), go(0.8f), s.f.crouching = false, s.go(6.2f, 0), go(1);
            if (what == 7) {
                s.f.grounded = false;
                while (s.f.position.y > -1) s.f.velocity.y -= 19 * kFrame, go(kFrame);
                s.f.position.y = -1, s.f.velocity.y = 0, s.f.grounded = true, go(0.6f);
            }
            if (what == 8)
                for (int i = 0; i < 3; ++i) s.act(What::kSwing), go(60 / w.shots_per_minute);
            s.f.crouching = false, go(1);
            CHECK((what == 8 ? smooth.fastest_blow : smooth.fastest) < (what == 8 ? 20 : 12), "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, (what == 8 ? smooth.where_blow : smooth.where).c_str(), double(what == 8 ? smooth.fastest_blow : smooth.fastest));
            CHECK(deepest > -0.02f, "%s with the %s, %s: something goes %.0f mm into the ground", who.id.c_str(), weapon, names[what], double(-deepest * 1000));
            CHECK(muzzle > 0.08f, "%s with the %s, %s: the barrel comes down to %.0f mm", who.id.c_str(), weapon, names[what], double(muzzle * 1000));
            CHECK(s.at("head").y - s.f.position.y > 1.2f, "%s with the %s does not get up after %s", who.id.c_str(), weapon, names[what]);
        }
    }
}

// Slides out of a sprint until the rules end it, frame by frame, and runs on. Gives how long the slide was.
template <typename Each>
float slide(Stage& s, Each each) {
    const Slide rules;
    s.act(What::kSlide), s.f.sliding = true;
    float time = 0;
    while (length(s.f.velocity) > rules.ends || time < rules.drop) {
        const float before = length(s.f.velocity);
        float now = before;
        for (int i = 0; i < int(kFrame / kStepSeconds + 0.5f); ++i) now = slid(rules, now, 4.3f, time, now * kStepSeconds, 0);
        s.f.velocity = s.wanted = s.f.velocity * (now / before);
        s.step(), time += kFrame, each();
    }
    s.f.sliding = false;
    return time;
}

// Down on one hip with a hand on the ground, never through it, and up again over a foot that stays where it is.
void slides_like_a_person(const Hunter& who) {
    for (const char* weapon : kIds)
        for (float later : {0.f, 0.08f, 0.16f, 0.24f, 0.32f, 0.40f, 0.48f}) {  // From every moment of a stride.
            Stage s(who, weapon);
            Smoothness smooth;
            s.go(6.2f, 0), s.run(1.5f + later);
            const float tall = s.at("head").y;
            float down_after = 0, time = 0, low = 0, hand = 1, deepest = 1;
            const auto watch = [&] {
                time += kFrame;
                if (!down_after && s.at("head").y < 0.6f * tall) down_after = time;
                for (const char* name : {"pelvis", "head", "hand_l", "hand_r", "calf_l", "calf_r", "foot_l", "foot_r", "ball_l", "ball_r"}) deepest = min(deepest, s.at(name).y);
                if (time > 0.45f) low = max(low, s.at("pelvis").y), hand = min(hand, s.at("hand_l").y);
                smooth.look(s, "sliding");
            };
            slide(s, watch);
            CHECK(down_after > 0.13f && down_after < 0.30f, "%s with the %s is down after %.2f s", who.id.c_str(), weapon, double(down_after));
            CHECK(low < 0.26f, "%s with the %s: the hips are %.2f m above the ground", who.id.c_str(), weapon, double(low));
            CHECK(hand < 0.13f, "%s with the %s: the free hand is %.2f m above the ground", who.id.c_str(), weapon, double(hand));
            CHECK(deepest > -0.012f, "%s with the %s: something goes %.0f mm into the ground", who.id.c_str(), weapon, double(-deepest * 1000));
            // Up again. The foot ahead carries them.
            float slipped = 0, went = 0;
            float3 before = s.at("foot_r");
            const float3 way = normalize(s.f.velocity);
            s.run(0.6f, [&] {
                s.f.velocity = s.wanted = way * min(6.2f, length(s.f.velocity) + 9 * kFrame);
                const float3 at = s.at("foot_r");
                time += kFrame, smooth.look(s, "getting up");
                if (at.y < 0.115f && s.at("pelvis").y > 0.4f * tall / 1.6f && time < 1.4f)
                    slipped += length(float2(at.x - before.x, at.z - before.z)), went += length(s.f.velocity) * kFrame;
                before = at;
            });
            CHECK(went > 0.3f && slipped < 0.17f * went, "%s with the %s: the foot slips %.2f m of %.2f m while they get up", who.id.c_str(), weapon, double(slipped), double(went));
            CHECK(s.at("head").y > 0.88f * tall, "%s with the %s is not up again", who.id.c_str(), weapon);
            CHECK(smooth.fastest < 14, "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, smooth.where.c_str(), double(smooth.fastest));
        }
}

// The end of a slide can be a crouch: they roll up over the folded leg, with the foot ahead where it is on the ground, and walk on or stay.
void slides_into_the_crouch(const Hunter& who) {
    for (const char* weapon : kIds)
        for (int then = 0; then < 3; ++then)
            for (float later : {0.f, 0.16f, 0.32f, 0.48f}) {
                const char* const names[] = {"walking on", "staying", "standing up at once"};
                Stage s(who, weapon);
                Smoothness smooth;
                s.go(6.2f, 0), s.run(1.5f + later);
                const float tall = s.at("head").y;
                slide(s, [&] { smooth.look(s, "sliding"); });
                s.f.crouching = true;
                const float3 way = normalize(s.f.velocity);
                float deepest = 1, highest = 0, slipped = 0, went = 0, time = 0;
                float3 before = s.at("foot_r");
                const auto go = [&](float seconds) {
                    s.run(seconds, [&] {
                        time += kFrame, smooth.look(s, names[then]);
                        const float speed = length(s.f.velocity);  // It slows down no faster than a foot can hold them.
                        s.f.velocity = s.wanted = way * (then == 0 ? max(2.4f, speed - 9 * kFrame) : max(0.f, speed - (time < 0.25f ? 4 : 14) * kFrame));
                        deepest = min(deepest, deepest_of(s)), highest = max(highest, s.at("head").y);
                        const float3 at = s.at("foot_r");
                        if (time < 0.25f && at.y < 0.115f) slipped += length(float2(at.x - before.x, at.z - before.z)), went += speed * kFrame;
                        before = at;
                    });
                };
                if (then == 2) go(0.1f), s.f.crouching = false;
                go(1.2f);
                CHECK(deepest > -0.015f, "%s with the %s, %s: something goes %.0f mm into the ground", who.id.c_str(), weapon, names[then], double(-deepest * 1000));
                CHECK(went > 0.3f && slipped < 0.2f * went, "%s with the %s, %s: the foot slips %.2f m of %.2f m", who.id.c_str(), weapon, names[then], double(slipped), double(went));
                if (then < 2) CHECK(highest < 0.80f * tall, "%s with the %s, %s: the head goes up to %.2f m", who.id.c_str(), weapon, names[then], double(highest));
                else CHECK(s.at("head").y > 0.88f * tall, "%s with the %s is not up again", who.id.c_str(), weapon);
                CHECK(smooth.fastest < 14, "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, smooth.where.c_str(), double(smooth.fastest));
            }
}

// Whatever else they do in a slide, and however it ends, nothing jumps.
void slides_end_well(const Hunter& who) {
    for (const char* weapon : {"ak-47", "desert-eagle", "karambit"})
        for (int what = 0; what < 6; ++what) {
            Stage s(who, weapon);
            Smoothness smooth;
            const char* const names[] = {"aiming in a slide", "reloading in a slide", "turning in a slide", "jumping out of a slide", "stopped in a slide", "falling out of a slide"};
            const auto go = [&](float seconds) { s.run(seconds, [&] { smooth.look(s, names[what]); }); };
            s.go(6.2f, 0), s.run(1.7f);
            s.f.sliding = true, s.act(What::kSlide);
            go(0.3f);
            const float3 way = s.f.velocity;
            if (what == 0) s.f.aiming = true, go(0.5f), s.f.aiming = false, go(0.1f);
            if (what == 1) s.f.reloading = true, s.act(What::kReload), go(0.6f);
            if (what == 2)
                for (int i = 0; i < 40; ++i) s.f.yaw += radians(5), go(kFrame);
            s.f.sliding = false;
            if (what == 3 || what == 5) {
                s.f.grounded = false, s.f.velocity = way + float3(0, what == 3 ? 6.2f : 0, 0), s.f.position.y = what == 3 ? 0 : 1;
                if (what == 3) s.act(What::kJump);
                while (s.f.position.y > 0 || s.f.velocity.y > 0) s.f.velocity.y -= 19 * kFrame, go(kFrame);
                s.f.position.y = 0, s.f.velocity.y = 0, s.f.grounded = true;
            }
            if (what == 4) s.wanted = {}, s.f.velocity = {};
            go(1);
            CHECK(smooth.fastest < 17, "%s with the %s: %s at %.1f m/s", who.id.c_str(), weapon, smooth.where.c_str(), double(smooth.fastest));
            CHECK(s.at("head").y > 1.2f, "%s with the %s does not get up after %s", who.id.c_str(), weapon, names[what]);
        }
}

// Down a slope and over stairs they lie along the ground.
void slides_follow_the_ground(const Hunter& who) {
    for (float slope : {-0.45f, -0.2f, 0.2f, 0.45f}) {
        Stage s(who, "ak-47");
        s.ground = [&](float3 at) { return slope * at.z; };
        s.f.yaw = kPi;
        s.go(6.2f, 0);
        float deepest = 1, highest = 0;
        const auto go = [&](float seconds, bool look) {
            for (int i = 0, n = int(seconds / kFrame); i < n; ++i) {
                s.f.position.y = slope * (s.f.position.z + s.f.velocity.z * kFrame), s.f.velocity.y = 0, s.step();
                if (!look) continue;
                for (const char* name : {"pelvis", "hand_l", "calf_l", "foot_l", "foot_r", "ball_l"}) {
                    const float3 at = s.at(name);
                    const float above = (at.y - s.ground(at)) * ph::cos(ph::atan2(slope, 1));
                    deepest = min(deepest, above), highest = max(highest, above);
                }
            }
        };
        go(1.5f, false), s.f.sliding = true, s.act(What::kSlide), go(0.4f, false), go(0.4f, true);
        CHECK(deepest > -0.03f && highest < 0.30f, "%s on a slope of %.0f%%: from %.2f to %.2f m above the ground", who.id.c_str(), double(slope * 100), double(deepest), double(highest));
    }
}

// On stairs each foot finds its own step.
void feet_find_the_stairs(const Hunter& who) {
    Stage s(who, "ak-47");
    s.ground = [](float3 at) { return 0.17f * floor(at.z / 0.30f); };
    s.f.position = {0, s.ground({0, 0, 0.45f}), 0.45f};
    s.f.yaw = kPi;
    s.run(1);
    for (const char* name : {"foot_l", "foot_r"}) {
        const float3 at = s.at(name);
        const float above = at.y - s.ground(at);
        CHECK(above > 0.04f && above < 0.13f, "%s: %s is %.0f mm above its step", who.id.c_str(), name, double(above * 1000));
    }
}

// The figure has the last word: a reload that was called off ends, and one whose start got lost still shows.
void reloads_follow_the_figure(const Hunter& who) {
    const auto left_hand = [](const Stage& s) { return (inverse(s.weapon()) * float4(s.at("hand_l"), 1)).xyz(); };
    Stage quiet(who, "ak-47");
    quiet.run(1);
    const float3 held = left_hand(quiet);
    Stage s(who, "ak-47");
    s.run(1);
    s.f.reloading = true;  // No event.
    float furthest = 0;
    s.run(1.2f, [&] { furthest = max(furthest, length(left_hand(s) - held)); });
    CHECK(furthest > 0.2f, "%s: the left hand only went %.0f mm to reload", who.id.c_str(), double(furthest * 1000));
    s.f.reloading = false;
    s.run(0.5f);
    CHECK(length(left_hand(s) - held) < 0.02f, "%s: the left hand is still %.0f mm away after the reload was called off", who.id.c_str(), double(length(left_hand(s) - held) * 1000));
}

// Others see the magazine or shell leave the weapon and come back in the hand, and the action work, too.
void weapons_work_visibly(const Hunter& who) {
    for (const char* weapon : {"mp5", "m4a1-s", "radian-model-1", "ak-47", "remington-870", "desert-eagle", "glock-18"}) {
        const Weapon& rules = weapon_table()[size_t(find_weapon(weapon))];
        const auto out = [](const Stage& s, size_t part) { return length(s.motion.gear()[part].move); };
        for (int kind = 0; kind < 2 + 2 * rules.fast_reloads; ++kind) {
            const bool empty = kind % 2 == 1;
            const uint32_t style = uint32_t(kind) / 2;
            Stage s(who, weapon);
            s.run(1);
            CHECK(out(s, 0) == 0 && out(s, 1) == 0, "%s: the %s is open before anything happens", who.id.c_str(), weapon);
            const bool shells = rules.one_at_a_time && !empty;
            s.act(What::kReload, empty, style);
            if (shells) s.act(What::kReload, 2, style);
            s.f.reloading = true;
            float furthest = 0, last_out = 0, in_hand = 10, time = 0;
            float3 held;  // Where the hand holds it, seen from it.
            std::vector<Joint> ways;
            const float takes = style ? (shells ? rules.fast_reload_start + rules.fast_reload : empty ? rules.fast_reload_empty : rules.fast_reload)
                                      : shells ? rules.reload_start + rules.reload : empty ? rules.reload_empty : rules.reload;
            s.run(takes - kFrame, [&] {  // After that the next shell is in the hand.
                time += kFrame;
                const size_t next = s.motion.has_spare() ? 2 : 0;  // The one in the hand.
                const float now = out(s, next);
                const Joint& j = s.motion.gear()[next];
                ways.push_back(j);
                if (now < 0.05f) return;
                last_out = time;
                in_hand = length((s.weapon() * float4(j.move, 1)).xyz() - s.at("hand_l"));
                held = (inverse(s.weapon() * j.matrix()) * float4(s.at("hand_l"), 1)).xyz();
            });
            // Its own origin may lie well outside of it, and stay where it is while the rest turns around it.
            for (const Joint& j : ways) furthest = max(furthest, length((j.matrix() * float4(held, 1)).xyz() - held));
            CHECK(furthest > 0.15f, "%s: a new %s for the %s only moves %.0f mm", who.id.c_str(), shells ? "shell" : "magazine", weapon, double(furthest * 1000));
            CHECK(in_hand < 0.2f, "%s: what goes into the %s is %.0f mm from the hand", who.id.c_str(), weapon, double(in_hand * 1000));
            CHECK(last_out < takes, "%s: the %s can be used again before it is loaded", who.id.c_str(), weapon);
            s.f.reloading = false, s.act(What::kReloaded);
            s.run(1);
            CHECK(out(s, 0) == 0 && out(s, 1) == 0, "%s: the %s is still open after the reload", who.id.c_str(), weapon);
        }
        Stage s(who, weapon);
        s.f.aiming = true;
        s.run(1);
        s.act(What::kShot);
        float back = 0;
        s.run(1, [&] { back = max(back, out(s, 1)); });
        // The handle of an MP5 stays where it is.
        CHECK(std::string(weapon) == "mp5" ? back == 0 : back > 0.03f, "%s: the action of the %s moves %.0f mm with a shot", who.id.c_str(), weapon, double(back * 1000));
        CHECK(out(s, 1) == 0, "%s: the %s stays open after a shot", who.id.c_str(), weapon);
        // The last one leaves the bolt or slide of these open, until the reload closes it.
        const bool opens = std::string(weapon) == "m4a1-s" || std::string(weapon) == "radian-model-1" || std::string(weapon) == "desert-eagle" || std::string(weapon) == "glock-18";
        s.act(What::kShot), s.f.empty = true, s.f.aiming = false;
        s.run(1);
        CHECK((out(s, 1) > 0.02f) == opens, "%s: the %s stands %.0f mm open when it is empty", who.id.c_str(), weapon, double(out(s, 1) * 1000));
        const float open = out(s, 1);
        s.act(What::kReload, 1), s.f.reloading = true;
        s.run(0.2f, [&] { CHECK(!opens || abs(out(s, 1) - open) < 0.002f, "%s: the %s closes before it is loaded", who.id.c_str(), weapon); });
        s.run(rules.reload_empty - 0.2f);
        s.f.empty = s.f.reloading = false, s.act(What::kReloaded);
        s.run(1);
        CHECK(out(s, 1) == 0, "%s: the %s is still open after it was loaded", who.id.c_str(), weapon);
    }
}

// With one shell in the empty weapon the next is in the hand at once, and nobody sees them start all over.
void shells_follow_the_first(const Hunter& who) {
    const Weapon& rules = weapon_table()[size_t(find_weapon("remington-870"))];
    for (uint32_t style = 0; style < 3; ++style) {
        Stage s(who, "remington-870");
        s.run(1);
        s.act(What::kReload, 1, style), s.f.reloading = true;
        s.run(style ? rules.fast_reload_empty : rules.reload_empty);
        s.act(What::kReload, 2, style);
        float out = 0;
        s.run(0.1f, [&] { out = max(out, length(s.motion.gear()[0].move)); });
        CHECK(out > 0.1f, "%s: the second shell for the empty shotgun is %.0f mm from its place, in way %u", who.id.c_str(), double(out * 1000), style);
    }
}

// The old magazine leaves the hand once, as fast as the hand moved it, and none is seen until they have the next one.
void magazines_leave_the_hand(const Hunter& who) {
    for (const char* weapon : {"mp5", "m4a1-s", "radian-model-1", "ak-47", "desert-eagle", "glock-18"}) {
        const Weapon& rules = weapon_table()[size_t(find_weapon(weapon))];
        for (int kind = 0; kind < 2 + 2 * rules.fast_reloads; ++kind) {
            const bool empty = kind % 2 == 1;
            const uint32_t style = uint32_t(kind) / 2;
            Stage s(who, weapon);
            LetGo old;
            s.run(1, [&] { CHECK(!s.motion.let_go(old) && s.motion.has_magazine(), "%s: the %s loses its magazine before anything happens", who.id.c_str(), weapon); });
            s.act(What::kReload, empty, style);
            s.f.reloading = true;
            int fell = 0;
            float since = 0, without = 0, off = 0;
            std::vector<float3> next;  // The new one, seen from the hand, from when it is on show.
            // Seen from the ground, as the weapon turns away under it. Its own movement comes on top, as in HunterFigures.
            float4x4 weapon_before = s.weapon();
            float3 from, speed;
            s.run(style ? (empty ? rules.fast_reload_empty : rules.fast_reload) : empty ? rules.reload_empty : rules.reload, [&] {
                since += kFrame;
                if (!s.motion.has_magazine()) without += kFrame;
                if (const bool spare = s.motion.has_spare(); next.size() < 7 && (spare || !next.empty() || (fell && s.motion.has_magazine())))
                    next.push_back((inverse(s.bone("hand_l")) * s.weapon() * float4(s.motion.gear()[spare ? 2 : 0].move, 1)).xyz());
                const float3 at = s.motion.gear()[0].move;
                if (s.motion.let_go(old)) {
                    ++fell, since = 0;
                    CHECK(!s.motion.has_magazine() && old.rounds == !empty, "%s: the magazine of the %s falls and is still there", who.id.c_str(), weapon);
                    CHECK(length(old.at.c[3].xyz() - at) < 1e-4f, "%s: the magazine of the %s jumps as it falls", who.id.c_str(), weapon);
                    from = (s.weapon() * float4(at, 1)).xyz();
                    speed = (s.weapon() * float4(old.velocity, 0)).xyz() + (from - (weapon_before * float4(at, 1)).xyz()) / kFrame;
                } else if (fell && since < 0.055f) {
                    const float3 falls = from + speed * since - float3(0, 0.5f * 9.81f * since * since, 0);
                    off = max(off, length(falls - (s.weapon() * float4(at, 1)).xyz()));
                }
                weapon_before = s.weapon();
            });
            float leaps = 0;
            for (size_t i = 1; i < next.size(); ++i) leaps = max(leaps, length(next[i] - next[i - 1]));
            CHECK(next.size() == 7 && leaps < 0.04f, "%s: a second magazine flashes up in reload %d of the %s and leaps %.0f mm to the hand", who.id.c_str(), kind, weapon, double(leaps * 1000));
            CHECK(fell == 1, "%s: %d magazines fall from the %s", who.id.c_str(), fell, weapon);
            CHECK(off < 0.03f, "%s: the magazine of the %s falls %.0f mm beside the clip", who.id.c_str(), weapon, double(off * 1000));
            CHECK(without > 0.1f && s.motion.has_magazine(), "%s: the %s is without a magazine for %.2f s", who.id.c_str(), weapon, double(without));
        }
        // A shot before that ends the reload, and the magazine stays.
        Stage s(who, weapon);
        s.run(1);
        s.act(What::kReload), s.f.reloading = true;
        s.run(0.1f);
        s.act(What::kShot), s.f.reloading = false;
        LetGo old;
        s.run(1.5f, [&] { CHECK(!s.motion.let_go(old) && s.motion.has_magazine(), "%s: the %s loses its magazine without a reload", who.id.c_str(), weapon); });
    }
}

// There is nothing to aim with a knife or a mallet, but a figure may still say so from the very first frame.
void blades_cannot_aim(const Hunter& who) {
    for (const char* id : {"karambit", "mallet"}) {
        Stage calm(who, id), s(who, id);
        s.f.aiming = true;
        calm.run(0.5f), s.run(0.5f);
        const float off = length(s.at("hand_r") - calm.at("hand_r"));
        CHECK(off < 0.001f, "%s: aiming with the %s moves the hand by %.0f mm", who.id.c_str(), id, double(off * 1000));
    }
}

// The bones no clip moves stand half way between their neighbours, in every movement.
void joints_keep_their_shape(const Hunter& who) {
    const Model& model = *who.model;
    if (model.find_node("knee_l") < 0) return;  // Made before there were any.
    std::vector<float4x4> made;
    Stance::rest(model.nodes).place(model.nodes, made);
    Stage s(who, "ak-47");
    float worst = 0, bent = 0;
    std::string where;
    const auto look = [&] {
        const auto since = [&](const std::string& name) {
            const size_t i = size_t(model.find_node(name));
            return s.bones[i] * inverse(made[i]);
        };
        const auto between = [](const float4x4& a, const float4x4& b) {
            const float trace = dot(a.c[0].xyz(), b.c[0].xyz()) + dot(a.c[1].xyz(), b.c[1].xyz()) + dot(a.c[2].xyz(), b.c[2].xyz());
            return ph::acos(clamp((trace - 1) / 2, -1, 1));
        };
        for (const std::string side : {"_l", "_r"})
            for (const auto& [name, up, down] : {std::array<std::string, 3>{"shoulder", "clavicle", "upperarm"}, {"elbow", "upperarm", "lowerarm"}, {"wrist", "forearm_02", "hand"}, {"hip", "pelvis", "thigh"}, {"knee", "thigh", "calf"}}) {
                const float4x4 a = since(up == "pelvis" ? up : up + side), b = since(down + side), h = since(name + side);
                const float all = between(a, b), off = max(abs(between(a, h) - all / 2), abs(between(h, b) - all / 2));
                bent = max(bent, all);
                if (off > worst) worst = off, where = name + side;
            }
    };
    s.run(0.5f, look), s.go(6.2f, 0), s.run(1, look), s.go(0, 0);
    s.f.aiming = true, s.run(1, look), s.f.aiming = false, s.f.reloading = true, s.act(What::kReload), s.run(2, look);
    CHECK(bent > radians(80), "%s: no joint bent more than %.0f degrees", who.id.c_str(), double(bent * 180 / kPi));
    CHECK(worst < radians(1), "%s: %s is %.1f degrees from the middle", who.id.c_str(), where.c_str(), double(worst * 180 / kPi));
}

}  // namespace

// All Hunters, or the ones named.
int main(int argc, char** argv) {
    int checked = 0;
    for (const char* id : {"marshal", "nonna", "tinker", "harbormaster", "strongman", "lookout", "gatecrasher", "detective", "blackbeard", "oldcrow", "noname", "sniper"}) {
        if (argc > 1 && std::none_of(argv + 1, argv + argc, [&](const char* name) { return std::string(name) == id; })) continue;
        std::string error;
        Hunter who = {id, nullptr, nullptr};
        const auto moves = load_model(PH_CONTENT "/characters/" + who.id + "-moves.glb", error);
        if (!moves) {
            printf("%s\n", error.c_str());
            continue;
        }
        who.model = load_model(PH_CONTENT "/characters/" + who.id + ".glb", error);
        CHECK(who.model, "%s", error.c_str());
        if (!who.model) continue;
        who.moves = read_hunter_moves(*who.model, letting_go(*moves), error);
        CHECK(who.moves, "%s: %s", id, error.c_str());
        if (!who.moves) continue;
        ++checked;
        standing_is_alive(who);
        breathing_shows(who);
        feet_know_the_stance(who);
        feet_hold_the_ground(who);
        turning_takes_steps(who);
        aim_follows_the_look(who);
        both_hands_hold_on(who);
        nothing_jumps(who);
        swims_like_a_person(who);
        slides_like_a_person(who);
        slides_end_well(who);
        crouches_like_a_person(who);
        crouches_go_with_everything(who);
        slides_into_the_crouch(who);
        sprints_both_ways(who);
        slides_follow_the_ground(who);
        feet_find_the_stairs(who);
        reloads_follow_the_figure(who);
        weapons_work_visibly(who);
        shells_follow_the_first(who);
        magazines_leave_the_hand(who);
        blades_cannot_aim(who);
        joints_keep_their_shape(who);
    }
    printf("%d Hunters checked\n", checked);
    return report();
}
