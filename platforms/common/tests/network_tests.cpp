// Checks invite codes, and plays over real sockets on this machine.
#include <cmath>
#include <thread>

#include "net/client.h"
#include "net/local_link.h"
#include "net/server.h"
#include "network/socket_link.h"
#include "tests/check.h"

using namespace ph;

namespace {

void codes() {
    for (int i = 0; i < 200; ++i) {
        Invite a;
        const uint64_t r = new_secret();
        a.address = {uint8_t(r), uint8_t(r >> 8), uint8_t(r >> 16), uint8_t(r >> 24)};
        a.port = uint16_t(r >> 32 | 1);
        a.secret = new_secret();
        std::string code = a.code();
        CHECK(code.size() == 29, "the code is %s", code.c_str());
        CHECK(read_invite(code) == a, "%s does not come back", code.c_str());
        for (char& c : code) c = char(std::tolower(c));
        CHECK(read_invite(" " + code + "\n") == a, "small letters are not understood");
        // One wrong letter must be noticed.
        code[size_t(r % 4)] = code[size_t(r % 4)] == '7' ? '8' : '7';
        CHECK(!read_invite(code), "a wrong letter went unnoticed");
    }
    CHECK(!read_invite("") && !read_invite("hello") && !read_invite("7777-7777"), "nonsense is taken for a code");
}

void finds_addresses() {
    using Address = std::array<uint8_t, 4>;
    for (const char* url : {"http://127.0.0.1:8080", "https://127.0.0.1/", "http://localhost:80/v1/lobbies"}) CHECK(address_of(url) == (Address{127, 0, 0, 1}), "%s leads somewhere else", url);
    CHECK(!address_of("") && !address_of("https://") && !address_of("http://nowhere.invalid:80"), "an address out of nowhere");
}

void over_sockets() {
    Invite invite;
    invite.port = 40177;
    invite.secret = new_secret();
    auto link = SocketServer::open(invite, 4);
    CHECK(link != nullptr, "cannot listen");
    if (!link) return;
    CHECK(!SocketServer::open(invite, 4), "two servers share a port");
    ServerOptions options;
    options.rules.team_size = 2;
    options.rules.waiting_seconds = 0.2f;
    options.rules.hiding_seconds = 1;
    LocalNetwork here;
    JoinedLinks both(here.server(), *link);
    Server server(both, options);
    std::vector<std::unique_ptr<Client>> clients;
    clients.push_back(std::make_unique<Client>(here.join(), Hello{}));
    for (int i = 0; i < 2; ++i) clients.push_back(std::make_unique<Client>(SocketClient::open(invite), Hello{}));
    Invite wrong = invite;
    ++wrong.secret;
    Client stranger(SocketClient::open(wrong), Hello{});
    int step = 0;
    const auto run = [&](int steps) {
        for (int i = 0; i < steps; ++i, ++step) {
            here.advance(1.0 / 60);
            server.step();
            for (auto& c : clients)
                c->advance(1.0 / 60, [&] {
                    Input in;
                    in.set_move({0, 1});
                    in.set_look(float(step) * 0.02f, 0);
                    return in;
                });
            stranger.advance(1.0 / 60, [] { return Input{}; });
            std::this_thread::sleep_for(std::chrono::milliseconds(4));
        }
    };
    run(120);
    CHECK(server.people() == 3, "%d people joined", server.people());
    CHECK(!stranger.ready(), "someone without the code got in");
    Wish wish;
    wish.ready = true;
    for (auto& c : clients) c->wish(wish);
    run(200);
    for (auto& c : clients) {
        CHECK(c->ready() && c->stage() != Stage::kWaiting, "the match did not start");
        const Actor& truth = server.match().players()[size_t(c->player())].actor;
        CHECK(length(c->me().motion.position - truth.motion.position) < 1.5f, "a player is in the wrong place");
        CHECK(c->ping_ms() < 60, "the round trip was measured as %d ms", c->ping_ms());
    }
    clients.pop_back();
    run(30);
    CHECK(server.people() == 2, "nobody noticed that someone left");
}

}  // namespace

int main() {
    codes();
    finds_addresses();
    over_sockets();
    return report();
}
