// Turns Mac keyboard, mouse and controller input into the shared names in input/controls.h.
#pragma once
#import <AppKit/AppKit.h>

#include <functional>

#include "input/controls.h"

namespace ph {

Key key_for(unsigned short mac_key_code);
Key mouse_button(NSInteger number);

// Watches the controller in use and reports what changed.
class PadReader {
public:
    using Tell = std::function<void(const InputEvent&)>;
    void read(const Tell& tell);     // Once per frame.
    PadBrand brand() const { return brand_; }

private:
    uint32_t down_ = 0;
    bool moved_ = false;
    PadBrand brand_ = PadBrand::kPlayStation;
};

}  // namespace ph
