// Plays the first round of a practice match with nobody at the controls, the same way every time. For
// tests, pictures and measuring speed.
#pragma once
#include <functional>
#include <string>

#include "play/match_scene.h"

namespace ph {

// Called after every frame, 120 of them for each second. `picture` names the moments worth keeping and is
// null in between.
using OnFrame = std::function<void(const Session& session, const char* picture)>;

// `show` was made for `map`, with `scene`. `in_full` is for MatchScene::update(). False if the match could not begin.
bool rehearse(const std::string& content, MapId map, Team team, Scene& scene, MatchScene& show, const OnFrame& on_frame, std::string& error, const ShownInFull& in_full = {});

// A short film of one Hunter who goes in a straight line and does something on the way, to judge how that moves.
struct Film {
    MapId map = MapId::kVillage;
    std::string moves = "slide";   // Or "run", "slide-shoot", "slide-jump", "slide-crouch", "slide-kneel", "crouch", "crouch-walk", "swim" on a map with a pool, "reload", "reload-fast", "reload-rush", "reload-race", each with "-empty" at the end for the last rounds, and "reload-look", which looks down at the old magazine. "inspect" turns the weapon over and "show" opens it up.
    Sprint sprint = Sprint::kEither;  // With the muzzle low or raised.
    std::string from = "side";     // Or "front", "behind", "still" for a camera that stays where it is, and "eyes".
    Outfit outfit;                 // Of that Hunter.
    int weapon = 0;                // What it holds, from weapon_table().
    int every = 4;                 // Every fourth frame is named, so 30 for each second.
};
// The frames that belong to the film are named "film", and the others come before it.
bool shoot_film(const std::string& content, const Film& film, Scene& scene, MatchScene& show, const OnFrame& on_frame, std::string& error, const ShownInFull& in_full = {});

// A film of being caught. You are a Prop that stands still somewhere until a Hunter finds it. Then comes how that looked to
// the Hunter, and at the end of the round the last catch.
struct CatchFilm {
    MapId map = MapId::kVillage;
    uint32_t seed = 0;             // Which match. 0 for the first in which both can be seen.
    Outfit outfit;                 // Yours.
    int every = 4;                 // Every fourth frame is named, so 30 for each second.
};
// The frames that belong to the film are named "caught" and "last-catch".
bool film_catches(const std::string& content, const CatchFilm& film, Scene& scene, MatchScene& show, const OnFrame& on_frame, std::string& error, const ShownInFull& in_full = {});

}  // namespace ph
