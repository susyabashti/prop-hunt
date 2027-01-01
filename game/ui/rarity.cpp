#include "ui/rarity.h"

namespace ph {

NameColour colour_of(Rarity r) { return r < Rarity::kCount ? NameColour(int(r) + 1) : NameColour::kPlain; }

NameColour colour_of_look(std::string_view id) {
    if (id.empty()) return NameColour::kPlain;
    const Rarity r = rarity_of(id);
    return r < Rarity::kCount ? colour_of(r) : NameColour::kMastery;
}

NameColour colour_of_hunter(const HunterKind& hunter) { return colour_of(hunter.rarity); }

const char* rarity_name(NameColour p) {
    return p == NameColour::kMastery ? "Mastery" : p > NameColour::kPlain && p < NameColour::kMastery ? rarity_name(Rarity(int(p) - 1)) : "";
}

// Blue and purple differ in how bright they are too, because many people cannot tell them apart by the colour alone.
Colour on_paper(NameColour p) {
    static constexpr Colour all[] = {theme::kInk, rgb(0x5b7186), rgb(0x1c6dd0), rgb(0x6d1fb0), rgb(0xc6246f), rgb(0x8a6200)};
    return all[p < NameColour::kCount ? size_t(p) : 0];
}
Colour on_scene(NameColour p) {
    static constexpr Colour all[] = {theme::kPaper, rgb(0xb3c9dc), rgb(0x62b5ff), rgb(0xb57bff), rgb(0xff6fae), rgb(0xe8bd5a)};
    return all[p < NameColour::kCount ? size_t(p) : 0];
}

}  // namespace ph
