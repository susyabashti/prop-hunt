// The look of the game, in numbers. Every platform reads these same values.
// They come from the approved art book, whose own numbers are in look.cpp.
// Colours are linear light, not sRGB, unless a comment says otherwise.
#pragma once
#include "core/math.h"

namespace ph {

// The three parts of a match. Each has its own time of day.
enum class Phase { kHiding, kActiveHunt, kFinalFrenzy };
constexpr int kPhaseCount = 3;

// The sky the player sees, given as the exact colours that should reach the screen.
struct SkyColours {
    float3 top, low, haze;
};

struct Look {
    // The sun. Its heading belongs to the map, so it is not here.
    float3 sun_colour;
    float sun_elevation = 0;     // Degrees above the horizon.
    float sun_softness = 0.022f; // Shadow edge width per metre of distance from the caster.

    // The light a surface gets from all around. Never drawn as a picture.
    float3 fill_zenith, fill_middle, fill_horizon, fill_ground;
    float3 fill_glow;  // Extra light from the part of the sky near the sun.

    // The sky the player sees, given as the exact colours that should reach the screen.
    float3 sky_top, sky_low, sky_haze;

    // A warm edge light from behind, on Hunters only. On a Prop it would give the player away.
    float3 rim_colour;

    float lamp_strength = 1;     // Lanterns matter more as the sun drops.

    // Sunlit air.
    float air_density = 0.004f;
    float air_height_falloff = 0.16f;
    float air_forward_scatter = 0.62f;
    float air_distance = 45.f;

    // Finishing.
    float exposure = 0.50f;
    float bloom = 0.055f;
    float occlusion_radius = 0.55f;  // Metres.
    float occlusion_strength = 1.15f;
};

Look look_for(Phase phase);

// Moves the light smoothly from one phase to the next, over about four seconds. Holds how much of
// each phase is showing. The three always add up to 1.
class Daylight {
public:
    explicit Daylight(Phase phase = Phase::kActiveHunt) { set(phase); }
    void set(Phase phase);     // Jumps straight there.
    void change_to(Phase phase) { target_ = phase; }
    void advance(float seconds);
    Phase target() const { return target_; }
    float weight(Phase phase) const { return weight_[int(phase)]; }
    Look look() const;

private:
    Phase target_ = Phase::kActiveHunt;
    float weight_[kPhaseCount] = {}, speed_[kPhaseCount] = {};
};

// Towards the sun. `heading` is degrees clockwise from north (-Z), seen from above.
float3 sun_direction(float elevation, float heading);

// The scene light that ends up as `screen` (linear) after exposure and the tone curve.
float3 light_for_screen_colour(float3 screen, float exposure);

// An sRGB hex colour as linear light.
float3 hex(uint32_t rgb);

}  // namespace ph
