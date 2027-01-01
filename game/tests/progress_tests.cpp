// Checks on what a round counts for, and on XP, levels, barrels and skins. Run with: ctest --test-dir build -R progress
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <set>
#include <sstream>

#include "bot_match.h"
#include "check.h"
#include "net/client.h"
#include "net/local_link.h"
#include "net/server.h"
#include "play/hunters.h"
#include "progress/barrels.h"
#include "progress/progress.h"
#include "ui/catalogue.h"

using namespace ph;

namespace {

const std::vector<std::string> kCarried = {"mp5", "glock-18", "karambit"};
const std::string kLevel(kFromLevel), kPosters(kFromPosters), kHides(kFromHiding);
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
    int feats[kBadges] = {};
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
                int caught = 0, clean = 0;
                for (const WeaponDeeds& w : d.weapons) caught += w.catches, clean += w.clean;
                for (int b = 0; b < kBadges; ++b) feats[b] += d.did(Badge(b));
                const RoundState& now = g.match.round();
                const bool of_props = d.did(Badge::kGhost) || d.did(Badge::kLastStanding) || d.did(Badge::kNerves) || d.did(Badge::kCloseCall);
                CHECK(d.hid == (g.match.players()[size_t(i)].present && g.match.players()[size_t(i)].actor.team == Team::kProps), "player %d hid", i);
                CHECK(!of_props || (d.survived && d.hid), "a feat of somebody who was caught");
                CHECK(!d.did(Badge::kQuickDraw) || caught >= 3, "quick with %d", caught);
                CHECK(!d.did(Badge::kBullseye) || (caught >= 3 && clean == caught), "sharp with %d of %d", clean, caught);
                CHECK(d.did(Badge::kPosse) == (caught == 4 && d.won), "%d catches alone", caught);
                CHECK(d.did(Badge::kLastStanding) == (d.survived && d.won && g.count_props() == 1), "last of %d", g.count_props());
                CHECK(!d.did(Badge::kLastSecond) || (now.winner == Team::kHunters && now.found_by == i && caught), "the last catch");
                CHECK(!d.did(Badge::kCloseCall) || g.match.players()[size_t(i)].actor.health <= 5, "not close");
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
    CHECK(feats[int(Badge::kGhost)] > 0 && feats[int(Badge::kBounty)] + feats[int(Badge::kFox)] + feats[int(Badge::kCloseShave)] + feats[int(Badge::kOldSchool)] == 0, "feats");
    if (std::getenv("FEATS"))
        for (int b = 0; b < kBadges; ++b) std::printf("%-20s %d\n", badge_kind(Badge(b)).name.c_str(), feats[b]);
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
        hello.name = i ? "Second" : "First", hello.honours = {.level = uint8_t(7 + i)};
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
                wish.ready = true, wish.honours = {.level = 7, .year = 27, .times = 2, .worn = {Badge::kFox, Badge::kCount, Badge::kQuickDraw}};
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
    const Honours shown{.level = 7, .year = 27, .times = 2, .worn = {Badge::kFox, Badge::kCount, Badge::kQuickDraw}};
    CHECK(clients[0]->roster()[size_t(clients[0]->player())].honours == shown, "the badges are not in the roster");
    for (const RosterRow& row : clients[0]->roster()) CHECK(!row.bot || row.honours == Honours(), "a computer player has a level");
}

// --- XP ---

void still_is_still() {
    // Two Props, of which one gets up in the middle of the hunt.
    Rules rules;
    rules.team_size = 2, rules.waiting_seconds = 0.1f, rules.hiding_seconds = 5, rules.hunt_seconds = 10, rules.frenzy_seconds = 3;
    Match match(make_plaza(), rules, 5);
    for (const char* name : {"Hunter", "Prop", "Hunter", "Prop"}) match.add_player(name);
    match.start_early = true;
    DeedWatcher deeds;
    std::array<Input, kMaxPlayers> in;
    int hunting = 0;
    for (int t = 0; t < 60 * 60 && !deeds.round_ended(); ++t) {
        const Stage stage = match.round().stage;
        hunting += stage == Stage::kHunt;
        for (int i = 0; i < 4; ++i) {
            in[size_t(i)].yaw = uint16_t(t * 50);      // Looking around is allowed.
            in[size_t(i)].forward = match.players()[size_t(i)].actor.team == Team::kProps && ((stage == Stage::kHiding && match.now() % 120 < 60 && match.round().stage_ends > match.now() + 60) || (i == 3 && hunting > 200 && hunting < 260)) ? 127 : 0;
        }
        match.step(in);
        deeds.watch(match, in, 4);
    }
    CHECK(deeds.round_ended() && deeds.deeds(1).survived && deeds.deeds(3).survived, "nobody was hunted");
    CHECK(deeds.deeds(1).did(Badge::kNerves) && !deeds.deeds(3).did(Badge::kNerves), "%d and %d", deeds.deeds(1).feats, deeds.deeds(3).feats);
    CHECK(deeds.deeds(1).did(Badge::kGhost) && deeds.deeds(3).did(Badge::kGhost) && !deeds.deeds(1).did(Badge::kLastStanding) && !deeds.deeds(0).feats, "nobody touched them");
}

// Three Hunters and three Props in an open field, of whom only the first Hunter does anything.
struct Range {
    static Map field() {
        Map m = make_plaza();
        m.solids = {m.solids[0]};
        return m;
    }
    static Rules rules() {
        Rules r;
        r.team_size = 3, r.waiting_seconds = 0.1f, r.hiding_seconds = 1, r.hunt_seconds = 60, r.frenzy_seconds = 5, r.last_catch_seconds = 0;
        return r;
    }
    Match match{field(), rules(), 7};
    DeedWatcher deeds;
    std::array<Input, kMaxPlayers> in;

    Range() {
        for (int i = 0; i < 6; ++i) match.add_player("Player");
        match.start_early = true;
        while (match.round().stage != Stage::kHunt) step();
        for (int i = 1; i < 6; i += 2) {
            prop(i).motion.position = {float(i * 2 - 6), 0, -8};
            CHECK(match.force_form(i, find_form("wine-barrel")), "no room");
            prop(i).health = 1;
        }
        match.players()[0].actor.motion.position = {0, 0, 4};
        for (int i = 2; i < 6; i += 2) match.players()[size_t(i)].actor.motion.position = {float(i * 2 - 6), 0, 9};
        step(30);
    }
    Actor& prop(int i) { return match.players()[size_t(i)].actor; }
    void step(int n = 1) {
        for (int i = 0; i < n && !deeds.round_ended(); ++i) {
            in[1].yaw = uint16_t(in[1].yaw + 50), in[5].yaw = in[1].yaw;
            match.step(in);
            deeds.watch(match, in, 6);
        }
    }
    void shoot(float3 at) {
        const float3 way = normalize(at - hunter_eye(match.players()[0].actor).at);
        in[0].set_look(std::atan2(-way.x, -way.z), std::asin(way.y));
        step(20);
        in[0].buttons = kFire;
        step(2);
        in[0].buttons = 0;
        step(10);
    }
    void shoot(int i) { shoot(prop(i).motion.position + float3(0, form_table()[size_t(prop(i).form)].size.y / 2, 0)); }
    bool did(int i, Badge b) const { return deeds.deeds(i).did(b); }
};

void hunters_do_feats() {
    {
        Range r;
        for (int i : {1, 3, 5}) r.shoot(i);
        CHECK(r.deeds.round_ended() && r.did(0, Badge::kQuickDraw) && r.did(0, Badge::kPosse) && r.did(0, Badge::kBullseye) && !r.did(0, Badge::kLastSecond) && !r.deeds.deeds(2).feats && !r.deeds.deeds(1).feats, "all at once: %d", r.deeds.deeds(0).feats);
    }
    {
        Range r;                                       // One shot goes nowhere, and the last catch is late.
        r.shoot({-3, 0, 0});
        r.shoot(1), r.shoot(3);
        while (r.match.round().round_ends - r.match.now() > 3 * kStepsPerSecond) r.step();
        r.shoot(5);
        CHECK(r.deeds.round_ended() && !r.did(0, Badge::kQuickDraw) && r.did(0, Badge::kPosse) && !r.did(0, Badge::kBullseye) && r.did(0, Badge::kLastSecond), "late: %d", r.deeds.deeds(0).feats);
        CHECK(r.deeds.deeds(0).late_catches == 1, "%d in the frenzy", r.deeds.deeds(0).late_catches);
    }
    {
        Range r;                                       // One of the Props stays, and only just.
        r.shoot(1), r.shoot(3);
        r.prop(5).health = 5;
        r.step(60 * 70);
        CHECK(r.deeds.round_ended() && !r.deeds.deeds(0).feats && r.did(5, Badge::kLastStanding) && r.did(5, Badge::kCloseCall) && r.did(5, Badge::kGhost) && !r.deeds.deeds(3).feats && r.deeds.deeds(1).hid && !r.deeds.deeds(1).survived, "%d and %d", r.deeds.deeds(0).feats, r.deeds.deeds(5).feats);
    }
}

// --- Badges ---

void badges_are_earned_once() {
    Progress p;
    RoundDeeds d = nothing_special();
    d.weapons = {{rifle(), 3, 0, 3}};
    d.feats = 1 << int(Badge::kQuickDraw) | 1 << int(Badge::kBullseye);
    p.add(d, 100);
    CHECK(p.has(Badge::kQuickDraw) && p.has(Badge::kBullseye) && !p.has(Badge::kPosse) && p.badge_days[0] == 100 && p.match.badges.size() == 2, "%zu badges", p.match.badges.size());
    p.add(d, 101);
    CHECK(p.badge_days[0] == 100 && p.match.badges.size() == 2, "earned twice");
    CHECK((p.worn == std::array{Badge::kQuickDraw, Badge::kBullseye, Badge::kCount}), "they are not worn");

    // The karambit has to catch three in one match, over as many rounds as it takes.
    RoundDeeds knife = nothing_special();
    knife.weapons = {{uint8_t(find_weapon("karambit")), 1, 0, 1}};
    for (int i = 0; i < 2; ++i) p.add(knife, 101);
    knife.match_over = true, knife.weapons.clear();
    p.add(knife, 101);
    knife.match_over = false, knife.weapons = {{uint8_t(find_weapon("karambit")), 1, 0, 1}};
    for (int i = 0; i < 2; ++i) p.add(knife, 101);
    CHECK(!p.has(Badge::kCloseShave), "three in two matches");
    p.add(knife, 101);
    CHECK(p.has(Badge::kCloseShave) && !p.has(Badge::kOldSchool), "three in one match");

    // Every hiding round has to go well, and there have to be two.
    const auto hide = [&](std::vector<bool> unseen, bool idle = false) {
        Progress q;
        for (size_t i = 0; i < unseen.size(); ++i) {
            RoundDeeds r = nothing_special();
            r.hid = true, r.took_part = !idle || i, r.survived = unseen[i], r.feats = uint16_t(unseen[i] << int(Badge::kGhost)), r.match_over = i + 1 == unseen.size();
            q.add(r, 5);
        }
        return q.has(Badge::kGhost);
    };
    CHECK(hide({true, true, true}) && !hide({true, false, true}) && !hide({true}) && !hide({true, true, true}, true), "never there");

    // Counted ones.
    p.catches = 998, p.decoys = 499;
    RoundDeeds one = nothing_special();
    one.weapons = {{rifle(), 1, 0, 0}};
    p.add(one, 102);
    CHECK(!p.has(Badge::kBounty) && p.count_for(Badge::kBounty) == 999, "%d", p.catches);
    one.decoys_shot = 1;
    p.add(one, 103);
    CHECK(p.has(Badge::kBounty) && p.has(Badge::kFox) && p.badge_days[size_t(Badge::kBounty)] == 103, "the thousandth");

    // Three are worn. A fourth takes the place of the one that has been there longest.
    CHECK((p.worn == std::array{Badge::kQuickDraw, Badge::kBullseye, Badge::kCloseShave}), "a full card is left alone");
    p.wear(Badge::kFox);
    CHECK((p.worn == std::array{Badge::kBullseye, Badge::kCloseShave, Badge::kFox}), "the fourth");
    p.wear(Badge::kCloseShave);
    CHECK((p.worn == std::array{Badge::kBullseye, Badge::kFox, Badge::kCount}), "one is taken off");
    p.wear(Badge::kPosse);
    CHECK(p.worn[2] == Badge::kCount && p.honours().worn == p.worn && p.honours().level == p.level && !p.honours().year, "one that they do not have");
    // Doing nothing earns nothing.
    Progress idle;
    d.took_part = false;
    idle.add(d, 5);
    CHECK(idle.match.badges.empty() && !idle.catches, "a badge for nothing");
    for (int b = 0; b < kBadges; ++b) CHECK(find_badge(badge_kind(Badge(b)).id) == Badge(b), "%s", badge_kind(Badge(b)).id.c_str());
    CHECK(find_badge("nothing") == Badge::kCount, "a badge out of nowhere");
}

// --- Weapon levels ---

void weapons_have_levels() {
    int sum = 0;
    for (int l = 1; l < kTopMastery; ++l) {
        CHECK(l == 1 || mastery_to_next(l) > mastery_to_next(l - 1), "level %d is no harder", l);
        CHECK(mastery_at(sum).level == l && mastery_at(sum).xp == 0 && mastery_at(sum + mastery_to_next(l) - 1).level == l, "level %d", l);
        sum += mastery_to_next(l);
    }
    CHECK(mastery_to_next(1) == 300 && mastery_to_next(19) == 6560 && mastery_at(sum).level == kTopMastery && mastery_at(sum * 3).part() == 1 && sum / 75 > 600 && sum / 75 < 720, "%d XP", sum);

    Progress p;
    RoundDeeds d = nothing_special();
    d.weapons = {{rifle(), 6, 0, 0}};
    int surprises = 0;
    for (int i = 0; i < 1000 && p.mastery_of("ak-47").level < kTopMastery; ++i) {
        p.add(d, 200);
        const int level = p.mastery_of("ak-47").level;
        CHECK(p.surprises == std::vector<std::string>(size_t((level >= 10) + (level >= 15) + (level >= 20)), "ak-47") && p.items.empty(), "level %d: %zu surprises, %zu skins", level, p.surprises.size(), p.items.size());
        surprises = int(p.surprises.size());
    }
    CHECK(surprises == 3, "%d surprises", surprises);
    CHECK(p.mastery["ak-47"].catches == p.catches && p.catches > 500 && p.match.mastery_before["ak-47"] == 1 && p.mastery_of("mp5").level == 1, "%d catches", p.catches);

    // What the sign in a match counts for catches is what the round then pays for them, with people and with computer players only.
    for (const char* weapon : {"ak-47", "glock-18", "karambit"})
        for (const int people : {1, 5})
            for (const int catches : {1, 3}) {
                const int w = find_weapon(weapon);
                Progress one;
                RoundDeeds r = nothing_special();
                r.weapons = {{uint8_t(w), uint8_t(catches), 0, 0}}, r.people = uint8_t(people);
                one.add(r, 200);
                CHECK(one.mastery_xp(weapon) == Progress::mastery_for_catches(w, catches, people < 2) && one.mastery_xp(weapon) >= 37 * catches, "%s, %d catches, %d people: %d XP", weapon, catches, people, one.mastery_xp(weapon));
            }

    // Each is one skin for that weapon, and there is nothing to choose.
    CHECK(p.open_surprise(4) && p.surprises.size() == 2 && p.offer.size() == 1 && p.offer[0].weapon == "ak-47" && p.offer[0].from.empty() && fits("ak-47", p.offer[0].look), "%zu skins", p.offer.size());
    CHECK(!p.open_surprise(5) && p.surprises.size() == 2, "another one before the first was kept");
    const Item one = p.offer[0];
    CHECK(p.keep(0, 9) && p.open_surprise(6) && (p.offer[0].look != one.look || p.offer[0].wear < one.wear), "the same skin again");

    // Hiding has no weapon, so it brings barrels with anything in them.
    Progress q;
    RoundDeeds hide = nothing_special();
    hide.hid = true, hide.seconds_hidden = 300;
    for (int i = 0, before = 0; i < 2000 && q.mastery_of(kHidingSkill).level < kTopMastery; ++i, before = q.barrels_waiting()) {
        const int level = q.level, skill = q.mastery_of(kHidingSkill).level;
        q.add(hide, 300);
        int from_levels = 0;
        for (int l = level + 1; l <= q.level; ++l) from_levels += l < kTopLevel && q.brings_barrel(l);
        const int now = q.mastery_of(kHidingSkill).level;
        CHECK(q.barrels_waiting() - before == from_levels + (skill < 10 && now >= 10) + (skill < 20 && now >= 20), "level %d: %d barrels after %d", now, q.barrels_waiting(), before);
    }
    CHECK(q.mastery_of(kHidingSkill).level == kTopMastery && q.surprises.empty() && q.barrels[kHides] == 2 && q.items.empty(), "level %d", q.mastery_of(kHidingSkill).level);
}

// --- For the Prop ---

// One small gift every five levels, never the same one twice, until there are none left.
void every_part_of_a_prop_can_be_earned() {
    std::set<std::pair<int, int>> given;
    int gifts = 0;
    for (int climb = 0; climb < 9; ++climb)
        for (int l = 1; l <= kTopLevel; ++l)
            if (const auto g = prop_gift(l, climb)) {
                ++gifts;
                CHECK(l % 5 == 3 && !barrel_at(l) && g->which > 0 && given.insert({int(g->part), g->which}).second, "level %d of climb %d", l, climb);
            }
    int parts = 0;
    for (int part = 0; part < kPropParts; ++part) {
        const auto all = prop_parts(PropPart(part));
        parts += int(all.size()) - 1;
        CHECK(all.size() <= 64, "%zu do not fit in what is sent", all.size());
        for (size_t i = 0; i < all.size(); ++i) CHECK(find_prop_part(PropPart(part), all[i].id) == int(i), "%s", all[i].id);
    }
    CHECK(gifts == 30 && parts == gifts + 2, "%d gifts for %d parts", gifts, parts);  // Hiding brings the other two.

    Progress p;
    const int lemon = find_prop_part(PropPart::kBurst, "lemon"), coins = find_prop_part(PropPart::kBurst, "gold-coin"), dust = find_prop_part(PropPart::kSmoke, "gold-dust");
    CHECK(p.owns(PropPart::kLaugh, 0) && !p.owns(PropPart::kBurst, lemon), "a new player");
    RoundDeeds d = nothing_special();
    d.match_over = true, d.weapons = {{rifle(), 6, 0, 6}};
    while (p.level < 3) p.begin_match(), p.add(d, 100);
    CHECK(p.match.gifts == std::vector<PropGift>{*prop_gift(3, 0)} && p.owns(PropPart::kBurst, lemon) && !p.owns(PropPart::kSmoke, 1), "%zu gifts", p.match.gifts.size());
    p.level = kTopLevel, p.start_again(21000);
    for (int l = 1; l <= kTopLevel; ++l)
        if (const auto g = prop_gift(l, 0)) CHECK(p.owns(g->part, g->which), "level %d was reached", l);
    CHECK(!p.owns(prop_gift(3, 1)->part, prop_gift(3, 1)->which) && p.brings_gift(3) == prop_gift(3, 1), "the second climb");

    RoundDeeds hide = nothing_special();
    hide.hid = true, hide.seconds_hidden = 300;
    for (int i = 0; i < 2000 && p.mastery_of(kHidingSkill).level < kTopMastery; ++i) {
        p.add(hide, 300);
        const int level = p.mastery_of(kHidingSkill).level;
        CHECK(p.owns(PropPart::kBurst, coins) == (level >= kHidingBurst) && p.owns(PropPart::kSmoke, dust) == (level >= kHidingSmoke), "hiding at level %d", level);
    }
    CHECK(*mastery_gift(true, kHidingBurst) && *mastery_gift(true, kHidingSmoke) && !*mastery_gift(false, 5), "in words");
}

// --- The badge of the year ---

void the_top_leads_back_to_the_start() {
    CHECK(year_of(0) == 1970 && year_of(20817) == 2026 && year_of(20818) == 2026 && year_of(20819) == 2027 && badge_year(20817) == kFirstYear && badge_year(90000) == kLastYear, "years");
    Progress p;
    CHECK(p.start_again(21000) == 0 && p.years.empty(), "from level 1");
    p.level = kTopLevel, p.xp = 0, p.hunters = {"a", "b", "c", "d"}, p.items = {{"ak-47", "emerald", 0.1f}}, p.matches = 1;
    RoundDeeds d = nothing_special();
    p.week_xp = Week::kDouble, p.week = 3000;
    for (int i = 0; i < 25; ++i) p.add(d, 20900);
    CHECK(p.level == kTopLevel && p.xp == 25 * 50 && p.brings_barrel(2), "%d XP at the top", p.xp);
    p.begin_match();
    CHECK(p.start_again(20900) == 1 && p.level == 2 && p.xp == 250 && p.barrels_waiting() == 0 && p.match.reached.empty() && p.items.size() == 1 && p.hunters.size() == 4, "level %d, %d XP, %d barrels", p.level, p.xp, p.barrels_waiting());
    CHECK(p.brings_barrel(10) && !p.brings_barrel(2) && p.honours().year == 27 && p.honours().times == 1, "the second climb");
    for (int n = 2; n < 9; ++n) {
        p.level = kTopLevel, p.xp = 0;
        CHECK(p.start_again(20900) == n, "not %d times", n);
    }
    CHECK(p.honours().times == kMostTimes && p.climbs() == 8 && p.level == 1, "%d", p.climbs());
}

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
    CHECK(p.mastery["ak-47"].xp == 2 * 75 + 40 + 20 && p.mastery["glock-18"].xp == 3 * 95, "%d and %d with the weapons", p.mastery["ak-47"].xp, p.mastery["glock-18"].xp);

    // Seconds hidden carry over to the next round.
    RoundDeeds hide = nothing_special();
    hide.round = 2, hide.seconds_hidden = 100, hide.survived = true, hide.escapes = 1, hide.decoys_shot = 2;
    const int before = p.match.total;
    p.add(hide, kMonday);
    CHECK(p.match.total - before == 50 + 3 * 15 + 100 + 50 + 50 && p.mastery["hiding"].xp == 45, "%d XP", p.match.total - before);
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
    CHECK(g.match.total - g.match.xp[MatchPay::kPosters] == Pay::kMostInRound && g.match.xp[MatchPay::kRoundLimit] < 0 && sum(g.match) == g.match.total, "%d XP in one round", g.match.total);
}

void the_first_match_reaches_level_2() {
    Progress p;
    RoundDeeds d = nothing_special(1);
    p.add(d, kMonday);
    CHECK(p.level == 1 && p.match.total == 50 && p.barrels_waiting() == 0, "level %d after a round", p.level);
    d.round = 2, d.match_over = true;
    p.add(d, kMonday);
    CHECK(p.level == 2 && p.xp == 0 && p.barrels[kLevel] == 1 && p.matches == 1 && p.match.over && p.match.reached == std::vector<int>{2} && sum(p.match) == p.match.total && p.match.total == 1000, "level %d with %d XP and %d barrels", p.level, p.xp, p.barrels[kLevel]);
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
        if (p.barrels[kLevel] != now) levels.push_back(p.level), now = p.barrels[kLevel];
        CHECK(p.xp >= 0 && (p.level == kTopLevel || p.xp < xp_to_next(p.level)) && p.part() >= 0 && p.part() <= 1, "%d XP at level %d", p.xp, p.level);
    }
    CHECK((levels == std::vector<int>{2, 5, 10, 15, 20, 25, 30, 35, 40}) && p.level == kTopLevel, "%zu barrels", levels.size());
    CHECK(p.waiting() == 12 && p.surprises.size() == 3 && p.part() == 1, "%d waiting", p.waiting());
}

// --- Barrels ---

std::string all_of(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(in), {}};
}

void every_skin_is_ready() {
    SkinList list;
    std::string error;
    CHECK(read_skins(all_of(PH_CONTENT "/rewards/skins.json"), list, error), "%s", error.c_str());
    CHECK(list.finishes.size() == finish_table().size() && list.gloves.size() == glove_table().size(), "the game was built with another list");
    Json looks;
    CHECK(Json::parse(all_of(PH_CONTENT "/weapons/looks.json"), looks, error), "%s", error.c_str());
    const auto painted = [&](const char* kind, std::string_view id) { return std::any_of(looks[kind].items.begin(), looks[kind].items.end(), [&](const Json& l) { return l["id"].text == id; }); };
    for (const Finish& f : finish_table()) {
        CHECK(painted("finishes", f.id), "nobody knows how to paint %s", f.id);
        CHECK(rarity_of(f.weapon, f.id) == f.rarity && find_finish(f.weapon, f.id) == int(&f - finish_table().data()) && !fits("", f.id), "%s on %s", f.id, f.weapon);
        for (const Weapon& w : weapon_table()) CHECK(fits(w.id, f.id) == std::any_of(finish_table().begin(), finish_table().end(), [&](const Finish& o) { return o.weapon == std::string_view(w.id) && o.id == std::string_view(f.id); }), "%s on %s", f.id, w.id);
    }
    for (const Glove& g : glove_table()) CHECK(painted("gloveSkins", g.id) && rarity_of("", g.id) == g.rarity && find_glove(g.id) >= 0 && !fits("mp5", g.id), "%s", g.id);
    CHECK(rarity_of("", "gloves") == Rarity::kCount && rarity_of("mp5", "") == Rarity::kCount && rarity_of("", "") == Rarity::kCount, "something that is no skin");
    // A weapon's levels 10, 15 and 20 bring one each.
    for (const Weapon& w : weapon_table()) {
        const auto own = std::count_if(finish_table().begin(), finish_table().end(), [&](const Finish& f) { return std::string_view(w.id) == f.weapon && *f.barrel; });
        CHECK(own >= 3, "%s has only %d skins that can be won", w.id, int(own));
    }
}

// Players have them in their saved games. So whatever was once listed stays, under the same ids.
void no_skin_is_ever_lost() {
    std::set<std::string> released;
    std::istringstream lines(all_of(PH_RELEASED_SKINS));
    for (std::string line; std::getline(lines, line);)
        if (!line.empty() && line[0] != '#') CHECK(released.insert(line).second, "%s is in released_skins.txt twice", line.c_str());
    CHECK(!released.empty(), "released_skins.txt is missing");
    std::set<std::string> now;
    for (const Finish& f : finish_table()) now.insert(std::string(f.weapon) + " " + f.id);
    for (const Glove& g : glove_table()) now.insert(std::string("gloves ") + g.id);
    for (const std::string& id : released) CHECK(now.contains(id), "%s is gone from skins.json, but players may have it. To stop handing it out, empty its barrel", id.c_str());
    for (const std::string& id : now) CHECK(released.contains(id), "%s is new: add this line to game/tests/released_skins.txt", id.c_str());
}

// A new skin is a line in a list that somebody writes by hand.
void mistakes_in_the_list_are_found() {
    const std::string gloves = R"("gloves": [{"look": "a", "name": "A", "rarity": "Epic", "barrel": "b", "cut": "c", "sort": "s", "about": "a"}])";
    const auto reads = [&](const std::string& skins, SkinList& out, std::string& error) { return read_skins("{\"format\": 1, \"skins\": [" + skins + "], " + gloves + "}", out, error); };
    const auto skin = [](const char* weapon, const char* look, const char* rarity = "Rare", const char* barrel = "deep", const char* name = "Name") {
        return std::string(R"({"weapon": ")") + weapon + R"(", "look": ")" + look + R"(", "name": ")" + name + R"(", "rarity": ")" + rarity + R"(", "barrel": ")" + barrel + R"(", "sort": "s", "about": "a"})";
    };
    SkinList list;
    std::string error;
    // One look on two weapons is two skins, each as rare as it says.
    CHECK(reads(skin("mp5", "emerald", "Epic") + "," + skin("ak-47", "emerald", "Common", ""), list, error) && list.finishes.size() == 2 && list.finishes[0].rarity == Rarity::kEpic && list.finishes[1].rarity == Rarity::kCommon && !*list.finishes[1].barrel, "%s", error.c_str());
    for (const std::string& wrong : {skin("mp5", "emerald") + "," + skin("mp5", "emerald"), skin("mp4", "emerald"), skin("mp5", "Emerald"), skin("mp5", ""), skin("mp5", "emerald", "Fine"), skin("mp5", "emerald", "Rare", "Deep Water"), skin("mp5", "emerald", "Rare", "deep", ""), std::string()}) {
        error.clear();
        CHECK(!reads(wrong, list, error) && !error.empty(), "nobody noticed: %s", wrong.c_str());
    }
    CHECK(!read_skins("{}", list, error) && !read_skins("nonsense", list, error), "anything is a list");
}

// The barrels, and what is in them. Each list is written by hand, so they have to agree.
void every_barrel_is_ready() {
    const auto known = [](std::string_view barrel) { return barrel.empty() || find_barrel(barrel) >= 0; };
    for (const Prize& s : prizes()) CHECK(known(s.barrel) && (s.barrel.empty() || !barrel_kinds()[size_t(find_barrel(s.barrel))].mixed), "%s is in %s, which is no barrel of its own", std::string(s.look).c_str(), std::string(s.barrel).c_str());
    std::string error;
    const std::vector<HunterKind> hunters = load_hunter_kinds(PH_CONTENT, error);
    for (const HunterFind& h : hunter_finds()) CHECK(std::any_of(hunters.begin(), hunters.end(), [&](const HunterKind& k) { return k.id == h.id && k.rarity == h.rarity && !k.for_all(); }), "%s is in the list, but not in hunters.json", h.id);
    for (const HunterKind& k : hunters) CHECK(k.for_all() == !find_hunter(k.id), "%s", k.id.c_str());
    float all = 0;
    for (int r = 0; r < int(Rarity::kCount); ++r) {
        all += chance_of(Rarity(r));
        CHECK(!r || chance_of(Rarity(r)) < chance_of(Rarity(r - 1)), "%s is no rarer", rarity_name(Rarity(r)));
    }
    CHECK(std::fabs(all - 1) < 0.0001f && legendary_by() == 20, "the chances come to %f", double(all));
    for (size_t b = 0; b < barrel_kinds().size(); ++b) {
        const BarrelKind& k = barrel_kinds()[b];
        CHECK(find_barrel(k.id) == int(b) && !k.name.empty() && !k.line.empty() && !k.about.empty(), "%s", k.id.c_str());
        const std::vector<Prize> in = skins_in(k.id);
        CHECK(std::ifstream(PH_CONTENT "/../art/barrels/emblems/" + k.id + ".svg").good(), "%s has no picture: see art/barrels/README.md", k.name.c_str());
        CHECK(k.mixed == in.empty() && (k.mixed || in.size() >= 6), "%s has %zu things in it", k.name.c_str(), in.size());
        // What is said about the chances comes to everything, and says so where there is nothing of a kind.
        const auto chances = Progress().chances(k.id, kCarried);
        float said = 0;
        for (const float c : chances) said += c;
        CHECK(std::fabs(said - 1) < 0.0001f, "%s: %f", k.name.c_str(), double(said));
        if (!k.mixed)
            for (int r = 0; r < int(Rarity::kCount); ++r) CHECK((chances[size_t(r)] > 0) == std::any_of(in.begin(), in.end(), [&](const Prize& s) { return s.rarity == Rarity(r); }), "%s, %s", k.name.c_str(), rarity_name(Rarity(r)));
    }
}

void barrels_hold_what_they_should() {
    int conditions[kConditionCount] = {}, worn = 0, legendary_ones = 0;
    for (const BarrelKind& kind : barrel_kinds()) {
        constexpr int kTimes = 4000;
        int looks[int(Rarity::kCount)] = {};
        for (int n = 0; n < kTimes; ++n) {
            Progress p;
            p.barrels[kLevel] = 1, p.since_legendary = n % 19;
            CHECK(p.open_barrel(kind.id, kCarried, uint64_t(n) * 7919 + 1) && p.offer.size() == 3 && !p.barrels_waiting() && p.items.empty() && p.waiting() == 1, "%zu in %s", p.offer.size(), kind.name.c_str());
            std::set<std::string> different, weapons;
            bool legendary = false;
            for (const Item& i : p.offer) {
                const Rarity r = rarity_of(i.weapon, i.look);
                CHECK(r != Rarity::kCount && i.from == kind.id, "%s on %s", i.look.c_str(), i.weapon.c_str());
                CHECK(i.wear >= 0 && i.wear < 1 && i.pattern >= 0 && i.pattern < 1000, "wear %f, pattern %d", double(i.wear), i.pattern);
                const std::vector<Prize> in = skins_in(kind.id);
                CHECK(kind.mixed ? std::find(kCarried.begin(), kCarried.end(), i.weapon) != kCarried.end() && fits(i.weapon, i.look) : std::any_of(in.begin(), in.end(), [&](const Prize& s) { return s.weapon == i.weapon && s.look == i.look; }), "%s %s is not in %s", i.weapon.c_str(), i.look.c_str(), kind.name.c_str());
                different.insert(i.weapon + " " + i.look), weapons.insert(i.weapon);
                legendary |= r == Rarity::kLegendary;
                ++looks[int(r)];
                if (i.weapon != kHunterFound) ++conditions[condition_of(i.wear)], ++worn;
            }
            CHECK(different.size() == 3 && (!kind.mixed || weapons.size() == 3), "%zu different ones", different.size());
            CHECK(p.since_legendary == (legendary ? 0 : n % 19 + 1), "%d", p.since_legendary);
            legendary_ones += legendary;
        }
        // As often as the game says.
        const auto chances = Progress().chances(kind.id, kCarried);
        for (int r = 0; r < int(Rarity::kCount); ++r) {
            const float share = float(looks[r]) / (3 * kTimes);
            CHECK(std::fabs(share - chances[size_t(r)]) < 0.013f && (chances[size_t(r)] > 0) == (looks[r] > 0), "%s, %s: %.3f instead of %.3f", kind.name.c_str(), rarity_name(Rarity(r)), double(share), double(chances[size_t(r)]));
        }
    }
    CHECK(legendary_ones > 100, "%d", legendary_ones);
    const float expected[] = {0.10f, 0.25f, 0.45f, 0.20f};
    for (int c = 0; c < kConditionCount; ++c) CHECK(std::fabs(float(conditions[c]) / float(worn) - expected[c]) < 0.01f, "%s: %d of %d", kConditions[c].name, conditions[c], worn);
}

// After a long time without one, a barrel always has a Legendary in it. If it cannot, the next one that can does.
void a_legendary_comes_in_the_end() {
    const std::vector<std::string> none = {"mp5", "glock-18", "karambit"};  // None of these has one so far.
    for (const BarrelKind& kind : barrel_kinds())
        for (int n = 0; n < 50; ++n) {
            Progress p;
            p.barrels[kLevel] = 2, p.since_legendary = legendary_by() - 1;
            const bool can = Progress().chances(kind.id, none)[size_t(Rarity::kLegendary)] > 0;
            CHECK(p.open_barrel(kind.id, none, uint64_t(n) + 9) && (p.since_legendary == 0) == can && p.since_legendary == (can ? 0 : legendary_by()), "%s: %d", kind.name.c_str(), p.since_legendary);
            p.keep(0, 9);
            if (!can) CHECK(p.open_barrel("gold", none, uint64_t(n)) && p.since_legendary == 0, "the promise was lost");
        }
    // However long somebody plays, and whatever they open.
    Progress p;
    int longest = 0;
    for (int n = 0; n < 2000; ++n) {
        p.barrels[kLevel] = 1;
        p.open_barrel(barrel_kinds()[size_t(n) % 4].id, kCarried, uint64_t(n) * 77), p.keep(n % 3, n);
        longest = max(longest, p.since_legendary);
        if (p.items.size() > 20) p.items.clear(), p.hunters.clear();
    }
    CHECK(longest < legendary_by(), "%d barrels without one", longest);
}

// Some barrels may be opened as any kind, others not.
void not_every_barrel_can_be_anything() {
    Progress p;
    CHECK(!p.can_open("deep") && !p.open_barrel("deep", kCarried, 1) && p.offer.empty(), "a skin out of nowhere");
    p.barrels[kPosters] = 1;
    CHECK(p.can_open("deep") && p.can_open("gold") && !p.can_open("level") && !p.open_barrel("level", kCarried, 1), "one from the posters");
    p.barrels = {{kHides, 1}};
    CHECK(!p.can_open("deep") && p.can_open("level") && !p.can_open("sea") && !p.can_open(""), "one from hiding");
    // What is good for fewer others goes first.
    p.barrels = {{kLevel, 1}, {kPosters, 1}, {kHides, 1}};
    CHECK(p.open_barrel("market", kCarried, 1) && p.barrels[kPosters] == 0 && p.keep(0, 1) && p.open_barrel("level", kCarried, 1) && p.barrels[kHides] == 0 && p.keep(0, 1) && p.open_barrel("market", kCarried, 1) && !p.barrels_waiting(), "the wrong one was used up");
}

void keeping_one() {
    Progress p;
    p.barrels[kLevel] = 2;
    p.open_barrel("gold", kCarried, 11);
    const std::vector<Item> offer = p.offer;
    CHECK(!p.open_barrel("gold", kCarried, 12) && p.offer == offer && p.barrels[kLevel] == 1, "another barrel opened before a skin was kept");
    CHECK(!p.keep(3, 9) && !p.keep(-1, 9) && p.items.empty(), "there is no fourth skin");
    const int which = int(std::find_if(offer.begin(), offer.end(), [](const Item& i) { return i.weapon != kHunterFound; }) - offer.begin());
    const Item& mine = offer[size_t(which)];
    CHECK(p.keep(which, 9) && p.offer.empty() && p.items.size() == 1 && p.items[0].look == mine.look && p.items[0].day == 9 && p.items[0].from == "gold" && p.waiting() == 1, "%zu skins", p.items.size());
    CHECK(p.owns(mine.weapon, mine.look, mine.wear) && !p.owns(mine.weapon, mine.look, mine.wear + 0.01f), "owns the wrong ones");
    // Never one that is no better than what the player has, before they have the best of it.
    Progress rich;
    for (int n = 0; n < 300; ++n) {
        rich.barrels[kLevel] = 1;
        rich.open_barrel(barrel_kinds()[size_t(n / 40) % barrel_kinds().size()].id, kCarried, uint64_t(n) * 31 + 7);
        for (const Item& o : rich.offer)
            for (const Item& i : rich.items) CHECK(i.weapon != o.weapon || i.look != o.look || o.wear < i.wear || i.wear < 0.07f, "%s on %s again, %.4f after %.4f", o.look.c_str(), o.weapon.c_str(), double(o.wear), double(i.wear));
        rich.keep(n % int(rich.offer.size()), n);
    }
}

// Within a rarity, what is missing comes first. Having the usual ones does not bring the rare ones, and having everything does no harm.
void what_is_missing_comes_first() {
    for (const BarrelKind& kind : barrel_kinds()) {
        if (kind.mixed) continue;
        const std::vector<Prize> in = skins_in(kind.id);
        Progress usual;
        for (const Prize& s : in)
            if (s.rarity == Rarity::kLegendary) continue;
            else if (s.weapon == kHunterFound) usual.hunters.emplace_back(s.look);
            else usual.items.push_back({std::string(s.weapon), std::string(s.look), 0.5f});
        int rarest = 0;
        for (int n = 0; n < 3000; ++n) {
            Progress one = usual;
            one.barrels[kLevel] = 1, one.open_barrel(kind.id, kCarried, uint64_t(n) * 131 + 3);
            for (const Item& i : one.offer) rarest += rarity_of(i.weapon, i.look) == Rarity::kLegendary;
        }
        CHECK(rarest > 50 && rarest < 150, "%s: %d of 9000 are Legendary", kind.name.c_str(), rarest);

        // From the first to the last of them, and then the badge.
        Progress p;
        size_t opened = 0;
        for (; !p.finished.contains(kind.id) && opened < 3000; ++opened) {
            p.barrels[kLevel] = 1;
            CHECK(p.open_barrel(kind.id, kCarried, opened * 97 + 5) && !p.has(barrel_badge(find_barrel(kind.id))), "%s: barrel %zu", kind.name.c_str(), opened);
            for (const Item& i : p.offer) CHECK(i.weapon != kHunterFound || !p.met(i.look), "%s comes twice", i.look.c_str());
            int which = 0;
            for (size_t i = 0; i < p.offer.size(); ++i)
                if (!p.has(p.offer[i].weapon, p.offer[i].look)) which = int(i);
            p.keep(which, 20000 + int(opened));
        }
        const Badge badge = barrel_badge(find_barrel(kind.id));
        CHECK(p.collected(kind.id).all() && p.collected(kind.id).of == int(in.size()) && opened >= in.size() && p.day_of(badge) == 19999 + int(opened) && p.worn[0] == badge, "%s: %zu barrels", kind.name.c_str(), opened);
        for (const Prize& s : in)
            if (s.weapon == kHunterFound) CHECK(p.hunters.size() == 1 && p.hunter_days.contains(p.hunters[0]), "%s", std::string(s.look).c_str());
        // It stays, and barrels still have something in them.
        for (Item& i : p.items) i.wear = 0;
        p.barrels[kLevel] = 1;
        CHECK(p.open_barrel(kind.id, kCarried, 5) && p.offer.size() == 3 && p.keep(0, 30000) && p.day_of(badge) == 19999 + int(opened), "%s when there is nothing left to find", kind.name.c_str());
        Progress q;
        read_text(to_text(p), q);
        CHECK(q.finished == p.finished && q.worn == p.worn && q.hunters == p.hunters && q.hunter_days == p.hunter_days && q.items == p.items, "%s is not saved", kind.name.c_str());
    }
}

// --- Wanted posters ---

void posters_come_by_the_day() {
    Posters w;
    const int day = kMonday + 7 * 100;
    CHECK(w.hang(day) && w.small.size() == 1 && w.big.kind >= kSmallPosters && !w.hang(day) && !w.hang(day - 3), "the first day brings one of each, once");
    const Poster big = w.big;
    CHECK(w.hang(day + 1) && w.small.size() == 2 && w.hang(day + 30) && w.small.size() == 3 && w.big == big, "up to three wait, and the big one stays");
    for (int d = day + 31; d < day + 400; ++d) {       // Whatever is done, no two are the same, and never all of a kind.
        w.small[size_t(d) % w.small.size()].at = 1000000;
        const size_t left = size_t(std::count_if(w.small.begin(), w.small.end(), [](const Poster& p) { return !p.done(); }));
        w.hang(d);
        CHECK(w.small.size() == std::min<size_t>(left + 1, 3), "%zu after %zu", w.small.size(), left);
        for (size_t i = 0; i < w.small.size(); ++i)
            for (size_t k = 0; k < i; ++k) CHECK(w.small[i].kind != w.small[k].kind, "the same poster twice");
    }
    // A big one that is done makes room on Monday.
    w.big.at = 1000000;
    const int done = w.big.kind, monday = (week_of(day + 400) + 1) * 7 - 3;
    w.week = week_of(monday - 1);
    CHECK((w.hang(monday - 1), w.big.kind == done) && w.hang(monday) && w.big.kind != done && !w.big.at, "no new big one on Monday");
    // One may be swapped a day.
    std::erase_if(w.small, [](const Poster& p) { return p.done(); });
    const int first = w.small[0].kind;
    w.small[0].at = 0;
    w.swap(0, monday);
    CHECK(w.small[0].kind != first && !w.small[0].at && !w.can_swap(0, monday) && w.can_swap(0, monday + 1), "it was not swapped");
    std::vector<bool> seen(poster_table().size());
    for (int d = 0; d < 7 * 20; ++d) {
        Posters one;
        one.hang(day + d);
        seen[size_t(one.small[0].kind)] = seen[size_t(one.big.kind)] = true;
    }
    CHECK(std::count(seen.begin(), seen.end(), true) == std::ssize(seen), "some never come");
    for (size_t i = 0; i < poster_table().size(); ++i) CHECK(poster_table()[i].big == (int(i) >= kSmallPosters) && find_poster(poster_table()[i].id) == int(i), "poster %zu is out of place", i);
}

// One after the other, by a round that does everything there is once.
void every_poster_can_be_done() {
    RoundDeeds d = nothing_special();
    d.won = d.survived = d.tiny = d.hid = d.match_over = d.match_won = true;
    d.seconds_hidden = 61, d.escapes = d.decoys_shot = d.late_catches = 1;
    d.weapons = {{rifle(), 1, 1, 0}, {uint8_t(find_weapon("glock-18")), 1, 0, 0}, {uint8_t(find_weapon("karambit")), 1, 0, 0}};
    for (int kind = 0; kind < int(poster_table().size()); ++kind) {
        const PosterKind& k = poster_table()[size_t(kind)];
        const bool any = std::string_view(k.id).ends_with("catch");
        Progress p, without;
        p.posters.day = without.posters.day = p.posters.week = without.posters.week = 1000000;
        (k.big ? p.posters.big : p.posters.small.emplace_back()) = {.kind = kind};
        p.posters.big_done = 3;
        for (int round = 1, needed = any ? (k.of + 2) / 3 : k.of; round <= needed; ++round) {
            const Poster& now = k.big ? p.posters.big : p.posters.small[0];
            CHECK(!now.done(), "%s was done after %d", k.task, round - 1);
            p.add(d, kMonday), without.add(d, kMonday);
            CHECK(now.reached() == std::min(round * (any ? 3 : 1), k.of) && now.done() == (round == needed), "%s: %d after %d", k.task, now.reached(), round);
            CHECK(p.match.posters.size() == 1 && p.match.posters[0].kind == kind && sum(p.match) == p.match.total, "%s is not in the news", k.task);
        }
        CHECK(p.match.total - without.match.total == (k.big ? 0 : Posters::kPay) && p.week_xp == without.week_xp, "%s paid %d", k.task, p.match.total - without.match.total);
        CHECK(p.barrels[kPosters] == without.barrels[kPosters] + k.big && p.barrels[kLevel] == without.barrels[kLevel] && p.posters.big_done == (k.big ? 0 : 3), "%s: the barrel", k.task);
        p.add(d, kMonday);
        CHECK(p.match.posters.empty() && p.posters.big_done == (k.big ? 0 : 3), "%s was done twice", k.task);
    }
    // Who does nothing moves none of them.
    Progress p;
    d.took_part = false;
    p.add(d, kMonday);
    CHECK(p.match.posters.empty() && !p.posters.small[0].at && !p.posters.big.at, "doing nothing was enough");
}

// Before each weapon had its own skins, any skin could be on any weapon.
void older_skins_move_to_their_weapon() {
    Progress p;
    read_text("item glock-18 ruby 0.3 5 20000\nitem mp5 ruby 0.1 6 20001\nitem karambit ruby 0.05 7 20002\nitem ak-47 maestro 0.2 8 20003\nitem mallet shard 0.4 9 20004\nitem gloves sapphire-gloves 0.5 1 20005\nbarrels 1\n", p);
    const auto count = [&](const char* weapon, const char* look) { return std::count_if(p.items.begin(), p.items.end(), [&](const Item& i) { return i.weapon == weapon && i.look == look; }); };
    CHECK(count("mp5", "ruby") == 2 && p.owns("mp5", "ruby", 0.05f) && !p.owns("mp5", "ruby", 0.3f), "the better Ruby moves over, in the condition it was in");
    CHECK(p.barrels[kLevel] == 2, "the one that is no better than what was there becomes a barrel, not %d", p.barrels[kLevel]);
    CHECK(count("m4a1-s", "shard") == 1 && count("mallet", "shard") == 0 && count("remington-870", "maestro") == 1, "the others");
    for (const Item& i : p.items) CHECK(fits(i.weapon, i.look), "%s on %s", i.look.c_str(), i.weapon.c_str());
    // Once. Saved and read again, nothing more happens.
    Progress q;
    read_text(to_text(p), q);
    CHECK(q.items == p.items && q.barrels == p.barrels, "it happened twice");
    // A barrel that is open, with something in it that no longer fits, is closed again.
    read_text("format 1\noffer mp5 ruby 0.1 0 0\noffer glock-18 emerald 0.1 0 0\noffer gloves sapphire-gloves 0.1 0 0\n", q);
    CHECK(q.offer.empty() && q.barrels[kLevel] == 1, "%zu skins on offer, %d barrels", q.offer.size(), q.barrels[kLevel]);
    read_text("pick hiding\npick mp5\n", q);
    CHECK(q.barrels == (std::map<std::string, int, std::less<>>{{kHides, 1}}) && q.surprises == std::vector<std::string>{"mp5"}, "what levels of weapons once brought");
    // A golden one was worth more, and a Hunter had one to themselves.
    read_text("barrels 1\ngolden 2\nstrangers 1\nhunter detective 20000\n", q);
    CHECK(q.barrels == (std::map<std::string, int, std::less<>>{{kLevel, 6}}) && q.met("detective"), "%d barrels", q.barrels[kLevel]);
}

// A newer version may have skins, and weapons, that this one does not.
void skins_from_later_are_kept() {
    Progress p, q;
    p.items = {{"mp5", "emerald", 0.1f, 1, 2}, {"p90", "sea-glass", 0.2f, 3, 4}, {"", "gold-gloves", 0.3f, 5, 6, "tundra"}};
    p.barrels = {{"snow", 2}}, p.finished = {{"tundra", 20000}}, p.hunters = {"blackbeard"};
    p.offer = {{"p90", "mint", 0.2f, 3, 0, "tundra"}, {"hunter", "nobody-yet", 0, 0, 0, "tundra"}, {"mp5", "emerald", 0.3f, 3, 0, "tundra"}};
    read_text(to_text(p), q);
    CHECK(q.items == p.items && q.barrels == p.barrels && q.finished == p.finished && q.hunters == p.hunters && q.offer == p.offer, "%zu skins, %zu kinds of barrels", q.items.size(), q.barrels.size());
    CHECK(q.keep(1, 20001) && q.hunters.size() == 2 && !q.barrels_waiting() && !q.waiting(), "%d wait", q.waiting());
}

void it_is_all_saved() {
    Progress p;
    RoundDeeds d = nothing_special();
    d.match_over = true, d.weapons = {{rifle(), 5, 1, 2}};
    d.feats = 1 << int(Badge::kPosse) | 1 << int(Badge::kNerves), d.decoys_shot = 1;
    for (int i = 0; i < 40; ++i) p.add(d, kMonday + i);
    p.posters.small[0].stamped = true, p.posters.swapped = kMonday + 20, p.posters.big_done = 2;
    p.years = {{2027, 3}, {2028, 1}}, p.surprises = {"ak-47", "mp5"};
    for (int i = 0; i < 3; ++i) ++p.barrels[kLevel], p.open_barrel("level", kCarried, uint64_t(i) + 77), p.keep(i, 20000 + i);
    ++p.barrels[kLevel], p.open_barrel("night", kCarried, 5), p.barrels[kPosters] = 1;
    Progress q;
    q.everything = true;
    read_text(to_text(p), q);
    CHECK(q.level == p.level && q.xp == p.xp && q.week == p.week && q.week_xp == p.week_xp && q.matches == p.matches && q.barrels == p.barrels && q.since_legendary == p.since_legendary && q.catches == p.catches && q.catches == 200 && q.decoys == p.decoys && q.badge_days == p.badge_days && q.worn == p.worn && q.years == p.years && q.surprises == p.surprises, "numbers differ");
    CHECK(q.mastery == p.mastery && !q.mastery.empty() && q.items == p.items && q.items.size() == 3 && q.offer == p.offer && q.offer.size() == 3 && q.everything, "skins differ");
    CHECK(q.posters.small == p.posters.small && !q.posters.small.empty() && q.posters.big == p.posters.big && q.posters.day == p.posters.day && q.posters.week == p.posters.week && q.posters.swapped == p.posters.swapped && q.posters.big_done == 2, "posters differ");
    CHECK(to_text(q) == to_text(p), "it is written differently");

    // Nonsense does no harm, and skins from a newer version stay.
    read_text("level 900\nxp -5\nbarrels x\nweek-xp 99999999999999\nitem\nitem ak-47\nitem ../x ruby 0.1 5 5\nitem railgun moonlight 7 4000 -3\nweapon-xp A 5\nposter moon 3 1\nposter\nposter hide -7 9\nposters-for-barrel 80\nhello\n\nlevel", q);
    CHECK(q.level == 1 && q.xp == 0 && q.barrels_waiting() == 0 && q.items.size() == 1 && q.items[0].weapon == "railgun" && q.items[0].wear == 1 && q.items[0].pattern == 999 && q.mastery.empty(), "level %d, %zu skins", q.level, q.items.size());
    CHECK(q.posters.small.size() == 1 && q.posters.small[0].at == 0 && q.posters.big.kind < 0 && q.posters.big_done == 3, "a strange poster");
    read_text("", q);
    CHECK(q.level == 1 && q.items.empty(), "nothing is not a new player");
}

}  // namespace

int main() {
    deeds_agree_with_the_score();
    who_does_nothing_took_no_part();
    everyone_hears_their_own();
    still_is_still();
    hunters_do_feats();
    badges_are_earned_once();
    weapons_have_levels();
    every_part_of_a_prop_can_be_earned();
    the_top_leads_back_to_the_start();
    levels_take_more_and_more();
    a_round_pays_by_what_was_done();
    the_first_match_reaches_level_2();
    a_week_begins_with_double_xp();
    barrels_come_with_levels();
    every_skin_is_ready();
    no_skin_is_ever_lost();
    mistakes_in_the_list_are_found();
    every_barrel_is_ready();
    barrels_hold_what_they_should();
    a_legendary_comes_in_the_end();
    not_every_barrel_can_be_anything();
    keeping_one();
    what_is_missing_comes_first();
    posters_come_by_the_day();
    every_poster_can_be_done();
    older_skins_move_to_their_weapon();
    skins_from_later_are_kept();
    it_is_all_saved();
    return report();
}
