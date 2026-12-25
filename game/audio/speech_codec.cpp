#include "audio/speech_codec.h"

#include <opus.h>

#include <algorithm>

#include "audio/clip.h"
#include "net/protocol.h"

namespace ph {

SpeechEncoder::SpeechEncoder() : state_(opus_encoder_create(kSampleRate, 1, OPUS_APPLICATION_VOIP, nullptr), opus_encoder_destroy) {
    if (!state_) return;
    OpusEncoder* const e = state_.get();
    opus_encoder_ctl(e, OPUS_SET_BITRATE(24000));  // Clear speech, in about 60 bytes a frame.
    opus_encoder_ctl(e, OPUS_SET_SIGNAL(OPUS_SIGNAL_VOICE));
    opus_encoder_ctl(e, OPUS_SET_COMPLEXITY(5));
    // Each frame also says a little about the one before, in case that one is lost.
    opus_encoder_ctl(e, OPUS_SET_INBAND_FEC(1));
    opus_encoder_ctl(e, OPUS_SET_PACKET_LOSS_PERC(5));
}
SpeechEncoder::~SpeechEncoder() = default;

void SpeechEncoder::begin() {
    if (state_) opus_encoder_ctl(state_.get(), OPUS_RESET_STATE);
}

Bytes SpeechEncoder::encode(const float* frame) {
    Bytes out(kLargestTalk);
    const int size = state_ ? opus_encode_float(state_.get(), frame, kSpeechFrame, out.data(), opus_int32(out.size())) : 0;
    out.resize(size_t(std::max(size, 0)));
    return out;
}

SpeechDecoder::SpeechDecoder() : state_(opus_decoder_create(kSampleRate, 1, nullptr), opus_decoder_destroy) {}
SpeechDecoder::~SpeechDecoder() = default;

void SpeechDecoder::begin() {
    if (state_) opus_decoder_ctl(state_.get(), OPUS_RESET_STATE);
}

void SpeechDecoder::decode(std::span<const uint8_t> sound, float* frame) {
    // A frame of another length did not come from this game.
    const bool ours = state_ && !sound.empty() && opus_packet_get_nb_samples(sound.data(), opus_int32(sound.size()), kSampleRate) == kSpeechFrame;
    const int got = ours ? opus_decode_float(state_.get(), sound.data(), opus_int32(sound.size()), frame, kSpeechFrame, 0) : 0;
    std::fill(frame + std::clamp(got, 0, kSpeechFrame), frame + kSpeechFrame, 0.f);
}

void SpeechDecoder::decode_lost(std::span<const uint8_t> next, float* frame) {
    const bool ours = !next.empty() && opus_packet_get_nb_samples(next.data(), opus_int32(next.size()), kSampleRate) == kSpeechFrame;
    const int got = state_ ? opus_decode_float(state_.get(), ours ? next.data() : nullptr, ours ? opus_int32(next.size()) : 0, frame, kSpeechFrame, ours ? 1 : 0) : 0;
    std::fill(frame + std::clamp(got, 0, kSpeechFrame), frame + kSpeechFrame, 0.f);
}

}  // namespace ph
