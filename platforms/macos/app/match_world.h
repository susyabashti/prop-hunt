// The place a match is played in, ready to be drawn. Making one takes a moment, so that happens in the
// background while the menus stay on screen.
#pragma once
#import <Metal/Metal.h>

#include <memory>
#include <string>

#import "metal/renderer.h"
#include "play/match_scene.h"

namespace ph {

struct MatchWorld {
    MapId map = MapId::kVillage;
    Kit you;  // For the weapons and gloves in your own hands.
    Scene scene;
    std::unique_ptr<MatchScene> show;
    std::unique_ptr<Renderer> renderer;
    double seconds_to_make = 0;

    // Null on failure, and `error` says why. Can be called on any thread.
    static std::unique_ptr<MatchWorld> make(id<MTLDevice> device, MTLPixelFormat output, const std::string& content, MapId map, const Kit& you, std::string& error);
    ~MatchWorld();  // Waits for the graphics chip to be done with it.
};

// Holds the world of one map at a time. Use it on the main thread.
class WorldKeeper {
public:
    // Every world draws `overlay` on top, which has to outlive this.
    WorldKeeper(id<MTLDevice> device, MTLPixelFormat output, std::string content, Overlay* overlay);
    ~WorldKeeper();

    // Starts making the world of this map for someone who looks like `you`, unless it is there or on its way. Finishes
    // of weapons change in the one that is there. For other gloves or another Hunter it stays until a new one is done.
    void want(MapId map, const Kit& you);
    MatchWorld* world() const;
    bool started() const;        // Something was wanted at some time.
    std::string take_problem();  // Why the last one could not be made, once.

private:
    struct State;
    std::shared_ptr<State> state_;  // Shared with the work in the background.
};

}  // namespace ph
