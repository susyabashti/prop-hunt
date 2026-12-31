// The moment a level is reached. After a match the player's badge comes to the middle, is unscrewed from its seat, and the
// next one is pressed in and locked. During a match a small sign does the same with the badge of the weapon.
//
// The sounds interface/level-up and interface/weapon-level in art/audio/interface.py follow the times in here. Whoever
// changes one of them has to change the other.
#include <algorithm>
#include <cmath>

#include "ui/interface.h"
#include "ui/owned.h"

namespace ph {

using namespace theme;

namespace {

// Of one badge making room for the next, in seconds.
constexpr float kLoose = 0.24f, kGone = 0.38f, kSeated = 0.56f, kTurns = 0.70f, kLocked = 0.82f;
constexpr float kTurn = 38;                        // Degrees, to loosen the old badge and to lock the new one.

// After a match: to the middle, the change, a moment to look at it, and back.
constexpr float kComes = 0.30f, kStays = 2.60f, kReturns = 0.34f;
const float2 kStage{720, 372};
constexpr float kLarge = 460;

// The sign in a match goes through the change faster.
constexpr float kSignWaits = 0.55f;                 // The catch itself has to be seen and heard first.
constexpr float kSignFast = 1.45f, kSignOpens = 0.14f, kSignStays = 3.6f, kSignCloses = 0.3f, kSignSeen = 1.4f;

float ease_in(float t) { return t * t * t; }
float between(float from, float to, float age) { return saturate((age - from) / (to - from)); }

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
    const float dip = (landed >= 0 ? 0.05f * ph::exp(-landed * 16) : 0) + (locked >= 0 ? 0.035f * ph::exp(-locked * 14) : 0);
    p.push_turn(at, 0, 1 - dip);
    if (seat > 0) {                                // Brass, with a dark hollow and four notches. It turns a little with the badge.
        const float r = size * 0.45f, line = max(size * 0.009f, 1.5f), rim = size * 0.052f;
        p.push_opacity(seat);
        p.push_turn(at, age < kSeated ? -kTurn * 0.25f * ease_out(between(0, kLoose, age)) : -kTurn * 0.25f * (1 - ease_out(between(kTurns, kLocked, age))));
        for (int i = 0; i < 4; ++i) {
            p.push_turn(at, 45 + 90 * float(i));
            p.box(around(at - float2(0, r + rim * 0.1f), size * 0.13f, rim * 1.7f), {.fill = rgb(0xf0c878), .fill_low = rgb(0xa06a2c), .radius = rim * 0.45f, .line = line, .smooth = true});
            p.pop();
        }
        p.pop();
        p.box(around(at, r * 2, r * 2), {.fill = rgb(0xf6d48a), .fill_low = rgb(0x8f5a24), .radius = r, .line = line, .smooth = true});
        p.box(around(at, (r - rim) * 2, (r - rim) * 2), {.fill = rgb(0x1a100b), .fill_low = rgb(0x4a3222), .radius = r - rim, .line = line, .smooth = true});
        if (locked >= 0) p.arc(at, r - rim * 0.5f, rim * 0.5f, -90, 360 * ease_out(between(0, 0.3f, locked)), kSun.with(1 - 0.75f * between(0.3f, 0.9f, locked)));
        p.pop();
    }
    if (age < kGone) {                             // Two clicks to the left, and it drops out.
        const float click = 0.5f * ease_out(between(0, kLoose * 0.42f, age)) + 0.5f * ease_out(between(kLoose * 0.5f, kLoose, age)), falls = between(kLoose, kGone, age);
        p.push({0, size * 0.22f * falls * falls}, 1);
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
    if (locked < 0 || locked > 0.7f) return;
    // Light off the rim, and sparks.
    const float t = locked / 0.7f, out = ease_out(t);
    p.arc(at, size * (0.5f + 0.42f * out), size * 0.045f * (1 - t), 0, 360, kSun.with((1 - t) * (1 - t)));
    for (uint32_t i = 0; i < 26; ++i) {
        const float a = 2 * kPi * (float(i) + 0.8f * scatter(i, 1)) / 26, fast = 0.35f + 0.55f * scatter(i, 2), lasts = 0.35f + 0.35f * scatter(i, 3), s = locked / lasts;
        if (s >= 1) continue;
        const float2 way{ph::cos(a), ph::sin(a)};
        const float far = size * (0.47f + fast * ease_out(s)), tail = size * 0.10f * (1 - s) * fast;
        const float2 falls{0, size * 0.16f * s * s};
        p.stroke(at + way * far + falls, at + way * (far - tail) + falls, max(size * 0.011f * (1 - s), 0.8f), mix(kPaper, kSun, s).with(1 - s * s));
    }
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
    const bool skipped = ui_.press(id, whole(), false).clicked || ui_.back() || ui_.pressed(Key::kSpace);
    if (skipped && rise_age_ > 0.2f) rise_age_ = max(rise_age_, kStays);
    if (before < kStays && rise_age_ >= kStays) ++pay_level_, pay_age_ = 0;  // From here on the page behind shows the new level.
    const int reached = pay_level_ + (rise_age_ < kStays);

    const float comes = ui_.calm ? 1 : ease_out(between(0, kComes, rise_age_)), goes = between(kStays, kStays + kReturns, rise_age_), back = ui_.calm ? 0 : goes * goes * (3 - 2 * goes);
    const float there = between(0, kComes, rise_age_) * (1 - goes), away = comes * (1 - back), changed = rise_age_ - kComes, locked = changed - kLocked;
    p.fill(whole(), kInk.with(0.86f * there));
    const float shine = (locked >= 0 ? 1 : 0.25f * between(0, kGone, changed)) * there;
    // In one piece: many faint layers would leave rings of green and pink on a dark page.
    if (shine > 0.01f) p.shadow(around(kStage, 680, 680), 340, {.y = 0, .blur = 380, .colour = rgb(0xffc056).with((locked >= 0 ? 0.50f + 0.42f * ph::exp(-locked * 5) : 0.42f) * shine)}, false);
    if (!ui_.calm && locked >= 0 && locked < 0.12f) p.fill(whole(), kPaper.with(0.34f * (1 - locked / 0.12f)));

    // The blow goes through the picture.
    const float jolt = ui_.calm || changed < kSeated ? 0 : 9 * ph::exp(-(changed - kSeated) * 18) + (locked >= 0 ? 6 * ph::exp(-locked * 18) : 0);
    p.push({0, jolt * ph::cos((changed - kSeated) * 70)}, 1);
    const float2 at = home.centre() + (kStage - home.centre()) * away;
    changing_badge(level_large(reached - 1), level_large(reached), at, mix(home.w, kLarge, away), changed, there);
    p.pop();

    if (const float words = between(0, 0.3f, locked) * (1 - goes); words > 0) {
        TextStyle t = display(96, kSun).at(Align::kCentre);
        t.outline = 7, t.drop = 8;
        p.push_opacity(saturate(words * 3));
        p.push_turn({720, 674}, 0, ui_.calm ? 1 : mix(0.7f, 1.f, spring_out(between(0, 0.32f, locked))));
        p.text("Level " + std::to_string(reached), 720, 620, t);
        p.pop();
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
    changing_badge(mastery_badge(s.from), mastery_badge(s.to), {x + 44, y + kHigh * 0.5f}, kBadge, changed, 0);
    p.text(name, x + 114, y + 17, small);
    p.push_opacity(late);
    p.text(level, x + 114 + (ui_.calm ? 0 : 10 * (1 - late)), y + 39, large);
    p.pop();
    p.pop();
    p.pop();
}

}  // namespace ph
