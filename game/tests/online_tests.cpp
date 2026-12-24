// Checks online play with a server and up to 12 players in one program, over a connection that can be
// made as bad as we like. Run with: ctest --test-dir build
#include <cstring>
#include <map>

#include "check.h"
#include "net/client.h"
#include "net/local_link.h"
#include "net/server.h"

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

}  // namespace

int main() {
    bits();
    poses();
    connection("Same room", {0.002f, 0.001f, 0}, 40, 30, 10);
    connection("80 ms, 1% lost", {0.035f, 0.01f, 0.01f}, 60, 30, 10);
    connection("150 ms, 3% lost", {0.065f, 0.02f, 0.03f}, 90, 30, 10);
    return report();
}
