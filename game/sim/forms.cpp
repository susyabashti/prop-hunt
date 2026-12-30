#include "sim/forms.h"

#include <cstring>

namespace ph {
namespace {
const Form kForms[] = {
#include "sim/prop_table.inc"
};
}  // namespace

std::span<const Form> form_table() { return kForms; }

int find_form(const char* id) {
    for (size_t i = 0; i < std::size(kForms); ++i)
        if (!std::strcmp(kForms[i].id, id)) return int(i);
    return -1;
}

std::vector<int> forms_of(MapId map) {
    std::vector<int> out;
    for (size_t i = 0; i < std::size(kForms); ++i)
        if (kForms[i].map == map) out.push_back(int(i));
    return out;
}

const char* tier_name(int tier) { return tier == 1 ? "Large" : tier == 2 ? "Medium" : "Tiny"; }
const char* tier_speed_name(int tier) { return tier == 1 ? "Slow" : tier == 2 ? "Steady" : "Fast"; }
const char* map_name(MapId map) {
    static const char* const names[kMapCount] = {"Village Plaza", "Toy Workshop", "Harbor Tavern", "Rats’ Kitchen", "Redrock Gulch", "Rivals’ Baths", "Frozen Layover", "Coral Lido"};
    return names[int(map)];
}

}  // namespace ph
