#include "play/wardrobe.h"

#include <algorithm>
#include <cmath>

#include "sim/weapons.h"

namespace ph {
namespace {

// The wear came in one byte, so it is a little off. Afterwards it is exactly that of the item.
void take_off(SkinChoice& skin, std::string_view weapon, const Progress& progress) {
    if (skin.id.empty()) return;
    const Item* mine = nullptr;
    for (const Item& i : progress.items)
        if (i.weapon == weapon && i.look == skin.id && std::fabs(i.wear - skin.wear) < 0.003f && (!mine || std::fabs(i.wear - skin.wear) < std::fabs(mine->wear - skin.wear))) mine = &i;
    if (mine) skin.wear = mine->wear, skin.pattern = 0;
    else skin = {};
}

}  // namespace

void take_off_unowned(Outfit& outfit, const Progress& progress, const std::vector<HunterKind>& hunters) {
    for (size_t w = 0; w < outfit.weapons.size(); ++w) {
        if (w < weapon_table().size()) take_off(outfit.weapons[w], weapon_table()[w].id, progress);
        else outfit.weapons[w] = {};
    }
    take_off(outfit.gloves, "", progress);
    for (int part = 0; part < kPropParts; ++part)
        if (uint8_t& which = outfit.prop.which[size_t(part)]; !progress.owns(PropPart(part), which)) which = 0;
    const auto known = std::find_if(hunters.begin(), hunters.end(), [&](const HunterKind& h) { return h.id == outfit.hunter; });
    if (known == hunters.end() || !(known->for_all() || progress.met(known->id))) {
        const auto first = std::find_if(hunters.begin(), hunters.end(), [](const HunterKind& h) { return h.for_all(); });
        outfit.hunter = first == hunters.end() ? "" : first->id;
    }
}

}  // namespace ph
