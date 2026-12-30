// Checks on what a round counts for, and on XP, levels, barrels and skins. Run with: ctest --test-dir build -R progress
#include <algorithm>
#include <cmath>
#include <set>

#include "bot_match.h"
#include "check.h"
#include "net/client.h"
#include "net/local_link.h"
#include "net/server.h"
#include "progress/progress.h"
#include "ui/catalogue.h"

using namespace ph;

namespace {

constexpr int kMonday = 4;                             // 5 January 1970.

RoundDeeds nothing_special(int people = 2) { return {.round = 1, .people = uint8_t(people), .took_part = true}; }
uint8_t rifle() { return uint8_t(find_weapon("ak-47")); }
int sum(const MatchPay& m) {
    int all = 0;
    for (int xp : m.xp) all += xp;
    return all;
}

// --- Counting ---

// The same as the score, whatever happens in a match.
void deeds_agree_with_the_score() {
    Rules rules;
    rules.team_size = 4, rules.hiding_seconds = 8, rules.hunt_seconds = 70, rules.frenzy_seconds = 20;
    int catches = 0, helped = 0, escapes = 0, decoys = 0;
    for (uint32_t seed = 1; seed <= 2; ++seed) {
        BotMatch g(rules, seed, 0.7f);
        DeedWatcher deeds;
        struct Sum {
            int catches = 0, survived = 0, hidden = 0, won = 0, rounds = 0;
            bool match_won = false;
        };
        std::array<Sum, kMaxPlayers> all;
        int rounds = 0;
        for (long t = 0; t < 60 * 60 * 30 && g.match.round().stage != Stage::kMatchOver; ++t) {
            std::array<Input, kMaxPlayers> inputs;
            for (size_t i = 0; i < g.bots.size(); ++i) inputs[i] = g.bots[i].think(g.match, int(i));
            g.match.step(inputs);
            deeds.watch(g.match, inputs, 0);
            if (!deeds.round_ended()) continue;
            ++rounds;
            for (int i = 0; i < kMaxPlayers; ++i) {
                const RoundDeeds& d = deeds.deeds(i);
                CHECK(d.round == g.match.round().round && d.match_over == (g.match.round().stage == Stage::kMatchOver), "round %d of player %d", d.round, i);
                CHECK(d.took_part == g.match.players()[size_t(i)].present, "player %d %s", i, d.took_part ? "is not there" : "did nothing");
                CHECK(d.weapons.empty() || g.match.players()[size_t(i)].actor.team == Team::kHunters, "a Prop caught somebody");
                Sum& s = all[size_t(i)];
                for (const WeaponDeeds& w : d.weapons) {
                    s.catches += w.catches, helped += w.helped;
                    CHECK(w.catches + w.helped > 0 && w.clean <= w.catches, "an odd line");
                }
                s.survived += d.survived, s.hidden += d.seconds_hidden, s.won += d.won, ++s.rounds, s.match_won = d.match_won;
                escapes += d.escapes, decoys += d.decoys_shot;
            }
        }
        const RoundState& r = g.match.round();
        CHECK(r.stage == Stage::kMatchOver && rounds == r.round, "%d of %d rounds", rounds, r.round);
        int popped = 0;
        for (int i = 0; i < kMaxPlayers; ++i) {
            const Player& p = g.match.players()[size_t(i)];
            const Sum& s = all[size_t(i)];
            if (!p.present) continue;
            CHECK(s.catches == p.score.pops && s.survived == p.score.rounds_survived && std::abs(s.hidden - p.score.ticks_survived / kStepsPerSecond) <= rounds, "player %d: %d catches of %d, %d rounds of %d, %d s of %d", i, s.catches, p.score.pops, s.survived, p.score.rounds_survived, s.hidden, p.score.ticks_survived / kStepsPerSecond);
            CHECK(s.won == r.wins[p.side] && s.match_won == (r.match_winner == p.side), "player %d won %d of %d", i, s.won, r.wins[p.side]);
            popped += p.score.decoys_popped, catches += s.catches;
        }
        CHECK(decoys == popped, "%d decoys of %d", decoys, popped);
        decoys = 0;
    }
    CHECK(catches > 12 && helped > 2 && escapes > 0, "%d catches, %d helped, %d escapes", catches, helped, escapes);
}

// Whoever leaves the game alone gets nothing for it.
void who_does_nothing_took_no_part() {
    Rules rules;
    rules.team_size = 1, rules.waiting_seconds = 0.1f, rules.hiding_seconds = 5, rules.hunt_seconds = 20, rules.frenzy_seconds = 5;
    Match match(make_plaza(), rules, 5);
    match.add_player("Hunter"), match.add_player("Prop");
    match.start_early = true;
    DeedWatcher deeds;
    std::array<Input, kMaxPlayers> in;
    int began = 0;
    for (int t = 0; t < 60 * 60 && !deeds.round_ended(); ++t) {
        if (match.round().stage == Stage::kHiding) in[0].forward = ++began <= 200 ? 127 : 0;
        match.step(in);
        deeds.watch(match, in, 2);
    }
    CHECK(deeds.round_ended() && deeds.deeds(0).took_part && !deeds.deeds(1).took_part, "the Hunter walked and the Prop did not");
    CHECK(deeds.deeds(1).survived && deeds.deeds(1).won && deeds.deeds(1).seconds_hidden == 20 && deeds.deeds(1).people == 2, "%d s", deeds.deeds(1).seconds_hidden);
    Progress p;
    p.add(deeds.deeds(1), kMonday);
    CHECK(p.match.total == 0 && p.xp == 0 && p.level == 1, "%d XP for nothing", p.match.total);
}

// Each player hears what they did themselves, and also what they missed while their connection was gone.
void everyone_hears_their_own() {
    LocalNetwork network;
    ServerOptions options;
    options.rules.team_size = 2, options.rules.waiting_seconds = 0.1f, options.rules.hiding_seconds = 4, options.rules.hunt_seconds = 12, options.rules.frenzy_seconds = 4;
    options.rules.round_over_seconds = 1, options.rules.last_catch_seconds = 0;
    Server server(network.server(), options);
    DeedWatcher also;                                  // Of our own, to compare with.
    std::unique_ptr<Client> clients[2];
    for (int i = 0; i < 2; ++i) {
        Hello hello;
        hello.name = i ? "Second" : "First", hello.level = uint8_t(7 + i);
        clients[i] = std::make_unique<Client>(network.join(), hello);
    }
    std::vector<RoundDeeds> heard[2];
    int ended = 0;
    uint64_t token = 0;
    for (int t = 0; t < 60 * 200 && server.match().round().stage != Stage::kMatchOver; ++t) {
        network.advance(1.0 / 60);
        server.step();
        if (t == 30)
            for (auto& c : clients) {
                Wish wish;
                wish.ready = true, wish.level = 7;
                c->wish(wish);
            }
        for (const Event& e : server.match().events()) ended += e.what == What::kStageBegan && (Stage(e.detail) == Stage::kRoundOver || Stage(e.detail) == Stage::kMatchOver);
        for (int i = 0; i < 2; ++i) {
            if (!clients[i]) continue;
            clients[i]->advance(1.0 / 60, [&] {
                Input in;
                in.forward = 100, in.yaw = uint16_t(t * 40);
                return in;
            });
            for (const RoundDeeds& d : clients[i]->take_deeds()) heard[i].push_back(d);
        }
        // The second one is away while the second round ends.
        if (ended == 1 && clients[1] && server.match().round().stage == Stage::kHunt) token = clients[1]->token(), clients[1].reset();
        if (ended == 2 && !clients[1]) {
            Hello hello;
            hello.name = "Second", hello.token = token;
            clients[1] = std::make_unique<Client>(network.join(), hello);
        }
    }
    for (int t = 0; t < 30; ++t) {
        network.advance(1.0 / 60);
        server.step();
        for (int i = 0; i < 2; ++i) {
            clients[i]->advance(1.0 / 60, [] { return Input{}; });
            for (const RoundDeeds& d : clients[i]->take_deeds()) heard[i].push_back(d);
        }
    }
    const RoundState& r = server.match().round();
    CHECK(r.stage == Stage::kMatchOver && ended == r.round, "%d rounds of %d", ended, r.round);
    for (int i = 0; i < 2; ++i) {
        CHECK(int(heard[i].size()) == r.round, "player %d heard of %zu rounds of %d", i, heard[i].size(), r.round);
        const Player& p = server.match().players()[size_t(clients[i]->player())];
        int won = 0, survived = 0;
        for (size_t n = 0; n < heard[i].size(); ++n) {
            const RoundDeeds& d = heard[i][n];
            CHECK(d.round == n + 1 && d.took_part && d.people == (i == 0 && n == 1 ? 1 : n == 1 ? 1 : 2), "round %d of player %d: %d people", d.round, i, d.people);
            won += d.won, survived += d.survived;
        }
        CHECK(won == r.wins[p.side] && survived == p.score.rounds_survived && !heard[i].empty() && heard[i].back().match_over && heard[i].back().match_won == (r.match_winner == p.side), "player %d", i);
    }
    CHECK(clients[0]->roster()[size_t(clients[0]->player())].level == 7, "the level is not in the roster");
    for (const RosterRow& row : clients[0]->roster()) CHECK(!row.bot || row.level == 0, "a computer player has a level");
}

// --- XP ---

void levels_take_more_and_more() {
    CHECK(xp_to_next(1) == 1000 && xp_to_next(39) == 46600, "%d and %d", xp_to_next(1), xp_to_next(39));
    int all = 0;
    for (int l = 1; l < kTopLevel; ++l) {
        all += xp_to_next(l);
        CHECK(l == 1 || xp_to_next(l) > xp_to_next(l - 1), "level %d", l);
    }
    CHECK(all == 700200, "%d XP to the top", all);
}

void a_round_pays_by_what_was_done() {
    RoundDeeds hunt = nothing_special();
    hunt.won = true;
    hunt.weapons = {{rifle(), 2, 1, 1}, {uint8_t(find_weapon("glock-18")), 1, 0, 1}};
    Progress p;
    p.week = 1, p.week_xp = Week::kDouble;             // Without the bonus.
    p.add(hunt, kMonday);
    CHECK(p.match.total == 50 + 25 + 3 * 75 + 40 + 2 * 20 && p.xp == p.match.total && sum(p.match) == p.match.total, "%d XP", p.match.total);
    CHECK(p.weapon_xp["ak-47"] == 2 * 75 + 40 + 20 && p.weapon_xp["glock-18"] == 3 * 95, "%d and %d with the weapons", p.weapon_xp["ak-47"], p.weapon_xp["glock-18"]);

    // Seconds hidden carry over to the next round.
    RoundDeeds hide = nothing_special();
    hide.round = 2, hide.seconds_hidden = 100, hide.survived = true, hide.escapes = 1, hide.decoys_shot = 2;
    const int before = p.match.total;
    p.add(hide, kMonday);
    CHECK(p.match.total - before == 50 + 3 * 15 + 100 + 50 + 50 && p.hiding_xp == 45, "%d XP", p.match.total - before);
    hide.round = 4;
    p.add(hide, kMonday);
    CHECK(p.match.count[MatchPay::kHidden] == 200 && p.match.xp[MatchPay::kHidden] == 6 * 15, "%d s, %d XP", p.match.count[MatchPay::kHidden], p.match.xp[MatchPay::kHidden]);

    // Against computer players it is half of that.
    Progress alone;
    alone.week = 1, alone.week_xp = Week::kDouble;
    hunt.people = 1;
    alone.add(hunt, kMonday);
    CHECK(alone.match.total == (50 + 26 + 225 + 40 + 40) / 2 + 1 && sum(alone.match) == alone.match.total, "%d XP against computer players", alone.match.total);

    // Nobody gets rich in one round.
    RoundDeeds great = nothing_special();
    great.weapons = {{rifle(), 9, 0, 9}};
    Progress g;
    g.week = 1, g.week_xp = Week::kDouble;
    g.add(great, kMonday);
    CHECK(g.match.total == Pay::kMostInRound && g.match.xp[MatchPay::kRoundLimit] < 0 && sum(g.match) == g.match.total, "%d XP in one round", g.match.total);
}

void the_first_match_reaches_level_2() {
    Progress p;
    RoundDeeds d = nothing_special(1);
    p.add(d, kMonday);
    CHECK(p.level == 1 && p.match.total == 50 && p.barrels == 0, "level %d after a round", p.level);
    d.round = 2, d.match_over = true;
    p.add(d, kMonday);
    CHECK(p.level == 2 && p.xp == 0 && p.barrels == 1 && p.matches == 1 && p.match.over && p.match.reached == std::vector<int>{2} && sum(p.match) == p.match.total && p.match.total == 1000, "level %d with %d XP and %d barrels", p.level, p.xp, p.barrels);
    // The next match begins anew, and gets no such help.
    d.round = 1;
    p.add(d, kMonday);
    CHECK(p.level == 2 && p.match.level_before == 2 && p.match.total == 50 && p.match.rounds == 1, "level %d, %d XP", p.level, p.match.total);
    // Winning counts at the very end only, and not for somebody who was never there.
    Progress idle;
    d.took_part = false, d.match_won = true;
    idle.add(d, kMonday);
    CHECK(idle.match.total == 0 && idle.matches == 0 && idle.level == 1, "%d XP for nothing", idle.match.total);
}

void a_week_begins_with_double_xp() {
    Progress p;
    p.level = 30;
    RoundDeeds d = nothing_special();
    d.weapons = {{rifle(), 6, 0, 0}};                  // 500 XP.
    for (int i = 0; i < 9; ++i) p.add(d, kMonday);
    CHECK(p.week_xp == 4500 && p.match.xp[MatchPay::kDouble] == 4500 && p.doubled_left(kMonday) == 500, "%d left", p.doubled_left(kMonday));
    p.week_xp = 4800;
    p.begin_match(), p.add(d, kMonday + 6);
    CHECK(p.match.total == 700 && p.match.xp[MatchPay::kDouble] == 200 && p.doubled_left(kMonday + 6) == 0, "%d XP across the end of it", p.match.total);
    p.week_xp = 24900;
    p.begin_match(), p.add(d, kMonday + 6);
    CHECK(p.match.total == 100 + 100 && p.match.xp[MatchPay::kLongWeek] == -300 && sum(p.match) == p.match.total, "%d XP across the limit", p.match.total);
    p.begin_match(), p.add(d, kMonday + 6);
    CHECK(p.match.total == 125, "%d XP after a long week", p.match.total);
    CHECK(p.doubled_left(kMonday + 7) == Week::kDouble, "nothing doubled on the next Monday");
    p.begin_match(), p.add(d, kMonday + 7);
    CHECK(p.match.total == 1000 && p.week_xp == 500, "%d XP on the next Monday", p.match.total);
    // Setting the clock back does not bring the bonus back.
    p.week_xp = Week::kDouble;
    p.begin_match(), p.add(d, kMonday);
    CHECK(p.match.total == 500, "%d XP with the clock set back", p.match.total);
}

// Nobody knows who comes next, the rare ones tend to come late, and nobody comes twice.
void hunters_are_a_surprise() {
    const std::vector<Stranger> all = {{"a", Rarity::kCommon}, {"b", Rarity::kFine}, {"c", Rarity::kRare}, {"d", Rarity::kLegendary}};
    std::map<std::string, int> first;
    constexpr int kPlayers = 20000;
    for (int i = 0; i < kPlayers; ++i) {
        Progress p;
        for (int level = kFirstStranger; p.hunters.size() < all.size(); level += kStrangerEvery) {
            if (i % 100 && !p.hunters.empty()) break;
            CHECK(stranger_at(level) && p.meet_stranger().empty(), "somebody came without a barrel");
            ++p.strangers;
            p.choose_stranger(all, uint64_t(i * 31 + level));
            const std::string who = p.stranger;
            p.choose_stranger(all, uint64_t(level));  // Coming back later does not change who it is.
            Progress saved;
            read_text(to_text(p), saved);
            CHECK(!who.empty() && !p.met(who) && p.stranger == who && saved.stranger == who && saved.strangers == 1 && saved.hunters == p.hunters, "'%s' was lost", who.c_str());
            CHECK(p.meet_stranger() == who && p.met(who) && p.waiting() == 0, "'%s' did not come", who.c_str());
        }
        ++first[p.hunters[0]];
        if (i % 100) continue;
        ++p.strangers;
        p.choose_stranger(all, 5);
        CHECK(p.stranger.empty() && p.strangers == 0 && p.barrels == 1, "whoever knows everybody gets skins");
    }
    const auto share = [&](const char* id) { return float(first[id]) / kPlayers; };
    CHECK(std::fabs(share("a") - 0.55f) < 0.02f && std::fabs(share("b") - 0.3f) < 0.02f && std::fabs(share("c") - 0.12f) < 0.015f && std::fabs(share("d") - 0.03f) < 0.01f, "%.3f %.3f %.3f %.3f", share("a"), share("b"), share("c"), share("d"));
    CHECK(!stranger_at(5) && stranger_at(10) && !stranger_at(12) && stranger_at(25) && !stranger_at(30), "levels");
}

void barrels_come_with_levels() {
    Progress p;
    p.week = 1, p.week_xp = Week::kDouble, p.matches = 1;
    RoundDeeds d = nothing_special();
    d.weapons = {{rifle(), 7, 0, 0}};
    std::vector<int> levels;
    int now = 0;
    for (int i = 0; i < 100000 && p.level < kTopLevel; ++i) {
        p.week_xp = Week::kDouble;
        p.add(d, kMonday);
        if (p.barrels != now) levels.push_back(p.level), now = p.barrels;
        CHECK(p.xp >= 0 && (p.level == kTopLevel || p.xp < xp_to_next(p.level)) && p.part() >= 0 && p.part() <= 1, "%d XP at level %d", p.xp, p.level);
    }
    CHECK((levels == std::vector<int>{2, 5, 10, 15, 20, 25, 30, 35}) && p.golden == 1 && p.level == kTopLevel, "%zu barrels, %d golden", levels.size(), p.golden);
    CHECK(p.waiting() == 13 && p.strangers == 4 && p.part() == 1, "%d waiting", p.waiting());
}

// --- Barrels ---

const std::vector<std::string> kCarried = {"mp5", "glock-18", "karambit"};

void every_look_has_its_place() {
    const std::set<std::string> later = {"maestro", "night-watch", "alley-tag"};
    int counts[int(Rarity::kCount) + 1] = {};
    for (const Finish& f : finish_table()) {
        const Rarity r = rarity_of(f.id);
        ++counts[int(r)];
        CHECK((r == Rarity::kCount) == later.contains(f.id), "%s is %s", f.id, r == Rarity::kCount ? "in no barrel" : rarity_name(r));
    }
    for (const Glove& g : glove_table()) CHECK(rarity_of(g.id) == Rarity::kLegendary, "%s", g.id);
    CHECK(counts[0] == 6 && counts[1] == 6 && counts[2] == 4 && counts[3] == 2 && rarity_of("gloves") == Rarity::kCount && rarity_of("") == Rarity::kCount, "%d, %d, %d, %d", counts[0], counts[1], counts[2], counts[3]);
}

void barrels_hold_what_they_should() {
    int looks[int(Rarity::kCount)] = {}, conditions[kConditionCount] = {}, longest = 0, free = 0;
    for (int n = 0; n < 4000; ++n) {
        Progress p;
        p.barrels = 1, p.since_legendary = n % 21;
        p.open_barrel(kCarried, uint64_t(n) * 7919 + 1);
        CHECK(p.offer.size() == 3 && p.barrels == 0 && p.items.empty() && p.waiting() == 1, "%zu skins", p.offer.size());
        std::set<std::string> different;
        int fine = 0, carried = 0, legendary = 0;
        for (const Item& i : p.offer) {
            const Rarity r = rarity_of(i.look);
            CHECK(r != Rarity::kCount && (i.weapon.empty() ? find_glove(i.look) >= 0 : find_weapon(i.weapon.c_str()) >= 0 && find_finish(i.look) >= 0), "%s on %s", i.look.c_str(), i.weapon.c_str());
            CHECK(i.wear >= 0 && i.wear < 1 && i.pattern >= 0 && i.pattern < 1000, "wear %f, pattern %d", double(i.wear), i.pattern);
            different.insert(i.weapon + " " + i.look);
            fine += r >= Rarity::kFine, legendary += r == Rarity::kLegendary;
            carried += i.weapon.empty() || std::find(kCarried.begin(), kCarried.end(), i.weapon) != kCarried.end();
            if (n % 21 < 19) ++looks[int(r)], ++free;
            ++conditions[condition_of(i.wear)];
        }
        CHECK(different.size() == 3 && fine >= 1 && carried >= 1, "%zu different, %d fine, %d carried", different.size(), fine, carried);
        CHECK(n % 21 < 19 || legendary, "no Legendary after %d barrels", n % 21);
        CHECK(p.since_legendary == (legendary ? 0 : n % 21 + 1), "%d", p.since_legendary);
        longest = max(longest, p.since_legendary);
    }
    CHECK(longest < 20, "%d barrels without a Legendary skin", longest);
    // Two of three are drawn from everything, and one from Fine up.
    const float all = float(free), common = float(looks[0]) / all, rare = float(looks[2]) / all, legendary = float(looks[3]) / all;
    CHECK(std::fabs(common - 2 * 0.55f / 3) < 0.02f && std::fabs(rare - (2 * 0.12f + 0.12f / 0.45f) / 3) < 0.02f && std::fabs(legendary - (2 * 0.03f + 0.03f / 0.45f) / 3) < 0.01f, "%.3f common, %.3f rare, %.3f legendary", double(common), double(rare), double(legendary));
    const float expected[] = {0.10f, 0.25f, 0.45f, 0.20f};
    for (int c = 0; c < kConditionCount; ++c) CHECK(std::fabs(float(conditions[c]) / 12000 - expected[c]) < 0.02f, "%s: %d of 12000", kConditions[c].name, conditions[c]);

    // The one for the last level has nothing but the best.
    for (int n = 0; n < 200; ++n) {
        Progress p;
        p.golden = 1, p.barrels = 1;
        p.open_barrel(kCarried, uint64_t(n) + 5);
        CHECK(p.golden == 0 && p.barrels == 1, "the golden one comes first");
        for (const Item& i : p.offer) CHECK(rarity_of(i.look) >= Rarity::kRare, "%s in a golden barrel", i.look.c_str());
    }
}

void keeping_one() {
    Progress p;
    p.barrels = 2;
    p.open_barrel(kCarried, 11);
    const std::vector<Item> offer = p.offer;
    p.open_barrel(kCarried, 12);
    CHECK(p.offer == offer && p.barrels == 1, "another barrel opened before a skin was kept");
    CHECK(p.keep(3, 9) == -1 && p.keep(-1, 9) == -1 && p.items.empty(), "there is no fourth skin");
    CHECK(p.keep(1, 9) == 0 && p.offer.empty() && p.items.size() == 1 && p.items[0].look == offer[1].look && p.items[0].day == 9 && p.waiting() == 1, "%zu skins", p.items.size());
    CHECK(p.owns(offer[1].weapon, offer[1].look, offer[1].wear) && !p.owns(offer[0].weapon, offer[0].look, offer[0].wear) && !p.owns(offer[1].weapon, offer[1].look, offer[1].wear + 0.01f), "owns the wrong ones");
    // Never one that is no better than what the player has.
    Progress rich;
    for (int n = 0; n < 600; ++n) {
        rich.barrels = 1;
        rich.open_barrel(kCarried, uint64_t(n) * 31 + 7);
        for (const Item& o : rich.offer)
            for (const Item& i : rich.items) CHECK(i.weapon != o.weapon || i.look != o.look || o.wear < i.wear, "%s on %s again, %.4f after %.4f", o.look.c_str(), o.weapon.c_str(), double(o.wear), double(i.wear));
        rich.keep(n % 3, n);
    }
    // And somebody who has everything still gets three.
    Progress full;
    for (const Weapon& w : weapon_table())
        for (const Finish& f : finish_table()) full.items.push_back({w.id, f.id, 0, 0, 0});
    for (const Glove& g : glove_table()) full.items.push_back({"", g.id, 0, 0, 0});
    full.barrels = 1;
    full.open_barrel(kCarried, 3);
    CHECK(full.offer.size() == 3, "%zu skins", full.offer.size());
    // Without a barrel there is nothing.
    Progress none;
    none.open_barrel(kCarried, 3);
    CHECK(none.offer.empty() && none.barrels == 0, "a skin out of nowhere");
}

void it_is_all_saved() {
    Progress p;
    RoundDeeds d = nothing_special();
    d.match_over = true, d.weapons = {{rifle(), 5, 1, 2}};
    for (int i = 0; i < 40; ++i) p.add(d, kMonday + i);
    for (int i = 0; i < 3; ++i) p.barrels += 1, p.open_barrel(kCarried, uint64_t(i) + 77), p.keep(i, 20000 + i);
    p.barrels += 1, p.open_barrel(kCarried, 5);
    p.golden = 1;
    Progress q;
    q.everything = true;
    read_text(to_text(p), q);
    CHECK(q.level == p.level && q.xp == p.xp && q.week == p.week && q.week_xp == p.week_xp && q.matches == p.matches && q.barrels == p.barrels && q.golden == 1 && q.since_legendary == p.since_legendary && q.hiding_xp == p.hiding_xp, "numbers differ");
    CHECK(q.weapon_xp == p.weapon_xp && !q.weapon_xp.empty() && q.items == p.items && q.items.size() == 3 && q.offer == p.offer && q.offer.size() == 3 && q.everything, "skins differ");
    CHECK(to_text(q) == to_text(p), "it is written differently");

    // Nonsense does no harm, and skins from a newer version stay.
    read_text("level 900\nxp -5\nbarrels x\nweek-xp 99999999999999\nitem\nitem ak-47\nitem ../x ruby 0.1 5 5\nitem railgun moonlight 7 4000 -3\nweapon-xp A 5\nhello\n\nlevel", q);
    CHECK(q.level == 1 && q.xp == 0 && q.barrels == 0 && q.items.size() == 1 && q.items[0].weapon == "railgun" && q.items[0].wear == 1 && q.items[0].pattern == 999 && q.weapon_xp.empty(), "level %d, %zu skins", q.level, q.items.size());
    read_text("", q);
    CHECK(q.level == 1 && q.items.empty(), "nothing is not a new player");
}

}  // namespace

int main() {
    deeds_agree_with_the_score();
    who_does_nothing_took_no_part();
    everyone_hears_their_own();
    levels_take_more_and_more();
    a_round_pays_by_what_was_done();
    the_first_match_reaches_level_2();
    a_week_begins_with_double_xp();
    barrels_come_with_levels();
    hunters_are_a_surprise();
    every_look_has_its_place();
    barrels_hold_what_they_should();
    keeping_one();
    it_is_all_saved();
    return report();
}
