// A match server on its own, for machines without a screen. It prints the invite code players need.
// With --watched, the lobby service runs it: the key comes in through the standard input, and it only says "ready" with the
// version of its messages and "people" with how many are connected.
// Then the lobby service may say more there, a line at a time:
//   player ACCOUNT SILENT-UNTIL NAME PROGRESS   This account may come, and is called and owns that. The last two are in hexadecimal.
//   out ACCOUNT elsewhere|banned                It has to go.
// --results FILE adds lines about players with an account, and says "results 1". The file is locked for as long as the match
// server runs. They are read by services/lobby/results.go:
//   round ACCOUNT MATCH VERSION DEEDS round=3 people=6 ...
//   said BY ABOUT MATCH WHAT round=3 catches=5 ...
// --hurry makes rounds of a few seconds, for tests.
// --rewards does not play at all. It carries out one order for an account: see game/progress/ledger.h.
// Usage: prop-server [--content FOLDER] [--map village] [--address a.b.c.d] [--port n] [--team 4..6] [--no-bots] [--code CODE] [--watched] [--results FILE] [--version]
//        prop-server --rewards [--content FOLDER]
#include <fcntl.h>
#include <sys/file.h>
#include <unistd.h>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "net/server.h"
#include "network/socket_link.h"
#include "play/hunters.h"
#include "play/wardrobe.h"
#include "progress/ledger.h"
#include "sim/map_file.h"

namespace {
volatile std::sig_atomic_t stopping = 0;

constexpr int kPortTaken = 3;  // The exit code. services/lobby/match.go knows it too.

// Whether the lobby service has gone away. It holds the other end of the standard input for as long as it runs.
std::atomic<bool> alone = false;
// What it said since the last look.
std::mutex orders_mutex;
std::vector<std::string> orders;
void listen_to_service() {
    std::thread([] {
        std::string line;
        char part[4096];
        for (ssize_t n; (n = read(STDIN_FILENO, part, sizeof part)) > 0;)  // Not with stdio, whose lock would hold up the end of the program.
            for (const char c : std::string_view(part, size_t(n))) {
                if (c != '\n') {
                    line += c;
                    continue;
                }
                const std::lock_guard lock(orders_mutex);
                orders.push_back(std::exchange(line, {}));
            }
        alone = true;
    }).detach();
}

// The key is read without stdio as well, or that would keep what comes after it.
std::string first_line() {
    std::string line;
    for (char c; line.size() < 80 && read(STDIN_FILENO, &c, 1) == 1 && c != '\n';) line += c;
    return line;
}

std::string from_hex(const std::string& hex) {
    std::string out;
    unsigned byte = 0;
    for (size_t i = 0; i + 1 < hex.size() && std::sscanf(hex.c_str() + i, "%2x", &byte) == 1; i += 2) out += char(byte);
    return out;
}

// The key as 64 digits on a line of the standard input.
bool read_key(std::array<uint8_t, 32>& key) {
    const std::string bytes = from_hex(first_line());
    if (bytes.size() != key.size()) return false;
    std::copy(bytes.begin(), bytes.end(), key.begin());
    return true;
}

void obey_service(ph::Server& server, const std::vector<ph::HunterKind>& hunters) {
    using namespace ph;
    std::vector<std::string> now;
    {
        const std::lock_guard lock(orders_mutex);
        now.swap(orders);
    }
    for (const std::string& line : now) {
        std::istringstream in(line);
        std::string what;
        uint64_t account = 0;
        in >> what >> std::hex >> account >> std::dec;
        if (what == "out") {
            std::string why;
            in >> why;
            server.throw_out(account, why == "banned" ? Refusal::kBanned : Refusal::kElsewhere);
        } else if (what == "player") {
            long long silent_until = 0;
            std::string name, text;
            in >> silent_until >> name >> text;
            const auto owned = std::make_shared<Progress>();
            read_text(from_hex(text), *owned);
            server.expect(account, {from_hex(name), owned->honours(), std::time(nullptr) < silent_until, [owned, &hunters](Outfit& outfit) { take_off_unowned(outfit, *owned, hunters); }});
        }
    }
}

// True if there was something to write.
bool write_down(std::FILE* paper, ph::Server& server) {
    const std::vector<ph::Server::Earned> earned = server.take_earned();
    const std::vector<ph::Server::Said> said = server.take_said();
    if (!paper || (earned.empty() && said.empty())) return false;
    for (const auto& e : earned) {
        const ph::RoundDeeds& d = e.deeds;
        std::fprintf(paper, "round %llx %d %u ", static_cast<unsigned long long>(e.account), e.match, ph::kProtocol);
        for (const uint8_t byte : write_deeds(d)) std::fprintf(paper, "%02x", byte);
        int catches = 0;
        for (const ph::WeaponDeeds& w : d.weapons) catches += w.catches;
        std::fprintf(paper, " round=%d people=%d won=%d hid=%d survived=%d hidden=%d catches=%d our_wins=%d their_wins=%d over=%d match_won=%d disguise=%s\n", d.round, d.people, d.won, d.hid, d.survived,
                     d.seconds_hidden, catches, e.our_wins, e.their_wins, d.match_over, d.match_won, e.disguise.c_str());
    }
    for (const auto& s : said)
        std::fprintf(paper, "said %llx %llx %d %s %s\n", static_cast<unsigned long long>(s.by), static_cast<unsigned long long>(s.about), s.match, remark_id(s.what), s.facts.c_str());
    std::fflush(paper);
    return true;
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
    bool watched = false, rewards = false, hurry = false;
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
        else if (arg == "--hurry") hurry = true;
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
    if (hurry) options.rules.waiting_seconds = 1, options.rules.hiding_seconds = 2, options.rules.hunt_seconds = 6, options.rules.frenzy_seconds = 2, options.rules.round_over_seconds = 2;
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
    std::vector<HunterKind> hunters;
    if (watched && (hunters = load_hunter_kinds(content, error)).empty()) return std::fprintf(stderr, "%s\n", error.c_str()), 1;
    Server server(*link, options);
    if (watched) {
        std::signal(SIGPIPE, SIG_IGN);  // The match goes on when the lobby service has gone.
        listen_to_service();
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
        obey_service(server, hunters);
        server.step();
        if (write_down(paper, server)) {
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
