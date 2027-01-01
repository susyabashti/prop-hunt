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

Rarity rarity_called(const std::string& name) {
    Rarity r = Rarity::kCommon;
    while (r < Rarity::kCount && name != rarity_name(r)) r = Rarity(int(r) + 1);
    return r;
}

}  // namespace

bool good_id(std::string_view id) {
    return !id.empty() && id.size() <= 32 && std::all_of(id.begin(), id.end(), [](char c) { return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-'; });
}

bool read_skins(std::string_view json, SkinList& out, std::string& error) {
    out.finishes.clear(), out.gloves.clear(), out.hunters.clear(), out.prizes.clear();
    if (!Json::parse(json, out.text, error)) return false;
    if (out.text["format"].as_index() != 1) return error = "this is not a list of format 1", false;
    const auto read = [&](const Json& one, bool gloves) {
        const std::string& look = one["look"].text;
        const auto wrong = [&](const char* what) { return error = (gloves ? "the gloves " : one["weapon"].text + " ") + look + what, false; };
        if (!good_id(look)) return wrong(": this is no id");
        const Rarity rarity = rarity_called(one["rarity"].text);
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
    for (const Json& one : out.text["hunters"].items) {
        const std::string &id = one["look"].text, &barrel = one["barrel"].text;
        const Rarity rarity = rarity_called(one["rarity"].text);
        if (!good_id(id) || rarity == Rarity::kCount || !(barrel.empty() || good_id(barrel))) return error = "the Hunter " + id + " needs an id, a rarity and a barrel", false;
        if (std::any_of(out.hunters.begin(), out.hunters.end(), [&](const HunterFind& h) { return id == h.id; })) return error = "the Hunter " + id + " is there twice", false;
        out.hunters.push_back({id.c_str(), barrel.c_str(), rarity});
    }
    for (const Finish& f : out.finishes) out.prizes.push_back({f.weapon, f.id, f.barrel, f.rarity});
    for (const Glove& g : out.gloves) out.prizes.push_back({"", g.id, g.barrel, g.rarity});
    for (const HunterFind& h : out.hunters) out.prizes.push_back({kHunterFound, h.id, h.barrel, h.rarity});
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

std::span<const HunterFind> hunter_finds() { return skins().hunters; }
const HunterFind* find_hunter(std::string_view id) {
    for (const HunterFind& h : hunter_finds())
        if (id == h.id) return &h;
    return nullptr;
}
std::span<const Prize> prizes() { return skins().prizes; }
std::vector<Prize> skins_in(std::string_view barrel) {
    std::vector<Prize> all;
    for (const Prize& p : prizes())
        if (p.barrel == barrel) all.push_back(p);
    return all;
}

const char* rarity_name(Rarity r) {
    static constexpr const char* kNames[] = {"Common", "Uncommon", "Rare", "Epic", "Legendary"};
    return r < Rarity::kCount ? kNames[size_t(r)] : "";
}
Rarity rarity_of(std::string_view weapon, std::string_view look) {
    for (const Prize& p : prizes())
        if (p.weapon == weapon && p.look == look) return p.rarity;
    return Rarity::kCount;
}

}  // namespace ph
