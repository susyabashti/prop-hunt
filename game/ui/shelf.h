// Where the cards of a long list go: three in a row, under a heading for each group, one below the other. The Loadout
// lists weapons this way. It knows nothing of what the cards show, so a list can be as long as it likes.
#pragma once
#include <span>
#include <vector>

#include "ui/draw.h"

namespace ph {

struct Shelf {
    static constexpr int kAcross = 3;
    static constexpr float kCard = 178, kCardHeight = 112, kGap = 12, kHeading = 33, kBetween = 20;  // Between two groups.

    struct Heading {
        int group;
        float y;
        int count;
    };
    std::vector<Rect> cards;                      // In the order of the list, from the top left of the whole shelf.
    std::vector<Heading> headings;                // Empty when there are to be none.
    float height = 0;

    // The group of each thing in the list. Things of one group stand together.
    explicit Shelf(std::span<const int> groups, bool headed);

    // How far to scroll a window of this height so that a card shows whole, moving as little as possible from `from`. A
    // piece of the row before or after it, or its heading, shows as well. `above` and `below` are empty room around the shelf.
    float showing(int card, float from, float window, float above, float below) const;
    float most(float window, float above, float below) const { return max(above + height + below - window, 0.f); }
};

}  // namespace ph
