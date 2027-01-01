// The wanted posters on the Rewards screen. What is on them and what they pay is in progress/posters.h.
#include <algorithm>

#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

// As in art/posters/paper.py, which has printed the heading and the frame.
constexpr float kShadowRoom = 18;
struct Sheet {
    float2 size;
    Rect frame;                                    // Of the portrait.
};
const Sheet kSmall = {{260, 402}, {28, 76, 204, 156}}, kBig = {{332, 560}, {30, 104, 272, 208}};
constexpr float kLeft = 168, kTop = 196, kApart = 284, kBigLeft = 1048, kBigTop = 146;
constexpr float kTilts[] = {-1.1f, 0.8f, -0.5f};
constexpr Colour kFaded = rgb(0x5a4334);
constexpr float kFirstStamp = 0.45f, kNextStamp = 0.45f, kStamping = 0.13f;  // Seconds after the page opened, between two of them, and for one.

const PosterKind& kind_of(const Poster& p) { return poster_table()[size_t(p.kind)]; }

}  // namespace

std::string Interface::words_about_poster(const Poster& one) const {
    const PosterKind& k = kind_of(one);
    std::string out = k.task;
    add_words(out, one.done() ? "done" : std::to_string(one.reached()) + " of " + std::to_string(k.of), ", ");
    if (!k.big) add_words(out, std::to_string(Posters::kPay) + " XP");
    else add_words(out, std::to_string(Posters::kForBarrel) + " big ones fill a barrel. You have " + std::to_string(progress.posters.big_done));
    return out;
}

// What came since, and what was done and is not stamped yet.
void Interface::open_posters() {
    Posters& w = progress.posters;
    bool changed = w.hang(menu_.today);
    wall_ = {};
    const auto look = [&](Poster& one) {
        if (!one.done() || one.stamped) return;
        one.stamped = changed = true;
        wall_.fresh.push_back(one.kind);
    };
    for (Poster& one : w.small) look(one);
    look(w.big);
    if (changed) order("posters");
}

// One of them, as it hangs there. `which` is its place among the small ones.
void Interface::poster(const Poster& one, int which, float2 at) {
    Painter& p = ui_.paint;
    const PosterKind& k = kind_of(one);
    const Sheet& sheet = k.big ? kBig : kSmall;
    const Rect r{at.x, at.y, sheet.size.x, sheet.size.y};
    const float middle = r.centre().x, tilt = k.big ? 0.f : kTilts[size_t(which) % std::size(kTilts)];
    p.push_turn({middle, r.y + 13}, tilt);         // Around its nail.
    const Cutout paper = poster_paper(k.big ? -1 : which);
    p.picture(paper.picture, r.grown(kShadowRoom), 1, 0, paper.part);
    const Cutout who = poster_portrait(one.kind);
    const Rect frame{r.x + sheet.frame.x, r.y + sheet.frame.y, sheet.frame.w, sheet.frame.h};
    p.picture(who.picture, fit(who, frame.grown(-7)), 1, 0, who.part);

    const float below = frame.bottom(), wide = sheet.frame.w;
    const TextStyle words = body(k.big ? 22 : 18, kInk).at(Align::kCentre);
    const float step = k.big ? 27 : 22;
    const int lines = std::min(int(p.lines(k.task, wide, words).size()), 2);
    ui_.two_lines(k.task, middle, below + (k.big ? 40 : 35) - step * float(lines) * 0.5f, wide, step, words);
    if (k.of > 1) {
        const Rect bar{r.x + sheet.frame.x + 10, below + (k.big ? 76 : 68), wide - 20, k.big ? 14.f : 11.f};
        p.fill(bar, kInk.with(0.16f), bar.h * 0.5f);
        if (one.reached()) p.fill({bar.x, bar.y, max(bar.w * float(one.reached()) / float(k.of), bar.h), bar.h}, kInk, bar.h * 0.5f);
        p.text(std::to_string(one.reached()) + " of " + std::to_string(k.of), middle, bar.bottom() + 5, body(15, kFaded).at(Align::kCentre));
    }
    if (!k.big) p.text(std::to_string(Posters::kPay) + " XP", middle, r.y + 347, display(28, kInk).at(Align::kCentre));
    else {
        // The barrel, and how much of it is full.
        p.picture(kBarrelPicture, around({middle, r.y + 477}, 92, 92));
        constexpr float kPip = 15, kPipApart = 24;
        for (int i = 0; i < Posters::kForBarrel; ++i) {
            const Rect pip = around({middle + kPipApart * (float(i) - float(Posters::kForBarrel - 1) * 0.5f), r.y + 537}, kPip, kPip);
            p.box(pip, {.fill = i < progress.posters.big_done ? kInk : kNone, .radius = kPip * 0.5f, .line = 2.5f});
        }
    }

    // The stamp comes down on it.
    if (one.done()) {
        const auto fresh = std::find(wall_.fresh.begin(), wall_.fresh.end(), one.kind);
        const float age = fresh == wall_.fresh.end() || ui_.calm ? 10 : wall_.age - kFirstStamp - kNextStamp * float(fresh - wall_.fresh.begin());
        if (age >= 0) {
            const float t = saturate(age / kStamping), large = (k.big ? 1.3f : 1.f) * mix(1.9f, 1.f, t * t);
            p.push_opacity(0.25f + 0.75f * t);
            p.push_turn(frame.centre(), -14, large);
            const Cutout stamp = poster_stamp();
            p.picture(stamp.picture, around(frame.centre(), 207, 90), 1, 0, stamp.part);
            p.pop(), p.pop();
            if (age < 5 && age >= kStamping && age - ui_.seconds() < kStamping) ui_.cue(Cue::kPress);
        }
    }
    p.pop();
}

void Interface::wanted_page() {
    const Posters& w = progress.posters;
    wall_.age += ui_.seconds();
    std::string words = "A new poster comes every day, and a big one every week";
    int swapped = -1;
    const auto hang = [&](const Poster& one, int which, float2 at) {
        const bool big = kind_of(one).big;
        const Rect r{at.x, at.y, big ? kBig.size.x : kSmall.size.x, big ? kBig.size.y : kSmall.size.y};
        const WidgetId id = big ? Ui::id("poster-big") : Ui::id("poster", which);
        constexpr float kBelow = 42;               // Here the button for another one begins.
        const Press press = ui_.press(id, {r.x, r.y, r.w, r.h - (big ? 0 : kBelow)});
        ui_.focus_ring(r, 12, press.focus);
        poster(one, which, at);
        if (ui_.wants_words(id)) ui_.name(id, words_about_poster(one)), ui_.kind(id, "");
        if (big && (press.hover > 0.5f || press.focused)) words = std::to_string(Posters::kForBarrel) + " big ones fill a barrel. You have " + std::to_string(w.big_done);
        if (big || !w.can_swap(which, menu_.today)) return;
        // Once a day for another one. It shows with the poster it belongs to.
        const WidgetId other = Ui::id("swap", which);
        const Rect button{r.right() - 42, r.bottom() - kBelow, 52, 52};
        const bool near = press.focused || ui_.focus() == other || ui_.pointer_in(r) || ui_.pointer_in(button);
        const float shown = ui_.glide(Ui::id("swap-shown", which), near ? 1 : 0, 0.12f);
        ui_.paint.push_opacity(shown);
        if (ui_.icon_button(other, button, "change", "Swap it for another, once a day")) swapped = which;
        ui_.paint.pop();
        if (ui_.focus() == other || ui_.pointer_in(button)) words = "Swap it for another, once a day";
    };
    for (size_t i = 0; i < w.small.size(); ++i) hang(w.small[i], int(i), {kLeft + kApart * float(i), kTop});
    if (w.big.kind >= 0) hang(w.big, -1, {kBigLeft, kBigTop});
    ui_.focus_first(Ui::id("poster", 0));
    pointed_words(words);
    if (swapped < 0) return;
    then_ = [this, swapped] {
        order(std::string("swap ") + poster_table()[size_t(progress.posters.small[size_t(swapped)].kind)].id);
        progress.posters.swap(swapped, menu_.today);
        ui_.set_focus(Ui::id("poster", swapped));
        ui_.cue(Cue::kOn);
        speak(words_about_poster(progress.posters.small[size_t(swapped)]), true);
    };
}

// Just the portrait, on a piece of its paper.
void Interface::poster_piece(int kind, Rect r) {
    ui_.paint.box(r, {.fill = rgb(0xf4deb0), .fill_low = rgb(0xe2be84), .radius = 12});
    const Cutout who = poster_portrait(kind);
    ui_.paint.picture(who.picture, fit(who, r.grown(-5)), 1, 0, who.part);
}

}  // namespace ph
