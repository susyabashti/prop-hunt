// Gives the game's sound to the Mac: headphones, speakers, whatever is chosen in System Settings.
#pragma once
#include <functional>
#include <memory>
#include <string>

namespace ph {

class SoundOutput {
public:
    // Fills pairs of left and right samples, 48,000 a second. Called on the system's sound thread, which
    // must never wait, so it takes no locks and asks for no memory.
    using Render = std::function<void(float* out, int frames)>;

    // Returns null when the Mac has nothing to play sound on. The game then goes on in silence.
    static std::unique_ptr<SoundOutput> start(Render render, std::string& error);
    // Once this is over, `render` is not called again.
    ~SoundOutput();

    bool running() const;
    double seconds_late() const;      // From a sample being made to it being heard.

private:
    SoundOutput() = default;
    struct Parts;
    std::unique_ptr<Parts> parts_;
};

}  // namespace ph
