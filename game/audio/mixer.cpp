#include "audio/mixer.h"

#include <algorithm>
#include <cmath>

namespace ph {
namespace {

constexpr float kPi_ = 3.14159265f;
constexpr float kCeiling = 0.89f;                    // 1 dB below full, for what a converter adds between samples.
constexpr float kFollow = 0.12f;                     // Share of the way to a new placement per chunk: about 10 ms.
constexpr float kHeadCorner = 3920.f / (2 * kPi_);   // Hz. Where a head begins to cast a shadow: the speed of sound over its radius.

float one_pole(float hz) { return 1 - std::exp(-2 * kPi_ * std::min(hz, 23000.f) / kSampleRate); }

// Between four samples, smooth in level and slope.
inline float curve(float a, float b, float c, float d, float t) {
    const float m = 0.5f * (c - a), n = 0.5f * (d - b);
    const float t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * b + (t3 - 2 * t2 + t) * m + (3 * t2 - 2 * t3) * c + (t3 - t2) * n;
}

bool stays_clear(Bus bus) { return bus == Bus::kInterface; }

}  // namespace

Mixer::Mixer() : orders_(new Order[kOrders]) {
    rooms_[0].become(room_sound("plaza"));
    rooms_[1].become(room_sound("plaza"));
    in_room_[0] = 1;
}

// ------------------------------------------------------------ The game's side

bool Mixer::send(const Order& order, bool must) {
    const uint32_t at = written_.load(std::memory_order_relaxed), used = at - taken_.load(std::memory_order_acquire);
    // Room is kept for starts and stops. A placement that is dropped comes again next frame.
    if (used >= (must ? kOrders : kOrders - 256)) return false;
    orders_[at % kOrders] = order;
    written_.store(at + 1, std::memory_order_release);
    return true;
}

bool Mixer::playing(uint32_t voice) const {
    if (!voice) return false;
    const size_t slot = voice % kVoices;
    return slots_[slot].voice == voice && finished_[slot].load(std::memory_order_acquire) != voice;
}

uint32_t Mixer::play(const Start& start) {
    if (!start.clip || start.clip->frames <= 0) return 0;
    int best = -1;
    for (int i = 0; i < kVoices; ++i) {
        const Slot& s = slots_[size_t(i)];
        if (!s.voice || !playing(s.voice)) {
            best = i;
            break;
        }
        if (s.importance < start.importance && (best < 0 || s.importance < slots_[size_t(best)].importance)) best = i;
    }
    if (best < 0) return 0;
    Order o;
    o.what = Order::What::kStart;
    o.slot = uint8_t(best);
    serial_ = (serial_ + 1) & 0x3FFFFFF;
    if (!serial_) serial_ = 1;
    o.voice = serial_ * kVoices + uint32_t(best);
    o.start = start;
    if (!send(o, true)) return 0;
    slots_[size_t(best)] = {o.voice, start.importance};
    return o.voice;
}

void Mixer::place(uint32_t voice, const Placement& placement) {
    if (!playing(voice)) return;
    Order o;
    o.what = Order::What::kPlace;
    o.slot = uint8_t(voice % kVoices);
    o.voice = voice;
    o.start.placement = placement;
    send(o, false);
}

void Mixer::set_gain(uint32_t voice, float gain, float seconds) {
    if (!playing(voice)) return;
    Order o;
    o.what = Order::What::kGain;
    o.slot = uint8_t(voice % kVoices);
    o.voice = voice;
    o.value = gain;
    o.seconds = seconds;
    send(o, true);
}

void Mixer::set_rate(uint32_t voice, float rate) {
    if (!playing(voice)) return;
    Order o;
    o.what = Order::What::kRate;
    o.slot = uint8_t(voice % kVoices);
    o.voice = voice;
    o.value = rate;
    send(o, false);
}

void Mixer::stop(uint32_t voice, float seconds) {
    if (!playing(voice)) return;
    Order o;
    o.what = Order::What::kStop;
    o.slot = uint8_t(voice % kVoices);
    o.voice = voice;
    o.seconds = seconds;
    send(o, true);
}

bool Mixer::set_bus(Bus bus, float gain, float seconds) {
    Order o;
    o.what = Order::What::kBus;
    o.slot = uint8_t(bus);
    o.value = gain;
    o.seconds = seconds;
    return send(o, true);
}

void Mixer::set_muffle(float amount) {
    Order o;
    o.what = Order::What::kMuffle;
    o.value = amount;
    send(o, true);
}

void Mixer::set_room(const RoomSound& sound) {
    Order o;
    o.what = Order::What::kRoom;
    o.room = &sound;
    send(o, true);
}

// ------------------------------------------------------------ The output's side

void Mixer::obey(const Order& o) {
    Voice& v = voices_[o.slot % kVoices];
    switch (o.what) {
        case Order::What::kStart: {
            if (v.id && v.when <= now_) {
                Voice& out = leaving_[size_t(next_leaving_)];
                next_leaving_ = (next_leaving_ + 1) % int(leaving_.size());
                out = v;
                out.gain_to = 0;
                out.gain_step = -1.f / (0.006f * kSampleRate);
                out.ending = true;
            }
            const Start& s = o.start;
            v = {};
            v.id = o.voice;
            v.clip = s.clip;
            v.at = double(s.from) * kSampleRate;
            if (s.loop) v.at = std::fmod(v.at, double(s.clip->frames));
            v.rate = v.rate_to = std::clamp(s.rate, 0.1f, 4.f);
            v.when = s.when;
            v.loop = s.loop;
            v.placed = s.placed;
            v.bus = s.bus;
            v.gain_to = s.gain;
            v.gain = s.fade_in > 0 ? 0 : s.gain;
            v.gain_step = s.fade_in > 0 ? s.gain / (s.fade_in * kSampleRate) : 0;
            v.now = v.to = s.placement;
            return;
        }
        case Order::What::kPlace:
            if (v.id == o.voice) v.to = o.start.placement;
            return;
        case Order::What::kRate:
            if (v.id == o.voice) v.rate_to = std::clamp(o.value, 0.1f, 4.f);
            return;
        case Order::What::kGain:
        case Order::What::kStop: {
            if (v.id != o.voice || v.ending) return;
            const bool end = o.what == Order::What::kStop;
            v.ending = end;
            v.gain_to = end ? 0 : o.value;
            v.gain_step = (v.gain_to - v.gain) / std::max(o.seconds * kSampleRate, 32.f);
            if (end && v.when > now_) v.when = 0, v.gain = 0;
            return;
        }
        case Order::What::kBus:
            buses_[o.slot % kBuses].to = o.value;
            buses_[o.slot % kBuses].share = 1 - std::exp(-float(kChunk) / kSampleRate / std::max(o.seconds * 0.4f, 0.001f));
            return;
        case Order::What::kMuffle:
            muffle_.to = o.value;
            return;
        case Order::What::kRoom:
            if (room_set_) room_ ^= 1;
            rooms_[room_].become(*o.room);
            if (!room_set_) in_room_[room_] = 1;
            room_set_ = true;
            return;
    }
}

// The next chunk of the clip at the voice's own speed. Returns how many frames it still had.
int Mixer::read(Voice& v, float* left, float* right) {
    const SoundClip& c = *v.clip;
    const int frames = c.frames, channels = c.channels;
    const int16_t* s = c.samples.data();
    constexpr float kScale = 1.f / 32768;
    v.rate += (v.rate_to - v.rate) * 0.1f;
    int n = 0;
    for (; n < kChunk; ++n) {
        if (v.at >= frames) {
            if (!v.loop) break;
            v.at -= frames;
        }
        const int i = int(v.at);
        const float t = float(v.at - i);
        const auto sample = [&](int k, int channel) -> float {
            if (k < 0) k = v.loop ? k + frames : 0;
            if (k >= frames) {
                if (!v.loop) return 0;
                k -= frames;
            }
            return s[size_t(k * channels + channel)];
        };
        if (t == 0) left[n] = sample(i, 0) * kScale;
        else left[n] = curve(sample(i - 1, 0), sample(i, 0), sample(i + 1, 0), sample(i + 2, 0), t) * kScale;
        if (channels == 1) right[n] = left[n];
        else if (t == 0) right[n] = sample(i, 1) * kScale;
        else right[n] = curve(sample(i - 1, 1), sample(i, 1), sample(i + 1, 1), sample(i + 2, 1), t) * kScale;
        v.at += double(v.rate);
    }
    for (int k = n; k < kChunk; ++k) left[k] = right[k] = 0;
    return n;
}

bool Mixer::add(Voice& v) {
    if (v.when >= now_ + kChunk) return true;        // Begins with the chunk it falls in, at most 1.3 ms early.
    float left[kChunk], right[kChunk];
    const int got = read(v, left, right);
    const bool over = got < kChunk && !v.loop;

    float gain[kChunk];
    for (int n = 0; n < kChunk; ++n) {
        if (v.gain_step != 0) {
            v.gain += v.gain_step;
            if ((v.gain_step > 0) == (v.gain >= v.gain_to)) v.gain = v.gain_to, v.gain_step = 0;
        }
        gain[n] = v.gain;
    }
    const float bus = buses_[size_t(v.bus)].now;
    float(*out)[kChunk] = stays_clear(v.bus) ? clear_ : world_;

    if (!v.placed) {
        const float room = v.now.room * bus * 0.5f;
        for (int n = 0; n < kChunk; ++n) {
            const float l = left[n] * gain[n], r = right[n] * gain[n];
            out[0][n] += l * v.now.gain[0] * bus;
            out[1][n] += r * v.now.gain[1] * bus;
            for (int k = 0; k < 2; ++k) room_in_[k][n] += (l + r) * room * in_room_[k];
        }
        return !over && !(v.ending && v.gain == 0);
    }

    // Everything about the way to the ears moves in a straight line across the chunk.
    const Placement was = v.now;
    Placement& now = v.now;
    if (!v.fresh) {
        const auto follow = [](float& a, float b) { a += (b - a) * kFollow; };
        for (int e = 0; e < 2; ++e) follow(now.gain[e], v.to.gain[e]), follow(now.late[e], v.to.late[e]), follow(now.bright[e], v.to.bright[e]);
        follow(now.cutoff, v.to.cutoff), follow(now.shade, v.to.shade), follow(now.room, v.to.room);
        if (now.notch > 0 && v.to.notch > 0) follow(now.notch, v.to.notch);
        else now.notch = v.to.notch;
    }
    v.fresh = false;

    const float low = one_pole(now.cutoff), shelf = one_pole(4200);
    // The notch: a narrow band taken out, about 12 dB deep.
    float a1 = 0, a2 = 0, b0 = 1, b1 = 0, b2 = 0;
    if (now.notch > 0) {
        const float w = 2 * kPi_ * now.notch / kSampleRate, side = std::sin(w) / (2 * 2.5f), depth = 0.5f, c = std::cos(w);
        const float scale = 1 / (1 + side / depth);
        b0 = (1 + side * depth) * scale, b1 = -2 * c * scale, b2 = (1 - side * depth) * scale;
        a1 = -2 * c * scale, a2 = (1 - side / depth) * scale;
    }
    for (int n = 0; n < kChunk; ++n) {
        float x = 0.5f * (left[n] + right[n]) * gain[n];
        v.low[0] += (x - v.low[0]) * low;
        v.low[1] += (v.low[0] - v.low[1]) * low;
        x = now.cutoff > 19000 ? x : v.low[1];
        const float t = float(n) / kChunk, room = (was.room + (now.room - was.room) * t) * bus;
        for (int k = 0; k < 2; ++k) room_in_[k][n] += x * room * in_room_[k];
        v.shelf += (x - v.shelf) * shelf;
        x = v.shelf + (x - v.shelf) * now.shade;
        if (now.notch > 0) {
            const float y = b0 * x + b1 * v.notch_in[0] + b2 * v.notch_in[1] - a1 * v.notch_out[0] - a2 * v.notch_out[1];
            v.notch_in[1] = v.notch_in[0], v.notch_in[0] = x;
            v.notch_out[1] = v.notch_out[0], v.notch_out[0] = y;
            x = y;
        }
        left[n] = x + 1e-18f;                        // Too small to hear. Keeps the filters from crawling to a stop.
    }
    // Each ear: later when it is further away, and duller when the head is between.
    const float k = std::tan(kPi_ * kHeadCorner / kSampleRate), under = 1 / (1 + k);
    const float back = (k - 1) * under;
    const uint32_t start = v.recent_at;
    for (int n = 0; n < kChunk; ++n) v.recent[(start + uint32_t(n)) % 128] = left[n];
    for (int e = 0; e < 2; ++e) {
        const float g = was.gain[e] * bus, g_to = now.gain[e] * bus, late = was.late[e], late_to = now.late[e];
        const float h0 = (k + now.bright[e]) * under, h1 = (k - now.bright[e]) * under;
        float in = v.ear_in[e], y = v.ear_out[e];
        for (int n = 0; n < kChunk; ++n) {
            const float t = float(n) / kChunk, ago = late + (late_to - late) * t + 1;
            const int whole = int(ago);
            const auto past = [&](int d) { return v.recent[(start + uint32_t(n) + 128 - uint32_t(d)) % 128]; };
            const float x = curve(past(whole - 1), past(whole), past(whole + 1), past(whole + 2), ago - float(whole));
            y = h0 * x + h1 * in - back * y;
            in = x;
            out[e][n] += y * (g + (g_to - g) * t);
        }
        v.ear_in[e] = in, v.ear_out[e] = y;
    }
    v.recent_at = start + kChunk;
    return !over && !(v.ending && v.gain == 0);
}

void Mixer::chunk() {
    const uint32_t written = written_.load(std::memory_order_acquire);
    uint32_t at = taken_.load(std::memory_order_relaxed);
    for (; at != written; ++at) obey(orders_[at % kOrders]);
    taken_.store(at, std::memory_order_release);

    for (int e = 0; e < 2; ++e) {
        std::fill_n(world_[e], kChunk, 0.f);
        std::fill_n(clear_[e], kChunk, 0.f);
        std::fill_n(room_in_[e], kChunk, 0.f);
    }
    for (Smooth& b : buses_) b.now += (b.to - b.now) * b.share;
    for (int k = 0; k < 2; ++k) in_room_[k] += ((k == room_ ? 1.f : 0.f) - in_room_[k]) * 0.01f;

    for (size_t i = 0; i < voices_.size(); ++i) {
        Voice& v = voices_[i];
        if (!v.id || add(v)) continue;
        finished_[i].store(v.id, std::memory_order_release);
        v.id = 0;
    }
    for (Voice& v : leaving_)
        if (v.id && !add(v)) v.id = 0;
    for (int k = 0; k < 2; ++k) rooms_[k].add(room_in_[k], world_[0], world_[1], kChunk);

    // Ears after a bang: everything is quieter and has lost its treble.
    muffle_.now += (muffle_.to - muffle_.now) * muffle_.share;
    if (muffle_.now > 0.002f || muffle_.to > 0) {
        const float m = muffle_.now, low = one_pole(20000 * std::pow(0.022f, std::sqrt(m))), gain = std::pow(10.f, -9 * m / 20);
        for (int e = 0; e < 2; ++e)
            for (int n = 0; n < kChunk; ++n) {
                muffled_[e][0] += (world_[e][n] - muffled_[e][0]) * low;
                muffled_[e][1] += (muffled_[e][0] - muffled_[e][1]) * low;
                world_[e][n] = muffled_[e][1] * gain;
            }
    } else {
        for (int e = 0; e < 2; ++e) muffled_[e][0] = muffled_[e][1] = world_[e][kChunk - 1];
    }
    // Voices come from a headset and not from the place, so no wall and no bang takes anything from them.
    if (live_) {
        float voice[2][kChunk] = {};
        live_->add(voice[0], voice[1], kChunk);
        const float level = buses_[size_t(live_bus_)].now;
        for (int e = 0; e < 2; ++e)
            for (int n = 0; n < kChunk; ++n) clear_[e][n] += voice[e][n] * level;
    }
    limit();
    left_over_ = kChunk;
    now_ += kChunk;
    clock_.store(now_, std::memory_order_release);
}

// Plays the chunk before this one, turned down just enough for its peaks and for those that follow.
void Mixer::limit() {
    float peak = 0;
    for (int e = 0; e < 2; ++e)
        for (int n = 0; n < kChunk; ++n) {
            world_[e][n] += clear_[e][n];
            peak = std::max(peak, std::fabs(world_[e][n]));
        }
    const float need = peak > kCeiling ? kCeiling / peak : 1;
    const float to = std::min({need, held_need_, limit_ + (1 - limit_) * 0.012f});  // Recovers over about a tenth of a second.
    for (int n = 0; n < kChunk; ++n) {
        const float g = limit_ + (to - limit_) * float(n + 1) / kChunk;
        for (int e = 0; e < 2; ++e) {
            ready_[2 * n + e] = std::clamp(held_[e][n] * g, -kCeiling, kCeiling);
            held_[e][n] = world_[e][n];
        }
    }
    limit_ = to;
    held_need_ = need;
}

void Mixer::render(float* out, int frames) {
    while (frames > 0) {
        if (!left_over_) chunk();
        const int n = std::min(frames, left_over_);
        const float* from = ready_ + 2 * (kChunk - left_over_);
        std::copy(from, from + 2 * n, out);
        out += 2 * n;
        frames -= n;
        left_over_ -= n;
    }
}

}  // namespace ph
