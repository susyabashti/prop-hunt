// The moment a level is reached. After a match the player's badge comes to the middle, is unscrewed from its seat, and the
// next one is pressed in and locked. It is staged like a scene in a film: a dark page, a slow move towards the badge, and light
// that breaks out from behind it when it locks. During a match a small sign does the same with the badge of the weapon.
//
// The sounds interface/level-up and interface/weapon-level in art/audio follow the times in here. Whoever changes one of them
// has to change the other.
#include <algorithm>
#include <cmath>

#include "ui/interface.h"
#include "ui/owned.h"

namespace ph {

using namespace theme;

namespace {

// Of one badge making room for the next, in seconds.
constexpr float kLoose = 0.50f, kGone = 0.62f, kSeated = 0.80f, kTurns = 0.92f, kLocked = 1.04f;
constexpr float kTurn = 38;                        // Degrees, to loosen the old badge and to lock the new one.

// After a match: to the middle, the change, a long look at it, and back.
constexpr float kComes = 0.30f, kStays = 4.65f, kReturns = 0.40f;
constexpr float kHits[] = {0, 0.90f, 1.20f, 1.50f};  // Of the music, after the badge has locked. The last is the big one.
const float2 kStage{720, 380};
constexpr float kLarge = 456, kSeat = 1.31f;       // How large the badge is there, and its seat beside it.
constexpr float kBars = 64;                        // As above and below a film.

// The sign in a match goes through the change faster.
constexpr float kSignWaits = 0.55f;                 // The catch itself has to be seen and heard first.
constexpr float kSignFast = 1.9f, kSignOpens = 0.14f, kSignStays = 3.6f, kSignCloses = 0.3f, kSignSeen = 1.4f;
constexpr float kSignHits[] = {0, 0.11f, 0.22f, 0.33f};

float ease_in(float t) { return t * t * t; }
float between(float from, float to, float age) { return saturate((age - from) / (to - from)); }

// How hard the last of these hits still shakes things, from 1 down to 0.
template <size_t N>
float beat(const float (&hits)[N], float age, float dies) {
    float out = 0;
    for (size_t i = 0; i < N; ++i)
        if (age >= hits[i]) out = max(out * 0.5f, (i + 1 == N ? 1 : 0.55f) * ph::exp(-(age - hits[i]) * dies));
    return out;
}

// Where something is that was thrown and that the air slows down.
float2 thrown(float2 from, float2 speed, float age, float air, float falls) {
    const float t = (1 - ph::exp(-air * age)) / air;
    return from + speed * t + float2(0, falls * (age - t) / air);
}

void light(Painter& p, const Cutout& what, Rect r, float opacity) { p.picture(what.picture, r, saturate(opacity), 0, what.part); }

// Sparks of hot steel from the edge of something round. They cool from white to red and die.
void throw_sparks(Painter& p, float2 from, float radius, float fast, int many, uint32_t seed, float width, float lasts, float age) {
    if (age < 0 || age > lasts) return;
    const size_t first = p.shapes().size();
    for (uint32_t i = 0; i < uint32_t(many); ++i) {
        // Most of them leave at the four lugs, the way the collar turned.
        const float lug = 45 + 90 * float(i % 4), a = radians(lug + 34 * (scatter(i, seed) - 0.5f)), way = a + radians(20 + 75 * scatter(i, seed + 1));
        const float v = fast * (0.25f + 0.75f * scatter(i, seed + 2) * scatter(i, seed + 3) + 0.15f), own = lasts * (0.35f + 0.65f * scatter(i, seed + 4));
        if (age > own) continue;
        const float2 start = from + float2(ph::sin(a), -ph::cos(a)) * radius, speed{ph::sin(way) * v, -ph::cos(way) * v};
        const float t = age / own, long_ago = max(age - 0.035f * (1 - 0.5f * t), 0.f);
        const Colour c = t < 0.35f ? mix(rgb(0xfff6e2), rgb(0xffc56a), t / 0.35f) : mix(rgb(0xffc56a), rgb(0xd8481c), (t - 0.35f) / 0.65f);
        p.stroke(thrown(start, speed, long_ago, 3.2f, 1500), thrown(start, speed, age, 3.2f, 1500), max(width * (1 - 0.6f * t) * (0.6f + 0.7f * scatter(i, seed + 5)), 0.9f), c.with(1 - t * t * t));
    }
    if (p.notes) p.notes->flying.push_back({first, p.shapes().size()});
}

// Embers that rise slowly through the light. The near ones are large and out of focus.
void embers(Painter& p, float2 middle, float age, float opacity) {
    if (age <= 0 || opacity <= 0) return;
    const size_t first = p.shapes().size();
    for (uint32_t i = 0; i < 46; ++i) {
        const float near = scatter(i, 61) * scatter(i, 62), far = 150 + 620 * scatter(i, 63), a = 2 * kPi * scatter(i, 64), t = age + 6 * scatter(i, 65);
        const float2 at = middle + float2(ph::cos(a) * far * 1.25f + 26 * ph::sin(t * (0.5f + scatter(i, 66)) + float(i)), ph::sin(a) * far * 0.62f - (24 + 90 * near) * age + 14 * ph::sin(t * 1.3f));
        const float size = 10 + 74 * near, twinkle = 0.65f + 0.35f * ph::sin(t * (2 + 3 * scatter(i, 67)));
        light(p, light_speck(), around(at, size, size), opacity * twinkle * mix(0.85f, 0.22f, saturate(near * 1.6f)) * between(0, 0.5f + 0.8f * scatter(i, 68), age));
    }
    if (p.notes) p.notes->flying.push_back({first, p.shapes().size()});
}

// A light that passes over the metal of a picture once, from the left to the right.
void glint(Painter& p, const Cutout& what, Rect r, float t) {
    if (t <= 0 || t >= 1) return;
    constexpr int kSteps = 36;
    const float wide = r.w * 0.34f, x = r.x - wide + (r.w + wide) * t;
    for (int i = 0; i < kSteps; ++i) {
        const float s = (float(i) + 0.5f) / kSteps, strong = ph::sin(s * kPi);
        p.push_clip({x + wide * float(i) / kSteps, r.y, wide / kSteps, r.h});
        p.silhouette(what.picture, r, rgb(0xfff2d2).with(0.62f * strong * strong * ph::sin(t * kPi)), what.part);
        p.pop();
    }
}

}  // namespace

bool hides(std::string_view skill) { return skill == kHidingSkill; }
std::string skill_name(std::string_view skill) {
    const int w = hides(skill) ? -1 : find_weapon(std::string(skill).c_str());
    return w < 0 ? "Hiding" : weapon_table()[size_t(w)].name;
}

// A badge in its seat, `age` seconds after it began to make room for the next one. Before that it just sits there.
void Interface::changing_badge(const Cutout& old, const Cutout& next, float2 at, float size, float age, float seat) {
    Painter& p = ui_.paint;
    if (ui_.calm) {                                // The same moment, without anything that moves.
        const float over = between(kSeated, kLocked, age);
        if (over < 1) badge_picture(old, around(at, size, size), 1 - over);
        if (over > 0) badge_picture(next, around(at, size, size), over);
        return;
    }
    // The blow when it lands, and when it locks.
    const float landed = age - kSeated, locked = age - kLocked;
    const float dip = (landed >= 0 ? 0.045f * ph::exp(-landed * 16) : 0) + (locked >= 0 ? 0.03f * ph::exp(-locked * 14) : 0);
    p.push_turn(at, 0, 1 - dip);
    if (seat > 0) {                                // Steel, and in it the brass collar. That turns to let go of the badge, and back to hold the next one.
        const Rect r = around(at, size * kSeat, size * kSeat);
        const Cutout steel = seat_steel(), collar = seat_collar();
        const float opens = 0.5f * ease_out(between(0, kLoose * 0.42f, age)) + 0.5f * ease_out(between(kLoose * 0.5f, kLoose, age));
        light(p, steel, r, seat);
        p.push_turn(at, -kTurn * (opens - ease_out(between(kTurns, kLocked, age))));
        light(p, collar, r, seat);
        p.pop();
        // Half in the dark until the light breaks out.
        const float night = seat * 0.62f * (1 - ease_out(between(0, 0.18f, age - kLocked)));
        if (night > 0.01f) p.silhouette(steel.picture, r, rgb(0x0c0806).with(night), steel.part);
    }
    if (age < kGone) {                             // Two clicks to the left, and it drops out.
        const float click = 0.5f * ease_out(between(0, kLoose * 0.42f, age)) + 0.5f * ease_out(between(kLoose * 0.5f, kLoose, age)), falls = between(kLoose, kGone, age);
        const float shakes = size * 0.012f * between(0, kLoose, age) * (1 - falls);  // More and more.
        p.push({shakes * ph::sin(age * 95), size * 0.22f * falls * falls + shakes * ph::cos(age * 121)}, 1);
        p.push_turn(at, -kTurn * click, 1 + 0.04f * click - 0.3f * falls);
        badge_picture(old, around(at, size, size), 1 - falls * falls);
        p.pop();
        p.pop();
    } else {                                       // From close to the eye down into the seat, and then a turn to the right.
        const float comes = ease_in(between(kGone, kSeated, age)), turns = ease_out(between(kTurns, kLocked, age));
        p.push_turn(at, -kTurn * (1 - turns), mix(2.1f, 1.f, comes));
        badge_picture(next, around(at, size, size), between(kGone, mix(kGone, kSeated, 0.6f), age));
        p.pop();
    }
    p.pop();
    if (locked < 0) return;
    throw_sparks(p, at, size * (seat > 0 ? 0.5f : 0.36f), size * 5.2f, seat > 0 ? 240 : 26, 81, size * (seat > 0 ? 0.0105f : 0.018f), seat > 0 ? 1.7f : 0.6f, locked);
}

// --- After a match ---

// Which levels have to be there in their large pictures by now.
std::array<int, 2> Interface::large_levels() const {
    if (!in_match_ || !results_ || progress.match.reached.empty()) return {0, 0};
    const int now = pay_ && pay_level_ ? pay_level_ : progress.match.level_before;
    return {now, now < kTopLevel ? now + 1 : 0};
}

void Interface::show_rise(float age) {
    if (progress.match.reached.empty()) return;
    pay_level_ = progress.match.level_before;
    pay_age_ = kPayCounting, rise_age_ = age;      // Everything is counted. It waits for this.
}

// Over everything else on the page. `home` is where the badge lies there.
void Interface::rise(Rect home) {
    Painter& p = ui_.paint;
    const float before = rise_age_;
    rise_age_ += ui_.seconds();
    if (before < kComes && rise_age_ >= kComes) ui_.cue(Cue::kLevelUp);

    ui_.raise_layer();
    const WidgetId id = Ui::id("rise");
    ui_.main_action(id);
    const bool skipped = ui_.press(id, whole(), false).clicked || ui_.back() || ui_.pressed(Key::kSpace) || ui_.pressed(Key::kReturn) || ui_.pressed(Key::kPadBottom);
    if (skipped && rise_age_ > 0.2f) rise_age_ = max(rise_age_, kStays);
    if (before < kStays && rise_age_ >= kStays) ++pay_level_, pay_age_ = 0;  // From here on the page behind shows the new level.
    const int reached = pay_level_ + (rise_age_ < kStays);

    const float comes = ui_.calm ? 1 : ease_out(between(0, kComes, rise_age_)), goes = between(kStays, kStays + kReturns, rise_age_), back = ui_.calm ? 0 : goes * goes * (3 - 2 * goes);
    const float there = between(0, kComes, rise_age_) * (1 - goes), away = comes * (1 - back), changed = rise_age_ - kComes, locked = changed - kLocked;
    const Colour dark = rgb(0x0c0806);
    p.fill(whole(), dark.with(there));
    const float big = locked - kHits[std::size(kHits) - 1], bounce = ui_.calm ? 0 : beat(kHits, locked, 4);
    // The camera never stands still: it moves in, slower and slower.
    const float nearer = ui_.calm || changed < 0 ? 1 : 1 + 0.075f * (1 - ph::exp(-changed * 0.55f));
    p.push_turn(kStage, 0, nearer);
    if (changed > 0) {                             // A little light leaks out from behind while the seat is open, and breaks out when it locks.
        const float opens = locked < 0 ? 0 : ui_.calm ? 1 : ease_out(between(0, 0.5f, locked));
        const float lit = there * (locked < 0 ? 0.20f * between(0, kGone, changed) * (1 - 0.6f * between(kGone, kSeated, changed)) : mix(0.2f, 0.58f + 0.42f * bounce, opens));
        for (int i = 0; i < 2; ++i) {
            const float wide = (i ? 1500.f : 1980.f) * (0.62f + 0.38f * opens);
            p.push_turn(kStage, ui_.calm ? 0 : (i ? -3.2f : 2.4f) * changed + 130 * float(i));
            light(p, light_shafts(), around(kStage, wide, wide), lit * (i ? 0.75f : 1));
            p.pop();
        }
    }
    if (!ui_.calm) embers(p, kStage, changed - kSeated, there * (locked < 0 ? 0.3f : 1));

    // The blow goes through the picture.
    const float jolt = ui_.calm || changed < kSeated ? 0 : 9 * ph::exp(-(changed - kSeated) * 18) + (locked >= 0 ? 6 * ph::exp(-locked * 18) : 0);
    p.push({0, jolt * ph::cos((changed - kSeated) * 70)}, 1);
    const float2 at = home.centre() + (kStage - home.centre()) * away;
    changing_badge(level_large(reached - 1), level_large(reached), at, mix(home.w, kLarge, away), changed, there);
    if (!ui_.calm && locked > 0) glint(p, level_large(reached), around(at, mix(home.w, kLarge, away), mix(home.w, kLarge, away)), (locked - 0.34f) / 0.9f);
    p.pop();
    if (!ui_.calm) throw_sparks(p, at, kLarge * 0.5f, 1900, 130, 171, 4, 1.4f, big);  // Once more with the last hit.
    if (!ui_.calm)                                 // The streak across the lens, when it locks and with the big hit.
        for (const float hit : {locked, big})
            if (hit >= 0 && hit < 1.6f) {
                const float strong = ph::exp(-hit * 1.9f) * there, wide = 2300 * (0.7f + 0.3f * ease_out(between(0, 0.25f, hit)));
                light(p, light_streak(), around(kStage, wide, wide / 8 * (0.8f + 0.9f * strong)), strong);
                light(p, light_streak(), around(kStage, wide * 0.6f, wide / 5 * strong), strong * 0.8f);
            }
    p.pop();
    if (!ui_.calm && locked >= 0 && locked < 0.10f) p.fill(whole(), rgb(0xffe9c4).with(0.18f * (1 - locked / 0.10f)));

    // The bars of a film close in, and between them the title appears the way titles do.
    if (const float bar = kBars * (ui_.calm ? 1 : ease_out(there)); there > 0) {
        const Rect all = whole();
        p.fill({all.x, all.y, all.w, bar - all.y}, dark.with(there));
        p.fill({all.x, theme::kHeight - bar, all.w, all.bottom() - theme::kHeight + bar}, dark.with(there));
    }
    if (const float words = between(0.10f, 0.75f, locked) * (1 - goes); words > 0) {
        TextStyle t = display(58, rgb(0xffe3ae)).at(Align::kCentre);
        t.spacing = ui_.calm ? 14 : 9 + 5 * (1 - ph::exp(-locked * 0.9f)) + 2 * between(0, 4, locked);
        t.shadow = {.y = 0, .blur = 26, .colour = rgb(0xff9d3c).with(0.55f)};
        const std::string title = "LEVEL " + std::to_string(reached);
        p.push_opacity(words);
        p.text(title, 720 + t.spacing * 0.5f, 732, t);
        p.pop();
    }
    ui_.lower_layer();
    if (rise_age_ >= kStays + kReturns) rise_age_ = -1;
}

// --- During a match ---

// Looks for weapon levels that were reached. A catch counts at once: the server only tells what a round has paid when it is
// over, but every Hunter sees whom they caught. What else a round pays comes on top then, and never takes a level away.
void Interface::watch_weapon_levels(const HudState& hud) {
    if (!in_match_) return void(signs_ = {});
    const auto level_of = [&](std::string_view skill) { return progress.mastery_of(skill).level; };
    if (hud.round != signs_.round) {
        const bool first = signs_.round < 0 || hud.round < signs_.round;
        signs_.round = hud.round;
        signs_.before.clear();
        if (first) signs_.told.clear(), signs_.next.clear(), signs_.age = -1;
        for (const Weapon& w : weapon_table()) signs_.before[w.id] = progress.mastery_xp(w.id);
    }
    const bool alone = std::count_if(hud.players.begin(), hud.players.end(), [](const HudPlayer& p) { return !p.bot && p.connected; }) < 2;
    const auto look = [&](const std::string& skill, int level) {
        const auto [told, fresh] = signs_.told.try_emplace(skill, level);
        if (fresh || level <= told->second) return;
        const auto waiting = std::find_if(signs_.next.begin(), signs_.next.end(), [&](const Sign& s) { return s.skill == skill; });
        if (waiting != signs_.next.end() && signs_.age < 0) waiting->to = level;
        else {
            if (signs_.next.empty()) signs_.rest = kSignWaits;
            signs_.next.push_back({skill, told->second, level});
        }
        told->second = level;
    };
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const std::string id = weapon_table()[w].id;
        signs_.told.try_emplace(id, mastery_at(signs_.before[id]).level);
        look(id, max(level_of(id), mastery_at(signs_.before[id] + Progress::mastery_for_catches(int(w), hud.caught[w], alone)).level));
    }
    look(std::string(kHidingSkill), level_of(kHidingSkill));
}

// The sign itself. `y` is where it has room, or below 0 while it has none. Then it waits.
void Interface::weapon_sign(float y) {
    if (signs_.next.empty()) return;
    if (y < 0) {                                   // Whoever has not seen the badge lock in gets to see it again.
        if (signs_.age >= kSignSeen) signs_.next.erase(signs_.next.begin());
        signs_.age = -1;
        return;
    }
    Painter& p = ui_.paint;
    const Sign& s = signs_.next.front();
    const std::string name = skill_name(s.skill), level = "Level " + std::to_string(s.to);
    if (signs_.age < 0) {
        if ((signs_.rest -= ui_.seconds()) > 0) return;
        signs_.age = 0;
        ui_.cue(Cue::kWeaponLevel);
        speak(name + ", now level " + std::to_string(s.to));
    } else signs_.age += ui_.seconds();
    const float age = signs_.age, open = ui_.calm ? 1 : ease_out(age / kSignOpens), out = between(kSignStays, kSignStays + kSignCloses, age);
    if (out >= 1) {
        signs_.next.erase(signs_.next.begin());
        signs_.age = -1;
        return;
    }
    constexpr float kBadge = 120, kHigh = 90;
    const TextStyle large = display(34, kSun), small = body(18, kPaper);
    const float words = max(p.measure(name, small), p.measure(level, large)), wide = 114 + words + 28, changed = (age - kSignOpens) * kSignFast;
    const float x = 720 - (wide + 14) * 0.5f + 14, late = ui_.calm ? 1 : ease_out(between(kSeated, kLocked, changed));
    p.push_opacity(saturate(age / 0.1f) * (1 - out));
    p.push({0, ui_.calm ? 0 : -14 * (1 - open) - 14 * out * out}, 1);
    const Rect r{x, y, wide, kHigh};
    ui_.smoke(r, 27, 0.72f);
    if (const float lit = changed - kLocked; !ui_.calm && lit > 0 && lit < 0.6f) p.box(r, {.radius = 27, .line = 3.5f, .line_colour = kSun.with(1 - lit / 0.6f), .smooth = true});
    const float2 badge{x + 44, y + kHigh * 0.5f};
    const float locked = (changed - kLocked) / kSignFast, bounce = ui_.calm ? 0 : beat(kSignHits, locked, 12);
    p.push_turn(badge, 0, 1 + 0.06f * bounce);
    changing_badge(mastery_badge(s.from), mastery_badge(s.to), badge, kBadge, changed, 0);
    p.pop();
    p.text(name, x + 114, y + 17, small);
    p.push_opacity(late);
    p.push_turn({x + 114, y + 58}, 0, 1 + 0.04f * bounce);
    p.text(level, x + 114 + (ui_.calm ? 0 : 10 * (1 - late)), y + 39, large);
    p.pop();
    p.pop();
    p.pop();
    p.pop();
}

}  // namespace ph
