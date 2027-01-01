#include "progress/skins.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>

#include "assets/built_in.h"
#include "sim/weapons.h"

namespace ph {
namespace {

const SkinList& skins() {
    static const SkinList list = [] {
        SkinList out;
        // It is built into the program, and a test reads it first. So no player ever gets here with a broken one.
        if (std::string error; !read_skins(built_in::skins(), out, error)) std::fprintf(stderr, "skins.json: %s\n", error.c_str()), std::abort();
        return out;
    }();
    return list;
}

}  // namespace

bool good_id(std::string_view id) {
    return !id.empty() && id.size() <= 32 && std::all_of(id.begin(), id.end(), [](char c) { return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-'; });
}

bool read_skins(std::string_view json, SkinList& out, std::string& error) {
    out.finishes.clear(), out.gloves.clear();
    if (!Json::parse(json, out.text, error)) return false;
    if (out.text["format"].as_index() != 1) return error = "this is not a list of format 1", false;
    const auto read = [&](const Json& one, bool gloves) {
        const std::string& look = one["look"].text;
        const auto wrong = [&](const char* what) { return error = (gloves ? "the gloves " : one["weapon"].text + " ") + look + what, false; };
        if (!good_id(look)) return wrong(": this is no id");
        Rarity rarity = Rarity::kCommon;
        while (rarity < Rarity::kCount && one["rarity"].text != rarity_name(rarity)) rarity = Rarity(int(rarity) + 1);
        if (rarity == Rarity::kCount) return wrong(" has no rarity that we know");
        for (const char* words : {"name", "sort", "about", "cut"})
            if (one[words].text.empty() && (gloves || words != std::string_view("cut"))) return wrong((std::string(" has no \"") + words + "\"").c_str());
        if (!one["barrel"].text.empty() && !good_id(one["barrel"].text)) return wrong(" is in a barrel whose id is none");
        const char *const id = look.c_str(), *const name = one["name"].text.c_str(), *const sort = one["sort"].text.c_str(), *const about = one["about"].text.c_str(), *const barrel = one["barrel"].text.c_str();
        if (gloves) {
            if (std::any_of(out.gloves.begin(), out.gloves.end(), [&](const Glove& g) { return look == g.id; })) return wrong(" are there twice");
            out.gloves.push_back({id, name, one["cut"].text.c_str(), sort, about, barrel, rarity});
            return true;
        }
        const char* const weapon = one["weapon"].text.c_str();
        if (find_weapon(weapon) < 0) return wrong(" is for a weapon that we do not have");
        if (std::any_of(out.finishes.begin(), out.finishes.end(), [&](const Finish& f) { return look == f.id && one["weapon"].text == f.weapon; })) return wrong(" is there twice");
        out.finishes.push_back({id, weapon, name, sort, about, barrel, rarity});
        return true;
    };
    for (const Json& one : out.text["skins"].items)
        if (!read(one, false)) return false;
    for (const Json& one : out.text["gloves"].items)
        if (!read(one, true)) return false;
    if (out.finishes.empty() || out.gloves.empty()) return error = "it has no skins or no gloves", false;
    return true;
}

std::span<const Finish> finish_table() { return skins().finishes; }
int find_finish(std::string_view weapon, std::string_view id) {
    const std::span<const Finish> all = finish_table();
    const auto at = std::find_if(all.begin(), all.end(), [&](const Finish& f) { return id == f.id && weapon == f.weapon; });
    return at == all.end() ? -1 : int(at - all.begin());
}
std::span<const Glove> glove_table() { return skins().gloves; }
int find_glove(std::string_view id) {
    const std::span<const Glove> all = glove_table();
    const auto at = std::find_if(all.begin(), all.end(), [&](const Glove& g) { return id == g.id; });
    return at == all.end() ? -1 : int(at - all.begin());
}

const char* rarity_name(Rarity r) {
    static constexpr const char* kNames[] = {"Common", "Uncommon", "Rare", "Epic", "Legendary"};
    return r < Rarity::kCount ? kNames[size_t(r)] : "";
}
Rarity rarity_of(std::string_view weapon, std::string_view look) {
    const int at = weapon.empty() ? find_glove(look) : find_finish(weapon, look);
    return at < 0 ? Rarity::kCount : weapon.empty() ? glove_table()[size_t(at)].rarity : finish_table()[size_t(at)].rarity;
}

}  // namespace ph
