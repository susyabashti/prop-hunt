#pragma once

namespace ph {

// How far a sound carries.
struct Reach {
    float near = 1.5f, far = 40;  // Metres. Full volume up to `near`, silence from `far`.
    float falls = 0.85f;          // How fast it fades in between. Every doubling of the distance takes 6 dB times this.
    float walls = 1;              // How much walls take from it. 0 for nothing.
    bool operator==(const Reach&) const = default;
};

}  // namespace ph
