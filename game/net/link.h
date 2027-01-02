// How messages travel, without saying what carries them. The game only sees these two interfaces.
// Behind them is a real network, or nothing at all when the server runs inside the same app.
#pragma once
#include <string>

#include "net/bits.h"

namespace ph {

enum class Delivery {
    kNewest,    // Fast. May be lost or arrive late.
    kInOrder,   // Always arrives, in order.
};

using PeerId = uint32_t;

class ServerLink {
public:
    struct Happening {
        enum class Kind { kJoined, kLeft, kMessage } kind;
        PeerId peer;
        Bytes bytes;
    };
    virtual ~ServerLink() = default;
    virtual void receive(std::vector<Happening>& out) = 0;
    virtual void send(PeerId peer, const Bytes& bytes, Delivery delivery) = 0;
    // Passes on what was sent. Called at the end of every step.
    virtual void flush() {}
    virtual void drop(PeerId peer) = 0;
    virtual int ping_ms(PeerId peer) const = 0;
    // The account they play for, if a service of ours vouches for it. 0 when they play for nothing but fun.
    virtual uint64_t account(PeerId) const { return 0; }
};

class ClientLink {
public:
    enum class State { kConnecting, kOpen, kClosed };
    virtual ~ClientLink() = default;
    virtual State state() const = 0;
    virtual std::string why_closed() const { return {}; }
    virtual bool gone() const { return false; }  // Closed, and there is nothing to come back to.
    virtual void receive(std::vector<Bytes>& out) = 0;
    virtual void send(const Bytes& bytes, Delivery delivery) = 0;
    virtual void flush() {}
    virtual int ping_ms() const = 0;
};

}  // namespace ph
