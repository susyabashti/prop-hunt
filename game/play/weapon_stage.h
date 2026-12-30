// One weapon by itself, to turn round and look at closely in the menus.
#pragma once
#include "assets/skin.h"
#include "play/on_stage.h"

namespace ph {

struct WeaponStageView {
    float turned = 0;   // Degrees to the right. At 0 the muzzle points to the right, and the side that throws out the cases faces the camera.
    float tilted = 0;   // Degrees that the top leans towards the camera.
    float light = 0;    // Degrees that the light has gone round the weapon, to the right.
    float left = -0.6f, right = 0.6f, bottom = -0.4f, top = 0.4f;  // The edges of the picture in metres, from the middle of the weapon.
};

class WeaponStage : public OnStage {
public:
    WeaponStage() : OnStage(false) {}
    // Reads a weapon and works out its finish. Call it on a loading thread. Null when something is missing or broken,
    // and `error` says what.
    static std::unique_ptr<WeaponStage> load(const std::string& content, int weapon, const SkinChoice& finish, std::string& error, int caught = -1);

    // Brings the scene in step with this view. The result is only good until the next call.
    GpuStage show(const WeaponStageView& view);
    float3 size() const { return size_; }  // In metres: how thick, how high, and how long.

private:
    float3 size_, middle_;
    float grow_ = 1;       // The stage shows it larger, so that its shadow is as sharp as that of someone who fills the stage.
};

}  // namespace ph
