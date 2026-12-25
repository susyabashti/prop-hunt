// Everything the Mac needs to run the shared interface: its letters and pictures, where settings are
// kept, and the state it shows. The window and the picture-taking tools both use this.
#pragma once
#import <Metal/Metal.h>

#include <functional>
#include <memory>
#include <string>

#import "metal/ui_renderer.h"
#include "ui/interface.h"
#include "ui/sample_match.h"

namespace ph {

class InterfaceHost {
public:
    static std::unique_ptr<InterfaceHost> create(id<MTLDevice> device, MTLPixelFormat output, std::string& error);

    void load_settings();            // From the last time, or suited to the system's accessibility settings.
    void save_settings() const;

    void handle(const InputEvent& e);
    // Works out one frame of the interface and returns what the player wants to do in the match.
    ControlState update(float seconds, float2 pixels);
    Overlay* overlay() { return drawing_.get(); }

    Interface& interface() { return *interface_; }
    SampleMatch& sample() { return *sample_; }
    bool in_match() const { return sample_->hud().in_match; }
    double seconds_to_build() const { return build_seconds_; }  // Main thread time for the last frame.

    std::function<void()> quit;      // Called when the player chooses Quit.

private:
    NSData* atlas_bytes_;
    Atlas atlas_;
    std::unique_ptr<UiRenderer> drawing_;
    std::unique_ptr<Interface> interface_;
    std::unique_ptr<SampleMatch> sample_;
    ControlReader controls_;
    bool pointer_was_wanted_ = true, saves_ = false;
    double build_seconds_ = 0;
};

}  // namespace ph
