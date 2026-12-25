// Makes lighter versions of a shape for when it is far away or only casts a shadow.
#pragma once
#include <cstdint>
#include <span>
#include <vector>

#include "assets/model.h"

namespace ph {

struct Simplified {
    std::vector<uint32_t> indices;
    float error = 0;  // About how far, in the units of the model, the surface has moved from the original.
};

// Merges neighbouring points, the least noticeable first, and keeps a copy each time the number of triangles
// falls to one of `targets`, which go from many to few. It stops early rather than move the surface further than
// `furthest`, so there may be fewer results than targets. It only ever picks from the points that are there, so
// the results share the original's vertices and bend with the same bones and expressions.
// `keep_picture` also keeps the surface's picture and hard edges in place, which a shadow does not need.
std::vector<Simplified> simplify(std::span<const GpuVertex> vertices, std::span<const uint32_t> indices, std::span<const size_t> targets, float furthest, bool keep_picture);

// Fills ModelPart::simpler and ModelPart::shadow for every part.
void add_simpler_shapes(Model& model);

}  // namespace ph
