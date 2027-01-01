// Checks online play with a server and up to 12 players in one program, over a connection that can be
// made as bad as we like. Run with: ctest --test-dir build
#include <cstring>
#include <map>
#include <set>

#include "bot_match.h"
#include "check.h"
#include "net/client.h"
#include "net/local_link.h"
#include "net/server.h"
#include "net/steady.h"
#include "play/hunters.h"

using namespace ph;

namespace {

Rules quick() {
    Rules r;
    r.team_size = 6;
    r.waiting_seconds = 0.5f;
    r.hiding_seconds = 5;
    r.hunt_seconds = 40;
    r.frenzy_seconds = 10;
    r.round_over_seconds = 1;
    r.whistle_every_min = 6;
    r.whistle_every_max = 8;
    r.last_catch_seconds = 0;
    return r;
}

// Twelve people on their own machines. Each is steered by a bot, but everything it does goes through
// the network like anyone else's keys.
struct Party {
    LocalNetwork network;
    Server server;
    std::vector<std::unique_ptr<Client>> clients;
    std::vector<Bot> brains;
    double seconds = 0;

    static ServerOptions options(const Rules& rules) {
        ServerOptions o;
        o.rules = rules;
        o.bots = false;
        o.seed = 1234;
        return o;
    }
    Party(const Weather& weather, int people, const Rules& rules = quick()) : network(weather), server(network.server(), options(rules)) {
        const auto paths = std::make_shared<const Paths>(make_plaza());
        for (int i = 0; i < people; ++i) {
            Hello hello;
            hello.name = "Player " + std::to_string(i + 1);
            clients.push_back(std::make_unique<Client>(network.join(), hello));
            brains.emplace_back(paths, uint32_t(i) * 77 + 3);
        }
    }
    void step() {
        network.advance(1.0 / 60);
        seconds += 1.0 / 60;
        server.step();
        for (size_t i = 0; i < clients.size(); ++i) {
            Client& c = *clients[i];
            c.advance(1.0 / 60, [&] { return brains[i].think(server.match(), c.player()); });
        }
    }
    void everyone_ready() {
        for (int i = 0; i < 60 * 3; ++i) step();
        Wish wish;
        wish.ready = true;
        for (auto& c : clients) c->wish(wish);
    }
};

void bits() {
    BitWriter w;
    w.bits(5, 3);
    w.number(0);
    w.number(1234567);
    w.f32(-1.5f);
    w.text("Doña Rosa");
    w.flag(true);
    BitReader r(w.bytes());
    CHECK(r.bits(3) == 5 && r.number() == 0 && r.number() == 1234567 && r.f32() == -1.5f && r.text() == "Doña Rosa" && r.flag() && r.ok(), "bits do not come back");
    for (int i = 0; i < 20; ++i) r.bits(8);
    CHECK(!r.ok(), "reading past the end goes unnoticed");
    CHECK(clean_name("  Ed\x07 \xE2\x80\xAE  B  ") == "Ed B", "got '%s'", clean_name("  Ed\x07 \xE2\x80\xAE  B  ").c_str());
    CHECK(clean_name("") == "Player", "no name");
    CHECK(clean_name("\xC3") == "Player", "broken text gets through");
}

bool equal(const View& a, const View& b) {
    return a.tick == b.tick && a.round == b.round && a.objects == b.objects && a.hunters == b.hunters && a.mates == b.mates && same(a.me, b.me) && a.my_object == b.my_object;
}

void poses() {
    uint32_t seed = 5;
    const auto random = [&] {
        seed = seed * 1664525 + 1013904223;
        return float(seed >> 8) / 8388608.f - 1;
    };
    for (int i = 0; i < 2000; ++i) {
        const Pose p{{random() * 40, random() * 10, random() * 40}, unit(Quat{random(), random(), random(), random()})};
        const Pose q = on_grid(p);
        CHECK(length(p.position - q.position) < 0.002f, "a place moved by %f", double(length(p.position - q.position)));
        CHECK(length(rotate(p.turn, {1, 0, 0}) - rotate(q.turn, {1, 0, 0})) < 0.003f, "a turn changed by %f", double(length(rotate(p.turn, {1, 0, 0}) - rotate(q.turn, {1, 0, 0}))));
        CHECK(to_grid(q) == to_grid(on_grid(q)), "the grid is not steady");
    }
}

// Plays with twelve people and checks that everyone sees the same match.
void connection(const char* name, const Weather& weather, float most_corrections, float most_down, float most_up) {
    Party party(weather, 12);
    party.everyone_ready();
    // Remember where everyone really was, to compare with what each screen showed.
    std::map<Tick, std::array<float3, kMaxPlayers>> truth;
    double wrong = 0, worst = 0;
    long looked = 0, rounds = 0;
    const size_t down = party.network.bytes_to_clients, up = party.network.bytes_to_server;
    const double from = party.seconds;
    int hits_made = 0, hits_shown = 0, whistles = 0, pops = 0, pops_shown = 0;
    size_t biggest = 0;
    int began[12] = {};
    for (size_t i = 0; i < 12; ++i) began[i] = party.clients[i]->health().corrections;
    for (int t = 0; t < 60 * 70; ++t) {
        party.step();
        const Match& match = party.server.match();
        for (int i = 0; i < kMaxPlayers; ++i) truth[match.now()][size_t(i)] = match.players()[size_t(i)].actor.motion.position;
        if (truth.size() > 120) truth.erase(truth.begin());
        for (const Event& e : match.events()) {
            hits_made += e.what == What::kImpact;
            pops += e.what == What::kPropPopped;
            rounds += e.what == What::kStageBegan && Stage(e.detail) == Stage::kHiding;
        }
        for (auto& c : party.clients) {
            for (const Event& e : c->take_events()) {
                hits_shown += e.what == What::kImpact && e.player == c->player();
                whistles += e.what == What::kWhistle;
                pops_shown += e.what == What::kPropPopped;
            }
            if (!c->ready()) continue;
            biggest = std::max(biggest, c->things().size());
            const auto a = truth.find(Tick(c->on_screen())), b = truth.find(Tick(c->on_screen()) + 1);
            if (a == truth.end() || b == truth.end()) continue;
            for (const Client::Figure& f : c->hunters()) {
                const float3 p = a->second[f.player], q = b->second[f.player];
                if (length(q - p) > 0.4f) continue;  // Moved to the start of a round.
                const double off = double(length(f.position - mix(p, q, float(c->on_screen() - double(a->first)))));
                wrong += off;
                worst = std::max(worst, off);
                ++looked;
            }
        }
    }
    const double lasted = party.seconds - from;
    const double down_rate = double(party.network.bytes_to_clients - down) / lasted / 12 / 1000, up_rate = double(party.network.bytes_to_server - up) / lasted / 12 / 1000;
    int corrections = 0, jumps = 0;
    float largest = 0, lead = 0, delay = 0;
    for (size_t i = 0; i < 12; ++i) {
        const Client& c = *party.clients[i];
        CHECK(c.state() == Client::State::kPlaying && c.ready(), "player %zu is not in the match", i);
        corrections += c.health().corrections - began[i];
        largest = std::max(largest, c.health().largest_correction);
        lead += c.health().lead / 12;
        delay += c.health().delay / 12;
        jumps += c.health().jumps;
    }
    const double per_minute = corrections / lasted / 12 * 60;
    printf("%s: %.1f KB/s down, %.1f KB/s up, %.1f corrections a minute (largest %.0f cm), others drawn %.1f cm off (worst %.0f), inputs %.1f steps early, screen %.1f steps late, %d clock jumps, %ld rounds, %d pops\n", name, down_rate, up_rate, per_minute,
           double(largest) * 100, wrong / double(looked) * 100, worst * 100, double(lead), double(delay), jumps, rounds, pops);
    CHECK(rounds > 0 && whistles > 0 && pops > 0 && biggest > 60, "not much of a match: %ld rounds, %d whistles, %d pops, %zu objects", rounds, whistles, pops, biggest);
    CHECK(down_rate < double(most_down) && up_rate < double(most_up), "too much traffic");
    CHECK(per_minute < double(most_corrections), "too many corrections");
    CHECK(wrong / double(looked) < 0.02, "others are drawn in the wrong place");
    CHECK(hits_shown >= hits_made * 95 / 100, "%d of %d hits were shown", hits_shown, hits_made);
    CHECK(pops_shown >= (pops - 1) * 12, "%d of %d pops were shown", pops_shown, pops * 12);
}

// Every view must come back exactly as it was written, from any earlier one.
void views() {
    BotMatch game(quick(), 11);
    std::vector<Knowledge> minds;
    for (uint32_t i = 0; i < 12; ++i) minds.emplace_back(std::make_shared<const Sight>(game.match.map()), i + 1);
    std::array<View, 12> base;
    size_t largest = 0;
    for (int t = 0; t < 60 * 30; ++t) {
        game.step();
        for (int i = 0; i < 12; ++i) {
            View view, back;
            minds[size_t(i)].look(game.match, i, base[size_t(i)], kNewObjects, view);
            const Bytes bytes = write_update({view.tick, base[size_t(i)].tick, 3}, view, base[size_t(i)]);
            largest = std::max(largest, bytes.size());
            BitReader in(bytes);
            kind_from_server(in);
            UpdateHead head;
            read_update_head(in, head);
            back.tick = head.tick;
            CHECK(head.base == base[size_t(i)].tick && read_view(in, back, base[size_t(i)]) && equal(view, back), "a view changed on the way");
            if ((t + i) % 9 == 0) base[size_t(i)] = view;
        }
    }
    CHECK(largest < 1100, "an update of %zu bytes does not fit in one packet", largest);
}

// Reads everything Hunters are sent, as a cheat would.
void secrets() {
    BotMatch game(quick(), 5);
    std::vector<Knowledge> minds;
    for (uint32_t i = 0; i < 12; ++i) minds.emplace_back(std::make_shared<const Sight>(game.match.map()), i + 1);
    std::array<View, 12> before;
    std::array<std::set<int>, 12> changed;  // Things that took another form while a Hunter knew them.
    long in_sight = 0, unseen = 0, covered = 0, hidden = 0, whistles = 0, exact = 0;
    for (int t = 0; t < 60 * 100; ++t) {
        game.step();
        const Match& m = game.match;
        for (int i = 0; i < 12; ++i) game.match.players()[size_t(i)].look.which = {uint8_t(1 + i % 8), 2, 3};
        const Stage stage = m.round().stage;
        for (int i = 0; i < 12; ++i) {
            const Actor& me = m.players()[size_t(i)].actor;
            View view;
            minds[size_t(i)].look(m, i, before[size_t(i)], kNewObjects, view);
            std::vector<Event> events;
            minds[size_t(i)].listen(m, i, events);
            if (me.team != Team::kHunters) continue;
            if (stage == Stage::kHiding) CHECK(view.objects.empty() && view.round.whistle_at == 0, "Hunters know something while the Props hide");
            CHECK(view.mates.empty(), "a Hunter is told about living Props");
            for (const Event& e : events) {
                const bool of_prop = e.player < kMaxPlayers && m.players()[e.player].actor.team == Team::kProps;
                if (e.what == What::kPropPopped) continue;
                if (e.what == What::kPropHurt) CHECK(e.object == 0 && e.detail == 0 && e.amount == 0 && length(e.at) == 0, "the feed tells where a Prop is");
                else CHECK(!of_prop && e.object == 0, "event %d names a Prop", int(e.what));
                if (e.what == What::kFormChange || e.what == What::kDecoyDropped) CHECK(e.detail == 0, "a sound tells the form");
                if (e.what == What::kWhistle) {
                    ++whistles;
                    for (const Object& o : m.objects())
                        if (o.kind == Object::Kind::kProp) exact += length(float2(o.pose.position.x - e.at.x, o.pose.position.z - e.at.z)) < 0.02f;
                }
            }
            const float3 eye = hunter_eye(me).at;
            for (const SeenObject& o : view.objects) {
                const SeenObject* was = before[size_t(i)].object(o.id);
                if (!was) changed[size_t(i)].erase(o.id);
                else if (was->form != o.form) changed[size_t(i)].insert(o.id);
                CHECK(!o.smoke || changed[size_t(i)].count(o.id), "the colour of smoke that nobody saw gives a Prop away");
                if (was && !(was->pose == o.pose)) {
                    const float3 p = from_grid(o.pose).position, q = from_grid(was->pose).position;
                    // A number may only follow something the Hunter could watch all the way.
                    CHECK(length(p - q) < 0.6f, "object %d jumped %.1f m under the same number", o.id, double(length(p - q)));
                }
            }
            if (t % 7 == i % 7 && (stage == Stage::kHunt || stage == Stage::kFrenzy) && m.now() > m.round().stage_began + 30) {
                // A Prop in plain view must be there, and in the right place.
                for (const Object& o : m.objects()) {
                    if (o.kind != Object::Kind::kProp) continue;
                    const float3 size = form_table()[o.form].size;
                    bool clear = false;
                    Skip skip;
                    skip.all_bodies = true;
                    for (int k = 0; k < 5 && !clear; ++k) {
                        const float3 at = o.pose.position + rotate(o.pose.turn, {(k == 1 ? 0.45f : k == 2 ? -0.45f : 0) * size.x, size.y * (k == 3 ? 0.95f : 0.5f), (k == 4 ? 0.45f : 0) * size.z});
                        RayHit hit;
                        clear = !m.solids().ray(eye, normalize(at - eye), length(at - eye), skip, hit);
                    }
                    const GridPose pose = to_grid(as_seen(o, m.now()));
                    const bool shown = std::any_of(view.objects.begin(), view.objects.end(), [&](const SeenObject& s) { return s.form == o.form && s.pose == pose; });
                    const bool known = std::any_of(before[size_t(i)].objects.begin(), before[size_t(i)].objects.end(), [&](const SeenObject& s) { return s.form == o.form && s.pose == pose; });
                    if (clear) ++in_sight, unseen += !shown;
                    else if (!known) ++covered, hidden += !shown;
                }
            }
            before[size_t(i)] = std::move(view);
        }
    }
    printf("Secrets: of %ld times a Prop was in plain view, %ld were not sent. Of %ld times out of sight, %ld were kept back. %ld whistles, %ld at the exact place.\n", in_sight, unseen, covered, hidden, whistles, exact);
    CHECK(in_sight > 500 && unseen == 0, "Hunters cannot see %ld of %ld Props in plain view", unseen, in_sight);
    CHECK(hidden > 100, "only %ld of %ld are kept back", hidden, covered);
    CHECK(whistles > 50 && exact * 20 < whistles, "whistles give the exact place away");
}

// Notes every piece of a replay that comes past, as a cheat would.
struct Overheard : ClientLink {
    std::unique_ptr<ClientLink> link;
    std::function<void(const ReplayPieces::Piece&)> hear;
    Overheard(std::unique_ptr<ClientLink> l, std::function<void(const ReplayPieces::Piece&)> h) : link(std::move(l)), hear(std::move(h)) {}
    State state() const override { return link->state(); }
    void receive(std::vector<Bytes>& out) override {
        const size_t before = out.size();
        link->receive(out);
        for (size_t i = before; i < out.size(); ++i) {
            BitReader in(out[i]);
            ReplayPieces::Piece piece;
            if (kind_from_server(in) == FromServer::kReplay && read_replay_piece(in, piece)) hear(piece);
        }
    }
    void send(const Bytes& bytes, Delivery delivery) override { link->send(bytes, delivery); }
    void flush() override { link->flush(); }
    int ping_ms() const override { return link->ping_ms(); }
};

// A caught Prop sees how it was found, everyone sees the last catch of a round once it is over, and until then no
// Hunter is sent any of it.
void replays() {
    Rules rules = quick();
    rules.last_catch_seconds = 4;
    Party party({0.035f, 0.01f, 0.01f}, 0, rules);
    size_t bytes = 0, largest = 0;
    int told_early = 0;
    std::array<size_t, kMaxPlayers> own = {};
    const Match& match = party.server.match();
    const auto paths = std::make_shared<const Paths>(make_plaza());
    for (int i = 0; i < 12; ++i) {
        Hello hello;
        hello.name = "Player " + std::to_string(i + 1);
        party.clients.push_back(std::make_unique<Client>(std::make_unique<Overheard>(party.network.join(), [&, i](const ReplayPieces::Piece& p) {
            const Stage stage = match.round().stage;
            const Actor& a = match.players()[size_t(party.clients[size_t(i)]->player())].actor;
            const bool over = stage == Stage::kRoundOver || stage == Stage::kMatchOver;
            told_early += !over && (p.last_catch || a.team != Team::kProps || a.alive);
            own[size_t(i)] += p.last_catch ? 0 : p.bytes.size();
        }), hello));
        party.brains.emplace_back(paths, uint32_t(i) * 77 + 3);
    }
    party.everyone_ready();

    // The truth, to compare with.
    struct Step {
        std::array<Actor, kMaxPlayers> all;
        std::vector<Object> objects;
    };
    std::map<Tick, Step> truth;
    struct Pop {
        Event event;
        double at;
        int left;
    };
    std::vector<Pop> pops;
    int own_seen = 0, shared = 0, no_catch = 0, shots = 0, marked = 0, other_than_it_was = 0, on_the_run = 0;
    float slowest = 0, furthest = 0;
    int round = 0;
    const auto check = [&](const Replay& r, const Pop& pop) {
        CHECK(r.hunter == pop.event.other && r.prop == pop.event.player && r.form == pop.event.detail, "the replay is of another catch");
        CHECK(r.views.front().tick <= r.from + 1 && r.popped - r.from <= Tick(ticks(kReplayBefore)), "it begins at the wrong time");
        bool pops_in_it = false, seen = false;
        for (const View& v : r.views) {
            if (v.tick >= r.popped) CHECK(!v.object(pop.event.object), "the Prop is still there after it popped");
            else seen = seen || v.object(pop.event.object);
            const auto then = truth.find(v.tick);
            if (then == truth.end()) continue;  // A last catch can be long ago when the round ends.
            furthest = max(furthest, length(v.me.motion.position - then->second.all[r.hunter].motion.position));
            CHECK(v.mates.empty() && v.my_object == 0 && v.round == RoundFacts(), "it tells more than it shows");
            // The others as they were when this Hunter saw them, with what they did.
            const bool remembered = truth.begin()->first + 60 <= v.tick;  // Of a catch long ago the time before is forgotten first.
            for (const SeenHunter& h : v.hunters) {
                bool so = !remembered;
                for (Tick back = 0; back < 60 && !so && back <= v.tick; ++back)
                    if (const auto when = truth.find(v.tick - back); when != truth.end()) so = from_outside(h.player, when->second.all[h.player]) == h;
                other_than_it_was += !so;
                on_the_run += h.sliding || h.breath < 15;
            }
        }
        for (const auto& [tick, e] : r.events) {
            pops_in_it = pops_in_it || (e.what == What::kPropPopped && e.player == r.prop && tick == r.popped);
            shots += e.player == r.hunter && (e.what == What::kShot || e.what == What::kSwing);
            const auto then = truth.find(tick);
            // A Prop that is still hiding must not be named.
            if (e.player < kMaxPlayers && e.player != r.prop && e.what != What::kPropPopped && then != truth.end()) marked += then->second.all[e.player].team == Team::kProps;
            marked += e.object != 0;
        }
        CHECK(pops_in_it, "it does not show the catch");
        CHECK(seen, "the Prop was never there");
    };
    std::vector<bool> shown(12);
    for (int t = 0; t < 60 * 240 && shared < 3; ++t) {
        party.step();
        Step now;
        for (size_t i = 0; i < now.all.size(); ++i) now.all[i] = match.players()[i].actor;
        now.objects = match.objects();
        truth[match.now()] = std::move(now);
        if (truth.size() > 1200) truth.erase(truth.begin());
        if (match.round().round != round) {
            round = match.round().round;
            pops.clear();
            shown.assign(12, false);
        }
        for (const Event& e : match.events())
            if (e.what == What::kPropPopped) pops.push_back({e, party.seconds, match.living_props()});
        for (auto& c : party.clients) {
            const auto r = c->own_catch();
            const Pop* pop = nullptr;
            for (const Pop& p : pops)
                if (p.event.player == c->player()) pop = &p;
            if (r && c->round().round == round) CHECK(pop, "somebody who was not caught has a replay of it");
            if (!r || !pop || shown[size_t(c->player())]) continue;
            // The end of the round cuts it short, and the last catch comes instead.
            if (match.round().stage == Stage::kHunt || match.round().stage == Stage::kFrenzy) slowest = max(slowest, float(party.seconds - pop->at));
            if (!r->whole) continue;
            shown[size_t(c->player())] = true;
            ++own_seen;
            check(*r, *pop);
        }
        const Stage stage = match.round().stage;
        if (stage != Stage::kRoundOver && stage != Stage::kMatchOver) {
            for (auto& c : party.clients) CHECK(!c->last_catch() || Stage(c->round().stage) != Stage::kHunt, "the last catch is out before the round is over");
            continue;
        }
        if (match.now() != match.round().stage_ends - 30) continue;
        for (auto& c : party.clients) {
            const auto r = c->last_catch();
            if (pops.empty()) {
                CHECK(!r, "a replay of nothing");
                continue;
            }
            CHECK(r && r->whole, "player %d did not get the last catch", c->player());
            if (!r) continue;
            CHECK(r->hunter == match.round().found_by, "the last catch was somebody else's");
            check(*r, pops.back());
        }
        if (pops.empty()) ++no_catch;
        else ++shared;
    }
    for (size_t b : own) bytes += b, largest = std::max(largest, b);
    printf("Replays: %d of your own, %.1f KB each and there after %.1f s at the latest. %d shared by all, %d rounds without. Shots in them: %d. Off by %.0f mm.\n", own_seen, double(bytes) / 1000 / std::max(own_seen, 1), double(slowest), shared, no_catch, shots, double(furthest) * 1000);
    CHECK(shared >= 2 && own_seen >= 4, "only %d and %d replays", shared, own_seen);
    CHECK(told_early == 0, "%d pieces of a replay went to somebody who may not know", told_early);
    CHECK(marked == 0, "%d events give a living Prop away", marked);
    CHECK(shots > 0, "nobody shoots in the replays");
    CHECK(other_than_it_was == 0 && on_the_run > 0, "%d times another Hunter looks different from then, %d are running or sliding", other_than_it_was, on_the_run);
    CHECK(furthest < 0.001f, "the Hunter is %.2f m off", double(furthest));
    CHECK(slowest < kReplayAfter + 1.5f, "a replay took %.1f seconds", double(slowest));
}

// Whoever is behind a big wall is not in what a Hunter is sent, however they move about there.
void behind_a_wall() {
    Map field;
    field.lo = {-30, -1, -30};
    field.hi = {30, 20, 30};
    field.solids = {{{SolidShape::Kind::kBox, {60, 1, 60}}, {{0, -1, 0}, {}}, Material::kStone}, {{SolidShape::Kind::kBox, {24, 6, 0.4f}}, {{0, 0, 0}, {}}, Material::kPlaster}};
    field.hunter_spawns = {{{0, 0, 5}, 0}};
    field.prop_spawns = {{{0, 0, -5}, 0}};
    Rules rules = quick();
    rules.hunt_seconds = 100;
    Match match(field, rules, 3);
    match.add_player("Hunter");
    match.add_player("Prop");
    match.start_early = true;
    Knowledge mind(std::make_shared<const Sight>(match.map()), 1);
    std::array<Input, kMaxPlayers> in;
    in[1].set_look(-kPi / 2, 0);
    View before;
    int behind = 0, sent = 0, open = 0, shown = 0;
    for (int t = 0; t < 60 * 40; ++t) {
        // Back and forth behind the middle of the wall for a while, then out past its end.
        const float x = match.players()[1].actor.motion.position.x;
        if (t < 60 * 20) in[1].set_look(x > 5 ? kPi / 2 : x < -5 ? -kPi / 2 : in[1].yaw_radians(), 0);
        else in[1].set_look(x < 16 ? -kPi / 2 : kPi, 0);
        in[1].set_move({0, 1});
        match.step(in);
        View view;
        mind.look(match, 0, before, kNewObjects, view);
        if (match.round().stage == Stage::kHunt) {
            const float3 at = match.players()[1].actor.motion.position;
            const bool there = !view.objects.empty();
            if (abs(at.x) < 7 && at.z < -2) ++behind, sent += there;
            if (at.x > 15 && at.z > 1) ++open, shown += there;
        }
        before = std::move(view);
    }
    CHECK(behind > 600 && sent == 0, "a Prop behind a wall was sent %d of %d times", sent, behind);
    CHECK(open > 60 && shown == open, "a Prop in the open was sent %d of %d times", shown, open);
}

// The smoke of a Prop has its colour once somebody sees it change, and not a moment sooner.
void smoke_is_told_with_the_change() {
    Map field;
    field.lo = {-30, -1, -30};
    field.hi = {30, 20, 30};
    field.solids = {{{SolidShape::Kind::kBox, {60, 1, 60}}, {{0, -1, 0}, {}}, Material::kStone}};
    field.hunter_spawns = {{{0, 0, 5}, 0}};
    field.prop_spawns = {{{0, 0, -5}, 0}};
    Match match(field, quick(), 3);
    match.add_player("Hunter"), match.add_player("Prop");
    match.start_early = true;
    match.players()[1].look.which = {5, 0, 0};
    Knowledge mind(std::make_shared<const Sight>(match.map()), 1);
    std::array<Input, kMaxPlayers> in;
    View before, now;
    const auto look = [&](int steps) {
        for (int i = 0; i < steps; ++i) match.step(in), now = {}, mind.look(match, 0, before, kNewObjects, now), before = now;
    };
    while (match.round().stage != Stage::kHunt) look(1);
    look(30);
    CHECK(now.objects.size() == 1 && now.objects[0].smoke == 0, "a Prop that did nothing yet is told apart");
    if (now.objects.size() != 1) return;
    const SeenObject was = now.objects[0];
    in[1].buttons = kChange, look(1);
    in[1].buttons = 0, look(3);
    CHECK(now.objects.size() == 1 && now.objects[0].id == was.id && now.objects[0].form != was.form && now.objects[0].smoke == 5, "smoke %d", now.objects.empty() ? -1 : now.objects[0].smoke);
    look(60);
    CHECK(now.objects[0].smoke == 5, "it is forgotten");
}

// While everyone stands still, nothing about a locked Prop may differ from a barrel, timing included.
void stillness() {
    Rules rules = quick();
    rules.team_size = 4;
    Match match(make_plaza(), rules, 3);
    match.add_player("Hunter");
    match.add_player("Prop");
    match.start_early = true;
    std::array<Input, kMaxPlayers> in;
    while (match.round().stage != Stage::kHiding) match.step(in);
    for (int i = 0; i < 60; ++i) match.step(in);
    in[1].buttons = kLock;
    match.step(in);
    in[1].buttons = 0;
    while (match.round().stage != Stage::kHunt) match.step(in);
    CHECK(match.players()[1].actor.locked, "the Prop did not lock");
    Knowledge mind(std::make_shared<const Sight>(match.map()), 9);
    View before, now;
    for (int i = 0; i < 30; ++i) {
        match.step(in);
        mind.look(match, 0, before, kNewObjects, now);
        before = now;
    }
    for (int i = 0; i < 240; ++i) {
        match.step(in);
        mind.look(match, 0, before, kNewObjects, now);
        CHECK(now.objects == before.objects, "something about the objects changed while all stood still");
        before = now;
    }
}

// Ordered messages must all arrive, once, in order, however bad the connection.
void steady_delivery() {
    Steady a, b;
    struct Parcel {
        double due;
        Bytes bytes;
    };
    std::vector<Parcel> to_b, to_a;
    uint32_t seed = 9;
    const auto random = [&] {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        return double(seed >> 8) / 16777216.0;
    };
    double now = 0;
    const auto carry = [&](std::vector<Parcel>& way) {
        return [&](const Bytes& bytes) {
            CHECK(bytes.size() <= Steady::kLargestDatagram, "a datagram of %zu bytes", bytes.size());
            for (int copies = random() < 0.05 ? 2 : 1; copies > 0; --copies)
                if (random() > 0.2) way.push_back({now + 0.05 + random() * 0.04, bytes});
        };
    };
    uint32_t sent = 0, got = 0, quick = 0;
    size_t most_waiting = 0;
    for (int t = 0; t < 60 * 60 * 5; ++t, now += 1.0 / 60) {
        if (t < 60 * 60 * 5 - 600)
            for (double n = random() * 6; n > 1; --n) {
                Bytes m(4 + size_t(random() * 300));
                std::memcpy(m.data(), &sent, 4);
                ++sent;
                a.send(m, Delivery::kInOrder);
            }
        a.send(Bytes{1, 2}, Delivery::kNewest);
        a.flush(now, carry(to_b));
        b.flush(now, carry(to_a));
        std::vector<Bytes> out;
        const auto deliver = [&](std::vector<Parcel>& way, Steady& to) {
            for (size_t i = 0; i < way.size();) {
                if (way[i].due > now) {
                    ++i;
                    continue;
                }
                const Bytes bytes = way[i].bytes;
                way.erase(way.begin() + long(i));
                to.receive(bytes, now, out);
            }
        };
        deliver(to_a, a);
        CHECK(out.empty(), "messages came back");
        deliver(to_b, b);
        for (const Bytes& m : out) {
            if (m.size() == 2) {
                ++quick;
                continue;
            }
            uint32_t n;
            std::memcpy(&n, m.data(), 4);
            CHECK(n == got, "message %u came when %u was due", n, got);
            got = n + 1;
        }
        most_waiting = std::max(most_waiting, size_t(sent - got));
    }
    CHECK(got == sent && sent > 20000, "%u of %u arrived", got, sent);
    CHECK(quick > 12000, "only %u quick messages arrived", quick);
    CHECK(a.ping_ms() > 100 && a.ping_ms() < 190, "the round trip was measured as %d ms", a.ping_ms());
    CHECK(!a.hopeless() && most_waiting < 400, "%zu were waiting", most_waiting);
}

// Someone whose connection drops gets the same place back.
void coming_back() {
    Rules rules = quick();
    rules.team_size = 2;
    Party party({0.01f, 0, 0}, 3, rules);
    party.everyone_ready();
    for (int i = 0; i < 60 * 4; ++i) party.step();
    const int player = party.clients[1]->player();
    const uint64_t token = party.clients[1]->token();
    party.clients[1].reset();
    for (int i = 0; i < 120; ++i) {
        party.network.advance(1.0 / 60);
        party.server.step();
    }
    CHECK(party.server.people() == 2 && party.server.match().players()[size_t(player)].present, "the place was not kept");
    Hello hello;
    hello.name = "Player 2";
    hello.token = token;
    party.clients[1] = std::make_unique<Client>(party.network.join(), hello);
    for (int i = 0; i < 60; ++i) party.step();
    CHECK(party.clients[1]->ready() && party.clients[1]->player() == player && party.server.people() == 3, "coming back failed");
    CHECK(party.clients[1]->roster()[size_t(player)].name == "Player 2", "the name was lost");
}

// Everyone sees what the others wear, also after they change it.
void outfits_are_seen() {
    LocalNetwork network;
    ServerOptions options;
    options.rules = quick();
    options.rules.team_size = 4;
    Server server(network.server(), options);
    Hello hello[2];
    hello[0].outfit.hunter = "harbormaster";
    hello[0].outfit.gloves = {.id = "quench-gloves", .wear = 200 / 255.f, .pattern = 999};
    hello[1].outfit.prop.which = {8, 16, 7};
    hello[1].outfit.weapons[1] = {.id = "krakens-toll", .wear = 12 / 255.f, .pattern = 407};
    std::unique_ptr<Client> clients[2];
    const auto run = [&](int steps) {
        for (int i = 0; i < steps; ++i) {
            network.advance(1.0 / 60);
            server.step();
            for (auto& c : clients) c->advance(1.0 / 60, [] { return Input{}; });
        }
    };
    for (int i = 0; i < 2; ++i) clients[i] = std::make_unique<Client>(network.join(), hello[i]);
    run(30);
    const auto everyone_sees = [&](int who, const Outfit& worn) {
        for (const auto& c : clients) CHECK(c->ready() && c->kit(clients[who]->player()).outfit == worn, "someone sees another outfit on player %d", who);
    };
    everyone_sees(0, hello[0].outfit);
    everyone_sees(1, hello[1].outfit);
    Wish wish;
    wish.outfit = hello[1].outfit;
    wish.outfit.hunter = "tinker";
    wish.outfit.weapons[1] = {};
    for (size_t i = 2; i < kMostWeapons; ++i) wish.outfit.weapons[i] = {.id = "the-longest-name-a-finish-can-ha", .wear = 1, .pattern = int(i)};
    clients[1]->wish(wish);
    run(30);
    everyone_sees(0, hello[0].outfit);
    everyone_sees(1, wish.outfit);
    // Nobody can slip in something that is not an id.
    wish.outfit.hunter = "../../secrets";
    clients[1]->wish(wish);
    run(30);
    wish.outfit.hunter.clear();
    everyone_sees(1, wish.outfit);
    // Bots are not all the same Hunter.
    const std::vector<HunterKind> kinds = {{.id = "a"}, {.id = "b"}, {.id = "c"}};
    for (int side = 0; side < 2; ++side) {
        std::set<size_t> looks;
        for (int i = 0; i < kMaxPlayers; ++i) {
            const RosterRow& r = clients[0]->roster()[size_t(i)];
            if (r.present && r.bot && r.side == side) looks.insert(hunter_of(kinds, clients[0]->kit(i).outfit.hunter, i));
        }
        CHECK(looks.size() > 1, "every bot on side %d looks the same", side);
    }
    CHECK(hunter_of(kinds, "c", 0) == 2, "a Hunter was not found by name");
}

// Bots fill the empty places and make room for people.
void bots_make_room() {
    LocalNetwork network;
    ServerOptions options;
    options.rules = quick();
    options.rules.team_size = 4;
    Server server(network.server(), options);
    std::vector<std::unique_ptr<Client>> clients;
    const auto run = [&](int steps) {
        for (int i = 0; i < steps; ++i) {
            network.advance(1.0 / 60);
            server.step();
            for (auto& c : clients) c->advance(1.0 / 60, [] { return Input{}; });
        }
    };
    const auto count = [&](bool bot) {
        int n = 0;
        for (const Player& p : server.match().players()) n += p.present && p.bot == bot;
        return n;
    };
    for (int people = 1; people <= 9; ++people) {
        clients.push_back(std::make_unique<Client>(network.join(), Hello{}));
        run(20);
        CHECK(count(false) == std::min(people, 8) && count(true) == 8 - std::min(people, 8), "%d people and %d bots after %d joined", count(false), count(true), people);
    }
    CHECK(clients.back()->state() == Client::State::kRefused && clients.back()->refusal() == Refusal::kFull, "a ninth player got in");
    clients.pop_back();
    clients.pop_back();
    run(20);
    CHECK(count(true) == 1, "no bot took the empty place");
}

// Nothing that arrives may crash either end or put nonsense into the match.
void nonsense() {
    LocalNetwork network;
    ServerOptions options;
    options.rules = quick();
    Server server(network.server(), options);
    Client client(network.join(), Hello{});
    std::unique_ptr<ClientLink> stranger = network.join();
    uint32_t seed = 77;
    const auto random = [&] {
        seed ^= seed << 13;
        seed ^= seed >> 17;
        seed ^= seed << 5;
        return seed;
    };
    Hello hello;
    stranger->send(write_hello(hello), Delivery::kInOrder);
    Knowledge mind(std::make_shared<const Sight>(server.match().map()), 3);
    for (int t = 0; t < 60 * 30; ++t) {
        network.advance(1.0 / 60);
        server.step();
        client.advance(1.0 / 60, [&] {
            Input in;
            in.buttons = uint16_t(random());
            in.yaw = uint16_t(random());
            in.choice = uint8_t(random() % 7);
            return in;
        });
        for (int i = 0; i < 6; ++i) {
            Bytes junk(random() % 80);
            for (uint8_t& b : junk) b = uint8_t(random());
            if (i == 0) {
                InputPacket p;
                p.newest = server.match().now() + 3;
                p.inputs.resize(6);
                junk = write_inputs(p);
            }
            if (i < 3 && !junk.empty()) junk[random() % junk.size()] ^= uint8_t(1 << random() % 8);
            if (i == 5 && !junk.empty()) junk[0] = uint8_t((junk[0] & ~7) | 2);
            stranger->send(junk, Delivery::kNewest);
        }
        // Damaged updates, read by the player's side.
        View view, out;
        mind.look(server.match(), int(random() % kMaxPlayers), {}, kNewObjects, view);
        Bytes update = write_update({view.tick, 0, 0}, view, {});
        for (int i = 0; i < 4; ++i) update[random() % update.size()] = uint8_t(random());
        BitReader in(update);
        kind_from_server(in);
        UpdateHead head;
        read_update_head(in, head);
        read_view(in, out, {});
        std::vector<Event> events;
        Tick tick;
        Bytes junk(random() % 200);
        for (uint8_t& b : junk) b = uint8_t(random());
        BitReader in2(junk);
        read_events(in2, tick, events);
        Roster roster;
        BitReader in3(junk);
        read_roster(in3, roster);
        // Damaged replays.
        ReplayPieces pieces;
        for (int part = 0; part < 2; ++part) {
            Bytes any(random() % 900);
            for (uint8_t& b : any) b = uint8_t(random());
            pieces.add({uint8_t(t), uint8_t(part), false, random() % 3 == 0, any});
        }
        Kit kit;
        int who = 0;
        BitReader in4(junk);
        read_kit(in4, who, kit);
        Talk talk;
        BitReader in5(junk);
        CHECK(!read_talk_from(in5, talk) || (talk.player < kMaxPlayers && !talk.sound.empty() && talk.sound.size() <= kLargestTalk), "talk that cannot be");
        CHECK(kit.outfit.hunter.find_first_of("/.\\") == std::string::npos && kit.outfit.gloves.pattern < 1000, "an outfit that cannot be");
    }
    CHECK(client.ready(), "the match did not survive");
    for (const Player& p : server.match().players()) {
        const float3 at = p.actor.motion.position;
        CHECK(!p.present || (std::isfinite(at.x) && std::isfinite(at.y) && std::isfinite(at.z)), "a player is nowhere");
    }
}

}  // namespace

// Usage: online_tests [near | middling | far | secrets | replays | rest]
int main(int argc, char** argv) {
    const std::string part = argc > 1 ? argv[1] : "";
    if (part.empty() || part == "near") connection("Same room", {0.002f, 0.001f, 0}, 40, 30, 10);
    if (part.empty() || part == "middling") connection("80 ms, 1% lost", {0.035f, 0.01f, 0.01f}, 60, 30, 10);
    if (part.empty() || part == "far") connection("150 ms, 3% lost", {0.065f, 0.02f, 0.03f}, 90, 30, 10);
    if (part.empty() || part == "rest") {
        bits();
        poses();
        views();
        stillness();
        steady_delivery();
        coming_back();
        bots_make_room();
        outfits_are_seen();
        nonsense();
    }
    if (part.empty() || part == "secrets") secrets(), smoke_is_told_with_the_change(), behind_a_wall();
    if (part.empty() || part == "replays") replays();
    return report();
}
