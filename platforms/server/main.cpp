// A match server on its own, for machines without a screen. It prints the invite code players need.
// Usage: prop-server [--content FOLDER] [--map village] [--address a.b.c.d] [--port n] [--team 4..6] [--no-bots] [--code CODE]
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <thread>

#include "net/server.h"
#include "network/socket_link.h"
#include "sim/map_file.h"

namespace {
volatile std::sig_atomic_t stopping = 0;
}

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
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        const char* value = i + 1 < argc ? argv[i + 1] : nullptr;
        unsigned a, b, c, d;
        const auto map_named = [&] {
            for (int m = 0; value && m < kMapCount; ++m)
                if (!std::strcmp(value, map_folder(MapId(m)))) return map = MapId(m), true;
            return false;
        };
        if (arg == "--no-bots") options.bots = false;
        else if (arg == "--content" && value) content = value, ++i;
        else if (arg == "--map" && map_named()) ++i;
        else if (arg == "--address" && value && std::sscanf(value, "%u.%u.%u.%u", &a, &b, &c, &d) == 4 && a < 256 && b < 256 && c < 256 && d < 256) invite.address = {uint8_t(a), uint8_t(b), uint8_t(c), uint8_t(d)}, ++i;
        else if (arg == "--port" && value && std::atoi(value) > 0 && std::atoi(value) < 65536) invite.port = uint16_t(std::atoi(value)), ++i;
        else if (arg == "--team" && value && std::atoi(value) >= 1 && std::atoi(value) <= 6) options.rules.team_size = std::atoi(value), ++i;
        else if (arg == "--code" && value && read_invite(value)) invite = *read_invite(value), ++i;
        else {
            std::fprintf(stderr, "Usage: prop-server [--content FOLDER] [--map village|workshop|harbor|kitchen|gulch|baths|layover|lido] [--address a.b.c.d] [--port n] [--team 1..6] [--no-bots] [--code CODE]\n");
            return 2;
        }
    }
    MapFile file;
    std::string error;
    if (!find_map(content, map, file, error)) {
        std::fprintf(stderr, "%s\n", error.c_str());
        return 1;
    }
    options.map = std::move(file.rules);
    if (options.map.hunt_seconds > 0) options.rules.hunt_seconds = options.map.hunt_seconds;
    const std::unique_ptr<SocketServer> link = SocketServer::open(invite, options.rules.team_size * 2);
    if (!link) {
        std::fprintf(stderr, "Could not listen on port %d.\n", invite.port);
        return 1;
    }
    Server server(*link, options);
    std::printf("Listening at %s\nInvite code: %s\n", invite.address_text().c_str(), invite.code().c_str());
    std::fflush(stdout);
    std::signal(SIGINT, [](int) { stopping = 1; });
    std::signal(SIGTERM, [](int) { stopping = 1; });

    using Clock = std::chrono::steady_clock;
    const auto step = std::chrono::nanoseconds(1'000'000'000 / kStepsPerSecond);
    auto next = Clock::now();
    int people = -1;
    while (!stopping) {
        server.step();
        if (server.people() != people) {
            people = server.people();
            std::printf("%d %s playing\n", people, people == 1 ? "person" : "people");
            std::fflush(stdout);
        }
        next += step;
        // After a long pause, carry on from here instead of rushing to catch up.
        if (Clock::now() - next > std::chrono::milliseconds(250)) next = Clock::now();
        std::this_thread::sleep_until(next);
    }
    server.close();
}
