#include "progress/progress.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>

#include "sim/weapons.h"

namespace ph {
namespace {

struct Tier {
    const char* name;
    float chance;
    std::vector<std::string_view> looks;               // "gloves" stands for any pair.
};
// maestro, night-watch and alley-tag are not in here. They come with weapon levels later.
const std::array<Tier, size_t(Rarity::kCount)>& tiers() {
    static const std::array<Tier, size_t(Rarity::kCount)> all = {{
        {"Common", 0.55f, {"harbor-copper", "ripple-steel", "quench-blue", "halftone-dusk", "shard", "plaza-tile"}},
        {"Fine", 0.30f, {"sapphire", "ruby", "emerald", "sundown-fade", "clockmaker", "bonehead"}},
        {"Rare", 0.12f, {"nautilus", "scarab", "sea-opal", "amethyst"}},
        {"Legendary", 0.03f, {"krakens-toll", "lantern-dragon", "gloves"}},
    }};
    return all;
}
constexpr std::string_view kPairs[] = {"kraken-gloves", "sapphire-gloves", "scarab-gloves", "quench-gloves", "maestro-gloves", "shard-gloves"};

struct WearRange {
    float chance, from, to;
};
constexpr WearRange kWear[] = {{0.10f, 0, 0.07f}, {0.25f, 0.07f, 0.15f}, {0.45f, 0.15f, 0.45f}, {0.20f, 0.45f, 1}};  // As in Condition of ui/catalogue.h.

constexpr int kPatience = 20;                          // Barrels. The last of these has a Legendary skin for sure.
constexpr int kMostSaved = 5000;                       // Skins.

struct Chance {
    uint64_t state;
    float next() {                                     // 0 up to, but not including, 1.
        uint64_t z = state += 0x9E3779B97F4A7C15ull;
        z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9ull;
        z = (z ^ z >> 27) * 0x94D049BB133111EBull;
        return float((z ^ z >> 31) >> 40) / 16777216.f;
    }
    int below(size_t n) { return int(next() * float(n)); }
};

float roll_wear(Chance& chance) {
    float r = chance.next();
    size_t i = 0;
    while (i + 1 < std::size(kWear) && r >= kWear[i].chance) r -= kWear[i++].chance;
    // Four digits, cut off instead of rounded so that it never reaches the next condition.
    return std::floor(mix(kWear[i].from, kWear[i].to, chance.next()) * 10000) / 10000;
}

Item roll(Chance& chance, const std::vector<std::string>* carried, Rarity least) {
    size_t tier = 0;
    do {
        float r = chance.next();
        for (tier = 0; tier + 1 < tiers().size() && r >= tiers()[tier].chance;) r -= tiers()[tier++].chance;
    } while (tier < size_t(least));
    Item item;
    const Tier& t = tiers()[tier];
    item.look = t.looks[size_t(chance.below(t.looks.size()))];
    if (item.look == "gloves") item.look = kPairs[chance.below(std::size(kPairs))];
    else if (carried && !carried->empty()) item.weapon = (*carried)[size_t(chance.below(carried->size()))];
    else item.weapon = weapon_table()[size_t(chance.below(weapon_table().size()))].id;
    item.wear = roll_wear(chance);
    item.pattern = chance.below(1000);
    return item;
}

// One of those that the player does not have, or an empty id.
std::string roll_hunter(const std::vector<Stranger>& all, const std::vector<std::string>& had, uint64_t seed) {
    std::array<std::vector<std::string>, size_t(Rarity::kCount)> by_tier;
    float sum = 0;
    for (const Stranger& s : all)
        if (s.rarity < Rarity::kCount && std::find(had.begin(), had.end(), s.id) == had.end()) by_tier[size_t(s.rarity)].push_back(s.id);
    for (size_t t = 0; t < by_tier.size(); ++t) sum += by_tier[t].empty() ? 0 : tiers()[t].chance;
    Chance chance{seed};
    float r = chance.next() * sum;
    std::string id;
    for (size_t t = 0; t < by_tier.size(); ++t) {
        if (by_tier[t].empty()) continue;
        id = by_tier[t][size_t(chance.below(by_tier[t].size()))];
        if ((r -= tiers()[t].chance) < 0) break;
    }
    return id;
}

int week_of(int day) { return (day + 3) / 7; }         // 1 January 1970 was a Thursday.

std::string_view next(std::string_view& text, char until) {
    const size_t end = text.find(until);
    std::string_view part = text.substr(0, end);
    text.remove_prefix(end == std::string_view::npos ? text.size() : end + 1);
    return part;
}
bool good_id(std::string_view id) {
    return !id.empty() && id.size() <= 32 && std::all_of(id.begin(), id.end(), [](char c) { return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-'; });
}

}  // namespace

int xp_to_next(int level) {
    const int n = std::max(level, 1) - 1;
    return (1000 + 250 * n + 25 * n * n + 25) / 50 * 50;
}
bool barrel_at(int level) { return level == 2 || (level > 0 && level % 5 == 0); }

const char* rarity_name(Rarity r) { return r < Rarity::kCount ? tiers()[size_t(r)].name : ""; }
Rarity rarity_of(std::string_view look) {
    if (std::find(std::begin(kPairs), std::end(kPairs), look) != std::end(kPairs)) return Rarity::kLegendary;
    for (size_t t = 0; t < tiers().size(); ++t)
        for (std::string_view one : tiers()[t].looks)
            if (one == look && one != "gloves") return Rarity(t);
    return Rarity::kCount;
}

// --- XP ---

void Progress::begin_match() {
    match = {};
    match.level_before = level;
    match.xp_before = xp;
}

void Progress::gain(int more) {
    xp += more;
    while (level < kTopLevel && xp >= xp_to_next(level)) {
        xp -= xp_to_next(level);
        ++level;
        match.reached.push_back(level);
        if (level == kTopLevel) ++golden;
        else if (barrel_at(level)) ++barrels;
        if (stranger_at(level)) ++strangers;
    }
}

int Progress::doubled_left(int today) const { return week_of(today) > week ? Week::kDouble : std::max(Week::kDouble - week_xp, 0); }

void Progress::add(const RoundDeeds& d, int today) {
    if (match.over) begin_match();
    // A clock that was set back does not begin a new week.
    if (week_of(today) > week) week = week_of(today), week_xp = 0;

    const bool half = d.people < 2;
    int paid = 0;
    const auto line = [&](MatchPay::Line what, int count, int each) {
        const int worth = half ? (count * each + 1) / 2 : count * each;
        match.count[what] += count, match.xp[what] += worth;
        paid += worth;
        return worth;
    };
    if (d.took_part) {
        ++match.rounds;
        line(MatchPay::kRounds, 1, Pay::kRound);
        line(MatchPay::kRoundsWon, d.won, Pay::kRoundWon);
        for (const WeaponDeeds& w : d.weapons) {
            const Weapon& weapon = weapon_table()[w.weapon];
            const int with = line(MatchPay::kCatches, w.catches, Pay::kCatch) + line(MatchPay::kHelped, w.helped, Pay::kHelp) + line(MatchPay::kClean, w.clean, Pay::kClean);
            // Pistols and melee weapons are used far less.
            weapon_xp[weapon.id] += with * (weapon.slot() == WeaponSlot::kPrimary ? 1 : 3);
        }
        // What is left of the seconds counts towards the next round.
        const int before = match.count[MatchPay::kHidden], blocks = (before + d.seconds_hidden) / Pay::kHiddenSeconds - before / Pay::kHiddenSeconds;
        hiding_xp += line(MatchPay::kHidden, blocks, Pay::kHidden);
        match.count[MatchPay::kHidden] = before + d.seconds_hidden;
        line(MatchPay::kSurvived, d.survived, Pay::kSurvived);
        line(MatchPay::kEscapes, d.escapes, Pay::kEscape);
        line(MatchPay::kDecoys, d.decoys_shot, Pay::kDecoy);
        if (const int most = half ? Pay::kMostInRound / 2 : Pay::kMostInRound; paid > most) match.xp[MatchPay::kRoundLimit] += most - paid, paid = most;
    }
    if (d.match_over) {
        match.over = true;
        match.won = d.match_won;
        if (match.rounds) line(MatchPay::kMatchWon, d.match_won, Pay::kMatchWon);
    }

    const int twice = std::min(paid, std::max(Week::kDouble - week_xp, 0)), late = std::min(paid, std::max(week_xp + paid - Week::kLimit, 0));
    week_xp += paid;
    int total = paid + twice - (late - late / Week::kRest);
    match.xp[MatchPay::kDouble] += twice;
    match.xp[MatchPay::kLongWeek] -= late - late / Week::kRest;
    // The first match always reaches level 2, and with it the first barrel.
    if (match.over && match.rounds) {
        if (const int missing = xp_to_next(1) - xp - total; matches == 0 && level == 1 && missing > 0) match.count[MatchPay::kFirstMatch] = 1, match.xp[MatchPay::kFirstMatch] = missing, total += missing;
        ++matches;
    }
    match.total += total;
    gain(total);
}

// --- Barrels ---

bool Progress::owns(std::string_view weapon, std::string_view look, float wear) const {
    return everything || std::any_of(items.begin(), items.end(), [&](const Item& i) { return i.weapon == weapon && i.look == look && std::fabs(i.wear - wear) < 0.00005f; });
}

void Progress::open_barrel(const std::vector<std::string>& carried, uint64_t seed) {
    if (!offer.empty() || barrels + golden <= 0) return;
    const bool gold = golden > 0;
    --(gold ? golden : barrels);
    ++since_legendary;
    Chance chance{seed};
    const auto add = [&](const std::vector<std::string>* of, Rarity least) {
        for (int tries = 0;; ++tries) {
            Item item = roll(chance, of, least);
            if (std::any_of(offer.begin(), offer.end(), [&](const Item& o) { return o.weapon == item.weapon && o.look == item.look; })) continue;
            // Whoever has nearly everything may have to take one again.
            const bool better = std::none_of(items.begin(), items.end(), [&](const Item& i) { return i.weapon == item.weapon && i.look == item.look && i.wear <= item.wear; });
            if (better || tries > 2000) return offer.push_back(std::move(item));
        }
    };
    add(&carried, gold ? Rarity::kRare : Rarity::kCommon);
    add(nullptr, since_legendary >= kPatience ? Rarity::kLegendary : gold ? Rarity::kRare : Rarity::kFine);
    add(nullptr, gold ? Rarity::kRare : Rarity::kCommon);
    if (std::any_of(offer.begin(), offer.end(), [](const Item& i) { return rarity_of(i.look) == Rarity::kLegendary; })) since_legendary = 0;
    for (size_t i = offer.size() - 1; i > 0; --i) std::swap(offer[i], offer[size_t(chance.below(i + 1))]);
}

int Progress::keep(int which, int today) {
    if (which < 0 || which >= int(offer.size())) return -1;
    items.push_back(offer[size_t(which)]);
    items.back().day = today;
    offer.clear();
    return int(items.size()) - 1;
}

// --- Hunters ---

bool Progress::met(std::string_view id) const { return everything || std::find(hunters.begin(), hunters.end(), id) != hunters.end(); }

void Progress::choose_stranger(const std::vector<Stranger>& all, uint64_t chance) {
    if (strangers <= 0 || !stranger.empty()) return;
    stranger = roll_hunter(all, hunters, chance);
    if (stranger.empty()) barrels += strangers, strangers = 0;
}

std::string Progress::meet_stranger() {
    if (strangers <= 0 || stranger.empty()) return "";
    --strangers;
    hunters.push_back(std::move(stranger));
    stranger.clear();
    return hunters.back();
}

// --- Saving ---

std::string to_text(const Progress& p) {
    std::string out = "# A Fistful of Props: what this player has earned\nformat 1\n";
    char line[160];
    const auto number = [&](const char* name, int value) { std::snprintf(line, sizeof line, "%s %d\n", name, value), out += line; };
    number("level", p.level), number("xp", p.xp), number("week", p.week), number("week-xp", p.week_xp), number("matches", p.matches);
    number("barrels", p.barrels), number("golden", p.golden), number("since-legendary", p.since_legendary), number("hiding-xp", p.hiding_xp);
    for (const auto& [weapon, xp] : p.weapon_xp) std::snprintf(line, sizeof line, "weapon-xp %s %d\n", weapon.c_str(), xp), out += line;
    const auto skin = [&](const char* name, const Item& i) {
        std::snprintf(line, sizeof line, "%s %s %s %.4f %d %d\n", name, i.weapon.empty() ? "gloves" : i.weapon.c_str(), i.look.c_str(), double(i.wear), i.pattern, i.day), out += line;
    };
    for (const std::string& h : p.hunters) out += "hunter " + h + "\n";
    number("strangers", p.strangers);
    if (!p.stranger.empty()) out += "stranger " + p.stranger + "\n";
    for (const Item& i : p.items) skin("item", i);
    for (const Item& i : p.offer) skin("offer", i);
    return out;
}

void read_text(std::string_view text, Progress& p) {
    const bool everything = p.everything;
    p = {};
    p.everything = everything;
    constexpr int kMany = 1000000000;
    while (!text.empty()) {
        std::string_view line = next(text, '\n');
        const std::string_view name = next(line, ' ');
        const auto number = [&](int low, int high) { return std::clamp(std::atoi(std::string(next(line, ' ')).c_str()), low, high); };
        if (name == "level") p.level = number(1, kTopLevel);
        else if (name == "xp") p.xp = number(0, kMany);
        else if (name == "week") p.week = number(0, kMany);
        else if (name == "week-xp") p.week_xp = number(0, kMany);
        else if (name == "matches") p.matches = number(0, kMany);
        else if (name == "barrels") p.barrels = number(0, kMostSaved);
        else if (name == "golden") p.golden = number(0, kMostSaved);
        else if (name == "since-legendary") p.since_legendary = number(0, kMany);
        else if (name == "hiding-xp") p.hiding_xp = number(0, kMany);
        else if (name == "strangers") p.strangers = number(0, kTopLevel);
        else if (name == "stranger") {
            if (const std::string_view who = next(line, ' '); good_id(who)) p.stranger = who;
        } else if (name == "hunter") {
            if (const std::string_view who = next(line, ' '); good_id(who) && p.hunters.size() < kMostSaved && std::find(p.hunters.begin(), p.hunters.end(), who) == p.hunters.end()) p.hunters.emplace_back(who);
        } else if (name == "weapon-xp") {
            if (const std::string_view weapon = next(line, ' '); good_id(weapon)) p.weapon_xp[std::string(weapon)] = number(0, kMany);
        } else if (name == "item" || name == "offer") {
            // One that this version of the game does not know is kept, because another one may.
            const std::string_view weapon = next(line, ' '), look = next(line, ' ');
            if (!good_id(weapon) || !good_id(look)) continue;
            Item i{.weapon = weapon == "gloves" ? "" : std::string(weapon), .look = std::string(look)};
            i.wear = clamp(float(std::atof(std::string(next(line, ' ')).c_str())), 0, 1);
            i.pattern = number(0, 999), i.day = number(0, kMany);
            std::vector<Item>& to = name == "item" ? p.items : p.offer;
            if (to.size() < (name == "item" ? size_t(kMostSaved) : size_t(3))) to.push_back(std::move(i));
        }
    }
    if (!p.stranger.empty() && std::find(p.hunters.begin(), p.hunters.end(), p.stranger) != p.hunters.end()) p.stranger.clear();
    if (p.level < kTopLevel) p.xp = std::min(p.xp, xp_to_next(p.level) - 1);
    p.begin_match();
}

}  // namespace ph
