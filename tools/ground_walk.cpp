// Walks, runs, crouches, slides and shoots on a kind of ground and writes down what the player hears, one .wav file for each scene.
//     ground_walk FOLDER GROUND ROOM [content folder]      for instance: ground_walk out snow glacier
// ROOM is the sound of a zone in a map. Without a Mac this is the way to listen to a new ground as the game plays it.
#include <cstdio>
#include <filesystem>
#include <functional>
#include <string>

#include "audio/game_audio.h"
#include "sim/slide.h"
#include "sim/weapons.h"

using namespace ph;

namespace {

constexpr int kMe = 3;

void put(FILE* f, uint32_t v, int bytes) {
    for (int i = 0; i < bytes; ++i) std::fputc(int(v >> 8 * i & 255), f);
}

bool write_wav(const std::string& path, const std::vector<int16_t>& samples) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) return false;
    const uint32_t bytes = uint32_t(samples.size() * 2);
    std::fputs("RIFF", f), put(f, 36 + bytes, 4), std::fputs("WAVEfmt ", f);
    put(f, 16, 4), put(f, 1, 2), put(f, 2, 2), put(f, kSampleRate, 4), put(f, kSampleRate * 4, 4), put(f, 4, 2), put(f, 16, 2);
    std::fputs("data", f), put(f, bytes, 4);
    for (int16_t s : samples) put(f, uint16_t(s), 2);
    std::fclose(f);
    return true;
}

// What happens in one frame of a scene, at `t` seconds.
struct Now {
    std::vector<Event>& events;
    MatchSounds& sounds;
    OnFoot& me;
    int frame;
    bool at(float seconds) const { return frame == int(seconds * 60 + 0.5f); }
    Event& say(What what, int detail = 0, int amount = 100) const {
        Event e;
        e.what = what, e.player = kMe, e.detail = uint8_t(detail), e.amount = int16_t(amount), e.at = me.at;
        return events.push_back(e), events.back();
    }
    void steps(float from, int count, float gap, int kind, int loud) const {
        for (int i = 0; i < count; ++i)
            if (at(from + float(i) * gap)) say(What::kFootstep, kind, loud);
    }
};

struct Scene {
    const char* name;
    float seconds;
    std::function<void(const Now&)> play;
};

int weapon(const char* id) {
    for (size_t i = 0; i < weapon_table().size(); ++i)
        if (std::string(weapon_table()[i].id) == id) return int(i);
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 4) return std::fprintf(stderr, "ground_walk FOLDER GROUND ROOM [content folder]\n"), 2;
    const std::string folder = argv[1], ground = argv[2], room = argv[3], content = argc > 4 ? argv[4] : PH_CONTENT;
    std::filesystem::create_directories(folder);
    static const char* const materials[] = {"stone", "wood", "metal", "ceramic", "glass", "fabric", "rubber", "plaster", "water", "snow", "ice"};
    int material = -1;
    for (int i = 0; i < int(std::size(materials)); ++i)
        if (ground == materials[i]) material = i;
    if (material < 0) return std::fprintf(stderr, "No ground is called %s\n", ground.c_str()), 2;

    const auto shots = [&](const Now& n, const char* id, float from, int count, float gap, float away) {
        for (int i = 0; i < count; ++i) {
            if (!n.at(from + float(i) * gap)) continue;
            Event& shot = n.say(What::kShot, weapon(id));
            shot.at = {0, 1.62f, 0}, shot.direction = {0, 0, -1};
            if (away <= 0) continue;
            Event& hit = n.say(What::kImpact, weapon(id));
            hit.at = {0.3f * float(i % 3 - 1), 0.02f, -away - 0.4f * float(i)}, hit.material = Material(material), hit.hit = HitKind::kScenery;
        }
    };
    const Scene scenes[] = {
        {"walk", 9.6f, [](const Now& n) { n.steps(0.2f, 6, 0.52f, 0, 55), n.steps(3.5f, 9, 0.31f, 0, 100), n.steps(6.8f, 4, 0.68f, 0, 22); }},
        {"jump", 3.4f, [](const Now& n) {
            for (float t : {0.3f, 1.8f}) {
                if (n.at(t)) n.say(What::kJump);
                if (n.at(t + 0.62f)) n.say(What::kLand, 0, t < 1 ? 480 : 700);
            }
        }},
        {"slide", 4.6f, [](const Now& n) {
            constexpr float kDown = 1.55f, kLasts = 1.1f;
            n.steps(0.2f, 5, 0.29f, 0, 100);
            const float t = float(n.frame) / 60 - kDown;
            n.me.sliding = t >= 0 && t < kLasts;
            n.me.speed = n.me.sliding ? mix(7.1f, 3.2f, t / kLasts) : 6;
            if (n.at(kDown)) n.say(What::kSlide);
            n.steps(kDown + kLasts + 0.42f, 4, 0.31f, 0, 100);
        }},
        {"props", 8.2f, [](const Now& n) { n.steps(0.2f, 9, 0.17f, 3, 100), n.steps(2.6f, 6, 0.30f, 2, 100), n.steps(5.4f, 4, 0.52f, 1, 100); }},
        {"rifle", 6.5f, [&](const Now& n) { shots(n, "ak-47", 0.3f, 1, 1, 9), shots(n, "ak-47", 2.0f, 1, 1, 9), shots(n, "ak-47", 3.6f, 7, 0.1f, 8); }},
        {"rifle-alone", 6.5f, [&](const Now& n) { shots(n, "ak-47", 0.3f, 1, 1, 0), shots(n, "ak-47", 2.0f, 1, 1, 0), shots(n, "ak-47", 3.6f, 7, 0.1f, 0); }},
        {"rifle-far", 6.5f, [&](const Now& n) {   // Somebody else shoots, 40 metres away.
            for (float t : {0.3f, 2.0f, 3.6f, 3.7f, 3.8f, 3.9f, 4.0f, 4.1f, 4.2f}) {
                if (!n.at(t)) continue;
                Event& shot = n.say(What::kShot, weapon("ak-47"));
                shot.player = kMe + 1, shot.at = {18, 1.62f, -36}, shot.direction = {1, 0, 0};
            }
        }},
        {"shots-only", 3.4f, [&](const Now& n) {
            for (int i = 0; i < 5; ++i)
                if (n.at(0.2f + 0.55f * float(i))) {
                    Event& hit = n.say(What::kImpact, weapon("ak-47"));
                    hit.at = {0.4f * float(i % 3 - 1), 0.02f, -2.5f}, hit.material = Material(material), hit.hit = HitKind::kScenery;
                }
        }},
        {"magazine", 2.4f, [](const Now& n) {
            if (n.at(0.2f)) n.sounds.magazine_lands({0.3f, 0, -0.6f}, 4, 160);
            if (n.at(1.2f)) n.sounds.magazine_lands({-0.3f, 0, -0.7f}, 4, 480);
        }},
        {"place", 24, [](const Now&) {}},
    };
    for (const Scene& s : scenes) {
        GameAudio audio;
        std::string error;
        if (!audio.open(content, error)) return std::fprintf(stderr, "%s\n", error.c_str()), 1;
        audio.bank().wait();
        const bool place = std::string(s.name) == "place";
        audio.mixer().set_bus(Bus::kMusic, 0, 0);
        std::vector<StaticSolid> floor(1);
        floor[0].shape.size = {160, 0.5f, 160}, floor[0].pose.position = {0, -0.5f, 0}, floor[0].material = Material(material);
        const Solids solids(floor, match_shapes());
        MapFile map;
        map.zones = {{"Ground", room, {-90, -9, -90}, {90, 50, 90}}};
        HudState hud;
        hud.in_match = hud.alive = true, hud.team = Team::kHunters, hud.stage = Stage::kHunt, hud.stage_age = 30, hud.seconds_left = 100;
        const float3 eye{0, 1.62f, 0};
        audio.match().still = !place;
        audio.match().begin(map);
        std::vector<Event> events;
        std::vector<int16_t> heard;
        std::vector<float> part(1600);
        OnFoot me{kMe, {0, 0, 0}, 0, false, true};
        const int before = 60;   // The bed of the place comes up first.
        for (int f = 0; f < before + int(s.seconds * 60); ++f) {
            events.clear();
            if (f >= before) s.play({events, audio.match(), me, f - before});
            audio.voices().listen({eye, 0, 0}, &solids, 1.f / 60);
            audio.match().update({hud, events, solids, map, eye, 0, 0, kMe, {0, 0, 0}, false, {&me, 1}}, 1.f / 60);
            audio.render(part.data(), 800);
            if (f >= before)
                for (float x : part) heard.push_back(int16_t(x * 32767));
        }
        if (!write_wav(folder + "/" + s.name + ".wav", heard)) return std::fprintf(stderr, "Cannot write to %s\n", folder.c_str()), 1;
    }
    return 0;
}
