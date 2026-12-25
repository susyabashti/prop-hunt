// A picture of everything around a place, for lighting what stands there when there is no map: how much light arrives
// from each side, and what shiny things reflect.
#pragma once
#include <array>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

#include "render/stage.h"

namespace ph {

struct Surroundings {
    int width = 0, height = 0;
    std::array<float4, 9> around;  // For GpuStage::around.
    // The surroundings as surfaces of each roughness reflect them, evenly from 0 to 1. Four numbers for each texel, with
    // the last one unused. Straight up is the top row, and stage_place() finds the rest.
    std::array<std::vector<packed_half4x16>, PH_STAGE_ROUGHNESSES> mirrored;

    // Reads a Radiance picture (.hdr) that shows all directions, twice as wide as high, without compression. Works out
    // the rest, which takes about a tenth of a second. False if the file is not one of those.
    bool read(std::span<const uint8_t> file, std::string& error);
};

}  // namespace ph
