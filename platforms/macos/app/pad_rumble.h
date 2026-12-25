// Runs the two motors of the controller in use. What they should do comes from play/jolts.h.
#pragma once
#import <Foundation/Foundation.h>

#include <memory>

#include "play/jolts.h"

namespace ph {

class PadRumble {
public:
    PadRumble();
    ~PadRumble();
    void run(Motors motors);  // Once a frame, from the main thread. They keep running like this until the next call.

private:
    struct Shared;
    std::shared_ptr<Shared> shared_;
    dispatch_queue_t queue_;  // Starting a motor can take longer than a frame.
    Motors last_;
};

}  // namespace ph
