#include "progress/barrels.h"

#include <algorithm>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <vector>

#include "assets/built_in.h"
#include "core/json.h"

namespace ph {
namespace {

struct Lists {
    std::vector<BarrelKind> kinds;
    std::array<float, size_t(Rarity::kCount)> chances = {};
    int legendary_by = 0;
};

// The list is part of the program, and progress_tests reads it, so a mistake in it never gets as far as a player.
[[noreturn]] void wrong(const std::string& why) {
    std::fprintf(stderr, "content/rewards/barrels.json: %s\n", why.c_str());
    std::abort();
}

Lists read() {
    Json list;
    std::string error;
    if (!Json::parse(built_in::barrels(), list, error)) wrong(error);
    Lists out;
    float sum = 0;
    for (size_t r = 0; r < out.chances.size(); ++r) sum += out.chances[r] = list["rarities"][rarity_name(Rarity(r))].as_float(-1000);
    if (std::abs(sum - 100) > 0.001f) wrong("the rarities have to add up to 100");
    for (float& c : out.chances) c /= 100;
    if ((out.legendary_by = int(list["legendaryBy"].as_index(0))) < 1) wrong("legendaryBy is missing");
    for (const Json& b : list["barrels"].items) {
        BarrelKind k{.id = b["id"].text, .name = b["name"].text, .line = b["line"].text, .about = b["about"].text, .mixed = b["mixed"].as_bool(false), .open = b["open"].as_bool(true)};
        k.colour = uint32_t(std::strtoul(b["colour"].text.c_str(), nullptr, 16));
        if (k.id.empty() || k.name.empty()) wrong("a barrel has no id or no name");
        if (std::any_of(out.kinds.begin(), out.kinds.end(), [&](const BarrelKind& o) { return o.id == k.id; })) wrong(k.id + " is in it twice");
        out.kinds.push_back(std::move(k));
    }
    return out;
}
const Lists& lists() {
    static const Lists all = read();
    return all;
}

}  // namespace

std::span<const BarrelKind> barrel_kinds() { return lists().kinds; }
int find_barrel(std::string_view id) {
    const auto& kinds = lists().kinds;
    const auto at = std::find_if(kinds.begin(), kinds.end(), [&](const BarrelKind& k) { return k.id == id; });
    return at == kinds.end() ? -1 : int(at - kinds.begin());
}
float chance_of(Rarity r) { return r < Rarity::kCount ? lists().chances[size_t(r)] : 0; }
int legendary_by() { return lists().legendary_by; }

}  // namespace ph
