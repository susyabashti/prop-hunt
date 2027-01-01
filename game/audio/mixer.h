// Adds up everything that is playing. The game tells it what to start, move and stop, and the
// platform's sound output asks it for samples from a thread of its own. The two never wait for each
// other: orders go through a queue, and render() takes no locks and no memory.
#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <memory>

#include "audio/clip.h"
#include "audio/room.h"
#include "audio/sound_bank.h"

namespace ph {

constexpr int kChunk = 64;    // Frames worked on at a time.
constexpr int kVoices = 64;   // Sounds at once.

// How a sound reaches the two ears right now. The game sends a new one each frame, and the mixer
// moves smoothly from one to the next.
struct Placement {
    float gain[2] = {1, 1};       // Left, right.
    float late[2] = {0, 0};       // Samples. The far ear hears it later.
    float bright[2] = {1, 1};     // How much treble reaches each ear, past the head: 0.1 behind it, 2 straight at it.
    float cutoff = 20000;         // Hz. Walls and distance take away what is above it.
    float shade = 1;              // Treble left after the outer ear: less for what is behind.
    float notch = 0;              // Hz. A gap in the treble that tells how high a sound is. 0 for none.
    float room = 0;               // How much of it the room answers.
};

struct Start {
    const SoundClip* clip = nullptr;
    Bus bus = Bus::kWorld;
    float gain = 1;
    float rate = 1;               // Speed, and so pitch.
    float from = 0;               // Seconds into the clip.
    uint64_t when = 0;            // The moment on the mixer's clock it begins, in frames. 0 for right away.
    float fade_in = 0;            // Seconds.
    float importance = 0;         // The least important makes way when all voices are taken.
    bool loop = false;
    bool placed = false;          // One spot in the world. Otherwise left and right go straight to the ears.
    Placement placement;
};

// Sound that is made while it plays, such as the voices of your team.
class LiveSound {
public:
    virtual ~LiveSound() = default;
    // Adds the next samples for both ears. On the sound output's thread, which must never wait.
    virtual void add(float* left, float* right, int frames) = 0;
};

class Mixer {
public:
    Mixer();

    // Before the output starts. It has to outlive the mixer.
    void set_live(LiveSound* live, Bus bus) { live_ = live, live_bus_ = bus; }

    // --- The game's side. All from one thread.
    uint32_t play(const Start& start);               // Something to call it by, or 0 if it was not worth a voice.
    bool playing(uint32_t voice) const;
    void place(uint32_t voice, const Placement& placement);
    void set_gain(uint32_t voice, float gain, float seconds);
    void set_rate(uint32_t voice, float rate);       // Glides there in a few hundredths of a second.
    void stop(uint32_t voice, float seconds = 0.02f);
    bool set_bus(Bus bus, float gain, float seconds = 0.05f);  // False if the mixer could not take it. Ask again later.
    // 0 to 1: everything but the interface sounds far away, as after a loud bang.
    void set_muffle(float amount);
    // The place the player is in. The old one rings out.
    void set_room(const RoomSound& sound);
    // Frames played so far. Music is timed with this and not with the picture, so it never loses the beat.
    uint64_t clock() const { return clock_.load(std::memory_order_acquire); }

    // --- The sound output's side: `frames` pairs of left and right, never above 1.
    void render(float* out, int frames);

private:
    struct Order {
        enum class What : uint8_t { kStart, kPlace, kGain, kRate, kStop, kBus, kMuffle, kRoom };
        What what = What::kStart;
        uint8_t slot = 0;
        uint32_t voice = 0;
        float value = 0, seconds = 0;
        const RoomSound* room = nullptr;
        Start start;
    };
    static constexpr uint32_t kOrders = 1024;
    bool send(const Order& order, bool must);

    struct Voice {
        uint32_t id = 0;
        const SoundClip* clip = nullptr;
        double at = 0;
        float rate = 1, rate_to = 1;
        uint64_t when = 0;
        bool loop = false, placed = false, ending = false, fresh = true;
        Bus bus = Bus::kWorld;
        float gain = 0, gain_to = 1, gain_step = 0;  // Per frame.
        Placement now, to;
        float low[2] = {}, shelf = 0;
        float notch_in[2] = {}, notch_out[2] = {};
        float ear_in[2] = {}, ear_out[2] = {};
        std::array<float, 128> recent{};             // For the later ear.
        uint32_t recent_at = 0;
    };
    void obey(const Order& order);
    void chunk();
    // Returns false when it has nothing more to play.
    bool add(Voice& v);
    int read(Voice& v, float* left, float* right);
    void limit();

    std::unique_ptr<Order[]> orders_;
    std::atomic<uint32_t> written_{0}, taken_{0};
    std::array<std::atomic<uint32_t>, kVoices> finished_{};
    std::atomic<uint64_t> clock_{0};

    // Only the game's side.
    struct Slot {
        uint32_t voice = 0;
        float importance = 0;
    };
    std::array<Slot, kVoices> slots_{};
    uint32_t serial_ = 0;

    // Only the output's side.
    LiveSound* live_ = nullptr;
    Bus live_bus_ = Bus::kTalk;
    uint64_t now_ = 0;
    std::array<Voice, kVoices> voices_;
    std::array<Voice, 8> leaving_;                   // Cut short, fading for a moment.
    int next_leaving_ = 0;
    struct Smooth {
        float now = 1, to = 1, share = 1;
    };
    std::array<Smooth, kBuses> buses_;
    Smooth muffle_{0, 0, 0.03f};
    Room rooms_[2];
    int room_ = 0;
    float in_room_[2] = {0, 0};                      // How much each room hears.
    bool room_set_ = false;
    float world_[2][kChunk], clear_[2][kChunk], room_in_[2][kChunk];
    float muffled_[2][2] = {};
    float held_[2][kChunk] = {};                     // One chunk behind, so the limiter sees peaks coming.
    float held_need_ = 1, limit_ = 1;
    float ready_[2 * kChunk] = {};
    int left_over_ = 0;
};

}  // namespace ph
