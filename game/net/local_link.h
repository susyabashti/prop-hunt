// Joins a server and its players inside one program. Used for practice, for hosting, and by tests,
// which make it behave like a bad connection.
#pragma once
#include <deque>
#include <memory>

#include "net/link.h"

namespace ph {

struct Weather {
    float delay = 0;     // Seconds each way.
    float jitter = 0;    // Up to this much more, at random.
    float loss = 0;      // Share of messages lost.
};

class LocalNetwork {
public:
    explicit LocalNetwork(const Weather& weather = {}, uint32_t seed = 7) : weather_(weather), random_(seed | 1) {}

    ServerLink& server() { return server_; }
    std::unique_ptr<ClientLink> join();
    void advance(double seconds) { now_ += seconds; }
    void set_weather(const Weather& weather) { weather_ = weather; }

    // Everything the server sent to one client, for tests that check what it gives away.
    size_t bytes_to_clients = 0, bytes_to_server = 0;

private:
    struct Parcel {
        double due;
        Bytes bytes;
    };
    struct Pipe {
        std::deque<Parcel> quick, ordered;
        double last_ordered = 0;
    };
    struct Peer {
        PeerId id;
        Pipe up, down;
        bool open = true, told_joined = false, told_left = false;
    };
    class Server : public ServerLink {
    public:
        explicit Server(LocalNetwork& net) : net_(net) {}
        void receive(std::vector<Happening>& out) override;
        void send(PeerId peer, const Bytes& bytes, Delivery delivery) override;
        void drop(PeerId peer) override;
        int ping_ms(PeerId) const override { return int(net_.weather_.delay * 2000 + net_.weather_.jitter * 1000); }

    private:
        LocalNetwork& net_;
    };
    class Client;

    float random();
    void put(Pipe& pipe, const Bytes& bytes, Delivery delivery);
    template <class Take>
    void take(Pipe& pipe, Take&& take);

    Weather weather_;
    uint32_t random_;
    double now_ = 0;
    std::vector<std::shared_ptr<Peer>> peers_;
    Server server_{*this};
};

}  // namespace ph
