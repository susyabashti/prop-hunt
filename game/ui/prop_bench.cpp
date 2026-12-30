// What the player's Prop does: the smoke of a new disguise, what bursts out of its decoys, and its last laugh. It is a part of
// the Loadout. A barrel stands where the weapons do, and shows each of them when it is clicked.
#include <algorithm>
#include <cmath>

#include "ui/interface.h"
#include "ui/owned.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

constexpr float kTrialLasts = 1.5f;
const char* when(PropPart part) {
    return part == PropPart::kSmoke ? "When you take a new disguise" : part == PropPart::kBurst ? "When a Hunter shoots your decoy" : "When the round ends and nobody found you";
}
Colour smoke_colour(int which) { return rgb(prop_parts(PropPart::kSmoke)[size_t(which)].colour); }

}  // namespace

std::string Interface::words_about_gift(const PropGift& gift) const { return std::string(prop_parts(gift.part)[size_t(gift.which)].name) + ", " + gift_words(gift); }

void Interface::gift_picture(const PropGift& gift, Rect r) {
    Painter& p = ui_.paint;
    const float one = min(r.w, r.h) / 48;
    const float2 corner = r.centre() - float2(24, 24) * one;
    const auto at = [&](float x, float y, float wide, float high) { return around(corner + float2(x, y) * one, wide * one, high * one); };
    if (gift.part == PropPart::kSmoke) {
        const float3 balls[] = {{17, 27, 12.5f}, {30, 19, 12.5f}, {34, 31, 10.5f}, {24, 33, 10.5f}};
        for (const float edge : {0.f, 2.f})
            for (const float3& b : balls) p.fill(at(b.x, b.y, 2 * (b.z - edge), 2 * (b.z - edge)), edge > 0 ? smoke_colour(gift.which) : kInk, (b.z - edge) * one);
        p.fill(at(27, 15, 8, 8), kPaper.with(0.5f), 4 * one);
        p.fill(at(13, 24, 6, 6), kPaper.with(0.5f), 3 * one);
    } else if (gift.part == PropPart::kBurst && gift.which == 0) {
        const float3 papers[] = {{8, 12, 20}, {22, 6, -30}, {36, 13, 50}, {13, 28, -15}, {28, 22, 10}, {40, 30, -40}, {20, 38, 35}, {33, 39, -10}};
        for (size_t i = 0; i < std::size(papers); ++i) {
            const Rect paper = at(papers[i].x, papers[i].y, 9, 6);
            p.push_turn(paper.centre(), papers[i].z);
            p.box(paper, {.fill = kConfetti[i % std::size(kConfetti)], .radius = 1.5f * one, .smooth = true});
            p.pop();
        }
    } else if (gift.part == PropPart::kBurst) {
        const Cutout look = burst_look(gift.which);
        p.picture(look.picture, at(24, 24, 48, 48), 1, 0, look.part);
    } else if (gift.which < kLaughHop) {
        p.icon("whistle", at(24, 24, 40, 40), kInk);
    } else {
        // The barrel in the middle of it.
        const Cutout look = trial_barrel();
        const auto line = [&](float x0, float y0, float x1, float y1) { p.stroke(corner + float2(x0, y0) * one, corner + float2(x1, y1) * one, 2.6f * one, kInk); };
        if (gift.which == kLaughHop) {
            p.picture(look.picture, at(24, 18, 34, 34), 1, 0, look.part);
            line(17, 40, 31, 40), line(20, 45, 28, 45);
        } else if (gift.which == kLaughSpin) {
            p.picture(look.picture, at(24, 24, 32, 32), 1, 0, look.part);
            for (const float from : {200.f, 20.f}) p.arc(corner + float2(24, 24) * one, 21 * one, 2.6f * one, from, 110, kInk);
        } else {
            p.push_turn(corner + float2(24, 42) * one, 13);
            p.picture(look.picture, at(24, 24, 36, 36), 1, 0, look.part);
            p.pop();
            line(6, 14, 6, 26), line(1.5f, 17, 1.5f, 23);
        }
    }
}

void Interface::try_out() {
    trial_ = {.what = {prop_part_, profile.prop[prop_part_]}, .age = 0, .times = trial_.times + 1};
    const int which = trial_.what.which;
    ui_.cue(prop_part_ == PropPart::kSmoke ? Cue::kDisguise : prop_part_ == PropPart::kBurst ? Cue::kDecoy : which < kLaughHop ? Cue(int(Cue::kWhistle) + which) : Cue::kPress);
}

// The barrel, and what is happening to it.
void Interface::trial(float2 middle, float size) {
    Painter& p = ui_.paint;
    const PropGift what = trial_.what;
    const float age = trial_.age, part = saturate(age / kTrialLasts);
    const bool on = age < 3;
    Rect r = around(middle, size, size);
    float opacity = 1, lean = 0, wide = 1, tall = 1, high = 0;
    if (on && what.part == PropPart::kBurst && age < kTrialLasts) {
        opacity = age < 0.06f ? 1 - age / 0.06f : saturate((part - 0.72f) / 0.12f);
        wide = tall = age < 0.06f ? 1.12f : 0.8f + 0.2f * spring_out(saturate((part - 0.72f) / 0.28f));
    }
    if (on && !ui_.calm && age < kTrialLasts) {
        if (what.part == PropPart::kSmoke) tall = 1 - 0.15f * std::cos(age * 14) * exp(-5 * age), wide = 2 - tall;
        if (what.part == PropPart::kLaugh && what.which < kLaughHop) tall = 1 + 0.06f * sin(age * 13) * exp(-3.5f * age), wide = 2 - tall;
        if (what.part == PropPart::kLaugh && what.which == kLaughHop) {
            const float hop = part * 3 - std::floor(part * 3);
            high = 4 * hop * (1 - hop) * 84 * (1 - 0.3f * part);
        }
        if (what.part == PropPart::kLaugh && what.which == kLaughSpin) wide = std::cos(4 * kPi * smoothstep(0, 1, part)), high = 30 * sin(part * kPi);
        if (what.part == PropPart::kLaugh && what.which == kLaughWobble) lean = 13 * sin(part * 8 * kPi) * (1 - part);
    }
    // A pool of shade that stays on the ground.
    p.shadow({middle.x - size * 0.26f, r.bottom() - 22 - 5000, size * 0.52f, 26}, 13, {5000, 40, kInk.with(0.6f * opacity)});
    Cutout look = trial_barrel();
    if (wide < 0) std::swap(look.part.x, look.part.z), wide = -wide;
    const float foot = r.bottom() - 6;
    r = {middle.x - size * wide * 0.5f, foot - (size - 6) * tall - high, size * wide, size * tall};
    p.push_turn({middle.x, foot}, lean);
    if (opacity > 0 && r.w > 1) p.picture(look.picture, r, opacity, 0, look.part);
    p.pop();
    if (!on || ui_.calm) return;

    uint32_t dice = 0;
    const auto roll = [&](int i) { return scatter(uint32_t(trial_.times * 64 + i), dice++); };
    if (what.part == PropPart::kSmoke) {
        for (int i = 0; i < 22; ++i) {
            dice = 0;
            const float way = 2 * kPi * roll(i), life = 0.8f + 0.5f * roll(i), t = age / life;
            const float x = middle.x + (roll(i) - 0.5f) * 170 + cos(way) * 90 * age, y = middle.y + (roll(i) - 0.5f) * 230 + (sin(way) * 60 - 50) * age;
            const float half = (50 + 60 * roll(i)) * min(1.f, age * 7 + 0.3f) * (1 + age * 0.4f);
            if (t >= 1) continue;
            const float there = min((1 - t) * 2.5f, 1.f);
            const Colour colour = smoke_colour(what.which);
            // Soft at its edge, and lit from above.
            const auto ball = [&](float2 at, float radius, float soft, Colour c) { p.shadow({at.x - radius, at.y - radius - 5000, 2 * radius, 2 * radius}, radius, {5000, soft, c}); };
            ball({x, y}, half * 0.82f, half * 0.55f, mix(colour, kInk, 0.12f).with(0.75f * there));
            ball({x - half * 0.12f, y - half * 0.16f}, half * 0.6f, half * 0.6f, mix(colour, kPaper, 0.35f).with(0.8f * there));
        }
    } else if (what.part == PropPart::kBurst) {
        const Cutout one = burst_look(max(what.which, 1));
        const bool paper = what.which == 0;
        for (int i = 0; i < (paper ? 60 : 30); ++i) {
            dice = 0;
            const float life = 1.5f + 0.7f * roll(i), way = 2 * kPi * roll(i), fast = 200 + 620 * roll(i), slowed = (1 - exp(-0.8f * age)) / 0.8f;
            const float turned = way * 3 + (roll(i) - 0.5f) * 14 * age, wideness = 62 + 34 * roll(i);
            if (age >= life) continue;
            const float2 at{middle.x + cos(way) * fast * slowed, middle.y + (sin(way) * fast - 420) * age + 750 * age * age};
            p.push_opacity(min((life - age) * 4, 1.f));
            p.push_turn(at, degrees(turned));
            if (paper) p.box(around(at, 18, max(12 * std::fabs(cos(age * 9 + turned)), 1.f)), {.fill = kConfetti[size_t(i) % std::size(kConfetti)], .smooth = true});
            else p.picture(one.picture, around(at, wideness, wideness), 1, 0, one.part);
            p.pop();
            p.pop();
        }
    }
}

void Interface::prop_bench() {
    const float2 middle{590, 390};
    constexpr float kSize = 380;
    const PropPart part = prop_part_;
    const int chosen = profile.prop[part];

    // A click on the barrel shows it once more.
    const WidgetId barrel = Ui::id("try-it");
    const Rect r = around(middle, 300, 400);
    const Press press = ui_.press(barrel, r);
    ui_.focus_ring(r, 40, press.focus);
    ui_.name(barrel, "Try it", when(part)), ui_.kind(barrel, "button");
    trial_.age += ui_.seconds();
    loadout_name(prop_parts(part)[size_t(chosen)].name, when(part));

    static const std::vector<std::string_view> parts = {"Smoke", "Burst", "Laugh"};
    constexpr float kLeft = 1046;
    const WidgetId tray = Ui::id("prop-part");
    if (const int next = ui_.choice(tray, kLeft, 128, 50, parts, int(part), 19); next != int(part))
        then_ = [this, next] { prop_part_ = PropPart(next), trial_ = {}, carry_ = {}; };
    ui_.name(tray, "Your Prop");

    const auto all = prop_parts(part);
    std::vector<Tile> tiles;
    std::vector<int> owned;
    for (int i = 0; i < int(all.size()); ++i)
        if (progress.owns(part, i)) tiles.push_back({Ui::id("part", i), {}, all[size_t(i)].name, i == chosen}), owned.push_back(i);
    const int clicked = loadout_tiles(tiles, {1034, 186, 378, 650}, 2, {164, 134}, 14, {12, 12, 140, 84}, 17, [&](int i, Rect tile, bool) { gift_picture({part, owned[size_t(i)]}, around({tile.centre().x, tile.y + 53}, 74, 74)); });
    for (size_t i = 0; i < tiles.size(); ++i)
        if (ui_.wants_words(tiles[i].id)) ui_.name(tiles[i].id, tiles[i].name, when(part));
    loadout_hints(ui_.glide(Ui::id("loadout-keys"), ui_.focus() ? 1 : 0, 0.2f));

    // Last, because pieces may fly anywhere.
    if (ui_.paint.notes && trial_.age < 3) ui_.paint.lie_over();
    trial(middle, kSize);
    if (clicked >= 0) {
        if (owned[size_t(clicked)] != chosen) {
            profile.prop[part] = uint8_t(owned[size_t(clicked)]);
            ask(Request::What::kLoadoutChanged);
        }
        try_out();
    } else if (press.clicked) {
        try_out();
    }
}

}  // namespace ph
