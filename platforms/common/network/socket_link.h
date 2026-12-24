// Carries a match over a real network: encrypted UDP, through the netcode library.
#pragma once
#include <memory>

#include "net/link.h"
#include "net/steady.h"
#include "network/invite.h"

struct netcode_client_t;
struct netcode_server_t;

namespace ph {

class SocketServer : public ServerLink {
public:
    // Listens at the invite's port. Returns nothing if the port is taken or there is no network.
    static std::unique_ptr<SocketServer> open(const Invite& invite, int most_players);
    ~SocketServer() override;

    void receive(std::vector<Happening>& out) override;
    void send(PeerId peer, const Bytes& bytes, Delivery delivery) override;
    void flush() override;
    void drop(PeerId peer) override;
    int ping_ms(PeerId peer) const override;

private:
    struct Peer {
        PeerId id = 0;                     // 0 for an empty place.
        Steady steady;
    };
    SocketServer(netcode_server_t* server, int places) : server_(server), peers_(size_t(places)) {}
    netcode_server_t* server_;
    std::vector<Peer> peers_;
    PeerId next_ = 1;
};

class SocketClient : public ClientLink {
public:
    static std::unique_ptr<SocketClient> open(const Invite& invite);
    ~SocketClient() override;

    State state() const override;
    std::string why_closed() const override;
    void receive(std::vector<Bytes>& out) override;
    void send(const Bytes& bytes, Delivery delivery) override;
    void flush() override;
    int ping_ms() const override { return steady_.ping_ms(); }

private:
    explicit SocketClient(netcode_client_t* client) : client_(client) {}
    netcode_client_t* client_;
    Steady steady_;
};

}  // namespace ph
