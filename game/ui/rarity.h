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
    kCommon, kUncommon, kRare, kEpic, kLegendary,
    kCount
};
NameColour colour_of(Rarity r);               // kPlain for kCount.
NameColour colour_of_skin(int finish);        // Places in finish_table() and glove_table(). kPlain below 0.
NameColour colour_of_gloves(int pair);
NameColour colour_of_hunter(const HunterKind& hunter);
const char* rarity_name(NameColour c);        // "Rare". Empty for kPlain.

// The same colour twice: dark enough to read on cream paper, and bright enough on the world or on smoke.
Colour on_paper(NameColour p);
Colour on_scene(NameColour p);

}  // namespace ph
