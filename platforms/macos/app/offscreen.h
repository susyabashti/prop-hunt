// Command-line modes that draw without a window: screenshots and benchmarks.
#pragma once
#import <Metal/Metal.h>

#include <memory>
#include <string>
#include <utility>
#include <vector>

#import "metal/renderer.h"
#include "render/view.h"
#include "play/cloth_brushes.h"
#include "play/hands.h"
#include "scene/map_scene.h"

namespace ph {

// Returns true if the arguments asked for an offscreen mode. `code` is then the exit code.
bool run_offscreen(const std::vector<std::string>& arguments, int& code);

std::string option(const std::vector<std::string>& arguments, const std::string& name, const std::string& fallback);
bool has_option(const std::vector<std::string>& arguments, const std::string& name);
// As in Settings, Graphics: --quality balanced, high or ultra, --scale 0.25 to 1, --motion-blur. False if one is wrong.
bool draw_options(const std::vector<std::string>& arguments, DrawOptions& options);
// Where maps and props are: the app's own folder, or the one that --content names.
std::string content_folder(const std::vector<std::string>& arguments);

// Reads a part of the match, "hiding", "hunt" or "frenzy", from option `which`. False if it is none of them.
bool phase_option(const std::vector<std::string>& arguments, const std::string& which, Phase& phase);

// The scene the command line asks for. Without any of these it is the greybox plaza.
//   --map NAME        village, workshop, harbor, kitchen, gulch, baths, layover or lido
//   --content FOLDER  where to find maps and props, instead of the app's own
//   --load budget     the greybox plaza, as dense as final art may be
//   --full-shapes     never use the simpler versions of far-away things
bool make_scene(const std::vector<std::string>& arguments, Scene& scene, std::string& error);

// Models named on the command line, for trying out files before the game loads its own.
//   --props SEED      loose objects in a map's spots, different for each number
//   --hands FILE      a first-person weapon
//   --weapon NAME     a finished one, such as ak-47, in the hands of --hunter-is NAME. With --finish NAME, --gloves NAME,
//                     --wear AMOUNT from 0 to 1, for both, and --pattern NUMBER
//   --hunter FILE     a character, standing where the player starts out looking
//   --hunter-count N  that many of them in a ring, for measuring. With FILE,FILE they take turns
//   --clip NAME --clip-time SECONDS     one moment of an animation
//   --expression NAME=AMOUNT,NAME=AMOUNT
//   --passer NAME --way X,Y,Z,X,Y,Z...  a Prop, such as wine-barrel, that can run along these points
struct TryOut {
    PropsOnShow props;
    std::unique_ptr<Hands> hands;
    std::vector<uint32_t> hunters;  // Places in Scene::puppets.
    std::vector<ClipPlayer> hunter_players;
    std::vector<std::pair<std::string, float>> expressions;
    bool still = false;  // Shows one moment, and does not play.

    // False if a file could not be loaded. Says why in `error`.
    bool load(const std::vector<std::string>& arguments, Scene& scene, std::string& error);
    // Gives `camera` the view that the weapon in `hands` is posed for.
    void update(Scene& scene, CameraPose& camera, float seconds);
    // Lets the passer run on, and the cloth that it brushed swing.
    void pass(Scene& scene, float seconds);

private:
    int passer_ = -1;          // Its place in form_table(), or -1 for none. It has the last slot of `props`.
    std::vector<float3> way_;  // The points it still has to reach.
    float3 foot_;
    float yaw_ = 0, heading_ = 0;
    ClothBrushes brushes_;
    ClothBrushes::Trail trail_;
};

bool save_png(id<MTLDevice> device, id<MTLTexture> texture, NSString* path);

// A steady walk through the plaza and into the tavern, the same on every run.
CameraPose tour(float progress);

}  // namespace ph
