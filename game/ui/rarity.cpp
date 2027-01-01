#include "ui/rarity.h"

namespace ph {

static_assert(int(NameColour::kCount) == int(Rarity::kCount) + 1, "every rarity needs its two colours");

NameColour colour_of(Rarity r) { return r < Rarity::kCount ? NameColour(int(r) + 1) : NameColour::kPlain; }
NameColour colour_of_look(std::string_view id) { return colour_of(rarity_of(id)); }
NameColour colour_of_hunter(const HunterKind& hunter) { return colour_of(hunter.rarity); }
const char* rarity_name(NameColour c) { return c > NameColour::kPlain ? rarity_name(Rarity(int(c) - 1)) : ""; }

// The order most players know from other games, so nobody has to learn it: grey, green, blue, purple, orange. Neighbours also
// differ in how bright they are, because many people cannot tell them apart by the colour alone.
Colour on_paper(NameColour c) {
    static constexpr Colour all[] = {theme::kInk, rgb(0x5b7186), rgb(0x1f7f2a), rgb(0x0a6fd6), rgb(0x63129e), rgb(0xbf4b00)};
    return all[c < NameColour::kCount ? size_t(c) : 0];
}
Colour on_scene(NameColour c) {
    static constexpr Colour all[] = {theme::kPaper, rgb(0xb3c9dc), rgb(0x7be065), rgb(0x45b8ff), rgb(0xb766ff), rgb(0xff9a2b)};
    return all[c < NameColour::kCount ? size_t(c) : 0];
}

}  // namespace ph
