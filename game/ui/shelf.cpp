#include "ui/shelf.h"

namespace ph {

Shelf::Shelf(std::span<const int> groups, bool headed) {
    float y = 0;
    for (size_t i = 0; i < groups.size();) {
        size_t end = i;
        while (end < groups.size() && groups[end] == groups[i]) ++end;
        if (i > 0) y += kBetween;
        if (headed) headings.push_back({groups[i], y, int(end - i)}), y += kHeading;
        for (size_t c = i; c < end; ++c) {
            const int n = int(c - i);
            cards.push_back({float(n % kAcross) * (kCard + kGap), y + float(n / kAcross) * (kCardHeight + kGap), kCard, kCardHeight});
        }
        y = cards.back().bottom();
        i = end;
    }
    height = y;
}

float Shelf::showing(int card, float from, float window, float above, float below) const {
    if (card < 0 || card >= int(cards.size())) return clamp(from, 0, most(window, above, below));
    constexpr float kPeek = 36;
    const Rect& r = cards[size_t(card)];
    return clamp(clamp(from, above + r.bottom() + kPeek - window, above + r.y - kPeek), 0, most(window, above, below));
}

}  // namespace ph
