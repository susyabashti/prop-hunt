// Eyes adjust to a dim room, and so does the picture. It brightens where little light reaches the player, and
// stays as it is in the open, which is where the approved look was made.
#pragma once
#include <vector>

#include "core/math.h"

namespace ph {

// How bright it is around every stored light point.
struct BrightnessMap {
    float3 origin;
    float spacing = 1;
    int width = 0, height = 0, depth = 0;
    std::vector<float> values;  // Along x, then y, then z.

    // Between the points it blends. Beyond the edge it is the same as at the edge.
    float at(float3 p) const;
};

class EyeAdjustment {
public:
    // `around` is how bright it is where the camera is, and `open` how bright it is out in the open. Returns how
    // much brighter to make the picture: 1 in the open, more in a dim place. A camera that jumps adjusts at once.
    float adjust(float around, float open, float3 camera, float seconds);

private:
    float stops_ = -1;  // Doublings of light. Below 0 before the first picture.
    float3 last_;
};

}  // namespace ph
