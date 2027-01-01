// Checks on the rules of a match. Run with: ctest --test-dir build
#include <bit>
#include <cstring>
#include <set>

#include "bot_match.h"
#include "check.h"
#include "play/hands.h"
#include "scene/puppet.h"

using namespace ph;

namespace {

// An empty field with one wall across it at z = 0, from x = 2 to x = 12.
Map field() {
    Map m;
    m.name = "Field";
    m.lo = {-30, -1, -30};
    m.hi = {30, 20, 30};
    m.solids = {{{SolidShape::Kind::kBox, {60, 1, 60}}, {{0, -1, 0}, {}}, Material::kStone}, {{SolidShape::Kind::kBox, {10, 4, 0.4f}}, {{7, 0, 0}, {}}, Material::kPlaster}};
    m.hunter_spawns = {{{0, 0, 10}, 0}};
    m.prop_spawns = {{{0, 0, -5}, 0}};
    return m;
}

Rules quick() {
    Rules r;
    r.waiting_seconds = 0.1f;
    r.hiding_seconds = 0.5f;
    r.hunt_seconds = 60;
    r.frenzy_seconds = 10;
    r.round_over_seconds = 0.2f;
    return r;
}

// One Hunter and one Prop who do exactly what a test says.
struct Duel {
    Match match;
    std::array<Input, kMaxPlayers> in;
    std::vector<Event> heard;
    int hunter = 0, prop = 1;

    explicit Duel(const Rules& rules = quick(), Map map = field()) : match(std::move(map), rules, 99) {
        match.add_player("Hunter");
        match.add_player("Prop");
        match.start_early = true;
        while (match.round().stage != Stage::kHunt) step();
    }
    Actor& h() { return match.players()[size_t(hunter)].actor; }
    Actor& p() { return match.players()[size_t(prop)].actor; }
    void step(int n = 1) {
        for (int i = 0; i < n; ++i) {
            match.step(in);
            heard.insert(heard.end(), match.events().begin(), match.events().end());
        }
    }
    void press(int who, Button b) {
        in[size_t(who)].buttons |= b;
        step();
        in[size_t(who)].buttons &= uint16_t(~b);
        step();
    }
    int count(What what) const {
        int n = 0;
        for (const Event& e : heard) n += e.what == what;
        return n;
    }
    void aim_at(float3 target) {
        const float3 way = normalize(target - hunter_eye(h()).at);
        in[size_t(hunter)].set_look(std::atan2(-way.x, -way.z), std::asin(way.y));
    }
    float3 prop_middle() { return p().motion.position + float3(0, form_table()[size_t(p().form)].size.y / 2, 0); }
    void become(const char* form) {
        CHECK(match.force_form(prop, find_form(form)), "no room to become a %s", form);
        step();
    }
};

void health_follows_size() {
    const int low[] = {0, 150, 100, 50}, high[] = {0, 200, 125, 75};
    for (const Form& f : form_table()) CHECK(f.health >= low[f.tier] && f.health <= high[f.tier], "%s has %d health in tier %d", f.id, f.health, f.tier);
}

void a_match_plays_to_the_end() {
    Rules rules = quick();
    rules.hiding_seconds = 6;
    rules.hunt_seconds = 40;
    rules.round_over_seconds = 5, rules.last_catch_seconds = 1;
    rules.whistle_every_min = 6;
    rules.whistle_every_max = 8;
    BotMatch game(rules, 5);
    Stage last = Stage::kWaiting;
    int rounds = 0, hunting = -1, wrong_order = 0, outside = 0, uneven_whistles = 0, wrong_looks = 0;
    std::array<int, kMaxPlayers> laughs = {};
    for (int i = 0; i < kMaxPlayers; ++i) game.match.players()[size_t(i)].look.which = {0, uint8_t(1 + i % 5), uint8_t(i % 9)};
    std::array<int, 2> wins = {0, 0};
    for (int t = 0; t < 60 * 60 * 10 && last != Stage::kMatchOver; ++t) {
        game.step();
        const RoundState& r = game.match.round();
        if (r.stage != last) {
            const bool fine = (last == Stage::kWaiting && r.stage == Stage::kHiding) || (last == Stage::kHiding && r.stage == Stage::kHunt) || (last == Stage::kHunt && (r.stage == Stage::kFrenzy || r.stage == Stage::kRoundOver || r.stage == Stage::kMatchOver)) ||
                              (last == Stage::kFrenzy && (r.stage == Stage::kRoundOver || r.stage == Stage::kMatchOver)) || (last == Stage::kRoundOver && r.stage == Stage::kHiding);
            wrong_order += !fine;
            if (r.stage == Stage::kHiding) {
                ++rounds;
                CHECK(int(r.hunting_side) != hunting, "side %d hunted twice in a row", hunting);
                hunting = r.hunting_side;
            }
            if (r.stage == Stage::kRoundOver || r.stage == Stage::kMatchOver) {
                const int side = r.winner == Team::kHunters ? hunting : 1 - hunting;
                ++wins[size_t(side)];
                CHECK(wins == r.wins, "the score says %d to %d", r.wins[0], r.wins[1]);
                CHECK((r.winner == Team::kProps) == (game.match.living_props() > 0), "%d Props left", game.match.living_props());
            }
            last = r.stage;
        }
        int whistles = 0;
        for (const Event& e : game.match.events()) {
            whistles += e.what == What::kWhistle;
            if (e.what == What::kDecoyPopped) wrong_looks += e.amount != 1 + e.player % 5;
            if (e.what != What::kLaugh) continue;
            const Player& p = game.match.players()[e.player];
            wrong_looks += e.detail != e.player % 9 || !p.actor.alive || p.actor.team != Team::kProps || r.winner != Team::kProps;
            ++laughs[e.player];
        }
        if (r.stage == Stage::kHiding || r.stage == Stage::kHunt) laughs = {};
        if (r.stage == Stage::kRoundOver && r.stage_ends == game.match.now() + 1)
            for (int i = 0; i < kMaxPlayers; ++i) {
                const Player& p = game.match.players()[size_t(i)];
                wrong_looks += laughs[size_t(i)] != int(p.present && p.actor.alive && p.actor.team == Team::kProps);
            }
        if (whistles && whistles != game.match.living_props()) ++uneven_whistles;
        for (const Player& p : game.match.players()) {
            if (!p.present || !p.actor.alive) continue;
            const float3 at = p.actor.motion.position;
            outside += !(abs(at.x) < 16.1f && abs(at.z) < 16.1f && at.y > -0.1f && at.y < 12);
            if (p.actor.team == Team::kProps) CHECK(p.actor.health > 0 && p.actor.changes >= 0 && p.actor.decoys >= 0 && p.actor.flashes >= 0, "a living Prop with %d health", p.actor.health);
        }
    }
    CHECK(last == Stage::kMatchOver && (wins[0] == 4 || wins[1] == 4), "ended %d to %d", wins[0], wins[1]);
    CHECK(rounds == wins[0] + wins[1] && rounds >= 4 && rounds <= 7, "%d rounds", rounds);
    CHECK(wrong_looks == 0, "%d decoys or laughs were not as their Prop wished", wrong_looks);
    CHECK(wrong_order == 0 && outside == 0 && uneven_whistles == 0, "%d stages out of order, %d steps outside the map, %d uneven whistles", wrong_order, outside, uneven_whistles);
}

void the_same_match_twice_is_the_same() {
    Rules rules = quick();
    rules.hiding_seconds = 3;
    BotMatch a(rules, 11), b(rules, 11);
    for (int t = 0; t < 60 * 20; ++t) a.step(), b.step();
    for (int i = 0; i < 8; ++i) {
        const Actor &x = a.match.players()[size_t(i)].actor, &y = b.match.players()[size_t(i)].actor;
        CHECK(length(x.motion.position - y.motion.position) == 0 && x.health == y.health && x.form == y.form, "player %d differs", i);
    }
    // Compare this number between systems and compilers: it must be the same on all of them.
    uint32_t print = 2166136261u;
    for (const Object& o : a.match.objects())
        for (float v : {o.pose.position.x, o.pose.position.y, o.pose.position.z, o.pose.turn.y, float(o.form)}) print = (print ^ std::bit_cast<uint32_t>(v)) * 16777619u;
    printf("After 20 seconds the match looks like %08x.\n", print);
}

void whistles_keep_time() {
    Rules rules = quick();
    rules.hunt_seconds = 200;
    Duel d(rules);
    Tick last = d.match.round().stage_began;
    int heard = 0;
    for (int t = 0; t < 60 * 150; ++t) {
        d.step();
        for (const Event& e : d.match.events()) {
            if (e.what != What::kWhistle) continue;
            const float gap = float(d.match.now() - last) / 60;
            CHECK(gap >= 19.9f && gap <= 25.1f, "whistled after %.1f s", gap);
            last = d.match.now();
            ++heard;
        }
    }
    CHECK(heard >= 5 && heard <= 7, "%d whistles in 150 s", heard);
}

void guns_keep_time_and_never_run_out() {
    Duel d;
    d.in[0].set_look(kPi, 0);  // Away from the Prop.
    d.step(40);  // Draw.
    d.heard.clear();
    d.in[0].buttons = kFire;
    d.step(120);
    const int shots = d.count(What::kShot);
    CHECK(shots >= 25 && shots <= 27, "the MP5 fired %d times in two seconds", shots);
    float highest = 0;
    for (int t = 0; t < 60 * 20; ++t) {
        d.step();
        highest = max(highest, d.h().kicked.x);
    }
    CHECK(d.count(What::kReload) >= 4, "reloaded %d times", d.count(What::kReload));
    CHECK(d.count(What::kShot) > 100, "only %d shots in 22 s", d.count(What::kShot));
    CHECK(highest > 4 && highest < 6, "recoil lifted the view %.2f degrees", highest);
    d.in[0].buttons = 0;
    d.step(60);
    CHECK(d.h().kicked.x < 0.02f && d.h().shot_heat < 0.02f, "recoil did not settle: %.3f", d.h().kicked.x);
    // A semi-automatic needs a new press for every shot.
    d.in[0].choice = 2;
    d.step(30);
    d.in[0].choice = 0;
    d.heard.clear();
    d.in[0].buttons = kFire;
    d.step(60);
    CHECK(d.count(What::kShot) == 1, "holding the trigger fired the sidearm %d times", d.count(What::kShot));
}

// A Hunter with this weapon in hand, looking away from the Prop.
Duel armed_with(const char* id) {
    Duel d;
    const int weapon = find_weapon(id);
    const int slot = int(weapon_table()[size_t(weapon)].slot());
    d.match.players()[0].loadout.weapon[slot] = uint8_t(weapon);
    give_weapons(d.h(), d.match.players()[0].loadout);
    d.in[0].set_look(kPi, 0);
    d.in[0].choice = uint8_t(slot + 1);
    d.step(40);
    d.in[0].choice = 0;
    return d;
}

// Everything about a selector, for every weapon that has one.
void a_selector_turns_single_shots_into_full_auto() {
    for (const Weapon& w : weapon_table()) {
        if (w.full_auto <= 0) continue;
        CHECK(!w.automatic && w.full_auto > w.shots_per_minute && w.magazine > 0, "%s has a selector that makes no sense", w.id);
        CHECK(int(w.pattern.size()) >= w.magazine, "%s has a pattern of %zu shots for a magazine of %d", w.id, w.pattern.size(), w.magazine);
        Duel d = armed_with(w.id);
        CHECK(!fires_on(d.h()), "%s comes on full auto", w.id);
        d.heard.clear();
        d.in[0].buttons = kFire;
        d.step(60);
        CHECK(d.count(What::kShot) == 1, "%s fired %d times on single shots", w.id, d.count(What::kShot));
        // The key while the trigger is down: it waits for the thumb, then goes on by itself.
        d.heard.clear();
        d.in[0].buttons = kFire | kFireMode;
        d.step();
        CHECK(fires_on(d.h()) && d.count(What::kFireMode) == 1 && d.heard.back().amount == 1 && d.heard.back().detail == find_weapon(w.id), "%s did not change over", w.id);
        int waited = 0;
        while (d.count(What::kShot) == 0 && waited < 60) d.step(), ++waited;
        CHECK(std::abs(waited - ticks(kModeTime)) <= 1, "%s fired %d steps after changing over", w.id, waited);
        CHECK(d.count(What::kFireMode) == 1, "holding the key goes on changing over");
        int took = 0;
        while (d.count(What::kShot) < 10 && took < 600) d.step(), ++took;
        const float rate = 9 * 3600.f / float(took);
        CHECK(std::abs(rate - w.full_auto) < w.full_auto * 0.06f, "%s fires %.0f times a minute on full auto", w.id, rate);
        // Not in the middle of a reload.
        while (d.h().reload_left <= 0) d.step();
        d.in[0].buttons = 0;
        d.step();
        d.press(0, kFireMode);
        CHECK(fires_on(d.h()), "%s changed over while it was being loaded", w.id);
        while (d.h().reload_left > 0) d.step();
        // Another weapon keeps its own.
        d.in[0].choice = 3;
        d.step(40);
        d.heard.clear();
        d.press(0, kFireMode);
        CHECK(d.count(What::kFireMode) == 0, "a knife has no selector");
        d.in[0].choice = uint8_t(int(w.slot()) + 1);
        d.step(60);
        d.in[0].choice = 0;
        CHECK(fires_on(d.h()), "%s forgot where its selector stood", w.id);
        d.heard.clear();
        d.press(0, kFireMode);
        CHECK(!fires_on(d.h()) && d.count(What::kFireMode) == 1 && d.heard[0].amount == 0, "%s does not go back to single shots", w.id);
        give_weapons(d.h(), d.match.players()[0].loadout);
        CHECK(d.h().full_auto == 0, "a new round begins with single shots");
    }
    // Where there is none, the key does nothing.
    Duel d = armed_with("mp5");
    d.heard.clear();
    d.press(0, kFireMode);
    CHECK(d.count(What::kFireMode) == 0 && fires_on(d.h()) && d.h().mode_left == 0, "the MP5 has no selector");
}

void every_weapon_climbs_in_its_own_way() {
    struct Climb {
        float first = 0, ten = 0, highest = 0, left = 0, right = 0, rest = 0;
    };
    const auto climb_of = [](const char* id, bool aimed, bool full_auto = false) {
        Duel d = armed_with(id);
        const Weapon& w = d.h().weapon();
        const uint16_t held = aimed ? kAim : 0;
        if (full_auto) d.press(0, kFireMode);
        d.in[0].buttons = held;
        d.step(30);
        d.heard.clear();
        Climb c;
        for (int t = 0; t < 60 * 6 && d.count(What::kShot) < w.magazine; ++t) {
            d.in[0].buttons = uint16_t(held | (fires_on(d.h()) || t % 2 == 0 ? kFire : 0));
            d.step();
            const float2 k = d.h().kicked + d.h().kicking;
            if (d.count(What::kShot) == 1) c.first = max(c.first, k.x);
            if (d.count(What::kShot) == 10) c.ten = max(c.ten, k.x);
            c.highest = max(c.highest, k.x), c.left = min(c.left, k.y), c.right = max(c.right, k.y);
        }
        d.in[0].buttons = held;
        const float2 last = d.h().kicked + d.h().kicking;
        while (d.h().kicked.x + d.h().kicking.x > 0.1f * last.x && c.rest < 5) d.step(), c.rest += 1 / 60.f;
        printf("%-14s %s: %.1f degrees for one shot, %.1f after ten, %.1f at most, %.1f to the left and %.1f to the right. Back within %.2f s.\n", id, full_auto ? "auto " : aimed ? "aimed" : "hip  ", c.first, c.ten, c.highest, -c.left, c.right, c.rest);
        return c;
    };
    const Climb mp5 = climb_of("mp5", false), m4 = climb_of("m4a1-s", false), ak = climb_of("ak-47", false), aimed = climb_of("ak-47", true), shotgun = climb_of("remington-870", false), pistol = climb_of("desert-eagle", false);
    CHECK(ak.ten > 8 && ak.highest > 9.5f && ak.highest < 13, "an AK-47 climbs %.1f degrees in ten shots and %.1f in all", ak.ten, ak.highest);
    CHECK(mp5.ten < m4.ten * 0.8f && m4.ten < ak.ten * 0.7f && mp5.first < m4.first && m4.first < ak.first, "%.1f, %.1f and %.1f degrees after ten shots", mp5.ten, m4.ten, ak.ten);
    CHECK(pistol.first > 4 && shotgun.first > pistol.first, "one shot lifts the pistol by %.1f and the shotgun by %.1f degrees", pistol.first, shotgun.first);
    CHECK(aimed.highest < ak.highest * 0.8f && aimed.highest > ak.highest * 0.7f, "aimed it still climbs %.1f of %.1f degrees", aimed.highest, ak.highest);
    CHECK(-ak.left > 2 && ak.right > 1.5f, "it wanders %.1f degrees to the left and %.1f to the right", -ak.left, ak.right);
    for (const Weapon& w : weapon_table()) {
        if (w.full_auto <= 0) continue;
        const Climb single = climb_of(w.id, false), full = climb_of(w.id, false, true);
        CHECK(full.ten > single.ten * 1.2f && full.highest < 18, "%s climbs %.1f degrees in ten shots on full auto and %.1f with single ones", w.id, full.ten, single.ten);
    }
    for (const Climb& c : {mp5, m4, ak, shotgun, pistol}) CHECK(c.rest > 0.2f && c.rest < 0.8f, "back at rest after %.2f s", c.rest);
}

void what_a_shooter_pulls_back_stays() {
    // Fires ten shots and pulls the view down as fast as it climbs, or not at all. Then lets go and does nothing more.
    for (const bool pulls : {true, false}) {
        Duel d = armed_with("ak-47");
        float yaw = kPi, pitch = 0;
        const auto step = [&](float2 pull, uint16_t buttons) {
            pitch -= pull.x, yaw -= pull.y;
            d.in[0].buttons = uint16_t(buttons | take_over(d.h(), yaw, pitch));
            d.in[0].set_look(yaw, pitch);
            d.step();
        };
        d.heard.clear();
        float furthest = 0;
        while (d.count(What::kShot) < 10) {
            const Eye eye = hunter_eye(d.h());
            // A little behind, as people are.
            step(pulls ? float2(eye.pitch, 0) * 0.3f : float2(), kFire);
            furthest = max(furthest, hunter_eye(d.h()).pitch);
        }
        const float before = hunter_eye(d.h()).pitch;
        float lowest = before, highest = before;
        for (int t = 0; t < 90; ++t) {
            step({}, 0);
            const float now = hunter_eye(d.h()).pitch;
            lowest = min(lowest, now), highest = max(highest, now);
        }
        const float after = hunter_eye(d.h()).pitch;
        if (pulls) CHECK(furthest < radians(4) && degrees(after) > -1 && degrees(lowest) > -1 && degrees(highest) < 2.5f, "pulled back, the view went from %.2f to %.2f degrees, by way of %.2f", degrees(before), degrees(after), degrees(lowest));
        else CHECK(degrees(before) > 8 && abs(degrees(after)) < 0.1f, "left alone, the view went from %.2f to %.2f degrees", degrees(before), degrees(after));
        CHECK(d.h().countered.x == 0 && abs(d.h().kicked.x) < 0.01f, "%.2f degrees of recoil are left over", d.h().kicked.x);
    }
}

// Calm when all is quiet, fast in a fight.
void a_fight_makes_hands_quick() {
    const auto primary = [](Duel& d, const char* id) {
        d.match.players()[0].loadout.weapon[0] = uint8_t(find_weapon(id));
        give_weapons(d.h(), d.match.players()[0].loadout);
        d.in[0].set_look(kPi, 0);  // Away from the Prop.
        d.step(40);
        d.heard.clear();
    };
    // Presses the key and gives back the seconds until the gun is loaded. The event has to say the same as the state.
    const auto reload = [](Duel& d) {
        d.press(0, kReload);
        CHECK(d.h().reload_left > 0 && d.count(What::kReload) == 1, "no reload began");
        for (const Event& e : d.heard)
            if (e.what == What::kReload) CHECK(e.seed == d.h().reload_style, "it says %u and does %d", e.seed, d.h().reload_style);
        int steps = 2;
        for (; d.h().reload_left > 0 && steps < 600; ++steps) d.step();
        d.heard.clear();
        return float(steps) * kStepSeconds;
    };
    const auto shoots = [](Duel& d, int shots) {
        d.in[0].buttons = kFire;
        while (d.count(What::kShot) < shots) d.step();
        d.in[0].buttons = 0;
        d.heard.clear();
    };
    for (const char* id : {"mp5", "m4a1-s", "ak-47"}) {
        const Weapon& w = weapon_table()[size_t(find_weapon(id))];
        const auto takes = [&](float seconds, float wanted) { return abs(seconds - wanted) < 0.04f; };
        Duel d;
        primary(d, id);
        // A few shots to see whether something is alive.
        for (int i = 0; i < 4; ++i) shoots(d, 4), d.step(60);
        float t = reload(d);
        CHECK(d.h().reload_style == 0 && takes(t, w.reload), "%s: after a few tests it took %.2f s", id, t);
        // Most of a magazine in one go, but not when that is long ago.
        shoots(d, w.magazine * 3 / 4);
        CHECK(in_a_fight(d.h()), "%s: they fire without an end and are calm", id);
        t = reload(d);
        CHECK(d.h().reload_style != 0 && takes(t, w.fast_reload), "%s: in a fight it took %.2f s", id, t);
        shoots(d, w.magazine * 3 / 4), d.step(60 * 5);
        t = reload(d);
        CHECK(d.h().reload_style == 0 && takes(t, w.reload), "%s: long after a fight it took %.2f s", id, t);
    }
    // One hit is enough, for a decoy as for a Prop.
    for (const bool decoy : {false, true}) {
        Duel d;
        primary(d, "mp5");
        d.become("wine-barrel");
        if (decoy) d.press(1, kDecoy), d.h().fight = 0;
        d.step(30);
        float3 target = d.prop_middle();
        if (decoy) {
            bool found = false;
            for (const Object& o : d.match.objects())
                if (o.kind == Object::Kind::kDecoy) target = o.pose.position + float3(0, 0.4f, 0), found = true;
            CHECK(found, "there is no decoy");
        }
        d.aim_at(target);
        d.step();
        d.press(0, kFire);
        CHECK(d.h().fight > 0.9f, "a hit on a %s leaves them calm", decoy ? "decoy" : "Prop");
        d.step(60 * 3);
        CHECK(in_a_fight(d.h()), "after three seconds they have forgotten it");
        d.step(60 * 3);
        CHECK(!in_a_fight(d.h()), "after six seconds they still think of it");
    }
    // In the Final Frenzy always, and there everything is quicker anyway.
    Rules soon = quick();
    soon.hunt_seconds = 14;
    Duel frenzy(soon);
    primary(frenzy, "ak-47");
    while (frenzy.match.round().stage == Stage::kHunt) frenzy.step();
    frenzy.h().loaded[0] = 5;
    CHECK(!in_a_fight(frenzy.h()), "there was no fight");
    const float quick_hands = reload(frenzy), wanted = frenzy.h().weapon().fast_reload / soon.frenzy_reload;
    CHECK(frenzy.h().reload_style != 0 && abs(quick_hands - wanted) < 0.04f, "in the frenzy it took %.2f s and not %.2f", quick_hands, wanted);
    // Every fast one turns up. Of two, never the same one three times in a row, and of three never twice.
    Rules rules = quick();
    rules.hunt_seconds = 600;
    for (const Weapon& w : weapon_table()) {
        if (!w.magazine || w.one_at_a_time) continue;
        CHECK(w.fast_reloads == 2 || w.fast_reloads == 3, "%s has %d fast reloads", w.id, w.fast_reloads);
        Duel d(rules);
        const int slot = int(w.slot());
        d.match.players()[0].loadout.weapon[slot] = uint8_t(find_weapon(w.id));
        give_weapons(d.h(), d.match.players()[0].loadout);
        d.in[0].set_look(kPi, 0);
        d.in[0].choice = uint8_t(slot + 1);
        d.step(40);
        d.in[0].choice = 0;
        d.heard.clear();
        int last = 0, same = 0, seen[kReloadStyles] = {};
        for (int i = 0; i < 40; ++i) {
            const bool empty = i % 2 == 0;
            d.h().fight = 1, d.h().loaded[slot] = int16_t(empty ? 0 : 1), ++d.h().shots;
            const float t = reload(d), wanted = empty ? w.fast_reload_empty : w.fast_reload;
            const int style = d.h().reload_style;
            CHECK(style != 0 && style <= w.fast_reloads && abs(t - wanted) < 0.04f, "%s: %s it took %.2f s", w.id, empty ? "empty" : "with a round in the chamber", t);
            same = style == last ? same + 1 : 1, last = style;
            ++seen[style];
            CHECK(same < (w.fast_reloads > 2 ? 2 : 3), "%s: the same one %d times", w.id, same);
        }
        for (int i = 1; i <= w.fast_reloads; ++i) CHECK(seen[i] >= 7, "%s: %s came %d times in 40", w.id, kReloadClips[i], seen[i]);
    }
    Duel d(rules);
    // Shell by shell, they stay as quick as they began.
    primary(d, "remington-870");
    d.h().loaded[0] = 0, d.h().fight = 1;
    d.press(0, kReload);
    d.step(60 * 4);
    CHECK(d.h().loaded[0] == 6 && d.count(What::kReload) == 6, "%d shells are in after four seconds", d.h().loaded[0]);
    for (const Event& e : d.heard)
        if (e.what == What::kReload) CHECK(e.seed == d.h().reload_style && e.seed != 0, "one shell was loaded in another way");
}

void shotgun_loads_shell_by_shell() {
    Duel d;
    d.match.players()[0].loadout.weapon[0] = uint8_t(find_weapon("remington-870"));
    give_weapons(d.h(), d.match.players()[0].loadout);
    d.h().loaded[0] = 2;
    d.step(40);
    // The first takes 0.35 s longer, because the hand has to leave the pump. Then one lands every 0.55 s.
    const auto shells_after = [&](int steps) { return d.step(steps), int(d.h().loaded[0]); };
    d.press(0, kReload);
    CHECK(shells_after(50) == 2 && shells_after(4) == 3, "the first shell came at the wrong time");
    CHECK(shells_after(28) == 3 && shells_after(6) == 4, "the second shell came at the wrong time");
    d.heard.clear();
    d.press(0, kFire);
    CHECK(d.count(What::kShot) == 1 && d.h().reload_left <= 0, "a reload could not be cut short: %d shots", d.count(What::kShot));

    // Empty, the first goes straight into the chamber, and the gun can fire at once. The tube comes after it.
    d.step(120);
    d.h().loaded[0] = 0;
    d.press(0, kReload);
    CHECK(shells_after(62) == 0 && shells_after(5) == 1, "the shell for the chamber came at the wrong time");
    CHECK(shells_after(50) == 1 && shells_after(5) == 2 && shells_after(33) == 3, "the shells for the tube came at the wrong time");
    d.step(200);
    d.h().loaded[0] = 0;
    d.press(0, kReload);
    d.step(68);
    d.heard.clear();
    d.press(0, kFire);
    CHECK(d.count(What::kShot) == 1 && d.h().loaded[0] == 0, "the shell in the chamber could not be fired");
}

// A gun with a slide that every named clip leaves where it was, except those that say otherwise.
struct Trial {
    Scene scene;
    std::vector<std::string> played;  // Every clip, in the order it started. A shell is a clip of its own.
    std::unique_ptr<Hands> hands;

    struct Move {
        const char* name;
        float length, ready, slide_from, slide_to;  // No slide track when both are 0.
    };
    explicit Trial(std::initializer_list<Move> moves) {
        auto m = std::make_shared<Model>();
        m->nodes = {{"weapon", -1, {}, 0}, {"slide", 0, {}, 0}};
        for (const Move& move : moves) {
            Clip c;
            c.name = move.name, c.length = move.length;
            c.events.push_back({0, move.name});
            if (move.ready > 0) c.events.push_back({move.ready, "ready"});
            if (move.slide_from != 0 || move.slide_to != 0) {
                Track t;
                t.node = 1, t.times = {0, move.length}, t.values = {0, 0, move.slide_from, 0, 0, move.slide_to};
                c.tracks.push_back(t);
            }
            m->clips.push_back(c);
        }
        hands = std::make_unique<Hands>(scene, add_model(scene, m));
    }
    void update(float seconds) {
        for (const ClipEvent* e : hands->update(scene, {}, seconds))
            if (e->name != "ready") played.push_back(e->name);
    }
    float slide() const { return scene.puppets[0].pose.joints[1].move.z; }
    std::string list() const {
        std::string all;
        for (const std::string& name : played) all += (all.empty() ? "" : " ") + name;
        return all;
    }
};

// Steps the match and shows the Hunter's hands what happened, as the game does.
void play(Duel& d, Trial& t, int steps) {
    for (int i = 0; i < steps; ++i) {
        const size_t before = d.heard.size();
        d.step();
        for (size_t e = before; e < d.heard.size(); ++e)
            if (d.heard[e].player == d.hunter) t.hands->act(d.heard[e], d.h());
        t.update(1 / 60.f);
    }
}

void hands_load_shell_by_shell() {
    const auto shotgun = [] {
        return Trial({{"draw", 0.8f, 0.5f, 0, 0}, {"fire", 0.88f, 0.72f, 0, 0}, {"reload-start", 0.35f, 0, 0, 0}, {"reload", 0.55f, 0.55f, 0, 0}, {"reload-end", 0.6f, 0, 0, 0}, {"reload-empty", 1.5f, 1.1f, 0, 0}});
    };
    const auto start = [](Duel& d, int shells) {
        d.match.players()[0].loadout.weapon[0] = uint8_t(find_weapon("remington-870"));
        give_weapons(d.h(), d.match.players()[0].loadout);
        d.h().loaded[0] = int16_t(shells);
        d.step(40);
        d.heard.clear();
        d.in[0].buttons = kReload;
    };
    {
        Duel d;
        Trial t = shotgun();
        start(d, 3);
        play(d, t, 2);
        d.in[0].buttons = 0;
        play(d, t, 200);
        CHECK(t.list() == "reload-start reload reload reload reload-end", "three shells played: %s", t.list().c_str());
    }
    {
        Duel d;
        Trial t = shotgun();
        start(d, 0);
        play(d, t, 2);
        d.in[0].buttons = 0;
        play(d, t, 320);
        CHECK(t.list() == "reload-empty reload-start reload reload reload reload reload reload-end", "an empty gun played: %s", t.list().c_str());
    }
    {
        // A shot cuts in, and nothing is left over from the reload.
        Duel d;
        Trial t = shotgun();
        start(d, 3);
        play(d, t, 2);
        d.in[0].buttons = 0;
        play(d, t, 60);
        d.in[0].buttons = kFire;
        play(d, t, 1);
        CHECK(t.hands->clip()->name == "fire", "a shot during a reload shows %s", t.hands->clip()->name.c_str());
        d.in[0].buttons = 0;
        play(d, t, 80);
        CHECK(t.played.back() == "fire", "after the shot came %s", t.list().c_str());
    }
    {
        // The rules can call a reload off without a shot. The hands still finish what they were doing.
        Trial t = shotgun();
        Actor a;
        a.loadout.weapon[0] = uint8_t(find_weapon("remington-870"));
        a.loaded[0] = 3;
        Event e;
        e.what = What::kReload;
        t.hands->act(e, a);
        for (int i = 0; i < 120; ++i) t.update(1 / 60.f);
        CHECK(t.list() == "reload-start reload reload-end", "a reload that was called off played: %s", t.list().c_str());
    }
    {
        // Nothing is lost between two clips, however the frames fall.
        Trial t = shotgun();
        t.hands->use(weapon_table()[size_t(find_weapon("remington-870"))]);
        for (int i = 0; i < 2; ++i) {
            while (!t.hands->fire()) t.update(0.007f);
        }
        while (!t.hands->ready()) t.update(0.007f);
        t.played.clear();
        CHECK(t.hands->reload(), "a used gun does not reload");
        t.update(0.35f + 0.55f + 0.01f);
        CHECK(t.list() == "reload-start reload" && t.hands->clip()->name == "reload", "one long frame played: %s", t.list().c_str());
        for (int i = 0; i < 300; ++i) t.update(0.013f);
        CHECK(t.list() == "reload-start reload reload reload-end" && !t.hands->reload(), "two shells played: %s", t.list().c_str());
    }
}

void an_empty_gun_stays_open() {
    Duel d;
    d.match.players()[0].loadout.weapon[1] = uint8_t(find_weapon("desert-eagle"));
    give_weapons(d.h(), d.match.players()[0].loadout);
    d.in[0].choice = 2;
    d.step(40);
    d.in[0].choice = 0;
    d.h().loaded[1] = 2;
    d.heard.clear();
    Trial t({{"draw", 0.5f, 0.28f, 0, 0}, {"inspect", 5, 4.7f, 0, 0}, {"fire", 0.38f, 0, 0.001f, 0}, {"fire-last", 0.38f, 0, 0, -0.05f}, {"reload", 1.9f, 1.7f, 0, 0}, {"reload-empty", 2.2f, 2, -0.05f, 0}});
    const auto press = [&](uint16_t button, int steps) {
        d.in[0].buttons = button;
        play(d, t, 1);
        d.in[0].buttons = 0;
        play(d, t, steps);
    };
    press(kFire, 30);
    CHECK(t.list() == "fire" && abs(t.slide()) < 1e-5f, "the first of two shots played: %s, and left the slide at %.3f", t.list().c_str(), t.slide());
    press(kFire, 30);
    CHECK(t.list() == "fire fire-last" && abs(t.slide() + 0.05f) < 1e-5f, "the last shot played: %s, and left the slide at %.3f", t.list().c_str(), t.slide());
    press(kInspect, 60);
    CHECK(t.played.back() == "inspect" && abs(t.slide() + 0.05f) < 1e-5f, "looking an empty gun over closed it: %.3f", t.slide());
    press(kReload, 140);
    CHECK(t.played.back() == "reload-empty" && abs(t.slide()) < 1e-5f, "the reload played: %s, and left the slide at %.3f", t.list().c_str(), t.slide());
    press(kInspect, 60);
    CHECK(abs(t.slide()) < 1e-5f, "a loaded gun is open: %.3f", t.slide());
    press(kFire, 30);
    press(kReload, 1);
    CHECK(t.played.back() == "reload", "a round was left, but it played: %s", t.list().c_str());

    // The Final Frenzy makes reloads faster, and nothing else.
    for (const bool reloading : {true, false}) {
        Trial f({{"reload", 1.8f, 0, 0, 0}, {"draw", 0.9f, 0, 0, 0}});
        f.hands->reload_speed = 1.2f;
        CHECK(reloading ? f.hands->reload() : f.hands->draw(), "could not start");
        int thousandths = 0;
        while (!f.hands->ready()) f.update(0.001f), ++thousandths;
        CHECK(std::abs(thousandths - (reloading ? 1500 : 900)) < 5, "%s took %d ms", reloading ? "a reload of 1.8 s" : "a draw of 0.9 s", thousandths);
    }
}

// Pressed once, a weapon is turned over. Pressed twice, it opens up, until a shot or a step puts an end to it.
void a_weapon_opens_up_for_a_look() {
    const auto start = [](Duel& d, const char* id) {
        d.match.players()[0].loadout.weapon[0] = uint8_t(find_weapon(id));
        give_weapons(d.h(), d.match.players()[0].loadout);
        d.step(60);
    };
    const auto trial = [] { return Trial({{"draw", 0.4f, 0.3f, 0, 0}, {"inspect", 5, 4.7f, 0, 0}, {"show", 10.24f, 9.99f, 0, 0}, {"fire", 0.2f, 0, 0, 0}, {"reload", 2, 1.8f, 0, 0}}); };
    const auto press = [](Duel& d, Trial& t, uint16_t button, int steps) {
        d.in[0].buttons = button;
        play(d, t, 1);
        d.in[0].buttons = 0;
        play(d, t, steps);
    };
    {
        Duel d;
        Trial t = trial();
        start(d, "m4a1-s");
        press(d, t, kInspect, 12);
        CHECK(t.played.back() == "inspect" && !d.h().showing, "one press played: %s", t.list().c_str());
        press(d, t, kInspect, 60);
        CHECK(t.played.back() == "show" && d.h().showing, "two presses played: %s", t.list().c_str());
        press(d, t, kInspect, 540);
        CHECK(t.list().ends_with("inspect show") && d.h().showing && t.hands->clip()->name == "show", "a third press or ten seconds changed it: %s", t.list().c_str());
        play(d, t, 60);
        CHECK(!d.h().showing && d.h().inspect_for <= 0, "it never ends");
        press(d, t, kInspect, 60);
        press(d, t, kInspect, 60);
        CHECK(t.list().ends_with("show inspect inspect"), "two slow presses played: %s", t.list().c_str());
    }
    for (const uint16_t button : {uint16_t(0), uint16_t(kJump), uint16_t(kFire), uint16_t(kReload)}) {
        Duel d;
        Trial t = trial();
        start(d, "m4a1-s");
        press(d, t, kFire, 30);
        press(d, t, kInspect, 6);
        press(d, t, kInspect, 90);
        CHECK(d.h().showing, "it did not open up");
        if (!button) d.in[0].set_move({0, 1});
        d.in[0].buttons = button;
        play(d, t, 2);
        CHECK(!d.h().showing && d.h().inspect_for <= 0, "button %d does not cut it short", button);
        if (button == kFire || button == kReload) CHECK(t.played.back() == (button == kFire ? "fire" : "reload"), "button %d played: %s", button, t.list().c_str());
    }
    // Every weapon opens up. An empty one, and one that has nothing to show, are only turned over.
    const auto twice = [&](const char* id, bool empty) {
        Duel d = armed_with(id);
        Trial t = trial();
        const bool opens = !empty && weapon_table()[size_t(find_weapon(id))].show > 0;
        CHECK(empty || opens, "%s has nothing to show", id);
        if (empty) d.h().loaded[0] = 0;
        d.heard.clear();
        press(d, t, kInspect, 6);
        press(d, t, kInspect, 30);
        CHECK(d.h().showing == opens && t.played.back() == (opens ? "show" : "inspect"), "%s played: %s", id, t.list().c_str());
    };
    for (const Weapon& w : weapon_table()) twice(w.id, false);
    twice("m4a1-s", true);
}

void shots_hit_props_and_tell_them_apart() {
    Duel d;
    d.become("wine-barrel");
    d.step(60);
    d.press(1, kDecoy);
    // Walk away from the decoy.
    d.in[1].set_move({-1, 0});
    d.step(50);
    d.in[1].set_move({0, 0});
    d.step(20);
    const Object* decoy = nullptr;
    for (const Object& o : d.match.objects())
        if (o.kind == Object::Kind::kDecoy) decoy = &o;
    CHECK(decoy, "no decoy was left behind");
    if (!decoy) return;
    const uint16_t decoy_id = decoy->id;
    auto shoot = [&](float3 at) {
        d.aim_at(at);
        d.step();
        d.heard.clear();
        d.press(0, kFire);
        d.step(12);
        for (const Event& e : d.heard)
            if (e.what == What::kImpact) return e;
        return Event{};
    };
    Event e = shoot(decoy->pose.position + float3(0, 0.6f, 0));
    CHECK(e.hit == HitKind::kDecoy && e.object == decoy_id, "hitting a decoy reported %d", int(e.hit));
    const int before = d.p().health;
    e = shoot(d.prop_middle());
    CHECK(e.hit == HitKind::kProp && e.amount > 0 && d.p().health == before - e.amount, "hitting a Prop reported %d for %d", int(e.hit), e.amount);
    e = shoot({5, 1.5f, 0.2f});
    CHECK(e.hit == HitKind::kScenery && e.material == Material::kPlaster && e.amount == 0, "hitting the wall reported %d", int(e.hit));
    int shots = 0;
    while (shots < 25 && e.hit != HitKind::kPop) e = shoot(d.prop_middle()), ++shots;
    CHECK(shots >= 6 && shots <= 14, "the barrel took %d shots", shots);
    CHECK(d.match.round().wins[0] == 1 && d.match.players()[0].score.pops == 1, "the Hunters did not get the round");
}

// The shooter sees others a little in the past. A shot must count where they were on that screen.
void shots_look_back_in_time() {
    for (int lag : {0, 4, 9, 30}) {
        Duel d;
        d.become("bread-crate");
        d.step(30);
        d.in[1].set_move({-1, 0});
        d.in[1].buttons = kSprint;
        std::vector<float3> trail;
        for (int t = 0; t < 40; ++t) {
            d.step();
            trail.push_back(d.prop_middle());
        }
        // The next step runs at now + 1. Aim at where the Prop was `lag` steps before now.
        d.aim_at(trail[trail.size() - 1 - size_t(lag)]);
        d.in[0].seen = (d.match.now() - uint32_t(lag)) * 256;
        d.in[0].buttons = kFire;
        d.heard.clear();
        d.step();
        bool hit = false;
        for (const Event& e : d.heard) hit = hit || (e.what == What::kImpact && e.hit == HitKind::kProp);
        const bool should = lag <= 9;  // Half a second is more than anyone is allowed.
        CHECK(hit == should, "a shot from %d steps ago %s", lag, hit ? "hit" : "missed");
    }
}

void form_changes_cost_charges_and_keep_damage() {
    Duel d;
    d.become("wine-barrel");
    d.p().health = int16_t(form_table()[size_t(d.p().form)].health / 2);
    std::set<uint16_t> numbers = {d.match.players()[1].object};
    for (int i = 0; i < 5; ++i) {
        d.press(1, kChange);
        numbers.insert(d.match.players()[1].object);
        d.step(40);
    }
    CHECK(d.count(What::kFormChange) == 3 && d.p().changes == 0, "%d changes", d.count(What::kFormChange));
    CHECK(numbers.size() == 1, "a Prop that changes becomes another object, so nobody sees the smoke");
    const float share = float(d.p().health) / float(form_table()[size_t(d.p().form)].health);
    CHECK(share > 0.48f && share < 0.55f, "changing form moved health to %.2f", share);
    for (int i = 0; i < 5; ++i) {
        d.press(1, kDecoy);
        d.step(40);
    }
    CHECK(d.count(What::kDecoyDropped) == 3, "%d decoys", d.count(What::kDecoyDropped));
    d.press(1, kFlash);
    d.step(40);
    d.press(1, kFlash);
    CHECK(d.count(What::kFlashUsed) == 1, "%d flashes", d.count(What::kFlashUsed));
}

void props_copy_what_they_point_at() {
    Duel d;
    d.become("cheese-wheel");
    d.step(30);
    // A decoy of something else to point at.
    d.become("amphora");
    d.step(5);
    d.press(1, kDecoy);
    d.become("cheese-wheel");
    d.in[1].set_move({0, 1});
    d.step(60);
    d.in[1].set_move({0, 0});
    d.step(30);
    const int amphora = find_form("amphora");
    bool found = false;
    for (int deg = -30; deg <= 10 && !found; ++deg) {
        d.in[1].set_look(kPi, radians(float(deg)));  // Look back at it.
        d.step(12);
        found = form_in_sight(d.p(), d.match.around(1)) == amphora;
    }
    CHECK(found, "the amphora was never under the aim point");
    // From the far side the amphora is between the camera and the Prop, which is no way to point at something.
    bool behind = false;
    for (int deg = -60; deg <= 60; deg += 2) {
        Actor turned = d.p();
        turned.yaw = 0;
        turned.pitch = radians(float(deg));
        behind |= form_in_sight(turned, d.match.around(1)) >= 0;
    }
    CHECK(!behind, "something behind the Prop is under the aim point");
    d.press(1, kCopy);
    CHECK(d.p().form == amphora && d.p().changes == 2, "copied form %d", d.p().form);
}

// Unless they look down, the aim point is on the world and not on their own body, however large that is.
void props_see_past_themselves() {
    Duel d;
    for (const char* form : {"market-cart", "wine-barrel", "watering-can"}) {
        if (find_form(form) < 0) continue;
        d.become(form);
        const float3 size = form_table()[size_t(d.p().form)].size;
        for (int turn = 0; turn < 16; ++turn)
            for (int deg = -10; deg <= 50; deg += 5) {
                Actor a = d.p();
                a.yaw = float(turn) * kPi / 8;
                a.pitch = radians(float(deg));
                const Eye eye = prop_eye(a, d.match.solids());
                const float3 at = a.motion.position;
                bool own = false;
                for (float far = 0; far < 8; far += 0.05f) {
                    const float3 p = rotate(inverse(a.turn), eye.at + eye.direction * far - at);
                    own |= abs(p.x) < size.x / 2 && abs(p.z) < size.z / 2 && p.y > 0 && p.y < size.y;
                }
                CHECK(!own, "a %s that turns to %d and looks up %d degrees sees itself", form, turn * 45 / 2, deg);
            }
    }
}

void camera_looks_over_what_is_low_and_behind() {
    Map m = field();
    const auto distance = [](Duel& d) {
        Actor a = d.p();
        a.yaw = 0;
        a.pitch = radians(-10);
        return length(prop_eye(a, d.match.solids()).at - d.prop_middle());
    };
    Duel open(quick(), m);
    open.become("watering-can");
    // The same place with a counter right behind it.
    m.solids.push_back({{SolidShape::Kind::kBox, {4, 0.6f, 0.5f}}, {{0, 0, -4.2f}, {}}, Material::kWood});
    Duel counter(quick(), m);
    counter.become("watering-can");
    const Eye eye = prop_eye(counter.p(), counter.match.solids());
    const float3 way = counter.prop_middle() + float3(0, 0.1f, 0) - eye.at;
    Skip map_only;
    map_only.all_bodies = true;
    CHECK(counter.match.solids().clear(eye.at, normalize(way), length(way), map_only), "the counter hides the Prop");
    CHECK(distance(counter) > distance(open) * 0.7f, "%.2f m away in the open, %.2f m with a counter behind", distance(open), distance(counter));
}

void computer_hunters_get_around() {
    int hunting = 0, pacing = 0;
    for (uint32_t seed = 1; seed <= 4; ++seed) {
        BotMatch game(quick(), seed);
        std::array<float3, kMaxPlayers> lo, hi, last;
        std::array<float, kMaxPlayers> walked = {};
        for (int t = 0; t < 60 * 50; ++t) {
            game.step();
            const bool fresh = t % 240 == 0;
            for (size_t i = 0; i < game.bots.size(); ++i) {
                const Actor& a = game.match.players()[i].actor;
                const float3 at = a.motion.position;
                if (!fresh && a.team == Team::kHunters && t % 240 == 239) {
                    ++hunting;
                    pacing += walked[i] > 7 && max(hi[i].x - lo[i].x, hi[i].z - lo[i].z) < 2.2f;
                }
                if (fresh) lo[i] = hi[i] = last[i] = at, walked[i] = 0;
                walked[i] += length(at - last[i]);
                lo[i] = min(lo[i], at), hi[i] = max(hi[i], at), last[i] = at;
            }
        }
    }
    CHECK(hunting > 100 && pacing * 25 < hunting, "%d of %d times a Hunter walked up and down in one spot for four seconds", pacing, hunting);
}

void locked_props_hold_perfectly_still() {
    Duel d;
    d.become("tavern-chair");
    d.in[1].set_look(0.7f, 0);
    d.step(60);
    d.press(1, kLock);
    d.step(40);
    CHECK(d.p().locked, "did not lock");
    const Pose before = d.p().pose();
    d.in[1].set_look(2.9f, 0.4f);
    d.in[1].set_move({1, 1});
    d.step(120);
    const Pose after = d.p().pose();
    CHECK(length(after.position - before.position) == 0 && likeness(after.turn, before.turn) > 0.9999999f, "a locked Prop moved %.5f m", length(after.position - before.position));
    CHECK(!d.match.object(d.match.players()[1].object)->sways, "a locked Prop sways");
    d.in[1].set_move({0, 0});
    d.in[1].buttons = kTurnLeft;
    d.step(30);
    d.in[1].buttons = 0;
    CHECK(likeness(d.p().turn, before.turn) < 0.97f, "a locked Prop could not be turned");
    d.press(1, kLock);
    CHECK(!d.p().locked, "did not unlock");
    // Just above the floor it goes down to the floor.
    d.press(1, kJump);
    while (d.p().motion.velocity.y > -3) d.step();
    while (d.p().motion.position.y > 0.2f) d.step();
    d.press(1, kLock);
    d.step(40);
    CHECK(d.p().locked && !d.p().hung && d.p().motion.position.y < 0.01f, "locked %.2f m above the floor", d.p().motion.position.y);
}

void props_freeze_in_the_air() {
    Duel d;
    d.become("tavern-chair");
    d.in[1].set_look(0.7f, 0);
    d.step(60);
    const auto jump = [&] {
        d.press(1, kJump);
        while (d.p().motion.velocity.y > 1) d.step();
    };
    jump();
    d.press(1, kLock);
    d.step(40);
    const float high = d.p().motion.position.y;
    const Pose before = d.p().pose();
    CHECK(d.p().locked && high > 0.8f, "locked %.2f m up", high);
    CHECK(d.match.object(d.match.players()[1].object)->hangs, "nobody can tell that it hangs in the air");
    d.in[1].set_move({1, 1});
    d.step(200);
    d.in[1].set_move({});
    CHECK(length(d.p().pose().position - before.position) == 0, "it drifts");
    // A decoy dropped there stays there too, and a new form as well.
    d.press(1, kDecoy);
    CHECK(abs(d.match.objects().back().pose.position.y - high) < 0.01f && d.match.objects().back().hangs, "the decoy fell to %.2f m", d.match.objects().back().pose.position.y);
    d.step(60);
    const int form = d.p().form;
    d.press(1, kChange);
    CHECK(d.p().form != form && d.p().locked && d.p().motion.position.y > high - 0.05f, "changed in the air it is %.2f m up", d.p().motion.position.y);
    // Letting go it falls, and cannot freeze again before it has landed. Or it could climb on nothing.
    d.press(1, kJump);
    CHECK(!d.p().locked && !d.p().motion.grounded, "still up there");
    d.press(1, kJump);
    CHECK(d.p().motion.velocity.y < 0, "jumped in mid-air");
    d.press(1, kLock);
    CHECK(!d.p().locked && d.p().lock_waiting, "froze twice in one jump");
    d.step(60);
    CHECK(d.p().locked && !d.p().hung && d.p().motion.position.y < 0.02f, "did not lock on landing");
    d.press(1, kLock);
    jump();
    d.press(1, kLock);
    CHECK(d.p().locked && d.p().hung, "cannot freeze in the next jump");
    // Hunters can shoot it up there.
    d.h().motion.position = {0, 0.01f, d.p().motion.position.z + 6};
    d.h().aim = 0;
    d.aim_at(d.prop_middle());
    d.step(30);
    const int health = d.p().health;
    d.in[0].buttons = kFire;
    d.step(30);
    CHECK(d.p().health < health || !d.p().alive, "six shots from below did nothing");
}

void flashes_blind_hunters_in_sight() {
    for (bool behind_wall : {false, true}) {
        Duel d;
        d.become("cheese-wheel");
        d.h().motion.position = behind_wall ? float3(7, 0.01f, 3) : float3(-4, 0.01f, 3);
        d.p().motion.position = behind_wall ? float3(7, 0.01f, -2) : float3(-4, 0.01f, -2);
        d.step(5);
        d.press(1, kFlash);
        CHECK((d.h().blind > 0) == !behind_wall, "behind a wall: %d, blind for %.1f s", behind_wall, d.h().blind);
        if (behind_wall) continue;
        d.in[0].set_move({0, 1});
        d.step(30);
        const float slow = length(d.h().motion.velocity);
        d.step(60 * 4);
        CHECK(d.h().blind == 0, "still blind after four seconds");
        d.h().motion.position = {-4, 0.01f, 8};
        d.step(30);
        CHECK(slow < 0.7f * length(d.h().motion.velocity), "%.1f m/s slowed, %.1f m/s normally", slow, length(d.h().motion.velocity));
    }
}

void hunters_wait_while_props_hide() {
    Rules rules = quick();
    rules.hiding_seconds = 3;
    Match match(field(), rules, 3);
    match.add_player("Hunter");
    match.add_player("Prop");
    match.start_early = true;
    std::array<Input, kMaxPlayers> in;
    while (match.round().stage != Stage::kHiding) match.step(in);
    const float3 hunter = match.players()[0].actor.motion.position, prop = match.players()[1].actor.motion.position;
    in[0].buttons = in[1].buttons = kFire | kSprint;
    in[0].set_move({0, 1});
    in[1].set_move({0, 1});
    int shots = 0;
    for (int t = 0; t < 120; ++t) {
        match.step(in);
        for (const Event& e : match.events()) shots += e.what == What::kShot;
    }
    CHECK(length(match.players()[0].actor.motion.position - hunter) < 0.1f && shots == 0, "a Hunter moved or fired %d shots while hiding", shots);
    CHECK(length(match.players()[1].actor.motion.position - prop) > 5, "a Prop could not move while hiding");
}

void tiny_props_outrun_large_ones() {
    float speed[4] = {};
    const char* forms[4] = {"", "wine-barrel", "amphora", "cheese-wheel"};
    for (int tier = 1; tier <= 3; ++tier) {
        Duel d;
        d.become(forms[tier]);
        d.in[1].set_look(kPi, 0);
        d.in[1].buttons = kSprint;
        d.in[1].set_move({0, -1});
        d.step(60);
        speed[tier] = length(d.p().motion.velocity);
    }
    CHECK(speed[1] < speed[2] && speed[2] < speed[3] && speed[3] > 7, "%.1f, %.1f, %.1f m/s", speed[1], speed[2], speed[3]);
}

}  // namespace

// A gap below something, or an odd place, would tell a Prop from the scenery.
void everything_stands_on_the_ground() {
    const auto on_something = [](const Solids& solids, ShapeId shape, const Pose& pose, const Skip& skip, bool& map) {
        std::vector<Touch> below;
        solids.touches(shape, pose, 0.012f, skip, below);
        bool any = false;
        for (const Touch& t : below)
            if (t.normal.y > 0.6f) any = true, map = map || !t.body;
        return any;
    };
    size_t fewest = 1000;
    int locked = 0;
    for (uint64_t seed = 1; seed <= 20; ++seed) {
        BotMatch game(Rules{}, uint32_t(seed));
        const Match& m = game.match;
        while (m.round().stage != Stage::kHiding) game.step();
        fewest = std::min(fewest, m.objects().size());
        for (const Object& o : m.objects()) {
            if (o.kind != Object::Kind::kLoose) continue;
            Skip skip;
            skip.self = o.id;
            bool map = false;
            CHECK(on_something(m.solids(), o.form, o.pose, skip, map) && map, "seed %d: a %s hangs in the air or stands on another object at %.2f %.2f %.2f", int(seed), form_table()[o.form].id,
                  double(o.pose.position.x), double(o.pose.position.y), double(o.pose.position.z));
        }
        while (m.round().stage != Stage::kHunt) game.step();
        for (const Player& p : m.players()) {
            if (!p.actor.alive || !p.actor.locked) continue;
            ++locked;
            Skip skip;
            skip.self = p.object;
            skip.living = true;
            bool map = false;
            CHECK(p.actor.hung || on_something(m.solids(), ShapeId(p.actor.form), p.actor.rest, skip, map), "seed %d: a locked %s hangs in the air", int(seed), form_table()[size_t(p.actor.form)].id);
        }
    }
    CHECK(fewest > 60 && locked > 20, "only %zu objects and %d locked Props", fewest, locked);
}

int main() {
    everything_stands_on_the_ground();
    health_follows_size();
    a_match_plays_to_the_end();
    the_same_match_twice_is_the_same();
    whistles_keep_time();
    guns_keep_time_and_never_run_out();
    a_selector_turns_single_shots_into_full_auto();
    every_weapon_climbs_in_its_own_way();
    what_a_shooter_pulls_back_stays();
    a_fight_makes_hands_quick();
    shotgun_loads_shell_by_shell();
    hands_load_shell_by_shell();
    an_empty_gun_stays_open();
    a_weapon_opens_up_for_a_look();
    shots_hit_props_and_tell_them_apart();
    shots_look_back_in_time();
    form_changes_cost_charges_and_keep_damage();
    props_copy_what_they_point_at();
    props_see_past_themselves();
    camera_looks_over_what_is_low_and_behind();
    computer_hunters_get_around();
    locked_props_hold_perfectly_still();
    props_freeze_in_the_air();
    flashes_blind_hunters_in_sight();
    hunters_wait_while_props_hide();
    tiny_props_outrun_large_ones();
    return report();
}
