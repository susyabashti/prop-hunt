#include "network/socket_link.h"

#include <netcode.h>

#include <algorithm>
#include <chrono>
#include <cstring>

#include "net/protocol.h"

namespace ph {
namespace {

double now() {
    static const auto start = std::chrono::steady_clock::now();
    return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
}

constexpr uint64_t kGame = 0x50524F5048554E54ull + kProtocol;  // Different versions cannot meet. services/lobby/pass.go does the same.
constexpr int kTokenSeconds = 3600;

bool ready() {
    static const bool ok = [] {
        netcode_log_level(NETCODE_LOG_LEVEL_NONE);
        return netcode_init() == NETCODE_OK;
    }();
    return ok;
}

}  // namespace

static_assert(sizeof(Pass) == NETCODE_CONNECT_TOKEN_BYTES);

// --- Server ---

std::unique_ptr<SocketServer> SocketServer::open(const Invite& invite, int most_players) { return open(invite.address_text(), invite.key(), most_players); }

std::unique_ptr<SocketServer> SocketServer::open(const std::string& address, const std::array<uint8_t, 32>& key, int most_players) {
    if (!ready()) return nullptr;
    netcode_server_config_t config;
    netcode_default_server_config(&config);
    config.protocol_id = kGame;
    std::memcpy(config.private_key, key.data(), key.size());
    // The server refuses tokens that end sooner than this after it started, in case they are for an earlier server with
    // the same key. Here every match has its own key, so as short as possible: a pass from the lobby service lives briefly.
    config.max_connect_token_lifetime = 1;
    netcode_server_t* server = netcode_server_create(address.c_str(), &config, now());
    if (!server) return nullptr;
    netcode_server_start(server, most_players);
    return std::unique_ptr<SocketServer>(new SocketServer(server, most_players));
}

SocketServer::~SocketServer() { netcode_server_destroy(server_); }

void SocketServer::receive(std::vector<Happening>& out) {
    netcode_server_update(server_, now());
    std::vector<Bytes> messages;
    for (size_t i = 0; i < peers_.size(); ++i) {
        Peer& p = peers_[i];
        const bool here = netcode_server_client_connected(server_, int(i));
        if (!here) {
            if (p.id) out.push_back({Happening::Kind::kLeft, p.id, {}});
            p = {};
            continue;
        }
        if (!p.id) {
            p.id = next_++;
            out.push_back({Happening::Kind::kJoined, p.id, {}});
        }
        int size = 0;
        uint64_t sequence = 0;
        messages.clear();
        while (uint8_t* packet = netcode_server_receive_packet(server_, int(i), &size, &sequence)) {
            p.steady.receive({packet, size_t(size)}, now(), messages);
            netcode_server_free_packet(server_, packet);
        }
        for (Bytes& m : messages) out.push_back({Happening::Kind::kMessage, p.id, std::move(m)});
        if (p.steady.hopeless()) netcode_server_disconnect_client(server_, int(i));
    }
}

void SocketServer::send(PeerId peer, const Bytes& bytes, Delivery delivery) {
    for (Peer& p : peers_)
        if (p.id == peer) p.steady.send(bytes, delivery);
}

void SocketServer::flush() {
    for (size_t i = 0; i < peers_.size(); ++i)
        if (peers_[i].id) peers_[i].steady.flush(now(), [&](const Bytes& b) { netcode_server_send_packet(server_, int(i), b.data(), int(b.size())); });
}

void SocketServer::drop(PeerId peer) {
    for (size_t i = 0; i < peers_.size(); ++i)
        if (peers_[i].id == peer) netcode_server_disconnect_client(server_, int(i));
}

int SocketServer::ping_ms(PeerId peer) const {
    for (const Peer& p : peers_)
        if (p.id == peer) return p.steady.ping_ms();
    return 0;
}

// The lobby service puts it into the sealed part of a pass, where nobody else can: see newPass in services/lobby/pass.go.
uint64_t SocketServer::account(PeerId peer) const {
    uint64_t account = 0;
    for (size_t i = 0; i < peers_.size(); ++i) {
        if (peers_[i].id != peer) continue;
        const auto* said = static_cast<const uint8_t*>(netcode_server_client_user_data(server_, int(i)));
        for (int b = 7; said && b >= 0; --b) account = account << 8 | said[b];
    }
    return account;
}

// --- Client ---

Pass SocketClient::redirected(Pass pass, const std::array<uint8_t, 4>& address) {
    // Behind the sealed part and the seconds of silence: how many addresses there are, and for each its kind and itself.
    constexpr size_t kCount = NETCODE_VERSION_INFO_BYTES + 3 * 8 + NETCODE_CONNECT_TOKEN_NONCE_BYTES + NETCODE_CONNECT_TOKEN_PRIVATE_BYTES + 4;
    constexpr uint8_t kOneOfIPv4[] = {1, 0, 0, 0, NETCODE_ADDRESS_IPV4};
    if (std::equal(std::begin(kOneOfIPv4), std::end(kOneOfIPv4), pass.begin() + kCount)) std::copy(address.begin(), address.end(), pass.begin() + kCount + sizeof kOneOfIPv4);
    return pass;
}

std::unique_ptr<SocketClient> SocketClient::open(const Pass& pass) {
    if (!ready()) return nullptr;
    netcode_client_config_t config;
    netcode_default_client_config(&config);
    netcode_client_t* client = netcode_client_create("0.0.0.0", &config, now());
    if (!client) return nullptr;
    Pass token = pass;  // It wants to be able to write there.
    netcode_client_connect(client, token.data());
    return std::unique_ptr<SocketClient>(new SocketClient(client));
}

std::unique_ptr<SocketClient> SocketClient::open(const Invite& invite) {
    if (!ready()) return nullptr;
    const std::string address = invite.address_text();
    const char* server = address.c_str();
    uint64_t id = 0;
    netcode_random_bytes(reinterpret_cast<uint8_t*>(&id), sizeof id);
    uint8_t user_data[NETCODE_USER_DATA_BYTES] = {};
    const std::array<uint8_t, 32> key = invite.key();
    Pass pass;
    if (netcode_generate_connect_token(1, &server, &server, kTokenSeconds, 8, id, kGame, key.data(), user_data, pass.data()) != NETCODE_OK) return nullptr;
    return open(pass);
}

SocketClient::~SocketClient() { netcode_client_destroy(client_); }

ClientLink::State SocketClient::state() const {
    const int s = netcode_client_state(client_);
    return s == NETCODE_CLIENT_STATE_CONNECTED ? State::kOpen : s > 0 ? State::kConnecting : State::kClosed;
}

std::string SocketClient::why_closed() const {
    switch (netcode_client_state(client_)) {
        case NETCODE_CLIENT_STATE_CONNECTION_DENIED: return "The game is full.";
        case NETCODE_CLIENT_STATE_CONNECTION_TIMED_OUT: return "The connection was lost.";
        case NETCODE_CLIENT_STATE_CONNECTION_REQUEST_TIMED_OUT:
        case NETCODE_CLIENT_STATE_CONNECTION_RESPONSE_TIMED_OUT: return "The host did not answer.";
        case NETCODE_CLIENT_STATE_DISCONNECTED: return "The host ended the game.";
        default: return "The connection failed.";
    }
}

void SocketClient::receive(std::vector<Bytes>& out) {
    netcode_client_update(client_, now());
    int size = 0;
    uint64_t sequence = 0;
    while (uint8_t* packet = netcode_client_receive_packet(client_, &size, &sequence)) {
        steady_.receive({packet, size_t(size)}, now(), out);
        netcode_client_free_packet(client_, packet);
    }
}

void SocketClient::send(const Bytes& bytes, Delivery delivery) { steady_.send(bytes, delivery); }

void SocketClient::flush() {
    if (state() == State::kOpen) steady_.flush(now(), [&](const Bytes& b) { netcode_client_send_packet(client_, b.data(), int(b.size())); });
}

}  // namespace ph
