// Listens to the sound engine without ears: levels, sides, walls, echoes and beats, all in memory.
// Run with: ctest --test-dir build
#include <algorithm>
#include <atomic>
#include <chrono>
#include <filesystem>
#include <thread>

#include "audio/breathing.h"
#include "audio/game_audio.h"
#include "check.h"
#include "play/session.h"

using namespace ph;

namespace {

using Sound2 = std::vector<float>;  // Left and right take turns.

SoundClip tone(float hz, float seconds, float level = 0.5f, int channels = 1) {
    SoundClip c;
    c.channels = channels;
    c.frames = int(seconds * kSampleRate);
    for (int i = 0; i < c.frames; ++i)
        for (int k = 0; k < channels; ++k) c.samples.push_back(int16_t(32767 * level * ph::sin(2 * kPi * hz * float(i) / kSampleRate)));
    return c;
}

// Noise with the balance of most real sounds: less and less towards the treble.
SoundClip hiss(float seconds, float level = 0.6f) {
    SoundClip c;
    c.frames = int(seconds * kSampleRate);
    uint32_t r = 1;
    float soft = 0;
    for (int i = 0; i < c.frames; ++i) {
        r = r * 1664525u + 1013904223u;
        soft += (float(int32_t(r) / 65536) - soft) * 0.15f;
        c.samples.push_back(int16_t(clamp(level * 2 * soft, -32000, 32000)));
    }
    return c;
}

SoundClip click(float seconds) {
    SoundClip c;
    c.frames = int(seconds * kSampleRate);
    c.samples.assign(size_t(c.frames), 0);
    c.samples[0] = 30000;
    return c;
}

Sound2 render(Mixer& m, float seconds, int at_once = 480) {
    Sound2 out(size_t(seconds * kSampleRate) * 2);
    for (size_t i = 0; i < out.size(); i += size_t(at_once) * 2) m.render(out.data() + i, std::min(at_once, int(out.size() - i) / 2));
    return out;
}

float level(const Sound2& s, int side, float from = 0, float to = 1e9f) {
    const size_t a = size_t(from * kSampleRate), b = std::min(size_t(double(to) * kSampleRate), s.size() / 2);
    double sum = 0;
    for (size_t i = a; i < b; ++i) sum += double(s[2 * i + size_t(side)]) * double(s[2 * i + size_t(side)]);
    return 10 * std::log10(float(sum / double(b - a)) + 1e-12f);
}
float both(const Sound2& s, float from = 0, float to = 1e9f) { return max(level(s, 0, from, to), level(s, 1, from, to)); }
float peak(const Sound2& s) {
    float p = 0;
    for (float x : s) p = max(p, abs(x));
    return p;
}
bool sane(const Sound2& s) {
    for (float x : s)
        if (!std::isfinite(x)) return false;
    return true;
}
// How much of it is above 4 kHz, next to all of it.
float treble(const Sound2& s, int side) {
    double high = 0, all = 0;
    float low[2] = {};
    for (size_t i = 0; i < s.size() / 2; ++i) {
        const float x = s[2 * i + size_t(side)];
        low[0] += (x - low[0]) * 0.41f, low[1] += (x - low[0] - low[1]) * 0.41f;
        const double h = double(x - low[0] - low[1]);
        high += h * h, all += double(x) * double(x);
    }
    return 10 * std::log10(float(high / (all + 1e-12)) + 1e-12f);
}
// By how many samples the left ear is behind the right.
int left_behind(const Sound2& s) {
    double best = -1;
    int lag = 0;
    for (int d = -50; d <= 50; ++d) {
        double sum = 0;
        for (int i = 2000; i < 12000; ++i) sum += double(s[size_t(2 * (i + d))]) * double(s[size_t(2 * i + 1)]);
        if (sum > best) best = sum, lag = d;
    }
    return lag;
}

Sound2 hear_at(const SoundClip& clip, float3 at, float blocked = 0, bool speakers = false) {
    Mixer m;
    Start s;
    s.clip = &clip;
    s.placed = true;
    s.placement = hear({{}, 0, 0, true, speakers}, at, {2, 60}, blocked);
    s.placement.room = 0;
    m.play(s);
    return render(m, clip.seconds());
}

// How often it crosses the middle in a second, which rises with the pitch.
float crossings(const Sound2& s) {
    int n = 0;
    for (size_t i = 2; i < s.size(); i += 2) n += (s[i] > 0) != (s[i - 2] > 0);
    return float(n) * kSampleRate / float(s.size() / 2);
}

// ------------------------------------------------------------ The mixer

void test_mixer() {
    const SoundClip a = tone(440, 1, 0.25f);
    {
        // A sound that goes straight through comes out as it went in.
        Mixer m;
        Start s;
        s.clip = &a;
        const uint32_t v = m.play(s);
        const Sound2 out = render(m, 1.2f);
        float worst = 0;
        for (int i = 0; i < a.frames; ++i) worst = max(worst, abs(out[size_t(2 * (i + kChunk))] - float(a.samples[size_t(i)]) / 32768));
        CHECK(worst < 1e-4f, "off by %.6f", double(worst));
        CHECK(!m.playing(v), "it should have ended");
        CHECK(peak(render(m, 0.1f)) < 1e-6f, "silence is not silent");
    }
    {
        // Pieces of any size give the same sound.
        Sound2 one, other;
        for (int at_once : {512, 37}) {
            Mixer m;
            Start s;
            s.clip = &a, s.rate = 1.05f;
            m.play(s);
            (at_once == 512 ? one : other) = render(m, 0.5f, at_once);
        }
        CHECK(one == other, "the size of the blocks changes the sound");
    }
    {
        // However loud it gets, it never goes over.
        const SoundClip loud = tone(90, 1, 0.99f), noise = hiss(1, 0.99f);
        Mixer m;
        Start s;
        for (int i = 0; i < 30; ++i) s.clip = i & 1 ? &loud : &noise, m.play(s);
        const Sound2 out = render(m, 1);
        CHECK(peak(out) <= 0.891f && peak(out) > 0.6f && sane(out), "the peak is %.3f", double(peak(out)));
        render(m, 0.01f);
        CHECK(level(render(m, 0.2f), 0) < -100, "something still plays");
    }
    {
        // A loop has no seam.
        const SoundClip loop = tone(500, 0.5f, 0.25f);  // Exactly 250 waves.
        Mixer m;
        Start s;
        s.clip = &loop, s.loop = true;
        const uint32_t v = m.play(s);
        const Sound2 out = render(m, 2.2f);
        float jump = 0;
        for (size_t i = 2 * kChunk + 2; i < out.size() / 2; ++i) jump = max(jump, abs(out[2 * i] - out[2 * i - 2]));
        CHECK(jump < 0.25f * 2 * kPi * 500 / kSampleRate * 1.05f, "a step of %.4f", double(jump));
        CHECK(m.playing(v), "a loop should go on");
        m.stop(v, 0.1f);
        const Sound2 end = render(m, 0.3f);
        CHECK(!m.playing(v) && level(end, 0, 0.2f) < -100, "it did not stop");
    }
    {
        // The most important sounds win when all places are taken.
        Mixer m;
        const SoundClip c = tone(300, 2, 0.01f);
        Start s;
        s.clip = &c, s.importance = 3;
        std::vector<uint32_t> low;
        for (int i = 0; i < kVoices; ++i) low.push_back(m.play(s));
        s.importance = 1;
        CHECK(!m.play(s), "a lesser sound pushed in");
        s.importance = 9;
        const uint32_t v = m.play(s);
        CHECK(v && m.playing(v), "the important sound was turned away");
        const int left = int(std::count_if(low.begin(), low.end(), [&](uint32_t l) { return m.playing(l); }));
        CHECK(left == kVoices - 1, "%d are left", left);
        render(m, 0.1f);
        CHECK(m.playing(v), "it was lost");
    }
    {
        // Begins when it is told to.
        Mixer m;
        const SoundClip c = click(0.1f);
        Start s;
        s.clip = &c, s.when = 24000;
        m.play(s);
        const Sound2 out = render(m, 1);
        const size_t at = size_t(std::max_element(out.begin(), out.end()) - out.begin()) / 2;
        CHECK(at == 24000 + kChunk, "it came at %zu", at);
    }
    {
        // After a bang everything but the interface is dull and quiet.
        const SoundClip c = hiss(1);
        for (Bus bus : {Bus::kWorld, Bus::kInterface}) {
            Mixer m;
            m.set_muffle(1);
            render(m, 0.3f);
            Start s;
            s.clip = &c, s.bus = bus;
            m.play(s);
            const float l = level(render(m, 1), 0);
            CHECK(bus == Bus::kInterface ? l > -17 : l < -28, "bus %d is at %.1f dB", int(bus), double(l));
        }
    }
    {
        // More orders than fit are dropped, not mixed up.
        Mixer m;
        const SoundClip c = tone(300, 0.05f, 0.1f);
        Start s;
        s.clip = &c;
        for (int i = 0; i < 5000; ++i) m.play(s);
        CHECK(sane(render(m, 0.5f)) && peak(render(m, 0.2f)) < 1e-4f, "the queue broke");
    }
}

// The way it really runs: the game on one thread, the system's sound on another.
void test_threads() {
    const SoundClip c = tone(300, 0.03f, 0.1f);
    Mixer m;
    std::atomic<bool> stop{false};
    std::atomic<int> broken{0};
    std::thread output([&] {
        std::vector<float> out(512);
        while (!stop) {
            m.render(out.data(), 256);
            for (float x : out) broken += !std::isfinite(x) || abs(x) > 0.9f;
        }
    });
    int ended = 0;
    std::vector<uint32_t> mine;
    for (int i = 0; i < 20000; ++i) {
        Start s;
        s.clip = &c, s.placed = i & 1;
        if (const uint32_t v = m.play(s)) mine.push_back(v);
        if (mine.size() > 40) ended += !m.playing(mine[mine.size() - 40]);
        if (!mine.empty()) m.place(mine.back(), {}), m.set_gain(mine[mine.size() / 2], 0.5f, 0.01f);
        if (i % 7 == 0 && !mine.empty()) m.stop(mine.back());
        if (i % 500 == 0) m.set_room(room_sound(i % 1000 ? "stone" : "attic"));
        if (i % 50 == 0) std::this_thread::sleep_for(std::chrono::microseconds(200));
    }
    stop = true;
    output.join();
    CHECK(!broken && ended > 0 && m.clock() > 0, "%d samples broken, %d sounds ended", broken.load(), ended);
}

// ------------------------------------------------------------ Where sounds come from

void test_directions() {
    const SoundClip c = hiss(0.4f);
    const Sound2 right = hear_at(c, {5, 0, 0}), left = hear_at(c, {-5, 0, 0}), ahead = hear_at(c, {0, 0, -5}), behind = hear_at(c, {0, 0, 5}), above = hear_at(c, {0, 5, -0.5f});
    CHECK(level(right, 1) > level(right, 0) + 6 && level(left, 0) > level(left, 1) + 6, "sides: %.1f %.1f", double(level(right, 1) - level(right, 0)), double(level(left, 0) - level(left, 1)));
    CHECK(left_behind(right) > 25 && left_behind(right) < 36 && left_behind(left) < -25, "the far ear is %d samples late", left_behind(right));
    CHECK(abs(level(ahead, 0) - level(ahead, 1)) < 0.2f && abs(left_behind(ahead)) <= 1, "ahead is not in the middle");
    CHECK(treble(right, 1) > treble(right, 0) + 3, "the head casts no shadow");
    CHECK(treble(ahead, 0) > treble(behind, 0) + 1, "ahead and behind sound the same: %.1f %.1f", double(treble(ahead, 0)), double(treble(behind, 0)));
    CHECK(abs(treble(ahead, 0) - treble(above, 0)) > 0.1f, "above sounds like ahead");
    // All the way around, no direction is much louder than another.
    float lo = 100, hi = -100;
    for (int i = 0; i < 16; ++i) {
        const float a = kPi / 8 * float(i);
        const Sound2 s = hear_at(c, {5 * ph::cos(a), 0, 5 * ph::sin(a)});
        const float l = 10 * std::log10((pow(10.f, level(s, 0) / 10) + pow(10.f, level(s, 1) / 10)) / 2);
        lo = min(lo, l), hi = max(hi, l);
    }
    CHECK(hi - lo < 4.5f, "turning around changes the loudness by %.1f dB", double(hi - lo));

    // Turning the head turns the world the other way. Yaw grows to the left.
    const Placement turned = hear({{}, kPi / 2, 0, true, false}, {0, 0, -5}, {2, 60}, 0);
    CHECK(turned.gain[1] > turned.gain[0], "looking left, what was ahead is on the right");

    // Quieter and duller with distance, and nothing at the end of its reach.
    float last = 100;
    for (float d : {1.f, 2.f, 4.f, 8.f, 16.f, 32.f, 55.f}) {
        const float l = level(hear_at(c, {0, 0, -d}), 0);
        CHECK(d <= 2 ? l <= last + 0.1f : l < last - 3, "at %.0f m it is %.1f dB after %.1f", double(d), double(l), double(last));
        last = l;
    }
    CHECK(level(hear_at(c, {0, 0, -60}), 0) < -90, "it is heard beyond its reach");
    CHECK(treble(hear_at(c, {0, 0, -4}), 0) > treble(hear_at(c, {0, 0, -40}), 0) + 1, "distance should take the treble");

    // A wall takes level and treble.
    const Sound2 open = hear_at(c, {0, 0, -5}), walled = hear_at(c, {0, 0, -5}, 1);
    CHECK(level(open, 0) - level(walled, 0) > 12 && treble(open, 0) > treble(walled, 0) + 10, "a wall takes %.1f dB, treble %.1f", double(level(open, 0) - level(walled, 0)), double(treble(open, 0) - treble(walled, 0)));

    const Sound2 speaker = hear_at(c, {5, 0, 0}, 0, true);
    CHECK(level(speaker, 1) > level(speaker, 0) + 6 && abs(left_behind(speaker)) <= 1, "loudspeakers should only differ in level");

    // A sound that flies past makes no clicks.
    const SoundClip low = tone(200, 1.5f, 0.4f);
    Mixer m;
    Start s;
    s.clip = &low, s.placed = true;
    const Ears ears{{}, 0, 0};
    s.placement = hear(ears, {-6, 0, -1}, {2, 60}, 0);
    s.placement.room = 0;
    const uint32_t v = m.play(s);
    Sound2 all;
    for (int f = 0; f < 80; ++f) {
        Placement p = hear(ears, {-6 + 0.15f * float(f), 0, -1}, {2, 60}, 0);
        p.room = 0;
        m.place(v, p);
        const Sound2 part = render(m, 1.f / 60);
        all.insert(all.end(), part.begin(), part.end());
    }
    float jump = 0;
    for (size_t i = 200; i < all.size() / 2; ++i)
        for (size_t e = 0; e < 2; ++e) jump = max(jump, abs(all[2 * i + e] - 2 * all[2 * i - 2 + e] + all[2 * i - 4 + e]));
    CHECK(jump < 0.004f, "a click of %.4f", double(jump));
}

void test_walls() {
    // Two rooms with a wall 40 cm thick between them, and a doorway at one end.
    std::vector<StaticSolid> map(3);
    map[0].shape.size = {20, 0.5f, 20}, map[0].pose.position = {0, -0.5f, 0}, map[0].material = Material::kWood;
    map[1].shape.size = {0.4f, 4, 12}, map[1].pose.position = {0, 0, -2};
    map[2].shape.size = {20, 0.5f, 20}, map[2].pose.position = {0, 4, 0};
    Solids solids(map, match_shapes());
    const float3 ear{-3, 1.6f, -4};
    const float same_room = blocked_between(solids, ear, {-6, 1.6f, -2}), through = blocked_between(solids, ear, {5, 1.6f, -4}), upstairs = blocked_between(solids, ear, {-3, 6, -4});
    CHECK(same_room == 0, "nothing is in the way, yet %.2f", double(same_room));
    CHECK(through > 0.7f && upstairs > 0.7f, "through the wall %.2f, through the ceiling %.2f", double(through), double(upstairs));
    // Walking towards the doorway, the sound behind the wall opens up bit by bit.
    float last = blocked_between(solids, {-3, 1.6f, -4}, {4, 1.6f, 5}), most = 0;
    for (float z = -4; z <= 8; z += 0.05f) {
        const float b = blocked_between(solids, {-3, 1.6f, z}, {4, 1.6f, 5});
        most = max(most, abs(b - last));
        last = b;
    }
    CHECK(last < 0.1f && most < 0.4f, "ends at %.2f, with a step of %.2f", double(last), double(most));

    // A loose barrel in between must not be heard. Its sound would tell where it stands.
    solids.bodies().push_back({1, 0, {{-4.5f, 0.02f, -3}, {}}, false});
    CHECK(blocked_between(solids, ear, {-6, 1.6f, -2}) == same_room, "an object is in the way");
    CHECK(ground_under(solids, {3, 0, 3}) == Material::kWood, "the floor is wood");
}

// ------------------------------------------------------------ Rooms

float tail_after(const char* name, float from, float to) {
    const SoundClip c = click(0.05f);
    Mixer m;
    m.set_room(room_sound(name));
    Start s;
    s.clip = &c, s.placed = true;
    s.placement.gain[0] = s.placement.gain[1] = 0;
    s.placement.room = 1;
    m.play(s);
    return both(render(m, to), from, to);
}

void test_rooms() {
    // The square throws one short answer back. The stone cellar rings longest, the tavern is close and short.
    CHECK(tail_after("plaza", 0.05f, 0.18f) > tail_after("plaza", 0.0f, 0.05f) + 6, "the plaza should answer late");
    CHECK(tail_after("interior", 0.0f, 0.05f) > tail_after("plaza", 0.0f, 0.05f) + 10, "the tavern should answer at once");
    const float stone = tail_after("stone", 0.5f, 0.7f);
    for (const char* other : {"plaza", "interior", "attic", "harbor"}) CHECK(stone > tail_after(other, 0.5f, 0.7f) + 6, "%s rings as long as stone", other);
    for (const char* name : {"plaza", "interior", "stone", "attic", "harbor", "glacier", "ice-cave", "cabin"}) CHECK(tail_after(name, 2.5f, 3) < -100, "%s never falls silent", name);
    // Snow swallows sound: less comes back than from the square, and only late. An ice cave rings.
    CHECK(tail_after("glacier", 0.0f, 0.12f) < tail_after("plaza", 0.0f, 0.12f) - 3, "open snow should be dry");
    CHECK(tail_after("glacier", 0.15f, 0.26f) > tail_after("glacier", 0.0f, 0.12f) + 3, "the ice cliffs should answer late");
    CHECK(tail_after("ice-cave", 0.4f, 0.6f) > tail_after("glacier", 0.4f, 0.6f) + 12, "an ice cave should ring");
    CHECK(&room_sound("no such place") == &room_sound("plaza"), "an unknown place is outdoors");

    // Walking from one place to another, the old one rings out, and nothing clicks or grows.
    const SoundClip c = hiss(3, 0.2f);
    Mixer m;
    Start s;
    s.clip = &c, s.placed = true, s.placement.room = 0.5f;
    m.play(s);
    for (int i = 0; i < 30; ++i) {
        m.set_room(room_sound(i & 1 ? "stone" : "interior"));
        const Sound2 out = render(m, 0.1f);
        CHECK(sane(out) && peak(out) < 0.8f, "after %d changes the peak is %.2f", i, double(peak(out)));
    }
}

// ------------------------------------------------------------ The list of sounds

std::string content = PH_CONTENT;
bool have_sounds() { return std::filesystem::exists(content + "/audio/whistles/yoo-hoo.ogg"); }

// The real list. Until its files are in the repository, short tones stand in for them.
bool fill(GameAudio& audio) {
    std::string error;
    if (!audio.open(content, error)) return printf("%s\n", error.c_str()), false;
    SoundBank& bank = audio.bank();
    bank.wait();
    if (have_sounds()) return true;
    for (int i = 0; i < int(bank.sounds().size()); ++i) {
        const Sound& s = bank.sounds()[size_t(i)];
        const float seconds = s.id == "music/hunt" ? 60 : s.id == "music/chase" ? 16 : s.bus == Bus::kMusic ? 33 : s.loop ? 4 : 0.6f;
        for (int t = 0; t < int(s.files.size()); ++t) bank.put(i, t, tone(200 + 13 * float(i) + float(t), seconds, 0.05f, s.placed ? 1 : 2));
    }
    return true;
}

void test_list() {
    GameAudio audio;
    CHECK(fill(audio), "the list of sounds does not open");
    const SoundBank& bank = audio.bank();
    CHECK(!have_sounds() || bank.problem().empty(), "%s", bank.problem().c_str());
    CHECK(bank.loaded() == 1, "not everything was tried");
    CHECK(bank.find("no/such/sound") < 0 && bank.find("whistles/yoo-hoo") >= 0, "names are mixed up");
    Reach first;
    int whistles = 0;
    for (const Sound& s : bank.sounds()) {
        CHECK(s.loop || s.bus != Bus::kPlaces || s.placed, "%s: a bed should go round and round", s.id.c_str());
        if (s.bus != Bus::kWhistles) continue;
        // Nobody may be easier to find because of the whistle they were dealt.
        if (!whistles++) first = s.reach;
        CHECK(s.reach == first && s.files.size() == 1, "%s carries differently", s.id.c_str());
    }
    CHECK(whistles == kWhistles, "there are %d whistles", whistles);
    if (!have_sounds()) return;
    // Music that has to keep time is exactly as long as it says.
    for (auto [id, seconds] : {std::pair{"music/hunt", 60}, std::pair{"music/chase", 16}}) CHECK(bank.clip(bank.find(id), 0)->frames == seconds * kSampleRate, "%s has %d frames", id, bank.clip(bank.find(id), 0)->frames);
}

// ------------------------------------------------------------ Music

void test_maps() {
    GameAudio audio;
    fill(audio);
    const SoundBank& bank = audio.bank();
    int maps = 0, kept = 0;
    for (int m = 0; m < kMapCount; ++m) {
        MapFile map;
        std::string error;
        if (!find_map(PH_CONTENT, MapId(m), map, error)) continue;
        ++maps;
        for (const MapSound& s : map.sounds) {
            const int sound = bank.find("places/" + s.sound);
            CHECK(sound >= 0 && bank.sounds()[size_t(sound)].loop && bank.sounds()[size_t(sound)].placed, "%s has a %s, which is no sound for a place", map_folder(MapId(m)), s.sound.c_str());
            // Somebody who stands next to it hears it.
            audio.match().begin(map);
            for (int i = 0; i < 30; ++i) audio.voices().listen({s.at + float3(1, 0, 0), 0, 0}, nullptr, 1.f / 60), render(audio.mixer(), 1.f / 60);
            CHECK(audio.voices().in_the_world() > 0, "the %s is silent", s.sound.c_str());
            ++kept;
        }
    }
    CHECK(maps > 0 && kept > 0, "%d maps with %d sounds", maps, kept);
}

// The game never waits for the sounds, and still has to notice that some are missing.
// A slide: someone who scrapes along the ground, slower and slower, from stone onto wood, and then gets up.
void test_lasting() {
    GameAudio audio;
    fill(audio);
    const float frame = 1.f / 60;
    Voices& voices = audio.voices();
    const auto slide = [&](const char* id, float3 from, float3 step, int frames, bool own, How how) {
        Sound2 heard;
        for (int i = 0; i < frames; ++i) {
            voices.listen({{}, 0, 0}, nullptr, frame);
            if (id) voices.go_on(3, id, from + step * float(i), own, how);
            const Sound2 now = render(audio.mixer(), frame);
            heard.insert(heard.end(), now.begin(), now.end());
        }
        return heard;
    };
    // Past the listener, from the left to the right.
    const Sound2 past = slide("steps/slide-stone-on", {-6, 0, -2}, {12.f / 90, 0, 0}, 90, false, {});
    CHECK(voices.in_the_world() == 1, "%d voices for one slide", voices.in_the_world());
    CHECK(level(past, 0, 0.2f, 0.5f) > level(past, 1, 0.2f, 0.5f) + 3 && level(past, 1, 1.2f, 1.5f) > level(past, 0, 1.2f, 1.5f) + 3, "the slide stays where it began: left %.1f and %.1f, right %.1f and %.1f dB",
          level(past, 0, 0.2f, 0.5f), level(past, 0, 1.2f, 1.5f), level(past, 1, 0.2f, 0.5f), level(past, 1, 1.2f, 1.5f));
    // Onto other ground without a gap.
    const Sound2 wood = slide("steps/slide-wood-on", {6, 0, -2}, {}, 40, false, {});
    CHECK(both(wood, 0.03f, 0.10f) > both(wood, 0.3f, 0.6f) - 9, "a gap between two kinds of ground: %.1f after %.1f dB", both(wood, 0.03f, 0.10f), both(wood, 0.3f, 0.6f));
    CHECK(voices.in_the_world() == 1, "%d voices after the ground changed", voices.in_the_world());
    // Nobody says that it is over. It just is.
    const Sound2 after = slide(nullptr, {}, {}, 30, false, {});
    CHECK(both(after, 0.16f, 0.2f) < both(after, 0, 0.02f) - 18 && both(after, 0.4f) < -90 && voices.in_the_world() == 0, "the slide goes on for %d voices at %.1f dB, and then %.1f", voices.in_the_world(), both(after, 0.16f, 0.2f), both(after, 0.4f));

    // Your own: slower is quieter and lower.
    const Sound2 fast = slide("steps/slide-stone-on", {}, {}, 60, true, {}), slow = slide("steps/slide-stone-on", {}, {}, 60, true, {.db = -8, .pitch = 0.7f});
    CHECK(both(fast, 0.3f) > -40 && both(slow, 0.3f) < both(fast, 0.3f) - 5, "fast %.1f dB, slow %.1f dB", both(fast, 0.3f), both(slow, 0.3f));
    CHECK(crossings(slow) < 0.88f * crossings(fast), "it does not get lower: %.0f and %.0f", crossings(fast), crossings(slow));
    voices.silence(0.1f);
    CHECK(both(slide(nullptr, {}, {}, 30, true, {}), 0.4f) < -90, "it goes on after the match");
}

void test_breathing() {
    GameAudio audio;
    fill(audio);
    const float frame = 1.f / 60;
    Breathing breathing(audio.voices());
    const auto listen = [&](Runner r, float seconds, bool there = true) {
        Sound2 heard;
        for (int i = 0; i < int(seconds * 60); ++i) {
            audio.voices().listen({{}, 0, 0}, nullptr, frame);
            breathing.update(there ? std::vector<Runner>{r} : std::vector<Runner>{}, frame);
            const Sound2 now = render(audio.mixer(), frame);
            heard.insert(heard.end(), now.begin(), now.end());
        }
        return heard;
    };
    for (const bool woman : {false, true}) {
        Runner me{.player = 3, .own = true, .woman = woman};
        CHECK(both(listen(me, 2), 0) < -90, "somebody rested can be heard");
        me.breath = 0.35f;
        const float some = both(listen(me, 4), 0.5f);
        me.breath = 0, me.winded = true;
        const float all = both(listen(me, 4), 0.5f);
        CHECK(some > -75 && all > some + 5, "half out of breath %.1f dB, out of it %.1f dB", some, all);
        // It calms down, and then it is quiet.
        me.breath = 1, me.winded = false;
        const Sound2 calmer = listen(me, 9);
        CHECK(both(calmer, 0, 1) > both(calmer, 3, 4) + 4 && both(calmer, 7) < -80, "after a rest %.1f, then %.1f, then %.1f dB", both(calmer, 0, 1), both(calmer, 3, 4), both(calmer, 7));
    }
    // Somebody else, to the left. Nothing is left over once they are gone.
    Runner other{.player = 5, .head = {-5, 0, 0}, .breath = 0, .winded = true};
    const Sound2 left = listen(other, 3);
    CHECK(level(left, 0, 0.5f) > level(left, 1, 0.5f) + 3, "left %.1f, right %.1f dB", level(left, 0, 0.5f), level(left, 1, 0.5f));
    CHECK(both(listen(other, 3, false), 1.5f) < -90, "somebody who has gone still breathes");
}

void test_missing() {
    const std::filesystem::path folder = std::filesystem::temp_directory_path() / "prop-hunt-no-sounds";
    std::filesystem::create_directories(folder);
    std::filesystem::copy_file(PH_CONTENT "/audio/sounds.json", folder / "sounds.json", std::filesystem::copy_options::overwrite_existing);
    SoundBank bank;
    std::string error;
    CHECK(bank.open(folder.string(), error), "%s", error.c_str());
    for (int i = 0; i < 1000 && bank.loaded() < 1; ++i) std::this_thread::sleep_for(std::chrono::milliseconds(5));
    CHECK(bank.loaded() == 1 && bank.problem().find("missing") != std::string::npos, "'%s'", bank.problem().c_str());
}

// Each slider turns down the music of its own moment and no other, also while it plays.
void test_music_of_each_moment() {
    using S = Music::Scene;
    const struct { S scene; float MusicShares::*share; } moments[] = {
        {S::kMenu, &MusicShares::menu}, {S::kHiding, &MusicShares::hiding}, {S::kHunt, &MusicShares::hunt}, {S::kFrenzy, &MusicShares::last_seconds},
        {S::kRoundWon, &MusicShares::round_over}, {S::kRoundLost, &MusicShares::round_over}, {S::kMatchWon, &MusicShares::match_over}, {S::kMatchLost, &MusicShares::match_over}};
    for (const auto& now : moments)
        for (const auto& off : moments) {
            GameAudio audio;
            fill(audio);
            Settings s;
            s.music_in.*off.share = 0;
            audio.music_waits = true;
            audio.in_menus(s, 1.f / 60);          // Takes over the sliders.
            audio.music().update(now.scene, 5);
            const float heard = level(render(audio.mixer(), 0.5f), 0);
            CHECK((heard < -90) == (now.share == off.share), "scene %d with the slider of %d at zero: %.1f dB", int(now.scene), int(off.scene), double(heard));
        }
    // Turned up again in the middle, and the chase with the hunt.
    GameAudio audio;
    fill(audio);
    std::array<float, Music::kScenes> levels;
    levels.fill(0);
    audio.music().set_levels(levels);
    audio.music().update(S::kHunt, 5);
    audio.music().chase();
    CHECK(audio.music().chasing() && level(render(audio.mixer(), 1), 0) < -90, "the hunt is heard at zero");
    levels[size_t(S::kHunt)] = 1;
    audio.music().set_levels(levels);
    render(audio.mixer(), 0.2f);
    CHECK(level(render(audio.mixer(), 1), 0) > -80, "the hunt stays silent");
}

// The speakers may need some seconds to start. Until then nobody reads the mixer's orders, and a full list takes no more.
void test_late_speakers() {
    using S = Music::Scene;
    const struct { S scene; float age; } moments[] = {{S::kMenu, 0}, {S::kHiding, 0}, {S::kHunt, 0}, {S::kHunt, 47}, {S::kFrenzy, 0}, {S::kMatchWon, 0}};
    for (const auto& now : moments) {
        GameAudio audio;
        fill(audio);
        audio.music_waits = true;
        Settings s;
        for (int f = 0; f < 1200; ++f) {
            s.music = f % 2 ? 0.4f : 0.8f;
            audio.in_menus(s, 1.f / 60);
        }
        audio.music().update(now.scene, now.age);
        render(audio.mixer(), 1.f / 60);
        for (int f = 1; f < 30; ++f) audio.music().update(now.scene, now.age + float(f) / 60), render(audio.mixer(), 1.f / 60);
        CHECK(level(render(audio.mixer(), 0.5f), 0) > -80, "scene %d, %.0f s old, stays silent after a late start of the speakers", int(now.scene), double(now.age));
    }
    // What the player turned down in the meantime counts too.
    GameAudio audio;
    fill(audio);
    Settings s;
    for (int f = 0; f < 1200; ++f) s.music = f % 2 ? 0.4f : 0.8f, audio.in_menus(s, 1.f / 60);
    s.music = 0;
    for (int f = 0; f < 60; ++f) audio.in_menus(s, 1.f / 60), render(audio.mixer(), 1.f / 60);
    CHECK(level(render(audio.mixer(), 0.5f), 0) < -90, "the music was turned off before the speakers started, and is heard");
}

void test_music() {
    GameAudio audio;
    CHECK(fill(audio), "no list");
    Mixer& m = audio.mixer();
    Music& music = audio.music();
    using S = Music::Scene;
    float age = 0;
    const auto run = [&](S scene, float seconds) {
        for (int f = 0; f < int(seconds * 60); ++f) music.update(scene, age), render(m, 1.f / 60), age += 1.f / 60;
    };
    run(S::kMenu, 0.5f);
    CHECK(level(render(m, 0.2f), 0) > -80, "the menu is silent");
    age = 0;
    run(S::kHunt, 5.13f);
    const int64_t beat = kSampleRate / 2;
    music.chase();
    CHECK(music.chasing(), "no chase");
    CHECK((music.chase_began() - music.hunt_began()) % (4 * beat) == 0, "the chase is off the beat by %ld", long((music.chase_began() - music.hunt_began()) % (4 * beat)));
    run(S::kHunt, 4);
    music.chase();
    run(S::kHunt, 6);
    CHECK(music.chasing(), "another hit should keep it going");
    run(S::kHunt, 2);
    CHECK(!music.chasing(), "the chase should be over");
    // Someone who joins late, and an engine that has only just begun.
    GameAudio late;
    fill(late);
    late.music().update(S::kHunt, 47);
    late.music().chase();
    CHECK(late.music().chasing() && (late.music().chase_began() - late.music().hunt_began()) % (4 * beat) == 0, "a late player loses the beat");
    late.music().update(S::kRoundWon, 0);
    CHECK(!late.music().chasing(), "the round is over, the chase goes on");
    test_music_of_each_moment();
    test_late_speakers();
}

// ------------------------------------------------------------ A match

struct Stand {
    GameAudio audio;
    HudState hud;
    std::vector<Event> events;
    std::vector<OnFoot> hunters;
    Solids solids;
    MapFile map;
    float3 eye{0, 1.6f, 0};

    static std::vector<StaticSolid> floor() {
        std::vector<StaticSolid> s(1);
        s[0].shape.size = {80, 0.5f, 80}, s[0].pose.position = {0, -0.5f, 0};
        return s;
    }
    Stand() : solids(floor(), match_shapes()) {
        fill(audio);
        hud.in_match = hud.alive = true;
        hud.team = Team::kHunters;
        hud.stage = Stage::kHunt;
        hud.stage_age = 30, hud.seconds_left = 100;
        map.zones = {{"Cellar", "stone", {-50, -9, -50}, {50, -2, 50}}, {"All", "plaza", {-50, -9, -50}, {50, 50, 50}}};
        audio.match().begin(map);
        audio.match().still = true;
        for (int i = 0; i < 90; ++i) frame();
    }
    Sound2 frame() {
        audio.voices().listen({eye, 0, 0}, &solids, 1.f / 60);
        audio.match().update({hud, events, solids, map, eye, 0, 0, 3, {eye.x, 0, eye.z}, false, hunters}, 1.f / 60);
        events.clear();
        return render(audio.mixer(), 1.f / 60);
    }
    Event& say(What what, int player, float3 at) {
        Event e;
        e.what = what, e.player = uint8_t(player), e.at = at, e.direction = {0, 0, -1};
        return events.emplace_back(e);
    }
};

void test_match_sounds() {
    Stand s;
    CHECK(s.audio.match().room() == &room_sound("plaza"), "the wrong place");
    // Whistles hush the beds and the music by 4 to 6 dB, and then they come back.
    s.say(What::kWhistle, kNobody, {8, 0.5f, 0}).detail = 2;
    s.say(What::kWhistle, kNobody, {-8, 0.5f, 0}).detail = 4;
    for (int i = 0; i < 30; ++i) s.frame();
    const float down = 20 * std::log10(s.audio.match().beds());
    CHECK(down < -4 && down > -6 && s.audio.match().music_level() < 0.65f, "hushed by %.1f dB", double(down));
    for (int i = 0; i < 300; ++i) s.frame();
    CHECK(s.audio.match().beds() > 0.98f, "the beds stay down");
    s.hud.stage = Stage::kFrenzy, s.hud.stage_age = 0, s.hud.seconds_left = 30;
    for (int i = 0; i < 60; ++i) s.frame();
    CHECK(20 * std::log10(s.audio.match().beds()) < -4 && s.audio.match().music_level() > 0.98f, "in the frenzy only the beds step back");

    // Going down to the cellar.
    s.eye = {0, -4, 0};
    for (int i = 0; i < 60; ++i) s.frame();
    CHECK(s.audio.match().room() == &room_sound("stone"), "the cellar should sound like stone");

    // A magazine that is dropped half way is not heard clicking in.
    s.hud.stage = Stage::kHunt;
    s.eye = {0, 1.6f, 0};
    for (int i = 0; i < 120; ++i) s.frame();
    s.say(What::kReload, 5, {2, 1.4f, 0}).detail = 2;
    for (int i = 0; i < 60; ++i) s.frame();
    s.say(What::kDraw, 5, {2, 1.4f, 0}).detail = 4;
    s.frame();
    for (int i = 0; i < 40; ++i) s.frame();
    CHECK(s.audio.voices().in_the_world() == 0, "something goes on: %d sounds", s.audio.voices().in_the_world());

    // Every hand movement of a reload is heard before the gun is ready again.
    int style = 0;
    const auto play = [&](What what, int gun, int amount) {
        Event& e = s.say(what, 5, {2, 1.4f, 0});
        e.detail = uint8_t(gun), e.amount = uint8_t(amount), e.seed = uint32_t(style);
    };
    const Voices& voices = s.audio.voices();
    for (int gun = 0; gun < int(weapon_table().size()); ++gun)
        for (int n = 0; n < 8; ++n) {
            const Weapon& w = weapon_table()[size_t(gun)];
            if (!w.magazine) continue;
            const bool empty = n % 2;
            style = n / 2;
            const float next = style ? w.fast_reload : w.reload, first = next + (style ? w.fast_reload_start : w.reload_start);
            play(What::kReload, gun, empty);
            s.frame();
            const int moves = voices.waiting();
            for (int i = 1; i < int((empty ? (style ? w.fast_reload_empty : w.reload_empty) : first) * 60); ++i) s.frame();
            CHECK(moves >= (w.one_at_a_time ? (empty ? 3 : 1) : empty ? 4 : 3) && voices.waiting() == 0, "%s, reload %d, %s: %d sounds, %d of them late", w.id, style, empty ? "empty" : "not empty", moves, voices.waiting());
            if (!w.one_at_a_time) continue;
            // Then shell after shell: the port, then past the spring.
            play(What::kReloaded, gun, 0), play(What::kReload, gun, 2);
            s.frame();
            CHECK(voices.waiting() == 2, "%d sounds for the second shell", voices.waiting());
            for (int i = 1; i < int(next * 60); ++i) s.frame();
            play(What::kReloaded, gun, 0);
            s.frame();
            CHECK(voices.waiting() == 0, "%d sounds after the last shell", voices.waiting());
            for (int i = 0; i < 40; ++i) s.frame();
        }

    // A weapon that opens up is heard to the end, unless whoever holds it goes away.
    for (int gun = 0; gun < int(weapon_table().size()); ++gun)
        for (const bool goes : {false, true}) {
            const Weapon& w = weapon_table()[size_t(gun)];
            if (w.show <= 0) continue;
            style = 0;
            play(What::kInspect, gun, 1);
            s.frame();
            const int moves = voices.waiting();
            for (int i = 1; i < int(w.show * (goes ? 20 : 60)); ++i) s.frame();
            CHECK(moves > 8 && (voices.waiting() == 0) != goes, "%s opens up with %d sounds, %d of them late", w.id, moves, voices.waiting());
            if (!goes) continue;
            s.hunters = {{.player = 5, .at = {2, 0, 0}, .speed = 2}};
            s.frame();
            CHECK(voices.waiting() == 0, "%s goes on for %d sounds on the way", w.id, voices.waiting());
            // What the hands do after that is heard on the way too.
            s.hunters[0].speed = 0;
            play(What::kInspect, gun, 1), play(What::kShot, gun, 0), play(What::kReload, gun, 0);
            s.frame();
            s.hunters[0].speed = 2;
            s.frame();
            CHECK(voices.waiting() > (w.slot() == WeaponSlot::kMelee ? 0 : 1), "%s is reloaded on the way with %d sounds", w.id, voices.waiting());  // A melee weapon is only swung.
            for (int i = 0; i < int(w.reload * 60); ++i) s.frame();
            s.hunters = {};
        }

    // The same in the menus, with the same sounds, until the weapon is put away.
    for (int gun = 0; gun < int(weapon_table().size()); ++gun) {
        play(What::kInspect, gun, 1);
        s.frame();
        const int moves = voices.waiting();
        play(What::kShot, gun, 0), s.frame();
        for (int i = 0; i < 90; ++i) s.frame();
        const int before = voices.waiting();
        s.audio.hands(Handled::kShown, gun);
        CHECK(voices.waiting() == before + moves, "%s opens up with %d sounds in the menus, not %d", weapon_table()[size_t(gun)].id, voices.waiting() - before, moves);
        s.audio.hands(Handled::kInspected, gun);
        CHECK(voices.waiting() - before == (weapon_table()[size_t(gun)].slot() == WeaponSlot::kMelee ? 1 : 2), "%s is turned over with %d", weapon_table()[size_t(gun)].id, voices.waiting() - before);
        s.audio.hands(Handled::kPutAway, gun);
        CHECK(voices.waiting() == before, "%s is still heard", weapon_table()[size_t(gun)].id);
    }

    for (int i = 0; i < 60; ++i) s.frame();  // Until the last reload has rung out.
    CHECK(voices.in_the_world() == 0, "%d sounds a second after the last reload", voices.in_the_world());

    // A Hunter slides: down, the scrape for as long as it lasts, and up. A jump cuts it short, without getting up.
    for (bool jumps : {false, true}) {
        s.say(What::kSlide, 5, {2, 0, -2});
        s.hunters = {{.player = 5, .at = {2, 0, -2}, .speed = 7, .sliding = true}};
        int most = 0;
        for (int i = 0; i < 48; ++i) {
            s.hunters[0].at.x += 0.08f, s.hunters[0].speed -= 0.07f;
            s.frame();
            most = std::max(most, voices.in_the_world());
            if (i == 15) CHECK(most == 1, "the scrape begins before the hip is on the ground");
        }
        CHECK(most == 2, "%d sounds in a slide, not the start and the scrape", most);
        s.hunters[0].sliding = false, s.hunters[0].grounded = !jumps;
        s.frame();
        for (int i = 0; i < 12; ++i) s.frame();
        CHECK(voices.in_the_world() == (jumps ? 0 : 1), "%d sounds after a slide that ends %s", voices.in_the_world(), jumps ? "in the air" : "on foot");
        for (int i = 0; i < 40; ++i) s.frame();
        CHECK(voices.in_the_world() == 0, "the slide goes on: %d sounds", voices.in_the_world());
    }
    // A jump before the hip is down: nothing lands on the ground any more.
    s.say(What::kSlide, 5, {2, 0, -2});
    s.hunters = {{.player = 5, .at = {2, 0, -2}, .speed = 7, .sliding = true}};
    for (int i = 0; i < 15; ++i) s.frame();
    s.hunters[0].sliding = s.hunters[0].grounded = false;
    for (int i = 0; i < 4; ++i) s.frame();
    CHECK(voices.in_the_world() == 0, "a hip lands in the air: %d sounds", voices.in_the_world());
    s.hunters.clear();

    // A heap of things that tumble down is heard, but not all of it at once, and not from far away.
    int heard = 0;
    for (int i = 0; i < 60; ++i) {
        const int before = voices.in_the_world();
        for (int n = 0; n < 6; ++n) s.audio.match().knock({3, 0, float(n)}, Material::kCeramic, 3, 300), s.audio.match().knock({30, 0, 0}, Material::kMetal, 9, 300);
        heard += max(0, voices.in_the_world() - before);
        CHECK(voices.in_the_world() - before <= 2, "%d knocks in one frame", voices.in_the_world() - before);
        s.frame();
    }
    CHECK(heard > 10 && heard < 60, "%d knocks in a second", heard);
    for (int i = 0; i < 90; ++i) s.frame();

    // An old magazine that falls: a clack, and fainter ones as it comes to rest.
    const auto land = [&](float speed) {
        if (speed > 0) s.audio.match().magazine_lands({1, 0, -2}, speed, 400);
        Sound2 clack = s.frame();
        for (int i = 0; i < 20; ++i) {
            const Sound2 more = s.frame();
            clack.insert(clack.end(), more.begin(), more.end());
        }
        return both(clack);
    };
    const auto all_but_weapons = [&](float level) {
        for (const Bus bus : {Bus::kMusic, Bus::kPlaces, Bus::kWorld}) s.audio.mixer().set_bus(bus, level);
    };
    all_but_weapons(0);
    for (int i = 0; i < 30; ++i) s.frame();
    const float hard = land(4), faint = land(0.8f), without = land(0);
    CHECK(hard > -60 && hard > without + 15 && hard > faint + 8, "a magazine lands at %.1f dB and settles at %.1f dB, over %.1f dB", hard, faint, without);
    for (int i = 0; i < 60; ++i) s.frame();
    const int others = voices.in_the_world();
    s.audio.match().magazine_lands({1, 0, -2}, 4, 400), s.frame();
    CHECK(voices.in_the_world() == others + 1, "%d sounds for a magazine", voices.in_the_world() - others);
    all_but_weapons(1);
    for (int i = 0; i < 60; ++i) s.frame();

    // Any event, with anything in it, is survived.
    uint32_t r = 7;
    const auto random = [&] { return r = r * 1664525u + 1013904223u, r >> 8; };
    for (int i = 0; i < 4000; ++i) {
        Event& e = s.say(What(random() % 26), int(random() % 13), {float(random() % 60) - 30, float(random() % 3), float(random() % 60) - 30});
        if (random() % 5 == 0) e.player = kNobody;
        e.detail = int16_t(random() % 9 ? int(random() % 7) : int(random() % 200) - 50);
        e.material = Material(random() % 12), e.hit = HitKind(random() % 4), e.amount = int16_t(random() % 900), e.seed = random();
        if (i % 4 == 0) {
            const Sound2 out = s.frame();
            CHECK(sane(out) && peak(out) < 0.9f, "it broke at %d", i);
        }
    }
}

// What one frame costs, and whether a whole round sounds right from both sides.
void test_practice() {
    PlayerCard card;
    MatchSetup setup;
    setup.content = content;
    setup.seed = 5;
    GameAudio audio;
    CHECK(fill(audio), "no list");
    const Settings settings;
    std::unique_ptr<Session> session = Session::practice(card, setup);
    session->hosted()->stop_clock();
    double control = 0, worst = 0, mixing = 0;
    int frames = 0, most = 0, events = 0;
    float loudest = 0;
    std::vector<double> times;
    FrameInput in;
    Stage seen = Stage::kWaiting;
    session->set_ready(true);
    for (; frames < 60 * 100; ++frames) {
        session->hosted()->step();
        in.move = {0, frames / 90 % 3 ? 1.f : 0.f};
        in.turn = {0.01f, 0};
        in.held = frames / 40 % 4 == 0 ? uint16_t(kFire) : uint16_t(0);
        in.choose = frames % 400 == 1 ? 1 : 0;
        session->advance(1.0 / 60, in);
        events += int(session->events().size());
        const auto a = std::chrono::steady_clock::now();
        audio.in_match(settings, *session, 1.f / 60);
        const auto b = std::chrono::steady_clock::now();
        const Sound2 out = render(audio.mixer(), 1.f / 60);
        const auto c = std::chrono::steady_clock::now();
        const double t = std::chrono::duration<double, std::milli>(b - a).count();
        times.push_back(t);
        control += t, worst = std::max(worst, t);
        mixing += std::chrono::duration<double, std::milli>(c - b).count();
        most = std::max(most, audio.voices().in_the_world());
        loudest = max(loudest, peak(out));
        CHECK(sane(out), "not a number in frame %d", frames);
        if (session->has_picture()) seen = std::max(seen, session->hud().stage);
    }
    std::sort(times.begin(), times.end());
    printf("practice: %d events, %d sounds at once at most, control %.3f ms a frame (99 in 100 below %.3f, worst %.2f), mixing %.3f ms, peak %.2f\n", events, most, control / frames, times[times.size() * 99 / 100], worst,
           mixing / frames, double(loudest));
    CHECK(seen >= Stage::kHunt && events > 300, "the match did not get going");
    CHECK(loudest > 0.05f && loudest < 0.9f, "the peak is %.2f", double(loudest));
    CHECK(control / frames < 1, "too slow");
    audio.in_menus(settings, 1.f / 60);
    CHECK(audio.voices().in_the_world() == 0, "the match goes on in the menus");
}

void test_settings() {
    CHECK(slider(0, 0.8f) == 0 && abs(slider(0.8f, 0.8f) - 1) < 1e-6f && abs(slider(1, 0.45f) - 2) < 0.02f && abs(slider(1, 1) - 1) < 1e-6f, "sliders");
    GameAudio audio;
    fill(audio);
    Settings s;
    s.volume = 0;
    for (int i = 0; i < 60; ++i) audio.in_menus(s, 1.f / 60), render(audio.mixer(), 1.f / 60);
    audio.interface("press");
    CHECK(both(render(audio.mixer(), 0.3f)) < -90, "volume 0 is not silent");
    s = {};
    for (int i = 0; i < 60; ++i) audio.in_menus(s, 1.f / 60), render(audio.mixer(), 1.f / 60);
    audio.test_whistle();
    Sound2 all;
    for (int i = 0; i < 420; ++i) {
        audio.in_menus(s, 1.f / 60);
        const Sound2 part = render(audio.mixer(), 1.f / 60);
        all.insert(all.end(), part.begin(), part.end());
    }
    CHECK(level(all, 0, 0.1f, 0.5f) > level(all, 1, 0.1f, 0.5f) + 3 && level(all, 1, 2.7f, 3.1f) > level(all, 0, 2.7f, 3.1f) + 3, "the test whistle does not go around");
    CHECK(audio.testing() == 0, "the test never ends");
}

void test_menus() {
    MenuSounds sounds;
    MenuState menu;
    std::vector<Request> asked;
    const auto heard = [&](Cue cue = Cue::kNone, float seconds = 0.1f, bool in_match = false) {
        std::string all;
        for (const MenuSounds::Sound& s : sounds.update({cue, asked, menu, in_match}, seconds)) all += (all.empty() ? "" : " ") + std::string(s.name) + (s.take < 0 ? "" : std::to_string(s.take));
        asked.clear();
        return all;
    };
    const auto check = [](const std::string& is, const char* should, const char* what) { CHECK(is == should, "%s: '%s'", what, is.c_str()); };
    check(heard(), "", "nothing happened");
    check(heard(Cue::kPress), "press", "a button");
    check(heard(Cue(int(Cue::kXp) + 3)), "xp3", "the fourth note of the XP");
    int ticks = 0;
    for (int i = 0; i < 120; ++i) ticks += !heard(Cue::kSlide, 1 / 120.f).empty();
    CHECK(ticks > 10 && ticks < 24, "%d ticks in a second of pulling a slider", ticks);

    asked = {{Request::What::kLoadoutChanged, 1}};
    check(heard(Cue::kPress), "equip-weapon", "a weapon");
    asked = {{Request::What::kLoadoutChanged, 2}};
    check(heard(Cue::kPress), "equip-finish", "a finish");
    asked = {{Request::What::kLoadoutChanged, 3}};
    check(heard(Cue::kPress), "equip-gloves", "gloves");
    check(heard(Cue::kPop), "moments/prop-popped", "a barrel");
    check(heard(Cue::kJump), "moments/change0", "the barrel of the logo");
    check(heard(Cue::kPeek), "whistles/fweeoo-whit", "and what it whistles");
    asked = {{Request::What::kLoadoutChanged, 0}};
    check(heard(Cue::kPress), "press", "a finish taken off");

    menu.finding = true;
    check(heard(Cue::kPress), "press", "looking for a match");
    menu.finding = false;
    check(heard(Cue::kPress), "press", "no longer looking");
    menu.finding = true, heard();
    menu.finding = false, menu.in_lobby = true, menu.starts_in = 20;
    menu.hunters = {{.name = "You", .you = true}, {.name = "Bolt", .bot = true}};
    menu.props = {{.name = "Chip", .bot = true}};
    check(heard(), "match-found", "a match");
    menu.props[0] = {.name = "June"};
    check(heard(), "joined", "a friend in the place of a bot");
    std::swap(menu.hunters, menu.props);
    check(heard(Cue::kPress), "press", "changing sides");
    menu.hunters.clear();
    check(heard(), "left", "a friend leaves");
    asked = {{Request::What::kReady, 1}};
    check(heard(Cue::kPress), "ready", "ready");
    asked = {{Request::What::kReady, 0}};
    check(heard(Cue::kPress), "not-ready", "not ready");
    std::string count;
    for (menu.starts_in = 4; menu.starts_in > 0; menu.starts_in -= 0.1f) count += heard();
    CHECK(count == "countdown0countdown1countdown2", "'%s'", count.c_str());
    menu = {};
    check(heard(Cue::kNone, 0.1f, true), "", "the match begins");
    menu.problem = "The host left";
    check(heard(Cue::kOpen), "wrong", "a problem");
    check(heard(Cue::kClose), "close", "read it");

    // Every name is on the list, or it would be silent.
    SoundBank bank;
    std::string error;
    CHECK(bank.open(PH_CONTENT "/audio", error), "%s", error.c_str());
    for (const char* name : {"hover", "message", "slide", "press", "tab", "off", "on", "open", "close", "back", "ready", "not-ready", "equip-weapon", "equip-finish", "equip-gloves", "wrong", "match-found", "joined", "left", "countdown", "moments/prop-popped"})
        CHECK(bank.find(MenuSounds::id_of(name)) >= 0, "%s", name);
}

}  // namespace

int main(int argc, char** argv) {
    const std::string part = argc > 1 ? argv[1] : "";
    if (argc > 2) content = argv[2];
    if (part.empty() || part == "mixer") test_mixer(), test_threads(), test_directions(), test_walls(), test_rooms();
    if (part.empty() || part == "sounds") test_list(), test_maps(), test_lasting(), test_breathing(), test_missing(), test_music(), test_settings(), test_menus();
    if (part.empty() || part == "match") test_match_sounds(), test_practice();
    return report();
}
