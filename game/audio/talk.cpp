#include "audio/talk.h"

#include <algorithm>
#include <cmath>

namespace ph {
namespace {

constexpr float kKeepOpen = 30;           // Seconds that the microphone stays open after the key was last used.
constexpr int kTail = 5;                  // Frames after the key comes up. What is said then was begun before.
constexpr int kPause = 25;                // Frames of quiet until an open line closes.
constexpr float kUsualLevel = -21;        // Decibels, on average, that every voice is brought to.
constexpr int kAhead = kSampleRate / 25;  // Samples that wait for the speakers: 40 ms.
constexpr int kEnough = 3;                // Messages to collect before a voice begins, so that late ones are no gap.
constexpr int kTooMany = 9;               // Waiting messages. More only make the voice late.
constexpr int kGuesses = 3;               // Frames made up when nothing arrives any more, each quieter.

float loudness(const std::array<float, kSpeechFrame>& frame) {
    float sum = 0;
    for (float s : frame) sum += s * s;
    return 10 * std::log10(sum / kSpeechFrame + 1e-10f);
}

}  // namespace

int SampleQueue::push(const float* samples, int count) {
    const uint32_t at = written_.load(std::memory_order_relaxed), used = at - taken_.load(std::memory_order_acquire);
    const uint32_t n = std::min(uint32_t(std::max(count, 0)), room_ - used);
    for (uint32_t i = 0; i < n; ++i) samples_[(at + i) % room_] = samples[i];
    written_.store(at + n, std::memory_order_release);
    return int(n);
}

int SampleQueue::pop(float* samples, int count) {
    const uint32_t at = taken_.load(std::memory_order_relaxed), there = written_.load(std::memory_order_acquire) - at;
    const uint32_t n = std::min(uint32_t(std::max(count, 0)), there);
    for (uint32_t i = 0; i < n; ++i) samples[i] = samples_[(at + i) % room_];
    taken_.store(at + n, std::memory_order_release);
    return int(n);
}

// ------------------------------------------------------------ Yours

void MyVoice::feed(const float* samples, int count, double rate) {
    if (!(rate >= 8000 && rate <= 400000)) return;
    const double step = rate / kSampleRate;
    float made[256];
    int n = 0;
    const auto pass_on = [&] { heard_.push(made, n), n = 0; };
    // A faster microphone hears more than can be passed on. The average of what is skipped keeps it from hissing.
    const float smooth = step > 1.01 ? float(1 / step) : 1.f;
    for (int i = 0; i < count; ++i) {
        const float s = std::isfinite(samples[i]) ? std::clamp(samples[i], -1.f, 1.f) : 0;
        past_[0] = past_[1], past_[1] = past_[2], past_[2] = past_[3];
        past_[3] += (s - past_[3]) * smooth;
        if (smooth == 1.f) past_[3] = s;
        // A curve through the last four, between the two in the middle.
        for (; between_ < 1; between_ += step) {
            const float t = float(between_), a = past_[0], b = past_[1], c = past_[2], d = past_[3];
            made[n++] = b + 0.5f * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)));
            if (n == int(std::size(made))) pass_on();
        }
        between_ -= 1;
    }
    pass_on();
}

void MyVoice::stop() {
    float away[256];
    while (heard_.pop(away, 256) > 0) {}
    wanted_ = open_ = false;
    kept_ = tail_ = loud_ = 0;
    since_held_ = 1000;
}

// Compares with how loud it is here when nobody speaks, which it learns by itself.
bool MyVoice::sounds_like_speech(float level) {
    floor_ = level < floor_ ? floor_ + (level - floor_) * 0.25f : std::min(floor_ + 0.03f, -30.f);
    const bool loud = level > std::max(floor_ + (open_ ? 6.f : 11.f), -55.f);
    loud_ = loud ? loud_ + 1 : 0;
    if (loud && (open_ || loud_ >= 2)) tail_ = kPause;
    return tail_ > 0;
}

void MyVoice::send(const std::array<float, kSpeechFrame>& frame, std::vector<Talk>& out) {
    // Everyone is brought to about the same loudness, slowly, and never beyond what fits.
    const float level = loudness(frame);
    if (level > std::max(floor_ + 8, -50.f)) gain_ = std::clamp(gain_ + std::clamp(kUsualLevel - level - gain_, -12.f, 6.f) * 0.06f, -10.f, 24.f);
    const float gain = std::pow(10.f, gain_ / 20);
    std::array<float, kSpeechFrame> ready;
    for (size_t i = 0; i < frame.size(); ++i) {
        const float s = frame[i] * gain, a = std::fabs(s);
        ready[i] = a < 0.6f ? s : std::copysign(0.6f + 0.35f * std::tanh((a - 0.6f) / 0.35f), s);
    }
    Talk t;
    t.first = !open_;
    if (!open_) encoder_.begin();
    open_ = true;
    t.number = number_++;
    t.sound = encoder_.encode(ready.data());
    if (!t.sound.empty()) out.push_back(std::move(t));
}

void MyVoice::update(TeamVoice how, bool held, float seconds, std::vector<Talk>& out) {
    if (how == TeamVoice::kOff) return stop();
    since_held_ = held ? 0 : since_held_ + seconds;
    wanted_ = how == TeamVoice::kAlways || since_held_ < kKeepOpen;
    std::array<float, kSpeechFrame> frame;
    while (heard_.size() >= kSpeechFrame) {
        heard_.pop(frame.data(), kSpeechFrame);
        // Below 90 Hz there is only rumble.
        for (float& s : frame) {
            last_out_ = 0.9883f * (last_out_ + s - last_in_);
            last_in_ = s;
            s = last_out_;
        }
        if (how == TeamVoice::kHold) {
            if (held) tail_ = kTail;
            kept_ = 0;
        } else {
            sounds_like_speech(loudness(frame));
        }
        if (tail_ > 0) {
            --tail_;
            for (int i = 0; i < kept_; ++i) send(before_[size_t(i)], out);
            kept_ = 0;
            send(frame, out);
            if (tail_ == 0) open_ = false;
        } else if (how == TeamVoice::kAlways) {
            if (kept_ == int(before_.size())) std::rotate(before_.begin(), before_.begin() + 1, before_.end()), --kept_;
            before_[size_t(kept_++)] = frame;
        }
    }
}

// ------------------------------------------------------------ Everyone else's

struct TheirVoices::Person {
    SpeechDecoder decoder;
    struct Waiting {
        bool here = false;
        Talk talk;
    };
    std::array<Waiting, 32> waiting;      // By their number.
    int count = 0;
    uint16_t next = 0;
    bool speaking = false;
    float waited = 0;                     // Seconds since the first message.
    int guessed = 0;
    SampleQueue ready{kSampleRate / 2};

    Waiting* at(uint16_t number) {
        Waiting& w = waiting[number % waiting.size()];
        return w.here && w.talk.number == number ? &w : nullptr;
    }
    // Only when there is one.
    const Waiting* oldest() const {
        const Waiting* first = nullptr;
        for (const Waiting& w : waiting)
            if (w.here && (!first || int16_t(w.talk.number - first->talk.number) < 0)) first = &w;
        return first;
    }
    void forget(Waiting& w) { w.here = false, w.talk.sound.clear(), --count; }
    void put(const float* frame, float gain = 1) {
        float out[kSpeechFrame];
        for (int i = 0; i < kSpeechFrame; ++i) out[i] = std::isfinite(frame[i]) ? std::clamp(frame[i], -1.f, 1.f) * gain : 0;
        ready.push(out, kSpeechFrame);
    }
};

TheirVoices::TheirVoices() {
    for (auto& p : people_) p = std::make_unique<Person>();
}
TheirVoices::~TheirVoices() = default;

void TheirVoices::hear(const Talk& talk) {
    if (talk.player >= people_.size()) return;
    Person& p = *people_[talk.player];
    const int16_t ahead = int16_t(talk.number - p.next);
    if (p.speaking && ahead < 0 && ahead > -int(p.waiting.size())) return;  // Too late.
    if (p.speaking && (ahead < 0 || ahead >= int(p.waiting.size()))) {
        // They began again somewhere else.
        for (Person::Waiting& w : p.waiting)
            if (w.here) p.forget(w);
        p.speaking = false, p.waited = 0;
    }
    Person::Waiting& w = p.waiting[talk.number % p.waiting.size()];
    if (w.here) {
        if (w.talk.number == talk.number) return;
        p.forget(w);
    }
    w.here = true, w.talk = talk, ++p.count;
}

void TheirVoices::update(float seconds) {
    const int ahead = std::clamp(int(2.5f * seconds * kSampleRate), kAhead, kSampleRate / 5);  // A slow picture asks less often.
    float frame[kSpeechFrame];
    for (auto& person : people_) {
        Person& p = *person;
        if (!p.speaking) {
            if (p.count == 0) continue;
            p.waited += seconds;
            if (p.count < kEnough && p.waited < 0.02f * kEnough) continue;
            p.next = p.oldest()->talk.number;
            p.speaking = true, p.waited = 0, p.guessed = 0;
            p.decoder.begin();
        }
        if (p.count > kTooMany)
            if (Person::Waiting* w = p.at(p.next)) p.decoder.decode(w->talk.sound, frame), p.forget(*w), ++p.next;
        while (p.ready.size() < ahead) {
            if (Person::Waiting* w = p.at(p.next)) {
                if (w->talk.first) p.decoder.begin();
                p.decoder.decode(w->talk.sound, frame);
                p.put(frame);
                p.forget(*w);
                p.guessed = 0;
                ++p.next;
                continue;
            }
            // Lost, or only late. It has until the speakers have almost run dry.
            if (p.ready.size() > ahead / 2) break;
            if (p.count == 0) {
                if (p.guessed == kGuesses) {
                    p.speaking = false, p.waited = 0;
                    break;
                }
                p.decoder.decode_lost({}, frame);
                p.put(frame, 1 - float(++p.guessed) / (kGuesses + 1));
                continue;
            }
            const uint16_t first = p.oldest()->talk.number;
            if (uint16_t(first - p.next) > 5) {  // Too much is missing to make up.
                p.next = first;
                continue;
            }
            const Person::Waiting* after = p.at(uint16_t(p.next + 1));
            p.decoder.decode_lost(after ? std::span<const uint8_t>(after->talk.sound) : std::span<const uint8_t>(), frame);
            p.put(frame);
            ++p.next;
        }
    }
}

void TheirVoices::silence() {
    for (auto& p : people_) {
        for (Person::Waiting& w : p->waiting)
            if (w.here) p->forget(w);
        p->speaking = false, p->waited = 0;
    }
}

int TheirVoices::speaking() const {
    return int(std::count_if(people_.begin(), people_.end(), [](const auto& p) { return p->speaking; }));
}

void TheirVoices::add(float* left, float* right, int frames) {
    float some[kChunk];
    for (auto& p : people_)
        for (int from = 0; from < frames; from += kChunk) {
            const int n = p->ready.pop(some, std::min(kChunk, frames - from));
            for (int i = 0; i < n; ++i) left[from + i] += some[i], right[from + i] += some[i];
            if (n == 0) break;
        }
}

}  // namespace ph
