#include "render/detail.h"

#include <algorithm>

namespace ph {
namespace {

constexpr double kLook = 0.5;      // Seconds. How long to look before deciding.
constexpr double kSettle = 0.25;   // After a change, the first frames say little.
constexpr double kFull = 0.97;     // A frame that takes more than this part of its time will be late.
constexpr double kRoom = 0.85;     // Finer again only if frames should then take less than this part of it.
constexpr double kMostPatience = 120;

}  // namespace

Detail detail_for(Quality quality) {
    if (quality == Quality::kBalanced) return {.shadow_points = 1536, .occlusion_slices = 1, .occlusion_steps = 4, .unseen = 1.2f, .most_smoke = 0.3f, .slanted = 4};
    if (quality == Quality::kUltra) return {.shadow_points = 3072, .occlusion_slices = 3, .occlusion_steps = 6, .unseen = 0.3f, .most_smoke = 1, .slanted = 16};
    return {};
}

double SteadyPicture::Step::cost() const {
    // Shadows and bending cost the same for any number of pixels.
    return (0.25 + 0.75 * double(scale * scale)) * (quality == Quality::kBalanced ? 0.8 : quality == Quality::kUltra ? 1.4 : 1);
}

void SteadyPicture::aim(Quality quality, Upscaling upscaling, double seconds) {
    if (!steps_.empty() && quality == wanted_ && upscaling == upscaling_ && seconds == seconds_) return;
    // Only the time for a frame changed, such as on another display: start from the picture there is now.
    const bool same = !steps_.empty() && quality == wanted_ && upscaling == upscaling_;
    wanted_ = quality, upscaling_ = upscaling, seconds_ = seconds;
    began_ = -1, patience_ = 4, rose_ = -1e9;
    if (same) return;
    at_ = 0;
    const bool automatic = quality == Quality::kAutomatic;
    const Quality fine = automatic ? Quality::kHigh : quality, coarse = automatic ? Quality::kBalanced : quality;
    switch (upscaling) {
        case Upscaling::kOff: steps_ = {{fine, 1}}; break;
        case Upscaling::kQuality: steps_ = {{fine, 1}, {fine, 0.87f}, {fine, 0.77f}, {fine, 0.67f}}; break;
        case Upscaling::kSpeed: steps_ = {{fine, 0.6f}, {fine, 0.5f}}; break;
    }
    if (automatic) steps_.push_back({coarse, steps_.back().scale});
    if (automatic && upscaling == Upscaling::kQuality) steps_.push_back({coarse, 0.58f});
}

void SteadyPicture::go_to(size_t step, double now) {
    if (step < at_) rose_ = now;
    at_ = step;
    began_ = now + kSettle;
    calm_since_ = now;
    total_ = 0, frames_ = late_ = 0;
}

void SteadyPicture::drew(double took, double now) {
    if (began_ < 0 || now - last_ > 0.5 + took) {  // The first one, or the window was out of sight.
        began_ = calm_since_ = now;
        total_ = 0, frames_ = late_ = 0;
    }
    last_ = now;
    if (now < began_) return;
    total_ += took, ++frames_, late_ += took > kFull * seconds_;
    if (now - began_ < kLook) return;
    const double typical = total_ / frames_;
    const bool busy = late_ * 4 >= frames_;
    began_ = now, total_ = 0, frames_ = late_ = 0;
    if (busy) {
        calm_since_ = now;
        if (at_ + 1 >= steps_.size()) return;
        if (now - rose_ < 10) patience_ = std::min(patience_ * 2, kMostPatience);  // That was too much, so it need not be tried again soon.
        size_t to = at_ + 1;
        while (to + 1 < steps_.size() && typical * steps_[to].cost() / steps_[at_].cost() > kFull * seconds_) ++to;
        return go_to(to, now);
    }
    if (at_ == 0) return;
    // A graphics chip with little to do slows down, and then frames seem to take longer than they would have to. So after
    // a long calm it is worth a try, whatever they took.
    const double calm = now - calm_since_, finer = typical * steps_[at_ - 1].cost() / steps_[at_].cost();
    if (calm > (finer < kRoom * seconds_ ? patience_ : 8 * patience_)) go_to(at_ - 1, now);
}

bool FramePacer::due(double at, double a_second) {
    if (a_second <= 0) return true;
    const double apart = 1 / a_second;
    if (at < next_ - 0.1 * apart && at > next_ - 2 * apart) return false;
    next_ = at - next_ > apart || at < next_ - 0.1 * apart ? at + apart : next_ + apart;
    return true;
}

}  // namespace ph
