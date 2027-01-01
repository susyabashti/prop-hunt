#include "ui/owned.h"

#include <algorithm>
#include <cmath>
#include <iterator>

#include "sim/weapons.h"
#include "ui/catalogue.h"

namespace ph {
namespace {

// Of one weapon, or of the gloves when it is empty.
std::vector<OwnedSkin> earned(const Progress& progress, std::string_view weapon) {
    struct One {
        OwnedSkin skin;
        Rarity rarity;
    };
    std::vector<One> all;
    for (const Item& i : progress.items)
        if (i.weapon == weapon)
            if (const int look = weapon.empty() ? find_glove(i.look) : find_finish(i.look); look >= 0) all.push_back({{look, i.wear}, rarity_of(i.look)});
    // The cleanest one first of those that look the same.
    std::stable_sort(all.begin(), all.end(), [](const One& a, const One& b) {
        if (a.rarity != b.rarity) return a.rarity > b.rarity;
        return a.skin.look != b.skin.look ? a.skin.look < b.skin.look : a.skin.wear < b.skin.wear;
    });
    std::vector<OwnedSkin> out{{}};
    for (const One& one : all)
        if (one.skin != out.back()) out.push_back(one.skin);
    return out;
}

}  // namespace

std::vector<OwnedSkin> skins_for(const Progress& progress, int weapon) {
    if (!progress.everything) return earned(progress, weapon_table()[size_t(weapon)].id);
    std::vector<OwnedSkin> out{{}};
    for (bool own : {true, false})                // Those that every weapon has come last.
        for (size_t i = 0; i < finish_table().size(); ++i)
            if (const Finish& f = finish_table()[i]; fits(weapon_table()[size_t(weapon)].id, f.id) && (rarity_of(f.id) != Rarity::kCount) == own) out.push_back({int(i), kConditions[0].wear});
    return out;
}

std::vector<OwnedSkin> gloves_for(const Progress& progress) {
    if (!progress.everything) return earned(progress, "");
    std::vector<OwnedSkin> out{{}};
    for (size_t i = 0; i < glove_table().size(); ++i) out.push_back({int(i), kConditions[0].wear});
    return out;
}

bool can_be(const Progress& progress, const HunterKind& hunter) { return hunter.for_all() || progress.met(hunter.id); }

bool take_off_unowned(Profile& p, const Progress& progress, const std::vector<HunterKind>& hunters) {
    bool any = false;
    for (size_t w = 0; w < weapon_table().size() && w < std::size(p.finish); ++w)
        if (p.finish[w] >= 0 && !fits(weapon_table()[w].id, finish_table()[size_t(p.finish[w])].id)) p.finish[w] = -1, p.wear[w] = 0, any = true;
    if (progress.everything) return any;
    for (size_t w = 0; w < weapon_table().size() && w < std::size(p.finish); ++w)
        if (p.finish[w] >= 0 && !progress.owns(weapon_table()[w].id, finish_table()[size_t(p.finish[w])].id, p.wear[w])) p.finish[w] = -1, p.wear[w] = 0, any = true;
    if (p.gloves >= 0 && !progress.owns("", glove_table()[size_t(p.gloves)].id, p.glove_wear)) p.gloves = -1, p.glove_wear = 0, any = true;
    for (int part = 0; part < kPropParts; ++part)
        if (uint8_t& which = p.prop.which[size_t(part)]; !progress.owns(PropPart(part), which)) which = 0, any = true;
    const auto mine = std::find_if(hunters.begin(), hunters.end(), [&](const HunterKind& h) { return h.id == p.hunter; });
    if (mine != hunters.end() && !can_be(progress, *mine)) {
        const auto first = std::find_if(hunters.begin(), hunters.end(), [&](const HunterKind& h) { return can_be(progress, h); });
        if (first != hunters.end()) p.hunter = first->id, any = true;
    }
    return any;
}

std::string item_name(const Item& item) {
    if (item.weapon.empty()) return "Gloves";
    const int w = find_weapon(item.weapon.c_str());
    return w < 0 ? item.weapon : weapon_table()[size_t(w)].name;
}

std::string look_name(const Item& item) {
    const int look = item.weapon.empty() ? find_glove(item.look) : find_finish(item.look);
    if (look < 0) return item.look;
    return item.weapon.empty() ? glove_table()[size_t(look)].name : finish_table()[size_t(look)].name;
}

std::string gift_words(const PropGift& gift) {
    static const char* const where[kPropParts] = {"for a new disguise", "out of your decoys", "when nobody found you"};
    return where[size_t(gift.part)];
}

std::string wear_text(float wear) {
    const int digits = int(std::lround(wear * 1000));
    std::string after = std::to_string(digits % 1000);
    return std::string(condition_name(wear)) + ", wear " + std::to_string(digits / 1000) + "." + std::string(3 - after.size(), '0') + after;
}

}  // namespace ph
