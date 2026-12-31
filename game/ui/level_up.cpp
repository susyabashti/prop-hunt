// The moment a level is reached. After a match the player's badge comes to the middle, is unscrewed from its seat, and the
// next one is pressed in and locked. Then there is a tiny celebration, with light, confetti and coins on the beats of a
// fanfare. During a match a small sign does the same with the badge of the weapon.
//
// The sounds interface/level-up and interface/weapon-level in art/audio/interface.py and celebrations.py follow the times
// in here. Whoever changes one of them has to change the other.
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

// After a match: to the middle, the change, the celebration, and back.
constexpr float kComes = 0.30f, kStays = 3.90f, kReturns = 0.34f;
constexpr float kHits[] = {0, 0.441f, 0.662f, 0.882f};  // Of the fanfare, after the badge has locked. The last is the big one.
const float2 kStage{720, 372};
constexpr float kLarge = 460;

// The sign in a match goes through the change faster.
constexpr float kSignWaits = 0.55f;                 // The catch itself has to be seen and heard first.
constexpr float kSignFast = 1.9f, kSignOpens = 0.14f, kSignStays = 3.6f, kSignCloses = 0.3f, kSignSeen = 1.4f;
constexpr float kSignHits[] = {0, 0.11f, 0.22f};    // Three quick notes.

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

// Scraps of paper out of a cannon. `way` is where it points, in degrees from straight up, and `size` how large they are.
void throw_confetti(Painter& p, float2 from, float way, float wide, float fast, int many, uint32_t seed, float size, float lasts, float age) {
    if (age < 0 || age > lasts) return;
    const size_t first = p.shapes().size();
    for (uint32_t i = 0; i < uint32_t(many); ++i) {
        const float a = radians(way + wide * (scatter(i, seed) - 0.5f)), v = fast * (0.35f + 0.65f * scatter(i, seed + 1)), own = lasts * (0.7f + 0.3f * scatter(i, seed + 2));
        if (age > own) continue;
        const float2 at = thrown(from, {ph::sin(a) * v, -ph::cos(a) * v}, age, 2.6f, 620) + float2(size * 1.2f * ph::sin(age * (3 + 4 * scatter(i, seed + 3)) + float(i)), 0) * saturate(age);
        const float s = size * (0.7f + 0.6f * scatter(i, seed + 4)), flips = ph::cos(age * (7 + 9 * scatter(i, seed + 5)) + float(i) * 1.7f);
        const Colour c = kConfetti[i % std::size(kConfetti)];
        p.push_turn(at, 360 * scatter(i, seed + 6) + age * 260 * (scatter(i, seed + 7) - 0.5f));
        // The side that is turned away from the light is darker.
        p.box(around(at, s, max(s * 0.62f * std::abs(flips), 1.f)), {.fill = (flips < 0 ? mix(c, kInk, 0.25f) : c).with(saturate((own - age) * 3)), .radius = min(size * 0.1f, 2.f), .smooth = true});
        p.pop();
    }
    if (p.notes) p.notes->flying.push_back({first, p.shapes().size()});
}

// Coins that fly up out of the badge and turn over and over.
void throw_coins(Painter& p, float2 from, float fast, int many, float size, float lasts, float age) {
    if (age < 0 || age > lasts) return;
    const size_t first = p.shapes().size();
    const Cutout coin = burst_look(find_prop_part(PropPart::kBurst, "gold-coin"));
    for (uint32_t i = 0; i < uint32_t(many); ++i) {
        const float a = radians(-75 + 150 * (float(i) + scatter(i, 31)) / float(many)), v = fast * (0.6f + 0.4f * scatter(i, 32));
        const float2 at = thrown(from + float2(ph::sin(a), -ph::cos(a)) * size, {ph::sin(a) * v, -ph::cos(a) * v}, age, 1.1f, 1900);
        const float s = size * (0.8f + 0.4f * scatter(i, 33)), turns = std::abs(ph::cos(age * (8 + 6 * scatter(i, 34)) + float(i)));
        p.push_turn(at, 60 * (scatter(i, 35) - 0.5f) + age * 90 * (scatter(i, 36) - 0.5f));
        p.picture(coin.picture, around(at, s * max(turns, 0.16f), s), saturate((lasts - age) * 4), 0, coin.part);
        p.pop();
    }
    if (p.notes) p.notes->flying.push_back({first, p.shapes().size()});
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
    const bool skipped = ui_.press(id, whole(), false).clicked || ui_.back() || ui_.pressed(Key::kSpace) || ui_.pressed(Key::kReturn) || ui_.pressed(Key::kPadBottom);
    if (skipped && rise_age_ > 0.2f) rise_age_ = max(rise_age_, kStays);
    if (before < kStays && rise_age_ >= kStays) ++pay_level_, pay_age_ = 0;  // From here on the page behind shows the new level.
    const int reached = pay_level_ + (rise_age_ < kStays);

    const float comes = ui_.calm ? 1 : ease_out(between(0, kComes, rise_age_)), goes = between(kStays, kStays + kReturns, rise_age_), back = ui_.calm ? 0 : goes * goes * (3 - 2 * goes);
    const float there = between(0, kComes, rise_age_) * (1 - goes), away = comes * (1 - back), changed = rise_age_ - kComes, locked = changed - kLocked;
    p.fill(whole(), kInk.with(0.86f * there));
    const float big = locked - kHits[std::size(kHits) - 1], bounce = ui_.calm ? 0 : beat(kHits, locked, 7);
    const float shine = (locked >= 0 ? 1 : 0.45f * between(0, kGone, changed)) * there;
    // In one piece: many faint layers would leave rings of green and pink on a dark page.
    if (shine > 0.01f) p.shadow(around(kStage, 680, 680), 340, {.y = 0, .blur = 380, .colour = rgb(0xffc056).with(min((locked >= 0 ? 0.50f + 0.42f * bounce : 0.42f) * shine, 1.f))}, false);
    if (locked >= 0) {                             // Light that turns, and jumps outwards with every hit.
        const float opens = ui_.calm ? 1 : ease_out(between(0, 0.35f, locked)), lit = there * opens * (0.62f + 0.38f * bounce) * (ui_.calm ? 0.6f : 1);
        for (int i = 0; i < 2; ++i) {
            const float wide = (i ? 1050.f : 1500.f) * (0.55f + 0.45f * opens) * (1 + 0.10f * bounce);
            p.push_turn(kStage, ui_.calm ? 8 : (i ? -24.f : 16.f) * locked + 40 * float(i));
            p.picture(kRays, around(kStage, wide, wide), lit * (i ? 0.6f : 0.8f));
            p.pop();
        }
    }
    if (!ui_.calm)
        for (const float hit : {0.f, kHits[std::size(kHits) - 1]})
            if (const float t = locked - hit; t >= 0 && t < 0.12f) p.fill(whole(), kPaper.with(0.34f * (1 - t / 0.12f)));

    // The blow goes through the picture.
    const float jolt = ui_.calm || changed < kSeated ? 0 : 9 * ph::exp(-(changed - kSeated) * 18) + (locked >= 0 ? 6 * ph::exp(-locked * 18) : 0);
    p.push({0, jolt * ph::cos((changed - kSeated) * 70)}, 1);
    const float2 at = home.centre() + (kStage - home.centre()) * away;
    if (!ui_.calm) {                               // Behind the badge, so it looks as if they came out of it.
        p.push_opacity(1 - goes);
        throw_confetti(p, at, 0, 360, 1500, 46, 1, 20, 2.2f, locked);
        throw_coins(p, at, 1500, 22, 74, 1.5f, big);
        p.pop();
    }
    p.push_turn(at, 0, 1 + 0.10f * bounce);
    changing_badge(level_large(reached - 1), level_large(reached), at, mix(home.w, kLarge, away), changed, there);
    p.pop();
    p.pop();

    if (const float words = between(0, 0.3f, locked) * (1 - goes); words > 0) {
        TextStyle t = display(96, kSun).at(Align::kCentre);
        t.outline = 7, t.drop = 8;
        p.push_opacity(saturate(words * 3));
        p.push_turn({720, 674}, 0, ui_.calm ? 1 : mix(0.7f, 1.f, spring_out(between(0, 0.32f, locked))) + 0.16f * bounce);
        p.text("Level " + std::to_string(reached), 720, 620, t);
        p.pop();
        p.pop();
    }
    if (!ui_.calm) {                               // From both sides, over everything, with the last hit.
        p.push_opacity(1 - goes);
        throw_confetti(p, {-20, 900}, 38, 34, 3300, 60, 11, 24, 2.6f, big);
        throw_confetti(p, {1460, 900}, -38, 34, 3300, 60, 21, 24, 2.6f, big);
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
    if (!ui_.calm) throw_confetti(p, badge, 0, 260, 760, 22, 41, 15, 1.0f, locked - kSignHits[2]);  // Few and soon gone: there may be a Prop behind them.
    p.push_turn(badge, 0, 1 + 0.12f * bounce);
    changing_badge(mastery_badge(s.from), mastery_badge(s.to), badge, kBadge, changed, 0);
    p.pop();
    p.text(name, x + 114, y + 17, small);
    p.push_opacity(late);
    p.push_turn({x + 114, y + 58}, 0, 1 + 0.08f * bounce);
    p.text(level, x + 114 + (ui_.calm ? 0 : 10 * (1 - late)), y + 39, large);
    p.pop();
    p.pop();
    p.pop();
    p.pop();
}

}  // namespace ph
