#include "ui/belongings.h"

#include <algorithm>
#include <array>

#include "progress/barrels.h"
#include "ui/catalogue.h"
#include "ui/owned.h"

namespace ph {

std::string for_search(std::string_view text) {
    std::string out;
    for (size_t i = 0; i < text.size(); ++i) {
        if (text[i] == '-' || text[i] == '\'' || text[i] == '|') continue;   // So that ak47 finds the AK-47.
        if (text.substr(i).starts_with("’")) i += std::string_view("’").size() - 1;
        else out += text[i] >= 'A' && text[i] <= 'Z' ? char(text[i] - 'A' + 'a') : text[i];
    }
    return out;
}

// What the barrel is called, for the search. Nothing if there is none.
static std::string barrel_words(std::string_view id) {
    const int barrel = find_barrel(id);
    return barrel < 0 ? "" : " " + for_search(barrel_kinds()[size_t(barrel)].name);
}

std::vector<Belonging> belongings_of(const Progress& progress, const std::vector<HunterKind>& hunters) {
    std::vector<Belonging> all;
    const auto add = [&](Belonging b, std::string_view more) {
        std::string words = b.name + " " + b.of + " " + rarity_name(b.paint) + " " + std::string(more);
        b.search = for_search(words);
        all.push_back(std::move(b));
    };
    const auto one_more = [&](int weapon, int look, float wear, int day, int order) {
        for (Belonging& b : all)
            if (b.weapon == weapon && b.look == look) return ++b.count, b.wear = min(b.wear, wear), b.day = max(b.day, day), b.order = order, true;
        return false;
    };
    const auto skin = [&](int weapon, int finish, float wear, int day, int order) {
        if (one_more(weapon, finish, wear, day, order)) return;
        const Weapon& w = weapon_table()[size_t(weapon)];
        const Finish& f = finish_table()[size_t(finish)];
        const CategoryWords& kind = category_words(w.category);
        add({.type = int(w.category), .paint = colour_of(f.rarity), .name = f.name, .of = w.name, .day = day, .order = order, .weapon = weapon, .look = finish, .wear = wear}, std::string(kind.one) + " " + kind.many + barrel_words(f.barrel));
    };
    const auto pair = [&](int look, float wear, int day, int order) {
        if (one_more(-1, look, wear, day, order)) return;
        const Glove& g = glove_table()[size_t(look)];
        add({.type = kGloveType, .paint = colour_of(g.rarity), .name = g.name, .of = "Gloves", .day = day, .order = order, .look = look, .wear = wear}, g.cut + barrel_words(g.barrel));
    };
    if (progress.everything) {
        for (size_t f = 0; f < finish_table().size(); ++f)
            if (const int w = find_weapon(finish_table()[f].weapon); w >= 0) skin(w, int(f), kConditions[0].wear, 0, int(f));
        for (size_t g = 0; g < glove_table().size(); ++g) pair(int(g), kConditions[0].wear, 0, int(finish_table().size() + g));
    }
    for (size_t i = 0; i < progress.items.size() && !progress.everything; ++i) {  // Of those that this version of the game knows.
        const Item& item = progress.items[i];
        const bool gloves = item.weapon.empty();
        const int w = gloves ? -1 : find_weapon(item.weapon.c_str()), look = gloves ? find_glove(item.look) : find_finish(item.weapon, item.look);
        if (look < 0 || (!gloves && w < 0)) continue;
        if (gloves) pair(look, item.wear, item.day, int(i));
        else skin(w, look, item.wear, item.day, int(i));
        // The barrel for a new level has skins out of all the others, so they are found by either.
        const std::string from = barrel_words(item.from);
        for (Belonging& b : all)
            if (b.weapon == w && b.look == look && b.search.find(from) == std::string::npos) b.search += from;
    }
    for (size_t h = 0; h < hunters.size(); ++h) {
        if (hunters[h].for_all() || !can_be(progress, hunters[h])) continue;
        const auto at = std::find(progress.hunters.begin(), progress.hunters.end(), hunters[h].id);
        const auto day = progress.hunter_days.find(hunters[h].id);
        add({.type = kHunterType, .paint = colour_of_hunter(hunters[h]), .name = hunters[h].name, .of = "Hunter", .day = day == progress.hunter_days.end() ? 0 : day->second, .order = int(at - progress.hunters.begin()), .hunter = int(h)}, "Hunters" + barrel_words(hunters[h].barrel));
    }
    static constexpr const char* kParts[kPropParts] = {"Smoke", "Burst", "Laugh"};
    for (int part = 0; part < kPropParts; ++part)
        for (int i = 1; i < int(prop_parts(PropPart(part)).size()); ++i)
            if (progress.owns(PropPart(part), i)) add({.type = kPropType, .name = prop_parts(PropPart(part))[size_t(i)].name, .of = kParts[part], .order = -i, .gift = {PropPart(part), i}}, "Prop");
    return all;
}

// Whether a word of the text begins with this one.
static bool begins_a_word(const std::string& text, const std::string& word) {
    for (size_t at = text.find(word); at != std::string::npos; at = text.find(word, at + 1))
        if (at == 0 || text[at - 1] == ' ') return true;
    return false;
}

std::vector<int> pick_out(const std::vector<Belonging>& all, const Wanted& wanted) {
    std::vector<std::string> words;
    const std::string typed = for_search(wanted.words);
    for (size_t at = 0; at < typed.size();) {
        const size_t end = std::min(typed.find(' ', at), typed.size());
        if (end > at) words.push_back(typed.substr(at, end - at));
        at = end + 1;
    }
    std::vector<int> out, loose;                  // The loose ones have the letters somewhere inside a word.
    for (size_t i = 0; i < all.size(); ++i) {
        const Belonging& b = all[i];
        if (wanted.type != kAllTypes && b.type != wanted.type) continue;
        if (wanted.paints && !wanted.has(b.paint)) continue;
        if (std::all_of(words.begin(), words.end(), [&](const std::string& w) { return begins_a_word(b.search, w); })) out.push_back(int(i));
        else if (std::all_of(words.begin(), words.end(), [&](const std::string& w) { return b.search.find(w) != std::string::npos; })) loose.push_back(int(i));
    }
    if (out.empty()) out = std::move(loose);
    // What decides first, and then what does among those that are the same there. Lower comes first.
    const auto newest = [](const Belonging& a, const Belonging& b) {
        const auto group = [](const Belonging& one) { return one.type == kHunterType ? 0 : one.type == kPropType ? 2 : 1; };  // Of the same day.
        return a.day != b.day ? b.day - a.day : group(a) != group(b) ? group(a) - group(b) : b.order - a.order;
    };
    const auto rarest = [](const Belonging& a, const Belonging& b) { return int(b.paint) - int(a.paint); };
    const auto type = [](const Belonging& a, const Belonging& b) { return a.type != b.type ? a.type - b.type : a.of.compare(b.of); };
    const auto name = [](const Belonging& a, const Belonging& b) { return a.whole().compare(b.whole()); };
    const auto order = [&](const Belonging& a, const Belonging& b) -> int {
        using Rule = int (*)(const Belonging&, const Belonging&);
        const std::array<Rule, 4> rules = wanted.sort == Sort::kRarity ? std::array<Rule, 4>{rarest, type, name, newest}
                                        : wanted.sort == Sort::kType   ? std::array<Rule, 4>{type, rarest, name, newest}
                                        : wanted.sort == Sort::kName   ? std::array<Rule, 4>{name, type, rarest, newest}
                                                                       : std::array<Rule, 4>{newest, rarest, type, name};
        for (const Rule rule : rules)
            if (const int d = rule(a, b)) return d;
        return 0;
    };
    std::stable_sort(out.begin(), out.end(), [&](int a, int b) { return order(all[size_t(a)], all[size_t(b)]) < 0; });
    return out;
}

}  // namespace ph
