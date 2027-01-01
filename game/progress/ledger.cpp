#include "progress/ledger.h"

#include <algorithm>
#include <charconv>
#include <optional>

#include "net/protocol.h"
#include "sim/weapons.h"

namespace ph {
namespace {

// Takes the next word.
std::string_view word(std::string_view& line) {
    const size_t from = std::min(line.find_first_not_of(' '), line.size()), to = std::min(line.find(' ', from), line.size());
    const std::string_view w = line.substr(from, to - from);
    line.remove_prefix(to);
    return w;
}
template <class T>
std::optional<T> whole(std::string_view w, int base = 10) {
    T value{};
    const auto [end, error] = std::from_chars(w.data(), w.data() + w.size(), value, base);
    if (error != std::errc() || end != w.data() + w.size()) return {};
    return value;
}
int number(std::string_view& line) { return std::clamp(whole<int>(word(line)).value_or(0), 0, 1'000'000'000); }

std::string_view next_line(std::string_view& text) {
    const size_t end = std::min(text.find('\n'), text.size());
    const std::string_view line = text.substr(0, end);
    text.remove_prefix(std::min(end + 1, text.size()));
    return line;
}

bool read_hex(std::string_view hex, Bytes& out) {
    for (size_t i = 0; i + 1 < hex.size(); i += 2) {
        const auto byte = whole<uint8_t>(hex.substr(i, 2), 16);
        if (!byte) return false;
        out.push_back(*byte);
    }
    return !hex.empty() && hex.size() % 2 == 0;
}

constexpr std::string_view kMatchName = "match-of ";

// The name of the match that the sums are for.
std::string_view match_of(std::string_view text) {
    while (!text.empty())
        if (const std::string_view line = next_line(text); line.starts_with(kMatchName)) return line.substr(kMatchName.size());
    return {};
}

std::string pay(std::string_view args, int today, std::string_view kept, Progress& p, std::string& match) {
    const std::string_view name = word(args);
    if (name.empty()) return "no match";
    if (whole<uint32_t>(word(args)) != kProtocol) return "another version";
    Bytes bytes;
    if (!read_hex(word(args), bytes)) return "no deeds";
    BitReader in(bytes);
    RoundDeeds deeds;
    if (kind_from_server(in) != FromServer::kDeeds || !read_deeds(in, deeds)) return "no deeds";
    if (name != match_of(kept)) p.begin_match();
    match = name;
    p.add(deeds, today);
    return {};
}

std::string open(std::string_view args, uint64_t chance, Progress& p) {
    if (!p.offer.empty()) return {};
    std::vector<std::string> carried;
    for (std::string_view w; !(w = word(args)).empty();) {
        const std::string weapon(w);
        if (find_weapon(weapon.c_str()) < 0 || carried.size() == size_t(kWeaponSlots) || std::find(carried.begin(), carried.end(), weapon) != carried.end()) return "no such weapons";
        carried.push_back(weapon);
    }
    if (carried.size() != size_t(kWeaponSlots)) return "not enough weapons";
    p.open_barrel(carried, chance);
    return p.offer.empty() ? "no barrel" : "";
}

std::string swap(std::string_view args, int today, Progress& p) {
    const int kind = find_poster(word(args));
    p.posters.hang(today);
    for (size_t i = 0; i < p.posters.small.size(); ++i)
        if (p.posters.small[i].kind == kind && p.posters.can_swap(int(i), today)) return p.posters.swap(int(i), today), "";
    return "not today";
}

}  // namespace

std::string obey(std::string_view order, std::string_view kept, const std::vector<Stranger>& strangers, std::string& why) {
    const std::string_view what = word(order);
    const auto today = whole<int>(word(order));
    const auto chance = whole<uint64_t>(word(order));
    if (!today || *today < 1 || !chance) return why = "an order needs a day and a chance", "";
    Progress p;
    std::string match;
    if (what != "new") {
        if (!kept.starts_with('#')) return why = "there is no account in this text", "";
        read_ledger(kept, p);
        match = match_of(kept);
    }

    why.clear();
    if (what == "new") p.posters.hang(*today);
    else if (what == "pay") why = pay(order, *today, kept, p, match);
    else if (what == "stranger") {
        if (p.strangers <= 0) why = "nobody is waiting";
        else p.choose_stranger(strangers, *chance);
    } else if (what == "meet") {
        if (p.meet_stranger().empty()) why = "nobody is waiting";
    } else if (what == "open") why = open(order, *chance, p);
    else if (what == "keep") {
        if (const auto which = whole<int>(word(order)); !which || p.keep(*which, *today) < 0) why = "there is nothing to keep";
    } else if (what == "wear") {
        if (const Badge b = find_badge(word(order)); p.has(b)) p.wear(b);
        else why = "not earned";
    } else if (what == "again") {
        if (!p.start_again(*today)) why = "not at the top";
    } else if (what == "posters") {
        p.posters.hang(*today);
        for (Poster& one : p.posters.small) one.stamped |= one.done();
        p.posters.big.stamped |= p.posters.big.kind >= 0 && p.posters.big.done();
    } else if (what == "swap") why = swap(order, *today, p);
    else why = "there is no such order";
    if (!why.empty()) return {};
    return to_ledger(p) + (match.empty() ? "" : std::string(kMatchName) + match + "\n");
}

// --- The match being played ---

std::string to_ledger(const Progress& p) {
    std::string out = to_text(p);
    const MatchPay& m = p.match;
    const auto line = [&](std::string_view name, std::initializer_list<int> numbers) {
        out += name;
        for (const int n : numbers) out += ' ' + std::to_string(n);
        out += '\n';
    };
    line("match-from", {m.level_before, m.xp_before});
    line("match-so-far", {m.total, m.rounds, m.hid, m.unseen, m.over, m.won});
    for (int i = 0; i < MatchPay::kLines; ++i)
        if (m.count[size_t(i)] || m.xp[size_t(i)]) line("match-line", {i, m.count[size_t(i)], m.xp[size_t(i)]});
    for (const int level : m.reached) line("match-level", {level});
    for (const Badge b : m.badges) out += std::string("match-badge ") + badge_kind(b).id + "\n";
    for (const PropGift& g : m.gifts) line("match-gift", {int(g.part), g.which});
    for (const Poster& one : m.posters)
        if (one.kind >= 0) line(std::string("match-poster ") + poster_table()[size_t(one.kind)].id, {one.at, one.stamped});
    for (const auto& [what, level] : m.mastery_before) line("match-skill " + what, {level});
    for (const auto& [weapon, catches] : m.with) line("match-with " + weapon, {catches});
    return out;
}

void read_ledger(std::string_view text, Progress& p) {
    read_text(text, p);
    MatchPay& m = p.match;
    while (!text.empty()) {
        std::string_view line = next_line(text);
        const std::string_view name = word(line);
        if (name == "match-from") m.level_before = std::clamp(number(line), 1, kTopLevel), m.xp_before = number(line);
        else if (name == "match-so-far") {
            m.total = number(line), m.rounds = number(line), m.hid = number(line), m.unseen = number(line);
            m.over = number(line) != 0, m.won = number(line) != 0;
        } else if (name == "match-line") {
            if (const int i = number(line); i < MatchPay::kLines) m.count[size_t(i)] = number(line), m.xp[size_t(i)] = whole<int>(word(line)).value_or(0);  // Some take XP away.
        } else if (name == "match-level") m.reached.push_back(std::clamp(number(line), 1, kTopLevel));
        else if (name == "match-badge") {
            if (const Badge b = find_badge(word(line)); b < Badge::kCount) m.badges.push_back(b);
        } else if (name == "match-gift") {
            if (const int part = number(line), which = number(line); part < kPropParts && which < int(prop_parts(PropPart(part)).size())) m.gifts.push_back({PropPart(part), which});
        } else if (name == "match-poster") {
            if (Poster one{.kind = find_poster(word(line))}; one.kind >= 0) one.at = number(line), one.stamped = number(line) != 0, m.posters.push_back(one);
        } else if (name == "match-skill") {
            const std::string what(word(line));
            m.mastery_before[what] = std::clamp(number(line), 1, kTopMastery);
        } else if (name == "match-with") {
            const std::string what(word(line));
            m.with[what] = number(line);
        }
    }
}

}  // namespace ph
