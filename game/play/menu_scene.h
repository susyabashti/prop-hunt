// The place behind the menus: a corner of the village in the low evening sun, with your Hunter standing in it. It is
// drawn like a match, so light and shadows are the game's own, but it only holds the part of the map that can be seen.
#pragma once
#include <memory>
#include <string>

#include "play/at_ease.h"
#include "render/view.h"
#include "scene/map_scene.h"

namespace ph {

// What the camera has to show, and where on the screen.
struct MenuShot {
    bool barrel = false;       // The barrel, or else the Hunter.
    float2 at;                 // Where the middle of it is, seen from the middle of the screen: to the right and up, in halves of the screen's height.
    float tall = 0.265f;       // How much is seen from top to bottom: the tangent of half that angle.
    bool cut = false;          // Goes there at once. For players who want little movement.
};

class MenuScene {
public:
    // Fills an empty scene. The renderer is made from it after this. Can be called on any thread, and takes a moment.
    // Null on failure, and `error` says why.
    static std::unique_ptr<MenuScene> create(const std::string& content, const HunterKind& hunter, int weapon, const SkinChoice& finish, Scene& scene, std::string& error);

    void greet() { hunter_->greet(); }
    // Once a frame.
    void update(Scene& scene, const MenuShot& shot, float seconds);
    const CameraPose& camera() const { return camera_; }  // Valid after update().

private:
    std::unique_ptr<AtEase> hunter_;
    ThingsOnShow things_;
    MenuShot now_;
    float3 look_;              // Where the middle of the picture's subject is.
    float clock_ = 0;
    bool begun_ = false;
    CameraPose camera_;
};

// Only what does not move there, for working out its light ahead of time.
bool load_menu_place(const std::string& content, Scene& scene, std::string& error);

}  // namespace ph
