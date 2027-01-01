// Opening a barrel: what may be in it, and how likely that is. The lists are in content/rewards, see barrels.h and skins.h.
#include <algorithm>
#include <cmath>
#include <numeric>

#include "progress/barrels.h"
#include "progress/progress.h"

namespace ph {
namespace {

struct WearRange {
    float chance, from, to;
};
constexpr WearRange kWear[] = {{0.10f, 0, 0.07f}, {0.25f, 0.07f, 0.15f}, {0.45f, 0.15f, 0.45f}, {0.20f, 0.45f, 1}};  // As in Condition of ui/catalogue.h.
constexpr float kFactoryNew = kWear[0].to;
constexpr int kOnOffer = 3;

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

using Pool = std::vector<Prize>;

// What there is for one weapon, in all barrels.
Pool made_for(std::string_view weapon) {
    Pool all;
    for (const Prize& s : prizes())
        if (const int b = find_barrel(s.barrel); s.weapon == weapon && b >= 0 && barrel_kinds()[size_t(b)].open) all.push_back(s);
    return all;
}

// The best condition in which the player has it. Above 1 when they do not.
float best_of(const Progress& p, const Prize& s) {
    float best = 2;
    for (const Item& i : p.items)
        if (i.weapon == s.weapon && i.look == s.look) best = std::min(best, i.wear);
    return best;
}

float roll_wear(Chance& chance, float below) {
    // Better than the one they have. As good as new is the best there is.
    const float most = std::max(below, kFactoryNew);
    for (int tries = 0;; ++tries) {
        float r = chance.next();
        size_t i = 0;
        while (i + 1 < std::size(kWear) && r >= kWear[i].chance) r -= kWear[i++].chance;
        const float from = tries < 100 ? kWear[i].from : 0, to = tries < 100 ? kWear[i].to : kFactoryNew;
        // Four digits, cut off instead of rounded so that it never reaches the next condition.
        if (const float wear = std::floor(mix(from, to, chance.next()) * 10000) / 10000; wear < most) return wear;
    }
}

Rarity roll_rarity(Chance& chance) {
    float r = chance.next();
    int tier = 0;
    while (tier + 1 < int(Rarity::kCount) && r >= chance_of(Rarity(tier))) r -= chance_of(Rarity(tier++));
    return Rarity(tier);
}

using PerRarity = std::array<int, size_t(Rarity::kCount)>;
PerRarity how_many(const Pool& pool) {
    PerRarity n{};
    for (const Prize& s : pool) ++n[size_t(s.rarity)];
    return n;
}
// If nothing in there is that rare, it is the next one down, and when there is nothing lower either, the next one up.
int nearest(const PerRarity& there, Rarity rolled) {
    for (int r = int(rolled); r >= 0; --r)
        if (there[size_t(r)]) return r;
    for (int r = int(rolled) + 1; r < int(Rarity::kCount); ++r)
        if (there[size_t(r)]) return r;
    return -1;
}
// Adds how likely each rarity is when `more` things are taken out one after the other. What is out cannot come again.
void add_chances(PerRarity there, int more, float likely, std::array<float, size_t(Rarity::kCount)>& all) {
    for (int r = 0; more > 0 && r < int(Rarity::kCount); ++r)
        if (const int found = nearest(there, Rarity(r)); found >= 0) {
            const float this_way = likely * chance_of(Rarity(r));
            all[size_t(found)] += this_way;
            PerRarity left = there;
            --left[size_t(found)];
            add_chances(left, more - 1, this_way, all);
        }
}

void leave_out_met(const Progress& p, Pool& pool) {    // Nobody is met twice.
    std::erase_if(pool, [&](const Prize& s) { return s.weapon == kHunterFound && p.met(s.look); });
}

// Takes one out of `pool` and adds it to `offer`. How rare it will be is settled first, by chance or by `promised`.
void add_one(Progress& p, Chance& chance, Pool pool, bool promised) {
    leave_out_met(p, pool);
    std::erase_if(pool, [&](const Prize& s) {
        return std::any_of(p.offer.begin(), p.offer.end(), [&](const Item& o) { return o.weapon == s.weapon && o.look == s.look; });
    });
    if (pool.empty()) return;
    const int rarity = nearest(how_many(pool), promised ? Rarity::kLegendary : roll_rarity(chance));
    std::erase_if(pool, [&](const Prize& s) { return int(s.rarity) != rarity; });
    // What they lack, then what they could have in a better condition, and then the rest.
    for (const float least : {1.5f, kFactoryNew})
        if (Pool better = pool; std::erase_if(better, [&](const Prize& s) { return best_of(p, s) < least; }) < pool.size()) {
            pool = std::move(better);
            break;
        }
    const Prize s = pool[size_t(chance.below(pool.size()))];
    Item item{.weapon = std::string(s.weapon), .look = std::string(s.look)};
    if (s.weapon != kHunterFound) item.wear = roll_wear(chance, best_of(p, s)), item.pattern = chance.below(1000);
    p.offer.push_back(std::move(item));
}

bool legendary(const Pool& pool, const Progress& p) {
    return std::any_of(pool.begin(), pool.end(), [&](const Prize& s) { return s.rarity == Rarity::kLegendary && !(s.weapon == kHunterFound && p.met(s.look)); });
}

// What each of the things on offer is taken from.
std::vector<Pool> pools_of(const BarrelKind& kind, const std::vector<std::string>& carried) {
    std::vector<Pool> pools;
    if (kind.mixed)
        for (const std::string& weapon : carried) pools.push_back(made_for(weapon));
    else pools.assign(kOnOffer, skins_in(kind.id));
    return pools;
}

int count(const Progress& p, std::string_view kind) {
    const auto at = p.barrels.find(kind);
    return at == p.barrels.end() ? 0 : at->second;
}
// What it costs to open this barrel, beginning with what is good for the fewest others.
std::string_view paid_with(const Progress& p, const BarrelKind& k) {
    if (!k.open) return {};
    for (const std::string_view kind : {k.mixed ? kFromHiding : kFromPosters, kFromLevel})
        if (count(p, kind) > 0) return kind;
    return {};
}

}  // namespace

int Progress::barrels_waiting() const { return count(*this, kFromLevel) + count(*this, kFromPosters) + count(*this, kFromHiding); }

bool Progress::can_open(std::string_view barrel) const {
    const int kind = find_barrel(barrel);
    return kind >= 0 && !paid_with(*this, barrel_kinds()[size_t(kind)]).empty();
}

std::array<float, size_t(Rarity::kCount)> Progress::chances(std::string_view barrel, const std::vector<std::string>& carried) const {
    std::array<float, size_t(Rarity::kCount)> all{};
    const int kind = find_barrel(barrel);
    if (kind < 0) return all;
    std::vector<Pool> pools = pools_of(barrel_kinds()[size_t(kind)], carried);
    for (Pool& pool : pools) leave_out_met(*this, pool);
    if (barrel_kinds()[size_t(kind)].mixed)
        for (const Pool& pool : pools) add_chances(how_many(pool), 1, 1, all);
    else add_chances(how_many(pools[0]), kOnOffer, 1, all);
    const float sum = std::accumulate(all.begin(), all.end(), 0.f);
    for (float& c : all) c = sum > 0 ? c / sum : 0;
    return all;
}

bool Progress::open_barrel(std::string_view barrel, const std::vector<std::string>& carried, uint64_t seed) {
    if (!offer.empty() || !can_open(barrel)) return false;
    const BarrelKind& kind = barrel_kinds()[size_t(find_barrel(barrel))];
    const std::vector<Pool> pools = pools_of(kind, carried);
    // The one that was promised. If there is none for what they carry, the promise holds for the next barrel.
    const bool due = since_legendary + 1 >= legendary_by();
    const size_t promised = due ? size_t(std::find_if(pools.begin(), pools.end(), [&](const Pool& pool) { return legendary(pool, *this); }) - pools.begin()) : pools.size();

    Chance chance{seed};
    for (size_t i = 0; i < pools.size(); ++i) add_one(*this, chance, pools[i], i == promised);
    if (offer.empty()) return false;
    for (Item& i : offer) i.from = barrel;
    if (!kind.mixed)
        for (size_t i = offer.size() - 1; i > 0; --i) std::swap(offer[i], offer[size_t(chance.below(i + 1))]);
    --barrels.find(paid_with(*this, kind))->second;
    ++since_legendary;
    if (std::any_of(offer.begin(), offer.end(), [](const Item& i) { return rarity_of(i.weapon, i.look) == Rarity::kLegendary; })) since_legendary = 0;
    return true;
}

bool Progress::open_surprise(uint64_t seed) {
    if (!offer.empty() || surprises.empty()) return false;
    Chance chance{seed};
    add_one(*this, chance, made_for(surprises.front()), false);
    surprises.erase(surprises.begin());
    return !offer.empty();
}

std::optional<Item> Progress::keep(int which, int today) {
    if (which < 0 || which >= int(offer.size())) return {};
    Item kept = std::move(offer[size_t(which)]);
    offer.clear();
    kept.day = today;
    if (kept.weapon != kHunterFound) items.push_back(kept);
    else if (!met(kept.look)) hunters.push_back(kept.look), hunter_days[kept.look] = today;
    for (size_t b = 0; b < barrel_kinds().size(); ++b)
        if (const std::string& id = barrel_kinds()[b].id; !finished.contains(id) && collected(id).all()) finished[id] = std::max(today, 1), put_on(barrel_badge(int(b)));
    return kept;
}

bool Progress::met(std::string_view id) const { return everything || std::find(hunters.begin(), hunters.end(), id) != hunters.end(); }
bool Progress::has(std::string_view weapon, std::string_view look) const {
    return weapon == kHunterFound ? met(look) : std::any_of(items.begin(), items.end(), [&](const Item& i) { return i.weapon == weapon && i.look == look; });
}

Progress::Collected Progress::collected(std::string_view barrel) const {
    Collected c;
    for (const Prize& s : skins_in(barrel)) ++c.of, c.has += has(s.weapon, s.look);
    return c;
}

}  // namespace ph
