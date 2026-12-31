// A pretend match, so every screen can be seen and tried before the real one is connected.
// It fills the same two states the real game fills and answers the same requests. Nothing here
// decides anything about the rules: those are in sim/. Remove it once play/session.h drives the screens.
#pragma once
#include <string>
#include <string_view>
#include <vector>

#include "input/controls.h"
#include "ui/interface.h"

namespace ph {

class SampleMatch {
public:
    explicit SampleMatch(const Profile& profile);

    void update(float seconds, const ControlState& controls);
    void answer(const Request& request, Interface& interface);
    const MenuState& menu() const { return menu_; }
    const HudState& hud() const { return hud_; }
    MenuState& menu() { return menu_; }

    // Straight to one of the designed screens, for looking at it or taking its picture. `hold` stops the clock.
    static const std::vector<std::string>& scenes();
    bool set_scene(std::string_view name, Interface& interface, bool hold);

private:
    void begin(Stage stage, float seconds);
    void begin_round(Team team);
    void end_round(Team winner);
    void fill_lobby();
    void tick_hunter(float seconds, const ControlState& c);
    void tick_prop(float seconds, const ControlState& c);
    void pop_someone();
    void catch_someone();
    void take_weapons(const Profile& profile);
    HudPlayer* find(std::string_view name);
    void count_props();
    void say(HudFeedRow::What what, std::string hunter, std::string prop, int form);
    int random(int below);
    int random_form();

    MenuState menu_;
    HudState hud_;
    Profile profile_;
    bool held_ = false;
    float your_catch_ = -1;               // Seconds until you catch somebody yourself, in the scene for it.
    float next_event_ = 0, next_shot_ = 0, clock_ = 0;
    int shots_ = 0, ready_steps_ = 0;
    uint32_t dice_ = 0x9e3779b9;
};

}  // namespace ph
