// Writes everything a player can own as text that the page "Items" reads: every weapon with its skins, the gloves, the Hunters,
// what Props earn, and the badges. It comes out of the game's own tables, so the page can never say something else.
//
// art/items/assemble.py builds and runs it.
#include <cstdio>
#include <string>

#include "play/hunters.h"
#include "progress/honours.h"
#include "progress/progress.h"
#include "sim/prop_looks.h"
#include "sim/weapons.h"
#include "ui/catalogue.h"

using namespace ph;

namespace {

std::string quoted(std::string_view text) {
    std::string out = "\"";
    for (char c : text) {
        if (c == '"' || c == '\\') out += '\\';
        out += c;
    }
    return out + "\"";
}

struct Row {
    std::string line = "{";
    Row& with(const char* name, std::string_view value) { return raw(name, quoted(value)); }
    Row& raw(const char* name, const std::string& value) {
        if (line.size() > 1) line += ", ";
        line += quoted(name) + ": " + value;
        return *this;
    }
};
bool first = true;
void write(const Row& row) {
    printf("%s\n%s}", first ? "" : ",", row.line.c_str());
    first = false;
}

// As in mastery_gift.
const char* earned_by(std::string_view skin) { return skin == "maestro" ? "Weapon level 15" : skin == "night-watch" ? "Weapon level 20" : "Hiding level 10 or 20"; }

std::string found_at(PropPart part, int which) {
    if (which == 0) return "Everybody has it";
    if (part == PropPart::kBurst && which == find_prop_part(part, "gold-coin")) return "Hiding level " + std::to_string(kHidingBurst);
    if (part == PropPart::kSmoke && which == find_prop_part(part, "gold-dust")) return "Hiding level " + std::to_string(kHidingSmoke);
    for (int climb = 0; climb < 10; ++climb)
        for (int level = 1; level <= kTopLevel; ++level)
            if (prop_gift(level, climb) == PropGift{part, which}) return "Level " + std::to_string(level) + (climb ? ", climb " + std::to_string(climb + 1) : "");
    return "Nowhere yet";
}

}  // namespace

int main(int count, char** args) {
    std::string error;
    const std::vector<HunterKind> hunters = load_hunter_kinds(count > 1 ? args[1] : "content", error);
    if (hunters.empty()) return fprintf(stderr, "%s\n", error.c_str()), 1;
    printf("[");
    for (int slot = 0; slot < kWeaponSlots; ++slot)
        for (int w : weapons_for(WeaponSlot(slot))) {
            const Weapon& weapon = weapon_table()[size_t(w)];
            const std::string kind = category_words(weapon.category).many;
            write(Row().with("type", "weapon").with("id", weapon.id).with("name", weapon.name).with("group", kind).with("about", weapon_card(w).about));
            for (bool own : {true, false})
                for (const Finish& f : finish_table())
                    if (fits(weapon.id, f.id) && (rarity_of(f.id) != Rarity::kCount) == own)
                        write(Row().with("type", "skin").with("id", f.id).with("weapon", weapon.id).with("name", f.name).with("group", kind).with("rarity", own ? rarity_name(rarity_of(f.id)) : "Earned").with("sort", f.sort).with("about", f.about).with("how", own ? "In barrels" : earned_by(f.id)));
        }
    for (const Glove& g : glove_table()) write(Row().with("type", "gloves").with("id", g.id).with("name", g.name).with("group", "Gloves").with("rarity", rarity_name(rarity_of(g.id))).with("sort", std::string(g.cut) + ", " + g.sort).with("about", g.about).with("how", "In barrels"));
    for (const HunterKind& h : hunters) write(Row().with("type", "hunter").with("id", h.id).with("name", h.name).with("group", "Hunters").with("rarity", h.for_all() ? "" : rarity_name(h.rarity)).with("sort", h.line).with("about", h.about).with("how", h.for_all() ? "Everybody has them" : "A surprise at level 10, 15, 20 or 25"));
    for (int part = 0; part < kPropParts; ++part)
        for (int i = 0; i < int(prop_parts(PropPart(part)).size()); ++i) {
            const PropPartKind& kind = prop_parts(PropPart(part))[size_t(i)];
            static const char* const sorts[kPropParts] = {"Smoke of a new disguise", "What flies out of a decoy", "Last laugh, when nobody found you"};
            char color[8];
            std::snprintf(color, sizeof color, "#%06x", unsigned(kind.colour));
            write(Row().with("type", part == 0 ? "smoke" : part == 1 ? "burst" : "laugh").with("id", kind.id).with("name", kind.name).with("group", "Prop rewards").with("rarity", i == 0 ? "" : "Earned").with("sort", sorts[part]).with("about", "").with("how", found_at(PropPart(part), i)).with("color", color).raw("at", std::to_string(i)));
        }
    for (int b = 0; b < int(Badge::kCount); ++b) {
        const BadgeKind& kind = badge_kind(Badge(b));
        write(Row().with("type", "badge").with("id", kind.id).with("name", kind.name).with("group", "Badges").with("rarity", "Earned").with("sort", "Badge").with("about", "").with("how", kind.how).raw("at", std::to_string(b)));
    }
    printf("\n]\n");
}
