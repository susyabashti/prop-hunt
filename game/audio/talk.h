// Talking to your team. MyVoice turns what the microphone hears into messages, and TheirVoices turns the messages of
// others back into sound. The microphone and the speakers each work on a thread of their own, which never waits.
#pragma once
#include <array>
#include <atomic>
#include <memory>
#include <vector>

#include "audio/mixer.h"
#include "audio/speech_codec.h"
#include "net/protocol.h"

namespace ph {

// Samples on their way from one thread to another. One puts them in, one takes them out, and nobody waits.
class SampleQueue {
public:
    explicit SampleQueue(uint32_t most) : room_(most), samples_(new float[most]) {}
    int size() const { return int(written_.load(std::memory_order_acquire) - taken_.load(std::memory_order_acquire)); }
    // Each returns how many it managed.
    int push(const float* samples, int count);
    int pop(float* samples, int count);

private:
    uint32_t room_;
    std::unique_ptr<float[]> samples_;
    std::atomic<uint32_t> written_{0}, taken_{0};
};

// As in Settings::team_voice.
enum class TeamVoice : int { kOff, kHold, kAlways };

class MyVoice {
public:
    // On the microphone's thread: samples of one channel, `rate` of them a second.
    void feed(const float* samples, int count, double rate);

    // Once a frame. Adds what is ready to be sent. Nothing ever is while the choice is off, and with "hold to talk" only
    // what was said while the key was down.
    void update(TeamVoice how, bool held, float seconds, std::vector<Talk>& out);
    void stop();                          // There is nobody to talk to.

    // Whether the microphone should be open at all. With "hold to talk" it opens when the key first goes down, and closes
    // again after a while, since opening it each time would cost the first word.
    bool wants_microphone() const { return wanted_; }
    bool talking() const { return open_; }

private:
    bool sounds_like_speech(float level);
    void send(const std::array<float, kSpeechFrame>& frame, std::vector<Talk>& out);

    SampleQueue heard_{kSampleRate / 2};
    // Only the microphone's thread. Changes the rate to 48,000.
    float past_[4] = {};
    double between_ = 0;

    SpeechEncoder encoder_;
    std::array<std::array<float, kSpeechFrame>, 3> before_{};  // Kept so that the first sound of a word is not cut off.
    int kept_ = 0;
    bool wanted_ = false, open_ = false;
    int tail_ = 0, loud_ = 0;             // Frames.
    float since_held_ = 1000;
    float last_in_ = 0, last_out_ = 0;    // Takes out rumble.
    float floor_ = -60, gain_ = 0;        // Decibels: how loud it is when nobody speaks, and what brings a voice to the usual level.
    uint16_t number_ = 0;
};

class TheirVoices : public LiveSound {
public:
    TheirVoices();
    ~TheirVoices() override;

    // The game's side.
    void hear(const Talk& talk);
    void update(float seconds);           // Once a frame.
    void silence();
    int speaking() const;                 // How many of them right now.

    // The speakers' side.
    void add(float* left, float* right, int frames) override;

private:
    struct Person;
    std::array<std::unique_ptr<Person>, kMaxPlayers> people_;
};

}  // namespace ph
