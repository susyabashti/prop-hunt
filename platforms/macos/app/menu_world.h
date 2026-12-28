// The place behind the menus, ready to be drawn. It holds one Hunter with one weapon, so another choice takes a new one,
// which is made in the background while the old one stays on screen.
#pragma once
#import <Metal/Metal.h>

#include <memory>
#include <optional>
#include <string>
#include <vector>

#import "metal/renderer.h"
#include "play/menu_scene.h"
#include "ui/interface.h"

namespace ph {

// Who stands there, and with what.
struct MenuLook {
    HunterKind hunter;
    int weapon = 0;
    SkinChoice finish;
    bool operator==(const MenuLook& o) const { return hunter.id == o.hunter.id && weapon == o.weapon && finish == o.finish; }
};
MenuLook menu_look(const Profile& profile, const std::vector<HunterKind>& kinds);  // `kinds` may not be empty.

struct MenuWorld {
    MenuLook look;
    Scene scene;
    std::unique_ptr<MenuScene> show;
    std::unique_ptr<Renderer> renderer;
    double seconds_to_make = 0;

    // Null on failure, and `error` says why. Can be called on any thread.
    static std::unique_ptr<MenuWorld> make(id<MTLDevice> device, MTLPixelFormat output, const std::string& content, const MenuLook& look, std::string& error);
    ~MenuWorld();  // Waits for the graphics chip to be done with it.
};

// Keeps that place in step with what the player chose. Use it on the main thread.
class MenuKeeper {
public:
    // Every world draws `overlay` on top, which has to outlive this.
    MenuKeeper(id<MTLDevice> device, MTLPixelFormat output, std::string content, Overlay* overlay, std::unique_ptr<MenuWorld> first);
    ~MenuKeeper();

    // Once a frame while the menus are up: what the player has chosen by now. A new world follows a moment after the last change.
    void want(const MenuLook& look, float seconds);
    // Moves the place on, and tells the interface how much of it can be seen.
    void update(Interface& ui, float clock, float seconds);
    MenuWorld& world() const;

private:
    struct State;
    std::shared_ptr<State> state_;  // Shared with the work in the background.
};

}  // namespace ph
