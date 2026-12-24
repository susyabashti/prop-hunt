// Places and turns as whole numbers, for sending. Things that stand still are kept on this grid by the
// rules too, so every machine has them in exactly the same spot.
#pragma once
#include <cstdint>

#include "core/quat.h"

namespace ph {

constexpr float kGridPerMetre = 512.f;

struct GridPose {
    int32_t x = 0, y = 0, z = 0;
    uint64_t turn = 0;     // 35 bits.
    bool operator==(const GridPose&) const = default;
};
GridPose to_grid(const Pose& pose);
Pose from_grid(const GridPose& pose);
inline Pose on_grid(const Pose& pose) { return from_grid(to_grid(pose)); }

}  // namespace ph
