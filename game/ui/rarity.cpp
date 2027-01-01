#include "ui/rarity.h"

namespace ph {

static_assert(int(NameColour::kCount) == int(Rarity::kCount) + 1, "every rarity needs its two colours");

NameColour colour_of(Rarity r) { return r < Rarity::kCount ? NameColour(int(r) + 1) : NameColour::kPlain; }
NameColour colour_of_look(std::string_view weapon, std::string_view look) { return colour_of(rarity_of(weapon, look)); }
NameColour colour_of_finish(int finish) { return finish < 0 ? NameColour::kPlain : colour_of(finish_table()[size_t(finish)].rarity); }
NameColour colour_of_gloves(int pair) { return pair < 0 ? NameColour::kPlain : colour_of(glove_table()[size_t(pair)].rarity); }
NameColour colour_of_hunter(const HunterKind& hunter) { return colour_of(hunter.rarity); }
const char* rarity_name(NameColour c) { return c > NameColour::kPlain ? rarity_name(Rarity(int(c) - 1)) : ""; }

// Grey, blue, purple, pink, red: the owner chose them, and players know them from Counter-Strike. Neighbours also differ in how
// bright they are, because many people cannot tell them apart by the colour alone.
Colour on_paper(NameColour c) {
    static constexpr Colour all[] = {theme::kInk, rgb(0x6b6762), rgb(0x0f6bd8), rgb(0x5a149e), rgb(0xc4189a), rgb(0xc01519)};
    return all[c < NameColour::kCount ? size_t(c) : 0];
}
Colour on_scene(NameColour c) {
    static constexpr Colour all[] = {theme::kPaper, rgb(0xb9b6b0), rgb(0x5ab4ff), rgb(0xa56eff), rgb(0xff86d9), rgb(0xff5548)};
    return all[c < NameColour::kCount ? size_t(c) : 0];
}

}  // namespace ph
