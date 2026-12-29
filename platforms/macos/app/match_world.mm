#import "app/match_world.h"

#include <chrono>
#include <cstdio>
#include <optional>

namespace ph {

std::unique_ptr<MatchWorld> MatchWorld::make(id<MTLDevice> device, MTLPixelFormat output, const std::string& content, MapId map, const Kit& you, std::string& error) {
    const auto began = std::chrono::steady_clock::now();
    auto w = std::make_unique<MatchWorld>();
    w->map = map;
    w->you = you;
    w->show = MatchScene::create(content, map, &you, w->scene, error);
    if (!w->show) return nullptr;
    w->renderer = Renderer::create(device, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], w->scene, output, error);
    if (!w->renderer) return nullptr;
    w->scene.let_go_of_shapes();
    w->seconds_to_make = std::chrono::duration<double>(std::chrono::steady_clock::now() - began).count();
    return w;
}

MatchWorld::~MatchWorld() {
    if (renderer) renderer->wait_until_idle();
}

struct WorldKeeper::State {
    id<MTLDevice> device;
    MTLPixelFormat output;
    std::string content;
    Overlay* overlay = nullptr;
    std::unique_ptr<MatchWorld> world;
    bool making = false, started = false;
    std::string problem;
    std::optional<Kit> hopeless;  // Looks that could not be made for the map on show.
};

WorldKeeper::WorldKeeper(id<MTLDevice> device, MTLPixelFormat output, std::string content, Overlay* overlay) : state_(std::make_shared<State>()) {
    state_->device = device;
    state_->output = output;
    state_->content = std::move(content);
    state_->overlay = overlay;
}

WorldKeeper::~WorldKeeper() {
    state_->world.reset();
    state_->overlay = nullptr;
}

MatchWorld* WorldKeeper::world() const { return state_->world.get(); }
bool WorldKeeper::started() const { return state_->started; }

std::string WorldKeeper::take_problem() {
    std::string p;
    p.swap(state_->problem);
    return p;
}

void WorldKeeper::want(MapId map, const Kit& you) {
    if (state_->making) return;
    if (state_->world && state_->world->map == map) {
        if (state_->world->you == you || state_->hopeless == you) return;
        if (state_->world->show->wear(you)) {
            state_->world->you = you;
            return;
        }
    } else {
        state_->world.reset();  // Two maps at a time would only take memory.
        state_->hopeless.reset();
    }
    state_->making = state_->started = true;
    const std::shared_ptr<State> state = state_;  // The blocks keep a copy, so the keeper may go while they work.
    const Kit looks = you;
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        std::string error;
        MatchWorld* made = nullptr;
        @autoreleasepool { made = MatchWorld::make(state->device, state->output, state->content, map, looks, error).release(); }
        dispatch_async(dispatch_get_main_queue(), ^{
            std::unique_ptr<MatchWorld> world(made);
            state->making = false;
            if (!world && state->world) {  // The match goes on with the old looks.
                fprintf(stderr, "%s\n", error.c_str());
                state->hopeless = looks;
                return;
            }
            if (world) world->renderer->set_overlay(state->overlay);
            else state->problem = error.empty() ? "The map could not be loaded." : error;
            state->world = std::move(world);
        });
    });
}

}  // namespace ph
