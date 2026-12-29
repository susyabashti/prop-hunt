#include "audio/room.h"

#include <algorithm>
#include <cmath>

#include "audio/clip.h"

namespace ph {
namespace {

constexpr float kLineMs[] = {29.7f, 37.1f, 41.1f, 43.7f, 53.0f, 59.9f, 67.3f, 73.1f};
constexpr float kLargest = 1.6f, kLatestMs = 260;

// Section 6 of the spec asks for these four. The harbor is the open air by the water.
const RoomSound kRooms[] = {
    // Hardly any tail. The houses across the square throw one short answer back.
    {"plaza", "places/plaza", 0.55f, 0.55f, 1.5f, 5200, 260, 0.22f, {{58, 0.30f, -0.7f}, {83, 0.34f, 0.6f}, {121, 0.22f, -0.3f}, {167, 0.12f, 0.8f}, {}, {}}},
    // Warm and boxy: close walls, and wood that drinks the treble.
    {"interior", "places/tavern", 0.75f, 0.42f, 0.42f, 2600, 90, 0.75f, {{6.1f, 0.42f, -0.8f}, {9.7f, 0.40f, 0.8f}, {14.3f, 0.32f, -0.3f}, {19.9f, 0.26f, 0.4f}, {27.1f, 0.18f, -0.6f}, {}}},
    // Tight and hard: sound runs up and down between two walls.
    {"stone", "places/cellar", 0.95f, 1.25f, 0.62f, 6800, 150, 0.90f, {{11.3f, 0.45f, -0.9f}, {17.9f, 0.42f, 0.9f}, {29.3f, 0.34f, -0.7f}, {38.7f, 0.28f, 0.7f}, {51.1f, 0.2f, -0.5f}, {62.3f, 0.15f, 0.5f}}},
    // Under the rafters: bigger than the tavern, still wood.
    {"attic", "places/attic", 0.70f, 0.62f, 0.80f, 3400, 120, 0.70f, {{9.1f, 0.34f, 0.7f}, {15.7f, 0.33f, -0.7f}, {24.1f, 0.28f, 0.2f}, {36.7f, 0.2f, -0.5f}, {}, {}}},
    {"harbor", "places/harbor", 0.42f, 0.50f, 1.6f, 4600, 280, 0.16f, {{74, 0.26f, 0.6f}, {131, 0.2f, -0.6f}, {203, 0.1f, 0.3f}, {}, {}, {}}},
    // Snow swallows sound, so there is almost no tail and little treble comes back. Only the ice cliffs answer, late and from far off.
    {"glacier", "places/glacier", 0.44f, 0.32f, 1.6f, 2600, 300, 0.06f, {{171, 0.27f, -0.8f}, {236, 0.20f, 0.7f}, {}, {}, {}, {}}},
    // Hard, wet walls close by: bright, and it rings on.
    {"ice-cave", "places/ice-cave", 0.95f, 1.7f, 0.85f, 8800, 170, 0.85f, {{8.7f, 0.42f, 0.9f}, {15.1f, 0.40f, -0.9f}, {24.7f, 0.33f, 0.6f}, {41.3f, 0.27f, -0.6f}, {63.9f, 0.2f, 0.4f}, {88.0f, 0.14f, -0.3f}}},
    // A long tube of thin metal with torn cloth and seats in it.
    {"cabin", "places/tavern", 0.72f, 0.38f, 0.55f, 3600, 140, 0.60f, {{5.3f, 0.45f, -0.7f}, {10.9f, 0.38f, 0.7f}, {23.6f, 0.26f, 0.1f}, {47.2f, 0.16f, -0.1f}, {}, {}}},
};

float one_pole(float hz) { return 1 - std::exp(-2 * 3.14159265f * hz / kSampleRate); }

}  // namespace

const RoomSound& room_sound(std::string_view name) {
    for (const RoomSound& r : kRooms)
        if (name == r.name) return r;
    return kRooms[0];
}

Room::Room() {
    for (int i = 0; i < kLines; ++i) lines_[i].samples.assign(size_t(kLineMs[i] * kLargest * kSampleRate / 1000) + 2, 0.f);
    early_.assign(size_t(kLatestMs * kSampleRate / 1000) + 1, 0.f);
}

void Room::become(const RoomSound& s) {
    for (int i = 0; i < kLines; ++i) {
        Line& l = lines_[i];
        std::fill(l.samples.begin(), l.samples.end(), 0.f);
        l.length = std::clamp(int(kLineMs[i] * s.size * kSampleRate / 1000), 1, int(l.samples.size()));
        l.at = 0;
        l.dull = 0;
        l.back = std::pow(10.f, -3 * float(l.length) / kSampleRate / s.decay);
    }
    std::fill(early_.begin(), early_.end(), 0.f);
    early_at_ = 0;
    for (int i = 0; i < 6; ++i) {
        const RoomSound::Echo& e = s.echoes[i];
        taps_[i].after = e.after > 0 ? std::min(int(e.after * kSampleRate / 1000), int(early_.size()) - 1) : 0;
        const float turn = (e.side + 1) * 3.14159265f / 4;
        taps_[i].left = e.level * std::cos(turn);
        taps_[i].right = e.level * std::sin(turn);
    }
    keep_ = one_pole(s.dull);
    thin_ = one_pole(s.thin);
    level_ = s.level;
    tail_ = s.tail * 0.5f;
    low_ = 0;
    quiet_for_ = 1 << 20;
}

void Room::add(const float* in, float* left, float* right, int frames) {
    float loudest = 0;
    for (int n = 0; n < frames; ++n) loudest = std::max(loudest, std::fabs(in[n]));
    if (loudest > 1e-7f) quiet_for_ = 0;
    else if (quiet_for_ > 2 * kSampleRate + int(early_.size())) return;
    else quiet_for_ += frames;

    const int early_size = int(early_.size());
    for (int n = 0; n < frames; ++n) {
        low_ += (in[n] - low_) * thin_;
        const float x = (in[n] - low_) * level_ + 1e-18f;
        early_[size_t(early_at_)] = x;
        float l = 0, r = 0;
        for (const Tap& t : taps_) {
            if (!t.after) continue;
            int at = early_at_ - t.after;
            if (at < 0) at += early_size;
            const float e = early_[size_t(at)];
            l += e * t.left;
            r += e * t.right;
        }
        if (++early_at_ == early_size) early_at_ = 0;

        float out[kLines], sum = 0;
        for (int i = 0; i < kLines; ++i) {
            Line& line = lines_[i];
            line.dull += (line.samples[size_t(line.at)] - line.dull) * keep_;
            out[i] = line.dull * line.back;
            sum += out[i];
        }
        sum *= 2.f / kLines;
        for (int i = 0; i < kLines; ++i) {
            Line& line = lines_[i];
            line.samples[size_t(line.at)] = x * (i & 2 ? -0.35f : 0.35f) + out[i] - sum;
            if (++line.at >= line.length) line.at = 0;
        }
        left[n] += l + tail_ * (out[0] - out[2] + out[4] - out[6]);
        right[n] += r + tail_ * (out[1] - out[3] + out[5] - out[7]);
    }
}

}  // namespace ph
