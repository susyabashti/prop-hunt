// A weapon in the player's own hands, as they see it in a match, for the menus. It can be looked over there as well.
#pragma once
#include <string_view>

#include "assets/skin.h"
#include "play/hands.h"
#include "play/on_stage.h"

namespace ph {

struct HandsStageView {
    float light = 0;                     // Degrees that the light has gone round the player, to the right.
    float left = -0.6f, right = 0.6f, bottom = -0.34f, top = 0.34f;  // The edges of the picture, a metre away from the eye.
};

class HandsStage : public OnStage {
public:
    HandsStage() : OnStage(false) {}
    // Reads weapon, gloves and arms, and works out both finishes, as first_person_weapon() does. Call it on a loading
    // thread. Null when something is missing or broken, and `error` says what.
    static std::unique_ptr<HandsStage> load(const std::string& content, int weapon, const SkinChoice& finish, const SkinChoice& gloves, std::string_view hunter, std::string& error, int caught = -1);

    void greet() override { hands_->draw(); }
    void advance(float seconds) override;
    // The usual inspection, or the show inspection if it has one.
    void look_over(bool show) { hands_->look_over(show); }
    // Takes over what the hands of another stage are in the middle of. Both hold the same weapon.
    void go_on_from(const HandsStage& other) { hands_->go_on_from(*other.hands_); }

    // Brings the scene in step with this view. The result is only good until the next call.
    GpuStage show(const HandsStageView& view);
    // How far up and down the player sees in a match, as the edges of a HandsStageView.
    float reach() const { return reach_; }
    const Hands& hands() const { return *hands_; }

private:
    std::unique_ptr<Hands> hands_;
    float reach_ = 0.34f, passed_ = 0;
};

}  // namespace ph
