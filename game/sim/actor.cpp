#include "sim/actor.h"

#include <algorithm>

#include "sim/swim.h"

namespace ph {
namespace {

constexpr float kDt = kStepSeconds;

constexpr float kKickSpeed = 45;    // A kick arrives at this share of what is left in a second, so nearly all of it within 0.05 s.
constexpr float kBackToRest = 0.11f;  // Seconds after a shot until the weapon starts to come down. Automatic fire never gets there.
constexpr int kFirstShots = 8;
constexpr float kCalmsDown = 7;     // Seconds until nothing is left of a fight. After a hit they reload fast for the first four.
constexpr float kInspects = 4;       // Seconds to turn a weapon over.
constexpr float kHoverAbove = 0.25f;  // Metres. A Prop that locks lower than this over a floor stands on the floor.

float time_to_reload(const Weapon& w, bool empty, int style) {
    if (style) return empty ? w.fast_reload_empty : w.fast_reload;
    return empty ? w.reload_empty : w.reload;
}

void cool(float& seconds) { seconds = max(0.f, seconds - kDt); }

struct Step {
    Actor& a;
    const Input& in;
    const StepAround& around;
    std::vector<Event>& events;

    bool down(Button b) const { return in.buttons & b; }
    bool pressed(Button b) const { return (in.buttons & b) && !(a.held & b); }
    bool stood_up = false;  // With the jump key, which then does not jump as well.

    Event& say(What what, int detail = 0) {
        Event e;
        e.what = what;
        e.detail = int16_t(detail);
        e.at = a.motion.position;
        events.push_back(e);
        return events.back();
    }

    float3 wanted(float speed) const {
        float2 m = in.move();
        const float amount = length(m);
        if (amount > 1) m = m / amount;
        const float3 forward(-sin(a.yaw), 0, -cos(a.yaw)), right(cos(a.yaw), 0, -sin(a.yaw));
        return (right * m.x + forward * m.y) * speed;
    }

    float floating() const { return a.team == Team::kHunters ? around.solids.shape(hunter_shape()).size.y * Swim().hunter : form_table()[size_t(a.form)].size.y * Swim().prop; }

    // Whether the water carries them. Where the feet reach the floor they walk, unless they dive.
    bool swims(ShapeId shape, Quat turn) const {
        const float deep = around.solids.water_above(a.motion.position) - floating();
        if (deep < -0.12f || a.motion.velocity.y > Swim().leaves) return false;
        if (down(kSlide) && deep > -0.05f) return true;
        if (deep > Swim().foothold + 0.02f) return true;
        if (a.motion.grounded) return false;
        Skip skip;
        skip.self = around.self;
        skip.living = a.team == Team::kProps;
        SweepHit floor;
        return a.motion.velocity.y > 0.5f || !around.solids.sweep(shape, {a.motion.position, turn}, {0, -Swim().foothold, 0}, skip, floor) || floor.normal.y < 0.64f;
    }

    void swim(ShapeId shape, Quat turn, bool fast) {
        const Swim s;
        const float above = around.solids.water_above(a.motion.position), deep = above - floating();
        const float3 way = wanted(1);
        Gait gait;
        gait.ground_response = gait.air_response = s.response;
        const float ground_gravity = gait.gravity;
        gait.gravity = 0;
        float up = clamp(deep * s.lift, -1, s.rise * 0.7f);
        if (down(kSlide)) up = -s.dive;
        else if (down(kJump) && deep > 0.1f) up = s.rise;
        a.motion.velocity.y = mix(a.motion.velocity.y, up, 1 - exp(-(s.lift + s.brake * max(0.f, -a.motion.velocity.y - s.dive)) * kDt));
        if (!down(kSlide)) a.motion.grounded = false;
        // Hands on the edge, and out.
        if (down(kJump) && !down(kSlide) && deep < 0.15f && length(way) > 0.1f) {
            Skip skip;
            skip.self = around.self;
            skip.living = true;
            std::vector<Touch> near;
            around.solids.touches(shape, {a.motion.position, turn}, 0.12f, skip, near);
            for (const Touch& t : near) {
                if (abs(t.normal.y) > 0.3f || dot(t.normal, way) > -0.3f) continue;
                a.motion.velocity.y = std::sqrt(2 * ground_gravity * (above + s.lip));
                say(What::kJump, a.team == Team::kHunters ? 0 : form_table()[size_t(a.form)].tier);
                break;
            }
        }
        const uint16_t held = a.held;
        a.held |= kJump;  // The key has done its work here.
        const float3 before = a.motion.position;
        const int kind = a.team == Team::kHunters ? 0 : form_table()[size_t(a.form)].tier;
        move(shape, turn, way * (fast ? s.fast : s.speed), gait, kind, 0);
        a.held = held;
        // Strokes are heard like steps, but not from somebody who dives.
        a.stride += length(float2(a.motion.position.x - before.x, a.motion.position.z - before.z));
        if (deep > s.hushed) a.stride = 0;
        if (a.stride > s.stroke) a.stride = 0, say(What::kFootstep, kind).amount = int16_t(fast ? 80 : 45);
    }

    // Without a `stride_length` no feet are heard.
    void move(ShapeId shape, Quat turn, float3 want, const Gait& gait, int foot_kind, float stride_length, int loud = 60) {
        MotionEvents happened;
        Skip skip;
        skip.self = around.self;
        skip.living = a.team == Team::kProps;
        const float3 before = a.motion.position;
        const float falls = -a.motion.velocity.y, dry = around.solids.water_above(before);
        a.motion = walk(around.solids, shape, turn, skip, a.motion, want, pressed(kJump) && !stood_up, gait, &happened);
        if (happened.jumped) say(What::kJump, foot_kind);
        const float wet = around.solids.water_above(a.motion.position);
        if (dry <= 0 && wet > 0 && falls > 1.5f) say(What::kLand, foot_kind).amount = int16_t(min(falls * 100, 32000));  // On the water.
        else if (happened.landed > 1.5f && wet < 0.5f) say(What::kLand, foot_kind).amount = int16_t(min(happened.landed * 100, 32000));
        if (a.motion.grounded && stride_length > 0) {
            const float3 moved = a.motion.position - before;
            a.stride += length(float2(moved.x, moved.z));
            if (a.stride > stride_length) {
                a.stride = 0;
                say(What::kFootstep, foot_kind).amount = int16_t(loud);
            }
        }
    }

    // Whoever asks to run gets to do so while there is breath left. `rests` is false where no breath comes back either.
    bool runs(bool wants, bool rests = true) {
        const Breath b;
        if (a.winded && a.breath >= b.enough) a.winded = false;
        const bool now = wants && !a.winded;
        if (now || rests) a.breath = clamp(a.breath + (now ? -kDt / b.lasts : kDt / b.back), 0, 1);
        if (now && a.breath <= 0) a.winded = true, say(What::kWinded);
        return now;
    }

    // --- Hunters ---

    // Low enough to fit under things.
    bool is_low() const { return (a.crouched || a.slide_for > 0) && max(a.crouch, a.low) > 0.6f; }
    ShapeId body() const { return is_low() ? low_hunter_shape() : hunter_shape(); }

    void crouch() {
        a.slide_asked = 0;
        a.crouched = true;
    }

    // Stays down where there is no room above.
    void stand() {
        if (is_low()) {
            const Pose here{a.motion.position, {}};
            Skip skip;
            skip.self = around.self;
            skip = skip_overlapping(around.solids, low_hunter_shape(), here, skip);
            if (!around.solids.fits(hunter_shape(), {here.position + float3(0, 0.02f, 0), {}}, skip, 0.02f)) return crouch();
        }
        a.crouched = false;
    }

    void stop_sliding(bool stays_down) {
        const bool low = is_low();
        a.slide_asked = 0;
        a.slide_wait = Slide().rest;
        a.stride = 0;
        if (!stays_down) stand();
        else crouch();
        a.slide_for = 0;
        // From the slide the eye comes up only as far as it has to.
        if (a.crouched && low) a.crouch = 1;
    }

    // Keys that change between standing and crouching. A press while standing may turn into a slide, see there.
    void change_stance() {
        if (down(kSlide)) {
            a.crouch_held = pressed(kSlide) ? kDt : min(1.f, a.crouch_held + kDt);
        } else {
            if (a.crouched && a.crouch_held > Crouch().held) stand();
            a.crouch_held = 0;
        }
        if (!a.crouched) return;
        if (pressed(kSprint)) {
            stand();
        } else if (pressed(kJump) && a.motion.grounded) {
            stand();
            stood_up = true;
        }
    }

    // `walking` is how fast this Hunter walks right now. Returns true if it slid, and so has moved already.
    bool slide(float walking) {
        const Slide s;
        const bool ahead = down(kSprint) && in.forward > 40;  // Wants to run.
        if (a.motion.grounded) cool(a.slide_wait);
        bool asked = a.slide_asked > 0;
        // Asked for in the air it begins on landing, for as long as the key is down.
        if (a.motion.grounded || !down(kSlide)) cool(a.slide_asked);
        if (pressed(kSlide)) {
            if (a.slide_for > s.shortest) {
                stop_sliding(true);
            } else if (a.crouched) {
                stand();
            } else if (a.slide_for == 0) {
                a.slide_asked = s.asked;
                asked = true;
            }
        }
        const float2 pace(a.motion.velocity.x, a.motion.velocity.z);
        if (a.slide_for == 0) {
            if (!asked) return false;
            if (a.slide_wait > 0 || a.slowed > 0 || !a.motion.grounded || length(pace) < s.needs * walking) {
                // Without a run it is a crouch. Whoever is about to get up speed or to land gets a moment.
                if (a.slide_asked <= 0 || (a.motion.grounded && !ahead)) crouch();
                return false;
            }
            a.slide_asked = a.inspect_for = 0;
            say(What::kSlide).amount = int16_t(length(pace) * 100);
        }
        a.slide_for += kDt;
        const float3 before = a.motion.position;
        Gait along;
        along.ground_response = 1000;  // Nothing but the slide itself decides about its speed.
        a.motion.velocity = steered(s, {pace.x, 0, pace.y}, wanted(1));
        move(body(), {}, a.motion.velocity, along, 0, 0);
        // Off an edge or up with a jump: the speed stays, the slide is over.
        if (!a.motion.grounded) {
            stop_sliding(false);
            return true;
        }
        const float3 went = a.motion.position - before, left(a.motion.velocity.x, 0, a.motion.velocity.z);
        const float speed = length(left);  // Less than before if there was a wall.
        const float now = slid(s, speed, walking, a.slide_for, length(float2(went.x, went.z)), went.y);
        if (speed > 0.01f) a.motion.velocity = left * (now / speed);
        // It ends on one knee, unless they mean to run on.
        if (now < s.ends || in.forward < -60) stop_sliding(!ahead || down(kSlide));
        return true;
    }

    void draw(int slot) {
        if (slot == a.slot || slot < 0 || slot >= kWeaponSlots) return;
        a.slot = uint8_t(slot);
        a.reload_left = a.swing_left = a.inspect_for = 0;
        a.aim = 0;
        a.burst = 0;
        a.shot_heat = 0;
        a.draw_left = a.weapon().draw;
        a.fire_wait = a.mode_left = 0;
        say(What::kDraw, a.loadout.weapon[a.slot]);
    }

    void shoot(const Weapon& w) {
        const Eye eye = hunter_eye(a);
        Event& e = say(What::kShot, a.loadout.weapon[a.slot]);
        e.at = eye.at;
        e.direction = eye.direction;
        e.seed = a.shots;
        e.amount = int16_t(spread_now(a) * 1000);
        // Each single shot leaves a gun that is held firmly again, so a gun with a selector then kicks as at the start of a burst.
        a.kicking = a.kicking + kick(w, fires_on(a) ? a.burst : w.full_auto > 0 ? a.shots % kFirstShots : a.shots) * steadiness(a);
        a.shot_heat = min(w.max_shot_spread, a.shot_heat + w.shot_spread);
        ++a.shots;
        ++a.burst;
        a.since_shot = 0;
        a.fight = min(1.f, a.fight + 1.f / float(w.magazine));
        --a.loaded[a.slot];
        a.inspect_for = 0;
    }

    uint8_t fast_style() {
        const int next = next_fast_reload(a);
        a.fast_reloads = uint8_t(a.fast_reloads << 2 | next);
        return uint8_t(next);
    }

    void reload(const Weapon& w, bool next_shell = false) {
        if (w.magazine == 0 || a.loaded[a.slot] >= w.magazine || a.reload_left > 0 || a.draw_left > 0) return;
        const bool empty = a.loaded[a.slot] == 0, goes_on = next_shell;
        if (a.loaded[a.slot] == 1) next_shell = false;  // That one went into the chamber. The hand is on the pump and has to leave it.
        if (!goes_on) a.reload_style = around.stage == Stage::kFrenzy || in_a_fight(a) ? fast_style() : 0;
        a.reload_left = time_to_reload(w, empty, a.reload_style);
        if (!empty && !next_shell) a.reload_left += a.reload_style ? w.fast_reload_start : w.reload_start;
        a.inspect_for = 0;
        Event& e = say(What::kReload, a.loadout.weapon[a.slot]);
        e.amount = next_shell ? 2 : empty;
        e.seed = a.reload_style;
    }

    // Pressed once, the weapon is turned over. Pressed again right after, it opens up, if it can and is loaded. That takes both
    // hands and all their attention, so a step puts an end to it, like a shot does.
    void inspect(const Weapon& w) {
        const float2 m = in.move();
        if (a.showing && (m.x * m.x + m.y * m.y > 0.01f || down(kJump) || down(kSlide))) a.inspect_for = 0;
        if (a.inspect_for <= 0) a.showing = false;
        if (!pressed(kInspect) || a.showing || a.reload_left > 0 || a.draw_left > 0 || a.aim > 0) return;
        a.showing = a.inspect_for > kInspects - kShowWithin && w.show > 0 && (!w.magazine || a.loaded[a.slot] > 0);
        a.inspect_for = a.showing ? w.show : kInspects;
        say(What::kInspect, a.loadout.weapon[a.slot]).amount = a.showing;
    }

    // The view turned by this much, in degrees up and to the right. Whatever goes against a kick stays when the kick settles,
    // or the view would sink below what the player has just held it on.
    void counter(float2 turned) {
        if (in.buttons & kTakenOver) {
            turned = turned - a.countered;
            a.kicked = a.kicked - a.countered;
            a.countered = {};
        }
        const float2 most = a.kicked + a.kicking;
        a.countered.x = clamp(a.countered.x - turned.x, min(0.f, most.x), max(0.f, most.x));
        a.countered.y = clamp(a.countered.y - turned.y, min(0.f, most.y), max(0.f, most.y));
    }

    void recoil(const Weapon& w) {
        const float2 now = a.kicking * (1 - exp(-kKickSpeed * kDt));
        a.kicked = a.kicked + now;
        a.kicking = length(a.kicking) < 0.001f ? float2() : a.kicking - now;
        if (a.since_shot < kBackToRest) return;
        const float2 left = (a.kicked - a.countered) * exp(-w.settle * kDt);
        a.kicked = a.countered + (length(left) < 0.001f ? float2() : left);
        if (a.since_shot < 60.f / shots_per_minute(a) + 0.06f) return;  // As fast as it can, it is still the same burst.
        a.shot_heat *= exp(-7.f * kDt);
        if (a.burst) --a.burst;
    }

    void hunter() {
        cool(a.blind);
        cool(a.slowed);
        const bool frozen = around.stage == Stage::kHiding;
        if (in.choice >= 1 && in.choice <= kWeaponSlots) draw(in.choice - 1);
        const Weapon& w = a.weapon();
        const bool frenzy = around.stage == Stage::kFrenzy;

        // Aiming.
        const bool can_aim = w.magazine > 0 && down(kAim) && a.reload_left <= 0 && a.draw_left <= 0 && !frozen;
        a.aim = clamp(a.aim + (can_aim ? kDt : -kDt) / w.aim_time, 0, 1);
        if (a.aim > 0) a.inspect_for = 0;

        // Moving.
        Gait gait;
        const float pace = w.speed * (frenzy ? around.rules.frenzy_speed : 1.f);
        const bool afloat = !frozen && swims(hunter_shape(), {});
        if (afloat) a.crouched = false, a.slide_for = a.slide_asked = 0, a.crouch_held = 1;
        else if (!frozen) change_stance();
        if (afloat) {
            swim(hunter_shape(), {}, runs(down(kSprint) && in.forward > 40 && a.aim <= 0));
        } else if (!frozen && slide(gait.walk * pace)) {
            runs(false, false);
        } else if (!frozen) {
            const bool sprinting = runs(down(kSprint) && in.forward > 40 && a.aim <= 0 && !down(kFire) && !a.crouched);
            float speed = (sprinting ? gait.sprint : a.crouched ? gait.walk * Crouch().speed : gait.walk) * pace * mix(1.f, w.aimed_speed, a.aim);
            if (a.slowed > 0) speed *= around.rules.slow_speed;
            const float3 way = wanted(speed);
            // Getting up from a slide they are back at speed no faster than one leg can push them.
            if (a.low > 0) gait.ground_response = min(gait.ground_response, Slide().regain / max(0.1f, length(way - float3(a.motion.velocity.x, 0, a.motion.velocity.z))));
            move(body(), {}, way, gait, 0, sprinting ? 2.0f : a.crouched ? Crouch().step : 1.6f, sprinting ? 100 : a.crouched ? 25 : 60);
        }
        if (frozen) a.slide_for = a.slide_asked = 0, a.crouched = false, a.breath = 1;
        a.low = clamp(a.low + (a.slide_for > 0 ? kDt / Slide().down : -kDt / Slide().up), 0, 1);
        a.crouch = clamp(a.crouch + (a.crouched ? kDt / Crouch().down : -kDt / Crouch().up), 0, 1);

        a.fire_wait -= kDt;
        a.since_shot = min(10.f, a.since_shot + kDt);
        recoil(w);
        // It passes once the gun is at rest and they can see again.
        if (a.blind <= 0 && (!w.magazine || a.since_shot > 60.f / shots_per_minute(a) + 0.06f)) a.fight = max(0.f, a.fight - kDt / kCalmsDown);

        if (frozen) {
            a.fire_wait = max(a.fire_wait, 0.f);
            return;
        }

        // Drawing, reloading, inspecting.
        cool(a.draw_left);
        cool(a.inspect_for);
        cool(a.mode_left);
        if (a.reload_left > 0) {
            a.reload_left -= kDt * (frenzy ? around.rules.frenzy_reload : 1.f);
            if (a.reload_left <= 0) {
                a.reload_left = 0;
                a.loaded[a.slot] = int16_t(w.one_at_a_time ? a.loaded[a.slot] + 1 : w.magazine);
                say(What::kReloaded, a.loadout.weapon[a.slot]);
                if (w.one_at_a_time && !down(kFire)) reload(w, true);
            } else if (w.one_at_a_time && pressed(kFire) && a.loaded[a.slot] > 0) {
                a.reload_left = 0;
            }
        }
        if (pressed(kReload)) reload(w);
        inspect(w);

        if (pressed(kFireMode) && w.full_auto > 0 && a.reload_left <= 0 && a.draw_left <= 0 && a.mode_left <= 0) {
            a.full_auto ^= uint8_t(1 << a.slot);
            a.mode_left = kModeTime;
            a.burst = 0;
            a.inspect_for = 0;
            say(What::kFireMode, a.loadout.weapon[a.slot]).amount = fires_on(a);
        }

        // Swinging.
        if (a.swing_left > 0) {
            a.swing_left -= kDt;
            if (a.swing_left <= 0) {
                a.swing_left = 0;
                const Eye eye = hunter_eye(a);
                Event& e = say(What::kBlow, a.loadout.weapon[a.slot]);
                e.at = eye.at;
                e.direction = eye.direction;
            }
        }

        // Shooting.
        const bool dry = around.solids.water_above(hunter_eye(a).at) <= 0;  // Nothing fires with the head under water.
        const bool trigger = dry && (fires_on(a) ? down(kFire) : pressed(kFire));
        const bool ready = a.fire_wait <= 0 && a.draw_left <= 0 && a.reload_left <= 0 && a.mode_left <= 0;
        if (!trigger || !ready) {
            a.fire_wait = max(a.fire_wait, -kDt);
            return;
        }
        if (w.magazine > 0 && a.loaded[a.slot] <= 0) {
            if (pressed(kFire)) say(What::kDryFire, a.loadout.weapon[a.slot]);
            reload(w);
            a.fire_wait = max(a.fire_wait, -kDt);
            return;
        }
        a.fire_wait = max(a.fire_wait, -kDt) + 60.f / shots_per_minute(a);
        if (w.magazine > 0) {
            shoot(w);
        } else {
            a.swing_left = w.swing_hits_after;
            a.inspect_for = 0;
            ++a.burst;
            a.since_shot = 0;
            say(What::kSwing, a.loadout.weapon[a.slot]).seed = a.burst;
        }
    }

    // --- Props ---

    bool stands(const Pose& at, const Skip& skip) const {
        std::vector<Touch> near;
        around.solids.touches(ShapeId(a.form), at, 0.01f, skip, near);
        return std::any_of(near.begin(), near.end(), [](const Touch& t) { return t.normal.y > 0.6f; });
    }

    void settle_down() {
        Skip skip;
        skip.self = around.self;
        skip.living = true;
        Pose rest;
        const float3 at = a.motion.position;
        bool on_floor = find_rest(around.solids, ShapeId(a.form), a.pose(), skip, rest);
        // Falling past the edge of a table it has not found a floor.
        if (on_floor && !a.motion.grounded) on_floor = at.y - rest.position.y < kHoverAbove && stands(rest, skip);
        if (!on_floor) {
            // It freezes where it is. Only once until it stands on something again, or a Prop could climb on nothing at all,
            // and only over the map.
            RayHit ground;
            Skip map_only;
            map_only.all_bodies = true;
            if (a.motion.grounded || a.hung || !around.solids.ray(at + float3(0, 0.05f, 0), {0, -1, 0}, 30, map_only, ground)) {
                a.lock_waiting = true;
                return;
            }
            rest = find_hold(around.solids, ShapeId(a.form), a.pose(), skip);
        }
        a.hung = !on_floor;
        a.lock_waiting = false;
        a.locked = true;
        a.rest = rest;
        a.motion.velocity = {};
        say(What::kLocked);
    }

    void stand_up() {
        a.lock_waiting = false;
        if (!a.locked) return;
        a.locked = false;
        // Upright again, facing the way it faced.
        const float3 front = rotate(a.turn, {0, 0, 1});
        const Quat upright = turned_by(atan2(front.x, front.z));
        float3 at = a.motion.position + float3(0, 0.02f, 0);
        Skip skip;
        skip.self = around.self;
        skip.living = true;
        if (make_room(around.solids, ShapeId(a.form), upright, skip_overlapping(around.solids, ShapeId(a.form), a.pose(), skip), at, 0.8f)) a.motion.position = at;
        a.turn = upright;
        a.motion.grounded = !a.hung;
        say(What::kUnlocked);
    }

    void change_to(int form, bool free) {
        if (form < 0 || form == a.form) return;
        if (!free && (a.changes <= 0 || a.pause > 0)) return;
        const bool was_locked = a.locked;
        if (!take_form(a, form, around)) {
            a.no_room = 1;
            say(What::kNoRoom);
            return;
        }
        if (!free) {
            --a.changes;
            a.pause = around.rules.action_pause;
        }
        a.chosen = true;
        say(What::kFormChange, form);
        if (was_locked) {
            // In mid-air it stays there in its new form.
            a.motion.grounded = !a.hung;
            a.hung = false;
            settle_down();
        }
    }

    void prop() {
        cool(a.pause);
        cool(a.no_room);
        const bool hiding = around.stage == Stage::kHiding, playing = hiding || around.stage == Stage::kHunt || around.stage == Stage::kFrenzy;
        const int tier = form_table()[size_t(a.form)].tier;

        if (hiding && !a.chosen && in.choice >= 1 && in.choice <= 4) {
            if (a.offered[in.choice - 1] == a.form) {
                a.chosen = true;
            } else {
                change_to(a.offered[in.choice - 1], true);
            }
        }
        if (playing && pressed(kCopy)) change_to(form_in_sight(a, around), hiding && !a.chosen);
        if (playing && pressed(kChange) && a.next_random >= 0) {
            const int form = a.next_random;
            if (a.changes > 0 && a.pause <= 0) {
                change_to(form, false);
                if (a.form == form) a.next_random = -1;
            }
        }
        if (playing && pressed(kDecoy) && a.decoys > 0 && a.pause <= 0 && (a.locked || a.motion.grounded)) {
            --a.decoys;
            a.pause = around.rules.action_pause;
            say(What::kDecoyDropped, a.form);
        }
        if (playing && !hiding && pressed(kFlash) && a.flashes > 0 && a.pause <= 0) {
            --a.flashes;
            a.pause = around.rules.action_pause;
            say(What::kFlashUsed).at = a.motion.position + float3(0, form_table()[size_t(a.form)].size.y * 0.5f, 0);
        }

        if (pressed(kLock)) {
            if (a.locked || a.lock_waiting) stand_up();
            else settle_down();
        } else if (a.locked && pressed(kJump)) {
            stand_up();
        } else if (a.lock_waiting && a.motion.grounded) {
            settle_down();
        }

        if (a.locked) {
            const float spin = (down(kTurnLeft) ? 1.f : 0.f) - (down(kTurnRight) ? 1.f : 0.f);
            if (spin != 0) {
                const Quat turned = unit(a.rest.turn * turned_by(spin * 1.6f * kDt));
                Skip skip;
                skip.self = around.self;
                skip.living = true;
                skip = skip_overlapping(around.solids, ShapeId(a.form), a.rest, skip);
                const float3 lift = rotate(a.rest.turn, {0, 0.006f, 0});
                if (around.solids.fits(ShapeId(a.form), {a.rest.position + lift, turned}, skip, 0.02f)) a.rest.turn = turned;
            }
            // Ease into place over about a tenth of a second, then hold perfectly still.
            const float follow = 1 - exp(-22 * kDt);
            a.motion.position = mix(a.motion.position, a.rest.position, follow);
            a.turn = blend(a.turn, a.rest.turn, follow);
            if (length(a.motion.position - a.rest.position) < 0.0005f && abs(likeness(a.turn, a.rest.turn)) > 0.9999995f) {
                a.motion.position = a.rest.position;
                a.turn = a.rest.turn;
            }
            a.motion.velocity = {};
            a.motion.grounded = !a.hung;
            runs(false);
            return;
        }

        const Gait gait = prop_gait(tier);
        const bool running = runs(down(kSprint) && in.move().x * in.move().x + in.move().y * in.move().y > 0.1f);
        const float3 want = wanted(running ? gait.sprint : gait.walk);
        // The body turns with the camera. Models face +Z, so looking along -Z shows their back.
        Skip skip;
        skip.self = around.self;
        skip.living = true;
        a.turn = turn_in_place(around.solids, ShapeId(a.form), a.turn, blend(a.turn, turned_by(a.yaw + kPi), 1 - exp(-16 * kDt)), skip, a.motion.position);
        if (swims(ShapeId(a.form), a.turn)) {
            swim(ShapeId(a.form), a.turn, running);
            a.hung = false;
            return;
        }
        move(ShapeId(a.form), a.turn, want, gait, tier, tier == 1 ? 1.2f : tier == 2 ? 0.8f : 0.45f, running ? 100 : 60);
        if (a.motion.grounded) a.hung = false;
    }
};

}  // namespace

void Input::set_move(float2 v) {
    right = int8_t(std::lround(clamp(v.x, -1, 1) * 127));
    forward = int8_t(std::lround(clamp(v.y, -1, 1) * 127));
}

void Input::set_look(float yaw_radians_in, float pitch_radians_in) {
    yaw = uint16_t(int64_t(std::lround(double(yaw_radians_in) * (65536.0 / (2 * double(kPi))))) & 0xFFFF);
    pitch = int16_t(std::lround(clamp(pitch_radians_in / (kPi / 2), -1, 1) * 32767));
}

std::vector<SolidShape> match_shapes() {
    std::vector<SolidShape> shapes;
    for (const Form& f : form_table()) shapes.push_back(f.shape());
    shapes.push_back({SolidShape::Kind::kCylinder, {0.6f, 1.75f, 0.6f}});
    shapes.push_back({SolidShape::Kind::kBox, {0.24f, 0.24f, 0.24f}});
    shapes.push_back({SolidShape::Kind::kCylinder, {0.6f, Crouch().tall, 0.6f}});
    return shapes;
}
ShapeId hunter_shape() { return ShapeId(form_table().size()); }
ShapeId probe_shape() { return ShapeId(form_table().size() + 1); }
ShapeId low_hunter_shape() { return ShapeId(form_table().size() + 2); }

void step_actor(Actor& actor, const Input& input, const StepAround& around, std::vector<Event>& events) {
    if (!actor.alive) return;
    const float2 turned(degrees(input.pitch_radians() - actor.pitch), -degrees(wrap_angle(input.yaw_radians() - actor.yaw)));
    actor.yaw = input.yaw_radians();
    actor.pitch = input.pitch_radians();
    Step step{actor, input, around, events};
    if (actor.team == Team::kHunters) step.counter(turned), step.hunter();
    else if (actor.form >= 0) step.prop();
    actor.held = input.buttons;
}

uint16_t take_over(const Actor& a, float& yaw, float& pitch) {
    if (a.team != Team::kHunters || a.since_shot < kBackToRest) return 0;
    yaw = wrap_angle(yaw - radians(a.countered.y));
    pitch = clamp(pitch + radians(a.countered.x), -kPi / 2, kPi / 2);
    return kTakenOver;
}

float3 look_towards(float yaw, float pitch) { return {-sin(yaw) * cos(pitch), sin(pitch), -cos(yaw) * cos(pitch)}; }

Eye hunter_eye(const Actor& a) {
    Eye eye;
    const float up = mix(kHunterEye, Crouch().eye, smoothstep(0, 1, a.crouch));
    eye.at = a.motion.position + float3(0, mix(up, Slide().eye, smoothstep(0, 1, a.low)), 0);
    eye.yaw = a.yaw - radians(a.kicked.y);
    eye.pitch = clamp(a.pitch + radians(a.kicked.x), -kPi / 2, kPi / 2);
    eye.direction = look_towards(eye.yaw, eye.pitch);
    return eye;
}

constexpr float kLens = 0.12f;  // Half of the probe that stands for the camera, which has its origin at its base.

float clear_way(const Solids& solids, float3 from, float3 way, float far) {
    Skip skip;
    skip.all_bodies = true;
    SweepHit hit;
    const float3 base = from - float3(0, kLens, 0);
    return solids.sweep(probe_shape(), {base, {}}, way * far, skip, hit) ? max(0.f, hit.distance - 0.02f) : far;
}

Eye prop_eye(const Actor& a, const Solids& solids) {
    Eye eye;
    eye.yaw = a.yaw;
    eye.pitch = clamp(a.pitch, radians(-80), radians(70));
    eye.direction = look_towards(eye.yaw, eye.pitch);
    const float3 size = a.form >= 0 ? form_table()[size_t(a.form)].size : float3(0.6f, 1.7f, 0.6f);
    // Up from the middle of the body, then back. Stopping at walls means the camera cannot peek through them.
    const float3 middle = a.motion.position + float3(0, max(0.02f + kLens, size.y * 0.5f), 0);
    const float back = 1.5f + 1.1f * max(size.x, max(size.y, size.z));
    // The aim point has to be on the world, not on the player's own body, so looking up starts higher.
    const float3 ahead = rotate(inverse(a.turn), look_towards(eye.yaw, 0));
    const float deep = 0.5f * min(size.x / max(0.01f, abs(ahead.x)), size.z / max(0.01f, abs(ahead.z)));
    const float least = size.y * 0.5f + 0.08f + min(1.6f, tan(max(0.f, eye.pitch)) * deep), rise = max(size.y * 0.5f + 0.3f, least);
    const float most = clear_way(solids, middle, {0, 1, 0}, rise + 0.9f);
    Skip map_only;
    map_only.all_bodies = true;
    const auto in_picture = [&](float up, float room) {
        const float above = up - 0.4f * size.y;  // Its top is enough.
        return above * cos(eye.pitch) < 0.42f * (room - above * eye.direction.y);
    };
    float best_up = min(rise, most), best = clear_way(solids, middle + float3(0, best_up, 0), -eye.direction, back);
    // When something low is right behind, look from above it instead, as long as the body can still be seen.
    for (float higher : {0.3f, 0.6f, 0.9f}) {
        const float up = min(rise + higher, most);
        if (best > back * 0.75f || up <= best_up) break;
        const float3 at = middle + float3(0, up, 0);
        const float room = clear_way(solids, at, -eye.direction, back);
        if (room < best + 0.35f || !in_picture(up, room)) continue;
        const float3 way = middle + float3(0, size.y * 0.35f, 0) - (at - eye.direction * room);
        const float far = length(way);
        if (!solids.clear(at - eye.direction * room, way / far, far, map_only)) continue;
        best_up = up;
        best = room;
    }
    // With a wall right behind, look from just above the body, or it would be below the picture.
    for (float lower : {0.5f, 1.f}) {
        const float up = mix(rise, least, lower);
        if (in_picture(best_up, best) || up >= best_up) break;
        const float room = clear_way(solids, middle + float3(0, up, 0), -eye.direction, back);
        if (room < best - 0.05f) continue;
        best_up = up;
        best = room;
    }
    eye.at = middle + float3(0, best_up, 0) - eye.direction * best;
    return eye;
}

int form_in_sight(const Actor& a, const StepAround& around) {
    if (a.team != Team::kProps || !a.alive) return -1;
    const Eye eye = prop_eye(a, around.solids);
    // The camera is behind the Prop, so what stands between the two does not count, and neither does anything
    // the Prop is standing in, such as a decoy it has just left.
    const float3 from = eye.at + eye.direction * max(0.f, dot(a.motion.position - eye.at, eye.direction));
    Skip skip;
    skip.self = around.self;
    std::vector<Touch> inside;
    around.solids.touches(probe_shape(), {from, {}}, 0, skip, inside);
    for (const Touch& t : inside)
        if (t.body) skip.also.push_back(t.body);
    RayHit hit;
    if (!around.solids.ray(from, eye.direction, around.rules.copy_reach + 1, skip, hit) || !hit.body) return -1;
    if (length(hit.point - a.motion.position) > around.rules.copy_reach) return -1;
    for (const Body& b : around.solids.bodies())
        if (b.id == hit.body && b.shape != ShapeId(a.form)) return b.shape;
    return -1;
}

bool in_a_fight(const Actor& a) { return a.fight >= 0.4f; }

int next_fast_reload(const Actor& a) {
    const uint32_t many = uint32_t(a.weapon().fast_reloads), last = a.fast_reloads & 3, chance = (a.shots * 0x9E3779B9u + a.fast_reloads * 0x85EBCA6Bu) >> 16;
    if (many < 2) return 1;
    const bool another = last >= 1 && last <= many && (many > 2 || last == (a.fast_reloads >> 2 & 3));
    return int(another ? 1 + (last + chance % (many - 1)) % many : 1 + chance % many);
}

bool fires_on(const Actor& a) { return a.weapon().automatic || (a.weapon().full_auto > 0 && a.full_auto >> a.slot & 1); }
float shots_per_minute(const Actor& a) { return a.weapon().full_auto > 0 && fires_on(a) ? a.weapon().full_auto : a.weapon().shots_per_minute; }

float reload_done(const Actor& a) {
    const float whole = time_to_reload(a.weapon(), a.loaded[a.slot] == 0, a.reload_style);
    return a.reload_left > 0 && whole > 0 ? saturate(1 - a.reload_left / whole) : 0;
}

float spread_now(const Actor& a) {
    const Weapon& w = a.weapon();
    if (!w.magazine) return 0;
    const float pace = saturate(length(float2(a.motion.velocity.x, a.motion.velocity.z)) / 4.6f);
    return (mix(w.hip_spread, w.aimed_spread, a.aim) + w.moving_spread * pace * mix(1.f, 0.4f, a.aim)) * mix(1.f, Crouch().spread, a.crouch) + (a.motion.grounded ? 0.f : w.air_spread) + a.shot_heat;
}

float steadiness(const Actor& a) { return mix(1.f, 0.75f, a.aim) * mix(1.f, Crouch().kick, a.crouch); }

float3 pellet_direction(float3 direction, float spread_degrees, uint32_t seed, int pellet) {
    const float2 off = scatter(spread_degrees, seed, pellet);
    const float3 side = normalize(cross(direction, abs(direction.y) < 0.99f ? float3(0, 1, 0) : float3(1, 0, 0))), up = cross(side, direction);
    return normalize(direction + side * tan(radians(off.x)) + up * tan(radians(off.y)));
}

void give_weapons(Actor& a, const Loadout& loadout) {
    a.loadout = allowed(loadout) ? loadout : Loadout{};
    a.slot = 0;
    for (int i = 0; i < kWeaponSlots; ++i) a.loaded[i] = int16_t(weapon_table()[a.loadout.weapon[i]].magazine);
    a.fire_wait = a.reload_left = a.swing_left = a.inspect_for = a.aim = a.shot_heat = 0;
    a.slide_for = a.low = a.slide_asked = a.slide_wait = a.crouch = a.crouch_held = 0;
    a.crouched = false;
    a.fight = a.mode_left = 0;
    a.reload_style = a.full_auto = 0;
    a.kicked = a.kicking = a.countered = {};
    a.burst = 0;
    a.since_shot = 10;
    a.draw_left = a.weapon().draw;
}

bool take_form(Actor& a, int form, const StepAround& around) {
    const float3 front = rotate(a.turn, {0, 0, 1});
    const Quat upright = turned_by(atan2(front.x, front.z));
    Skip skip;
    skip.self = around.self;
    skip.living = true;
    // Decoys and loose objects the old form stood inside of still do not count.
    if (a.form >= 0) skip = skip_overlapping(around.solids, ShapeId(a.form), a.pose(), skip);
    float3 at = a.motion.position + float3(0, 0.01f, 0);
    if (!make_room(around.solids, ShapeId(form), upright, skip, at, 1.6f)) return false;
    a.form = int16_t(form);
    a.motion.position = at;
    a.turn = upright;
    a.locked = false;
    return true;
}

}  // namespace ph
