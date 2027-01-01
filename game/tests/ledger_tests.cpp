// Checks on what an account is paid and given by a service. Run with: ctest --test-dir build -R ledger
#include <string>

#include "check.h"
#include "net/client.h"
#include "net/local_link.h"
#include "net/server.h"
#include "progress/ledger.h"

using namespace ph;

namespace {

constexpr int kToday = 20819;
const std::vector<Stranger> kStrangers = {{"strongman", Rarity::kCommon}, {"lookout", Rarity::kFine}};

std::string day_and_chance() { return " " + std::to_string(kToday) + " 90210 "; }

std::string pay_order(const std::string& match, const RoundDeeds& d) {
    std::string hex;
    for (const uint8_t byte : write_deeds(d)) hex += "0123456789abcdef"[byte >> 4], hex += "0123456789abcdef"[byte & 15];
    return "pay" + day_and_chance() + match + " " + std::to_string(kProtocol) + " " + hex;
}

struct Account {
    std::string text;
    bool obey(const std::string& what, const std::string& args = "") { return order(what + day_and_chance() + args); }
    bool order(const std::string& line) {
        std::string why;
        std::string next = ph::obey(line, text, kStrangers, why);
        CHECK(next.empty() != why.empty(), "'%s': neither done nor refused", line.c_str());
        if (!next.empty()) text = std::move(next);
        return why.empty();
    }
    Progress read() const {
        Progress p;
        read_ledger(text, p);
        return p;
    }
};

RoundDeeds good_round(int round, bool last) {
    RoundDeeds d{.round = uint8_t(round), .people = 4, .took_part = true, .won = true, .match_over = last, .match_won = last};
    if (round % 2) d.weapons = {{uint8_t(find_weapon("karambit")), 2, 0, 1}, {uint8_t(find_weapon("ak-47")), 2, 1, 2}}, d.feats = 1 << int(Badge::kQuickDraw);
    else d.hid = d.survived = true, d.seconds_hidden = 100, d.escapes = 2, d.decoys_shot = 1, d.feats = 1 << int(Badge::kGhost);
    return d;
}

// Written down and read again after every round, it comes to the same as in one go.
void rounds_add_up() {
    Account a;
    CHECK(a.obey("new") && a.read().level == 1 && a.read().posters.small.size() == 1, "a new account");
    Progress whole = a.read();
    for (int match = 0; match < 6; ++match) {
        for (int round = 1; round <= 4; ++round) {
            CHECK(a.order(pay_order("match:" + std::to_string(match), good_round(round, round == 4))), "round %d was not paid", round);
            whole.add(good_round(round, round == 4), kToday);
            CHECK(a.text.starts_with(to_ledger(whole)), "round %d of match %d:\n%s\n%s", round, match, a.text.c_str(), to_ledger(whole).c_str());
            CHECK(to_ledger(a.read()) == to_ledger(whole), "round %d of match %d is not read as it was written", round, match);
        }
    }
    CHECK(whole.level > 5 && whole.match.over && whole.match.total > 1000 && !whole.match.reached.empty() && whole.has(Badge::kCloseShave) && whole.has(Badge::kGhost), "level %d, %d XP", whole.level, whole.match.total);
    // Somebody who left a match before its end begins the next one from nothing.
    CHECK(a.order(pay_order("left:1", good_round(1, false))) && a.order(pay_order("other:1", good_round(2, false))) && a.read().match.rounds == 1, "%d rounds", a.read().match.rounds);
    CHECK(a.order(pay_order("other:1", good_round(3, false))) && a.read().match.rounds == 2, "%d rounds", a.read().match.rounds);
}

void orders_are_checked() {
    Account a;
    CHECK(!a.obey("keep", "0"), "there is no account yet");
    a.obey("new");
    const std::string fresh = a.text;
    for (const char* order : {"open 20819 1 ak-47 glock-18 karambit", "open 20819 1", "keep 20819 1 0", "meet 20819 1", "stranger 20819 1", "again 20819 1", "wear 20819 1 quick-draw", "swap 20819 1 nothing", "steal 20819 1", "new", "", "open x 1", "pay 20819 1 m 1 00",
                              "pay 20819 1 m"})
        CHECK(!a.order(order) && a.text == fresh, "'%s' was done", order);
    const std::string round = pay_order("m:1", good_round(1, false));
    CHECK(!a.order(round + "0") && !a.order(round.substr(0, round.size() - 6)) && a.text == fresh, "half a round was paid");

    Progress rich = a.read();
    rich.barrels = 2, rich.strangers = 1, rich.level = kTopLevel, rich.badge_days[size_t(Badge::kFox)] = 5;
    a.text = to_ledger(rich);
    CHECK(!a.obey("open", "ak-47 glock-18") && !a.obey("open", "ak-47 ak-47 karambit") && !a.obey("open", "ak-47 glock-18 spoon"), "opened with the wrong weapons");
    CHECK(a.obey("open", "ak-47 glock-18 karambit") && a.read().offer.size() == 3 && a.read().barrels == 1, "no barrel");
    const std::string offer = a.text;
    CHECK(a.obey("open", "ak-47 glock-18 karambit") && a.text == offer, "asked twice, it opened another");
    CHECK(!a.obey("keep", "3") && !a.obey("keep", "-1") && a.obey("keep", "2") && a.read().items.size() == 1 && a.read().items[0].day == kToday && !a.obey("keep", "0"), "keeping one");
    CHECK(!a.obey("meet") && a.obey("stranger") && !a.read().stranger.empty() && a.obey("meet") && a.read().hunters.size() == 1 && !a.obey("meet"), "a Hunter");
    CHECK(a.obey("wear", badge_kind(Badge::kFox).id) && a.read().worn[0] == Badge::kFox, "a badge");
    CHECK(a.obey("again") && a.read().level == 1 && a.read().climbs() == 1 && !a.obey("again"), "from the top");
    const int kind = a.read().posters.small[0].kind;
    CHECK(a.obey("swap", poster_table()[size_t(kind)].id) && a.read().posters.small[0].kind != kind && !a.obey("swap", poster_table()[size_t(a.read().posters.small[0].kind)].id), "a swapped poster");
    Progress done = a.read();
    done.posters.small[0].at = 1'000'000;
    a.text = to_ledger(done);
    CHECK(a.obey("posters") && a.read().posters.small[0].stamped && !a.read().posters.big.stamped, "stamps");
}

// Says who plays for which account: the first to join for the first, and so on.
class Vouching : public ServerLink {
public:
    Vouching(ServerLink& link, std::vector<uint64_t> accounts) : link_(link), accounts_(std::move(accounts)) {}
    void receive(std::vector<Happening>& out) override { link_.receive(out); }
    void send(PeerId peer, const Bytes& bytes, Delivery delivery) override { link_.send(peer, bytes, delivery); }
    void drop(PeerId peer) override { link_.drop(peer); }
    int ping_ms(PeerId peer) const override { return link_.ping_ms(peer); }
    uint64_t account(PeerId peer) const override {
        if (std::find(seen_.begin(), seen_.end(), peer) == seen_.end()) seen_.push_back(peer);
        const size_t place = size_t(std::find(seen_.begin(), seen_.end(), peer) - seen_.begin());
        return place < accounts_.size() ? accounts_[place] : 0;
    }

private:
    ServerLink& link_;
    std::vector<uint64_t> accounts_;
    mutable std::vector<PeerId> seen_;
};

void the_server_says_who_earned_what() {
    LocalNetwork network;
    ServerOptions options;
    options.rules.team_size = 2, options.rules.waiting_seconds = 0.1f, options.rules.hiding_seconds = 2, options.rules.hunt_seconds = 4, options.rules.frenzy_seconds = 2;
    options.rules.round_over_seconds = 1, options.rules.last_catch_seconds = 0;
    Vouching link(network.server(), {71, 0, 73, 73});  // The third one comes back as the fourth.
    Server server(link, options);
    std::vector<std::unique_ptr<Client>> people;
    const auto join = [&] {
        people.push_back(std::make_unique<Client>(network.join(), Hello{.name = "Somebody"}));
        return people.back().get();
    };
    std::vector<Server::Earned> all;
    const auto play = [&](auto&& until) {
        for (int t = 0; t < 60 * 120 && !until(); ++t) {
            network.advance(1.0 / 60);
            server.step();
            for (const Server::Earned& e : server.take_earned()) all.push_back(e);
            for (auto& p : people) {
                if (!p) continue;
                Wish wish;
                wish.ready = wish.rematch = true;
                p->wish(wish);
                p->advance(1.0 / 60, [] { return Input{}; });
            }
        }
    };
    const auto stage = [&] { return server.match().round().stage; };
    join(), play([&] { return server.people() == 1; }), join(), play([&] { return server.people() == 2; }), join();
    play([&] { return stage() == Stage::kHunt; });
    CHECK(server.people() == 3, "%d people", server.people());
    const int place = people[2]->player();
    people[2].reset();
    play([&] { return stage() == Stage::kRoundOver; });
    CHECK(all.size() == 2 && all[0].account == 71 && all[1].account == 73 && all[0].match == 1 && all[0].deeds.round == 1, "%zu after the first round", all.size());
    Client* back = join();                         // Their game has forgotten everything.
    play([&] { return stage() == Stage::kHiding && back->player() >= 0; });
    CHECK(server.people() == 3 && back->player() == place, "place %d instead of %d", back->player(), place);
    play([&] { return stage() == Stage::kMatchOver; });
    CHECK(all.size() == 2 * size_t(server.match().round().round) && all.back().deeds.match_over && all.back().match == 1, "%zu after the match", all.size());
    const size_t before = all.size();
    play([&] { return all.size() > before; });
    CHECK(all.back().match == 2 && all.back().deeds.round == 1, "match %d, round %d", all.back().match, all.back().deeds.round);
}

}  // namespace

int main() {
    rounds_add_up();
    orders_are_checked();
    the_server_says_who_earned_what();
    return report();
}
