// One Hunter on their own, holding a weapon, as the screen for choosing one shows them. The platform draws scene() with
// the light in the GpuStage that show() gives.
#pragma once
#include <memory>
#include <string>

#include "play/at_ease.h"
#include "play/on_stage.h"

namespace ph {

// What one picture of the stage shows. The camera looks at it level, from 5.6 metres away.
struct StageView {
    float turned = 0;  // Degrees that the Hunter is turned to the right, seen from the camera. At 0 they face it.
    float eye = 0.95f; // How high up the camera is.
    float left = -1.2f, right = 1.2f, bottom = -0.2f, top = 2.2f;  // The edges of the picture, in metres, where the Hunter stands.
    bool weapon = true;  // Whether the weapon is drawn. A portrait would only show the end of it.
};

class HunterStage : public OnStage {
public:
    HunterStage() : OnStage(true) {}
    // Reads a Hunter and their weapon, as AtEase::load() does.
    static std::unique_ptr<HunterStage> load(const std::string& content, const HunterKind& hunter, int weapon, const SkinChoice& finish, std::string& error);

    void greet() override { hunter_->greet(); }
    void advance(float seconds) override { hunter_->advance(seconds); }
    // Brings the scene in step with that time and this view. The result is only good until the next call.
    GpuStage show(const StageView& view);
    // Only their gloves, side by side with the fingers up, for a picture of `aspect` times as wide as high. For making
    // small pictures: show() no longer brings the rest back after this. False when they wear none.
    bool show_gloves(float aspect, GpuStage& out);

    float head() const { return head_; }  // How high up the head begins, which is about the chin.
    float3 place_of(std::string_view node) const { return hunter_->place_of(node); }

private:
    GpuStage light(const StageView& view) const;

    std::unique_ptr<AtEase> hunter_;
    float head_ = 1.5f;
};

}  // namespace ph
