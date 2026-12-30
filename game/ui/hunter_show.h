// Runs what a menu draws live: the large Hunter on the screen for choosing one, or the weapon in the Loadout,
// on its own or in the player's hands.
// Loads what the player looks at, fades from one to the next, and keeps it moving. A platform only turns the models into
// something it can draw, and draws what now() says.
#pragma once
#include <atomic>
#include <functional>
#include <memory>
#include <string>
#include <thread>

#include "play/handled.h"
#include "play/hands_stage.h"
#include "play/hunter_stage.h"
#include "play/weapon_stage.h"
#include "ui/interface.h"

namespace ph {

class HunterShow {
public:
    // Makes what the platform needs to draw a stage, such as buffers and pictures. Called on a loading thread, and may
    // take as long as it needs, but should give up soon after `stop` becomes true. Null when it fails.
    using Prepare = std::function<std::shared_ptr<void>(const OnStage&, const std::atomic<bool>& stop, std::string& error)>;

    HunterShow(std::string content, Prepare prepare) : content_(std::move(content)), prepare_(std::move(prepare)) {}
    ~HunterShow() { let_go(); }

    // Once a frame, after Interface::update(). Sets Interface::hunter_shown.
    void update(Interface& ui, float seconds);
    // Waits until what the interface asks for is there, and shows it completely. For taking pictures.
    void settle(Interface& ui);

    struct Now {
        const OnStage* stage = nullptr;      // Null when there is nothing to draw.
        std::shared_ptr<void> prepared;      // What Prepare made of it.
        GpuStage light = {};
        Rect seen{0, 0, 1, 1};               // The part of the picture that anyone sees, from its top left. The rest can stay empty.
    };
    const Now& now() const { return now_; }  // Good until the next update().

    // What the player's hands did in the last update, and with which weapon. For GameAudio.
    struct Move {
        Handled what = Handled::kNothing;
        int weapon = -1;
    };
    const Move& move() const { return move_; }

private:
    struct Wanted {
        int hunter = -1, weapon = -1;        // Without a Hunter it is the weapon alone, or in the player's hands.
        SkinChoice finish;
        int caught = -1;                     // On its counter.
        bool in_hands = false;
        std::string arms = {};
        SkinChoice gloves = {};
        bool operator==(const Wanted&) const = default;
    };
    struct Loading {
        Wanted what;
        std::unique_ptr<OnStage> stage;
        std::shared_ptr<void> prepared;
        std::string error;
        std::atomic<bool> stop{false}, done{false};
        std::thread thread;
    };
    void load(const Interface& ui, const Wanted& what);
    void let_go();

    std::string content_;
    Prepare prepare_;
    std::unique_ptr<Loading> loading_;       // At most one at a time.
    std::unique_ptr<OnStage> stage_;
    Wanted shown_, failed_;
    float fade_ = 0;
    Interface::OnShow view_;                 // How what is on show was last looked at.
    bool first_ = true;                      // Nothing has been shown since the screen opened.
    int looks_ = 0;                          // OnShow::looks that the hands have answered.
    Move move_;
    bool heard_ = false;                     // Some of what the hands do may still be heard.
    Now now_;
};

// The part of the stage that the full screen shows, with the Hunter's feet and face where the layout has room for them.
StageView picker_view(const Interface::OnShow& on_show, float head);
// The same for a weapon of this size, as large as fits the room that the layout has for it.
WeaponStageView weapon_view(const Interface::OnShow& on_show, float3 size);
// And for one in the player's hands: the window is as wide as what they see in a match. `reach` is that of the HandsStage.
HandsStageView hands_view(const Interface::OnShow& on_show, float reach);
// The part for a portrait in the list, of the shape of kHunterFaceSize.
StageView portrait_view(float head);

}  // namespace ph
