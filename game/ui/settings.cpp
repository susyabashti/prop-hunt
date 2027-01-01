#include "ui/settings.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <type_traits>

#include "ui/catalogue.h"

namespace ph {
namespace {

// Calls `use(name, value, low, high)` for every saved value, so reading and writing cannot drift apart.
template <class Use>
void each_value(Settings& s, Profile& p, Use use) {
    use("quality", s.quality, 0, 3);
    use("frame-rate", s.frame_rate, 0, 3);
    use("upscaling", s.upscaling, 0, 2);
    use("frames-between", s.frames_between, 0, 1);
    use("hdr", s.hdr, 0, 1);
    use("field-of-view", s.field_of_view, 80, 110);
    use("motion-blur", s.motion_blur, 0, 1);
    use("camera-shake", s.camera_shake, 0, 1);
    use("mouse-speed", s.tuning.mouse_speed, 1, 10);
    use("stick-speed", s.tuning.stick_speed, 1, 10);
    use("aim-speed", s.tuning.aim_speed, 0.2f, 1.5f);
    use("flip-vertical", s.tuning.flip_vertical, 0, 1);
    use("press-once", s.tuning.press_once, 0, 1);
    use("aim-help", s.aim_help, 0, 1);
    use("vibration", s.vibration, 0, 1);
    use("crosshair-moving", s.crosshair.moving, 0, 1);
    use("crosshair-color", s.crosshair.colour, 0, 4);
    use("crosshair-length", s.crosshair.length, 0, 20);
    use("crosshair-thickness", s.crosshair.thickness, 1, 8);
    use("crosshair-gap", s.crosshair.gap, 0, 20);
    use("crosshair-outline", s.crosshair.outline, 0, 3);
    use("crosshair-dot", s.crosshair.dot, 0, 1);
    use("volume", s.volume, 0, 1);
    use("volume-cues", s.cues, 0, 1);
    use("volume-weapons", s.weapons, 0, 1);
    use("volume-music", s.music, 0, 1);
    use("volume-music-menu", s.music_in.menu, 0, 1);
    use("volume-music-hiding", s.music_in.hiding, 0, 1);
    use("volume-music-hunt", s.music_in.hunt, 0, 1);
    use("volume-music-last-seconds", s.music_in.last_seconds, 0, 1);
    use("volume-music-round-over", s.music_in.round_over, 0, 1);
    use("volume-music-match-over", s.music_in.match_over, 0, 1);
    use("volume-voices", s.voices, 0, 1);
    use("voice-chat", s.team_voice, 0, 2);
    use("speakers", s.speakers, 0, 1);
    use("spatial-sound", s.spatial, 0, 1);
    use("text-size", s.text_size, 0, 2);
    use("show-sounds", s.show_sounds, 0, 1);
    use("team-colors", s.team_colours, 0, 2);
    use("soften-flashes", s.soften_flashes, 0, 1);
    use("reduce-motion", s.reduce_motion, 0, 1);
    use("solid-panels", s.solid_panels, 0, 1);
    use("read-aloud", s.read_aloud, 0, 1);
    use("maps", p.maps, 1, float(kAnyMap));
    use("friends-map", p.friends_map, 0, float(kMapCount - 1));
    use("team-size", p.team_size, 4, 6);
    use("asked-rescue", p.asked_rescue, 0, 1);
}

constexpr const char* kPropPartIds[kPropParts] = {"smoke", "burst", "laugh"};

std::string_view next(std::string_view& text, char until) {
    const size_t end = text.find(until);
    std::string_view part = text.substr(0, end);
    text.remove_prefix(end == std::string_view::npos ? text.size() : end + 1);
    return part;
}

}  // namespace

std::string to_text(const Settings& settings, const Profile& profile) {
    Settings s = settings;
    Profile p = profile;
    std::string out = "# A Fistful of Props settings\n";
    char line[96];
    each_value(s, p, [&](const char* name, auto& value, float, float) {
        std::snprintf(line, sizeof line, std::is_integral_v<std::remove_reference_t<decltype(value)>> ? "%s %.0f\n" : "%s %g\n", name, double(value));
        out += line;
    });
    out += "maps-known " + std::to_string(kMapCount) + "\n";
    const Bindings standard = standard_bindings();
    for (size_t a = 0; a < kActionCount; ++a) {
        const KeyPair &k = s.bindings[a], &was = standard[a];
        if (k.keyboard == was.keyboard && k.second == was.second && k.pad == was.pad) continue;  // Only what the player changed.
        std::snprintf(line, sizeof line, "key %zu %d %d %d\n", a, int(k.keyboard), int(k.second), int(k.pad));
        out += line;
    }
    out += "hunter " + p.hunter + "\n";
    const auto weapons = weapon_table();
    for (int slot = 0; slot < kWeaponSlots; ++slot) out += std::string("carry ") + weapons[p.loadout.weapon[slot]].id + "\n";
    for (size_t w = 0; w < weapons.size() && w < std::size(p.finish); ++w)
        if (p.finish[w] >= 0) {
            std::snprintf(line, sizeof line, "finish %s %s %g\n", weapons[w].id, finish_table()[size_t(p.finish[w])].id, double(p.wear[w]));
            out += line;
        }
    if (p.gloves >= 0) {
        std::snprintf(line, sizeof line, "gloves %s %g\n", glove_table()[size_t(p.gloves)].id, double(p.glove_wear));
        out += line;
    }
    for (int part = 0; part < kPropParts; ++part)
        if (const int which = p.prop.which[size_t(part)]) out += std::string("prop ") + kPropPartIds[part] + " " + prop_parts(PropPart(part))[size_t(which)].id + "\n";
    return out;
}

void read_text(std::string_view text, Settings& s, Profile& p) {
    int known_maps = 3;  // How many maps the game had that wrote this. Before there was a fourth, it did not say.
    bool saved_maps = false;
    while (!text.empty()) {
        std::string_view line = next(text, '\n');
        const std::string_view name = next(line, ' ');
        if (name.empty() || name[0] == '#') continue;
        if (name == "key") {
            const int a = std::atoi(std::string(next(line, ' ')).c_str());
            const int keys[3] = {std::atoi(std::string(next(line, ' ')).c_str()), std::atoi(std::string(next(line, ' ')).c_str()), std::atoi(std::string(next(line, ' ')).c_str())};
            bool good = a >= 0 && a < int(kActionCount);
            for (int k : keys) good = good && k >= 0 && k < int(kKeyCount);
            if (good && !fixed(Action(a))) s.bindings[size_t(a)] = {Key(keys[0]), Key(keys[1]), Key(keys[2])};
        } else if (name == "maps-known") {
            known_maps = clamp(std::atoi(std::string(line).c_str()), 1, kMapCount);
        } else if (name == "hunter") {
            if (!line.empty() && line.size() <= 32) p.hunter = line;
        } else if (name == "carry") {
            const int w = find_weapon(std::string(line).c_str());
            if (w >= 0) p.loadout.weapon[size_t(weapon_table()[size_t(w)].slot())] = uint8_t(w);
        } else if (name == "finish") {
            const std::string weapon(next(line, ' '));
            const int w = find_weapon(weapon.c_str()), f = find_finish(weapon, next(line, ' '));
            if (w < 0 || w >= int(std::size(p.finish)) || f < 0) continue;
            p.finish[w] = f;
            p.wear[w] = clamp(float(std::atof(std::string(line).c_str())), 0, 1);
        } else if (name == "prop") {
            const std::string_view part = next(line, ' ');
            for (int i = 0; i < kPropParts; ++i)
                if (part == kPropPartIds[i]) p.prop.which[size_t(i)] = uint8_t(find_prop_part(PropPart(i), line));
        } else if (name == "gloves") {
            if (const int g = find_glove(next(line, ' ')); g >= 0) p.gloves = g, p.glove_wear = clamp(float(std::atof(std::string(line).c_str())), 0, 1);
        } else {
            const double number = std::atof(std::string(line).c_str());
            each_value(s, p, [&](const char* known, auto& value, float low, float high) {
                if (name == known) value = std::remove_reference_t<decltype(value)>(clamp(float(number), low, high));
            });
            saved_maps |= name == "maps";
        }
    }
    // Who wanted every map there was also wants the ones that came later.
    if (const uint32_t all = (1u << known_maps) - 1; saved_maps && (p.maps & all) == all) p.maps = kAnyMap;
}

}  // namespace ph
