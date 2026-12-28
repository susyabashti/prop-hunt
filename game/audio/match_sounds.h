// Turns what happens in a match into sound. It only knows what the player's own machine was told, so it
// cannot give away more than the rules allow.
#pragma once
#include <span>
#include <vector>

#include "audio/music.h"
#include "audio/voices.h"
#include "play/handled.h"
#include "play/hud_state.h"
#include "sim/actor.h"
#include "sim/map_file.h"

namespace ph {

struct Handling;
struct Sounding;

// How a Hunter gets along.
struct OnFoot {
    int player = 0;
    float3 at;
    float speed = 0;                 // Metres per second.
    bool sliding = false, grounded = true;
};

// One frame of a match, as the player has it.
struct MatchMoment {
    const HudState& hud;
    const std::vector<Event>& events;
    const Solids& solids;
    const MapFile& map;
    float3 eye;                      // The camera.
    float yaw = 0, pitch = 0;
    int me = -1;                     // My player number.
    float3 feet;                     // Where my own body is.
    bool frenzy = false;             // Hunters are quicker now.
    std::span<const OnFoot> hunters = {};  // Those I can see, and me.
};

class MatchSounds {
public:
    MatchSounds(Mixer& mixer, Voices& voices, Music& music) : mixer_(mixer), voices_(voices), music_(music) {}

    void begin(const MapFile& map);
    void update(const MatchMoment& now, float seconds);
    void end();
    // One of the small loose things hit something. Between two updates, only the first few are heard.
    void knock(float3 at, Material material, float speed, float grams);
    // The same for an old magazine that a Hunter let go of. Whatever it is made of, the ground decides how it sounds.
    void magazine_lands(float3 at, float speed, float grams);
    // Where there is no match: what the player's hands do with a weapon in the menus. It sounds as it does in one.
    void in_menu(Handled what, int weapon);

    bool soften_flashes = false;
    bool still = false;              // Nothing creaks or calls of its own accord. Tests set it, to hear only what they ask for.
    // How much the beds of the places, and the music, step back right now. 1 is not at all.
    float beds() const { return beds_; }
    float music_level() const { return music_level_; }
    const RoomSound* room() const { return room_; }

private:
    void hear_event(const MatchMoment& now, const Event& e);
    void shot(const MatchMoment& now, const Event& e);
    void impact(const MatchMoment& now, const Event& e);
    void step(const MatchMoment& now, const Event& e);
    void go_down(const MatchMoment& now, const Event& e, const std::string& ground);
    void slides(const MatchMoment& now, float seconds);
    void reload(const MatchMoment& now, const Event& e);
    void inspect(const MatchMoment& now, const Event& e);
    void hands_stop(int player);
    void cut_short(const MatchMoment& now, float seconds);
    void handle(const MatchMoment& now, const Event& e, const Sounding& w, std::span<const Handling> moves, float louder, float pace);
    void own_or_at(const MatchMoment& now, const Event& e, const std::string& id, How how = {});
    void whistles();
    void clocks(const MatchMoment& now);
    void place(const MatchMoment& now, float seconds);
    void pick_music(const MatchMoment& now);
    float random();

    Mixer& mixer_;
    Voices& voices_;
    Music& music_;
    const MapFile* map_ = nullptr;
    const RoomSound* room_ = nullptr;
    float room_age_ = 10;
    uint32_t bed_ = 0;
    float until_ambient_ = 5;
    float beds_ = 1, music_level_ = 1;
    float hush_ = 0;                 // Seconds the whistles still have the stage to themselves.
    float muffled_ = 0;
    Stage stage_ = Stage::kWaiting;
    float last_seconds_ = 0, last_whistle_in_ = -1;
    struct Shooter {
        uint32_t echo = 0;           // Of the last shot.
        float since = 10;
    } shooters_[33];
    struct Slider {
        uint32_t start = 0;          // Boot, shin and hip coming down.
        float since = -1;            // Seconds, or -1 when not sliding.
        bool goes_on = false;        // In this frame.
    } sliders_[33];
    float shows_[33] = {};           // Seconds left of what each one's weapon will be heard doing while it is opened up.
    int best_hit_ = -1;              // The best answer to my shots in this frame.
    float3 best_at_;
    int impacts_ = 0;                // In this frame.
    int knocks_ = 0;                 // Since the last one.
    float until_knock_ = 0;
    struct Landed {
        float3 at;
        float speed = 0, grams = 0;
    };
    std::vector<Landed> landed_;     // Magazines since the last update, which knows the ground.
    std::vector<Event> whistles_;
    uint32_t random_ = 0x9E3779B9;
};

// The sound a zone asks for at a point. The first zone that holds it wins.
const std::string& zone_sound(const MapFile& map, float3 at);

}  // namespace ph
