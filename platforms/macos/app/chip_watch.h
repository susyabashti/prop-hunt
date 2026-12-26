#pragma once

#include <atomic>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace ph {

// Tells whether timings can be trusted. The graphics chip is shared, and another program that is busy on it for a tenth
// of a second makes one of our frames that late. macOS counts how long each program has used the chip.
class ChipWatch {
public:
    ChipWatch();  // Watches from now on, until it is destroyed.
    ~ChipWatch();
    ChipWatch(const ChipWatch&) = delete;
    ChipWatch& operator=(const ChipWatch&) = delete;

    // How many seconds each other program has used the chip since then, the busiest first. Leaves out a tenth of a second
    // and less.
    std::vector<std::pair<std::string, double>> others();

private:
    void look();
    struct Client {
        std::string program;
        double used = 0;
    };
    std::mutex lock_;
    std::map<uint64_t, Client> clients_;  // By their number in the registry.
    std::map<std::string, double> used_;
    bool first_ = true;
    std::atomic<bool> stop_ = false;
    std::thread thread_;
};

// The time of day at a moment that a command buffer reports, such as 23:21:38.8.
std::string clock_at(double gpu_seconds);

}  // namespace ph
