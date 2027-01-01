#include "audio/music.h"

#include <algorithm>
#include <cmath>

namespace ph {
namespace {

constexpr int64_t kBeat = kSampleRate / 2, kBar = 4 * kBeat;
constexpr float kHuntAfter = 3.0f;       // Seconds. The Hunters' fanfare comes first.
constexpr float kChaseLasts = 7;
constexpr float kUnderChase = 0.7f;      // The hunt steps back a little.

const char* piece(Music::Scene s) {
    using S = Music::Scene;
    switch (s) {
        case S::kMenu: return "music/menu";
        case S::kHiding: return "music/hiding";
        case S::kHunt: return "music/hunt";
        case S::kFrenzy: return "music/frenzy";
        case S::kRoundWon: return "music/round-won";
        case S::kRoundLost: return "music/round-lost";
        case S::kMatchWon: return "music/match-won";
        case S::kMatchLost: return "music/match-lost";
        case S::kSilence: break;
    }
    return nullptr;
}

}  // namespace

bool Music::loaded(const char* id) const {
    const int sound = bank_.find(id);
    return sound >= 0 && bank_.clip(sound, 0);
}

Music::Track Music::start(const char* id, float from, float fade_in, int64_t when) {
    Track t;
    t.sound = bank_.find(id);
    if (t.sound < 0) return t;
    const Sound& s = bank_.sounds()[size_t(t.sound)];
    Start o;
    o.clip = bank_.clip(t.sound, 0);
    if (!o.clip || (!s.loop && from >= o.clip->seconds() - 0.1f)) return t;
    o.bus = Bus::kMusic;
    o.gain = gain(t.sound);
    o.from = from;
    o.fade_in = fade_in;
    o.when = uint64_t(std::max<int64_t>(when, 0));
    o.loop = s.loop;
    o.importance = 100;
    t.voice = mixer_.play(o);
    t.began = when - std::llround(double(from) * kSampleRate);
    return t;
}

void Music::fade(Track& track, float seconds) {
    mixer_.stop(track.voice, seconds);
    track = {};
}

void Music::enter(float age) {
    const int64_t now = int64_t(mixer_.clock());
    const char* id = piece(scene_);
    if (!id) return;
    if (!loaded(id)) {
        waiting_ = true;
        return;
    }
    if (scene_ == Scene::kHunt) {
        const float into = age - kHuntAfter;
        if (into < 0) {
            if (!main_.voice) main_ = start("music/hunters-out", age, 0, now);
            hunt_ = start(id, 0, 0, now + int64_t(double(-into) * kSampleRate));
        } else {
            const float length = bank_.clip(bank_.find(id), 0)->seconds();
            hunt_ = start(id, std::fmod(into, length), 1, now);
        }
        waiting_ = !hunt_.voice;
        return;
    }
    // Hiding and the frenzy last exactly as long as their stage, so whoever comes late joins in the middle.
    const bool fits_stage = scene_ == Scene::kHiding || scene_ == Scene::kFrenzy;
    const float from = fits_stage && age > 0.1f ? age : 0;
    main_ = start(id, from, scene_ == Scene::kMenu ? 0.8f : from > 0 ? 0.6f : 0, now);
    // While the speakers have not started, the mixer's list of orders can be full. Then ask again in the next frame.
    waiting_ = !main_.voice;
}

void Music::update(Scene scene, float age) {
    if (scene != scene_) {
        const bool ran_out = scene_ == Scene::kFrenzy && int64_t(mixer_.clock()) > main_.began + int64_t(29.5 * kSampleRate);
        const bool result = scene >= Scene::kRoundWon;
        if (ran_out) main_ = {};         // Its last chord rings on under the result.
        else fade(main_, result ? 0.25f : scene_ == Scene::kMenu ? 0.9f : 0.5f);
        fade(hunt_, result ? 0.25f : 0.6f);
        fade(chase_, result ? 0.25f : 0.6f);
        scene_ = scene;
        enter(age);
    } else if (waiting_) {
        enter(age);
    }
    if (chase_.voice && int64_t(mixer_.clock()) > chase_until_) end_chase();
}

void Music::set_levels(const std::array<float, kScenes>& levels) {
    const bool changed = levels[size_t(scene_)] != levels_[size_t(scene_)];
    levels_ = levels;
    if (!changed) return;
    constexpr float kGlide = 0.05f;
    if (main_.voice) mixer_.set_gain(main_.voice, gain(main_.sound), kGlide);
    if (hunt_.voice) mixer_.set_gain(hunt_.voice, gain(hunt_.sound) * (chase_.voice ? kUnderChase : 1), kGlide);
    if (chase_.voice) mixer_.set_gain(chase_.voice, gain(chase_.sound), kGlide);
}

void Music::chase() {
    const int64_t now = int64_t(mixer_.clock());
    if (scene_ != Scene::kHunt || !hunt_.voice || now + 2 * kBeat < hunt_.began) return;
    chase_until_ = now + int64_t(kChaseLasts * kSampleRate);
    if (chase_.voice || !loaded("music/chase")) return;
    // Comes in on the next beat, at the same beat of its first bar.
    const int64_t beats = std::max<int64_t>((now + kSampleRate / 50 - hunt_.began + kBeat - 1) / kBeat, 0);
    const float from = float(beats % (kBar / kBeat)) * 0.5f;
    chase_ = start("music/chase", from, 0.5f, hunt_.began + beats * kBeat);
    if (chase_.voice) mixer_.set_gain(hunt_.voice, gain(hunt_.sound) * kUnderChase, 0.5f);
}

void Music::end_chase() {
    if (!chase_.voice) return;
    fade(chase_, 1.8f);
    if (hunt_.voice) mixer_.set_gain(hunt_.voice, gain(hunt_.sound), 1.8f);
}

}  // namespace ph
