// How the main menu begins on the first launch, right after the studio's film: the place behind it is out of focus, the barrel of
// the game's logo jumps up from below and peeks out, the name pops up beside it, and then the logo goes to its place as the menu
// comes in. The page on which this was approved: see art/opening.
#include "ui/interface.h"

namespace ph {
namespace {
// Seconds since the film opened onto the game.
constexpr float kBarrelComes = 0.4f, kLands = 0.68f, kNameComes = 0.62f, kNameStands = 0.92f, kEyesOpen = 1.04f, kBlinks = 1.27f, kBlinked = 1.35f;
constexpr float kMenuComes = 1.6f, kArrived = 2.1f;
constexpr float kPops = 0.42f, kPeeks = 1.f;
const float2 kLarge = {290, 270};             // Where the logo is at first, and how wide.
constexpr float kLargeWidth = 860;
// In logo-parts.webp, in pixels: the barrel with its eyes shut, the barrel, and the name. See art/logo/make.py.
const float2 kParts = {2512, 725}, kWhole = {1746, 725};
constexpr float kBarrelWidth = 647, kOpenAt = 655, kNameAt = 1310, kNameInLogo = 544;

float part(float t, float from, float to) { return saturate((t - from) / (to - from)); }
float smooth(float t) { return t * t * (3 - 2 * t); }
float out_back(float t, float far) { return 1 + (far + 1) * pow(t - 1, 3.f) + far * (t - 1) * (t - 1); }  // Goes too far, and comes back.
Rect grown_from(Rect r, float2 pivot, float2 by) { return {pivot.x + (r.x - pivot.x) * by.x, pivot.y + (r.y - pivot.y) * by.y, r.w * by.x, r.h * by.y}; }
}  // namespace

void Interface::arrive() { arrival_ = 0; }
bool Interface::arriving() const { return arrival_ < kArrived; }
bool Interface::quiet() const { return behind_film || arrival_ < kMenuComes; }
float Interface::menu_arrived() const { return arriving() ? smooth(part(arrival_, kMenuComes, kArrived)) : 1; }

void Interface::advance_arrival(float seconds) {
    if (!arriving() || behind_film) return;
    const float before = std::exchange(arrival_, arrival_ + seconds);
    if (screen_ != Screen::kMain || dialog_ != Dialog::kNone || ui_.calm) arrival_ = kArrived;  // Something else is more important.
    if (!arriving()) return;
    if (before < kPops && arrival_ >= kPops) ui_.cue(Cue::kJump);
    if (before < kPeeks && arrival_ >= kPeeks) ui_.cue(Cue::kPeek);
}

bool Interface::hurry_arrival(const InputEvent& e) {
    if (!arriving() || e.what != InputEvent::What::kPress) return false;
    if (!e.repeat && !starts_a_shortcut(e.key)) arrival_ = max(arrival_, kMenuComes);
    return true;
}

void Interface::arriving_logo() {
    const float t = arrival_, there = menu_arrived();
    const Rect home = fit(kLogo, kLogoRoom);
    const float width = mix(kLargeWidth, home.w, there), k = width / kWhole.x;
    const Rect all{mix(kLarge.x, home.x, there), mix(kLarge.y, home.y, there), width, k * kWhole.y};
    const auto piece = [&](float at, float from, float wide, float2 pivot, float2 by, float opacity) {  // `pivot` is a part of the logo.
        const Rect r = grown_from({all.x + from * k, all.y, wide * k, all.h}, {all.x + pivot.x * all.w, all.y + pivot.y * all.h}, by);
        if (opacity > 0) ui_.paint.picture(kLogoParts, r, opacity, 0, {at / kParts.x, 0, (at + wide) / kParts.x, 1});
    };
    const float name = part(t, kNameComes, kNameStands), size = mix(0.6f, 1.f, out_back(name, 2));
    piece(kNameAt, kNameInLogo, kWhole.x - kNameInLogo, {0.66f, 0.6f}, {size, size}, part(name, 0, 0.35f));
    // It lands, and gives way a little.
    const float still = part(t, kNameComes, kNameStands), give = sin(still * kPi * 2) * (1 - still) * 0.12f;
    const bool sees = t > kEyesOpen && !(t > kBlinks && t < kBlinked);
    const float below = (1 - out_back(part(t, kBarrelComes, kLands), 1.3f)) * 2 * all.h;
    ui_.paint.push({0, below}, 1);
    if (t > kBarrelComes) piece(sees ? kOpenAt : 0, 0, kBarrelWidth, {0.19f, 0.93f}, {1 + give, 1 - give}, 1);
    ui_.paint.pop();
}

}  // namespace ph
