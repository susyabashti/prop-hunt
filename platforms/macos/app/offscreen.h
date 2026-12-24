// Command-line modes that draw without a window: screenshots and benchmarks.
#pragma once
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "render/view.h"
#include "play/hands.h"

namespace ph {

// Returns true if the arguments asked for an offscreen mode. `code` is then the exit code.
bool run_offscreen(const std::vector<std::string>& arguments, int& code);

std::string option(const std::vector<std::string>& arguments, const std::string& name, const std::string& fallback);
bool has_option(const std::vector<std::string>& arguments, const std::string& name);

// Reads a part of the match, "hiding", "hunt" or "frenzy", from option `which`. False if it is none of them.
bool phase_option(const std::vector<std::string>& arguments, const std::string& which, Phase& phase);

// Models named on the command line, for trying out files before the game loads its own.
//   --hands FILE      a first-person weapon
//   --hunter FILE     a character, standing where the player starts out looking
//   --hunter-count N  that many of them in a ring, for measuring
//   --clip NAME --clip-time SECONDS     one moment of an animation
//   --expression NAME=AMOUNT,NAME=AMOUNT
struct TryOut {
    std::unique_ptr<Hands> hands;
    std::vector<uint32_t> hunters;  // Places in Scene::puppets.
    std::vector<ClipPlayer> hunter_players;
    std::vector<std::pair<std::string, float>> expressions;
    bool still = false;  // Shows one moment, and does not play.

    // False if a file could not be loaded. Says why in `error`.
    bool load(const std::vector<std::string>& arguments, Scene& scene, std::string& error);
    void update(Scene& scene, const CameraPose& camera, float seconds);
};

// A steady walk through the plaza and into the tavern, the same on every run.
CameraPose tour(float progress);

}  // namespace ph
