// Reads the menus aloud with the voice of the Mac. When VoiceOver is on, it takes the voice and the speed chosen there.
#pragma once
#include <memory>

#include "ui/spoken.h"

namespace ph {

class SystemVoice {
public:
    // Without `aloud` everything runs as usual, but nobody hears it. For the tests.
    explicit SystemVoice(bool aloud);
    ~SystemVoice();                                   // Stops in the middle of a word.

    // Returns at once. `volume` goes from 0 to 1.
    void say(const SpokenLine& line, float volume);
    // Whether it has anything left to say. It learns that a moment later, so call this in every frame.
    bool speaking() const;
    int begun() const;                                // How many lines it began to say.
    static bool available();                          // This Mac has a voice that speaks English.

private:
    struct Parts;
    std::shared_ptr<Parts> parts_;
};

}  // namespace ph
