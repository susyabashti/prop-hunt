// Which music plays, and how one piece leads into the next. In a match everything runs at 120 beats a
// minute, so a second is two beats, and pieces join on the beat.
#pragma once
#include <array>

#include "audio/mixer.h"
#include "audio/sound_bank.h"

namespace ph {

class Music {
public:
    enum class Scene : uint8_t { kSilence, kMenu, kHiding, kHunt, kFrenzy, kRoundWon, kRoundLost, kMatchWon, kMatchLost };

    static constexpr size_t kScenes = size_t(Scene::kMatchLost) + 1;

    Music(Mixer& mixer, const SoundBank& bank) : mixer_(mixer), bank_(bank) { levels_.fill(1); }

    // Call every frame. `age` is how long this scene has lasted, for a player who comes in late.
    void update(Scene scene, float age);
    // How loud each scene's music is, by Scene. What is playing glides there.
    void set_levels(const std::array<float, kScenes>& levels);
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
    // How loud a piece is here, before the music's own volume.
    float gain(int sound) const { return bank_.sounds()[size_t(sound)].gain * levels_[size_t(scene_)]; }
    void fade(Track& track, float seconds);
    bool loaded(const char* id) const;

    Mixer& mixer_;
    const SoundBank& bank_;
    Scene scene_ = Scene::kSilence;
    std::array<float, kScenes> levels_;
    bool waiting_ = false;    // The piece for this scene is not loaded yet, or the mixer could not take it.
    Track main_, hunt_, chase_;
    int64_t chase_until_ = 0;
};

}  // namespace ph
