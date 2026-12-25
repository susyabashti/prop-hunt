// Runs the large Hunter on the screen for choosing one: loads whoever the player looks at, fades from one to the next,
// and keeps them moving. A platform only turns the models into something it can draw, and draws what now() says.
#pragma once
#include <atomic>
#include <functional>
#include <memory>
#include <string>
#include <thread>

#include "play/hunter_stage.h"
#include "ui/interface.h"

namespace ph {

class HunterShow {
public:
    // Makes what the platform needs to draw a stage, such as buffers and pictures. Called on a loading thread, and may
    // take as long as it needs, but should give up soon after `stop` becomes true. Null when it fails.
    using Prepare = std::function<std::shared_ptr<void>(const HunterStage&, const std::atomic<bool>& stop, std::string& error)>;

    HunterShow(std::string content, Prepare prepare) : content_(std::move(content)), prepare_(std::move(prepare)) {}
    ~HunterShow() { let_go(); }

    // Once a frame, after Interface::update(). Sets Interface::hunter_shown.
    void update(Interface& ui, float seconds);
    // Waits until the Hunter that the interface asks for is there, and shows them completely. For taking pictures.
    void settle(Interface& ui);

    struct Now {
        const HunterStage* stage = nullptr;  // Null when there is nobody to draw.
        std::shared_ptr<void> prepared;      // What Prepare made of it.
        GpuStage light = {};
    };
    const Now& now() const { return now_; }  // Good until the next update().

private:
    struct Wanted {
        int hunter = -1, weapon = 0;
        SkinChoice finish;
        bool operator==(const Wanted&) const = default;
    };
    struct Loading {
        Wanted what;
        std::unique_ptr<HunterStage> stage;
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
    std::unique_ptr<HunterStage> stage_;
    Wanted shown_, failed_;
    float fade_ = 0, turned_ = 0;
    bool first_ = true;                      // Nobody has been shown since the screen opened.
    Now now_;
};

// The part of the stage that the full screen shows, with the Hunter's feet and face where the layout has room for them.
StageView picker_view(const Interface::OnShow& on_show, float head);
// The part for a portrait in the list, of the shape of kHunterFaceSize.
StageView portrait_view(float head);

}  // namespace ph
