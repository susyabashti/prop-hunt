// Fires every weapon on an empty range and writes down what the player hears, one .wav file for each scene.
//     shooting_range FOLDER [content folder]
// Without a Mac this is the way to listen to a weapon as the game plays it, or to measure it.
#include <cstdio>
#include <filesystem>
#include <string>

#include "audio/game_audio.h"
#include "sim/weapons.h"

using namespace ph;

namespace {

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

struct Scene {
    const char* name;
    const char* zone;                // Whose echo it has.
    float away;                      // Metres to the one who shoots. 0 is the player.
    int shots;
    bool reload = false;
    int style = 0;                   // Of the reload: calm, or one of those for a fight.
    bool empty = true;               // Reloaded after the last round, or with one still in the chamber.
};

constexpr int kMe = 3, kOther = 5;

std::vector<int16_t> hear(const std::string& content, const Scene& scene, int weapon) {
    GameAudio audio;
    std::string error;
    if (!audio.open(content, error)) return std::fprintf(stderr, "%s\n", error.c_str()), std::vector<int16_t>{};
    audio.bank().wait();
    // Only the weapon, without music and birds.
    audio.mixer().set_bus(Bus::kMusic, 0, 0);
    audio.mixer().set_bus(Bus::kPlaces, 0, 0);

    std::vector<StaticSolid> floor(1);
    floor[0].shape.size = {160, 0.5f, 160}, floor[0].pose.position = {0, -0.5f, 0};
    const Solids solids(floor, match_shapes());
    MapFile map;
    map.zones = {{"Range", scene.zone, {-90, -9, -90}, {90, 50, 90}}};
    HudState hud;
    hud.in_match = hud.alive = true, hud.team = Team::kHunters, hud.stage = Stage::kHunt, hud.stage_age = 30, hud.seconds_left = 100;
    std::vector<Event> events;
    const float3 eye{0, 1.62f, 0};
    audio.match().begin(map);

    const Weapon& w = weapon_table()[size_t(weapon)];
    const int lead = 60, apart = std::max(int(3600 / w.shots_per_minute + 0.5f), 1);
    const int last = lead + (scene.reload ? 0 : apart * (scene.shots - 1)), frames = last + (scene.reload ? 270 : 180);
    std::vector<int16_t> heard;
    std::vector<float> part(1600);
    for (int f = 0; f < frames; ++f) {
        Event e;
        e.player = scene.away > 0 ? kOther : kMe, e.detail = uint8_t(weapon);
        e.at = scene.away > 0 ? float3(scene.away * 0.5f, 1.5f, -scene.away * 0.866f) : eye;
        e.direction = scene.away > 0 ? float3(1, 0, 0) : float3(0, 0, -1);
        if (scene.reload && f == lead) e.what = What::kReload, e.amount = scene.empty ? 1 : 0, e.seed = uint32_t(scene.style), events.push_back(e);
        if (!scene.reload && f >= lead && f <= last && (f - lead) % apart == 0) e.what = What::kShot, events.push_back(e);
        audio.voices().listen({eye, 0, 0}, &solids, 1.f / 60);
        audio.match().update({hud, events, solids, map, eye, 0, 0, kMe, {0, 0, 0}}, 1.f / 60);
        events.clear();
        audio.render(part.data(), 800);
        if (f >= lead - 6)
            for (float x : part) heard.push_back(int16_t(x * 32767));
    }
    return heard;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) return std::fprintf(stderr, "shooting_range FOLDER [content folder]\n"), 2;
    const std::string folder = argv[1], content = argc > 2 ? argv[2] : PH_CONTENT;
    std::filesystem::create_directories(folder);
    const Scene scenes[] = {
        {"one-outside", "plaza", 0, 1}, {"one-inside", "interior", 0, 1}, {"one-cellar", "stone", 0, 1}, {"burst-outside", "plaza", 0, 8}, {"burst-inside", "interior", 0, 8},
        {"near", "plaza", 8, 3}, {"away", "plaza", 25, 3}, {"far", "plaza", 50, 3}, {"reload", "plaza", 0, 0, true}, {"reload-fast", "plaza", 0, 0, true, 1}, {"reload-rush", "plaza", 0, 0, true, 2},
        {"reload-race", "plaza", 0, 0, true, 3},
        {"reload-loaded", "plaza", 0, 0, true, 0, false}, {"reload-loaded-fast", "plaza", 0, 0, true, 1, false}, {"reload-loaded-rush", "plaza", 0, 0, true, 2, false},
        {"reload-loaded-race", "plaza", 0, 0, true, 3, false},
    };
    for (int w = 0; w < int(weapon_table().size()); ++w) {
        if (weapon_table()[size_t(w)].slot() == WeaponSlot::kMelee) continue;
        for (const Scene& s : scenes) {
            const std::vector<int16_t> heard = hear(content, s, w);
            const std::string path = folder + "/" + weapon_table()[size_t(w)].id + "-" + s.name + ".wav";
            if (heard.empty() || !write_wav(path, heard)) return std::fprintf(stderr, "Cannot write %s\n", path.c_str()), 1;
        }
    }
    return 0;
}
