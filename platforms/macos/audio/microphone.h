// Listens through the Mac's microphone, whichever is chosen in System Settings, while the game wants it to and the
// player allows it.
#pragma once
#include <functional>
#include <memory>
#include <string>

namespace ph {

class Microphone {
public:
    // Samples of one channel, `rate` of them a second. Called on the system's sound thread, which must never wait.
    using Take = std::function<void(const float* samples, int count, double rate)>;

    explicit Microphone(Take take);
    // Once this is over, `take` is not called again.
    ~Microphone();

    // Opens or closes it, in the background because that takes the system a moment. Call as often as you like.
    void want(bool open);
    // Why it could not be opened, once.
    std::string take_problem();

    enum class Allowed { kNotAsked, kYes, kNo };
    static Allowed allowed();
    // Shows the system's question, the first time. `then` is called on the main thread.
    static void ask(std::function<void(bool allowed)> then);

private:
    struct Parts;
    std::shared_ptr<Parts> parts_;
    bool wanted_ = false;
};

}  // namespace ph
