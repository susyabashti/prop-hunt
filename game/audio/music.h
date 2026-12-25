// Which music plays, and how one piece leads into the next. In a match everything runs at 120 beats a
// minute, so a second is two beats, and pieces join on the beat.
#pragma once
#include "audio/mixer.h"
#include "audio/sound_bank.h"

namespace ph {

class Music {
public:
    enum class Scene : uint8_t { kSilence, kMenu, kHiding, kHunt, kFrenzy, kRoundWon, kRoundLost, kMatchWon, kMatchLost };

    Music(Mixer& mixer, const SoundBank& bank) : mixer_(mixer), bank_(bank) {}

    // Call every frame. `age` is how long this scene has lasted, for a player who comes in late.
    void update(Scene scene, float age);
    // A damaged Prop is on the run close by. Goes on for a while after the last call.
    void chase();
    void end_chase();

    bool chasing() const { return chase_.voice != 0; }
    Scene scene() const { return scene_; }
    int64_t hunt_began() const { return hunt_.began; }     // On the mixer's clock. For tests.
    int64_t chase_began() const { return chase_.began; }

private:
    struct Track {
        int sound = -1;
        uint32_t voice = 0;
        int64_t began = 0;    // Where the piece would have started, had it played from its first note.
    };
    // Starts a piece `from` seconds in, at `when` on the mixer's clock.
    Track start(const char* id, float from, float fade_in, int64_t when);
    void enter(float age);
    void fade(Track& track, float seconds);
    bool loaded(const char* id) const;

    Mixer& mixer_;
    const SoundBank& bank_;
    Scene scene_ = Scene::kSilence;
    bool waiting_ = false;    // The piece for this scene is not loaded yet.
    Track main_, hunt_, chase_;
    int64_t chase_until_ = 0;
};

}  // namespace ph
