// Which sounds the menus make: for what the player did, and for what happened around them, such as a
// friend coming into the lobby. It only names them, so every platform sounds the same.
#pragma once
#include <span>
#include <string>
#include <string_view>
#include <vector>

#include "ui/menu_state.h"
#include "ui/ui.h"

namespace ph {

class MenuSounds {
public:
    struct Frame {
        Cue cue = Cue::kNone;                  // From Interface::take_cue().
        std::span<const Request> asked;        // From Interface::take_requests().
        const MenuState& menu;
        bool in_match = false;
    };
    struct Sound {
        std::string_view name;
        int take = -1;                         // Which of its recordings. -1 for any.
        float db = 0;                          // Louder or quieter than usual.
    };
    std::vector<Sound> update(const Frame& frame, float seconds);
    static std::string id_of(std::string_view name);  // In content/audio. Most are in interface/. Others say where they are.

private:
    bool finding_ = false, in_lobby_ = false, problem_ = false;
    int people_ = 0;
    float starts_in_ = -1;
    float quiet_ = 0;                          // Seconds until the next small tick may sound.
};

}  // namespace ph
