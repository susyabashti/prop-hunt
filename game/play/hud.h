// Fills in HudState from what the player's side of the match knows.
#pragma once
#include <map>

#include "net/client.h"
#include "play/hud_state.h"

namespace ph {

struct HudInput {
    const Client& client;
    const Actor& me;                                 // Smooth.
    const std::vector<Event>& events;                // Of this frame.
    const std::array<HudWeapon, kWeaponSlots>& skins;
    const std::map<int, std::string>& muted;
    int watching = -1;
    double seconds = 0;                              // Since the last frame.
};

class HudKeeper {
public:
    void fill(const HudInput& in, HudState& hud);

private:
    void hear(const HudInput& in, const Event& e);

    std::vector<HudFeedRow> feed_;
    std::vector<HudHitMark> marks_;
    std::vector<HudSound> sounds_;
    std::vector<std::pair<int, float>> dazzled_;     // Hunters your flash caught, and for how much longer.
    float hurt_age_ = 100, whistle_age_ = 100;
    int hurt_amount_ = 0;
    float3 hurt_from_;
    int round_ = -1;
};

}  // namespace ph
