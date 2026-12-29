// Hunters who have run too far breathe hard. The less breath is left, the louder and quicker it goes, and it calms down
// again as they walk. Props never breathe: that would give them away.
#pragma once
#include <string_view>
#include <vector>

#include "audio/voices.h"

namespace ph {

// Off since 2026-12-29: it was too loud in play, and everyone heard it. With `true` it is back, for yourself and
// for others. Running out of breath itself, the line on screen and the heaving chest do not depend on it.
constexpr bool kBreathingIsHeard = false;

// A Hunter in this frame.
struct Runner {
    int player = 0;
    float3 head;
    float breath = 1;                // What is left for running, from 1 to 0.
    bool winded = false;             // Ran until nothing was left, and has to walk now.
    bool own = false;                // You.
    bool woman = false;
};

class Breathing {
public:
    explicit Breathing(Voices& voices) : voices_(voices) {}

    // Once a frame, with every Hunter who can be heard.
    void update(const std::vector<Runner>& runners, float seconds);
    void end() { chests_.clear(); }

private:
    struct Chest {
        int player = 0;
        float effort = 0;            // 0 at rest to 1 out of breath.
        float next = 0;              // Seconds until the next breath, in or out.
        bool out = false;            // Which of the two that is.
        bool here = true;            // In this frame.
    };

    Voices& voices_;
    std::vector<Chest> chests_;
};

// Which of the Hunters have a woman's voice. By their ids, as in content/characters/hunters.json.
bool has_womans_voice(std::string_view hunter);

}  // namespace ph
