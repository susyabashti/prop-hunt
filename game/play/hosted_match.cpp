#include "play/hosted_match.h"

namespace ph {

HostedMatch::HostedMatch(const ServerOptions& options, std::unique_ptr<ServerLink> far) : far_(std::move(far)) {
    ServerLink* link = &network_.server();
    if (far_) {
        both_ = std::make_unique<JoinedLinks>(*link, *far_);
        link = both_.get();
    }
    // Loading a map and working out the bots' paths takes a moment, so that happens on the thread too.
    thread_ = std::thread([this, link, options] {
        server_ = std::make_unique<Server>(*link, options);
        using Clock = std::chrono::steady_clock;
        const auto length = std::chrono::nanoseconds(1'000'000'000 / kStepsPerSecond);
        auto next = Clock::now();
        while (!stopping_) {
            step();
            next += length;
            // After a long pause, such as a sleeping laptop, carry on from here instead of rushing.
            if (Clock::now() - next > std::chrono::milliseconds(250)) next = Clock::now();
            std::this_thread::sleep_until(next);
        }
    });
}

HostedMatch::~HostedMatch() {
    stop_clock();
    if (server_) server_->close();
}

void HostedMatch::stop_clock() {
    stopping_ = true;
    if (thread_.joinable()) thread_.join();
}

void HostedMatch::step() {
    network_.advance(1.0 / kStepsPerSecond);
    server_->step();
}

}  // namespace ph
