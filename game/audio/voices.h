// Starts sounds, and keeps each in its place while the player moves and turns.
#pragma once
#include <string_view>
#include <vector>

#include "audio/hearing.h"
#include "audio/mixer.h"
#include "audio/sound_bank.h"

namespace ph {

struct How {
    float db = 0;             // Louder or quieter than usual.
    float pitch = 1;
    bool exact = false;       // Without the small change of pitch each time.
    int take = -1;            // -1 picks one, never the same twice in a row.
    float after = 0;          // Seconds from now. A sound with a lead starts earlier by that much, so that it lands then.
    int owner = 0;            // What is still to come can be called off by this number.
    float side = 0;           // Only for your own sounds: -1 left to 1 right.
    float room = 1;           // How much the room answers. 0 for a sound that brings its own echo.
};

class Voices {
public:
    Voices(Mixer& mixer, const SoundBank& bank) : mixer_(mixer), bank_(bank) {}

    // Once a frame, first. `solids` may be null, and then nothing is in the way of anything.
    void listen(const Ears& ears, const Solids* solids, float seconds);

    // Your own hands, feet and head, and everything that is not in the world. Returns 0 if it does not
    // play, or not yet.
    uint32_t play(std::string_view id, const How& how = {});
    uint32_t play_at(std::string_view id, float3 at, const How& how = {});
    // A loop somewhere in the world. Only takes up a voice while it is near enough to hear.
    void keep(std::string_view id, float3 at);
    // A loop that somebody makes for as long as they do something, such as sliding. Call it every frame, with where
    // they are and how it sounds by now. It begins with the first call and fades out when a frame goes by without one.
    // `who` is anyone's own number. With another `id`, one sound turns into the other. `own` is for your own body.
    void go_on(int who, std::string_view id, float3 at, bool own, const How& how = {});

    void call_off(int owner);     // What this owner has not begun yet.
    void stop(uint32_t voice, float seconds) { mixer_.stop(voice, seconds); }
    void silence(float seconds);  // Everything in the world, and what was still to come.

    const Ears& ears() const { return ears_; }
    // How much is in the way of a sound there. Remembers its answers for a moment.
    float blocked(float3 at);

    int in_the_world() const { return int(placed_.size()); }
    int waiting() const { return int(later_.size()); }  // Asked for, with some time still to go.
    int questions() const { return questions_; }  // Asked of the map in this frame. For tests.

private:
    struct Placed {
        uint32_t voice = 0;
        int sound = 0;
        float3 at;
        float blocked = 0;        // As heard now, on its way to `blocked_to`.
        float blocked_to = 0;
        float room = 1;
        float age = 0;            // Seconds since the map was asked.
    };
    struct Kept {
        int sound = 0;
        float3 at;
        uint32_t voice = 0;
    };
    struct Lasting {
        int who = 0, sound = 0;
        uint32_t voice = 0;
        float pitch = 1;          // Its own small change.
        float age = 0;
        bool called = true;       // In this frame.
    };
    struct Later {
        int sound = 0;
        bool placed = false;
        float3 at;
        How how;
    };
    struct Answer {
        float3 at, ear;
        float blocked = 0, age = 0;
    };
    uint32_t play_or_wait(int sound, bool placed, float3 at, How how);
    uint32_t begin(int sound, bool placed, float3 at, const How& how, float fade_in);
    int pick(int sound, int takes);
    float random();

    Mixer& mixer_;
    const SoundBank& bank_;
    Ears ears_;
    const Solids* solids_ = nullptr;
    std::vector<Placed> placed_;
    std::vector<Kept> kept_;
    std::vector<Lasting> lasting_;
    std::vector<Later> later_;
    std::vector<Answer> answers_;
    std::vector<int> last_take_;
    uint32_t random_ = 0x2545F491;
    int questions_ = 0;
};

}  // namespace ph
