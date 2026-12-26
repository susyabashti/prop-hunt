// What the graphics settings mean: how finely the picture is drawn, and how often. The same on every platform.
#pragma once
#include <vector>

namespace ph {

// Both in the order of the settings page.
enum class Quality { kAutomatic, kBalanced, kHigh, kUltra };
enum class Upscaling { kOff, kQuality, kSpeed };

// What can be drawn finer or coarser. With the numbers here it is the approved look, which the settings call High.
struct Detail {
    int shadow_points = 2048;    // Across each shadow map.
    int occlusion_slices = 2, occlusion_steps = 4;  // How far around each point the dark of corners is looked for.
    float unseen = 0.6f;         // Pixels. A simpler shape is used once its surface is off by less than this.
    float most_smoke = 0.4f;     // How much smoke one frame may draw before it gets coarser, in whole screens.
    int slanted = 8;             // How many looks a picture gets on a surface that is seen at a slant.

    bool operator==(const Detail&) const = default;
};
Detail detail_for(Quality quality);  // Automatic is as High.

// Holds the frame rate. When frames take too long for a while, the picture is drawn with fewer pixels or less detail, as
// far as the player allows, and later in full again.
//   Upscaling Off:      always every pixel.
//   Upscaling Quality:  every pixel for as long as the graphics chip keeps up.
//   Upscaling Speed:    always fewer.
//   Quality Automatic:  High, or Balanced if fewer pixels are not enough. The others are left as they are.
class SteadyPicture {
public:
    SteadyPicture() { aim(Quality::kAutomatic, Upscaling::kOff, 1 / 60.0); }

    // What the player chose, and how many seconds there are for each frame. Costs nothing if it is the same as before.
    void aim(Quality quality, Upscaling upscaling, double seconds);
    // A frame is done. `took` is how long the graphics chip worked on it, and `now` is a clock. Both in seconds.
    void drew(double took, double now);

    Quality quality() const { return steps_[at_].quality; }
    float scale() const { return steps_[at_].scale; }  // How much of the width and the height to draw.

private:
    struct Step {
        Quality quality;
        float scale;
        double cost() const;  // Compared with the others.
    };
    void go_to(size_t step, double now);

    std::vector<Step> steps_;  // From the finest to the fastest.
    size_t at_ = 0;
    Quality wanted_ = Quality::kAutomatic;
    Upscaling upscaling_ = Upscaling::kOff;
    double seconds_ = 0;
    double began_ = -1, last_ = 0;    // The stretch of time that is being looked at now.
    double total_ = 0;
    int frames_ = 0, late_ = 0;
    double calm_since_ = 0, rose_ = -1e9, patience_ = 4;
};

// Lets through no more frames than the player wants, on a display that asks for more.
class FramePacer {
public:
    // The display wants a frame for the time `at`, in seconds. Whether it gets one. At 0 a second it gets them all.
    bool due(double at, double a_second);

private:
    double next_ = 0;
};

}  // namespace ph
