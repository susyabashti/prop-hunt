// How rare something is shows in the colour of its name, wherever the name stands: in the inventory, the Loadout, a barrel,
// a match and its replays. So no screen has to spell it out. Players learn the colours from the filters of the inventory,
// the one place that names them.
#pragma once
#include <string_view>

#include "play/hunters.h"
#include "progress/progress.h"
#include "ui/theme.h"

namespace ph {

enum class NameColour : uint8_t {
    kPlain,                          // Everybody has it, or gets it at the same level.
    kCommon, kFine, kRare, kLegendary,
    kMastery,                        // Comes with the levels of a weapon, and never out of a barrel.
    kCount
};
NameColour colour_of(Rarity r);               // kPlain for kCount.
NameColour colour_of_look(std::string_view id);  // Of a finish or a pair of gloves. Empty is the plain weapon, or a Hunter's own pair.
NameColour colour_of_hunter(const HunterKind& hunter);
const char* rarity_name(NameColour c);        // "Rare". Empty for kPlain.

// The same colour twice: dark enough to read on cream paper, and bright enough on the world or on smoke.
Colour on_paper(NameColour p);
Colour on_scene(NameColour p);

}  // namespace ph
