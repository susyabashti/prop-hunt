// Turns plain datagrams, which may be lost, doubled or arrive out of order, into the two kinds of
// delivery the game needs. One of these sits at each end of a connection.
#pragma once
#include <deque>
#include <functional>
#include <map>

#include "net/link.h"

namespace ph {

class Steady {
public:
    static constexpr size_t kLargestDatagram = 1200;
    static constexpr size_t kLargestMessage = 1150;

    void send(const Bytes& message, Delivery delivery);
    // Passes on everything that is due, as datagrams. Call once a step, after sending. `now` is in seconds.
    void flush(double now, const std::function<void(const Bytes&)>& put);
    // Takes in one datagram and adds the messages that are ready to `out`.
    void receive(std::span<const uint8_t> datagram, double now, std::vector<Bytes>& out);

    int ping_ms() const { return int(round_trip_ * 1000 + 0.5); }
    // The other end has not confirmed anything for so long that there is no point in going on.
    bool hopeless() const { return waiting_.size() > 2000; }

private:
    struct Waiting {
        uint16_t id;
        Bytes bytes;
        double sent = -1;
    };
    std::deque<Bytes> quick_;
    std::deque<Waiting> waiting_;       // Sent or not, but not confirmed yet.
    uint16_t next_id_ = 0;
    uint16_t expected_ = 0;             // The next one to hand over.
    std::map<uint16_t, Bytes> early_;   // Arrived before the ones they follow.
    bool owes_reply_ = false;
    double last_sent_ = -1;
    // To measure the round trip, each end sends back the last time it was sent.
    uint16_t their_time_ = 0;
    double their_time_at_ = -1;
    double round_trip_ = 0.1, wobble_ = 0.02;
    bool measured_ = false;
};

}  // namespace ph
