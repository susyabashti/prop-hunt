// How a place answers a sound: a few distinct echoes, then a tail that dies away.
#pragma once
#include <string_view>
#include <vector>

namespace ph {

struct RoomSound {
    const char* name;            // What a zone in map.json asks for.
    const char* bed;             // The quiet sound that is always there.
    float level;                 // Of the whole answer.
    float decay;                 // Seconds until the tail is 60 dB down.
    float size;                  // 1 is a large room. Spreads out the tail's own echoes.
    float dull;                  // Hz. The tail loses what is above this as it goes round.
    float thin;                  // Hz. The answer has little below this.
    float tail;                  // Level of the tail next to the echoes.
    struct Echo {
        float after = 0;         // Milliseconds. 0 for none.
        float level = 0;
        float side = 0;          // -1 left to 1 right.
    } echoes[6];
};

// Never null: an unknown name gives the open plaza.
const RoomSound& room_sound(std::string_view name);

class Room {
public:
    Room();
    // Forgets what was ringing and becomes another place.
    void become(const RoomSound& sound);
    // Adds the answer to `in` to both sides. `frames` is at most kChunk.
    void add(const float* in, float* left, float* right, int frames);
    bool silent() const { return quiet_for_ > 24000; }

private:
    static constexpr int kLines = 8;
    struct Line {
        std::vector<float> samples;
        int length = 1, at = 0;
        float back = 0, dull = 0;
    } lines_[kLines];
    std::vector<float> early_;
    int early_at_ = 0;
    struct Tap {
        int after = 0;
        float left = 0, right = 0;
    } taps_[6];
    float keep_ = 0, thin_ = 0, level_ = 0, tail_ = 0;
    float low_ = 0;
    int quiet_for_ = 1 << 20;
};

}  // namespace ph
