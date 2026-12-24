// Joins a server and its players inside one program. Used for practice, for hosting, and by tests,
// which make it behave like a bad connection.
#pragma once
#include <deque>
#include <memory>
#include <mutex>

#include "net/link.h"

namespace ph {

struct Weather {
    float delay = 0;     // Seconds each way.
    float jitter = 0;    // Up to this much more, at random.
    float loss = 0;      // Share of messages lost.
};

// The server may run on another thread than the players.
class LocalNetwork {
public:
    explicit LocalNetwork(const Weather& weather = {}, uint32_t seed = 7) : weather_(weather), random_(seed | 1) {}

    ServerLink& server() { return server_; }
    std::unique_ptr<ClientLink> join();
    void advance(double seconds) {
        const std::lock_guard lock(mutex_);
        now_ += seconds;
    }

    // Traffic so far.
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

    std::mutex mutex_;
    Weather weather_;
    uint32_t random_;
    double now_ = 0;
    std::vector<std::shared_ptr<Peer>> peers_;
    Server server_{*this};
};

// Lets people in the same app and people far away join the same server.
class JoinedLinks : public ServerLink {
public:
    JoinedLinks(ServerLink& near, ServerLink& far) : links_{&near, &far} {}
    void receive(std::vector<Happening>& out) override;
    void send(PeerId peer, const Bytes& bytes, Delivery delivery) override { links_[peer & 1]->send(peer >> 1, bytes, delivery); }
    void flush() override {
        for (ServerLink* l : links_) l->flush();
    }
    void drop(PeerId peer) override { links_[peer & 1]->drop(peer >> 1); }
    int ping_ms(PeerId peer) const override { return links_[peer & 1]->ping_ms(peer >> 1); }

private:
    ServerLink* links_[2];
};

}  // namespace ph
