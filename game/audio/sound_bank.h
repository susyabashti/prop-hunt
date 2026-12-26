// Every sound the game has, from content/audio/sounds.json. That file is written by art/audio/build.py,
// so how loud a sound is, how far it carries and which takes it has are decided there.
#pragma once
#include <atomic>
#include <memory>
#include <string>
#include <string_view>
#include <thread>
#include <vector>

#include "audio/clip.h"
#include "audio/reach.h"

namespace ph {

// Sounds that share a volume.
enum class Bus : uint8_t { kWhistles, kSteps, kWeapons, kImpacts, kHits, kWorld, kPlaces, kMusic, kInterface, kTalk, kCount };
constexpr int kBuses = int(Bus::kCount);

struct Sound {
    std::string id;
    std::vector<std::string> files;  // The takes. Without folder or ending.
    Bus bus = Bus::kWorld;
    float gain = 1;
    Reach reach;
    float pitch = 0;                 // Each time a little different: 0.04 is up to 4% higher or lower.
    float lead = 0;                  // Seconds from its start to the moment that matters: the magazine that clicks into place.
    int priority = 5;                // 0 to 10. When too much plays at once, the lowest goes first.
    bool loop = false;
    bool placed = true;              // False for music, menus and what happens to you.
};

class SoundBank {
public:
    SoundBank() = default;
    ~SoundBank();
    SoundBank(const SoundBank&) = delete;
    SoundBank& operator=(const SoundBank&) = delete;

    // Reads the list and begins loading in the background, menus first. A sound that is not there yet
    // is simply not heard.
    bool open(const std::string& folder, std::string& error);
    void wait();                     // Until everything is loaded.
    float loaded() const;            // 0 to 1.
    // The first file that could not be read, or empty. Known once everything is loaded.
    std::string problem() const;

    const std::vector<Sound>& sounds() const { return sounds_; }
    int find(std::string_view id) const;                 // -1 if there is none.
    const SoundClip* clip(int sound, int take) const;    // Null until it is loaded.
    void put(int sound, int take, SoundClip clip);       // For tests. Not while anything plays.

private:
    struct File {
        std::string path;
        std::unique_ptr<SoundClip> clip;
        std::atomic<const SoundClip*> ready{nullptr};
        std::string problem;
    };
    void load_files();

    std::vector<Sound> sounds_;
    std::vector<int> first_file_;                        // Of each sound.
    std::vector<int> by_name_;
    std::vector<std::unique_ptr<File>> files_;
    std::vector<int> order_;
    std::atomic<size_t> next_{0}, done_{0};
    std::atomic<bool> stop_{false};
    std::vector<std::thread> loaders_;
};

float from_db(float decibels);

}  // namespace ph
