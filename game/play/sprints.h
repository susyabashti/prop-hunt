// The two ways to sprint with a long weapon: held low across the body in both hands, or upright beside the head in the
// right one while the left arm swings.
#pragma once
#include <cstdint>

namespace ph {

enum class Sprint : uint8_t { kEither, kLow, kRaised };

// Which of the two a player takes. Every time they set off it chooses anew, but never the same three times in a row.
// Whoever asks about the same player goes through the same choices, from inside and from outside.
class Sprints {
public:
    Sprint like = Sprint::kEither;  // Always this way, for films and tests.

    // Each frame. True while the weapon is raised in this sprint. In between it is what the last one was.
    bool raised(bool sprints, int player) {
        if (!dice_) dice_ = 0x9e3779b9u * (uint32_t(player) + 1u);
        if (sprints && !sprints_) {
            dice_ ^= dice_ << 13, dice_ ^= dice_ >> 17, dice_ ^= dice_ << 5;
            const bool now = like != Sprint::kEither ? like == Sprint::kRaised : alike_ >= 2 ? !raised_ : dice_ >> 31;
            alike_ = now == raised_ ? alike_ + 1 : 1;
            raised_ = now;
        }
        sprints_ = sprints;
        return raised_;
    }

private:
    uint32_t dice_ = 0;
    int alike_ = 0;  // How many times in a row it was the same.
    bool sprints_ = false, raised_ = false;
};

}  // namespace ph
