// Everything the player can change, and what the player has chosen to carry. Saved as plain text by
// the platform, wherever that platform keeps such things.
#pragma once
#include <string>
#include <string_view>

#include "input/controls.h"
#include "sim/forms.h"
#include "sim/prop_looks.h"
#include "sim/weapons.h"
#include "ui/theme.h"

namespace ph {

struct Crosshair {
    bool moving = true;              // Opens up when you run or fire.
    int colour = 0;                  // Into kCrosshairColours.
    float length = 9, thickness = 4, gap = 6, outline = 2;
    bool dot = true;
};
constexpr Colour kCrosshairColours[5] = {rgb(0xfff4de), rgb(0xffc23c), rgb(0x3fe0cf), rgb(0xff7ac0), rgb(0xb8f04a)};

// The music of each moment, as a share of Settings::music.
struct MusicShares {
    float menu = 1, hiding = 1, hunt = 1, last_seconds = 1, round_over = 1, match_over = 1;
};

struct Settings {
    // Graphics
    enum Quality : int { kAutomatic, kBalanced, kHigh, kUltra };
    int quality = kAutomatic;
    int frame_rate = 0;              // 0 follows the display, then 60, 90, 120.
    int upscaling = 1;               // Off, quality, speed.
    bool frames_between = false;
    bool hdr = true;
    float field_of_view = 95;        // Degrees from left to right, 80 to 110.
    bool motion_blur = false;
    float camera_shake = 0.6f;
    // Controls
    Bindings bindings = standard_bindings();
    ControlTuning tuning;
    bool aim_help = true;            // On a controller only.
    float vibration = 0.7f;
    // Aim point
    Crosshair crosshair;
    // Sound
    float volume = 0.8f, cues = 1, weapons = 0.75f, music = 0.45f, voices = 0.85f;
    MusicShares music_in;
    int team_voice = 0;              // Off, hold to talk, always on. Off until the player asks for it.
    int speakers = 0;                // Headphones, speakers.
    bool spatial = true;
    // Accessibility
    int text_size = 0;               // Standard, large, largest.
    bool show_sounds = false;
    int team_colours = 0;            // Orange and teal, yellow and blue, red and white.
    bool soften_flashes = false, reduce_motion = false, solid_panels = false;
    bool read_aloud = false;

    float text_scale() const { return text_size == 0 ? 1.f : text_size == 1 ? 1.12f : 1.25f; }
};

constexpr uint32_t kAnyMap = (1u << kMapCount) - 1;
static_assert(kMapCount <= 24, "Settings are read as a float, which cannot hold more bits");

// What the player takes into a match.
struct Profile {
    Loadout loadout;
    int finish[16] = {-1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1};  // By weapon. -1 is bare metal.
    float wear[16] = {};
    int gloves = -1;                 // -1 is the Hunter's own pair.
    float glove_wear = 0;
    std::string hunter = "marshal";  // Who you are when you hunt: an id from content/characters/hunters.json.
    PropLook prop;                   // The smoke, the decoys and the last laugh of their Prop.
    uint32_t maps = kAnyMap;         // Wanted maps, one bit each. All of them is "any map", also once there are more.
    int friends_map = 0;             // The one for a private match.
    int team_size = 6;
    bool asked_rescue = false;       // To write down the rescue code of their account. Once is enough.
};

std::string to_text(const Settings& s, const Profile& p);
// Reads what to_text wrote. Lines it does not know are skipped, and numbers are kept within limits.
void read_text(std::string_view text, Settings& s, Profile& p);

}  // namespace ph
