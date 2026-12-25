// One Hunter on their own, holding a weapon, as the screen for choosing one shows them. They stand at ease, look
// around, and greet when they are picked. The platform draws scene() with the light in the GpuStage that show() gives.
#pragma once
#include <memory>
#include <string>

#include "assets/skin.h"
#include "play/hunters.h"
#include "render/stage.h"
#include "render/surroundings.h"
#include "scene/puppet.h"

namespace ph {

// What one picture of the stage shows. The camera looks at it level, from 5.6 metres away.
struct StageView {
    float turned = 0;  // Degrees that the Hunter is turned to the right, seen from the camera. At 0 they face it.
    float eye = 0.95f; // How high up the camera is.
    float left = -1.2f, right = 1.2f, bottom = -0.2f, top = 2.2f;  // The edges of the picture, in metres, where the Hunter stands.
    bool weapon = true;  // Whether the weapon is drawn. A portrait would only show the end of it.
};

class HunterStage {
public:
    // Reads a Hunter and their weapon. That takes a while, so call it on a loading thread. A Hunter without a file of
    // movements for this stands as their model does. Null when something else is missing or broken, and `error` says what.
    static std::unique_ptr<HunterStage> load(const std::string& content, const HunterKind& hunter, int weapon, const SkinChoice& finish, std::string& error);

    void greet();                 // Plays the short movement they make when they are picked, from its start.
    void advance(float seconds);  // Moves time on.
    // Brings the scene in step with that time and this view. The result is only good until the next call.
    GpuStage show(const StageView& view);
    // Only their gloves, side by side with the fingers up, for a picture of `aspect` times as wide as high. For making
    // small pictures: show() no longer brings the rest back after this. False when they wear none.
    bool show_gloves(float aspect, GpuStage& out);

    const Scene& scene() const { return scene_; }
    const Surroundings& surroundings() const { return *surroundings_; }
    float head() const { return head_; }          // How high up the head begins, which is about the chin.
    float3 place_of(std::string_view node) const; // Where a part of the skeleton is before they turn, as show() last left it.

private:
    GpuStage light(const StageView& view) const;
    const Clip* playing() const { return greeting_ ? greeting_ : idle_; }

    Scene scene_;
    std::shared_ptr<const Model> hunter_;
    std::shared_ptr<const Surroundings> surroundings_;
    uint32_t body_ = 0, weapon_ = 0;              // Places in Scene::puppets.
    int hand_ = -1, soles_[2] = {-1, -1};         // Nodes: what holds the weapon, and the feet.
    const Clip *idle_ = nullptr, *greets_ = nullptr, *greeting_ = nullptr;
    float time_ = 0, head_ = 1.5f;
    std::vector<float4x4> places_;
};

}  // namespace ph
