// The look of the game, in numbers. Every platform reads these same values.
// Colours are linear light, not sRGB. Hex values from the spec are noted beside them.
#pragma once
#include "core/math.h"

namespace ph {

struct Look {
    // Golden-hour key light. About 4700 K, inside the spec's 4200 K to 5200 K.
    float3 sun_colour = float3(1.00f, 0.74f, 0.49f) * 13.0f;
    float sun_elevation = 37.f;  // Degrees above the horizon.
    float sun_heading = 157.f;   // Degrees, clockwise from north (-Z) seen from above.
    float sun_softness = 0.022f; // Shadow edge width per metre of distance from the caster.

    // Cool sky fill, from the spec's #4A6FA5 to #6E7FA8.
    float3 sky_zenith = float3(0.069f, 0.159f, 0.376f) * 5.2f;
    float3 sky_horizon = float3(0.62f, 0.60f, 0.62f) * 2.3f;
    float3 ground_colour = {0.20f, 0.16f, 0.12f};

    // Sunlit air.
    float air_density = 0.013f;
    float air_height_falloff = 0.16f;
    float air_forward_scatter = 0.62f;
    float air_distance = 45.f;

    // Camera and finishing.
    float exposure = 0.50f;
    float bloom = 0.055f;
    float occlusion_radius = 0.55f;  // Metres.
    float occlusion_strength = 1.15f;
    float field_of_view = 80.f;      // Horizontal degrees at 16:9.

    float3 sun_direction() const {
        float e = radians(sun_elevation), h = radians(sun_heading);
        return normalize({sin(h) * cos(e), sin(e), -cos(h) * cos(e)});
    }
};

}  // namespace ph
