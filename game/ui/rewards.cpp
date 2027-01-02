// What the player has earned: the page after a match that counts their XP, and the levels and what comes with them. The
// rules are in progress/progress.h, and opening a barrel is in barrels.cpp.
#include <algorithm>
#include <cmath>
#include <iterator>

#include "ui/interface.h"
#include "ui/owned.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

constexpr Rect kTrackAt{0, 384, kWidth, 372};       // The levels, side by side. It runs from one edge of the screen to the other.
constexpr float kStepWide = 166, kStepApart = 176, kTrackEnd = 80;

}  // namespace

float scatter(uint32_t a, uint32_t b) {
    uint32_t h = a * 0x9E3779B1u ^ (b + 1) * 0x85EBCA77u;
    h ^= h >> 15, h *= 0x2C1B3C6Du, h ^= h >> 12, h *= 0x297A2D39u, h ^= h >> 15;
    return float(h >> 8) / float(1 << 24);
}

std::string grouped(int n) {
    std::string digits = std::to_string(std::abs(n));
    for (int at = int(digits.size()) - 3; at > 0; at -= 3) digits.insert(size_t(at), ",");
    return (n < 0 ? "−" : "") + digits;
}

// --- Shared ---

void Interface::level_picture(int level, Rect r, float opacity) { badge_picture(level_badge(level), r, opacity); }

// How far the player is, in a bar with an ink edge or without one.
void Interface::xp_bar(Rect r, float part, float line, Colour behind) {
    Painter& p = ui_.paint;
    p.box(r, {.fill = behind, .radius = r.h * 0.5f, .line = line});
    const Rect in = r.grown(-line);
    if (part > 0) p.fill({in.x, in.y, max(in.w * saturate(part), in.h), in.h}, kSun, in.h * 0.5f);
}

void Interface::rarity_glow(Rarity r, float2 at, float strength) { glow(mix(on_scene(colour_of(r)), kPaper, 0.1f).with(0.014f * strength), at, {760, 851.2f}); }

void Interface::glow(Colour light, float2 at, float2 size) {
    constexpr int kSteps = 64;                    // One on top of the other, so that it is brightest in the middle.
    for (int i = 1; i <= kSteps; ++i) {
        const float2 one = size * (float(i) / kSteps);
        ui_.paint.box(around(at, one.x, one.y), {.fill = light, .radius = min(one.x, one.y) * 0.5f, .smooth = true});
    }
}

void Interface::tick(float2 at) {
    const Rect r = around(at, 26, 26);
    ui_.paint.box(r, {.fill = kSun, .radius = 9, .line = 2.5f});
    ui_.paint.icon("check", around(at, 14, 14), kInk);
}

// One turned square for a common skin, and one more for each step up.
void Interface::rarity_marks(Rarity r, float x, float y, Align align, bool scene) {
    const int count = r < Rarity::kCount && settings.team_colours ? int(r) + 1 : 0;
    constexpr float kSize = 15, kApart = 22;
    if (align == Align::kCentre) x -= (kApart * float(count) - (kApart - kSize)) * 0.5f;
    for (int i = 0; i < count; ++i) {
        const Rect one{x + kApart * float(i), y, kSize, kSize};
        ui_.paint.push_turn(one.centre(), 45);
        ui_.paint.box(one, {.fill = scene ? on_scene(colour_of(r)) : on_paper(colour_of(r)), .radius = 4, .line = 2});
        ui_.paint.pop();
    }
}

// The way to a barrel that waits. True when it was pressed.
bool Interface::barrel_button(Rect r, bool main) {
    const WidgetId id = Ui::id("open-barrel");
    if (main) ui_.focus_first(id), ui_.main_action(id);
    if (!ui_.button(id, r, progress.waiting() > 1 ? "Open a barrel" : "Open the barrel", {.kind = main ? ButtonKind::kMain : ButtonKind::kSecond, .text = main ? 34.f : 26.f})) return false;
    then_ = [this] { menu_.account.away() && progress.offer.empty() ? open(Dialog::kAway) : go(Screen::kBarrel); };
    return true;
}

// --- In the main menu ---

// Who the player is: their badge, how far the next level is, and what waits for them. It leads to the rewards.
void Interface::level_card() {
    Painter& p = ui_.paint;
    const WidgetId id = Ui::id("level");
    constexpr Rect kCard{1096, 706, 304, 134};
    const Press press = ui_.press(id, kCard);
    const Rect r = kCard.moved(0, ui_.calm ? 0 : -3 * press.hover + 3 * max(press.down, 0.f));
    ui_.focus_ring(r, 28, press.focus);
    ui_.smoke(r, 28, mix(0.7f, 0.82f, press.hover));

    const bool gift = progress.waiting() > 0, top = progress.level >= kTopLevel;
    const float left = r.x + 162, wide = r.right() - 20 - left;
    const std::string level = "Level " + std::to_string(progress.level), rest = top ? "Take your badge" : grouped(xp_to_next(progress.level) - progress.xp) + " XP to go";
    // With an account it has their name too, and leads to all about it.
    const AccountState& account = menu_.account;
    const bool nobody = account.link == AccountState::Link::kNew, named = account.ours() && !nobody;
    const std::string name = nobody ? "Choose your name" : account.full_name();
    if (account.ours()) {
        ui_.text_within(name, left, r.y + 20, wide, body(16, nobody ? kSun : kPaper));
        p.text(level, left, r.y + 41, ui_.fitted(level, wide, display(26, kPaper)));
        p.text(rest, left, r.y + 72, ui_.fitted(rest, wide, body(14, kPaper, Font::kBody)));
    } else {
        p.text(level, left, r.y + 27, ui_.fitted(level, wide, display(34, kPaper)));
        p.text(rest, left, r.y + 65, ui_.fitted(rest, wide, body(15, kPaper, Font::kBody)));
    }
    xp_bar({r.x + 24, r.y + 97, r.w - 48, 18}, progress.part(), 3, kInk.with(0.7f));
    level_picture(progress.level, around({r.x + 78, r.y + 28}, 150, 150));
    if (gift || top) {                            // On the edge of it, as if it sat there.
        const Rect barrel = around({r.right() - 46, r.y - 26}, 88, 88);
        if (top) badge_picture(next_year_badge(), barrel.grown(8));
        else p.picture(kBarrelPicture, barrel);
        p.box({barrel.right() - 17, barrel.y - 1, 18, 18}, {.fill = kSun, .radius = 9, .line = 2.5f});
    }
    if (ui_.wants_words(id)) {
        std::string more = rest;
        if (gift) add_words(more, count_of(progress.waiting(), "barrel to open", "barrels to open"));
        ui_.name(id, account.ours() ? name + ", " + level : level, more), ui_.kind(id, "button");
    }
    if (!press.clicked) return;
    if (nobody) open_hello();
    else go(named ? Screen::kAccount : Screen::kRewards);
}

// --- After a match ---

void Interface::show_pay(bool finished) {
    pay_ = true;
    pay_age_ = finished ? 10 : 0;
    pay_level_ = 0, pay_step_ = -1;
    rise_age_ = -1;
    ui_.forget_focus();
}

// What a match paid, line by line, as the cards show it.
std::array<Interface::PayCard, 3> Interface::pay_cards() const {
    const MatchPay& m = progress.match;
    std::array<PayCard, 3> cards = {{{"hunter", "Hunting"}, {"prop", "Hiding"}, {"best", "Match"}}};
    const auto line = [&](int card, MatchPay::Line what, std::string words) {
        if (!m.xp[what]) return;
        cards[size_t(card)].lines.push_back({std::move(words), m.xp[what]});
        cards[size_t(card)].sum += m.xp[what];
    };
    const auto& n = m.count;
    line(0, MatchPay::kCatches, count_of(n[MatchPay::kCatches], "catch", "catches"));
    line(0, MatchPay::kHelped, count_of(n[MatchPay::kHelped], "catch helped", "catches helped"));
    line(0, MatchPay::kClean, count_of(n[MatchPay::kClean], "clean catch", "clean catches"));
    line(1, MatchPay::kHidden, clock_text(float(n[MatchPay::kHidden])) + " hidden");
    line(1, MatchPay::kSurvived, count_of(n[MatchPay::kSurvived], "round survived", "rounds survived"));
    line(1, MatchPay::kEscapes, count_of(n[MatchPay::kEscapes], "close escape", "close escapes"));
    line(1, MatchPay::kDecoys, count_of(n[MatchPay::kDecoys], "decoy shot", "decoys shot"));
    line(2, MatchPay::kRounds, count_of(n[MatchPay::kRounds], "round played", "rounds played"));
    line(2, MatchPay::kRoundsWon, count_of(n[MatchPay::kRoundsWon], "round won", "rounds won"));
    line(2, MatchPay::kMatchWon, "Match won");
    line(2, MatchPay::kPosters, count_of(n[MatchPay::kPosters], "wanted poster", "wanted posters"));
    line(2, MatchPay::kFirstMatch, "First match");
    line(2, MatchPay::kDouble, "Double this week");
    line(2, MatchPay::kRoundLimit, "Most in one round");
    line(2, MatchPay::kLongWeek, "Long week, a quarter");
    return cards;
}

void Interface::match_pay(const HudState& hud) {
    Painter& p = ui_.paint;
    const MatchPay& pay = progress.match;
    // Our servers count the last round too before anything runs into the bar.
    const bool counting = menu_.account.paying && pay_age_ <= 0;
    if (counting) pay_level_ = 0, ui_.spinner({1262, 160}, 20, 8, 44), p.text("Our server is counting", 1226, 147, Ui::on_scene(19).at(Align::kRight));
    else if (rise_age_ < 0) pay_age_ += ui_.seconds();

    // The XP run into the bar, faster and faster up to the end of a level. There they stop, until the badge has been changed
    // for the next one. The last of them come to rest.
    if (!pay_level_) pay_level_ = pay_age_ < 10 || pay.reached.empty() ? pay.level_before : pay.reached.back();
    int begins = -pay.xp_before;                   // How many had been counted when this level began.
    for (int l = pay.level_before; l < pay_level_; ++l) begins += xp_to_next(l);
    const bool more = pay_level_ < kTopLevel && pay.total >= begins + xp_to_next(pay_level_);
    const int from = max(begins, 0), to = more ? begins + xp_to_next(pay_level_) : pay.total;
    const float t = ui_.calm ? 1.f : saturate(pay_age_ / kPayCounting), done = more ? t * t * (2 - t) : 1 - (1 - t) * (1 - t) * (1 - t);
    const int counted = from + int(std::lround(float(to - from) * done));
    // Heard as notes that climb, all the way up when they reach a level.
    if (const int step = int(done * (more ? 12.f : 8.f)); step != pay_step_) {
        if (step > pay_step_ && pay_step_ >= 0 && to > from && !ui_.calm) ui_.cue(Cue(int(Cue::kXp) + step - 1));
        pay_step_ = step;
    }
    if (more && t >= 1 && rise_age_ < 0 && !ui_.asleep) rise_age_ = 0;
    const bool rises = rise_age_ >= 0, awake = !ui_.asleep;
    if (rises) ui_.asleep = true;                  // All of the page. What lies over it is not.
    constexpr Rect kBadgeAt{184, 142, 232, 232};
    if (!rises) badge_picture(pay.reached.empty() ? level_badge(pay_level_) : level_large(pay_level_), kBadgeAt);
    p.text("Level " + std::to_string(pay_level_), 446, 196, Ui::title(50));
    p.text("+" + grouped(counted) + " XP", 1256, 204, Ui::title(38).in(kSun).at(Align::kRight));
    xp_bar({446, 272, 810, 30}, pay_level_ >= kTopLevel ? 1 : float(counted - begins) / float(xp_to_next(pay_level_)), 4, kInk.with(0.7f));

    // Where they came from.
    float x = 184;
    for (const PayCard& card : pay_cards()) {
        const Rect r{x, 402, 344, 206};
        x += 364;
        ui_.paper(r, 26);
        const TextStyle head = display(26);
        p.icon(card.icon, {r.x + 24, r.y + 17, 34, 34}, kInk);
        p.text(card.title, r.x + 68, r.y + 21, head);
        p.text(grouped(card.sum), r.right() - 24, r.y + 21, head.at(Align::kRight));
        const Colour quiet = rgb(0x5a4334);
        if (card.lines.empty()) {
            if (!counting) p.text("Nothing this time", r.x + 24, r.y + 66, body(16, quiet));
            continue;
        }
        const float apart = min(28.f, 136.f / float(card.lines.size()));
        const TextStyle row = body(min(16.f, apart * 0.66f), quiet);
        float y = r.y + 58 + (apart - 16) * 0.5f;
        for (const PayLine& line : card.lines) {
            const std::string worth = grouped(line.xp);
            const float room = r.w - 48 - p.measure(worth, row) - 16;
            p.text(line.words, r.x + 24, y, ui_.fitted(line.words, room, row));
            p.text(worth, r.right() - 24, y, row.in(kInk).at(Align::kRight));
            y += apart;
        }
    }

    // What is new comes once the last badge is in its place, and gives nothing away before.
    const float shown = ui_.glide(Ui::id("news"), rises || more || t < 1 ? 0 : 1, 0.3f, 0.01f);
    if (shown > 0.004f) {
        p.push_opacity(shown);
        news_cards(640);
        p.pop();
    }

    // Again, or first what waits: the badge of the year, or else a barrel.
    const bool top = progress.level >= kTopLevel, barrel = top || progress.waiting() > 0;
    after_match(hud, barrel);
    if (top) year_button({728, 784, 340, 76});
    else if (barrel) barrel_button({728, 784, 340, 76});
    if (!rises) return;
    ui_.asleep = !awake;
    rise(kBadgeAt);
}

// Back to the menu, or once more with the same people. `aside` leaves room for a button that matters more.
void Interface::after_match(const HudState& hud, bool aside) {
    Painter& p = ui_.paint;
    int want = 0;
    bool me = false;
    for (const HudPlayer& m : hud.players) want += m.wants_rematch, me = me || (m.you && m.wants_rematch);
    const WidgetId again = Ui::id("again");
    const Rect leave = aside ? Rect{293, 787, 195, 70} : Rect{472, 787, 195, 70}, play = aside ? Rect{508, 787, 200, 70} : Rect{687, 784, 276, 76};
    if (ui_.button(Ui::id("to-main"), leave, "Main menu", {.text = 26})) ask(Request::What::kLeaveMatch);
    if (!aside) ui_.focus_first(again), ui_.main_action(again);
    const std::string_view label = me ? "Waiting" : "Play again";
    if (ui_.button(again, play, label, aside ? ButtonStyle{.icon = me ? "check" : "", .text = 26} : ButtonStyle{.kind = me ? ButtonKind::kSecond : ButtonKind::kMain, .icon = me ? "check" : "play", .text = 34, .icon_size = 36}))
        ask(Request::What::kPlayAgain, me ? 0 : 1);
    const std::string wanted = std::to_string(want) + " of " + std::to_string(hud.players.size()) + " want to play again";
    if (me) p.text(wanted, play.centre().x, 868, Ui::on_scene(15).at(Align::kCentre));
    ui_.name(again, me ? "You want to play again. Waiting for the others" : "Play again", wanted);
}

// --- Levels ---

// Without a Hunter it is somebody nobody knows yet: a hat, and a question for a face.
void Interface::hunter_face(int hunter, Rect r, float radius) {
    Painter& p = ui_.paint;
    if (hunter < 0) {
        p.box(r, {.fill = rgb(0x5b4636), .fill_low = rgb(0x2d1e16), .radius = radius});
        const float size = r.h * 0.62f;
        p.text("?", r.centre().x, r.y + r.h * 0.42f, display(r.h * 0.5f, kSun).at(Align::kCentre));
        p.icon("hunter", around({r.centre().x, r.y + r.h * 0.3f}, size, size), kPaper);
        return;
    }
    p.box(r, {.fill = rgb(0xecc98f), .fill_low = rgb(0xb57f48), .radius = radius});
    if (hunter_pictures > 0) p.picture(kHunterFaces, r, 1, radius, hunter_piece(hunter, hunter_pictures, kHunterFaceSize, {r.w, r.h}));
    else p.icon("hunter", around(r.centre(), r.h * 0.6f, r.h * 0.6f), kInk.with(0.5f));
}

void Interface::rewards() {
    if (ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back") || ui_.back()) then_ = [this] { back(); };
    if (const int next = top_tabs("rewards", {"Level", "Wanted", "Badges", "Mastery"}, int(rewards_page_)); next >= 0)
        then_ = [this, next] { ui_.cue(Cue::kTab), to_rewards(RewardsPage(next)); };
    switch (rewards_page_) {
        case RewardsPage::kWanted: return wanted_page();
        case RewardsPage::kWall: return badge_wall();
        case RewardsPage::kMastery: return mastery_page();
        case RewardsPage::kLevel:
        case RewardsPage::kCount: level_page();
    }
}

void Interface::level_page() {
    Painter& p = ui_.paint;
    const bool top = progress.level >= kTopLevel;
    level_picture(progress.level, {56, 100, 260, 260});
    p.text("Level " + std::to_string(progress.level), 330, 148, Ui::title(50));
    xp_bar({330, 208, 480, 26}, progress.part(), 4, kInk.with(0.7f));
    p.text(top ? "The top" : grouped(xp_to_next(progress.level) - progress.xp) + " XP to level " + std::to_string(progress.level + 1), 330, 245, Ui::on_scene(18));

    // What still counts double this week.
    const int left = progress.doubled_left(menu_.today);
    const std::string rest = left ? grouped(left) + " left this week" : "again on Monday";
    const TextStyle words = body(16, kPaper);
    const Rect twice{330, 278, 12 + 34 + 12 + 200 + 12 + p.measure(rest, words) + 16, 40};
    p.fill(twice, kInk.with(ui_.solid ? 1.f : 0.8f), 14);
    p.text("×2", twice.x + 12, twice.y + 9.5f, display(22, kSun));
    const Rect bar{twice.x + 58, twice.y + 14, 200, 12};
    p.fill(bar, kPaper.with(0.25f), 6);
    if (left) p.fill({bar.x, bar.y, max(bar.w * float(left) / Week::kDouble, bar.h), bar.h}, kSun, 6);
    p.text(rest, bar.right() + 12, twice.y + 12, words);

    name_card({964, 120, 416, 218});
    level_track();
    if (top) {
        year_button({1040, 784, 340, 76});
        if (progress.waiting()) barrel_button({790, 787, 230, 70}, false);
    } else if (progress.waiting()) barrel_button({1040, 784, 340, 76});
    else ui_.focus_first(Ui::id("track"));
}

// Every level with what it brings. The keys look at one after the other, and the wheel, a drag or the right stick move all.
void Interface::level_track() {
    Painter& p = ui_.paint;
    const Rect all = whole(), band{all.x, kTrackAt.y, all.w, kTrackAt.h};
    const int next = min(progress.level + 1, kTopLevel);
    const float most = max(2 * kTrackEnd + kStepApart * float(kTopLevel) - (kStepApart - kStepWide) - all.w, 0.f);
    const auto start = [&](int l) { return kTrackEnd + kStepApart * float(l - 1); };
    if (!track_.open) track_ = {.open = true, .look = next}, track_.at = track_.to = clamp(start(next) - 520, 0, most);

    const WidgetId id = Ui::id("track"), pulling = Ui::id("track-pull");
    if (const float wheel = ui_.wheel(band, true); wheel != 0) track_.at = track_.to = clamp(track_.at - wheel, 0, most);
    const float2 pulled = ui_.drag(pulling, band);
    if (ui_.dragging(pulling) || pulled.x != 0) track_.at = track_.to = clamp(track_.at - pulled.x, 0, most);

    p.fill(band, kInk.with(ui_.solid ? 0.95f : 0.6f));
    // One stop for the keys, as thin as a line, so that the pointer still drags what is behind it.
    const float x = all.x - track_.at;
    const Press press = ui_.press(id, {clamp(x + start(track_.look), all.x, all.right() - kStepWide), band.y + 178, kStepWide, 1}, true, true, true);
    if (press.step) {
        track_.look = std::clamp(track_.look + press.step, 1, kTopLevel);
        track_.to = clamp(track_.to, start(track_.look) + kStepWide + 60 - all.w, start(track_.look) - 60);
        track_.to = clamp(track_.to, 0, most);
        ui_.cue(Cue::kHover);
    }
    for (int l = 1; l <= kTopLevel; ++l) {
        const Rect r{x + start(l), band.y, kStepWide, band.h};
        if (r.right() < all.x || r.x > all.right()) continue;
        const bool had = l <= progress.level;
        if (l == next && !had) p.box(r, {.fill = kPaper.with(0.14f), .radius = 26, .line = 4, .line_colour = kSun});
        if (l == track_.look) ui_.focus_ring(r.grown(-8), 20, press.focus);
        const float middle = r.centre().x;
        level_picture(l, {middle - 75, r.y + 22, 150, 150}, l < progress.level ? 0.5f : 1);
        p.text(std::to_string(l), middle, r.y + 180, display(24, kPaper).at(Align::kCentre));
        const bool barrel = progress.brings_barrel(l);
        const std::optional<PropGift> small = progress.brings_gift(l);
        if (!barrel && !small) {
            p.fill(around({middle, r.y + 276}, 10, 10), kPaper.with(0.35f), 5);
            continue;
        }
        const Rect gift = around({middle, r.y + 276}, 104, 104);
        p.fill(gift, had ? rgb(0xe9d3ab) : kPaper, 22);
        if (barrel) p.picture(kBarrelPicture, around(gift.centre(), 78, 78));
        else if (small) gift_picture(*small, around(gift.centre(), 66, 66));
        if (l == kTopLevel) badge_picture(next_year_badge(), around({gift.right() - 14, gift.bottom() - 20}, 92, 92));
        if (had) tick({gift.right() - 4, gift.y + 4});
    }
    track_.at = ui_.calm ? track_.to : track_.at + (track_.to - track_.at) * (1 - exp(-14 * ui_.seconds()));

    if (ui_.wants_words(id)) {
        std::string brings = progress.brings_barrel(track_.look) ? track_.look == kTopLevel ? "the badge of the year, and a barrel" : "a barrel" : "";
        if (const auto small = progress.brings_gift(track_.look)) add_words(brings, words_about_gift(*small));
        ui_.name(id, "Levels"), ui_.value(id, "Level " + std::to_string(track_.look) + (track_.look <= progress.level ? ", reached" : "") + (brings.empty() ? "" : ": " + brings));
    }
}

}  // namespace ph
