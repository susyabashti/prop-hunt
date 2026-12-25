// A sound in memory: 48,000 samples a second, 16 bits, one or two channels.
#pragma once
#include <cstdint>
#include <span>
#include <string>
#include <vector>

namespace ph {

constexpr int kSampleRate = 48000;

struct SoundClip {
    std::vector<int16_t> samples;  // Left and right take turns when there are two channels.
    int channels = 1;
    int frames = 0;

    float seconds() const { return float(frames) / kSampleRate; }
};

// Reads an Ogg Vorbis file. On failure returns false, and `error` says what is wrong.
bool decode_clip(std::span<const uint8_t> file, SoundClip& out, std::string& error);

}  // namespace ph
