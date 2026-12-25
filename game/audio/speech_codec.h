// Makes 20 milliseconds of somebody's voice small enough to send, and turns it back into sound. Opus does the work
// behind this header.
#pragma once
#include <memory>
#include <span>

#include "net/bits.h"

struct OpusEncoder;
struct OpusDecoder;

namespace ph {

constexpr int kSpeechFrame = 960;  // Samples: 20 ms.

class SpeechEncoder {
public:
    SpeechEncoder();
    ~SpeechEncoder();
    void begin();                  // Before each new stretch of speech.
    // One frame of samples from -1 to 1. Empty if it did not work.
    Bytes encode(const float* frame);

private:
    std::unique_ptr<OpusEncoder, void (*)(OpusEncoder*)> state_;
};

class SpeechDecoder {
public:
    SpeechDecoder();
    ~SpeechDecoder();
    void begin();
    // Each fills one frame. Anything may arrive from the network, and what makes no sense is silence.
    void decode(std::span<const uint8_t> sound, float* frame);
    // For a frame that was lost: from the little that the one after it says about it, or as a guess.
    void decode_lost(std::span<const uint8_t> next, float* frame);

private:
    std::unique_ptr<OpusDecoder, void (*)(OpusDecoder*)> state_;
};

}  // namespace ph
