#include "app/menu_world.h"

#include <chrono>
#include <cstdio>

#include "ui/catalogue.h"

namespace ph {
namespace {
constexpr float kWaits = 0.4f;    // Seconds after the last change, so that going through a list of finishes does not make each of them.
constexpr float kFadeIn = 0.7f;
}

MenuLook menu_look(const Profile& profile, const std::vector<HunterKind>& kinds) {
    const int weapon = profile.loadout.weapon[0];
    return {kinds[hunter_of(kinds, profile.hunter, 0)], weapon, skin_choice(profile.finish[weapon], profile.wear[weapon])};
}

std::unique_ptr<MenuWorld> MenuWorld::make(id<MTLDevice> device, MTLPixelFormat output, const std::string& content, const MenuLook& look, std::string& error) {
    const auto began = std::chrono::steady_clock::now();
    auto w = std::make_unique<MenuWorld>();
    w->look = look;
    w->show = MenuScene::create(content, look.hunter, look.weapon, look.finish, w->scene, error);
    if (!w->show) return nullptr;
    w->renderer = Renderer::create(device, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], w->scene, output, error);
    if (!w->renderer) return nullptr;
    w->scene.let_go_of_shapes();
    w->seconds_to_make = std::chrono::duration<double>(std::chrono::steady_clock::now() - began).count();
    return w;
}

MenuWorld::~MenuWorld() {
    if (renderer) renderer->wait_until_idle();
}

struct MenuKeeper::State {
    id<MTLDevice> device;
    MTLPixelFormat output;
    std::string content;
    Overlay* overlay = nullptr;
    std::unique_ptr<MenuWorld> world;
    bool making = false, greets = true, arrived = true;  // They greet when the game starts, and whoever comes after them does too.
    MenuLook wanted;
    float waited = 0, shown = 0;
    std::optional<MenuLook> hopeless;  // What could not be made.
};

MenuKeeper::MenuKeeper(id<MTLDevice> device, MTLPixelFormat output, std::string content, Overlay* overlay, std::unique_ptr<MenuWorld> first) : state_(std::make_shared<State>()) {
    state_->device = device;
    state_->output = output;
    state_->content = std::move(content);
    state_->overlay = overlay;
    state_->wanted = first->look;
    state_->world = std::move(first);
    state_->world->renderer->set_overlay(overlay);
}

MenuKeeper::~MenuKeeper() {
    state_->world.reset();
    state_->overlay = nullptr;
}

MenuWorld& MenuKeeper::world() const { return *state_->world; }

void MenuKeeper::want(const MenuLook& look, float seconds) {
    state_->waited = look == state_->wanted ? state_->waited + seconds : 0;
    state_->wanted = look;
    if (state_->making || state_->waited < kWaits || look == state_->world->look || state_->hopeless == look) return;
    state_->making = true;
    // The blocks keep a copy of both, so the keeper may go while they work, and so may the caller's `look`: a block only keeps the address of a reference.
    const std::shared_ptr<State> state = state_;
    const MenuLook wanted = look;
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        std::string error;
        MenuWorld* made = nullptr;
        @autoreleasepool { made = MenuWorld::make(state->device, state->output, state->content, wanted, error).release(); }
        dispatch_async(dispatch_get_main_queue(), ^{
            std::unique_ptr<MenuWorld> world(made);
            state->making = false;
            if (!state->world) return;  // The keeper is gone.
            if (!world) {  // The menus go on with the one before.
                fprintf(stderr, "%s\n", error.c_str());
                state->hopeless = wanted;
                return;
            }
            world->renderer->set_overlay(state->overlay);
            state->greets |= !(world->look.hunter.id == state->world->look.hunter.id);
            state->arrived = true;
            state->world = std::move(world);
        });
    });
}

void MenuKeeper::update(Interface& ui, float clock, float seconds) {
    State& s = *state_;
    const bool in_front = ui.screen() == Screen::kMain && !ui.dialog_open();
    // Out of the dark at first, and when somebody else steps in before the player's eyes. Behind other screens it is too blurred to notice.
    if (s.arrived) s.shown = in_front ? 0 : 1;
    if (ui.behind_film) s.shown = 1;  // It opens onto a place that is already lit.
    s.arrived = false;
    s.shown = min(1.f, s.shown + seconds / kFadeIn);
    ui.menu_place_shown = smoothstep(0, 1, s.shown);
    if (s.greets && in_front && !ui.quiet() && !ui.settings.reduce_motion) s.world->show->greet(), s.greets = false;
    animate(s.world->scene, clock);
    s.world->show->update(s.world->scene, ui.menu_shot(), seconds);
}

}  // namespace ph
