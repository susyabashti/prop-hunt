// The badges that go with a name: those for great rounds, those for each weapon, and the one of the year for whoever gets to
// the top. What earns them is in progress/honours.h.
#include <algorithm>
#include <cmath>
#include <iterator>

#include "ui/interface.h"
#include "ui/owned.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

constexpr Colour kMissing = kInk.with(0.42f);      // The shape of a badge that is still to come.
constexpr float kLeft = 168, kWordsAt = 850;
constexpr int kAcross = 4;                         // Badges on the wall.

const char* const kTimes[] = {"first", "second", "third", "fourth", "fifth"};
const char* const kStones[] = {"pearl", "emerald", "sapphire", "amethyst", "ruby"};  // As in art/badges/year.py.
static_assert(std::size(kTimes) == size_t(kMostTimes) && std::size(kStones) == size_t(kMostTimes));


}  // namespace

// --- Shared ---

void Interface::badge_picture(const Cutout& badge, Rect r, float opacity) { ui_.paint.picture(badge.picture, r, opacity, 0, badge.part); }

int Interface::next_time() const {
    const auto at = progress.years.find(year());
    return at == progress.years.end() ? 1 : at->second + 1;
}

// One line at the bottom about what the player points at.
void Interface::pointed_words(std::string_view words) {
    if (!words.empty()) ui_.text_within(words, kLeft, kWordsAt, 1440 - 2 * kLeft, Ui::title(23));
}

// The way to the badge of the year. True when it was pressed.
bool Interface::year_button(Rect r) {
    const WidgetId id = Ui::id("take-badge");
    ui_.focus_first(id);
    ui_.main_action(id);
    if (!ui_.button(id, r, "Take your badge", {.kind = ButtonKind::kMain, .text = 34})) return false;
    then_ = [this] { go(Screen::kYear); };
    return true;
}

// --- On the Rewards screen ---

void Interface::show_rewards(RewardsPage page) {
    show(Screen::kRewards);
    to_rewards(page);
}

void Interface::to_rewards(RewardsPage page) {
    rewards_page_ = page;
    track_ = {}, carry_ = {}, badges_at_ = {};
    ui_.forget_focus();
    if (page == RewardsPage::kWanted) open_posters(), ui_.set_focus(Ui::id("poster", 0));
    else if (page == RewardsPage::kWall) ui_.set_focus(Ui::id("badge", 0));
    else if (page == RewardsPage::kMastery) ui_.set_focus(Ui::id("mastery", 0));
    else ui_.set_focus(Ui::id("track"));
    speak(words_for_rewards(), true);
    if (ui_.focus()) ui_.forget_words();           // Then what has the focus says what it is.
}

// How the others see you. The badges in it lead to all of them.
void Interface::name_card(Rect r) {
    Painter& p = ui_.paint;
    p.box(r, {.fill = rgb(0x33241b).with(ui_.solid ? 1.f : 0.94f), .radius = 28, .shadow = {8, 18, kInk.with(0.4f)}});
    int mine = 0;
    for (size_t h = 0; h < hunter_kinds.size(); ++h)
        if (hunter_kinds[h].id == profile.hunter) mine = int(h);
    hunter_face(mine, {r.x + 20, r.y + 20, 84, 72}, 18);
    const std::string who = menu_.account.ours() && !menu_.account.name.empty() ? menu_.account.full_name() : "You";
    ui_.text_within(who, r.x + 122, r.y + 43, r.w - 122 - 112, display(30, kPaper));
    level_picture(progress.level, {r.right() - 106, r.y + 10, 92, 92});

    float x = r.x + 16;
    const float middle = r.y + 158;
    bool chosen = false;
    const auto place = [&](WidgetId id, float wide, const Cutout* badge, std::string_view name) {
        const Rect at = around({x + wide * 0.5f, middle}, wide, wide);
        x = at.right() + 12;
        const Press press = ui_.press(id, at);
        ui_.focus_ring(at, wide * 0.5f, press.focus);
        if (badge) badge_picture(*badge, at.grown(ui_.calm ? 0 : 3 * press.hover));
        else {
            const Rect gap = at.grown(-8);
            if (press.hover > 0.01f) p.fill(gap, kPaper.with(0.14f * press.hover), gap.h * 0.5f);
            ui_.dashed_box(gap, gap.h * 0.5f, 3, 8, kPaper.with(0.5f));
        }
        ui_.name(id, name), ui_.kind(id, "button");
        chosen = chosen || press.clicked;
    };
    if (!progress.years.empty()) {
        const auto [when, times] = *progress.years.rbegin();
        const Cutout badge = year_badge(when, times);
        place(Ui::id("card-year"), 84, &badge, "Badge of " + std::to_string(when));
    }
    for (int i = 0; i < Honours::kWorn; ++i) {
        const Badge b = progress.worn[size_t(i)];
        const bool there = progress.has(b);
        const Cutout badge = there ? earned_badge(b) : Cutout();
        place(Ui::id("card-badge", i), 78, there ? &badge : nullptr, there ? badge_kind(b).name : "Choose a badge");
    }
    if (chosen) then_ = [this] {
        ui_.cue(Cue::kTab);
        if (screen_ != Screen::kRewards) go(Screen::kRewards);
        to_rewards(RewardsPage::kWall);
    };
}

std::string Interface::words_about_badge(Badge b) const {
    const BadgeKind& kind = badge_kind(b);
    std::string out = kind.how;
    if (kind.times > 1 && !progress.has(b)) out += ", " + grouped(progress.count_for(b)) + " so far";
    return out;
}

// All that can be earned. One that is still to come is only a shape, and says how to get it.
void Interface::badge_wall() {
    Painter& p = ui_.paint;
    std::string words = "Choose up to three for your name card";
    const std::vector<Badge> all = all_badges();
    std::vector<WidgetId> ids;
    for (size_t i = 0; i < all.size(); ++i) ids.push_back(Ui::id("badge", int(i)));
    constexpr Rect kWall{92, 112, 976, 720};
    const std::vector<Rect> places = scrolled_rows(badges_at_, Ui::id("wall-scroll"), ids, -1, kWall, kAcross, {224, 208}, 14);
    p.push_clip(kWall);
    for (int i = 0; i < int(all.size()); ++i) {
        const Badge b = all[size_t(i)];
        const bool has = progress.has(b), worn = std::find(progress.worn.begin(), progress.worn.end(), b) != progress.worn.end();
        const float2 middle = places[size_t(i)].centre();
        const WidgetId id = Ui::id("badge", i);
        const Press press = ui_.press(id, around(middle, 196, 204));
        ui_.focus_ring(around(middle, 196, 204), 36, press.focus);
        const Rect r = around(middle, 186, 186).grown(ui_.calm || !has ? 0 : 7 * press.hover - 5 * saturate(press.down));
        const Cutout look = earned_badge(b);
        if (has) badge_picture(look, r);
        else p.silhouette(look.picture, r, kMissing, look.part);
        if (worn) tick(middle + float2(78, -78));
        const std::string name = badge_kind(b).name, how = words_about_badge(b);
        if (press.hover > 0.5f || press.focused) words = name + ". " + how;
        ui_.name(id, name, how), ui_.value(id, !has ? "still to come" : worn ? "on your name card" : "yours"), ui_.kind(id, has ? "button" : "");
        if (press.clicked && has) {
            ui_.cue(worn ? Cue::kOff : Cue::kOn);
            progress.wear(b);
            order("wear " + badge_kind(b).id);
        }
    }

    p.pop();

    // The badge of the year has a place of its own.
    const Rect panel{1084, 128, 290, 620};
    const auto have = progress.years.find(year());
    const int times = have == progress.years.end() ? 0 : have->second;
    const WidgetId id = Ui::id("badge-year");
    const Press press = ui_.press(id, panel);
    ui_.focus_ring(panel, 30, press.focus);
    ui_.smoke(panel, 30, mix(0.6f, 0.7f, press.hover));
    const Cutout look = year_badge(year(), max(times, 1));
    const Rect r = around(panel.centre(), 270, 270);
    if (times) badge_picture(look, r);
    else p.silhouette(look.picture, r, kMissing, look.part);
    const std::string name = "Badge of " + std::to_string(year()), how = times ? "You reached level 40 " + (times == 1 ? "once" : times == 2 ? "twice" : std::to_string(times) + " times") + " this year" : std::string("Reach level 40 this year");
    if (press.hover > 0.5f || press.focused) words = name + ". " + how;
    ui_.name(id, name, how), ui_.value(id, times ? "yours" : "still to come"), ui_.kind(id, "");
    ui_.focus_first(Ui::id("badge", 0));
    pointed_words(words);
}

// "Level 9. 120 XP to level 10. At level 10: your pick of three skins for it".
std::string Interface::words_for_mastery(std::string_view what) const {
    const MasteryLevel m = progress.mastery_of(what);
    std::string out = "level " + std::to_string(m.level);
    if (m.level >= kTopMastery) return out + ". The top";
    add_words(out, grouped(mastery_to_next(m.level) - m.xp) + " XP to level " + std::to_string(m.level + 1));
    int next = m.level + 1;
    while (next < kTopMastery && !*mastery_gift(hides(what), next)) ++next;
    add_words(out, "At level " + std::to_string(next) + ": " + mastery_gift(hides(what), next));
    return out;
}

// Every weapon, and hiding, with the badge of its level. A weapon leads to where it can be chosen, and
// hiding to what the player's Prop does.
void Interface::mastery_page() {
    Painter& p = ui_.paint;
    std::vector<Tile> tiles;
    std::vector<int> weapons;                      // -1 for hiding.
    for (int copy = 0; copy < weapon_copies; ++copy)
        for (int slot = 0; slot < kWeaponSlots; ++slot)
            for (int w : weapons_for(WeaponSlot(slot))) weapons.push_back(w);
    weapons.push_back(-1);
    for (int w : weapons) tiles.push_back({.id = Ui::id("mastery", int(tiles.size())), .look = {}, .name = w < 0 ? "Hiding" : weapon_table()[size_t(w)].name});

    std::string words;
    const auto skill = [&](int w) { return w < 0 ? std::string(kHidingSkill) : std::string(weapon_table()[size_t(w)].id); };
    const auto fill = [&](int i, Rect r, bool pointed) {
        const int w = weapons[size_t(i)];
        const MasteryLevel m = progress.mastery_of(skill(w));
        const std::string& name = tiles[size_t(i)].name;
        const float middle = r.centre().x;
        const Rect top = around({middle, r.y + 62}, 164, 82);
        if (w < 0) p.icon("prop", around(top.centre(), 80, 80), kInk);
        else {
            const Cutout look = profile.finish[w] < 0 ? Cutout(weapon_picture(w)) : weapon_look(w, profile.finish[w]);
            p.picture(look.picture, fit(look, top), 1, 0, look.part);
        }
        badge_picture(mastery_badge(m.level), around({middle, r.y + 190}, 152, 152));
        p.text(name, middle, r.y + 274, ui_.fitted(name, r.w - 24, display(22)).at(Align::kCentre));
        const Rect bar{middle - 75, r.y + 309, 150, 12};
        p.fill(bar, kInk.with(0.14f), 6);
        if (m.part() > 0) p.fill({bar.x, bar.y, max(bar.w * m.part(), bar.h), bar.h}, kInk, 6);
        if (pointed) words = name + ", " + words_for_mastery(skill(w));
    };
    const int clicked = loadout_tiles(tiles, {156, 100, 1244, 732}, 5, {228, 346}, 16, {}, 22, fill);
    for (size_t i = 0; i < tiles.size(); ++i)
        if (ui_.wants_words(tiles[i].id)) ui_.name(tiles[i].id, tiles[i].name, words_for_mastery(skill(weapons[i])));
    pointed_words(words);
    if (clicked < 0) return;
    then_ = [this, w = weapons[size_t(clicked)]] {
        go(Screen::kLoadout);
        if (w < 0) return open_loadout({.slot = kPropSlot});
        open_loadout({.slot = int(weapon_table()[size_t(w)].slot()), .category = weapon_table()[size_t(w)].category});
    };
}

// --- After a match ---

std::vector<Interface::News> Interface::news_of_match() const {
    const MatchPay& pay = progress.match;
    std::vector<News> all;
    for (Badge b : pay.badges) all.push_back({.name = badge_kind(b).name, .what = "New badge", .badge = earned_badge(b)});
    for (const PropGift& g : pay.gifts) all.push_back({.name = prop_parts(g.part)[size_t(g.which)].name, .what = "New, " + gift_words(g), .gift = g});
    // Posters that are done, and last those that came closer.
    std::vector<News> closer;
    for (const Poster& before : pay.posters) {
        const Posters& w = progress.posters;
        const auto hangs = std::find_if(w.small.begin(), w.small.end(), [&](const Poster& p) { return p.kind == before.kind; });
        const Poster now = hangs != w.small.end() ? *hangs : w.big;
        if (now.kind != before.kind) continue;     // It was taken down since.
        const PosterKind& k = poster_table()[size_t(now.kind)];
        const std::string what = !now.done() ? std::to_string(now.reached()) + " of " + std::to_string(k.of)
                                 : !k.big    ? "Caught: " + std::to_string(Posters::kPay) + " XP"
                                 : w.big_done ? "Caught: " + std::to_string(w.big_done) + " of " + std::to_string(Posters::kForBarrel) + " for a barrel"
                                              : "Caught: a barrel";
        (now.done() ? all : closer).push_back({.name = k.task, .what = what, .poster = now.kind});
    }
    for (const auto& [skill, before] : pay.mastery_before) {
        const int now = progress.mastery_of(skill).level;
        if (now <= before) continue;
        std::string gift;
        for (int l = before + 1; l <= now; ++l)
            if (const char* const one = mastery_gift(hides(skill), l); *one) gift = one;
        all.push_back({.name = skill_name(skill), .what = "Now level " + std::to_string(now) + (gift.empty() ? "" : ": " + gift), .badge = mastery_badge(now)});
    }
    all.insert(all.end(), closer.begin(), closer.end());
    return all;
}

// Three at most: the rest is on the Rewards screen.
void Interface::news_cards(float y) {
    Painter& p = ui_.paint;
    std::vector<News> all = news_of_match();
    if (all.size() > 3) all.resize(3);
    float x = 720 - (424 * float(all.size()) - 16) * 0.5f;
    for (const News& n : all) {
        const Rect r{x, y, 408, 88};
        x += 424;
        p.box(r, {.fill = kInk.with(ui_.solid ? 1.f : 0.8f), .radius = 24});
        if (n.hunter) hunter_face(n.who, {r.x + 14, r.y + 14, 72, 60}, 14);
        else if (n.poster >= 0) poster_piece(n.poster, {r.x + 14, r.y + 14, 78, 60});
        else if (n.gift) p.fill(around({r.x + 50, r.y + 44}, 66, 66), kPaper, 16), gift_picture(*n.gift, around({r.x + 50, r.y + 44}, 50, 50));
        else badge_picture(n.badge, around({r.x + 52, r.y + 44}, 80, 80));
        ui_.text_within(n.name, r.x + 104, r.y + 22, r.w - 124, display(23, n.who < 0 ? kPaper : on_scene(colour_of_hunter(hunter_kinds[size_t(n.who)]))));
        ui_.text_within(n.what, r.x + 104, r.y + 50, r.w - 120, body(15, kSun));
    }
}

// --- The top ---

std::string Interface::words_about_year() const {
    const int n = next_time();
    if (n <= 1) return "You reached level 40. All you earned stays yours.";
    if (n > kMostTimes) return "You have earned it " + std::to_string(n) + " times this year.";
    return std::string("Your ") + kTimes[n - 1] + " one this year. The stones are now " + kStones[n - 1] + ".";
}

// The player takes the badge when they want to, and with it the next climb begins.
void Interface::year_screen() {
    Painter& p = ui_.paint;
    if (progress.level < kTopLevel) {              // Nothing to take. No button leads here then.
        if (!ui_.asleep) then_ = [this] { back(); };
        return;
    }
    const float2 middle{720, 344};
    glow(rgb(0xffcf73).with(0.016f), middle, {1040, 1040});
    const float land = ui_.calm ? 1 : mix(0.8f, 1.f, spring_out(age_ / 0.5f));
    p.push_turn(middle, 0, land);
    badge_picture(next_year_badge(), around(middle, 600, 600));
    p.pop();
    p.text("Badge of " + std::to_string(year()), 720, 654, Ui::title(50).at(Align::kCentre));
    p.text(words_about_year(), 720, 713, Ui::title(23).at(Align::kCentre));

    const WidgetId again = Ui::id("start-again");
    ui_.focus_first(again);
    ui_.main_action(again);
    if (ui_.button(Ui::id("later"), {434, 787, 150, 70}, "Later", {.text = 26}) || ui_.back()) then_ = [this] { back(); };
    if (!ui_.button(again, {604, 784, 402, 76}, "Start again at level 1", {.kind = ButtonKind::kMain, .text = 34})) return;
    then_ = [this] {
        progress.start_again(menu_.today);
        order("again");
        ui_.cue(Cue::kLevel);
        // To the levels, where the badge is on the name card now. The way back is the one from there.
        std::vector<Screen> trail = trail_;
        if (!trail.empty() && trail.back() == Screen::kRewards) trail.pop_back();
        show_rewards(RewardsPage::kLevel);
        trail_ = trail;
        speak("The badge of " + std::to_string(year()) + " is yours", true);
    };
}

}  // namespace ph
