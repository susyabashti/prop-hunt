#include "ui/opening.h"

namespace ph {
namespace {
using T = FilmTimes;
// For players who want less motion: the logo comes out of the dark, stands still, and everything fades into the game.
constexpr float kStillIn = 0.5f, kStillStands = 1.4f, kStillOut = 0.4f;
constexpr double kWait = T::kOpens - T::kStands;  // From standing still to opening.

float part(double t, double from, double to) { return saturate(float((t - from) / (to - from))); }
}  // namespace

Opening::Opening(const Choices& choices, double now) : choices_(choices), began_(now), first_(choices.whole ? 0 : T::kAbove) {}

double Opening::stands() const { return choices_.still ? began_ + kStillStands : began_ + T::kStands - first_; }

void Opening::ready(double now) {
    if (ready_) return;
    ready_ = true;
    opens_ = skipped_ ? now : std::max(stands(), now) + kWait;
}

void Opening::skip(double now) {
    if (skipped_ || now >= opens_) return;
    skipped_ = true;
    skipped_at_ = now;
    if (ready_) opens_ = now;
}

bool Opening::opened(double now) const { return now >= opens_; }
bool Opening::over(double now) const { return now >= opens_ + (choices_.still ? kStillOut : T::kOver - T::kOpens); }

OpeningLook Opening::look(double now) const {
    OpeningLook l{.from_above = !choices_.whole, .still = choices_.still, .soft = choices_.soft};
    const double open = now - opens_;
    if (l.still) {
        l.time = T::kStands;
        l.logo = now >= skipped_at_ ? 1 : smoothstep(0, 1, part(now, began_, began_ + kStillIn));
        l.opacity = open > 0 ? 1 - smoothstep(0, 1, float(open) / kStillOut) : 1;
    } else {
        l.time = float(open >= 0 ? T::kOpens + open : now >= skipped_at_ ? T::kStands : std::min(now - began_ + first_, std::max<double>(T::kStands, T::kOpens + open)));
        l.waited = float(std::max(0., std::min(now, opens_ - kWait) - std::min(stands(), skipped_at_)));  // It waits after a skip too, while the game is not ready.
    }
    return l;
}

}  // namespace ph
