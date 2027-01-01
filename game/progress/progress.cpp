#include "progress/progress.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>

#include "progress/barrels.h"
#include "sim/weapons.h"

namespace ph {
namespace {

constexpr int kMostSaved = 5000;                       // Skins.

// See read_text in the header.
void move_to_own_weapon(Progress& p) {
    const auto made_for = [](const Item& i) -> const Finish* {  // Nothing for one that is where it belongs, or that we do not know.
        if (i.weapon.empty() || fits(i.weapon, i.look)) return nullptr;
        const auto at = std::find_if(finish_table().begin(), finish_table().end(), [&](const Finish& f) { return i.look == f.id; });
        return at == finish_table().end() ? nullptr : &*at;
    };
    std::vector<Item> kept;
    for (Item& i : p.items)
        if (!made_for(i)) kept.push_back(i);
    for (Item& i : p.items) {
        const Finish* const own = made_for(i);
        if (!own) continue;
        i.weapon = own->weapon;
        if (std::any_of(kept.begin(), kept.end(), [&](const Item& k) { return k.weapon == i.weapon && k.look == i.look && k.wear <= i.wear; })) ++p.barrels[std::string(kFromLevel)];
        else kept.push_back(std::move(i));
    }
    p.items = std::move(kept);
    if (std::any_of(p.offer.begin(), p.offer.end(), made_for)) p.offer.clear(), ++p.barrels[std::string(kFromLevel)];  // It is filled again.
}

std::string_view next(std::string_view& text, char until) {
    const size_t end = text.find(until);
    std::string_view part = text.substr(0, end);
    text.remove_prefix(end == std::string_view::npos ? text.size() : end + 1);
    return part;
}

}  // namespace

int xp_to_next(int level) {
    const int n = std::max(level, 1) - 1;
    return (1000 + 250 * n + 25 * n * n + 25) / 50 * 50;
}
bool barrel_at(int level) { return level == 2 || (level > 0 && level % 5 == 0); }

std::optional<PropGift> prop_gift(int level, int climbs) {
    using enum PropPart;
    // Two of the bursts and smokes are not here: hiding brings gold coins and gold dust.
    static constexpr struct {
        PropPart part;
        std::string_view id;
    } kOrder[] = {{kBurst, "lemon"}, {kSmoke, "rose"}, {kLaugh, "yoo-hoo"}, {kBurst, "button"}, {kSmoke, "sky"}, {kBurst, "gull-feather"}, {kLaugh, "hop"}, {kBurst, "toy-block"}, {kSmoke, "mint"}, {kBurst, "small-cog"},
                  {kLaugh, "over-here"}, {kBurst, "apple"}, {kSmoke, "peach"}, {kBurst, "marble"}, {kLaugh, "spin"}, {kBurst, "seashell"}, {kSmoke, "lilac"}, {kBurst, "gold-leaf"}, {kLaugh, "our-tune"}, {kBurst, "pencil"},
                  {kSmoke, "soot"}, {kBurst, "cork"}, {kLaugh, "wobble"}, {kBurst, "clay-cup"}, {kLaugh, "fweeoo-whit"}, {kBurst, "vine-leaf"}, {kSmoke, "butter"}, {kBurst, "wood-shaving"}, {kLaugh, "fwip-hoo-fweeoo"}, {kBurst, "tin-mug"}};
    constexpr int kFirst = 3, kEvery = 5, kEachClimb = (kTopLevel - kFirst) / kEvery + 1;
    if (level < kFirst || level > kTopLevel || (level - kFirst) % kEvery || climbs < 0 || climbs > int(std::size(kOrder)) / kEachClimb) return {};
    const size_t i = size_t(climbs * kEachClimb + (level - kFirst) / kEvery);
    if (i >= std::size(kOrder)) return {};
    return PropGift{kOrder[i].part, find_prop_part(kOrder[i].part, kOrder[i].id)};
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
        if (brings_barrel(level)) ++barrels[std::string(kFromLevel)];
        if (const auto gift = brings_gift(level)) match.gifts.push_back(*gift);
    }
}

int Progress::doubled_left(int today) const { return week_of(today) > week ? Week::kDouble : std::max(Week::kDouble - week_xp, 0); }

// Pistols and melee weapons are used far less.
static int times_for(const Weapon& w) { return w.slot() == WeaponSlot::kPrimary ? 1 : 3; }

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
            Mastery& m = mastery[weapon.id];
            match.mastery_before.try_emplace(weapon.id, mastery_at(m.xp).level);
            m.xp += with * times_for(weapon);
            m.catches += w.catches, catches += w.catches, match.with[weapon.id] += w.catches;
            pay_mastery(weapon.id);
        }
        // What is left of the seconds counts towards the next round.
        const int before = match.count[MatchPay::kHidden], blocks = (before + d.seconds_hidden) / Pay::kHiddenSeconds - before / Pay::kHiddenSeconds;
        const int hidden = line(MatchPay::kHidden, blocks, Pay::kHidden);
        match.count[MatchPay::kHidden] = before + d.seconds_hidden;
        if (const std::string hiding(kHidingSkill); hidden) {
            match.mastery_before.try_emplace(hiding, mastery_of(hiding).level);
            mastery[hiding].xp += hidden;
            pay_mastery(hiding);
        }
        line(MatchPay::kSurvived, d.survived, Pay::kSurvived);
        line(MatchPay::kEscapes, d.escapes, Pay::kEscape);
        line(MatchPay::kDecoys, d.decoys_shot, Pay::kDecoy);
        if (const int most = half ? Pay::kMostInRound / 2 : Pay::kMostInRound; paid > most) match.xp[MatchPay::kRoundLimit] += most - paid, paid = most;
    }
    // Badges. Some take a whole match, and two of them years.
    if (d.took_part) {
        for (int b = 0; b < kBadges; ++b)
            if (d.did(Badge(b)) && Badge(b) != Badge::kGhost) earn(Badge(b), today);
        decoys += d.decoys_shot;
        match.hid += d.hid, match.unseen += d.hid && d.did(Badge::kGhost);
        if (match.with["karambit"] >= 3) earn(Badge::kCloseShave, today);
        if (match.with["mallet"] >= 3) earn(Badge::kOldSchool, today);
        for (Badge b : {Badge::kBounty, Badge::kFox})
            if (count_for(b) >= badge_kind(b).times) earn(b, today);
    } else match.hid += d.hid;                         // Whoever does nothing for a round has not stayed hidden in all of them.
    if (d.match_over && match.hid >= 2 && match.unseen == match.hid) earn(Badge::kGhost, today);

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
    posters.hang(today);                               // One that came today counts, seen or not.
    if (d.took_part) {
        for (const Poster& before : posters.count(d)) {
            if (std::none_of(match.posters.begin(), match.posters.end(), [&](const Poster& p) { return p.kind == before.kind; })) match.posters.push_back(before);
            const auto done = [&](const Poster& p) { return p.kind == before.kind && p.done(); };
            if (std::any_of(posters.small.begin(), posters.small.end(), done)) ++match.count[MatchPay::kPosters], match.xp[MatchPay::kPosters] += Posters::kPay, total += Posters::kPay;
            if (done(posters.big) && ++posters.big_done >= Posters::kForBarrel) posters.big_done = 0, ++barrels[std::string(kFromPosters)];
        }
    }
    // The first match always reaches level 2, and with it the first barrel.
    if (match.over && match.rounds) {
        if (const int missing = xp_to_next(1) - xp - total; matches == 0 && level == 1 && missing > 0) match.count[MatchPay::kFirstMatch] = 1, match.xp[MatchPay::kFirstMatch] = missing, total += missing;
        ++matches;
    }
    match.total += total;
    gain(total);
}

// --- Badges and weapon levels ---

void Progress::earn(Badge b, int today) {
    if (has(b)) return;
    badge_days[size_t(b)] = std::max(today, 1);
    match.badges.push_back(b);
    put_on(b);
}

void Progress::put_on(Badge b) {
    if (std::find(worn.begin(), worn.end(), Badge::kCount) != worn.end()) wear(b);
}

int Progress::day_of(Badge b) const {
    if (b < Badge::kCount) return badge_days[size_t(b)];
    const int barrel = barrel_of(b);
    if (barrel < 0 || barrel >= int(barrel_kinds().size())) return 0;
    const auto at = finished.find(barrel_kinds()[size_t(barrel)].id);
    return at == finished.end() ? 0 : at->second;
}

void Progress::wear(Badge b) {
    if (!has(b)) return;
    if (const auto at = std::find(worn.begin(), worn.end(), b); at != worn.end()) {
        std::move(at + 1, worn.end(), at);
        worn.back() = Badge::kCount;
        return;
    }
    const auto free = std::find(worn.begin(), worn.end(), Badge::kCount);
    if (free != worn.end()) *free = b;
    else std::move(worn.begin() + 1, worn.end(), worn.begin()), worn.back() = b;
}

Honours Progress::honours() const {
    Honours h{.level = uint8_t(level), .worn = worn};
    if (!years.empty()) h.year = uint8_t(years.rbegin()->first - 2000), h.times = uint8_t(std::min(years.rbegin()->second, kMostTimes));
    return h;
}

MasteryLevel Progress::mastery_of(std::string_view weapon) const {
    return mastery_at(mastery_xp(weapon));
}

int Progress::mastery_xp(std::string_view weapon) const {
    const auto at = mastery.find(weapon);
    return at == mastery.end() ? 0 : at->second.xp;
}

int Progress::mastery_for_catches(int weapon, int catches, bool alone) {
    const int paid = catches * Pay::kCatch;
    return (alone ? (paid + 1) / 2 : paid) * times_for(weapon_table()[size_t(weapon)]);
}

void Progress::pay_mastery(const std::string& what) {
    Mastery& m = mastery[what];
    for (const int now = mastery_at(m.xp).level; m.paid < now;) {
        ++m.paid;
        if (!skin_at(what == kHidingSkill, m.paid)) continue;
        if (what == kHidingSkill) ++barrels[std::string(kFromHiding)];
        else surprises.push_back(what);
    }
}

int Progress::climbs() const {
    int all = 0;
    for (const auto& [year, times] : years) all += times;
    return all;
}

int Progress::start_again(int today) {
    if (level < kTopLevel) return 0;
    const int times = ++years[badge_year(today)], left = xp;
    const MatchPay kept = match;
    level = 1, xp = 0;
    gain(left);
    match = kept;                                      // It was not that match which paid this.
    return times;
}

bool Progress::owns(PropPart part, int which) const {
    if (which == 0 || everything) return true;
    const auto hiding = mastery.find(kHidingSkill);
    const int hides = hiding == mastery.end() ? 1 : hiding->second.paid;
    if (hides >= kHidingBurst && part == PropPart::kBurst && which == find_prop_part(part, "gold-coin")) return true;
    if (hides >= kHidingSmoke && part == PropPart::kSmoke && which == find_prop_part(part, "gold-dust")) return true;
    const int now = climbs();
    for (int climb = 0; climb <= now; ++climb)
        for (int l = 1; l <= (climb < now ? kTopLevel : level); ++l)
            if (prop_gift(l, climb) == PropGift{part, which}) return true;
    return false;
}

bool Progress::owns(std::string_view weapon, std::string_view look, float wear) const {
    return everything || std::any_of(items.begin(), items.end(), [&](const Item& i) { return i.weapon == weapon && i.look == look && std::fabs(i.wear - wear) < 0.00005f; });
}

// --- Saving ---

std::string to_text(const Progress& p) {
    std::string out = "# A Fistful of Props: what this player has earned\nformat 2\n";
    char line[160];
    const auto number = [&](const char* name, int value) { std::snprintf(line, sizeof line, "%s %d\n", name, value), out += line; };
    number("level", p.level), number("xp", p.xp), number("week", p.week), number("week-xp", p.week_xp), number("matches", p.matches);
    for (const auto& [kind, count] : p.barrels)
        if (count > 0) out += "barrel " + kind + " " + std::to_string(count) + "\n";
    for (const std::string& weapon : p.surprises) out += "surprise " + weapon + "\n";
    for (const auto& [barrel, day] : p.finished) out += "finished " + barrel + " " + std::to_string(day) + "\n";
    number("since-legendary", p.since_legendary);
    number("catches", p.catches), number("decoys", p.decoys);
    for (const auto& [what, m] : p.mastery) std::snprintf(line, sizeof line, "mastery %s %d %d %d\n", what.c_str(), m.xp, m.catches, m.paid), out += line;
    for (int b = 0; b < kBadges; ++b)
        if (p.badge_days[size_t(b)]) std::snprintf(line, sizeof line, "badge %s %d\n", badge_kind(Badge(b)).id.c_str(), p.badge_days[size_t(b)]), out += line;
    for (Badge b : p.worn)
        if (is_badge(b)) out += std::string("worn ") + badge_kind(b).id + "\n";
    for (const auto& [year, times] : p.years) std::snprintf(line, sizeof line, "year %d %d\n", year, times), out += line;
    const Posters& w = p.posters;
    number("poster-day", w.day), number("poster-week", w.week), number("poster-swapped", w.swapped), number("posters-for-barrel", w.big_done);
    const auto poster = [&](const Poster& one) {
        if (one.kind >= 0) std::snprintf(line, sizeof line, "poster %s %d %d\n", poster_table()[size_t(one.kind)].id, one.at, one.stamped), out += line;
    };
    for (const Poster& one : w.small) poster(one);
    poster(w.big);
    const auto skin = [&](const char* name, const Item& i) {
        std::snprintf(line, sizeof line, "%s %s %s %.4f %d %d%s%s\n", name, i.weapon.empty() ? "gloves" : i.weapon.c_str(), i.look.c_str(), double(i.wear), i.pattern, i.day, i.from.empty() ? "" : " ", i.from.c_str()), out += line;
    };
    for (const std::string& h : p.hunters) {
        const auto day = p.hunter_days.find(h);
        out += "hunter " + h + (day == p.hunter_days.end() ? "" : " " + std::to_string(day->second)) + "\n";
    }
    for (const Item& i : p.items) skin("item", i);
    for (const Item& i : p.offer) skin("offer", i);
    return out;
}

void read_text(std::string_view text, Progress& p) {
    const bool everything = p.everything;
    p = {};
    p.everything = everything;
    constexpr int kMany = 1000000000;
    int format = 1;
    while (!text.empty()) {
        std::string_view line = next(text, '\n');
        const std::string_view name = next(line, ' ');
        const auto number = [&](int low, int high) { return std::clamp(std::atoi(std::string(next(line, ' ')).c_str()), low, high); };
        if (name == "format") format = number(1, kMany);
        else if (name == "level") p.level = number(1, kTopLevel);
        else if (name == "xp") p.xp = number(0, kMany);
        else if (name == "week") p.week = number(0, kMany);
        else if (name == "week-xp") p.week_xp = number(0, kMany);
        else if (name == "matches") p.matches = number(0, kMany);
        else if (name == "barrel") {
            if (const std::string_view kind = next(line, ' '); good_id(kind)) p.barrels[std::string(kind)] = number(0, kMostSaved);
        } else if (name == "surprise") {
            if (const std::string_view weapon = next(line, ' '); find_weapon(std::string(weapon).c_str()) >= 0) p.surprises.emplace_back(weapon);
        } else if (name == "finished") {
            if (const std::string_view barrel = next(line, ' '); good_id(barrel)) p.finished[std::string(barrel)] = number(1, kMany);
        }
        // From before there were different ones. A golden one was worth more, and a Hunter had one to themselves.
        else if (name == "barrels" || name == "strangers") p.barrels[std::string(kFromLevel)] += number(0, kMostSaved);
        else if (name == "golden") p.barrels[std::string(kFromLevel)] += 2 * number(0, kMostSaved);
        else if (name == "pick") {
            if (const std::string_view what = next(line, ' '); what == kHidingSkill) ++p.barrels[std::string(kFromHiding)];
            else if (find_weapon(std::string(what).c_str()) >= 0) p.surprises.emplace_back(what);
        }
        else if (name == "since-legendary") p.since_legendary = number(0, kMany);
        else if (name == "catches") p.catches = number(0, kMany);
        else if (name == "decoys") p.decoys = number(0, kMany);
        else if (name == "mastery") {
            if (const std::string_view what = next(line, ' '); good_id(what)) {
                Progress::Mastery m;
                m.xp = number(0, kMany), m.catches = number(0, kMany), m.paid = number(1, kTopMastery);
                p.mastery[std::string(what)] = m;
            }
        } else if (name == "badge") {
            if (const Badge b = find_badge(next(line, ' ')); b < Badge::kCount) p.badge_days[size_t(b)] = number(0, kMany);
        } else if (name == "worn") {
            if (const Badge b = find_badge(next(line, ' ')); std::find(p.worn.begin(), p.worn.end(), b) == p.worn.end()) p.wear(b);
        } else if (name == "year") {
            const int year = number(2000, 2100);
            p.years[year] = number(1, 1000);
        } else if (name == "poster-day") p.posters.day = number(0, kMany);
        else if (name == "poster-week") p.posters.week = number(0, kMany);
        else if (name == "poster-swapped") p.posters.swapped = number(0, kMany);
        else if (name == "posters-for-barrel") p.posters.big_done = number(0, Posters::kForBarrel - 1);
        else if (name == "poster") {
            Poster one{.kind = find_poster(next(line, ' '))};
            one.at = number(0, kMany), one.stamped = number(0, 1);
            if (one.kind >= kSmallPosters) p.posters.big = one;
            else if (one.kind >= 0 && p.posters.small.size() < size_t(Posters::kMost)) p.posters.small.push_back(one);
        }
        // From before weapons had levels.
        else if (name == "hiding-xp") p.mastery[std::string(kHidingSkill)].xp = number(0, kMany);
        else if (name == "hunter") {
            if (const std::string_view who = next(line, ' '); good_id(who) && p.hunters.size() < kMostSaved && std::find(p.hunters.begin(), p.hunters.end(), who) == p.hunters.end()) {
                p.hunters.emplace_back(who);
                if (const int day = number(0, kMany)) p.hunter_days[p.hunters.back()] = day;
            }
        } else if (name == "weapon-xp") {
            if (const std::string_view weapon = next(line, ' '); good_id(weapon)) p.mastery[std::string(weapon)].xp = number(0, kMany);
        } else if (name == "item" || name == "offer") {
            // One that this version of the game does not know is kept, because another one may.
            const std::string_view weapon = next(line, ' '), look = next(line, ' ');
            if (!good_id(weapon) || !good_id(look)) continue;
            Item i{.weapon = weapon == "gloves" ? "" : std::string(weapon), .look = std::string(look)};
            i.wear = clamp(float(std::atof(std::string(next(line, ' ')).c_str())), 0, 1);
            i.pattern = number(0, 999), i.day = number(0, kMany);
            if (const std::string_view from = next(line, ' '); good_id(from)) i.from = from;
            std::vector<Item>& to = name == "item" ? p.items : p.offer;
            if (to.size() < (name == "item" ? size_t(kMostSaved) : size_t(3))) to.push_back(std::move(i));
        }
    }
    if (format < 2) move_to_own_weapon(p);
    if (p.level < kTopLevel) p.xp = std::min(p.xp, xp_to_next(p.level) - 1);
    p.begin_match();
}

}  // namespace ph
