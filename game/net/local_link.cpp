#include "net/local_link.h"

#include <algorithm>

namespace ph {

float LocalNetwork::random() {
    random_ ^= random_ << 13;
    random_ ^= random_ >> 17;
    random_ ^= random_ << 5;
    return float(random_ >> 8) / 16777216.f;
}

void LocalNetwork::put(Pipe& pipe, const Bytes& bytes, Delivery delivery) {
    double due = now_ + double(weather_.delay + weather_.jitter * random());
    if (delivery == Delivery::kNewest) {
        if (random() < weather_.loss) return;
        pipe.quick.push_back({due, bytes});
        return;
    }
    // A lost message is sent again after about a round trip, and holds up those behind it.
    while (random() < weather_.loss) due += double(weather_.delay * 2 + 0.03f);
    pipe.last_ordered = std::max(pipe.last_ordered, due);
    pipe.ordered.push_back({pipe.last_ordered, bytes});
}

template <class Take>
void LocalNetwork::take(Pipe& pipe, Take&& take) {
    while (!pipe.ordered.empty() && pipe.ordered.front().due <= now_) {
        take(std::move(pipe.ordered.front().bytes));
        pipe.ordered.pop_front();
    }
    for (size_t i = 0; i < pipe.quick.size();) {
        if (pipe.quick[i].due > now_) {
            ++i;
            continue;
        }
        take(std::move(pipe.quick[i].bytes));
        pipe.quick.erase(pipe.quick.begin() + long(i));
    }
}

class LocalNetwork::Client : public ClientLink {
public:
    Client(LocalNetwork& net, std::shared_ptr<Peer> peer) : net_(net), peer_(std::move(peer)) {}
    ~Client() override {
        const std::lock_guard lock(net_.mutex_);
        peer_->open = false;
    }
    State state() const override {
        const std::lock_guard lock(net_.mutex_);
        return peer_->open ? State::kOpen : State::kClosed;
    }
    void receive(std::vector<Bytes>& out) override {
        const std::lock_guard lock(net_.mutex_);
        net_.take(peer_->down, [&](Bytes&& b) { out.push_back(std::move(b)); });
    }
    void send(const Bytes& bytes, Delivery delivery) override {
        const std::lock_guard lock(net_.mutex_);
        net_.bytes_to_server += bytes.size();
        net_.put(peer_->up, bytes, delivery);
    }
    int ping_ms() const override { return net_.server_.ping_ms(peer_->id); }

private:
    LocalNetwork& net_;
    std::shared_ptr<Peer> peer_;
};

std::unique_ptr<ClientLink> LocalNetwork::join() {
    const std::lock_guard lock(mutex_);
    auto peer = std::make_shared<Peer>();
    peer->id = PeerId(peers_.size() + 1);
    peers_.push_back(peer);
    return std::make_unique<Client>(*this, peer);
}

void LocalNetwork::Server::receive(std::vector<Happening>& out) {
    const std::lock_guard lock(net_.mutex_);
    for (const auto& peer : net_.peers_) {
        if (!peer->told_joined) {
            peer->told_joined = true;
            out.push_back({Happening::Kind::kJoined, peer->id, {}});
        }
        if (peer->told_left) continue;
        net_.take(peer->up, [&](Bytes&& b) { out.push_back({Happening::Kind::kMessage, peer->id, std::move(b)}); });
        if (!peer->open) {
            peer->told_left = true;
            out.push_back({Happening::Kind::kLeft, peer->id, {}});
        }
    }
}

void LocalNetwork::Server::send(PeerId id, const Bytes& bytes, Delivery delivery) {
    const std::lock_guard lock(net_.mutex_);
    for (const auto& peer : net_.peers_)
        if (peer->id == id && peer->open) {
            net_.bytes_to_clients += bytes.size();
            net_.put(peer->down, bytes, delivery);
        }
}

void LocalNetwork::Server::drop(PeerId id) {
    const std::lock_guard lock(net_.mutex_);
    for (const auto& peer : net_.peers_)
        if (peer->id == id) peer->open = false;
}

void JoinedLinks::receive(std::vector<Happening>& out) {
    std::vector<Happening> some;
    for (PeerId side = 0; side < 2; ++side) {
        some.clear();
        links_[side]->receive(some);
        for (Happening& h : some) {
            h.peer = h.peer << 1 | side;
            out.push_back(std::move(h));
        }
    }
}

}  // namespace ph
