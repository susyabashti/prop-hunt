// A match server on its own, for machines without a screen. It prints the invite code players need.
// With --watched, the lobby service runs it: the key comes in through the standard input, and it only says "ready" with the
// version of its messages and "people" with how many are connected.
// --results FILE adds a line for each round of each player with an account: "deeds ACCOUNT MATCH DEEDS", and says "results 1".
// The file is locked for as long as the match server runs.
// --rewards does not play at all. It carries out one order for an account: see game/progress/ledger.h.
// Usage: prop-server [--content FOLDER] [--map village] [--address a.b.c.d] [--port n] [--team 4..6] [--no-bots] [--code CODE] [--watched] [--results FILE] [--version]
//        prop-server --rewards [--content FOLDER]
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>

#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>

#include "net/server.h"
#include "network/socket_link.h"
#include "play/hunters.h"
#include "progress/ledger.h"
#include "sim/map_file.h"

namespace {
volatile std::sig_atomic_t stopping = 0;

constexpr int kPortTaken = 3;  // The exit code. services/lobby/match.go knows it too.

// The key as 64 digits on a line of the standard input.
bool read_key(std::array<uint8_t, 32>& key) {
    char line[80];
    if (!std::fgets(line, sizeof line, stdin)) return false;
    for (size_t i = 0; i < key.size(); ++i) {
        unsigned byte = 0;
        if (std::sscanf(line + 2 * i, "%2x", &byte) != 1) return false;
        key[i] = uint8_t(byte);
    }
    return line[64] == '\n';
}

// Whether the lobby service has gone away. It holds the other end of the standard input for as long as it runs.
std::atomic<bool> alone = false;
void notice_when_alone() {
    std::thread([] {
        char rest[64];
        while (read(STDIN_FILENO, rest, sizeof rest) > 0) {}  // Not with stdio, whose lock would hold up the end of the program.
        alone = true;
    }).detach();
}

// The order is the first line of the standard input, and what the account holds the rest.
int carry_out_order(const std::string& content) {
    std::string all, error;
    char part[4096];
    for (size_t n; (n = std::fread(part, 1, sizeof part, stdin)) > 0;) all.append(part, n);
    const std::vector<ph::HunterKind> hunters = ph::load_hunter_kinds(content, error);
    if (hunters.empty()) return std::fprintf(stderr, "%s\n", error.c_str()), 2;
    const size_t end = std::min(all.find('\n'), all.size());
    const std::string text = ph::obey(all.substr(0, end), std::string_view(all).substr(std::min(end + 1, all.size())), ph::strangers_of(hunters), error);
    if (text.empty()) return std::fprintf(stderr, "%s\n", error.c_str()), 1;
    std::fwrite(text.data(), 1, text.size(), stdout);
    return std::fflush(stdout) == 0 ? 0 : 2;
}
}  // namespace

int main(int argc, char** argv) {
    using namespace ph;
    Invite invite;
    invite.address = own_address().value_or(invite.address);
    invite.port = 40100;
    invite.secret = new_secret();
    ServerOptions options;
    std::string content;
    MapId map = MapId::kVillage;
    options.seed = new_secret();
    bool watched = false, rewards = false;
    std::string results;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        const char* value = i + 1 < argc ? argv[i + 1] : nullptr;
        unsigned a, b, c, d;
        const auto map_named = [&] {
            for (int m = 0; value && m < kMapCount; ++m)
                if (!std::strcmp(value, map_folder(MapId(m)))) return map = MapId(m), true;
            return false;
        };
        if (arg == "--version") return std::printf("%u\n", kProtocol), 0;
        if (arg == "--no-bots") options.bots = false;
        else if (arg == "--watched") watched = true;
        else if (arg == "--rewards") rewards = true;
        else if (arg == "--results" && value) results = value, ++i;
        else if (arg == "--content" && value) content = value, ++i;
        else if (arg == "--map" && map_named()) ++i;
        else if (arg == "--address" && value && std::sscanf(value, "%u.%u.%u.%u", &a, &b, &c, &d) == 4 && a < 256 && b < 256 && c < 256 && d < 256) invite.address = {uint8_t(a), uint8_t(b), uint8_t(c), uint8_t(d)}, ++i;
        else if (arg == "--port" && value && std::atoi(value) > 0 && std::atoi(value) < 65536) invite.port = uint16_t(std::atoi(value)), ++i;
        else if (arg == "--team" && value && std::atoi(value) >= 1 && std::atoi(value) <= 6) options.rules.team_size = std::atoi(value), ++i;
        else if (arg == "--code" && value && read_invite(value)) invite = *read_invite(value), ++i;
        else {
            std::fprintf(stderr, "Usage: prop-server [--content FOLDER] [--map village|workshop|harbor|kitchen|gulch|baths|layover|lido] [--address a.b.c.d] [--port n] [--team 1..6] [--no-bots] [--code CODE] [--watched] [--results FILE] [--version]\n");
            return 2;
        }
    }
    if (rewards) return carry_out_order(content);
    MapFile file;
    std::string error;
    if (!find_map(content, map, file, error)) {
        std::fprintf(stderr, "%s\n", error.c_str());
        return 1;
    }
    options.map = std::move(file.rules);
    if (options.map.hunt_seconds > 0) options.rules.hunt_seconds = options.map.hunt_seconds;
    std::array<uint8_t, 32> key;
    if (!watched) key = invite.key();
    else if (!read_key(key)) return std::fprintf(stderr, "There is no key on the standard input.\n"), 2;
    const std::unique_ptr<SocketServer> link = SocketServer::open(invite.address_text(), key, options.rules.team_size * 2);
    if (!link) {
        std::fprintf(stderr, "Could not listen on port %d.\n", invite.port);
        return kPortTaken;
    }
    std::FILE* paper = nullptr;
    if (!results.empty()) {
        paper = std::fopen(results.c_str(), "ae");
        if (!paper || flock(fileno(paper), LOCK_EX | LOCK_NB)) return std::fprintf(stderr, "Could not write to %s.\n", results.c_str()), 1;
    }
    Server server(*link, options);
    if (watched) {
        std::signal(SIGPIPE, SIG_IGN);  // The match goes on when the lobby service has gone.
        notice_when_alone();
        std::printf("ready %u\n", kProtocol);
    } else {
        std::printf("Listening at %s\nInvite code: %s\n", invite.address_text().c_str(), invite.code().c_str());
    }
    std::fflush(stdout);
    std::signal(SIGINT, [](int) { stopping = 1; });
    std::signal(SIGTERM, [](int) { stopping = 1; });

    using Clock = std::chrono::steady_clock;
    const auto step = std::chrono::nanoseconds(1'000'000'000 / kStepsPerSecond);
    auto next = Clock::now();
    int people = -1;
    while (!stopping) {
        server.step();
        if (const std::vector<Server::Earned> earned = server.take_earned(); paper && !earned.empty()) {
            for (const Server::Earned& e : earned) {
                std::fprintf(paper, "deeds %016llx %d ", static_cast<unsigned long long>(e.account), e.match);
                for (const uint8_t byte : write_deeds(e.deeds)) std::fprintf(paper, "%02x", byte);
                std::fputc('\n', paper);
            }
            std::fflush(paper);
            std::printf("results 1\n");
            std::fflush(stdout);
        }
        if (server.people() != people) {
            people = server.people();
            if (watched) std::printf("people %d\n", people);
            else std::printf("%d %s playing\n", people, people == 1 ? "person" : "people");
            std::fflush(stdout);
        }
        if (alone && people == 0) break;  // Nobody could find this match any more.
        next += step;
        // After a long pause, carry on from here instead of rushing to catch up.
        if (Clock::now() - next > std::chrono::milliseconds(250)) next = Clock::now();
        std::this_thread::sleep_until(next);
    }
    server.close();
}
