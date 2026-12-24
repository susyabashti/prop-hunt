// A match server inside the app, on a thread of its own so that it never delays a frame. Practice
// uses it alone. A host lets others in through `far`.
#pragma once
#include <atomic>
#include <thread>

#include "net/local_link.h"
#include "net/server.h"

namespace ph {

class HostedMatch {
public:
    explicit HostedMatch(const ServerOptions& options, std::unique_ptr<ServerLink> far = nullptr);
    ~HostedMatch();
    std::unique_ptr<ClientLink> join() { return network_.join(); }

    // Runs it by hand instead, for tests.
    void stop_clock();
    void step();
    Server& server() { return *server_; }

private:
    LocalNetwork network_;
    std::unique_ptr<ServerLink> far_, both_;
    std::unique_ptr<Server> server_;
    std::atomic<bool> stopping_ = false;
    std::thread thread_;
};

}  // namespace ph
